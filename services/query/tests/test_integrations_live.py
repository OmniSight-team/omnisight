"""OMNI-1503: the live alert routes, the call log and the rate limit behind the MCP service (FR-8, NFR-7; D-73).

Requires Postgres (`docker compose up -d`); runs on the test database (conftest). Search is stood in for (its
ranking is `test_search.py`'s); everything else is the real route on real rows.
"""

from datetime import UTC, datetime, timedelta

import pytest
from app import integrations_agent, integrations_auth
from app.db import SessionLocal
from app.integrations_auth import hash_key, new_key
from app.main import app
from app.models import Alert, ApiKey, ApiRequest, User, Video
from app.schemas import SearchOut, SearchTimingsOut
from app.security import hash_password
from fastapi.testclient import TestClient
from omnisight_common import AlertSeverity, AlertSource, Role, VideoSource, VideoStatus

client = TestClient(app)

EMAIL = "omni1503-operator@omnisight.local"
T0 = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
LIVE = "/integrations/agent/alerts/live"
POLL = "/integrations/agent/alerts/live/poll"


@pytest.fixture(scope="module", autouse=True)
def user():
    with SessionLocal() as s:
        s.add(User(email=EMAIL, password_hash=hash_password("Omni1503Pass!"), role=Role.OPERATOR, is_active=True))
        s.commit()
    yield
    with SessionLocal() as s:
        s.query(User).filter(User.email == EMAIL).delete(synchronize_session=False)  # keys and their log cascade
        s.query(ApiRequest).filter(ApiRequest.key_id.is_(None)).delete(synchronize_session=False)
        s.commit()


def _key(*scopes: str) -> tuple[int, dict[str, str]]:
    key = new_key()
    with SessionLocal() as s:
        row = ApiKey(name="omni1503", user_id=s.query(User.id).filter(User.email == EMAIL).scalar(),
                     key_hash=hash_key(key), scopes=list(scopes))
        s.add(row)
        s.commit()
        return row.id, {"Authorization": f"Bearer {key}"}


def _log(key_id: int) -> list[ApiRequest]:
    with SessionLocal() as s:
        return s.query(ApiRequest).filter(ApiRequest.key_id == key_id).order_by(ApiRequest.id).all()


@pytest.fixture
def video():
    with SessionLocal() as s:
        s.query(Alert).delete()
        v = Video(filename="omni1503.mp4", path="/data/videos/omni1503.mp4", source=VideoSource.UPLOAD,
                  size_bytes=1, status=VideoStatus.READY)
        s.add(v)
        s.commit()
        video_id = v.id
    yield video_id
    with SessionLocal() as s:
        s.query(Alert).delete()
        s.query(Video).filter(Video.id == video_id).delete()
        s.commit()


def _raise(video_id: int, n: int = 1, at: datetime = T0) -> list[int]:
    """`n` synthetic model alerts, as the scorer would raise them."""
    with SessionLocal() as s:
        rows = [Alert(video_id=video_id, event_type="Event coming: crime", confidence=0.9, expected_in_s=4.0,
                      severity=AlertSeverity.HIGH, source=AlertSource.MODEL, raised_at=at + timedelta(seconds=i))
                for i in range(n)]
        s.add_all(rows)
        s.commit()
        return [r.id for r in rows]


@pytest.fixture
def fake_search(monkeypatch):
    def search(**kwargs):
        return SearchOut(results=[], mode=kwargs["mode"], elapsed_ms=1.0, total=0, dropped=0,
                         timings=SearchTimingsOut(encode_ms=0.5, search_ms=0.5, fusion_ms=0.0, join_ms=0.0,
                                                  encode_cached=False))

    monkeypatch.setattr(integrations_agent.search, "search", search)


# --- The live resource and the stream's poll ---


def test_live_is_the_20_newest_alerts(video):
    ids = _raise(video, 25)
    _, headers = _key("alerts:stream")
    resp = client.get(LIVE, headers=headers)
    assert resp.status_code == 200
    assert [a["id"] for a in resp.json()] == ids[::-1][:20]
    assert "reviewed_by" not in resp.json()[0]


def test_live_and_poll_need_the_stream_scope(video):
    _, headers = _key("alerts:read", "search", "analyze")
    for path in (LIVE, POLL):
        resp = client.get(path, headers=headers)
        assert resp.status_code == 403
        assert resp.json()["detail"] == "key lacks scope alerts:stream"


def test_the_first_poll_only_says_where_the_stream_starts(video):
    ids = _raise(video, 3)
    _, headers = _key("alerts:stream")
    assert client.get(POLL, headers=headers).json() == {"last_id": ids[-1], "alerts": []}


def test_a_poll_delivers_the_alerts_raised_after_the_last_one_seen(video):
    _, headers = _key("alerts:stream")
    start = client.get(POLL, headers=headers).json()["last_id"]
    assert client.get(f"{POLL}?after={start}", headers=headers).json() == {"last_id": start, "alerts": []}
    new = _raise(video, 2)
    answer = client.get(f"{POLL}?after={start}", headers=headers).json()
    assert answer["last_id"] == new[-1]
    assert [a["id"] for a in answer["alerts"]] == new  # oldest first
    assert client.get(f"{POLL}?after={new[-1]}", headers=headers).json()["alerts"] == []


def test_a_revoked_key_is_refused_at_the_next_poll(video):
    key_id, headers = _key("alerts:stream")
    assert client.get(POLL, headers=headers).status_code == 200
    with SessionLocal() as s:
        s.get(ApiKey, key_id).revoked_at = datetime.now(UTC)
        s.commit()
    resp = client.get(POLL, headers=headers)
    assert resp.status_code == 401
    assert resp.json()["detail"] == "invalid or revoked key"


# --- Every call logged ---


def test_every_tool_call_is_logged_with_its_arguments_latency_and_status(video, fake_search):
    key_id, headers = _key("search", "alerts:read", "alerts:stream")
    client.get("/integrations/agent/search?q=person running&k=5", headers=headers)
    client.get("/integrations/agent/alerts?status=new&limit=3", headers=headers)
    client.get(LIVE, headers=headers)
    client.get("/integrations/agent/segments/999999999/analysis", headers=headers)  # refused: no analyze scope
    rows = _log(key_id)
    assert [(r.tool, r.args_summary, r.status) for r in rows] == [
        ("search_video_semantics", 'query="person running" k=5', 200),
        ("get_predictive_alerts", 'status="new" limit=3', 200),
        ("alerts://live", None, 200),
        ("analyze_temporal_action", "segment_id=999999999", 403),
    ]
    assert all(r.latency_ms >= 0 for r in rows)


def test_refused_and_failed_calls_are_logged_too(video):
    key_id, headers = _key("analyze")
    client.get("/integrations/agent/segments/999999999/analysis", headers=headers)  # unknown frame
    client.get("/integrations/agent/segments/0/analysis", headers=headers)  # invalid argument
    assert [(r.tool, r.status) for r in _log(key_id)] == [("analyze_temporal_action", 404),
                                                         ("analyze_temporal_action", 422)]


def test_an_unknown_key_is_logged_without_a_key(video):
    with SessionLocal() as s:
        s.query(ApiRequest).filter(ApiRequest.key_id.is_(None)).delete(synchronize_session=False)
        s.commit()
    client.get(LIVE, headers={"Authorization": f"Bearer {new_key()}"})
    with SessionLocal() as s:
        rows = s.query(ApiRequest).filter(ApiRequest.key_id.is_(None)).all()
    assert [(r.tool, r.status) for r in rows] == [("alerts://live", 401)]


def test_a_long_argument_is_cut_to_200_characters(fake_search):
    key_id, headers = _key("search")
    client.get(f"/integrations/agent/search?q={'a' * 900}", headers=headers)
    assert len(_log(key_id)[0].args_summary) == 200


def test_stream_polls_are_logged_only_when_they_deliver(video):
    key_id, headers = _key("alerts:stream")
    start = client.get(POLL, headers=headers).json()["last_id"]
    for _ in range(3):
        client.get(f"{POLL}?after={start}", headers=headers)
    assert _log(key_id) == []
    new = _raise(video, 2)
    client.get(f"{POLL}?after={start}", headers=headers)
    assert [(r.tool, r.args_summary, r.status) for r in _log(key_id)] == [
        ("alerts://live/poll", f"after={start}", 200)]
    assert new


# --- Rate limit ---


@pytest.fixture
def limit_3(monkeypatch):
    monkeypatch.setattr(integrations_auth, "RATE_LIMIT_PER_MIN", 3)


def test_over_the_limit_is_refused_with_the_agreed_answer(video, limit_3):
    key_id, headers = _key("alerts:read")
    assert [client.get("/integrations/agent/alerts", headers=headers).status_code for _ in range(3)] == [200] * 3
    resp = client.get("/integrations/agent/alerts", headers=headers)
    assert resp.status_code == 429
    assert resp.json()["detail"] == f"rate limit: 3 calls per minute; retry in {resp.headers['Retry-After']} s"
    assert 1 <= int(resp.headers["Retry-After"]) <= 60
    assert _log(key_id)[-1].status == 429


def test_the_limit_is_per_key(video, limit_3):
    _, first = _key("alerts:read")
    _, second = _key("alerts:read")
    for _ in range(3):
        client.get("/integrations/agent/alerts", headers=first)
    assert client.get("/integrations/agent/alerts", headers=first).status_code == 429
    assert client.get("/integrations/agent/alerts", headers=second).status_code == 200


def test_the_window_slides(video, limit_3):
    key_id, headers = _key("alerts:read")
    for _ in range(3):
        client.get("/integrations/agent/alerts", headers=headers)
    assert client.get("/integrations/agent/alerts", headers=headers).status_code == 429
    with SessionLocal() as s:  # the three calls made 61 s ago
        for row in s.query(ApiRequest).filter(ApiRequest.key_id == key_id, ApiRequest.status == 200):
            row.at = row.at - timedelta(seconds=61)
        s.commit()
    assert client.get("/integrations/agent/alerts", headers=headers).status_code == 200


def test_stream_polls_do_not_count_and_are_never_limited(video, limit_3):
    _, headers = _key("alerts:read", "alerts:stream")
    start = client.get(POLL, headers=headers).json()["last_id"]
    _raise(video, 1)
    for _ in range(5):  # each delivers, so each is logged
        assert client.get(f"{POLL}?after={start}", headers=headers).status_code == 200
    assert client.get("/integrations/agent/alerts", headers=headers).status_code == 200


def test_a_revoked_key_is_refused_at_once_whatever_the_limit(video, limit_3):
    key_id, headers = _key("alerts:read")
    assert client.get("/integrations/agent/alerts", headers=headers).status_code == 200
    with SessionLocal() as s:
        s.get(ApiKey, key_id).revoked_at = datetime.now(UTC)
        s.commit()
    assert client.get("/integrations/agent/alerts", headers=headers).status_code == 401


def test_a_revoked_keys_refused_calls_are_logged_under_it(video):
    key_id, headers = _key("alerts:stream")
    with SessionLocal() as s:
        s.get(ApiKey, key_id).revoked_at = datetime.now(UTC)
        s.commit()
    client.get(LIVE, headers=headers)
    client.get(POLL, headers=headers)  # a refused poll is logged too: it ends the stream
    assert [(r.tool, r.status) for r in _log(key_id)] == [("alerts://live", 401), ("alerts://live/poll", 401)]
