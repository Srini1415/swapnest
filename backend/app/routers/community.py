import json
import re
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlmodel import Session, func, select

from ..db import IS_SQLITE, get_session
from ..models import (
    AuditEvent,
    CommunityListing,
    CommunityMessage,
    CommunityOffer,
    CommunityReview,
    MediaObject,
    User,
    UserBlock,
    utcnow,
)
from ..schemas import CommunityListingIn, CommunityListingPatch, CommunityOfferIn, MessageIn, ReviewIn
from ..security import current_user, round_coord
from ..serializers import community_listing_out, community_offer_out

router = APIRouter(prefix="/community", tags=["community"])

_SQLITE_ACCEPT_LOCK = Lock()

PROHIBITED_PATTERNS = [
    (re.compile(r"\b(venmo|zelle|cashapp|cash\s*app|paypal|cash\s+only|hourly\s+rate|\$\d+)\b", re.I), "Paid offers and money requests are not allowed in free community listings"),
    (re.compile(r"\b(lend\s+my\s+car|borrow\s+a\s+car|vehicle\s+share|rideshare|uber|lyft)\b", re.I), "Vehicle sharing and rides are excluded from this release"),
    (re.compile(r"\b(firearm|gun|weapon|ammunition|prescription\s+drug|controlled\s+substance)\b", re.I), "Restricted or hazardous items are prohibited"),
    (re.compile(r"\b(childcare|babysit|unsupervised\s+minor)\b", re.I), "Childcare and unsupervised services for minors are prohibited"),
]


def _check_content_safety(text: str) -> None:
    for pattern, reason in PROHIBITED_PATTERNS:
        if pattern.search(text):
            raise HTTPException(400, reason)


def _blocked_ids(session: Session, user_id: int) -> set[int]:
    rows = session.exec(
        select(UserBlock).where(or_(UserBlock.blocker_id == user_id, UserBlock.blocked_id == user_id))
    ).all()
    ids: set[int] = set()
    for r in rows:
        ids.add(r.blocker_id)
        ids.add(r.blocked_id)
    ids.discard(user_id)
    return ids


def _is_blocked_pair(session: Session, a: int, b: int) -> bool:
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


def _city_matches(listing_city: str, query_city: str) -> bool:
    """Match 'Charlotte, NC' against 'Charlotte' or 'Charlotte, NC', without mixing 'Portland, OR' with 'Portland, ME'."""
    lc = (listing_city or "").strip().lower()
    qc = (query_city or "").strip().lower()
    if not qc:
        return True
    if qc in lc:
        return True
    l_parts = [p.strip() for p in lc.split(",", 1)]
    q_parts = [p.strip() for p in qc.split(",", 1)]
    if l_parts[0] != q_parts[0]:
        return False
    if len(l_parts) > 1 and l_parts[1] and len(q_parts) > 1 and q_parts[1]:
        return q_parts[1] in l_parts[1] or l_parts[1] in q_parts[1]
    return True


def _max_capacity(listing: CommunityListing) -> int:
    if listing.listing_type in ("help_request", "help_offer"):
        return max(1, min(listing.help_capacity, 20))
    return 1


@router.get("/listings")
def list_community_listings(
    city: str | None = None,
    zip_code: str | None = None,
    neighborhood: str | None = None,
    listing_type: str | None = None,
    category: str | None = None,
    q: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=40, ge=1, le=100),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    blocked = _blocked_ids(session, user.id)
    stmt = (
        select(CommunityListing)
        .where(
            CommunityListing.moderation_state == "approved",
            CommunityListing.lifecycle_status.in_(["open", "partially_matched"]),
        )
        .order_by(CommunityListing.created_at.desc())
    )
    rows = session.exec(stmt).all()
    filtered = []
    for row in rows:
        if row.owner_id in blocked:
            continue
        if city and not _city_matches(row.city, city):
            continue
        if zip_code and row.zip_code != zip_code.strip():
            continue
        if neighborhood and neighborhood.lower() not in (row.neighborhood or "").lower():
            continue
        if listing_type:
            allowed_types = {t.strip() for t in listing_type.split(",") if t.strip()}
            if allowed_types and row.listing_type not in allowed_types:
                continue
        if category and row.category.lower() != category.lower():
            continue
        if q:
            needle = q.lower()
            hay = f"{row.title} {row.description} {row.neighborhood} {row.category}".lower()
            if needle not in hay:
                continue
        filtered.append(row)
    page = filtered[offset : offset + limit]
    return [community_listing_out(session, row, viewer_id=user.id) for row in page]


@router.post("/listings", status_code=201)
def create_community_listing(
    body: CommunityListingIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    if user.accepted_terms_at is None:
        raise HTTPException(400, "Please accept Terms and Safety Guidelines before posting")
    if body.idempotency_key:
        existing = session.exec(
            select(CommunityListing).where(
                CommunityListing.owner_id == user.id,
                CommunityListing.idempotency_key == body.idempotency_key,
            )
        ).first()
        if existing:
            return community_listing_out(session, existing, viewer_id=user.id)

    _check_content_safety(f"{body.title}\n{body.description}\n{body.offered_item or ''}\n{body.desired_item or ''}")
    for photo in body.photos:
        if not photo or photo.startswith(("http://", "https://")):
            continue
        media = session.exec(
            select(MediaObject).where(MediaObject.object_path == photo, MediaObject.owner_id == user.id)
        ).first()
        if not media:
            raise HTTPException(403, "Uploaded photos must belong to your account")
    capacity = body.help_capacity if body.listing_type in ("help_request", "help_offer") else 1

    listing = CommunityListing(
        owner_id=user.id,
        listing_type=body.listing_type,
        category=body.category.strip().lower(),
        title=body.title.strip(),
        description=body.description.strip(),
        city=body.city.strip(),
        zip_code=body.zip_code.strip(),
        neighborhood=body.neighborhood.strip(),
        rounded_lat=round_coord(body.rounded_lat),
        rounded_lng=round_coord(body.rounded_lng),
        schedule_note=body.schedule_note.strip(),
        duration_minutes=body.duration_minutes,
        help_capacity=capacity,
        offered_item=body.offered_item.strip() if body.offered_item else None,
        desired_item=body.desired_item.strip() if body.desired_item else None,
        photos_json=json.dumps(body.photos),
        idempotency_key=body.idempotency_key,
    )
    session.add(listing)
    session.commit()
    session.refresh(listing)
    return community_listing_out(session, listing, viewer_id=user.id)


@router.get("/listings/{listing_id}")
def get_community_listing(
    listing_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    listing = session.get(CommunityListing, listing_id)
    if not listing:
        raise HTTPException(404, "Listing not found")
    if _is_blocked_pair(session, user.id, listing.owner_id):
        raise HTTPException(404, "Listing not found")
    if listing.moderation_state != "approved" and listing.owner_id != user.id and user.role not in ("moderator", "admin"):
        raise HTTPException(404, "Listing not found")
    return community_listing_out(session, listing, viewer_id=user.id)


@router.patch("/listings/{listing_id}")
def update_community_listing(
    listing_id: str,
    body: CommunityListingPatch,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    listing = session.get(CommunityListing, listing_id)
    if not listing or listing.owner_id != user.id:
        raise HTTPException(404, "Listing not found")
    if body.title is not None:
        _check_content_safety(body.title)
        listing.title = body.title.strip()
    if body.description is not None:
        _check_content_safety(body.description)
        listing.description = body.description.strip()
    if body.neighborhood is not None:
        listing.neighborhood = body.neighborhood.strip()
    if body.schedule_note is not None:
        listing.schedule_note = body.schedule_note.strip()
    if body.lifecycle_status is not None:
        listing.lifecycle_status = body.lifecycle_status
    listing.updated_at = utcnow()
    session.add(listing)
    session.commit()
    session.refresh(listing)
    return community_listing_out(session, listing, viewer_id=user.id)


@router.get("/my-activity")
def my_community_activity(user: User = Depends(current_user), session: Session = Depends(get_session)):
    my_listings = session.exec(
        select(CommunityListing)
        .where(CommunityListing.owner_id == user.id)
        .order_by(CommunityListing.created_at.desc())
    ).all()
    my_offers = session.exec(
        select(CommunityOffer)
        .where(CommunityOffer.requester_id == user.id)
        .order_by(CommunityOffer.created_at.desc())
    ).all()
    return {
        "listings": [community_listing_out(session, row, viewer_id=user.id) for row in my_listings],
        "offers": [community_offer_out(session, row, user.id) for row in my_offers],
    }


@router.get("/my-offers")
def my_community_offers(user: User = Depends(current_user), session: Session = Depends(get_session)):
    blocked = _blocked_ids(session, user.id)
    my_listing_ids = [
        row.id
        for row in session.exec(select(CommunityListing).where(CommunityListing.owner_id == user.id)).all()
    ]
    cond = CommunityOffer.requester_id == user.id
    if my_listing_ids:
        cond = or_(cond, CommunityOffer.listing_id.in_(my_listing_ids))
    offers = session.exec(
        select(CommunityOffer).where(cond).order_by(CommunityOffer.created_at.desc())
    ).all()
    out = []
    for offer in offers:
        listing = session.get(CommunityListing, offer.listing_id)
        if not listing:
            continue
        other_id = listing.owner_id if offer.requester_id == user.id else offer.requester_id
        if other_id in blocked:
            continue
        out.append(community_offer_out(session, offer, user.id))
    return out


@router.post("/listings/{listing_id}/offers", status_code=201)
def create_offer(
    listing_id: str,
    body: CommunityOfferIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    listing = session.get(CommunityListing, listing_id)
    if not listing or listing.moderation_state != "approved":
        raise HTTPException(404, "Listing not found")
    if listing.owner_id == user.id:
        raise HTTPException(400, "Cannot respond to your own listing")
    if _is_blocked_pair(session, user.id, listing.owner_id):
        raise HTTPException(403, "Interaction is blocked")
    if listing.lifecycle_status not in ("open", "partially_matched"):
        raise HTTPException(409, "Listing is no longer accepting offers")

    if body.idempotency_key:
        existing = session.exec(
            select(CommunityOffer).where(
                CommunityOffer.listing_id == listing_id,
                CommunityOffer.requester_id == user.id,
                CommunityOffer.idempotency_key == body.idempotency_key,
            )
        ).first()
        if existing:
            return community_offer_out(session, existing, user.id)

    _check_content_safety(f"{body.message}\n{body.proposed_item or ''}")

    offer = CommunityOffer(
        listing_id=listing_id,
        requester_id=user.id,
        message=body.message.strip(),
        proposed_schedule=body.proposed_schedule.strip() if body.proposed_schedule else None,
        proposed_item=body.proposed_item.strip() if body.proposed_item else None,
        idempotency_key=body.idempotency_key,
    )
    session.add(offer)
    session.commit()
    session.refresh(offer)
    return community_offer_out(session, offer, user.id)


@router.get("/listings/{listing_id}/offers")
def list_offers_for_listing(
    listing_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    listing = session.get(CommunityListing, listing_id)
    if not listing or _is_blocked_pair(session, user.id, listing.owner_id):
        raise HTTPException(404, "Listing not found")
    if listing.owner_id == user.id:
        rows = session.exec(
            select(CommunityOffer)
            .where(CommunityOffer.listing_id == listing_id)
            .order_by(CommunityOffer.created_at.desc())
        ).all()
        return [community_offer_out(session, r, user.id) for r in rows]
    rows = session.exec(
        select(CommunityOffer).where(
            CommunityOffer.listing_id == listing_id,
            CommunityOffer.requester_id == user.id,
        )
    ).all()
    return [community_offer_out(session, r, user.id) for r in rows]


def _accept_offer_tx(session: Session, offer_id: str, user_id: int) -> CommunityOffer:
    offer = session.get(CommunityOffer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")

    if IS_SQLITE:
        listing = session.get(CommunityListing, offer.listing_id)
    else:
        listing = session.exec(
            select(CommunityListing).where(CommunityListing.id == offer.listing_id).with_for_update()
        ).first()

    if not listing:
        raise HTTPException(404, "Listing not found")
    if listing.owner_id != user_id:
        raise HTTPException(403, "Only the listing owner can accept offers")
    if listing.moderation_state != "approved":
        raise HTTPException(409, "Listing is not approved for matching")
    if _is_blocked_pair(session, user_id, offer.requester_id):
        raise HTTPException(403, "Interaction is blocked")
    if offer.status != "pending":
        raise HTTPException(409, f"Offer is already {offer.status}")
    if listing.lifecycle_status in ("matched", "completed", "canceled"):
        raise HTTPException(409, "Listing capacity is already full")

    cap = _max_capacity(listing)
    accepted_count = int(
        session.exec(
            select(func.count(CommunityOffer.id)).where(
                CommunityOffer.listing_id == listing.id,
                CommunityOffer.status.in_(["accepted", "completed"]),
            )
        ).one()
    )
    if accepted_count >= cap:
        raise HTTPException(409, "Listing capacity is already full")

    now = utcnow()
    offer.status = "accepted"
    offer.accepted_at = now
    offer.updated_at = now
    new_count = accepted_count + 1
    listing.lifecycle_status = "matched" if new_count >= cap else "partially_matched"
    listing.updated_at = now

    session.add(offer)
    session.add(listing)
    session.add(
        AuditEvent(
            actor_id=user_id,
            action="community.offer_accepted",
            target_type="community_offer",
            target_id=offer.id,
            metadata_json=json.dumps({"listing_id": listing.id, "accepted_count": new_count, "capacity": cap}),
        )
    )
    session.commit()
    session.refresh(offer)
    return offer


@router.post("/offers/{offer_id}/accept")
def accept_offer(
    offer_id: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    uid = user.id
    if IS_SQLITE:
        with _SQLITE_ACCEPT_LOCK:
            session.rollback()
            offer = _accept_offer_tx(session, offer_id, uid)
    else:
        offer = _accept_offer_tx(session, offer_id, uid)
    return community_offer_out(session, offer, uid)


@router.post("/offers/{offer_id}/decline")
def decline_offer(offer_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    offer = session.get(CommunityOffer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")
    listing = session.get(CommunityListing, offer.listing_id)
    if not listing or listing.owner_id != user.id:
        raise HTTPException(403, "Only the listing owner can decline offers")
    if offer.status != "pending":
        raise HTTPException(409, f"Offer is already {offer.status}")
    offer.status = "declined"
    offer.updated_at = utcnow()
    session.add(offer)
    session.commit()
    session.refresh(offer)
    return community_offer_out(session, offer, user.id)


@router.post("/offers/{offer_id}/withdraw")
def withdraw_offer(offer_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    offer = session.get(CommunityOffer, offer_id)
    if not offer or offer.requester_id != user.id:
        raise HTTPException(404, "Offer not found")
    if offer.status not in ("pending", "accepted"):
        raise HTTPException(409, f"Cannot withdraw {offer.status} offer")
    was_accepted = offer.status == "accepted"
    offer.status = "withdrawn"
    offer.updated_at = utcnow()
    session.add(offer)
    if was_accepted:
        listing = session.get(CommunityListing, offer.listing_id)
        if listing and listing.lifecycle_status in ("matched", "partially_matched"):
            remaining = int(
                session.exec(
                    select(func.count(CommunityOffer.id)).where(
                        CommunityOffer.listing_id == listing.id,
                        CommunityOffer.id != offer.id,
                        CommunityOffer.status.in_(["accepted", "completed"]),
                    )
                ).one()
            )
            listing.lifecycle_status = "partially_matched" if remaining > 0 else "open"
            listing.updated_at = utcnow()
            session.add(listing)
    session.commit()
    session.refresh(offer)
    return community_offer_out(session, offer, user.id)


@router.post("/offers/{offer_id}/complete")
def complete_offer(offer_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    offer = session.get(CommunityOffer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")
    listing = session.get(CommunityListing, offer.listing_id)
    if not listing or user.id not in (listing.owner_id, offer.requester_id):
        raise HTTPException(403, "Only participants can confirm completion")
    if offer.status != "accepted":
        raise HTTPException(409, "Only accepted offers can be completed")

    now = utcnow()
    if user.id == listing.owner_id:
        offer.owner_confirmed_at = now
    if user.id == offer.requester_id:
        offer.requester_confirmed_at = now
    if offer.owner_confirmed_at and offer.requester_confirmed_at:
        offer.status = "completed"
        session.add(offer)
        session.flush()
        cap = _max_capacity(listing)
        completed_count = int(
            session.exec(
                select(func.count(CommunityOffer.id)).where(
                    CommunityOffer.listing_id == listing.id,
                    CommunityOffer.status == "completed",
                )
            ).one()
        )
        if completed_count >= cap:
            listing.lifecycle_status = "completed"
            listing.updated_at = now
            session.add(listing)
    offer.updated_at = now
    session.add(offer)
    session.commit()
    session.refresh(offer)
    return community_offer_out(session, offer, user.id)


@router.post("/offers/{offer_id}/return")
def mark_loan_returned(offer_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    offer = session.get(CommunityOffer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")
    listing = session.get(CommunityListing, offer.listing_id)
    if not listing or listing.listing_type not in ("borrow", "lend"):
        raise HTTPException(400, "Loan return only applies to borrow/lend listings")
    if user.id not in (listing.owner_id, offer.requester_id):
        raise HTTPException(403, "Only participants can confirm return")
    if offer.status not in ("accepted", "completed"):
        raise HTTPException(409, "Loan must be accepted first")
    now = utcnow()
    offer.returned_at = now
    offer.owner_confirmed_at = offer.owner_confirmed_at or now
    offer.requester_confirmed_at = offer.requester_confirmed_at or now
    offer.status = "completed"
    offer.updated_at = now
    listing.lifecycle_status = "completed"
    listing.updated_at = now
    session.add(offer)
    session.add(listing)
    session.commit()
    session.refresh(offer)
    return community_offer_out(session, offer, user.id)


def _assert_offer_participant(session: Session, offer_id: str, user_id: int) -> tuple[CommunityOffer, CommunityListing]:
    offer = session.get(CommunityOffer, offer_id)
    if not offer:
        raise HTTPException(404, "Offer not found")
    listing = session.get(CommunityListing, offer.listing_id)
    if not listing or user_id not in (listing.owner_id, offer.requester_id):
        raise HTTPException(403, "Private conversation is restricted to participants")
    other_id = offer.requester_id if user_id == listing.owner_id else listing.owner_id
    if _is_blocked_pair(session, user_id, other_id):
        raise HTTPException(403, "Conversation blocked")
    return offer, listing


@router.get("/offers/{offer_id}/messages")
def list_offer_messages(offer_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    _assert_offer_participant(session, offer_id, user.id)
    rows = session.exec(
        select(CommunityMessage)
        .where(CommunityMessage.offer_id == offer_id)
        .order_by(CommunityMessage.created_at)
    ).all()
    out = []
    for m in rows:
        sender = session.get(User, m.sender_id)
        out.append(
            {
                "id": m.id,
                "offer_id": m.offer_id,
                "sender_id": m.sender_id,
                "sender_name": sender.name if sender else "Member",
                "body": m.body,
                "created_at": m.created_at.isoformat(),
            }
        )
    return out


@router.post("/offers/{offer_id}/messages", status_code=201)
def send_offer_message(
    offer_id: str,
    body: MessageIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    _assert_offer_participant(session, offer_id, user.id)
    msg = CommunityMessage(offer_id=offer_id, sender_id=user.id, body=body.body.strip())
    session.add(msg)
    session.commit()
    session.refresh(msg)
    return {
        "id": msg.id,
        "offer_id": msg.offer_id,
        "sender_id": msg.sender_id,
        "sender_name": user.name,
        "body": msg.body,
        "created_at": msg.created_at.isoformat(),
    }


@router.post("/offers/{offer_id}/reviews", status_code=201)
def review_community_offer(
    offer_id: str,
    body: ReviewIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    offer, listing = _assert_offer_participant(session, offer_id, user.id)
    if offer.status != "completed":
        raise HTTPException(409, "Reviews are only allowed after completion")
    existing = session.exec(
        select(CommunityReview).where(CommunityReview.offer_id == offer_id, CommunityReview.reviewer_id == user.id)
    ).first()
    if existing:
        raise HTTPException(409, "You already reviewed this exchange")
    recipient_id = offer.requester_id if user.id == listing.owner_id else listing.owner_id
    rev = CommunityReview(
        offer_id=offer_id,
        reviewer_id=user.id,
        recipient_id=recipient_id,
        rating=body.rating,
        body=body.body.strip(),
    )
    session.add(rev)
    session.commit()
    session.refresh(rev)
    return {
        "id": rev.id,
        "offer_id": rev.offer_id,
        "reviewer_id": rev.reviewer_id,
        "recipient_id": rev.recipient_id,
        "rating": rev.rating,
        "body": rev.body,
        "created_at": rev.created_at.isoformat(),
    }
