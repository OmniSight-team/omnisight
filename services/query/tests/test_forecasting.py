"""OMNI-1106: `GET /forecasting/settings`, pfm's registry passed on for the page.

pfm is replaced by a stub (monkeypatch), as ingestion is in the camera tests; the real answer is checked on the
running stack. Requires Postgres (`docker compose up -d`) for sign-in.
"""

import pytest
from app import pfm_client
from app.db import SessionLocal
from app.main import app
from app.models import User
from app.security import hash_password
from fastapi.testclient import TestClient
from omnisight_common import Role

client = TestClient(app)

EMAIL, PASSWORD = "omni1106-operator@omnisight.local", "Omni1106Pass!"
SERVED = {
    "model_run_id": "run-1",
    "settings": [
        {"domain": "surveillance", "event": "crime", "head": "ucf_crime", "step_s": 1.0, "window_s": 30.0, "theta": 0.5},
        {"domain": "traffic", "event": "crash", "head": "ccd", "step_s": 0.5, "window_s": 5.0, "theta": 0.25},
    ],
}


@pytest.fixture(scope="module")
def headers():
    with SessionLocal() as s:
        s.add(User(email=EMAIL, password_hash=hash_password(PASSWORD), role=Role.OPERATOR, is_active=True))
        s.commit()
    token = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).json()["access_token"]
    yield {"Authorization": f"Bearer {token}"}
    with SessionLocal() as s:
        s.query(User).filter(User.email == EMAIL).delete()
        s.commit()


def test_every_setting_says_whether_the_model_forecasts_for_it(headers, monkeypatch):
    monkeypatch.setattr(pfm_client, "served_settings", lambda: SERVED)
    resp = client.get("/forecasting/settings", headers=headers)

    assert resp.status_code == 200, resp.text
    assert resp.json() == [
        {"domain": "surveillance", "forecasting": True, "event": "crime", "model_run_id": "run-1"},
        {"domain": "sports", "forecasting": False, "event": None, "model_run_id": "run-1"},
        {"domain": "traffic", "forecasting": True, "event": "crash", "model_run_id": "run-1"},
    ]


def test_a_setting_added_to_the_registry_loses_its_mark_without_a_change_here(headers, monkeypatch):
    goal = {"domain": "sports", "event": "goal", "head": "sports", "step_s": 1.0, "window_s": 20.0, "theta": 0.4}
    monkeypatch.setattr(pfm_client, "served_settings", lambda: {**SERVED, "settings": [*SERVED["settings"], goal]})
    rows = client.get("/forecasting/settings", headers=headers).json()

    assert all(r["forecasting"] for r in rows) and rows[1]["event"] == "goal"


def test_no_model_means_every_setting_is_search_only(headers, monkeypatch):
    monkeypatch.setattr(pfm_client, "served_settings", lambda: {"model_run_id": None, "settings": []})

    assert not any(r["forecasting"] for r in client.get("/forecasting/settings", headers=headers).json())


def test_pfm_down_is_a_503_and_signing_in_is_required(headers, monkeypatch):
    def down():
        raise pfm_client.PfmUnavailableError("connection refused")

    monkeypatch.setattr(pfm_client, "served_settings", down)
    assert client.get("/forecasting/settings", headers=headers).status_code == 503
    assert client.get("/forecasting/settings").status_code == 401
