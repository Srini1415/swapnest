from sqlmodel import Session, func, select

from .models import Availability, Circle, CircleMember, Home, Review, Swap, User


def rating_for_user(session: Session, user_id: int) -> tuple[float | None, int]:
    avg, count = session.exec(
        select(func.avg(Review.rating), func.count(Review.id)).where(Review.target_user_id == user_id)
    ).one()
    return (round(float(avg), 1) if avg is not None else None), int(count)


def rating_for_home(session: Session, home_id: int) -> tuple[float | None, int]:
    avg, count = session.exec(
        select(func.avg(Review.rating), func.count(Review.id)).where(Review.home_id == home_id)
    ).one()
    return (round(float(avg), 1) if avg is not None else None), int(count)


def user_circles(session: Session, user_id: int) -> list[dict]:
    rows = session.exec(
        select(Circle).join(CircleMember, CircleMember.circle_id == Circle.id).where(CircleMember.user_id == user_id)
    ).all()
    return [{"id": c.id, "name": c.name, "private": c.private} for c in rows]


def user_public(session: Session, user: User) -> dict:
    rating, count = rating_for_user(session, user.id)
    completed = session.exec(
        select(func.count(Swap.id)).where(
            ((Swap.guest_id == user.id) | (Swap.host_id == user.id)) & (Swap.status == "completed")
        )
    ).one()
    return {
        "id": user.id,
        "name": user.name,
        "bio": user.bio,
        "avatar_url": user.avatar_url,
        "city": user.city,
        "verified": user.verified,
        "rating": rating,
        "review_count": count,
        "completed_swaps": int(completed),
        "circles": user_circles(session, user.id),
        "member_since": user.created_at.date().isoformat(),
    }


def user_private(session: Session, user: User) -> dict:
    data = user_public(session, user)
    data.update({"email": user.email, "credits": user.credits, "accepted_terms": user.accepted_terms_at is not None})
    return data


def availability_out(a: Availability) -> dict:
    return {"id": a.id, "start": a.start.isoformat(), "end": a.end.isoformat(), "min_nights": a.min_nights}


def home_out(session: Session, home: Home, owner: bool = True) -> dict:
    rating, count = rating_for_home(session, home.id)
    avail = session.exec(select(Availability).where(Availability.home_id == home.id).order_by(Availability.start)).all()
    data = {
        "id": home.id,
        "owner_id": home.owner_id,
        "title": home.title,
        "description": home.description,
        "city": home.city,
        "state": home.state,
        "bedrooms": home.bedrooms,
        "bathrooms": home.bathrooms,
        "sleeps": home.sleeps,
        "credits_per_night": home.credits_per_night,
        "photos": home.photos,
        "amenities": home.amenities,
        "house_rules": home.house_rules,
        "house_rules_note": home.house_rules_note,
        "car_included": home.car_included,
        "pet_care": home.pet_care,
        "insured": home.insured,
        "active": home.active,
        "rating": rating,
        "review_count": count,
        "availability": [availability_out(a) for a in avail],
    }
    if owner:
        data["owner"] = user_public(session, session.get(User, home.owner_id))
    return data


def home_brief(session: Session, home: Home) -> dict:
    rating, count = rating_for_home(session, home.id)
    owner = session.get(User, home.owner_id)
    return {
        "id": home.id,
        "title": home.title,
        "city": home.city,
        "state": home.state,
        "photo": home.photos[0] if home.photos else None,
        "bedrooms": home.bedrooms,
        "bathrooms": home.bathrooms,
        "sleeps": home.sleeps,
        "credits_per_night": home.credits_per_night,
        "car_included": home.car_included,
        "pet_care": home.pet_care,
        "rating": rating,
        "review_count": count,
        "owner": {"id": owner.id, "name": owner.name, "avatar_url": owner.avatar_url, "verified": owner.verified},
    }


def swap_out(session: Session, swap: Swap, viewer_id: int) -> dict:
    home = session.get(Home, swap.home_id)
    guest = session.get(User, swap.guest_id)
    host = session.get(User, swap.host_id)
    my_review = session.exec(
        select(Review).where(Review.swap_id == swap.id, Review.author_id == viewer_id)
    ).first()
    return {
        "id": swap.id,
        "status": swap.status,
        "role": "guest" if viewer_id == swap.guest_id else "host",
        "start": swap.start.isoformat(),
        "end": swap.end.isoformat(),
        "nights": swap.nights,
        "credits": swap.credits,
        "note": swap.note,
        "chain_id": swap.chain_id,
        "guest_signed": swap.guest_signed,
        "host_signed": swap.host_signed,
        "checkin_done": swap.checkin_done,
        "checkout_done": swap.checkout_done,
        "cancelled_by": swap.cancelled_by,
        "refund": swap.refund,
        "reviewed": my_review is not None,
        "created_at": swap.created_at.isoformat(),
        "home": home_brief(session, home),
        "house_rules": home.house_rules,
        "house_rules_note": home.house_rules_note,
        "guest": {"id": guest.id, "name": guest.name, "avatar_url": guest.avatar_url, "verified": guest.verified},
        "host": {"id": host.id, "name": host.name, "avatar_url": host.avatar_url, "verified": host.verified},
    }
