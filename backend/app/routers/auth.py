from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from ..db import get_session
from ..models import CreditTxn, User, utcnow
from ..schemas import LoginIn, ProfileIn, SignupIn
from ..security import create_token, current_user, hash_password, verify_password
from ..serializers import user_private

router = APIRouter(tags=["auth"])


@router.post("/auth/signup")
def signup(data: SignupIn, session: Session = Depends(get_session)):
    if not data.accept_terms:
        raise HTTPException(400, "Please accept the Terms of Service and Community Rules")
    email = data.email.strip().lower()
    if "@" not in email:
        raise HTTPException(400, "Enter a valid email")
    if session.exec(select(User).where(User.email == email)).first():
        raise HTTPException(409, "An account with this email already exists")
    user = User(
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        city=data.city.strip(),
        accepted_terms_at=utcnow(),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    session.add(CreditTxn(user_id=user.id, amount=user.credits, reason="Welcome credits"))
    session.commit()
    return {"token": create_token(user.id), "user": user_private(session, user)}


@router.post("/auth/login")
def login(data: LoginIn, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == data.email.strip().lower())).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": create_token(user.id), "user": user_private(session, user)}


@router.get("/me")
def me(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return user_private(session, user)


@router.patch("/me")
def update_me(data: ProfileIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    for key, value in data.model_dump(exclude_none=True).items():
        setattr(user, key, value.strip() if isinstance(value, str) else value)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user_private(session, user)


@router.post("/me/verify")
def verify_me(user: User = Depends(current_user), session: Session = Depends(get_session)):
    """Placeholder for a real ID-verification provider (e.g. Stripe Identity)."""
    user.verified = True
    session.add(user)
    session.commit()
    return user_private(session, user)


@router.get("/me/credits")
def my_credits(user: User = Depends(current_user), session: Session = Depends(get_session)):
    rows = session.exec(
        select(CreditTxn).where(CreditTxn.user_id == user.id).order_by(CreditTxn.created_at.desc(), CreditTxn.id.desc())
    ).all()
    return {
        "balance": user.credits,
        "transactions": [
            {"id": t.id, "amount": t.amount, "reason": t.reason, "swap_id": t.swap_id, "created_at": t.created_at.isoformat()}
            for t in rows
        ],
    }
