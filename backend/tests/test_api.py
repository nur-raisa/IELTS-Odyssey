import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_login_profile_and_protected_routes():
    unauth = client.get("/api/profiles/me")
    assert unauth.status_code == 401

    login_resp = client.post("/api/auth/login", json={"identifier": "student@demo.com", "password": "student123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    prof = client.get("/api/profiles/me", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["email"] == "student@demo.com"

    resources = client.get("/api/resources?category=Reading", headers=headers)
    assert resources.status_code == 200
    assert len(resources.json()) >= 1

    trending = client.get("/api/resources/trending", headers=headers)
    assert trending.status_code == 200
    assert "leaderboard" in trending.json()

    vocab = client.get("/api/vocabulary?search=mitigate", headers=headers)
    assert vocab.status_code == 200
    assert any(v["word"] == "mitigate" for v in vocab.json()["items"])

    analytics = client.get("/api/analytics/student/me", headers=headers)
    assert analytics.status_code == 200
    assert "current_overall_band" in analytics.json()


def test_role_based_access_control():
    login_resp = client.post("/api/auth/login", json={"identifier": "student@demo.com", "password": "student123"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    forbidden = client.get("/api/analytics/retention", headers=headers)
    assert forbidden.status_code == 403


def test_duplicate_mock_booking_prevented():
    login_resp = client.post("/api/auth/login", json={"identifier": "student@demo.com", "password": "student123"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    sessions = client.get("/api/mocks/sessions", headers=headers).json()
    open_session = next((s for s in sessions if s["status"] == "Scheduled" and s["available_seats"] > 0 and not s["is_booked_by_me"]), None)
    if open_session:
        sid = open_session["session_id"]
        first = client.post(f"/api/mocks/sessions/{sid}/book", headers=headers)
        assert first.status_code == 201
        bid = first.json()["booking_id"]

        dup = client.post(f"/api/mocks/sessions/{sid}/book", headers=headers)
        assert dup.status_code == 409

        cancel = client.post(f"/api/mocks/bookings/{bid}/cancel", headers=headers)
        assert cancel.status_code == 200
