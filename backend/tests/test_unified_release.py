import io
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app import db
from app.main import app
from app.models import User
from app.seed import seed
from scripts.migrate import run_migrations
from scripts.migrate_sqlite_to_postgres import migrate_data


@pytest.fixture()
def client(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)

    def get_session():
        with Session(engine) as s:
            yield s

    monkeypatch.setenv("SEED_ON_START", "0")
    monkeypatch.setenv("DISABLE_RATE_LIMIT", "1")
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(db, "engine", engine)
    app.dependency_overrides[db.get_session] = get_session
    with TestClient(app) as c:
        yield c, engine
    app.dependency_overrides.clear()


def login(c: TestClient, email: str) -> dict[str, str]:
    r = c.post("/auth/login", json={"email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (60, 60), color=(40, 120, 200))
    exif = img.getexif()
    exif[0x010F] = "TestCamera"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def test_sofa_two_helpers_atomic_capacity_chat_reviews_and_zero_credit_impact(client):
    c, _ = client
    owner = login(c, "srini@example.com")
    vol1 = login(c, "meera@example.com")
    vol2 = login(c, "dan@example.com")
    vol3 = login(c, "aisha@example.com")

    owner_credits_before = c.get("/me", headers=owner).json()["credits"]
    vol1_credits_before = c.get("/me", headers=vol1).json()["credits"]

    # Create help request for 2 helpers to move a sofa
    r = c.post(
        "/community/listings",
        json={
            "listing_type": "help_request",
            "category": "moving",
            "title": "Move a 3-seat sofa Saturday",
            "description": "Need two neighbors to carry a sofa up one flight of stairs.",
            "city": "Charlotte, NC",
            "zip_code": "28203",
            "neighborhood": "South End",
            "schedule_note": "Saturday 10 AM",
            "help_capacity": 2,
            "idempotency_key": "sofa-req-1",
        },
        headers=owner,
    )
    assert r.status_code == 201, r.text
    listing = r.json()
    assert listing["help_capacity"] == 2

    # Retry with same idempotency key returns same listing without duplicate
    r_dup = c.post(
        "/community/listings",
        json={
            "listing_type": "help_request",
            "category": "moving",
            "title": "Move a 3-seat sofa Saturday",
            "description": "Need two neighbors to carry a sofa up one flight of stairs.",
            "city": "Charlotte, NC",
            "zip_code": "28203",
            "help_capacity": 2,
            "idempotency_key": "sofa-req-1",
        },
        headers=owner,
    )
    assert r_dup.json()["id"] == listing["id"]

    # Three volunteers offer to help
    o1 = c.post(f"/community/listings/{listing['id']}/offers", json={"message": "I can help!"}, headers=vol1).json()
    o2 = c.post(f"/community/listings/{listing['id']}/offers", json={"message": "Count me in!"}, headers=vol2).json()
    o3 = c.post(f"/community/listings/{listing['id']}/offers", json={"message": "Happy to pitch in"}, headers=vol3).json()

    # Simultaneous acceptance of 3 offers when capacity=2 -> exactly 2 succeed, 1 gets 409
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(
            pool.map(lambda oid: c.post(f"/community/offers/{oid}/accept", headers=owner).status_code, [o1["id"], o2["id"], o3["id"]])
        )
    assert results.count(200) == 2
    assert results.count(409) == 1

    # Find an accepted offer and an unrelated 3rd party
    offers = c.get(f"/community/listings/{listing['id']}/offers", headers=owner).json()
    accepted = [o for o in offers if o["status"] == "accepted"]
    assert len(accepted) == 2
    target_offer = accepted[0]
    vol_map = {c.get("/me", headers=h).json()["id"]: h for h in (vol1, vol2, vol3)}
    participant_hdr = vol_map[target_offer["requester_id"]]
    outsider_hdr = login(c, "mike@example.com")

    # Private chat works for participants, returns 403 for unrelated 3rd user
    assert c.post(f"/community/offers/{target_offer['id']}/messages", json={"body": "See you at 10!"}, headers=owner).status_code == 201
    assert c.get(f"/community/offers/{target_offer['id']}/messages", headers=participant_hdr).status_code == 200
    assert c.get(f"/community/offers/{target_offer['id']}/messages", headers=outsider_hdr).status_code == 403
    assert c.post(f"/community/offers/{target_offer['id']}/messages", json={"body": "Snooping"}, headers=outsider_hdr).status_code == 403

    # Review blocked before completion
    assert c.post(f"/community/offers/{target_offer['id']}/reviews", json={"rating": 5}, headers=owner).status_code == 409

    # Mutual completion
    assert c.post(f"/community/offers/{target_offer['id']}/complete", headers=owner).json()["status"] == "accepted"
    assert c.post(f"/community/offers/{target_offer['id']}/complete", headers=participant_hdr).json()["status"] == "completed"

    # Completion-gated review works once, outsider blocked
    assert c.post(f"/community/offers/{target_offer['id']}/reviews", json={"rating": 5, "body": "Super helpful!"}, headers=owner).status_code == 201
    assert c.post(f"/community/offers/{target_offer['id']}/reviews", json={"rating": 5}, headers=owner).status_code == 409
    assert c.post(f"/community/offers/{target_offer['id']}/reviews", json={"rating": 5}, headers=outsider_hdr).status_code == 403

    # Home-exchange credits MUST NEVER change from community actions
    assert c.get("/me", headers=owner).json()["credits"] == owner_credits_before
    assert c.get("/me", headers=vol1).json()["credits"] == vol1_credits_before


def test_giveaway_single_recipient_and_loan_return_and_content_filter(client):
    c, _ = client
    owner = login(c, "srini@example.com")
    u1 = login(c, "meera@example.com")
    u2 = login(c, "dan@example.com")

    # Content filter blocks monetization & vehicle share
    assert c.post(
        "/community/listings",
        json={"listing_type": "giveaway", "title": "Chair $20 Venmo", "description": "Pay via venmo"},
        headers=owner,
    ).status_code == 400
    assert c.post(
        "/community/listings",
        json={"listing_type": "lend", "title": "Lend my car for weekend", "description": "Car share available"},
        headers=owner,
    ).status_code == 400

    # Unique giveaway allows only 1 recipient
    gw = c.post(
        "/community/listings",
        json={"listing_type": "giveaway", "title": "Free lamp", "description": "Working desk lamp", "help_capacity": 5},
        headers=owner,
    ).json()
    assert gw["help_capacity"] == 1
    o1 = c.post(f"/community/listings/{gw['id']}/offers", json={"message": "Interested!"}, headers=u1).json()
    o2 = c.post(f"/community/listings/{gw['id']}/offers", json={"message": "Me too!"}, headers=u2).json()
    assert c.post(f"/community/offers/{o1['id']}/accept", headers=owner).status_code == 200
    assert c.post(f"/community/offers/{o2['id']}/accept", headers=owner).status_code == 409

    # Borrow/lend return lifecycle
    loan = c.post(
        "/community/listings",
        json={"listing_type": "lend", "title": "Lend step ladder", "description": "6ft aluminum ladder"},
        headers=owner,
    ).json()
    lo = c.post(f"/community/listings/{loan['id']}/offers", json={"message": "Need for Sunday"}, headers=u1).json()
    assert c.post(f"/community/offers/{lo['id']}/accept", headers=owner).status_code == 200
    ret = c.post(f"/community/offers/{lo['id']}/return", headers=owner).json()
    assert ret["returned"] is True and ret["status"] == "completed"


def test_blocking_moderation_media_and_account_deletion(client):
    c, engine = client
    u1 = login(c, "srini@example.com")
    u2 = login(c, "dan@example.com")
    u1_id = c.get("/me", headers=u1).json()["id"]
    u2_id = c.get("/me", headers=u2).json()["id"]

    # Image upload strips EXIF, signed URL works, tampered URL fails
    up = c.post("/media/upload", files={"file": ("photo.jpg", _make_jpeg_with_exif(), "image/jpeg")}, data={"scope": "avatar"}, headers=u1)
    assert up.status_code == 201, up.text
    obj_path = up.json()["object_path"]
    signed = up.json()["signed_url"]
    got = c.get(signed)
    assert got.status_code == 200
    assert Image.open(io.BytesIO(got.content)).getexif().get(0x010F) is None
    assert c.get(signed + "tamper").status_code == 403
    assert c.delete("/media", params={"object_path": obj_path}, headers=u2).status_code == 403

    # Blocking prevents profile view & media access bidirectionally
    assert c.post(f"/blocks/{u2_id}", headers=u1).status_code == 201
    assert c.get(f"/users/{u2_id}", headers=u1).status_code == 404
    assert c.get(f"/users/{u1_id}", headers=u2).status_code == 404
    assert c.get("/media/signed-url", params={"object_path": obj_path}, headers=u2).status_code == 403

    # Report & moderator role enforcement
    rep = c.post("/reports", json={"resource_type": "user", "resource_id": str(u2_id), "reason": "Spam"}, headers=u1)
    assert rep.status_code == 201
    assert c.get("/admin/reports", headers=u1).status_code == 403

    with Session(engine) as s:
        mod = s.get(User, u1_id)
        mod.role = "moderator"
        s.add(mod)
        s.commit()
    assert len(c.get("/admin/reports", headers=u1).json()) >= 1

    # Public web deletion page & in-app deletion revokes session immediately
    assert c.get("/public/account-deletion").status_code == 200
    assert c.get("/public/privacy").status_code == 200
    assert c.get("/public/terms").status_code == 200
    assert c.get("/public/support").status_code == 200

    del_resp = c.post("/me/deletion-request", json={"reason": "Done testing", "confirm_password": "password123"}, headers=u2)
    assert del_resp.status_code == 201
    assert del_resp.json()["sessions_revoked"] is True
    assert c.get("/me", headers=u2).status_code == 403


def test_migrations_idempotent_and_data_migration_preserves_credits(tmp_path):
    src_db = tmp_path / "source.db"
    dst_db = tmp_path / "target.db"
    src_url = f"sqlite:///{src_db}"
    dst_url = f"sqlite:///{dst_db}"

    assert run_migrations(src_url) == ["001_initial_schema.sql"]
    assert run_migrations(src_url) == []

    src_engine = create_engine(src_url)
    with Session(src_engine) as s:
        seed(s)

    summary = migrate_data(src_url, dst_url)
    assert summary["user"][0] == summary["user"][1] == 6
    assert summary["home"][0] == summary["home"][1] == 6
    assert summary["community_listings"][0] == summary["community_listings"][1] == 3


def test_production_hardening_headers_logging_and_guards(client, monkeypatch):
    import json
    import logging
    import os
    import subprocess
    import sys

    from app import main as main_mod
    from app.logging_config import JsonFormatter

    c, _ = client
    r = c.get("/health")
    assert r.status_code == 200
    assert r.headers.get("X-Request-ID")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("Permissions-Policy")

    # /health returns 503 when database health check fails
    monkeypatch.setattr(main_mod, "check_db_health", lambda: False)
    unhealthy = c.get("/health")
    assert unhealthy.status_code == 503
    assert unhealthy.json()["ok"] is False

    # JSON formatter keeps structured request fields and redacts sensitive keys
    fmt = JsonFormatter()
    rec = logging.LogRecord("swapnest.api", logging.INFO, __file__, 1, "http_request", (), None)
    rec.method = "GET"
    rec.path = "/health"
    rec.status_code = 200
    rec.request_id = "req-123"
    rec.extra_data = {"password": "secret", "service_role_key": "abc", "safe": "ok"}
    parsed = json.loads(fmt.format(rec))
    assert parsed["method"] == "GET"
    assert parsed["request_id"] == "req-123"
    assert parsed["password"] == "[REDACTED]"
    assert parsed["service_role_key"] == "[REDACTED]"
    assert parsed["safe"] == "ok"

    # Production guards fail closed on SQLite, weak SECRET_KEY, and wildcard CORS
    env_sqlite = {**os.environ, "APP_ENV": "production", "DATABASE_URL": "sqlite:///./bad.db"}
    p1 = subprocess.run([sys.executable, "-c", "import app.db"], env=env_sqlite, capture_output=True, text=True)
    assert p1.returncode != 0 and "PostgreSQL" in p1.stderr

    env_weak = {
        **os.environ,
        "APP_ENV": "production",
        "DATABASE_URL": "postgresql://u:p@localhost:5432/db",
        "SECRET_KEY": "short",
    }
    p2 = subprocess.run([sys.executable, "-c", "import app.security"], env=env_weak, capture_output=True, text=True)
    assert p2.returncode != 0 and "SECRET_KEY" in p2.stderr

    env_cors = {
        **os.environ,
        "APP_ENV": "production",
        "DATABASE_URL": "postgresql://u:p@localhost:5432/db",
        "SECRET_KEY": "a" * 40,
        "CORS_ORIGINS": "*",
    }
    p3 = subprocess.run([sys.executable, "-c", "import app.main"], env=env_cors, capture_output=True, text=True)
    assert p3.returncode != 0 and "CORS_ORIGINS" in p3.stderr
