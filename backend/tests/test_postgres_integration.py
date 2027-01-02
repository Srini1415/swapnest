"""Real PostgreSQL 16 integration, migration, concurrency, and backup/restore tests.

Executed automatically in GitHub Actions against a PostgreSQL 16 service container
and locally against Docker PostgreSQL when `TEST_POSTGRES_URL` is set.
"""

from concurrent.futures import ThreadPoolExecutor
import io
import os
import pathlib
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, text
from sqlmodel import Session, select

from app import db as db_mod
from app.main import app
from app.models import User
from app.seed import seed
from scripts.migrate import run_migrations
from scripts.migrate_sqlite_to_postgres import migrate_data

PG_URL = os.getenv("TEST_POSTGRES_URL", "").strip()
pytestmark = pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set; skipping real PostgreSQL suite")


def _reset_public_schema(pg_url: str) -> None:
    eng = create_engine(db_mod.normalize_database_url(pg_url))
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    eng.dispose()


def _login(c: TestClient, email: str, password: str = "password123") -> dict[str, str]:
    r = c.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_postgres_sqlite_migration_relationships_credits_and_sequences(tmp_path):
    _reset_public_schema(PG_URL)

    # 1. Build a populated SQLite database with seed data + community activity
    src_db = tmp_path / "legacy_sqlite.db"
    src_url = f"sqlite:///{src_db}"
    assert run_migrations(src_url) == [
        "001_initial_schema.sql",
        "002_auth_tokens_and_trust.sql",
        "003_neighborhood_social.sql",
        "004_global_social_realtime.sql",
    ]
    src_engine = create_engine(src_url)
    with Session(src_engine) as s:
        seed(s)

    # 2. Migrate SQLite -> real PostgreSQL 16
    summary = migrate_data(src_url, PG_URL)
    assert summary["user"] == (6, 6)
    assert summary["home"] == (6, 6)
    assert summary["community_listings"] == (6, 6)

    # 3. Re-run migration to prove idempotency
    summary_again = migrate_data(src_url, PG_URL)
    assert summary_again["user"] == (6, 6)
    assert run_migrations(PG_URL) == []

    # 4. Verify credit sum parity, FK relationships, and synced SERIAL sequences on PostgreSQL
    with src_engine.connect() as s_conn:
        src_total_credits = s_conn.execute(text('SELECT SUM(credits) FROM "user"')).scalar()
    pg_engine = create_engine(db_mod.normalize_database_url(PG_URL))
    with pg_engine.connect() as conn:
        total_credits = conn.execute(text('SELECT SUM(credits) FROM "user"')).scalar()
        assert total_credits == src_total_credits
        joined_homes = conn.execute(
            text('SELECT COUNT(*) FROM home h JOIN "user" u ON u.id = h.owner_id')
        ).scalar()
        assert joined_homes == 6

    # Inserting a new user after migration must advance SERIAL sequence cleanly (no PK collision)
    with Session(pg_engine) as s:
        new_u = User(name="PostMig", email="postmig@example.com", password_hash="x")
        s.add(new_u)
        s.commit()
        s.refresh(new_u)
        assert new_u.id > 6
    pg_engine.dispose()


def test_postgres_concurrency_chain_escrow_safety_and_deletion(monkeypatch, tmp_path):
    _reset_public_schema(PG_URL)
    run_migrations(PG_URL)
    pg_engine = create_engine(db_mod.normalize_database_url(PG_URL))
    with Session(pg_engine) as s:
        seed(s)

    monkeypatch.setattr(db_mod, "engine", pg_engine)
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "pg_media"))

    def override_session():
        with Session(pg_engine) as s:
            yield s

    app.dependency_overrides[db_mod.get_session] = override_session
    try:
        with TestClient(app) as c:
            h_srini = _login(c, "srini@example.com")
            h_dan = _login(c, "dan@example.com")
            h_meera = _login(c, "meera@example.com")
            h_aisha = _login(c, "aisha@example.com")

            # /health reports real postgresql backend
            health = c.get("/health")
            assert health.status_code == 200
            assert health.json()["db_backend"] == "postgresql"
            assert health.json()["db_healthy"] is True

            # 1. Real PostgreSQL SELECT ... FOR UPDATE concurrency (capacity=2, 3 concurrent accepts)
            srini_credits_before = c.get("/me", headers=h_srini).json()["credits"]
            lst = c.post(
                "/community/listings",
                json={
                    "listing_type": "help_request",
                    "category": "moving",
                    "title": "Move sofa on PostgreSQL",
                    "description": "Need 2 neighbors for 30 minutes in South End.",
                    "city": "Charlotte, NC",
                    "zip_code": "28203",
                    "help_capacity": 2,
                },
                headers=h_srini,
            ).json()
            offer_ids = [
                c.post(f"/community/listings/{lst['id']}/offers", json={"message": "Ready"}, headers=hdr).json()["id"]
                for hdr in (h_dan, h_meera, h_aisha)
            ]

            def do_accept(oid: str) -> int:
                return c.post(f"/community/offers/{oid}/accept", headers=h_srini).status_code

            with ThreadPoolExecutor(max_workers=3) as pool:
                codes = list(pool.map(do_accept, offer_ids))
            assert codes.count(200) == 2
            assert codes.count(409) == 1
            assert c.get("/me", headers=h_srini).json()["credits"] == srini_credits_before

            # 2. 3-way chain consent + atomic escrow on real PostgreSQL
            chains = c.get("/chains", headers=h_srini).json()
            steps = [
                {"home_id": s["home"]["id"], "guest_id": s["guest"]["id"], "start": s["start"], "end": s["end"]}
                for s in chains[0]["steps"]
            ]
            prop = c.post("/chains/propose", json={"steps": steps}, headers=h_srini).json()
            chain_id = prop["chain_id"]
            with Session(pg_engine) as s:
                users = {
                    u.id: u
                    for u in s.exec(select(User).where(User.id.in_(prop["awaiting_consent_from"]))).all()
                }
            for uid in prop["awaiting_consent_from"]:
                resp = c.post(f"/chains/{chain_id}/consent", headers=_login(c, users[uid].email))
                assert resp.status_code == 200
            assert resp.json()["status"] == "accepted"

            # 3. Account deletion & PII removal on real PostgreSQL
            reg = c.post(
                "/auth/signup",
                json={
                    "name": "Temp PG User",
                    "email": "pg.delete@example.com",
                    "password": "password123",
                    "accept_terms": True,
                    "is_adult": True,
                },
            ).json()
            h_tmp = {"Authorization": f"Bearer {reg['token']}"}
            del_r = c.post(
                "/me/deletion-request",
                json={"reason": "PG drill", "confirm_password": "password123"},
                headers=h_tmp,
            )
            assert del_r.status_code == 201 and del_r.json()["sessions_revoked"] is True
            assert c.get("/me", headers=h_tmp).status_code == 403
    finally:
        app.dependency_overrides.clear()
        pg_engine.dispose()


def test_media_backup_and_restore_drill(monkeypatch, tmp_path):
    """Independent image-storage backup & restore drill with SHA-256 verification."""
    media_dir = tmp_path / "media_store"
    backup_dir = tmp_path / "media_backups"
    media_dir.mkdir()
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(media_dir))

    # Create a real JPEG object in storage
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(15, 118, 110)).save(buf, format="JPEG")
    original_bytes = buf.getvalue()
    obj_rel = pathlib.Path("1/community/sample.jpg")
    obj_file = media_dir / obj_rel
    obj_file.parent.mkdir(parents=True, exist_ok=True)
    obj_file.write_bytes(original_bytes)

    scripts_dir = pathlib.Path(__file__).resolve().parents[1] / "scripts"
    env = {
        **os.environ,
        "STORAGE_BACKEND": "local",
        "LOCAL_STORAGE_DIR": str(media_dir),
        "PYTHON_BIN": sys.executable,
    }
    p_bak = subprocess.run(
        ["bash", str(scripts_dir / "backup_media.sh"), str(backup_dir)],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "MEDIA_BACKUP_OK" in p_bak.stdout
    archives = list(backup_dir.glob("swapnest_media_*.tar.gz"))
    assert len(archives) == 1

    # Simulate total storage loss
    obj_file.unlink()
    assert not obj_file.exists()

    # Restore and verify exact byte-for-byte recovery
    p_res = subprocess.run(
        ["bash", str(scripts_dir / "restore_media.sh"), str(archives[0])],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "MEDIA_RESTORE_OK" in p_res.stdout
    assert obj_file.is_file()
    assert obj_file.read_bytes() == original_bytes
