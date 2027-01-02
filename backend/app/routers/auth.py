import hashlib
import json
import os
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_, update
from sqlmodel import Session, select

from ..db import get_session
from ..mailer import send_email, smtp_configured
from ..models import (
    AuditEvent,
    AuthToken,
    CommunityListing,
    CreditTxn,
    DeletionRequest,
    Home,
    MediaObject,
    Review,
    Swap,
    User,
    UserBlock,
    VerificationSignal,
    utcnow,
)
from ..policies import POLICIES
from ..schemas import (
    DeletionRequestIn,
    LoginIn,
    PasswordResetConfirmIn,
    PasswordResetRequestIn,
    ProfileIn,
    SignupIn,
    TokenConfirmIn,
)
from ..security import (
    create_token,
    current_user,
    hash_password,
    rate_limit_auth,
    round_coord,
    verify_password,
)
from ..serializers import home_brief, serialize_signals, user_private, user_public
from ..storage import get_storage_client

router = APIRouter(tags=["auth"])


def _is_blocked(session: Session, a: int, b: int) -> bool:
    return (
        session.exec(
            select(UserBlock).where(
                or_(
                    (UserBlock.blocker_id == a) & (UserBlock.blocked_id == b),
                    (UserBlock.blocker_id == b) & (UserBlock.blocked_id == a),
                )
            )
        ).first()
        is not None
    )


@router.post("/auth/signup", dependencies=[Depends(rate_limit_auth)])
def signup(body: SignupIn, session: Session = Depends(get_session)):
    if not body.accept_terms:
        raise HTTPException(400, "Please accept the Terms of Service and Privacy Policy")
    if not body.is_adult:
        raise HTTPException(400, "You must be at least 18 years old to use SwapNest")
    email = body.email.strip().lower()
    if session.exec(select(User).where(User.email == email)).first():
        raise HTTPException(400, "An account with this email already exists")

    now = utcnow()
    user = User(
        name=body.name.strip(),
        email=email,
        password_hash=hash_password(body.password),
        city=body.city.strip(),
        zip_code=body.zip_code.strip(),
        neighborhood=body.neighborhood.strip(),
        is_adult_confirmed=True,
        consent_terms_version=POLICIES["terms_version"],
        accepted_terms_at=now,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    session.add(CreditTxn(user_id=user.id, amount=user.credits, reason="Welcome credits"))
    session.add(
        VerificationSignal(
            user_id=user.id,
            signal_type="email_verified",
            status="pending",
            issuer="swapnest",
        )
    )
    session.add(
        AuditEvent(
            actor_id=user.id,
            action="auth.signup",
            target_type="user",
            target_id=str(user.id),
        )
    )
    session.commit()
    return {"token": create_token(user.id, user.token_version), "user": user_private(session, user)}


@router.post("/auth/login", dependencies=[Depends(rate_limit_auth)])
def login(body: LoginIn, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == body.email.strip().lower())).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    if user.account_status in ("suspended", "deleted"):
        raise HTTPException(403, "Account is not active")
    return {"token": create_token(user.id, user.token_version), "user": user_private(session, user)}


@router.post("/auth/logout-all")
def logout_all(user: User = Depends(current_user), session: Session = Depends(get_session)):
    user.token_version += 1
    session.add(user)
    session.add(AuditEvent(actor_id=user.id, action="auth.logout_all", target_type="user", target_id=str(user.id)))
    session.commit()
    return {"ok": True}


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _issue_auth_token(session: Session, user_id: int, purpose: str, ttl_hours: int) -> str:
    now = utcnow()
    session.exec(
        update(AuthToken)
        .where(AuthToken.user_id == user_id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None))
        .values(used_at=now)
    )
    raw = secrets.token_urlsafe(32)
    session.add(
        AuthToken(
            user_id=user_id,
            token_hash=_hash_token(raw),
            purpose=purpose,
            expires_at=now + timedelta(hours=ttl_hours),
        )
    )
    session.commit()
    return raw


def _consume_auth_token(session: Session, raw_token: str, purpose: str) -> AuthToken:
    now = utcnow()
    tok_hash = _hash_token(raw_token)
    res = session.exec(
        update(AuthToken)
        .where(
            AuthToken.token_hash == tok_hash,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > now,
        )
        .values(used_at=now)
    )
    if res.rowcount != 1:
        session.rollback()
        raise HTTPException(400, "Invalid, expired, or already used token")
    tok = session.exec(select(AuthToken).where(AuthToken.token_hash == tok_hash)).first()
    if not tok:
        raise HTTPException(400, "Invalid, expired, or already used token")
    return tok


@router.post("/auth/email-verification/request", dependencies=[Depends(rate_limit_auth)])
def request_email_verification(user: User = Depends(current_user), session: Session = Depends(get_session)):
    raw_token = _issue_auth_token(session, user.id, "email_verify", ttl_hours=24)
    api_base = os.getenv("PUBLIC_API_URL", "https://swapnest-api-staging.onrender.com").rstrip("/")
    sent = send_email(
        to_email=user.email,
        subject="Verify your SwapNest email address",
        body_text=(
            f"Hi {user.name},\n\n"
            f"Confirm your email address by opening:\n"
            f"{api_base}/public/verify-email#token={raw_token}\n\n"
            "This link expires in 24 hours."
        ),
    )
    return {
        "ok": True,
        "delivery": "sent" if sent else "provider_unconfigured",
        "provider_configured": smtp_configured(),
    }


@router.post("/auth/email-verification/confirm", dependencies=[Depends(rate_limit_auth)])
def confirm_email_verification(body: TokenConfirmIn, session: Session = Depends(get_session)):
    tok = _consume_auth_token(session, body.token.strip(), "email_verify")
    user = session.get(User, tok.user_id)
    if not user or user.account_status in ("suspended", "deleted"):
        raise HTTPException(404, "Account not found")
    now = utcnow()
    sig = session.exec(
        select(VerificationSignal).where(
            VerificationSignal.user_id == user.id,
            VerificationSignal.signal_type == "email_verified",
        )
    ).first()
    if sig:
        sig.status = "verified"
        sig.verified_at = now
        session.add(sig)
    else:
        session.add(
            VerificationSignal(
                user_id=user.id,
                signal_type="email_verified",
                status="verified",
                issuer="swapnest",
                verified_at=now,
            )
        )
    user.verified = True
    session.add(user)
    session.add(AuditEvent(actor_id=user.id, action="auth.email_verified", target_type="user", target_id=str(user.id)))
    session.commit()
    return {"ok": True, "email_verified": True}


@router.post("/auth/password-reset/request", dependencies=[Depends(rate_limit_auth)])
def request_password_reset(body: PasswordResetRequestIn, session: Session = Depends(get_session)):
    email = body.email.strip().lower()
    user = session.exec(select(User).where(User.email == email)).first()
    configured = smtp_configured()
    if user and user.account_status == "active":
        raw_token = _issue_auth_token(session, user.id, "password_reset", ttl_hours=1)
        api_base = os.getenv("PUBLIC_API_URL", "https://swapnest-api-staging.onrender.com").rstrip("/")
        send_email(
            to_email=user.email,
            subject="Reset your SwapNest password",
            body_text=(
                f"Hi {user.name},\n\n"
                f"Reset your password by opening:\n"
                f"{api_base}/public/reset-password#token={raw_token}\n\n"
                "This link expires in 1 hour. If you did not request this, ignore this email."
            ),
        )
    return {
        "ok": True,
        "message": "If an active account exists for that email, a reset link has been sent.",
        "delivery": "sent" if configured else "provider_unconfigured",
        "provider_configured": configured,
    }


@router.post("/auth/password-reset/confirm", dependencies=[Depends(rate_limit_auth)])
def confirm_password_reset(body: PasswordResetConfirmIn, session: Session = Depends(get_session)):
    tok = _consume_auth_token(session, body.token.strip(), "password_reset")
    user = session.get(User, tok.user_id)
    if not user or user.account_status in ("suspended", "deleted"):
        raise HTTPException(404, "Account not found")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    session.add(user)
    session.add(AuditEvent(actor_id=user.id, action="auth.password_reset", target_type="user", target_id=str(user.id)))
    session.commit()
    return {"ok": True, "sessions_revoked": True}


@router.get("/me")
def me(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return user_private(session, user)


@router.patch("/me")
def update_me(body: ProfileIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if body.name is not None:
        user.name = body.name.strip()
    if body.bio is not None:
        user.bio = body.bio.strip()
    if body.city is not None:
        user.city = body.city.strip()
    if body.zip_code is not None:
        user.zip_code = body.zip_code.strip()
    if body.neighborhood is not None:
        user.neighborhood = body.neighborhood.strip()
    if body.avatar_url is not None:
        user.avatar_url = body.avatar_url.strip()
    if body.rounded_lat is not None:
        user.rounded_lat = round_coord(body.rounded_lat)
    if body.rounded_lng is not None:
        user.rounded_lng = round_coord(body.rounded_lng)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user_private(session, user)


@router.post("/me/accept-terms")
def accept_terms(user: User = Depends(current_user), session: Session = Depends(get_session)):
    user.accepted_terms_at = utcnow()
    user.consent_terms_version = POLICIES["terms_version"]
    session.add(user)
    session.commit()
    session.refresh(user)
    return user_private(session, user)


@router.get("/me/verification-signals")
def my_verification_signals(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return serialize_signals(session, user.id, include_unconfigured=True)


@router.get("/me/credits")
def my_credits(user: User = Depends(current_user), session: Session = Depends(get_session)):
    txns = session.exec(
        select(CreditTxn).where(CreditTxn.user_id == user.id).order_by(CreditTxn.created_at.desc())
    ).all()
    return {
        "balance": user.credits,
        "transactions": [
            {
                "id": t.id,
                "amount": t.amount,
                "reason": t.reason,
                "swap_id": t.swap_id,
                "created_at": t.created_at.isoformat(),
            }
            for t in txns
        ],
    }


def _execute_account_deletion(session: Session, user: User, reason: str) -> DeletionRequest:
    media_rows = session.exec(select(MediaObject).where(MediaObject.owner_id == user.id)).all()

    # Cancel pending swaps AND any chain_proposed chains BEFORE touching Home rows
    # (matches _atomic_commit_chain's Swap -> Home -> User lock order to prevent deadlocks).
    chain_ids = [
        cid
        for cid in session.exec(
            select(Swap.chain_id).where(
                or_(Swap.host_id == user.id, Swap.guest_id == user.id),
                Swap.status == "chain_proposed",
                Swap.chain_id.is_not(None),
            )
        ).all()
        if cid
    ]
    if chain_ids:
        session.exec(
            update(Swap)
            .where(Swap.chain_id.in_(chain_ids), Swap.status == "chain_proposed")
            .values(status="cancelled", cancelled_by=user.id)
        )
    session.exec(
        update(Swap)
        .where(
            or_(Swap.host_id == user.id, Swap.guest_id == user.id),
            Swap.status.in_(["pending", "chain_proposed"]),
        )
        .values(status="cancelled", cancelled_by=user.id)
    )

    # Deactivate user's home-exchange listings
    homes = session.exec(select(Home).where(Home.owner_id == user.id).order_by(Home.id)).all()
    for h in homes:
        h.active = False
        session.add(h)

    # Keep MediaObject rows and mark deletion 'processing' until binaries are confirmed removed
    req = DeletionRequest(
        user_id=user.id,
        status="processing" if media_rows else "completed",
        reason=reason.strip(),
    )
    session.add(req)

    # Cancel active community listings
    listings = session.exec(select(CommunityListing).where(CommunityListing.owner_id == user.id)).all()
    for lst in listings:
        lst.lifecycle_status = "canceled"
        lst.updated_at = utcnow()
        session.add(lst)

    # Clean up personal saves, likes, comments, follows, notification preferences, DMs, calls & groups
    from sqlalchemy import delete as sa_delete
    from ..models import (
        CallSession,
        CommunityGroupMember,
        DirectConversation,
        DirectMessage,
        ListingComment,
        ListingLike,
        NotificationPref,
        SavedItem,
        ScheduledCall,
        UserFollow,
        UserPresencePref,
    )

    session.exec(sa_delete(SavedItem).where(SavedItem.user_id == user.id))
    session.exec(sa_delete(ListingLike).where(ListingLike.user_id == user.id))
    session.exec(sa_delete(ListingComment).where(ListingComment.user_id == user.id))
    session.exec(
        sa_delete(UserFollow).where(or_(UserFollow.follower_id == user.id, UserFollow.followed_id == user.id))
    )
    session.exec(sa_delete(NotificationPref).where(NotificationPref.user_id == user.id))
    session.exec(sa_delete(UserPresencePref).where(UserPresencePref.user_id == user.id))
    session.exec(sa_delete(CommunityGroupMember).where(CommunityGroupMember.user_id == user.id))
    session.exec(
        sa_delete(ScheduledCall).where(
            or_(ScheduledCall.proposer_id == user.id, ScheduledCall.invitee_id == user.id)
        )
    )
    session.exec(
        sa_delete(CallSession).where(or_(CallSession.caller_id == user.id, CallSession.callee_id == user.id))
    )
    user_convs = session.exec(
        select(DirectConversation.id).where(
            or_(
                DirectConversation.participant_a_id == user.id,
                DirectConversation.participant_b_id == user.id,
            )
        )
    ).all()
    if user_convs:
        session.exec(sa_delete(DirectMessage).where(DirectMessage.conversation_id.in_(user_convs)))  # type: ignore[attr-defined]
        session.exec(sa_delete(DirectConversation).where(DirectConversation.id.in_(user_convs)))  # type: ignore[attr-defined]

    # Revoke all active sessions & anonymize PII
    user.account_status = "deleted"
    user.token_version += 1
    user.name = "Deleted Member"
    user.email = f"deleted-{user.id}@deleted.swapnest.invalid"
    user.bio = ""
    user.avatar_url = ""
    user.zip_code = ""
    user.neighborhood = ""
    user.rounded_lat = None
    user.rounded_lng = None
    session.add(user)

    session.add(
        AuditEvent(
            actor_id=user.id,
            action="account.deleted",
            target_type="user",
            target_id=str(user.id),
            metadata_json=json.dumps({"reason": reason.strip()[:200]}),
        )
    )
    session.commit()
    session.refresh(req)

    # Delete stored media binaries after DB commit; remove each MediaObject row only once its binary is deleted
    if media_rows:
        storage = get_storage_client()
        media_failed = False
        for m in media_rows:
            try:
                storage.delete(m.object_path)
                session.delete(m)
            except Exception:
                media_failed = True
        if not media_failed:
            req.status = "completed"
            session.add(req)
        session.commit()
        session.refresh(req)
    return req


@router.post("/me/deletion-request", status_code=201)
def request_account_deletion(
    body: DeletionRequestIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    if body.confirm_password is not None and not verify_password(body.confirm_password, user.password_hash):
        raise HTTPException(401, "Password confirmation failed")
    req = _execute_account_deletion(session, user, body.reason)
    return {
        "id": req.id,
        "status": req.status,
        "sessions_revoked": True,
        "retention_notice": "Profile PII and uploaded media have been removed; audit & safety records are retained per law.",
        "created_at": req.created_at.isoformat(),
    }


@router.get("/me/deletion-request")
def get_deletion_request(user: User = Depends(current_user), session: Session = Depends(get_session)):
    req = session.exec(
        select(DeletionRequest)
        .where(DeletionRequest.user_id == user.id)
        .order_by(DeletionRequest.created_at.desc())
    ).first()
    if not req:
        return None
    return {"id": req.id, "status": req.status, "reason": req.reason, "created_at": req.created_at.isoformat()}


@router.get("/users/{uid}")
def get_user(uid: int, viewer: User = Depends(current_user), session: Session = Depends(get_session)):
    user = session.get(User, uid)
    if not user or user.account_status == "deleted":
        raise HTTPException(404, "Member not found")
    if _is_blocked(session, viewer.id, uid):
        raise HTTPException(404, "Member not found")
    data = user_public(session, user)
    homes = session.exec(select(Home).where(Home.owner_id == uid, Home.active == True)).all()  # noqa: E712
    reviews = session.exec(select(Review).where(Review.target_user_id == uid).order_by(Review.created_at.desc())).all()
    data["homes"] = [home_brief(session, h) for h in homes]
    data["reviews"] = [
        {
            "id": r.id,
            "rating": r.rating,
            "body": r.body,
            "author_name": (session.get(User, r.author_id).name if session.get(User, r.author_id) else "Member"),
        }
        for r in reviews
    ]
    return data


@router.get("/users/{uid}/reviews")
def get_user_reviews(uid: int, viewer: User = Depends(current_user), session: Session = Depends(get_session)):
    if _is_blocked(session, viewer.id, uid):
        raise HTTPException(404, "Member not found")
    rows = session.exec(select(Review).where(Review.target_user_id == uid).order_by(Review.created_at.desc())).all()
    out = []
    for r in rows:
        author = session.get(User, r.author_id)
        out.append(
            {
                "id": r.id,
                "rating": r.rating,
                "body": r.body,
                "created_at": r.created_at.isoformat(),
                "author": {"id": author.id, "name": author.name, "avatar_url": author.avatar_url},
            }
        )
    return out


# ---------- Public Web Account Deletion Page (App Store & Google Play requirement) ----------


@router.get("/public/account-deletion", response_class=HTMLResponse)
def public_deletion_form():
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SwapNest — Delete Your Account</title>
<style>body{font-family:system-ui,sans-serif;max-width:560px;margin:40px auto;padding:0 16px;line-height:1.5;color:#111}
label{display:block;margin-top:12px;font-weight:600}input,textarea{width:100%;padding:10px;margin-top:4px;border:1px solid #ccc;border-radius:6px}
button{margin-top:16px;padding:12px 18px;background:#b91c1c;color:#fff;border:none;border-radius:8px;font-weight:600;cursor:pointer}</style>
</head><body>
<h1>Delete Your SwapNest Account</h1>
<p>Verify your email and password below to immediately revoke all sessions, anonymize profile data, cancel active community listings, and delete uploaded images. Audit and safety logs are retained only where legally required.</p>
<form method="post" action="/public/account-deletion">
<label>Email <input type="email" name="email" required></label>
<label>Password <input type="password" name="password" required></label>
<label>Reason (optional) <textarea name="reason" rows="3"></textarea></label>
<button type="submit">Permanently Delete Account</button>
</form></body></html>"""


@router.post("/public/account-deletion", response_class=HTMLResponse, dependencies=[Depends(rate_limit_auth)])
def public_deletion_submit(
    email: str = Form(...),
    password: str = Form(...),
    reason: str = Form(""),
    session: Session = Depends(get_session),
):
    user = session.exec(select(User).where(User.email == email.strip().lower())).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if user.account_status == "deleted":
        return "<html><body><h1>Account already deleted</h1></body></html>"
    _execute_account_deletion(session, user, reason)
    return "<html><body><h1>Account Deleted</h1><p>Your SwapNest account has been deleted and all sessions revoked.</p></body></html>"


@router.get("/public/verify-email", response_class=HTMLResponse)
def public_verify_email_form():
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SwapNest — Verify Email</title></head>
<body style="font-family:system-ui,sans-serif;max-width:520px;margin:40px auto;padding:0 16px;line-height:1.5">
<h1>Verify Your SwapNest Email</h1>
<form method="post" action="/public/verify-email">
<input type="hidden" id="tok" name="token" value="">
<button type="submit" style="padding:12px 18px;background:#6935DF;color:#fff;border:none;border-radius:8px;font-weight:600;cursor:pointer">Confirm Email Address</button>
</form>
<script>const p=new URLSearchParams(location.hash.replace(/^#/,''));document.getElementById('tok').value=p.get('token')||'';</script>
</body></html>"""


@router.post("/public/verify-email", response_class=HTMLResponse, dependencies=[Depends(rate_limit_auth)])
def public_verify_email_submit(token: str = Form(...), session: Session = Depends(get_session)):
    if not token or len(token) > 256:
        raise HTTPException(400, "Invalid verification token")
    confirm_email_verification(TokenConfirmIn(token=token), session=session)
    return "<html><body><h1>Email Verified</h1><p>Your email address is now verified. You may return to SwapNest.</p></body></html>"


@router.get("/public/reset-password", response_class=HTMLResponse)
def public_reset_password_form():
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SwapNest — Reset Password</title></head>
<body style="font-family:system-ui,sans-serif;max-width:520px;margin:40px auto;padding:0 16px;line-height:1.5">
<h1>Reset Your SwapNest Password</h1>
<form method="post" action="/public/reset-password">
<input type="hidden" id="tok" name="token" value="">
<label style="display:block;margin:12px 0">New password (8–200 chars)<br><input type="password" name="new_password" minlength="8" maxlength="200" required style="width:100%;padding:10px;margin-top:4px"></label>
<button type="submit" style="padding:12px 18px;background:#6935DF;color:#fff;border:none;border-radius:8px;font-weight:600;cursor:pointer">Set New Password</button>
</form>
<script>const p=new URLSearchParams(location.hash.replace(/^#/,''));document.getElementById('tok').value=p.get('token')||'';</script>
</body></html>"""


@router.post("/public/reset-password", response_class=HTMLResponse, dependencies=[Depends(rate_limit_auth)])
def public_reset_password_submit(
    token: str = Form(...), new_password: str = Form(...), session: Session = Depends(get_session)
):
    if not token or len(token) > 256:
        raise HTTPException(400, "Invalid reset token")
    if len(new_password) < 8 or len(new_password) > 200:
        raise HTTPException(400, "Password must be between 8 and 200 characters")
    confirm_password_reset(PasswordResetConfirmIn(token=token, new_password=new_password), session=session)
    return "<html><body><h1>Password Updated</h1><p>Your password has been updated and all prior sessions were revoked.</p></body></html>"
