import json
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from .. import matching
from ..db import get_session
from ..models import Availability, Home, Review, User
from ..schemas import AvailabilityIn, HomeIn, HomePatch
from ..security import current_user
from ..serializers import home_brief, home_out, user_public

router = APIRouter(tags=["homes"])


def _own_home(session: Session, home_id: int, user: User) -> Home:
    home = session.get(Home, home_id)
    if not home:
        raise HTTPException(404, "Home not found")
    if home.owner_id != user.id:
        raise HTTPException(403, "Only the owner can change this home")
    return home


def _check_window(a: AvailabilityIn) -> None:
    if a.end <= a.start:
        raise HTTPException(400, "Away window must end after it starts")
    if (a.end - a.start).days < a.min_nights:
        raise HTTPException(400, "Away window is shorter than the minimum stay")


@router.post("/homes")
def create_home(data: HomeIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    for a in data.availability:
        _check_window(a)
    home = Home(
        owner_id=user.id,
        title=data.title.strip(),
        description=data.description.strip(),
        city=data.city.strip(),
        state=data.state.strip().upper(),
        bedrooms=data.bedrooms,
        bathrooms=data.bathrooms,
        sleeps=data.sleeps,
        credits_per_night=data.credits_per_night,
        photos_json=json.dumps(data.photos),
        amenities_json=json.dumps(data.amenities),
        house_rules_json=data.house_rules.model_dump_json(),
        house_rules_note=data.house_rules_note.strip(),
        car_included=data.car_included,
        pet_care=data.pet_care,
        insured=data.insured,
    )
    session.add(home)
    session.commit()
    session.refresh(home)
    for a in data.availability:
        session.add(Availability(home_id=home.id, **a.model_dump()))
    session.commit()
    return home_out(session, home)


@router.get("/homes/mine")
def my_homes(user: User = Depends(current_user), session: Session = Depends(get_session)):
    homes = session.exec(select(Home).where(Home.owner_id == user.id).order_by(Home.id)).all()
    return [home_out(session, h, owner=False) for h in homes]


@router.get("/homes/{home_id}")
def get_home(home_id: int, session: Session = Depends(get_session), _: User = Depends(current_user)):
    home = session.get(Home, home_id)
    if not home:
        raise HTTPException(404, "Home not found")
    data = home_out(session, home)
    reviews = session.exec(select(Review).where(Review.home_id == home_id).order_by(Review.created_at.desc())).all()
    data["reviews"] = [
        {
            "id": r.id,
            "rating": r.rating,
            "body": r.body,
            "created_at": r.created_at.isoformat(),
            "author": {
                "id": r.author_id,
                "name": session.get(User, r.author_id).name,
                "avatar_url": session.get(User, r.author_id).avatar_url,
            },
        }
        for r in reviews
    ]
    return data


@router.patch("/homes/{home_id}")
def update_home(home_id: int, data: HomePatch, user: User = Depends(current_user), session: Session = Depends(get_session)):
    home = _own_home(session, home_id, user)
    patch = data.model_dump(exclude_none=True)
    for key in ("photos", "amenities"):
        if key in patch:
            setattr(home, f"{key}_json", json.dumps(patch.pop(key)))
    if "house_rules" in patch:
        home.house_rules_json = json.dumps(patch.pop("house_rules"))
    for key, value in patch.items():
        setattr(home, key, value)
    session.add(home)
    session.commit()
    session.refresh(home)
    return home_out(session, home)


@router.post("/homes/{home_id}/availability")
def add_availability(
    home_id: int, data: AvailabilityIn, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    home = _own_home(session, home_id, user)
    _check_window(data)
    session.add(Availability(home_id=home.id, **data.model_dump()))
    session.commit()
    return home_out(session, home)


@router.delete("/homes/{home_id}/availability/{availability_id}")
def remove_availability(
    home_id: int, availability_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    home = _own_home(session, home_id, user)
    a = session.get(Availability, availability_id)
    if not a or a.home_id != home.id:
        raise HTTPException(404, "Window not found")
    session.delete(a)
    session.commit()
    return home_out(session, home)


@router.get("/search")
def search(
    city: str | None = None,
    nights: int | None = Query(None, ge=1, le=60),
    earliest: date | None = None,
    latest: date | None = None,
    circle_id: int | None = None,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    earliest = earliest or date.today()
    latest = latest or earliest + timedelta(days=180)
    results = matching.search(
        session, city=city, nights=nights, earliest=earliest, latest=latest, exclude_user=user.id, circle_id=circle_id
    )
    return [
        {
            "home": home_brief(session, home),
            "start": start.isoformat(),
            "end": end.isoformat(),
            "nights": (end - start).days,
            "total_credits": (end - start).days * home.credits_per_night,
        }
        for home, start, end in results
    ]


@router.get("/cities")
def cities(session: Session = Depends(get_session)):
    rows = session.exec(select(Home.city, Home.state).where(Home.active == True).distinct()).all()  # noqa: E712
    return sorted({f"{c}, {s}" if s else c for c, s in rows})


@router.get("/users/{user_id}")
def get_user(user_id: int, session: Session = Depends(get_session), _: User = Depends(current_user)):
    u = session.get(User, user_id)
    if not u:
        raise HTTPException(404, "Member not found")
    data = user_public(session, u)
    homes = session.exec(select(Home).where(Home.owner_id == u.id, Home.active == True)).all()  # noqa: E712
    data["homes"] = [home_brief(session, h) for h in homes]
    reviews = session.exec(select(Review).where(Review.target_user_id == u.id).order_by(Review.created_at.desc())).all()
    data["reviews"] = [
        {"id": r.id, "rating": r.rating, "body": r.body, "author_name": session.get(User, r.author_id).name}
        for r in reviews
    ]
    return data
