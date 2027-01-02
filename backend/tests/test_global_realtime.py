from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.main import app


@pytest.fixture()
def client(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'rt_test.db'}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)

    def get_session():
        with Session(engine) as s:
            yield s

    monkeypatch.setenv("SEED_ON_START", "0")
    monkeypatch.setenv("DISABLE_RATE_LIMIT", "1")
    monkeypatch.setattr(db, "engine", engine)
    app.dependency_overrides[db.get_session] = get_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _signup(client: TestClient, name: str, email: str, city: str) -> tuple[dict, str]:
    r = client.post(
        "/auth/signup",
        json={
            "name": name,
            "email": email,
            "password": "Password123!",
            "city": city,
            "zip_code": "28203",
            "neighborhood": "Downtown",
            "is_adult_confirmed": True,
            "accept_terms": True,
        },
    )
    assert r.status_code in (200, 201), r.text
    data = r.json()
    return data["user"], data["token"]


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_two_account_realtime_chat_webrtc_and_scheduled_calls(client):
    u1, t1 = _signup(client, "Alice Global", "alice.rt@example.com", "Charlotte, NC")
    u2, t2 = _signup(client, "Bob Global", "bob.rt@example.com", "Orlando, FL")

    # 1. Start contact request (status=pending)
    r = client.post(
        "/dm/conversations",
        headers=_hdr(t1),
        json={"peer_user_id": u2["id"], "first_message": "Hi Bob, interested in a swap!"},
    )
    assert r.status_code == 201, r.text
    conv = r.json()
    cid = conv["id"]
    assert conv["status"] == "pending"
    assert conv["can_call"] is False

    # 2. Calling MUST be blocked before contact request is accepted
    blocked_call = client.post(
        "/calls/sessions",
        headers=_hdr(t1),
        json={"conversation_id": cid, "call_type": "voice"},
    )
    assert blocked_call.status_code == 403

    # 3. Connect BOTH independent accounts over real WebSockets
    with client.websocket_connect(f"/ws?token={t1}") as ws1, client.websocket_connect(f"/ws?token={t2}") as ws2:
        assert ws1.receive_json()["type"] == "connected"
        assert ws2.receive_json()["type"] == "connected"

        # WebRTC offer over WS must also be blocked while pending
        ws1.send_json({"type": "call:offer", "conversation_id": cid, "sdp": {"type": "offer", "sdp": "v=0"}})
        err = ws1.receive_json()
        assert err["type"] == "error"

        # 4. Bob accepts contact request -> Alice receives real-time status event
        acc = client.post(f"/dm/conversations/{cid}/respond", headers=_hdr(t2), json={"action": "accept"})
        assert acc.status_code == 200
        assert acc.json()["status"] == "accepted"
        assert ws1.receive_json()["type"] == "chat:contact_status"

        # 5. Alice sends real-time DM -> Bob receives over WS with delivered_at
        m_res = client.post(
            f"/dm/conversations/{cid}/messages",
            headers=_hdr(t1),
            json={"body": "Can we do a video walkthrough of our homes?"},
        )
        assert m_res.status_code == 201
        msg = m_res.json()
        assert msg["delivered_at"] is not None
        ws_msg = ws2.receive_json()
        assert ws_msg["type"] == "chat:message"
        assert ws_msg["message"]["id"] == msg["id"]

        # 6. Typing indicator over WS
        ws2.send_json({"type": "chat:typing", "conversation_id": cid, "is_typing": True})
        typing_evt = ws1.receive_json()
        assert typing_evt["type"] == "chat:typing"
        assert typing_evt["sender_id"] == u2["id"]

        # 7. Bob reads messages -> Alice gets read receipt over WS
        msgs = client.get(f"/dm/conversations/{cid}/messages", headers=_hdr(t2))
        assert msgs.status_code == 200
        assert len(msgs.json()) == 2
        read_evt = ws1.receive_json()
        assert read_evt["type"] == "chat:read"
        assert msg["id"] in read_evt["message_ids"]

        # 8. Bob reacts with emoji -> Alice gets reaction over WS
        react = client.post(f"/dm/messages/{msg['id']}/react", headers=_hdr(t2), json={"emoji": "❤️"})
        assert react.status_code == 200
        assert u2["id"] in react.json()["reactions"]["❤️"]
        assert ws1.receive_json()["type"] == "chat:reaction"

        # 9. Real WebRTC voice/video call session + SDP offer/answer/ICE signaling over WS
        ice = client.get("/calls/ice-config", headers=_hdr(t1))
        assert ice.status_code == 200
        assert len(ice.json()["iceServers"]) >= 1

        call_res = client.post(
            "/calls/sessions",
            headers=_hdr(t1),
            json={"conversation_id": cid, "call_type": "video"},
        )
        assert call_res.status_code == 201
        call_id = call_res.json()["id"]
        ring_evt = ws2.receive_json()
        assert ring_evt["type"] == "call:ring"
        assert ring_evt["call"]["id"] == call_id

        ws1.send_json(
            {
                "type": "call:offer",
                "conversation_id": cid,
                "call_id": call_id,
                "call_type": "video",
                "sdp": {"type": "offer", "sdp": "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF"},
            }
        )
        offer_evt = ws2.receive_json()
        assert offer_evt["type"] == "call:offer"
        assert offer_evt["from_user_id"] == u1["id"]

        ws2.send_json(
            {
                "type": "call:answer",
                "conversation_id": cid,
                "call_id": call_id,
                "sdp": {"type": "answer", "sdp": "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF"},
            }
        )
        ans_evt = ws1.receive_json()
        assert ans_evt["type"] == "call:answer"

        end_res = client.post(
            f"/calls/sessions/{call_id}/status",
            headers=_hdr(t1),
            json={"status": "ended"},
        )
        assert end_res.status_code == 200
        assert end_res.json()["status"] == "ended"
        assert ws2.receive_json()["type"] == "call:status"

        # 10. Scheduled call with UTC ISO timestamp for timezone conversion
        sc_res = client.post(
            "/calls/scheduled",
            headers=_hdr(t1),
            json={
                "conversation_id": cid,
                "call_type": "video",
                "scheduled_for_utc": "2027-02-10T18:30:00Z",
                "proposer_tz": "America/New_York",
                "note": "Quick home tour",
            },
        )
        assert sc_res.status_code == 201
        sc_id = sc_res.json()["id"]
        assert ws2.receive_json()["type"] == "call:scheduled"

        sc_acc = client.post(
            f"/calls/scheduled/{sc_id}/respond",
            headers=_hdr(t2),
            json={"action": "accept"},
        )
        assert sc_acc.status_code == 200
        assert sc_acc.json()["status"] == "accepted"
        assert ws1.receive_json()["type"] == "call:scheduled_update"


def test_worldwide_community_groups_and_reciprocal_home_matching(client):
    u1, t1 = _signup(client, "Priya Charlotte", "priya.match@example.com", "Charlotte, NC")
    u2, t2 = _signup(client, "Carlos Orlando", "carlos.match@example.com", "Orlando, FL")

    # 1. Community groups categories + organizer-authorized WhatsApp group + validation
    cats = client.get("/groups/categories")
    assert cats.status_code == 200
    keys = {c["key"] for c in cats.json()}
    assert {"telugu", "indian", "sports_cricket", "buy_nothing", "home_exchanges"}.issubset(keys)

    bad = client.post(
        "/groups",
        headers=_hdr(t1),
        json={
            "name": "Bad Link Group",
            "category": "telugu",
            "city": "Charlotte, NC",
            "platform": "whatsapp",
            "invite_url": "http://evil.example/steal",
            "organizer_authorized": True,
        },
    )
    assert bad.status_code == 400

    created = client.post(
        "/groups",
        headers=_hdr(t1),
        json={
            "name": "Charlotte Telugu Cricket & Potlucks",
            "description": "Weekend cricket & family potlucks",
            "category": "telugu",
            "city": "Charlotte, NC",
            "country": "USA",
            "language": "Telugu",
            "platform": "whatsapp",
            "invite_url": "https://chat.whatsapp.com/ExampleAuthorizedInvite",
            "organizer_authorized": True,
        },
    )
    assert created.status_code == 201, created.text
    gid = created.json()["id"]

    found = client.get("/groups?city=Charlotte&category=telugu&language=Telugu", headers=_hdr(t2))
    assert found.status_code == 200
    assert any(g["id"] == gid for g in found.json())

    joined = client.post(f"/groups/{gid}/join", headers=_hdr(t2))
    assert joined.status_code == 200
    assert joined.json()["member_count"] == 2
    assert joined.json()["joined_by_me"] is True

    # 2. Automatic Reciprocal Home Swap Matching (Charlotte <-> Orlando)
    h1 = client.post(
        "/homes",
        headers=_hdr(t1),
        json={
            "title": "3BR Sunny Home in Charlotte",
            "description": "Family home near parks",
            "city": "Charlotte",
            "state": "NC",
            "bedrooms": 3,
            "bathrooms": 2,
            "sleeps": 6,
            "credits_per_night": 50,
        },
    ).json()
    h2 = client.post(
        "/homes",
        headers=_hdr(t2),
        json={
            "title": "3BR Pool Home in Orlando",
            "description": "Close to parks",
            "city": "Orlando",
            "state": "FL",
            "bedrooms": 3,
            "bathrooms": 2,
            "sleeps": 6,
            "credits_per_night": 50,
        },
    ).json()
    start = (date.today() + timedelta(days=10)).isoformat()
    end = (date.today() + timedelta(days=20)).isoformat()
    assert client.post(f"/homes/{h1['id']}/availability", headers=_hdr(t1), json={"start": start, "end": end, "min_nights": 2}).status_code == 200
    assert client.post(f"/homes/{h2['id']}/availability", headers=_hdr(t2), json={"start": start, "end": end, "min_nights": 2}).status_code == 200

    # User 1 wants Orlando; User 2 wants Charlotte
    assert client.put("/presence/preferences", headers=_hdr(t1), json={"preferred_destinations": ["Orlando, FL"]}).status_code == 200
    assert client.put("/presence/preferences", headers=_hdr(t2), json={"preferred_destinations": ["Charlotte, NC"]}).status_code == 200

    matches = client.get("/swaps/reciprocal-matches", headers=_hdr(t1))
    assert matches.status_code == 200, matches.text
    data = matches.json()
    assert any(m["their_home"]["id"] == h2["id"] for m in data)
