import json

from fastapi import APIRouter, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import or_
from sqlmodel import Session, select

from ..db import get_session
from ..models import (
    AuditEvent,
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
from ..schemas import DeletionRequestIn, LoginIn, ProfileIn, SignupIn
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
    media_failed = False
    media_rows = session.exec(select(MediaObject).where(MediaObject.owner_id == user.id)).all()
    storage = get_storage_client()
    for m in media_rows:
        try:
            storage.delete(m.object_path)
            session.delete(m)
        except Exception:
            media_failed = True

    req = DeletionRequest(
        user_id=user.id,
        status="processing" if media_failed else "completed",
        reason=reason.strip(),
    )
    session.add(req)

    # Deactivate user's home-exchange listings and cancel pending swaps
    homes = session.exec(select(Home).where(Home.owner_id == user.id)).all()
    for h in homes:
        h.active = False
        session.add(h)

    pending_swaps = session.exec(
        select(Swap).where(
            or_(Swap.host_id == user.id, Swap.guest_id == user.id),
            Swap.status == "pending",
        )
    ).all()
    for sw in pending_swaps:
        sw.status = "cancelled"
        sw.cancelled_by = user.id
        session.add(sw)

    # Cancel active community listings
    listings = session.exec(select(CommunityListing).where(CommunityListing.owner_id == user.id)).all()
    for lst in listings:
        lst.lifecycle_status = "canceled"
        lst.updated_at = utcnow()
        session.add(lst)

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
