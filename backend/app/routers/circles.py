import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, func, select

from ..db import get_session
from ..models import Circle, CircleMember, Home, User
from ..schemas import CircleIn, JoinCircleIn
from ..security import current_user

router = APIRouter(tags=["circles"])


def _circle_out(session: Session, c: Circle, user: User) -> dict:
    member_ids = session.exec(select(CircleMember.user_id).where(CircleMember.circle_id == c.id)).all()
    homes = session.exec(
        select(func.count(Home.id)).where(Home.owner_id.in_(member_ids), Home.active == True)  # type: ignore[attr-defined]  # noqa: E712
    ).one() if member_ids else 0
    is_member = user.id in member_ids
    data = {
        "id": c.id,
        "name": c.name,
        "description": c.description,
        "private": c.private,
        "member_count": len(member_ids),
        "home_count": int(homes),
        "is_member": is_member,
    }
    if is_member and c.private:
        data["join_code"] = c.join_code
    return data


@router.get("/circles")
def list_circles(user: User = Depends(current_user), session: Session = Depends(get_session)):
    mine = set(session.exec(select(CircleMember.circle_id).where(CircleMember.user_id == user.id)).all())
    circles = session.exec(select(Circle).order_by(Circle.id)).all()
    return [_circle_out(session, c, user) for c in circles if not c.private or c.id in mine]


@router.post("/circles")
def create_circle(data: CircleIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    c = Circle(
        name=data.name.strip(),
        description=data.description.strip(),
        private=data.private,
        join_code=secrets.token_hex(3).upper() if data.private else "",
        created_by=user.id,
    )
    session.add(c)
    session.commit()
    session.refresh(c)
    session.add(CircleMember(circle_id=c.id, user_id=user.id))
    session.commit()
    return _circle_out(session, c, user)


@router.post("/circles/join")
def join_by_code(data: JoinCircleIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    c = session.exec(select(Circle).where(Circle.join_code == data.join_code.strip().upper())).first()
    if not c or not data.join_code.strip():
        raise HTTPException(404, "No circle with that invite code")
    return _join(session, c, user)


@router.post("/circles/{circle_id}/join")
def join(circle_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    c = session.get(Circle, circle_id)
    if not c or c.private:
        raise HTTPException(404, "Circle not found; private circles need an invite code")
    return _join(session, c, user)


def _join(session: Session, c: Circle, user: User) -> dict:
    if not session.get(CircleMember, (c.id, user.id)):
        session.add(CircleMember(circle_id=c.id, user_id=user.id))
        session.commit()
    return _circle_out(session, c, user)


@router.post("/circles/{circle_id}/leave")
def leave(circle_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    m = session.get(CircleMember, (circle_id, user.id))
    if m:
        session.delete(m)
        session.commit()
    c = session.get(Circle, circle_id)
    if not c:
        raise HTTPException(404, "Circle not found")
    return _circle_out(session, c, user)
