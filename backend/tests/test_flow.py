from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app import db
from app.main import app
from app.seed import seed


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)

    def get_session():
        with Session(engine) as s:
            yield s

    monkeypatch.setenv("SEED_ON_START", "0")
    monkeypatch.setattr(db, "engine", engine)
    app.dependency_overrides[db.get_session] = get_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login(client, email):
    r = client.post("/auth/login", json={"email": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_signup_requires_terms(client):
    r = client.post("/auth/signup", json={"name": "A", "email": "a@b.com", "password": "password123"})
    assert r.status_code == 400
    r = client.post("/auth/signup", json={"name": "A", "email": "a@b.com", "password": "password123", "accept_terms": True})
    assert r.status_code == 200
    assert r.json()["user"]["credits"] == 300


def test_search_and_chain(client):
    h = login(client, "srini@example.com")
    results = client.get("/search", params={"city": "Boston", "nights": 5}, headers=h).json()
    assert results and results[0]["home"]["city"] == "Boston"
    chains = client.get("/chains", headers=h).json()
    assert chains and chains[0]["size"] == 3
    steps = [
        {"home_id": s["home"]["id"], "guest_id": s["guest"]["id"], "start": s["start"], "end": s["end"]}
        for s in chains[0]["steps"]
    ]
    r = client.post("/chains/propose", json={"steps": steps}, headers=h)
    assert r.status_code == 200, r.text
    assert len(r.json()["swaps"]) == 3


def test_full_swap_lifecycle(client):
    guest = login(client, "srini@example.com")
    host = login(client, "dan@example.com")
    home = client.get("/search", params={"city": "New York", "nights": 3}, headers=guest).json()[0]
    body = {"home_id": home["home"]["id"], "start": home["start"], "end": home["end"], "note": "Hi!", "accept_rules": True}
    swap = client.post("/swaps", json=body, headers=guest).json()
    before = client.get("/me", headers=guest).json()["credits"]

    assert client.post(f"/swaps/{swap['id']}/accept", headers=host).json()["status"] == "accepted"
    assert client.get("/me", headers=guest).json()["credits"] == before - swap["credits"]
    # dates are now blocked for others
    again = client.post("/swaps", json=body, headers=login(client, "aisha@example.com"))
    assert again.status_code == 400

    assert client.post(f"/swaps/{swap['id']}/checkin", headers=guest).status_code == 400
    client.post(f"/swaps/{swap['id']}/sign", headers=guest)
    client.post(f"/swaps/{swap['id']}/sign", headers=host)
    assert client.post(f"/swaps/{swap['id']}/checkin", headers=guest).status_code == 200
    assert client.post(f"/swaps/{swap['id']}/checkout", headers=guest).status_code == 200
    host_before = client.get("/me", headers=host).json()["credits"]
    assert client.post(f"/swaps/{swap['id']}/complete", headers=host).json()["status"] == "completed"
    assert client.get("/me", headers=host).json()["credits"] == host_before + swap["credits"]
    r = client.post(f"/swaps/{swap['id']}/review", json={"rating": 5, "body": "Great"}, headers=guest)
    assert r.json()["reviewed"] is True
    assert client.post(f"/swaps/{swap['id']}/review", json={"rating": 5}, headers=guest).status_code == 400


def test_late_cancellation_splits_credits(client):
    guest = login(client, "aisha@example.com")
    host = login(client, "dan@example.com")
    home = client.get("/search", params={"city": "New York", "nights": 2}, headers=guest).json()[0]
    start = date.fromisoformat(home["start"])
    assert (start - date.today()).days >= 14
    swap = client.post(
        "/swaps",
        json={"home_id": home["home"]["id"], "start": home["start"], "end": home["end"], "accept_rules": True},
        headers=guest,
    ).json()
    client.post(f"/swaps/{swap['id']}/accept", headers=host)
    r = client.post(f"/swaps/{swap['id']}/cancel", headers=guest).json()
    assert r["refund"] == swap["credits"]


def test_refund_policy():
    from app.policy import guest_refund

    today = date(2026, 1, 1)
    assert guest_refund(100, today + timedelta(days=20), today) == 100
    assert guest_refund(100, today + timedelta(days=10), today) == 50
    assert guest_refund(100, today + timedelta(days=3), today) == 0


def test_private_circle_needs_code(client):
    h = login(client, "dan@example.com")
    names = [c["name"] for c in client.get("/circles", headers=h).json()]
    assert "NC State Alumni" not in names
    assert client.post("/circles/join", json={"join_code": "nope"}, headers=h).status_code == 404
    assert client.post("/circles/join", json={"join_code": "wolf42"}, headers=h).json()["is_member"] is True
