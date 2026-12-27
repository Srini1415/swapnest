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


@router.post("/swaps/{swap_id}/accept")
def accept(swap_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    swap = _swap_for(session, swap_id, user)
    if _is_blocked_pair(session, swap.guest_id, swap.host_id):
        raise HTTPException(403, "Interaction is blocked")
    _require(user.id == swap.host_id, "Only the host can accept", 403)
    _require(swap.status == "pending", "This request is no longer pending")
    _require(matching.is_available(session, swap.home_id, swap.start, swap.end), "Those dates were already booked")
    guest = session.get(User, swap.guest_id)
    _require(guest.credits >= swap.credits, f"{guest.name} no longer has enough credits")
    swap.status = "accepted"
    _move_credits(session, guest.id, -swap.credits, f"Held for swap #{swap.id}", swap.id)
    session.add(swap)
    session.commit()
    return swap_out(session, swap, user.id)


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
    _require(2 <= len(data.steps) <= matching.MAX_CHAIN, "A chain needs 2 to 4 members")
    _require(data.steps[0].guest_id == user.id, "You must be the first traveller in your chain")
    chain_id = uuid.uuid4().hex[:12]
    created = []
    for step in data.steps:
        home = session.get(Home, step.home_id)
        guest = session.get(User, step.guest_id)
        _require(home is not None and guest is not None, "Chain member not found", 404)
        created.append(_new_swap(session, guest, home, step.start, step.end, data.note, chain_id))
    hosts = [s.host_id for s in created]
    guests = [s.guest_id for s in created]
    _require(sorted(hosts) == sorted(guests), "Every traveller in a chain must also host")
    session.commit()
    for s in created:
        session.refresh(s)
    return {"chain_id": chain_id, "swaps": [swap_out(session, s, user.id) for s in created]}
