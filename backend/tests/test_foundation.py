import os

os.environ["DATABASE_URL"] = "sqlite:///./test_swapnest.db"
os.environ["SEED_ON_START"] = "0"
os.environ["DISABLE_RATE_LIMIT"] = "1"

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, select

from app.db import engine
from app.main import app
from app.models import AccountStatus, AuditEvent, Block, Profile, UserRole


@pytest.fixture(autouse=True)
def reset_db():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield
    SQLModel.metadata.drop_all(engine)


client = TestClient(app)


def signup_user(email: str, display_name: str = "Alex Neighbor", **overrides):
    payload = {
        "display_name": display_name,
        "email": email,
        "password": "password123",
        "city": "Charlotte, NC",
        "zip_code": "28203",
        "neighborhood": "South End",
        "accept_terms": True,
        "is_adult": True,
        **overrides,
    }
    return client.post("/auth/signup", json=payload)


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_policies_and_public_deletion_page():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.headers["x-content-type-options"] == "nosniff"

    p = client.get("/policies")
    assert p.status_code == 200
    assert "prohibited" in p.json()

    d = client.get("/public/account-deletion")
    assert d.status_code == 200
    assert "Account &amp; Data Deletion" in d.text


def test_signup_validation_and_login_flow():
    assert signup_user("a@example.com", accept_terms=False).status_code == 400
    assert signup_user("a@example.com", is_adult=False).status_code == 400
    assert signup_user("not-an-email").status_code == 400
    assert signup_user("a@example.com", password="short").status_code == 422

    r = signup_user("alice@example.com", "Alice")
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["is_adult_confirmed"] is True
    assert body["user"]["role"] == "member"
    # Duplicate email rejected
    assert signup_user("alice@example.com", "Alice 2").status_code == 409

    # Wrong password rejected
    assert client.post("/auth/login", json={"email": "alice@example.com", "password": "wrong"}).status_code == 401
    # Correct login succeeds
    ok = client.post("/auth/login", json={"email": "alice@example.com", "password": "password123"})
    assert ok.status_code == 200
    # Unauthenticated /me rejected
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers=auth_headers(ok.json()["token"])).status_code == 200


def test_profile_update_rounds_coords_and_blocks_forged_fields():
    token = signup_user("alice@example.com", "Alice").json()["token"]

    # Attempting to forge role, account_status, or verification_signals is rejected by strict schema
    forged = client.patch("/me", json={"role": "admin"}, headers=auth_headers(token))
    assert forged.status_code == 422

    forged_sig = client.patch(
        "/me",
        json={"verification_signals": [{"signal_type": "linkedin_connected", "status": "verified"}]},
        headers=auth_headers(token),
    )
    assert forged_sig.status_code == 422

    # Valid update rounds coordinates to 2 decimal places
    updated = client.patch(
        "/me",
        json={"neighborhood": "NoDa", "rounded_lat": 35.247891, "rounded_lng": -80.805432},
        headers=auth_headers(token),
    )
    assert updated.status_code == 200
    u = updated.json()
    assert u["neighborhood"] == "NoDa"
    assert u["rounded_lat"] == 35.25
    assert u["rounded_lng"] == -80.81
    assert u["role"] == "member"


def test_verification_signals_never_fake_badges():
    token = signup_user("alice@example.com", "Alice").json()["token"]
    r = client.get("/me/verification-signals", headers=auth_headers(token))
    assert r.status_code == 200
    signals = {s["signal_type"]: s for s in r.json()["signals"]}
    assert signals["email_verified"]["status"] == "pending"
    assert signals["phone_verified"]["status"] == "unavailable"
    assert signals["linkedin_connected"]["status"] == "unavailable"
    assert all(s["status"] != "verified" for s in signals.values())


def test_public_profile_hides_pii_and_enforces_bidirectional_blocks():
    a = signup_user("alice@example.com", "Alice").json()
    b = signup_user("bob@example.com", "Bob").json()

    pub = client.get(f"/profiles/{b['user']['id']}", headers=auth_headers(a["token"]))
    assert pub.status_code == 200
    data = pub.json()
    assert data["display_name"] == "Bob"
    assert "email" not in data
    assert "password_hash" not in data
    assert "rounded_lat" not in data

    # When Bob blocks Alice, neither can view the other's public profile
    with Session(engine) as session:
        session.add(Block(blocker_id=b["user"]["id"], blocked_id=a["user"]["id"]))
        session.commit()

    assert client.get(f"/profiles/{b['user']['id']}", headers=auth_headers(a["token"])).status_code == 404
    assert client.get(f"/profiles/{a['user']['id']}", headers=auth_headers(b["token"])).status_code == 404


def test_suspended_account_and_moderator_authorization():
    a = signup_user("alice@example.com", "Alice").json()
    # Normal member cannot access admin audit events
    assert client.get("/admin/audit-events", headers=auth_headers(a["token"])).status_code == 403

    # Promote to moderator -> allowed
    with Session(engine) as session:
        prof = session.get(Profile, a["user"]["id"])
        assert prof is not None
        prof.role = UserRole.moderator
        session.add(prof)
        session.commit()

    audit_res = client.get("/admin/audit-events", headers=auth_headers(a["token"]))
    assert audit_res.status_code == 200
    assert len(audit_res.json()["events"]) >= 1

    # Suspend account -> both /me and /auth/login return 403
    with Session(engine) as session:
        prof = session.get(Profile, a["user"]["id"])
        assert prof is not None
        prof.account_status = AccountStatus.suspended
        session.add(prof)
        session.commit()

    assert client.get("/me", headers=auth_headers(a["token"])).status_code == 403
    assert client.post("/auth/login", json={"email": "alice@example.com", "password": "password123"}).status_code == 403


def test_account_deletion_request_and_audit():
    a = signup_user("alice@example.com", "Alice").json()
    r = client.post("/me/deletion-requests", json={"reason": "Moving away"}, headers=auth_headers(a["token"]))
    assert r.status_code == 200
    req_id = r.json()["id"]
    assert r.json()["status"] == "requested"

    # Idempotent if already open
    r2 = client.post("/me/deletion-requests", json={"reason": "Again"}, headers=auth_headers(a["token"]))
    assert r2.status_code == 200
    assert r2.json()["id"] == req_id

    listed = client.get("/me/deletion-requests", headers=auth_headers(a["token"]))
    assert listed.status_code == 200
    assert len(listed.json()["requests"]) == 1

    with Session(engine) as session:
        events = session.exec(select(AuditEvent).where(AuditEvent.action == "account.deletion_requested")).all()
        assert len(events) == 1
