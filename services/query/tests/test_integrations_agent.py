"""OMNI-1502: the routes behind the MCP tools (FR-8, NFR-7; D-73).

Requires Postgres (`docker compose up -d`); runs on the test database (conftest). Search is the dashboard's own
function, stood in for here (its ranking is `test_search.py`'s); this checks what the agent route passes it and
what it hands back. pfm's forecast is stood in for at its HTTP call.
"""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from app import integrations_agent
from app.db import SessionLocal
from app.integrations_auth import hash_key, new_key
from app.main import app
from app.models import Alert, ApiKey, Camera, Segment, User, Video
from app.schemas import SearchCameraOut, SearchHitOut, SearchOut, SearchTimingsOut
from app.security import hash_password
from fastapi.testclient import TestClient
from omnisight_common import (
    AlertSeverity,
    AlertSource,
    AlertStatus,
    CameraStatus,
    Domain,
    Role,
    SegmentSourceType,
    VideoSource,
    VideoStatus,
)

client = TestClient(app)

EMAIL = "omni1502-analyst@omnisight.local"
REVIEWER = "omni1502-reviewer@omnisight.local"
T0 = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="module", autouse=True)
def users():
    with SessionLocal() as s:
        for email in (EMAIL, REVIEWER):
            s.add(User(email=email, password_hash=hash_password("Omni1502Pass!"), role=Role.ANALYST, is_active=True))
        s.commit()
    yield
    with SessionLocal() as s:
        s.query(User).filter(User.email.in_([EMAIL, REVIEWER])).delete(synchronize_session=False)
        s.commit()


def _key(*scopes: str) -> dict[str, str]:
    key = new_key()
    with SessionLocal() as s:
        user_id = s.query(User.id).filter(User.email == EMAIL).scalar()
        s.add(ApiKey(name="omni1502", user_id=user_id, key_hash=hash_key(key), scopes=list(scopes)))
        s.commit()
    return {"Authorization": f"Bearer {key}"}


@pytest.fixture
def footage():
    """A video with kept frames at 0, 5, 9, 12 (the moment), 20, 23, 30 s and a dropped one at 13 s; a camera with
    live frames; two alerts."""
    with SessionLocal() as s:
        s.query(Alert).delete()
        camera = Camera(name="omni1502 gate", rtsp_url="rtsp://x/omni1502", location="gate", group_name="g",
                        domain=Domain.SURVEILLANCE, status=CameraStatus.REGISTERED)
        video = Video(filename="omni1502.mp4", path="/data/videos/omni1502.mp4", source=VideoSource.UPLOAD,
                      size_bytes=1, status=VideoStatus.READY, camera_id=None)
        s.add_all([camera, video])
        s.flush()

        def frame(t: float, admitted: bool = True, index: int | None = None) -> Segment:
            return Segment(video_id=video.id, frame_index=int(t * 10) if index is None else index, timestamp_s=t,
                           thumb_path=f"/data/thumbs/omni1502/{t}.jpg" if admitted else None, admitted=admitted,
                           source_type=SegmentSourceType.UPLOAD)

        frames = {t: frame(t) for t in (0.0, 5.0, 9.0, 12.0, 20.0, 23.0, 30.0)}
        dropped = frame(13.0, admitted=False)
        live = [Segment(camera_id=camera.id, frame_index=i, timestamp_s=1_000.0 + i * 4, admitted=True,
                        thumb_path=f"/data/thumbs/omni1502/l{i}.jpg", source_type=SegmentSourceType.CAMERA)
                for i in range(3)]
        s.add_all([*frames.values(), dropped, *live])
        s.flush()
        reviewer = s.query(User.id).filter(User.email == REVIEWER).scalar()
        s.add_all([
            Alert(video_id=video.id, segment_id=frames[12.0].id, event_type="Event coming: crime", confidence=0.91,
                  severity=AlertSeverity.HIGH, source=AlertSource.MODEL, raised_at=T0),
            Alert(camera_id=camera.id, segment_id=live[0].id, event_type="sustained motion in zone",
                  severity=AlertSeverity.LOW, source=AlertSource.RULE, status=AlertStatus.CONFIRMED,
                  reviewed_by=reviewer, reviewed_at=T0, assigned_to=reviewer, raised_at=T0 - timedelta(minutes=5)),
        ])
        s.commit()
        ids = {"video": video.id, "camera": camera.id, "dropped": dropped.id, "live": [x.id for x in live]} | {
            t: f.id for t, f in frames.items()}
    yield ids
    with SessionLocal() as s:
        s.query(Alert).delete()
        s.query(Segment).filter(Segment.id.in_([ids["dropped"], *ids["live"], *(ids[t] for t in frames)])).delete(
            synchronize_session=False)
        s.query(Video).filter(Video.id == ids["video"]).delete()
        s.query(Camera).filter(Camera.id == ids["camera"]).delete()
        s.commit()


@pytest.fixture
def pfm(monkeypatch):
    """pfm's `/predict/{id}`: answers what `answer` holds (a status and body, or an exception)."""
    answer = {"value": (200, {"event_coming": True, "score": 0.93, "theta": 0.5, "domain": "surveillance",
                              "model_run_id": "run-1"})}
    calls = []

    def get(url, timeout):
        calls.append(url)
        value = answer["value"]
        if isinstance(value, Exception):
            raise value
        return httpx.Response(value[0], json=value[1], request=httpx.Request("GET", url))

    monkeypatch.setattr(integrations_agent.httpx, "get", get)
    return answer, calls


# --- Scopes on every route ---


@pytest.mark.parametrize(
    "path, scope",
    [("/integrations/agent/search?q=x", "search"), ("/integrations/agent/segments/1/analysis", "analyze"),
     ("/integrations/agent/alerts", "alerts:read")],
)
def test_each_route_needs_a_key_and_its_scope(path, scope):
    assert client.get(path).status_code == 401
    others = [s for s in ("search", "analyze", "alerts:read", "alerts:stream") if s != scope]
    resp = client.get(path, headers=_key(*others))
    assert resp.status_code == 403 and resp.json()["detail"] == f"key lacks scope {scope}"


# --- Search ---


def test_search_is_the_dashboards_fused_search_as_the_keys_user(monkeypatch):
    seen = {}

    def fake_search(**kwargs):
        seen.update(kwargs)
        hit = SearchHitOut(segment_id=7, video_id=3, filename="a.mp4", dataset="virat",
                           camera=SearchCameraOut(id=2, name="gate"), timestamp_s=4.5, captured_at=T0, score=0.03,
                           matched_by="both", thumb_url="/thumbs/a.jpg", frame_url=None)
        return SearchOut(results=[hit], mode="fused", elapsed_ms=12.0, total=1, dropped=0,
                         timings=SearchTimingsOut(encode_ms=1, search_ms=1, fusion_ms=1, join_ms=1, encode_cached=False))

    monkeypatch.setattr(integrations_agent.search, "search", fake_search)
    resp = client.get("/integrations/agent/search?q=a person running&k=7", headers=_key("search"))
    assert resp.status_code == 200
    assert seen["q"] == "a person running" and seen["k"] == 7 and seen["mode"].value == "fused"
    assert seen["per_footage"] is None and seen["source"] is None and seen["_user"].email == EMAIL
    assert resp.json() == {
        "results": [{"segment_id": 7, "video_id": 3, "filename": "a.mp4", "camera": {"id": 2, "name": "gate"},
                     "timestamp_s": 4.5, "captured_at": "2026-12-15T12:00:00Z", "score": 0.03, "matched_by": "both",
                     "thumb_url": "/thumbs/a.jpg"}],
        "total": 1, "elapsed_ms": 12.0,
    }


@pytest.mark.parametrize("query", ["q=x&k=0", "q=x&k=51", "k=5"])
def test_a_bad_search_is_refused_before_searching(query, monkeypatch):
    monkeypatch.setattr(integrations_agent.search, "search", lambda **_: pytest.fail("not searched"))
    assert client.get(f"/integrations/agent/search?{query}", headers=_key("search")).status_code == 422


# --- Analysis ---


def test_analysis_gives_the_moment_its_neighbours_in_time_and_the_forecast(footage, pfm):
    _, calls = pfm
    resp = client.get(f"/integrations/agent/segments/{footage[12.0]}/analysis", headers=_key("analyze"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["segment"] == {"segment_id": footage[12.0], "video_id": footage["video"], "filename": "omni1502.mp4",
                               "camera": None, "timestamp_s": 12.0, "thumb_url": body["segment"]["thumb_url"]}
    assert body["segment"]["thumb_url"].startswith("/thumbs/")
    # ±10 s: 5, 9, 20 (and 2.0 would be in); 0 and 23, 30 are out; the dropped 13 s frame never appears.
    assert [n["timestamp_s"] for n in body["neighbours"]] == [5.0, 9.0, 20.0]
    assert body["forecast"] == {"event_coming": True, "score": 0.93, "theta": 0.5, "domain": "surveillance",
                                "model_run_id": "run-1"}
    assert body["forecast_note"] is None
    assert calls[-1].endswith(f"/predict/{footage[12.0]}")


def test_a_live_frames_neighbours_are_the_same_cameras(footage, pfm):
    first = footage["live"][0]
    body = client.get(f"/integrations/agent/segments/{first}/analysis", headers=_key("analyze")).json()
    assert body["segment"]["camera"]["name"] == "omni1502 gate" and body["segment"]["video_id"] is None
    assert [n["segment_id"] for n in body["neighbours"]] == footage["live"][1:]


@pytest.mark.parametrize(
    "value, note",
    [
        ((404, {"detail": "segment 1 has no clip vector"}), "this frame has no clip vector"),
        ((422, {"detail": "no model for the footage's domain 'sports'"}), "no model for the footage's domain 'sports'"),
        ((503, {"detail": "no forecaster loaded"}), "the forecaster is unavailable (no forecaster loaded)"),
        (httpx.ConnectError("refused"), "the forecaster is unreachable"),
    ],
)
def test_no_forecast_says_why(footage, pfm, value, note):
    pfm[0]["value"] = value
    body = client.get(f"/integrations/agent/segments/{footage[12.0]}/analysis", headers=_key("analyze")).json()
    assert body["forecast"] is None and body["forecast_note"].startswith(note)
    assert len(body["neighbours"]) == 3


def test_an_unknown_or_dropped_frame_is_404(footage, pfm):
    for segment_id in (footage["dropped"], 999_999_999):
        resp = client.get(f"/integrations/agent/segments/{segment_id}/analysis", headers=_key("analyze"))
        assert resp.status_code == 404 and resp.json()["detail"] == "segment not found"


# --- Alerts ---


def test_alerts_are_the_alert_list_newest_first_without_emails(footage):
    resp = client.get("/integrations/agent/alerts", headers=_key("alerts:read"))
    assert resp.status_code == 200
    body = resp.json()
    assert [a["event_type"] for a in body] == ["Event coming: crime", "sustained motion in zone"]
    first = body[0]
    assert first["camera"] is None and first["video_id"] == footage["video"] and first["timestamp_s"] == 12.0
    assert first["domain"] is None and first["confidence"] == 0.91 and first["severity"] == "high"
    assert body[1]["camera"] == {"id": footage["camera"], "name": "omni1502 gate"}
    assert REVIEWER not in resp.text and "email" not in resp.text and "reviewed_by" not in resp.text


def test_alerts_filter_by_status_and_limit(footage):
    headers = _key("alerts:read")
    confirmed = client.get("/integrations/agent/alerts?status=confirmed", headers=headers).json()
    assert [a["status"] for a in confirmed] == ["confirmed"]
    assert len(client.get("/integrations/agent/alerts?limit=1", headers=headers).json()) == 1
    for bad in ("limit=0", "limit=101", "status=open"):
        assert client.get(f"/integrations/agent/alerts?{bad}", headers=headers).status_code == 422
