import io
import os
import pathlib

os.environ["DATABASE_URL"] = "sqlite:///./test_media_swapnest.db"
os.environ["SEED_ON_START"] = "0"
os.environ["DISABLE_RATE_LIMIT"] = "1"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["LOCAL_STORAGE_DIR"] = "./.test_media_store"

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlmodel import Session, SQLModel

from app.db import engine
from app.main import app
from app.models import Block
from scripts.migrate import run_migrations
from scripts.migrate_sqlite_to_postgres import migrate_data


@pytest.fixture(autouse=True)
def reset_env():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield
    SQLModel.metadata.drop_all(engine)
    store = pathlib.Path("./.test_media_store")
    if store.exists():
        for p in sorted(store.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            else:
                p.rmdir()


client = TestClient(app)


def make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (32, 32), color=(11, 79, 69))
    exif = img.getexif()
    exif[271] = "SecretCameraMake"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def signup(email: str, name: str):
    res = client.post(
        "/auth/signup",
        json={
            "display_name": name,
            "email": email,
            "password": "password123",
            "city": "Charlotte, NC",
            "zip_code": "28203",
            "neighborhood": "South End",
            "accept_terms": True,
            "is_adult": True,
        },
    )
    assert res.status_code == 200
    return res.json()


def test_media_upload_exif_strip_signed_url_and_delete():
    a = signup("alice@example.com", "Alice")
    b = signup("bob@example.com", "Bob")
    hdr_a = {"Authorization": f"Bearer {a['token']}"}
    hdr_b = {"Authorization": f"Bearer {b['token']}"}

    # Unauthenticated upload rejected
    raw_jpg = make_jpeg_with_exif()
    assert client.post("/media/upload", files={"file": ("a.jpg", raw_jpg, "image/jpeg")}).status_code == 401

    # Unsupported MIME rejected
    assert (
        client.post(
            "/media/upload",
            headers=hdr_a,
            files={"file": ("bad.txt", b"hello", "text/plain")},
        ).status_code
        == 415
    )

    # Valid upload succeeds and returns time-limited signed URL
    up = client.post(
        "/media/upload",
        headers=hdr_a,
        files={"file": ("sofa.jpg", raw_jpg, "image/jpeg")},
    )
    assert up.status_code == 200
    body = up.json()
    obj_path = body["object_path"]
    assert obj_path.startswith(f"{a['user']['id']}/")
    assert body["expires_in"] == 300

    # Signed URL serves stripped image (no EXIF)
    fetched = client.get(body["signed_url"])
    assert fetched.status_code == 200
    assert fetched.headers["content-type"] == "image/jpeg"
    with Image.open(io.BytesIO(fetched.content)) as cleaned:
        assert len(cleaned.getexif()) == 0

    # Tampered signature rejected
    tampered = body["signed_url"] + "deadbeef"
    assert client.get(tampered).status_code == 403

    # Bob cannot delete Alice's image
    assert client.delete("/media", params={"object_path": obj_path}, headers=hdr_b).status_code == 403

    # Blocked user cannot request signed URL for Alice's image
    with Session(engine) as session:
        session.add(Block(blocker_id=a["user"]["id"], blocked_id=b["user"]["id"]))
        session.commit()
    assert client.get("/media/signed-url", params={"object_path": obj_path}, headers=hdr_b).status_code == 404

    # Alice deletes her image -> gone
    deleted = client.delete("/media", params={"object_path": obj_path}, headers=hdr_a)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    assert client.get("/media/signed-url", params={"object_path": obj_path}, headers=hdr_a).status_code == 404


def test_migration_runner_and_data_migration(tmp_path):
    src_db = tmp_path / "source.db"
    dst_db = tmp_path / "target.db"

    src_engine = create_engine(f"sqlite:///{src_db}")
    first = run_migrations(src_engine)
    assert "001_initial_schema.sql" in first
    # Idempotent second run applies nothing
    assert run_migrations(src_engine) == []

    # Seed one profile in source DB and migrate to target DB
    with src_engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO profiles (id, email, password_hash, display_name) VALUES ('u-1', 'mig@example.com', 'hash', 'Migrated User')"
        )

    counts = migrate_data(f"sqlite:///{src_db}", f"sqlite:///{dst_db}")
    assert counts["profiles"] == (1, 1)
    # Re-running data migration is idempotent (ON CONFLICT DO NOTHING)
    counts2 = migrate_data(f"sqlite:///{src_db}", f"sqlite:///{dst_db}")
    assert counts2["profiles"] == (1, 1)
