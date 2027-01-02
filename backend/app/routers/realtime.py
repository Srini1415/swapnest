import json
import os
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlmodel import Session, select

from .. import db
from ..db import get_session
from ..models import (
    CallSession,
    DirectConversation,
    DirectMessage,
    ScheduledCall,
    User,
    UserBlock,
    UserPresencePref,
    utcnow,
)
from ..security import ALGORITHM, SECRET_KEY, RateLimiter, current_user

router = APIRouter(tags=["realtime"])

_dm_limiter = RateLimiter(max_requests=60, window_seconds=60)
_call_limiter = RateLimiter(max_requests=20, window_seconds=60)


class ConnectionManager:
    """In-process WebSocket hub keyed by user_id (supports multiple tabs/devices)."""

    def __init__(self) -> None:
        self._sockets: dict[int, set[WebSocket]] = defaultdict(set)

    async def connect(self, user_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._sockets[user_id].add(ws)

    def disconnect(self, user_id: int, ws: WebSocket) -> None:
        bucket = self._sockets.get(user_id)
        if bucket:
            bucket.discard(ws)
            if not bucket:
                self._sockets.pop(user_id, None)

    def is_online(self, user_id: int) -> bool:
        return bool(self._sockets.get(user_id))

    async def send_to_user(self, user_id: int, payload: dict[str, Any]) -> bool:
        sockets = list(self._sockets.get(user_id, ()))
        if not sockets:
            return False
        delivered = False
        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_json(payload)
                delivered = True
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(user_id, ws)
        return delivered


ws_hub = ConnectionManager()


def _is_blocked(session: Session, a: int, b: int) -> bool:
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


def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _peer_id(conv: DirectConversation, me_id: int) -> int:
    if conv.participant_a_id == me_id:
        return conv.participant_b_id
    if conv.participant_b_id == me_id:
        return conv.participant_a_id
    raise HTTPException(403, "Not a participant in this conversation")


def _can_see_online(session: Session, user_id: int) -> bool:
    pref = session.get(UserPresencePref, user_id)
    return True if pref is None else pref.show_online_status


def _msg_out(m: DirectMessage) -> dict[str, Any]:
    return {
        "id": m.id,
        "conversation_id": m.conversation_id,
        "sender_id": m.sender_id,
        "body": m.body,
        "media_url": m.media_url,
        "reply_to_id": m.reply_to_id,
        "reactions": json.loads(m.reactions_json or "{}"),
        "delivered_at": m.delivered_at.isoformat() if m.delivered_at else None,
        "read_at": m.read_at.isoformat() if m.read_at else None,
        "created_at": m.created_at.isoformat(),
    }


def _conv_out(session: Session, conv: DirectConversation, me_id: int) -> dict[str, Any]:
    other_id = _peer_id(conv, me_id)
    peer = session.get(User, other_id)
    is_a = conv.participant_a_id == me_id
    msgs = session.exec(
        select(DirectMessage)
        .where(DirectMessage.conversation_id == conv.id)
        .order_by(DirectMessage.created_at.desc())
    ).all()
    last_msg = _msg_out(msgs[0]) if msgs else None
    unread_count = sum(1 for m in msgs if m.sender_id != me_id and m.read_at is None)
    online = ws_hub.is_online(other_id) and _can_see_online(session, other_id)
    return {
        "id": conv.id,
        "status": conv.status,
        "requested_by_id": conv.requested_by_id,
        "can_call": conv.status == "accepted",
        "archived": conv.archived_by_a if is_a else conv.archived_by_b,
        "muted": conv.muted_by_a if is_a else conv.muted_by_b,
        "unread_count": unread_count,
        "last_message": last_msg,
        "updated_at": conv.updated_at.isoformat(),
        "peer": {
            "id": peer.id if peer else other_id,
            "name": peer.name if peer else "Member",
            "avatar_url": peer.avatar_url if peer else "",
            "city": peer.city if peer else "",
            "verified": peer.verified if peer else False,
            "online": online,
        },
    }


def _authenticate_ws_token(token: str | None) -> User | None:
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        uid = int(payload["sub"])
    except Exception:
        return None
    with Session(db.engine) as session:
        user = session.get(User, uid)
        if user is None or user.account_status in ("suspended", "deleted"):
            return None
        if payload.get("tv", 1) != user.token_version:
            return None
        session.expunge(user)
        return user


# ---------- WebSocket Hub (Real-Time Chat + WebRTC Signaling) ----------


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket, token: str | None = Query(default=None)):
    user = _authenticate_ws_token(token)
    if user is None or user.id is None:
        await ws.close(code=4401)
        return
    uid = user.id
    await ws_hub.connect(uid, ws)
    try:
        await ws.send_json({"type": "connected", "user_id": uid})
        while True:
            raw = await ws.receive_json()
            msg_type = str(raw.get("type") or "")
            conv_id = str(raw.get("conversation_id") or "")
            if msg_type == "ping":
                await ws.send_json({"type": "pong"})
                continue
            if not conv_id:
                await ws.send_json({"type": "error", "detail": "conversation_id required"})
                continue

            with Session(db.engine) as session:
                conv = session.get(DirectConversation, conv_id)
                if conv is None or uid not in (conv.participant_a_id, conv.participant_b_id):
                    await ws.send_json({"type": "error", "detail": "Conversation not found"})
                    continue
                target_id = _peer_id(conv, uid)
                if _is_blocked(session, uid, target_id):
                    await ws.send_json({"type": "error", "detail": "Cannot communicate with this user"})
                    continue

                if msg_type == "chat:typing":
                    await ws_hub.send_to_user(
                        target_id,
                        {
                            "type": "chat:typing",
                            "conversation_id": conv_id,
                            "sender_id": uid,
                            "is_typing": bool(raw.get("is_typing", True)),
                        },
                    )
                elif msg_type in ("call:offer", "call:answer", "call:ice", "call:accept", "call:decline", "call:hangup"):
                    if conv.status != "accepted":
                        await ws.send_json(
                            {
                                "type": "error",
                                "detail": "Contact request must be accepted before starting a call",
                            }
                        )
                        continue
                    try:
                        _call_limiter.check(f"ws_call:{uid}")
                    except HTTPException:
                        await ws.send_json({"type": "error", "detail": "Call signaling rate limit exceeded"})
                        continue
                    forwarded = {
                        "type": msg_type,
                        "conversation_id": conv_id,
                        "from_user_id": uid,
                        "call_id": raw.get("call_id"),
                        "call_type": raw.get("call_type", "voice"),
                        "sdp": raw.get("sdp"),
                        "candidate": raw.get("candidate"),
                    }
                    await ws_hub.send_to_user(target_id, forwarded)
                else:
                    await ws.send_json({"type": "error", "detail": f"Unsupported event type: {msg_type}"})
    except WebSocketDisconnect:
        pass
    finally:
        ws_hub.disconnect(uid, ws)


# ---------- Direct Conversations & Messages REST API ----------


class StartConversationIn(BaseModel):
    peer_user_id: int
    first_message: str = Field(default="", max_length=2000)


class RespondConversationIn(BaseModel):
    action: str  # accept | decline


class ConversationSettingsIn(BaseModel):
    archived: bool | None = None
    muted: bool | None = None


class SendDirectMessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    media_url: str = Field(default="", max_length=500)
    reply_to_id: str | None = None


class ReactMessageIn(BaseModel):
    emoji: str = Field(min_length=1, max_length=8)


@router.get("/dm/conversations")
def list_conversations(
    q: str | None = None,
    include_archived: bool = False,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    convs = session.exec(
        select(DirectConversation)
        .where(or_(DirectConversation.participant_a_id == user.id, DirectConversation.participant_b_id == user.id))
        .order_by(DirectConversation.updated_at.desc())
    ).all()
    out = []
    needle = (q or "").strip().lower()
    for c in convs:
        other_id = _peer_id(c, user.id)
        if _is_blocked(session, user.id, other_id):
            continue
        item = _conv_out(session, c, user.id)
        if not include_archived and item["archived"]:
            continue
        if needle:
            peer_hit = needle in item["peer"]["name"].lower()
            msg_hit = session.exec(
                select(DirectMessage).where(DirectMessage.conversation_id == c.id)
            ).all()
            if not peer_hit and not any(needle in m.body.lower() for m in msg_hit):
                continue
        out.append(item)
    return out


@router.post("/dm/conversations", status_code=201)
async def start_conversation(
    body: StartConversationIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    _dm_limiter.check(f"dm_start:{user.id}")
    if body.peer_user_id == user.id:
        raise HTTPException(400, "Cannot start a conversation with yourself")
    peer = session.get(User, body.peer_user_id)
    if peer is None or peer.account_status in ("suspended", "deleted"):
        raise HTTPException(404, "Member not found")
    if _is_blocked(session, user.id, body.peer_user_id):
        raise HTTPException(403, "Cannot message this member")

    a, b = _pair(user.id, body.peer_user_id)
    conv = session.exec(
        select(DirectConversation).where(
            DirectConversation.participant_a_id == a,
            DirectConversation.participant_b_id == b,
        )
    ).first()
    if conv is None:
        conv = DirectConversation(
            participant_a_id=a,
            participant_b_id=b,
            requested_by_id=user.id,
            status="pending",
        )
        session.add(conv)
        session.commit()
        session.refresh(conv)
    elif conv.status == "declined":
        raise HTTPException(403, "Contact request was declined")

    if body.first_message.strip():
        msg = DirectMessage(
            conversation_id=conv.id,
            sender_id=user.id,
            body=body.first_message.strip(),
            delivered_at=utcnow() if ws_hub.is_online(body.peer_user_id) else None,
        )
        conv.updated_at = utcnow()
        session.add(msg)
        session.add(conv)
        session.commit()
        session.refresh(msg)
        await ws_hub.send_to_user(
            body.peer_user_id,
            {"type": "chat:message", "conversation_id": conv.id, "message": _msg_out(msg)},
        )
    return _conv_out(session, conv, user.id)


@router.post("/dm/conversations/{cid}/respond")
async def respond_conversation(
    cid: str,
    body: RespondConversationIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    conv = session.get(DirectConversation, cid)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    peer_id = _peer_id(conv, user.id)
    if conv.status != "pending":
        raise HTTPException(409, f"Conversation is already {conv.status}")
    if conv.requested_by_id == user.id:
        raise HTTPException(403, "Only the recipient can accept or decline a contact request")
    if body.action not in ("accept", "decline"):
        raise HTTPException(400, "Action must be 'accept' or 'decline'")
    conv.status = "accepted" if body.action == "accept" else "declined"
    conv.updated_at = utcnow()
    session.add(conv)
    session.commit()
    session.refresh(conv)
    await ws_hub.send_to_user(
        peer_id,
        {"type": "chat:contact_status", "conversation_id": conv.id, "status": conv.status},
    )
    return _conv_out(session, conv, user.id)


@router.patch("/dm/conversations/{cid}/settings")
def update_conversation_settings(
    cid: str,
    body: ConversationSettingsIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    conv = session.get(DirectConversation, cid)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    _peer_id(conv, user.id)
    is_a = conv.participant_a_id == user.id
    if body.archived is not None:
        if is_a:
            conv.archived_by_a = body.archived
        else:
            conv.archived_by_b = body.archived
    if body.muted is not None:
        if is_a:
            conv.muted_by_a = body.muted
        else:
            conv.muted_by_b = body.muted
    session.add(conv)
    session.commit()
    session.refresh(conv)
    return _conv_out(session, conv, user.id)


@router.get("/dm/conversations/{cid}/messages")
async def list_direct_messages(
    cid: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    conv = session.get(DirectConversation, cid)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    peer_id = _peer_id(conv, user.id)
    if _is_blocked(session, user.id, peer_id):
        raise HTTPException(403, "Cannot view messages with this member")

    msgs = session.exec(
        select(DirectMessage)
        .where(DirectMessage.conversation_id == cid)
        .order_by(DirectMessage.created_at.asc())
    ).all()
    now = utcnow()
    marked_ids: list[str] = []
    for m in msgs:
        if m.sender_id != user.id:
            changed = False
            if m.delivered_at is None:
                m.delivered_at = now
                changed = True
            if m.read_at is None:
                m.read_at = now
                marked_ids.append(m.id)
                changed = True
            if changed:
                session.add(m)
    if marked_ids:
        session.commit()
        await ws_hub.send_to_user(
            peer_id,
            {
                "type": "chat:read",
                "conversation_id": cid,
                "reader_id": user.id,
                "message_ids": marked_ids,
                "read_at": now.isoformat(),
            },
        )
    return [_msg_out(m) for m in msgs]


@router.post("/dm/conversations/{cid}/messages", status_code=201)
async def send_direct_message(
    cid: str,
    body: SendDirectMessageIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    _dm_limiter.check(f"dm_send:{user.id}")
    conv = session.get(DirectConversation, cid)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    peer_id = _peer_id(conv, user.id)
    if _is_blocked(session, user.id, peer_id):
        raise HTTPException(403, "Cannot message this member")
    if conv.status == "declined":
        raise HTTPException(403, "Contact request was declined")
    if body.reply_to_id:
        parent = session.get(DirectMessage, body.reply_to_id)
        if parent is None or parent.conversation_id != cid:
            raise HTTPException(400, "Invalid reply_to_id")

    now = utcnow()
    msg = DirectMessage(
        conversation_id=cid,
        sender_id=user.id,
        body=body.body.strip(),
        media_url=body.media_url.strip(),
        reply_to_id=body.reply_to_id,
        delivered_at=now if ws_hub.is_online(peer_id) else None,
    )
    conv.updated_at = now
    session.add(msg)
    session.add(conv)
    session.commit()
    session.refresh(msg)
    out = _msg_out(msg)
    await ws_hub.send_to_user(peer_id, {"type": "chat:message", "conversation_id": cid, "message": out})
    return out


@router.post("/dm/messages/{mid}/react")
async def react_direct_message(
    mid: str,
    body: ReactMessageIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    msg = session.get(DirectMessage, mid)
    if msg is None:
        raise HTTPException(404, "Message not found")
    conv = session.get(DirectConversation, msg.conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    peer_id = _peer_id(conv, user.id)
    reactions: dict[str, list[int]] = json.loads(msg.reactions_json or "{}")
    users = set(reactions.get(body.emoji, []))
    if user.id in users:
        users.discard(user.id)
    else:
        users.add(user.id)
    if users:
        reactions[body.emoji] = sorted(users)
    else:
        reactions.pop(body.emoji, None)
    msg.reactions_json = json.dumps(reactions)
    session.add(msg)
    session.commit()
    session.refresh(msg)
    out = _msg_out(msg)
    await ws_hub.send_to_user(
        peer_id,
        {"type": "chat:reaction", "conversation_id": conv.id, "message": out},
    )
    return out


# ---------- Voice/Video Call Sessions, ICE Config & Scheduled Calls ----------


class StartCallIn(BaseModel):
    conversation_id: str
    call_type: str = Field(default="voice")  # voice | video


class UpdateCallStatusIn(BaseModel):
    status: str  # active | ended | missed | declined


class CreateScheduledCallIn(BaseModel):
    conversation_id: str
    call_type: str = Field(default="video")
    scheduled_for_utc: str  # ISO-8601 UTC timestamp
    proposer_tz: str = Field(default="UTC", max_length=64)
    note: str = Field(default="", max_length=300)


class RespondScheduledCallIn(BaseModel):
    action: str  # accept | decline | reschedule | cancel
    scheduled_for_utc: str | None = None


def _call_out(c: CallSession) -> dict[str, Any]:
    return {
        "id": c.id,
        "conversation_id": c.conversation_id,
        "caller_id": c.caller_id,
        "callee_id": c.callee_id,
        "call_type": c.call_type,
        "status": c.status,
        "started_at": c.started_at.isoformat(),
        "ended_at": c.ended_at.isoformat() if c.ended_at else None,
        "duration_sec": c.duration_sec,
    }


def _sched_out(s: ScheduledCall) -> dict[str, Any]:
    return {
        "id": s.id,
        "conversation_id": s.conversation_id,
        "proposer_id": s.proposer_id,
        "invitee_id": s.invitee_id,
        "call_type": s.call_type,
        "scheduled_for_utc": s.scheduled_for_utc.replace(tzinfo=timezone.utc).isoformat()
        if s.scheduled_for_utc.tzinfo is None
        else s.scheduled_for_utc.isoformat(),
        "proposer_tz": s.proposer_tz,
        "status": s.status,
        "note": s.note,
        "created_at": s.created_at.isoformat(),
    }


@router.get("/calls/ice-config")
def get_ice_config(user: User = Depends(current_user)):
    stun_raw = os.getenv("WEBRTC_STUN_URLS", "stun:stun.l.google.com:19302,stun:stun1.l.google.com:19302")
    servers: list[dict[str, Any]] = [
        {"urls": [u.strip() for u in stun_raw.split(",") if u.strip()]},
    ]
    turn_url = os.getenv("WEBRTC_TURN_URL", "").strip()
    if turn_url:
        turn_entry: dict[str, Any] = {"urls": [u.strip() for u in turn_url.split(",") if u.strip()]}
        if os.getenv("WEBRTC_TURN_USERNAME"):
            turn_entry["username"] = os.getenv("WEBRTC_TURN_USERNAME")
        if os.getenv("WEBRTC_TURN_CREDENTIAL"):
            turn_entry["credential"] = os.getenv("WEBRTC_TURN_CREDENTIAL")
        servers.append(turn_entry)
    return {"iceServers": servers, "turn_configured": bool(turn_url)}


@router.get("/calls/sessions")
def list_call_sessions(user: User = Depends(current_user), session: Session = Depends(get_session)):
    assert user.id is not None
    rows = session.exec(
        select(CallSession)
        .where(or_(CallSession.caller_id == user.id, CallSession.callee_id == user.id))
        .order_by(CallSession.started_at.desc())
        .limit(50)
    ).all()
    missed = sum(1 for r in rows if r.callee_id == user.id and r.status == "missed")
    return {"missed_count": missed, "sessions": [_call_out(r) for r in rows]}


@router.post("/calls/sessions", status_code=201)
async def start_call_session(
    body: StartCallIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    _call_limiter.check(f"call_start:{user.id}")
    if body.call_type not in ("voice", "video"):
        raise HTTPException(400, "call_type must be 'voice' or 'video'")
    conv = session.get(DirectConversation, body.conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    callee_id = _peer_id(conv, user.id)
    if _is_blocked(session, user.id, callee_id):
        raise HTTPException(403, "Cannot call this member")
    if conv.status != "accepted":
        raise HTTPException(403, "Contact request must be accepted before calling")

    cs = CallSession(
        conversation_id=conv.id,
        caller_id=user.id,
        callee_id=callee_id,
        call_type=body.call_type,
        status="ringing",
    )
    session.add(cs)
    session.commit()
    session.refresh(cs)
    out = _call_out(cs)
    await ws_hub.send_to_user(
        callee_id,
        {
            "type": "call:ring",
            "call": out,
            "caller": {"id": user.id, "name": user.name, "avatar_url": user.avatar_url},
        },
    )
    return out


@router.post("/calls/sessions/{sid}/status")
async def update_call_status(
    sid: str,
    body: UpdateCallStatusIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    if body.status not in ("active", "ended", "missed", "declined"):
        raise HTTPException(400, "Invalid call status")
    cs = session.get(CallSession, sid)
    if cs is None or user.id not in (cs.caller_id, cs.callee_id):
        raise HTTPException(404, "Call session not found")
    now = utcnow()
    cs.status = body.status
    if body.status in ("ended", "missed", "declined"):
        cs.ended_at = now
        start = cs.started_at.replace(tzinfo=timezone.utc) if cs.started_at.tzinfo is None else cs.started_at
        cs.duration_sec = max(0, int((now - start).total_seconds())) if body.status == "ended" else 0
    session.add(cs)
    session.commit()
    session.refresh(cs)
    out = _call_out(cs)
    other_id = cs.callee_id if cs.caller_id == user.id else cs.caller_id
    await ws_hub.send_to_user(other_id, {"type": "call:status", "call": out})
    return out


@router.get("/calls/scheduled")
def list_scheduled_calls(user: User = Depends(current_user), session: Session = Depends(get_session)):
    assert user.id is not None
    rows = session.exec(
        select(ScheduledCall)
        .where(or_(ScheduledCall.proposer_id == user.id, ScheduledCall.invitee_id == user.id))
        .order_by(ScheduledCall.scheduled_for_utc.asc())
    ).all()
    return [_sched_out(r) for r in rows]


@router.post("/calls/scheduled", status_code=201)
async def create_scheduled_call(
    body: CreateScheduledCallIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    if body.call_type not in ("voice", "video"):
        raise HTTPException(400, "call_type must be 'voice' or 'video'")
    conv = session.get(DirectConversation, body.conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    invitee_id = _peer_id(conv, user.id)
    if _is_blocked(session, user.id, invitee_id):
        raise HTTPException(403, "Cannot schedule a call with this member")
    if conv.status != "accepted":
        raise HTTPException(403, "Contact request must be accepted before scheduling a call")
    try:
        dt = datetime.fromisoformat(body.scheduled_for_utc.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_utc = dt.astimezone(timezone.utc)
    except ValueError:
        raise HTTPException(400, "Invalid ISO-8601 scheduled_for_utc timestamp")

    sc = ScheduledCall(
        conversation_id=conv.id,
        proposer_id=user.id,
        invitee_id=invitee_id,
        call_type=body.call_type,
        scheduled_for_utc=dt_utc,
        proposer_tz=body.proposer_tz.strip() or "UTC",
        status="proposed",
        note=body.note.strip(),
    )
    session.add(sc)
    session.commit()
    session.refresh(sc)
    out = _sched_out(sc)
    await ws_hub.send_to_user(invitee_id, {"type": "call:scheduled", "scheduled_call": out})
    return out


@router.post("/calls/scheduled/{sid}/respond")
async def respond_scheduled_call(
    sid: str,
    body: RespondScheduledCallIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    sc = session.get(ScheduledCall, sid)
    if sc is None or user.id not in (sc.proposer_id, sc.invitee_id):
        raise HTTPException(404, "Scheduled call not found")
    if body.action not in ("accept", "decline", "reschedule", "cancel"):
        raise HTTPException(400, "Invalid action")
    if body.action in ("accept", "decline") and sc.invitee_id != user.id:
        raise HTTPException(403, "Only the invitee can accept or decline")
    if body.action == "reschedule":
        if not body.scheduled_for_utc:
            raise HTTPException(400, "scheduled_for_utc required for reschedule")
        try:
            dt = datetime.fromisoformat(body.scheduled_for_utc.replace("Z", "+00:00"))
            sc.scheduled_for_utc = (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt).astimezone(timezone.utc)
        except ValueError:
            raise HTTPException(400, "Invalid scheduled_for_utc timestamp")
        sc.status = "rescheduled"
    else:
        sc.status = {"accept": "accepted", "decline": "declined", "cancel": "cancelled"}[body.action]
    session.add(sc)
    session.commit()
    session.refresh(sc)
    out = _sched_out(sc)
    other_id = sc.invitee_id if sc.proposer_id == user.id else sc.proposer_id
    await ws_hub.send_to_user(other_id, {"type": "call:scheduled_update", "scheduled_call": out})
    return out


# ---------- Presence & Swap Preferences ----------


class PresencePrefsIn(BaseModel):
    show_online_status: bool | None = None
    interests: list[str] | None = None
    preferred_destinations: list[str] | None = None
    flexible_dates: bool | None = None


@router.get("/presence/preferences")
def get_presence_prefs(user: User = Depends(current_user), session: Session = Depends(get_session)):
    assert user.id is not None
    pref = session.get(UserPresencePref, user.id)
    if pref is None:
        return {
            "show_online_status": True,
            "interests": [],
            "preferred_destinations": [],
            "flexible_dates": True,
        }
    return {
        "show_online_status": pref.show_online_status,
        "interests": json.loads(pref.interests_json or "[]"),
        "preferred_destinations": json.loads(pref.preferred_destinations_json or "[]"),
        "flexible_dates": pref.flexible_dates,
    }


@router.put("/presence/preferences")
def update_presence_prefs(
    body: PresencePrefsIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    pref = session.get(UserPresencePref, user.id) or UserPresencePref(user_id=user.id)
    if body.show_online_status is not None:
        pref.show_online_status = body.show_online_status
    if body.interests is not None:
        pref.interests_json = json.dumps([s.strip() for s in body.interests if s.strip()][:20])
    if body.preferred_destinations is not None:
        pref.preferred_destinations_json = json.dumps(
            [s.strip() for s in body.preferred_destinations if s.strip()][:20]
        )
    if body.flexible_dates is not None:
        pref.flexible_dates = body.flexible_dates
    pref.updated_at = utcnow()
    session.add(pref)
    session.commit()
    session.refresh(pref)
    return {
        "show_online_status": pref.show_online_status,
        "interests": json.loads(pref.interests_json or "[]"),
        "preferred_destinations": json.loads(pref.preferred_destinations_json or "[]"),
        "flexible_dates": pref.flexible_dates,
    }
