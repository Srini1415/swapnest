import os

from sqlmodel import Session, func, select

from .models import (
    Availability,
    Circle,
    CircleMember,
    CommunityListing,
    CommunityOffer,
    CommunityReview,
    Home,
    ListingComment,
    ListingLike,
    MediaObject,
    Review,
    SavedItem,
    Swap,
    User,
    VerificationSignal,
    utcnow,
)
from .storage import get_storage_client

SIGNAL_META = {
    "email_verified": ("Email verified", "Confirms control of the account email address."),
    "phone_verified": ("Phone verified", "Confirms control of a phone number via OTP challenge."),
    "linkedin_connected": ("LinkedIn connected", "Optional LinkedIn OIDC connection, not government ID."),
}


def provider_configured(signal_type: str) -> bool:
    if signal_type == "email_verified":
        return bool(os.getenv("SMTP_HOST"))
    if signal_type == "phone_verified":
        return bool(os.getenv("SMS_PROVIDER_KEY"))
    if signal_type == "linkedin_connected":
        return bool(os.getenv("LINKEDIN_CLIENT_ID") and os.getenv("LINKEDIN_CLIENT_SECRET"))
    return False


def serialize_signals(session: Session, user_id: int, include_unconfigured: bool = False) -> list[dict]:
    rows = {
        s.signal_type: s
        for s in session.exec(select(VerificationSignal).where(VerificationSignal.user_id == user_id)).all()
    }
    out: list[dict] = []
    for sig_type, (label, scope) in SIGNAL_META.items():
        configured = provider_configured(sig_type)
        row = rows.get(sig_type)
        if row:
            out.append(
                {
                    "signal_type": sig_type,
                    "label": label,
                    "scope": scope,
                    "status": row.status,
                    "verified_at": row.verified_at.isoformat() if row.verified_at else None,
                    "provider_configured": configured,
                }
            )
        elif include_unconfigured:
            out.append(
                {
                    "signal_type": sig_type,
                    "label": label,
                    "scope": scope,
                    "status": "unavailable" if not configured else "pending",
                    "verified_at": None,
                    "provider_configured": configured,
                }
            )
    return out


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


def user_circles(session: Session, user_id: int, include_private: bool = False) -> list[dict]:
    stmt = select(Circle).join(CircleMember, CircleMember.circle_id == Circle.id).where(CircleMember.user_id == user_id)
    if not include_private:
        stmt = stmt.where(Circle.private == False)  # noqa: E712
    rows = session.exec(stmt).all()
    return [{"id": c.id, "name": c.name, "private": c.private} for c in rows]


def trust_summary_for_user(session: Session, user: User) -> dict:
    email_sig = session.exec(
        select(VerificationSignal).where(
            VerificationSignal.user_id == user.id,
            VerificationSignal.signal_type == "email_verified",
            VerificationSignal.status == "verified",
        )
    ).first()
    comm_avg, comm_count = session.exec(
        select(func.avg(CommunityReview.rating), func.count(CommunityReview.id)).where(
            CommunityReview.recipient_id == user.id
        )
    ).one()
    active_homes = session.exec(
        select(func.count(Home.id)).where(Home.owner_id == user.id, Home.active == True)  # noqa: E712
    ).one()
    created = user.created_at
    now = utcnow()
    age_days = max(0, (now.date() - created.date()).days) if created else 0
    return {
        "email_verified": email_sig is not None,
        "account_age_days": age_days,
        "active_homes": int(active_homes),
        "community_rating": round(float(comm_avg), 1) if comm_avg is not None else None,
        "community_review_count": int(comm_count),
        "external_providers_configured": {
            "email_smtp": provider_configured("email_verified"),
            "sms_otp": provider_configured("phone_verified"),
            "linkedin_oidc": provider_configured("linkedin_connected"),
        },
    }


def user_public(session: Session, user: User) -> dict:
    rating, count = rating_for_user(session, user.id)
    completed = session.exec(
        select(func.count(Swap.id)).where(
            ((Swap.guest_id == user.id) | (Swap.host_id == user.id)) & (Swap.status == "completed")
        )
    ).one()
    comm_completed = session.exec(
        select(func.count(CommunityOffer.id)).where(
            (CommunityOffer.requester_id == user.id) & (CommunityOffer.status == "completed")
        )
    ).one()
    return {
        "id": user.id,
        "name": user.name,
        "bio": user.bio,
        "avatar_url": user.avatar_url,
        "city": user.city,
        "neighborhood": user.neighborhood,
        "verified": user.verified,
        "rating": rating,
        "review_count": count,
        "completed_swaps": int(completed),
        "completed_community": int(comm_completed),
        "circles": user_circles(session, user.id),
        "verification_signals": serialize_signals(session, user.id, include_unconfigured=False),
        "trust_summary": trust_summary_for_user(session, user),
        "member_since": user.created_at.date().isoformat(),
    }


def user_private(session: Session, user: User) -> dict:
    data = user_public(session, user)
    data.update(
        {
            "email": user.email,
            "zip_code": user.zip_code,
            "credits": user.credits,
            "role": user.role,
            "account_status": user.account_status,
            "accepted_terms": user.accepted_terms_at is not None,
            "circles": user_circles(session, user.id, include_private=True),
            "verification_signals": serialize_signals(session, user.id, include_unconfigured=True),
        }
    )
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


def community_listing_out(session: Session, listing: CommunityListing, viewer_id: int | None = None) -> dict:
    owner = session.get(User, listing.owner_id)
    accepted_count = session.exec(
        select(func.count(CommunityOffer.id)).where(
            CommunityOffer.listing_id == listing.id,
            CommunityOffer.status.in_(["accepted", "completed"]),
        )
    ).one()
    like_count = session.exec(
        select(func.count(ListingLike.id)).where(
            ListingLike.target_type == "community",
            ListingLike.target_id == listing.id,
        )
    ).one()
    comment_count = session.exec(
        select(func.count(ListingComment.id)).where(
            ListingComment.target_type == "community",
            ListingComment.target_id == listing.id,
        )
    ).one()
    liked_by_me = False
    saved_by_me = False
    if viewer_id is not None:
        liked_by_me = (
            session.exec(
                select(ListingLike).where(
                    ListingLike.user_id == viewer_id,
                    ListingLike.target_type == "community",
                    ListingLike.target_id == listing.id,
                )
            ).first()
            is not None
        )
        saved_by_me = (
            session.exec(
                select(SavedItem).where(
                    SavedItem.user_id == viewer_id,
                    SavedItem.target_type == "community",
                    SavedItem.target_id == listing.id,
                )
            ).first()
            is not None
        )
    resolved_photos: list[str] = []
    storage = None
    for p in listing.photos:
        if not p:
            continue
        if p.startswith(("http://", "https://", "/")):
            resolved_photos.append(p)
        else:
            media = session.exec(
                select(MediaObject).where(
                    MediaObject.object_path == p,
                    MediaObject.owner_id == listing.owner_id,
                )
            ).first()
            if not media:
                continue
            try:
                if storage is None:
                    storage = get_storage_client()
                resolved_photos.append(storage.create_signed_url(p).signed_url)
            except Exception:
                continue
    return {
        "id": listing.id,
        "owner_id": listing.owner_id,
        "listing_type": listing.listing_type,
        "category": listing.category,
        "title": listing.title,
        "description": listing.description,
        "city": listing.city,
        "zip_code": listing.zip_code,
        "neighborhood": listing.neighborhood,
        "schedule_note": listing.schedule_note,
        "duration_minutes": listing.duration_minutes,
        "help_capacity": listing.help_capacity,
        "accepted_count": int(accepted_count),
        "like_count": int(like_count),
        "comment_count": int(comment_count),
        "liked_by_me": liked_by_me,
        "saved_by_me": saved_by_me,
        "offered_item": listing.offered_item,
        "desired_item": listing.desired_item,
        "photos": resolved_photos,
        "moderation_state": listing.moderation_state,
        "lifecycle_status": listing.lifecycle_status,
        "free_only": True,
        "created_at": listing.created_at.isoformat(),
        "owner": {
            "id": owner.id,
            "name": owner.name,
            "avatar_url": owner.avatar_url,
            "neighborhood": owner.neighborhood,
            "city": owner.city,
            "verified": owner.verified,
        },
    }


def community_offer_out(session: Session, offer: CommunityOffer, viewer_id: int) -> dict:
    requester = session.get(User, offer.requester_id)
    listing = session.get(CommunityListing, offer.listing_id)
    my_review = session.exec(
        select(CommunityReview).where(CommunityReview.offer_id == offer.id, CommunityReview.reviewer_id == viewer_id)
    ).first()
    return {
        "id": offer.id,
        "listing_id": offer.listing_id,
        "listing_title": listing.title if listing else "",
        "listing_type": listing.listing_type if listing else "",
        "owner_id": listing.owner_id if listing else None,
        "requester_id": offer.requester_id,
        "requester": {"id": requester.id, "name": requester.name, "avatar_url": requester.avatar_url},
        "message": offer.message,
        "proposed_schedule": offer.proposed_schedule,
        "proposed_item": offer.proposed_item,
        "status": offer.status,
        "accepted_at": offer.accepted_at.isoformat() if offer.accepted_at else None,
        "owner_confirmed": offer.owner_confirmed_at is not None,
        "requester_confirmed": offer.requester_confirmed_at is not None,
        "returned": offer.returned_at is not None,
        "reviewed": my_review is not None,
        "created_at": offer.created_at.isoformat(),
    }
