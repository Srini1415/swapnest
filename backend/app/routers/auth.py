import json
import re

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, or_, select

from ..db import get_session
from ..models import (
    AccountStatus,
    AuditEvent,
    Block,
    DeletionRequest,
    DeletionStatus,
    Profile,
    SignalStatus,
    SignalType,
    VerificationSignal,
    utcnow,
)
from ..policies import PRIVACY_VERSION, TERMS_VERSION
from ..schemas import DeletionRequestIn, LoginIn, ProfileUpdateIn, SignupIn
from ..security import (
    create_token,
    current_user,
    hash_password,
    rate_limit_auth,
    require_moderator,
    round_coord,
    verify_password,
)
from ..serializers import profile_private, profile_public, serialize_signals

router = APIRouter(tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _is_blocked_between(session: Session, user_a: str, user_b: str) -> bool:
    row = session.exec(
        select(Block).where(
            or_(
                (Block.blocker_id == user_a) & (Block.blocked_id == user_b),
                (Block.blocker_id == user_b) & (Block.blocked_id == user_a),
            )
        )
    ).first()
    return row is not None


@router.post("/auth/signup", dependencies=[Depends(rate_limit_auth)])
def signup(data: SignupIn, session: Session = Depends(get_session)):
    if not data.accept_terms:
        raise HTTPException(400, "Please accept the Terms of Service and Community Rules")
    if not data.is_adult:
        raise HTTPException(400, "You must confirm you are at least 18 years old for the pilot")
    email = data.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(400, "Enter a valid email address")
    if session.exec(select(Profile).where(Profile.email == email)).first():
        raise HTTPException(409, "An account with this email already exists")

    now = utcnow()
    user = Profile(
        display_name=data.display_name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        city=data.city.strip() or "Charlotte, NC",
        zip_code=data.zip_code.strip(),
        neighborhood=data.neighborhood.strip(),
        is_adult_confirmed=True,
        consent_terms_version=TERMS_VERSION,
        consent_privacy_version=PRIVACY_VERSION,
        accepted_terms_at=now,
    )
    session.add(user)
    session.flush()

    session.add(
        VerificationSignal(
            user_id=user.id,
            signal_type=SignalType.email_verified,
            status=SignalStatus.pending,
            issuer="swapnest-auth",
        )
    )
    session.add(
        AuditEvent(
            actor_id=user.id,
            action="account.signup",
            target_type="profile",
            target_id=user.id,
            metadata_json=json.dumps({"terms_version": TERMS_VERSION}),
        )
    )
    session.commit()
    session.refresh(user)
    return {"token": create_token(user.id), "user": profile_private(session, user)}


@router.post("/auth/login", dependencies=[Depends(rate_limit_auth)])
def login(data: LoginIn, session: Session = Depends(get_session)):
    user = session.exec(select(Profile).where(Profile.email == data.email.strip().lower())).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    if user.account_status in (AccountStatus.suspended, AccountStatus.deleted):
        raise HTTPException(403, "Account is not active")
    return {"token": create_token(user.id), "user": profile_private(session, user)}


@router.get("/me")
def me(user: Profile = Depends(current_user), session: Session = Depends(get_session)):
    return profile_private(session, user)


@router.patch("/me")
def update_me(
    data: ProfileUpdateIn,
    user: Profile = Depends(current_user),
    session: Session = Depends(get_session),
):
    updates = data.model_dump(exclude_none=True)
    if "rounded_lat" in updates:
        updates["rounded_lat"] = round_coord(updates["rounded_lat"])
    if "rounded_lng" in updates:
        updates["rounded_lng"] = round_coord(updates["rounded_lng"])
    for key, value in updates.items():
        setattr(user, key, value.strip() if isinstance(value, str) else value)
    user.updated_at = utcnow()
    session.add(user)
    session.commit()
    session.refresh(user)
    return profile_private(session, user)


@router.get("/me/verification-signals")
def my_verification_signals(user: Profile = Depends(current_user), session: Session = Depends(get_session)):
    return {"signals": serialize_signals(session, user.id, include_unconfigured=True)}


@router.post("/me/deletion-requests")
def request_account_deletion(
    data: DeletionRequestIn,
    user: Profile = Depends(current_user),
    session: Session = Depends(get_session),
):
    existing = session.exec(
        select(DeletionRequest).where(
            DeletionRequest.user_id == user.id,
            DeletionRequest.status.in_([DeletionStatus.requested, DeletionStatus.processing]),
        )
    ).first()
    if existing:
        return {
            "id": existing.id,
            "status": existing.status.value,
            "created_at": existing.created_at.isoformat(),
        }
    req = DeletionRequest(user_id=user.id, reason=data.reason.strip())
    session.add(req)
    session.flush()
    session.add(
        AuditEvent(
            actor_id=user.id,
            action="account.deletion_requested",
            target_type="deletion_request",
            target_id=req.id,
            metadata_json=json.dumps({"status": req.status.value}),
        )
    )
    session.commit()
    session.refresh(req)
    return {
        "id": req.id,
        "status": req.status.value,
        "created_at": req.created_at.isoformat(),
    }


@router.get("/me/deletion-requests")
def list_my_deletion_requests(user: Profile = Depends(current_user), session: Session = Depends(get_session)):
    rows = session.exec(
        select(DeletionRequest)
        .where(DeletionRequest.user_id == user.id)
        .order_by(DeletionRequest.created_at.desc())
    ).all()
    return {
        "requests": [
            {
                "id": r.id,
                "status": r.status.value,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/profiles/{user_id}")
def get_public_profile(
    user_id: str,
    viewer: Profile = Depends(current_user),
    session: Session = Depends(get_session),
):
    target = session.get(Profile, user_id)
    if target is None or target.account_status in (AccountStatus.suspended, AccountStatus.deleted):
        raise HTTPException(404, "Profile not found")
    if viewer.id != target.id and _is_blocked_between(session, viewer.id, target.id):
        raise HTTPException(404, "Profile not found")
    return profile_public(session, target)


@router.get("/admin/audit-events")
def list_audit_events(
    _: Profile = Depends(require_moderator),
    session: Session = Depends(get_session),
):
    rows = session.exec(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(50)).all()
    return {
        "events": [
            {
                "id": e.id,
                "actor_id": e.actor_id,
                "action": e.action,
                "target_type": e.target_type,
                "target_id": e.target_id,
                "created_at": e.created_at.isoformat(),
            }
            for e in rows
        ]
    }
