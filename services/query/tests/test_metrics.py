"""OMNI-713: `GET /metrics/sm1` reads the result file; it measures nothing."""

import json

import pytest
from fastapi.testclient import TestClient

from app import metrics
from app.deps import get_current_user
from app.main import app

client = TestClient(app)

RESULT = {
    "recall_at_5": 0.72,
    "baseline": 0.6,
    "n_queries": 50,
    "by_kind": {
        "scene": {"frame": 0.8, "clip": 0.5, "fused": 0.8, "fused_equal": 0.76, "chance": 0.385, "n_queries": 25},
        "action": {"frame": 0.4, "clip": 0.6, "fused": 0.64, "fused_equal": 0.6, "chance": 0.117, "n_queries": 25},
    },
    "measured_at": "2026-10-31T12:00:00+00:00",
    "queries": [{"query_id": "a01"}],
}


@pytest.fixture
def logged_in():
    app.dependency_overrides[get_current_user] = lambda: object()
    yield
    app.dependency_overrides.pop(get_current_user, None)


def test_the_result_file_is_answered_as_written(logged_in, tmp_path, monkeypatch):
    path = tmp_path / "sm1_result.json"
    path.write_text(json.dumps(RESULT))
    monkeypatch.setattr(metrics, "SM1_RESULT", path)

    response = client.get("/metrics/sm1")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"recall_at_5", "baseline", "n_queries", "by_kind", "measured_at"}
    assert body["recall_at_5"] == 0.72
    assert body["baseline"] == 0.6
    assert body["n_queries"] == 50
    assert body["by_kind"]["action"]["fused"] == 0.64
    assert body["by_kind"]["scene"]["chance"] == 0.385


def test_before_it_is_measured_it_says_so(logged_in, tmp_path, monkeypatch):
    monkeypatch.setattr(metrics, "SM1_RESULT", tmp_path / "missing.json")

    response = client.get("/metrics/sm1")

    assert response.status_code == 404
    assert response.json()["detail"] == metrics.NOT_MEASURED


def test_it_needs_a_login():
    assert client.get("/metrics/sm1").status_code == 401


def test_sm5_is_the_committed_held_out_result_per_seed_and_the_mean(logged_in):
    """OMNI-1105: the committed file (OMNI-1104's held-out record), served read-only."""
    response = client.get("/metrics/sm5")

    assert response.status_code == 200
    rows = response.json()
    assert all(set(r) == {"held_out_domain", "transfer_acc", "scratch_acc", "lift_pct", "budget", "seed", "passes"}
               for r in rows)
    assert [r["seed"] for r in rows] == [0, 1, 2, None]
    mean = rows[-1]
    assert mean["held_out_domain"] == "surveillance" and mean["passes"] is True
    assert round(mean["transfer_acc"], 4) == 0.6771 and round(mean["scratch_acc"], 4) == 0.4022
    assert round(mean["lift_pct"], 1) == 68.3
    assert mean["budget"] == {"slice_videos": 98, "slice_event_videos": 30, "slice_samples": 6510, "epochs": 120,
                              "steps": 3120}
    for r in rows[:-1]:
        assert r["lift_pct"] == pytest.approx(100 * (r["transfer_acc"] - r["scratch_acc"]) / r["scratch_acc"])
        assert r["passes"] is None


def test_sm5_before_it_is_measured_says_so_and_needs_a_login(logged_in, tmp_path, monkeypatch):
    monkeypatch.setattr(metrics, "SM5_RESULT", tmp_path / "missing.json")
    response = client.get("/metrics/sm5")
    assert response.status_code == 404
    assert response.json()["detail"] == metrics.SM5_NOT_MEASURED
    app.dependency_overrides.pop(get_current_user, None)
    assert client.get("/metrics/sm5").status_code == 401


def test_sm5_answers_get_only():
    assert client.post("/metrics/sm5").status_code == 405
