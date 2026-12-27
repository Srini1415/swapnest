from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from .. import matching
from ..db import get_session
from ..models import User, Wish
from ..schemas import WishIn
from ..security import current_user
from ..serializers import home_brief

router = APIRouter(tags=["matches"])


def _wish_out(w: Wish) -> dict:
    return {"id": w.id, "city": w.city, "nights": w.nights, "earliest": w.earliest.isoformat(), "latest": w.latest.isoformat()}


@router.get("/wishes")
def list_wishes(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return [_wish_out(w) for w in session.exec(select(Wish).where(Wish.user_id == user.id).order_by(Wish.earliest)).all()]


@router.post("/wishes")
def add_wish(data: WishIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if (data.latest - data.earliest).days < data.nights:
        raise HTTPException(400, "Your window is shorter than the number of nights")
    w = Wish(user_id=user.id, **data.model_dump())
    session.add(w)
    session.commit()
    session.refresh(w)
    return _wish_out(w)


@router.delete("/wishes/{wish_id}")
def delete_wish(wish_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    w = session.get(Wish, wish_id)
    if not w or w.user_id != user.id:
        raise HTTPException(404, "Trip not found")
    session.delete(w)
    session.commit()
    return {"ok": True}


@router.get("/chains")
def chains(user: User = Depends(current_user), session: Session = Depends(get_session)):
    out = []
    for chain in matching.find_chains(session, user):
        out.append(
            {
                "size": len(chain),
                "steps": [
                    {
                        "guest": {"id": e.guest.id, "name": e.guest.name, "avatar_url": e.guest.avatar_url},
                        "host": {"id": e.host.id, "name": e.host.name, "avatar_url": e.host.avatar_url},
                        "home": home_brief(session, e.home),
                        "start": e.start.isoformat(),
                        "end": e.end.isoformat(),
                        "nights": (e.end - e.start).days,
                    }
                    for e in chain
                ],
            }
        )
    return out
