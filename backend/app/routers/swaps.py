import os
import threading
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlmodel import Session, select

from .. import matching
from ..db import get_session
from ..models import CreditTxn, Home, Message, Report, Review, Swap, User, UserBlock
from ..policy import HOST_CANCEL_PENALTY, guest_refund
from ..schemas import ChainProposeIn, MessageIn, ReportIn, ReviewIn, SwapIn
from ..security import current_user
from ..serializers import swap_out

router = APIRouter(tags=["swaps"])
_CHAIN_LOCK = threading.Lock()


def _chains_enabled() -> bool:
    return os.getenv("ENABLE_CHAIN_SWAPS", "1").strip().lower() not in ("0", "false", "no", "off")


def _move_credits(session: Session, user_id: int, amount: int, reason: str, swap_id: int) -> None:
    if amount == 0:
        return
    user = session.get(User, user_id)
    user.credits += amount
    session.add(user)
    session.add(CreditTxn(user_id=user_id, amount=amount, reason=reason, swap_id=swap_id))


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


def _swap_for(session: Session, swap_id: int, user: User) -> Swap:
    swap = session.get(Swap, swap_id)
    if not swap or user.id not in (swap.guest_id, swap.host_id):
        raise HTTPException(404, "Swap not found")
    return swap


def _require(cond: bool, msg: str, code: int = 400) -> None:
    if not cond:
        raise HTTPException(code, msg)


def _new_swap(session: Session, guest: User, home: Home, start, end, note: str, chain_id: str | None = None) -> Swap:
    _require(home.active, "This home is not taking requests right now")
    _require(home.owner_id != guest.id, "You can't request your own home")
    if _is_blocked_pair(session, guest.id, home.owner_id):
        raise HTTPException(403, "Interaction is blocked")
    _require(end > start, "Check-out must be after check-in")
    _require(matching.is_available(session, home.id, start, end), "Those dates aren't open for this home")
    nights = (end - start).days
    swap = Swap(
        guest_id=guest.id,
        host_id=home.owner_id,
        home_id=home.id,
        start=start,
        end=end,
        nights=nights,
        credits=nights * home.credits_per_night,
        note=note.strip(),
        chain_id=chain_id,
    )
    session.add(swap)
    return swap


@router.post("/swaps")
def request_swap(data: SwapIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    _require(data.accept_rules, "Please agree to the house rules and cancellation policy")
    home = session.get(Home, data.home_id)
    _require(home is not None, "Home not found", 404)
    swap = _new_swap(session, user, home, data.start, data.end, data.note)
    _require(user.credits >= swap.credits, f"You need {swap.credits} credits but have {user.credits}")
    session.commit()
    session.refresh(swap)
    if swap.note:
        session.add(Message(swap_id=swap.id, sender_id=user.id, body=swap.note))
        session.commit()
    return swap_out(session, swap, user.id)


@router.get("/swaps")
def list_swaps(user: User = Depends(current_user), session: Session = Depends(get_session)):
    rows = session.exec(
        select(Swap).where((Swap.guest_id == user.id) | (Swap.host_id == user.id)).order_by(Swap.created_at.desc())
    ).all()
    return [swap_out(session, s, user.id) for s in rows]


@router.get("/swaps/reciprocal-matches")
def reciprocal_matches(user: User = Depends(current_user), session: Session = Depends(get_session)):
    """Automatically find mutual 1-to-1 home exchanges where User A wants User B's city and User B wants User A's city."""
    import json as _json
    from datetime import date as _date, timedelta as _td
    from sqlalchemy import or_ as _or
    from ..models import UserBlock, UserPresencePref, Wish
    from ..serializers import home_brief

    assert user.id is not None
    my_homes = session.exec(select(Home).where(Home.owner_id == user.id, Home.active == True)).all()  # noqa: E712
    if not my_homes:
        return []

    def _wanted_cities(uid: int) -> list[str]:
        wishes = [w.city.strip() for w in session.exec(select(Wish).where(Wish.user_id == uid)).all() if w.city.strip()]
        pref = session.get(UserPresencePref, uid)
        pref_dests = _json.loads(pref.preferred_destinations_json or "[]") if pref else []
        return wishes + [d.strip() for d in pref_dests if isinstance(d, str) and d.strip()]

    def _wants_home(destinations: list[str], home: Home) -> bool:
        for dest in destinations:
            dl = dest.lower()
            if dl in ("anywhere", "worldwide", "anywhere in the usa", "anywhere in usa"):
                return True
            if matching.city_matches(home.city, dest, home.state):
                return True
        return False

    my_dests = _wanted_cities(user.id)
    if not my_dests:
        return []

    blocked_rows = session.exec(
        select(UserBlock).where(_or(UserBlock.blocker_id == user.id, UserBlock.blocked_id == user.id))
    ).all()
    blocked_ids = {r.blocker_id for r in blocked_rows} | {r.blocked_id for r in blocked_rows}
    blocked_ids.discard(user.id)

    today = _date.today()
    horizon = today + _td(days=180)
    other_homes = session.exec(
        select(Home).where(Home.active == True, Home.owner_id != user.id)  # noqa: E712
    ).all()

    matches = []
    for my_home in my_homes:
        my_stay = matching.first_fit(session, my_home, None, today, horizon)
        if not my_stay:
            continue
        for other_home in other_homes:
            if other_home.owner_id in blocked_ids:
                continue
            if not _wants_home(my_dests, other_home):
                continue
            other_dests = _wanted_cities(other_home.owner_id)
            if not other_dests or not _wants_home(other_dests, my_home):
                continue
            other_stay = matching.first_fit(session, other_home, None, today, horizon)
            if not other_stay:
                continue
            matches.append(
                {
                    "my_home": home_brief(session, my_home),
                    "their_home": home_brief(session, other_home),
                    "my_available_window": {"start": my_stay[0].isoformat(), "end": my_stay[1].isoformat()},
                    "their_available_window": {"start": other_stay[0].isoformat(), "end": other_stay[1].isoformat()},
                    "reason": f"Mutual match: {my_home.city} ↔ {other_home.city}",
                }
            )
    return matches


@router.get("/swaps/{swap_id}")
def get_swap(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    data = swap_out(session, swap, user.id)
    if swap.chain_id:
        chain = session.exec(select(Swap).where(Swap.chain_id == swap.chain_id).order_by(Swap.id)).all()
        data["chain"] = [
            {
                "id": s.id,
                "status": s.status,
                "guest_name": session.get(User, s.guest_id).name,
                "host_name": session.get(User, s.host_id).name,
                "city": session.get(Home, s.home_id).city,
                "start": s.start.isoformat(),
                "end": s.end.isoformat(),
                "credits": s.credits,
            }
            for s in chain
        ]
    reports = session.exec(select(Report).where(Report.swap_id == swap.id)).all()
    if _is_blocked_pair(session, swap.guest_id, swap.host_id):
        reports = [r for r in reports if r.reporter_id == user.id]
    data["reports"] = [
        {"id": r.id, "kind": r.kind, "description": r.description, "amount_claimed": r.amount_claimed, "status": r.status}
        for r in reports
    ]
    return data


def _accept_single_swap(session: Session, swap_id: int, user: User) -> dict:
    is_pg = session.bind is not None and session.bind.dialect.name == "postgresql"
    s_stmt = select(Swap).where(Swap.id == swap_id).execution_options(populate_existing=True)
    if is_pg:
        s_stmt = s_stmt.with_for_update()
    swap = session.exec(s_stmt).first()
    if not swap or user.id not in (swap.guest_id, swap.host_id):
        raise HTTPException(404, "Swap not found")
    if _is_blocked_pair(session, swap.guest_id, swap.host_id):
        raise HTTPException(403, "Interaction is blocked")
    _require(user.id == swap.host_id, "Only the host can accept", 403)
    if swap.status == "chain_proposed":
        raise HTTPException(400, "Chain swaps require all members to consent via /chains/{chain_id}/consent")
    _require(swap.status == "pending", "This request is no longer pending")

    h_stmt = select(Home).where(Home.id == swap.home_id).execution_options(populate_existing=True)
    if is_pg:
        h_stmt = h_stmt.with_for_update()
    home = session.exec(h_stmt).first()
    _require(home is not None and home.active, "This home is no longer active")
    _require(matching.is_available(session, swap.home_id, swap.start, swap.end), "Those dates were already booked")

    u_stmt = select(User).where(User.id == swap.guest_id).execution_options(populate_existing=True)
    if is_pg:
        u_stmt = u_stmt.with_for_update()
    guest = session.exec(u_stmt).first()
    _require(guest is not None and guest.account_status == "active", "Guest account is not active")
    _require(guest.credits >= swap.credits, f"{guest.name} no longer has enough credits")
    swap.status = "accepted"
    _move_credits(session, guest.id, -swap.credits, f"Held for swap #{swap.id}", swap.id)
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


@router.post("/swaps/{swap_id}/accept")
def accept(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    is_pg = session.bind is not None and session.bind.dialect.name == "postgresql"
    if is_pg:
        return _accept_single_swap(session, swap_id, user)
    with _CHAIN_LOCK:
        session.rollback()
        return _accept_single_swap(session, swap_id, user)


@router.post("/swaps/{swap_id}/decline")
def decline(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(user.id == swap.host_id, "Only the host can decline", 403)
    _require(swap.status == "pending", "This request is no longer pending")
    swap.status = "declined"
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


@router.post("/swaps/{swap_id}/cancel")
def cancel(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(swap.status in ("pending", "accepted"), "This swap can't be cancelled")
    _require(not swap.checkin_done, "The stay has already started; file a report instead")
    if swap.status == "accepted":
        if user.id == swap.guest_id:
            refund = guest_refund(swap.credits, swap.start)
            _move_credits(session, swap.guest_id, refund, f"Refund for cancelled swap #{swap.id}", swap.id)
            _move_credits(
                session, swap.host_id, swap.credits - refund, f"Late cancellation payout for swap #{swap.id}", swap.id
            )
        else:
            refund = swap.credits
            _move_credits(session, swap.guest_id, refund + HOST_CANCEL_PENALTY, f"Host cancelled swap #{swap.id}", swap.id)
            _move_credits(session, swap.host_id, -HOST_CANCEL_PENALTY, f"Host cancellation fee for swap #{swap.id}", swap.id)
        swap.refund = refund
    swap.status = "cancelled"
    swap.cancelled_by = user.id
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


@router.post("/swaps/{swap_id}/sign")
def sign(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(swap.status == "accepted", "The host has to accept before signing")
    if user.id == swap.guest_id:
        swap.guest_signed = True
    else:
        swap.host_signed = True
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


@router.post("/swaps/{swap_id}/checkin")
def checkin(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(user.id == swap.guest_id, "Only the guest checks in", 403)
    _require(swap.status == "accepted", "This swap isn't active")
    _require(swap.guest_signed and swap.host_signed, "Both of you need to sign the swap agreement first")
    swap.checkin_done = True
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


@router.post("/swaps/{swap_id}/checkout")
def checkout(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(user.id == swap.guest_id, "Only the guest checks out", 403)
    _require(swap.checkin_done, "Check in first")
    swap.checkout_done = True
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


@router.post("/swaps/{swap_id}/complete")
def complete(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(user.id == swap.host_id, "Only the host releases credits", 403)
    _require(swap.status == "accepted" and swap.checkout_done, "The guest hasn't checked out yet")
    swap.status = "completed"
    _move_credits(session, swap.host_id, swap.credits, f"Hosted swap #{swap.id}", swap.id)
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


@router.get("/swaps/{swap_id}/messages")
def messages(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    if _is_blocked_pair(session, swap.guest_id, swap.host_id):
        raise HTTPException(403, "Interaction is blocked")
    rows = session.exec(select(Message).where(Message.swap_id == swap.id).order_by(Message.created_at, Message.id)).all()
    return [
        {"id": m.id, "body": m.body, "sender_id": m.sender_id, "mine": m.sender_id == user.id, "created_at": m.created_at.isoformat()}
        for m in rows
    ]


@router.post("/swaps/{swap_id}/messages")
def send_message(
    swap_id: int, data: MessageIn, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    swap = _swap_for(session, swap_id, user)
    if _is_blocked_pair(session, swap.guest_id, swap.host_id):
        raise HTTPException(403, "Interaction is blocked")
    m = Message(swap_id=swap.id, sender_id=user.id, body=data.body.strip())
    session.add(m)
    session.commit()
    session.refresh(m)
    return {"id": m.id, "body": m.body, "sender_id": m.sender_id, "mine": True, "created_at": m.created_at.isoformat()}


@router.post("/swaps/{swap_id}/review")
def review(swap_id: int, data: ReviewIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(swap.status == "completed", "You can review once the swap is completed")
    exists = session.exec(select(Review).where(Review.swap_id == swap.id, Review.author_id == user.id)).first()
    _require(exists is None, "You already reviewed this swap")
    is_guest = user.id == swap.guest_id
    session.add(
        Review(
            swap_id=swap.id,
            author_id=user.id,
            target_user_id=swap.host_id if is_guest else swap.guest_id,
            home_id=swap.home_id if is_guest else None,
            rating=data.rating,
            body=data.body.strip(),
        )
    )
    session.commit()
    return swap_out(session, swap, user.id)


@router.post("/swaps/{swap_id}/report")
def report(swap_id: int, data: ReportIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    _require(swap.status in ("accepted", "completed"), "Reports can only be filed for confirmed swaps")
    session.add(Report(swap_id=swap.id, reporter_id=user.id, **data.model_dump()))
    session.commit()
    return get_swap(swap_id, user, session)


@router.post("/chains/propose")
def propose_chain(data: ChainProposeIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if not _chains_enabled():
        raise HTTPException(503, "Multi-party chain swaps are currently disabled")
    _require(2 <= len(data.steps) <= matching.MAX_CHAIN, "A chain needs 2 to 4 members")
    _require(data.steps[0].guest_id == user.id, "You must be the first traveller in your chain")
    chain_id = uuid.uuid4().hex[:12]
    created: list[Swap] = []
    credits_needed: dict[int, int] = {}
    for step in data.steps:
        home = session.get(Home, step.home_id)
        guest = session.get(User, step.guest_id)
        _require(home is not None and guest is not None, "Chain member not found", 404)
        swap = _new_swap(session, guest, home, step.start, step.end, data.note, chain_id)
        swap.status = "chain_proposed"
        swap.guest_signed = swap.guest_id == user.id
        swap.host_signed = swap.host_id == user.id
        credits_needed[guest.id] = credits_needed.get(guest.id, 0) + swap.credits
        created.append(swap)
    hosts = [s.host_id for s in created]
    guests = [s.guest_id for s in created]
    _require(len(set(guests)) == len(guests), "Each traveller in a chain must be unique")
    _require(sorted(hosts) == sorted(guests), "Every traveller in a chain must also host")
    for uid, needed in credits_needed.items():
        member = session.get(User, uid)
        _require(member.credits >= needed, f"{member.name} needs {needed} credits to join this chain")
    session.commit()
    for s in created:
        session.refresh(s)
    return {
        "chain_id": chain_id,
        "status": "chain_proposed",
        "awaiting_consent_from": sorted(
            {s.guest_id for s in created if not s.guest_signed} | {s.host_id for s in created if not s.host_signed}
        ),
        "swaps": [swap_out(session, s, user.id) for s in created],
    }


def _atomic_commit_chain(session: Session, chain_id: str, user_id: int) -> dict:
    is_pg = session.bind is not None and session.bind.dialect.name == "postgresql"
    stmt = select(Swap).where(Swap.chain_id == chain_id).order_by(Swap.id).execution_options(populate_existing=True)
    if is_pg:
        stmt = stmt.with_for_update()
    chain = session.exec(stmt).all()
    if not chain:
        raise HTTPException(404, "Chain not found")
    participants = {s.guest_id for s in chain} | {s.host_id for s in chain}
    if user_id not in participants:
        raise HTTPException(403, "Only chain members can consent")
    _require(all(s.status == "chain_proposed" for s in chain), "This chain is no longer awaiting consent")

    for s in chain:
        if _is_blocked_pair(session, s.guest_id, s.host_id):
            raise HTTPException(403, "Interaction is blocked")
        if s.guest_id == user_id:
            s.guest_signed = True
        if s.host_id == user_id:
            s.host_signed = True
        session.add(s)

    all_consented = all(s.guest_signed and s.host_signed for s in chain)
    if all_consented:
        # Lock sorted Home rows first (same order as direct accept) and participant User rows with populate_existing=True
        home_ids = sorted({s.home_id for s in chain})
        h_stmt = select(Home).where(Home.id.in_(home_ids)).order_by(Home.id).execution_options(populate_existing=True)
        if is_pg:
            h_stmt = h_stmt.with_for_update()
        homes_by_id = {h.id: h for h in session.exec(h_stmt).all()}

        user_ids = sorted(participants)
        u_stmt = select(User).where(User.id.in_(user_ids)).order_by(User.id).execution_options(populate_existing=True)
        if is_pg:
            u_stmt = u_stmt.with_for_update()
        users_by_id = {u.id: u for u in session.exec(u_stmt).all()}

        credits_needed: dict[int, int] = {}
        for s in chain:
            home = homes_by_id.get(s.home_id)
            if not home or not home.active:
                session.rollback()
                raise HTTPException(409, "One or more homes in this chain are no longer active")
            guest_u = users_by_id.get(s.guest_id)
            host_u = users_by_id.get(s.host_id)
            if not guest_u or guest_u.account_status != "active" or not host_u or host_u.account_status != "active":
                session.rollback()
                raise HTTPException(409, "One or more members in this chain are no longer active")
            if not matching.is_available(session, s.home_id, s.start, s.end):
                session.rollback()
                raise HTTPException(409, "One or more dates in this chain were already booked")
            credits_needed[s.guest_id] = credits_needed.get(s.guest_id, 0) + s.credits

        for uid, needed in credits_needed.items():
            member = users_by_id[uid]
            if member.credits < needed:
                session.rollback()
                raise HTTPException(409, f"{member.name} no longer has enough credits for this chain")

        for s in chain:
            s.status = "accepted"
            _move_credits(session, s.guest_id, -s.credits, f"Held for chain swap #{s.id}", s.id)
            session.add(s)

    session.commit()
    for s in chain:
        session.refresh(s)
    return {
        "chain_id": chain_id,
        "status": "accepted" if all_consented else "chain_proposed",
        "awaiting_consent_from": []
        if all_consented
        else sorted(
            {s.guest_id for s in chain if not s.guest_signed} | {s.host_id for s in chain if not s.host_signed}
        ),
        "swaps": [swap_out(session, s, user_id) for s in chain],
    }


@router.post("/chains/{chain_id}/consent")
def consent_chain(chain_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if not _chains_enabled():
        raise HTTPException(503, "Multi-party chain swaps are currently disabled")
    is_pg = session.bind is not None and session.bind.dialect.name == "postgresql"
    if is_pg:
        return _atomic_commit_chain(session, chain_id, user.id)
    with _CHAIN_LOCK:
        session.rollback()
        return _atomic_commit_chain(session, chain_id, user.id)


def _atomic_decline_chain(session: Session, chain_id: str, user_id: int) -> dict:
    is_pg = session.bind is not None and session.bind.dialect.name == "postgresql"
    stmt = select(Swap).where(Swap.chain_id == chain_id).order_by(Swap.id).execution_options(populate_existing=True)
    if is_pg:
        stmt = stmt.with_for_update()
    chain = session.exec(stmt).all()
    if not chain:
        raise HTTPException(404, "Chain not found")
    participants = {s.guest_id for s in chain} | {s.host_id for s in chain}
    if user_id not in participants:
        raise HTTPException(403, "Only chain members can decline")
    _require(all(s.status == "chain_proposed" for s in chain), "This chain is no longer awaiting consent")
    for s in chain:
        s.status = "declined"
        session.add(s)
    session.commit()
    return {"chain_id": chain_id, "status": "declined", "swaps": [swap_out(session, s, user_id) for s in chain]}


@router.post("/chains/{chain_id}/decline")
def decline_chain(chain_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if not _chains_enabled():
        raise HTTPException(503, "Multi-party chain swaps are currently disabled")
    is_pg = session.bind is not None and session.bind.dialect.name == "postgresql"
    if is_pg:
        return _atomic_decline_chain(session, chain_id, user.id)
    with _CHAIN_LOCK:
        session.rollback()
        return _atomic_decline_chain(session, chain_id, user.id)
