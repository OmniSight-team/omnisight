"""OMNI-1302: the reports tables, the API and the roles (FR-7, NFR-7; D-74).

Requires Postgres (`docker compose up -d`); runs on the test database (conftest). Reports are
written by `reporter`; here a finished one is written directly, as `reporter` would.
"""

from datetime import UTC, datetime, timedelta

import pytest
from app.db import SessionLocal
from app.main import app
from app.models import Alert, Camera, Report, ReportCitation, Segment, User, Video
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
from omnisight_common.reports import ReportStatus
from sqlalchemy.exc import IntegrityError

client = TestClient(app)

TEST_PASSWORD = "Omni1302Pass!"
EMAILS = {
    Role.OPERATOR: "omni1302-operator@omnisight.local",
    Role.ANALYST: "omni1302-analyst@omnisight.local",
    Role.ADMIN: "omni1302-admin@omnisight.local",
}
T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="module", autouse=True)
def users():
    with SessionLocal() as s:
        for role, email in EMAILS.items():
            s.add(User(email=email, password_hash=hash_password(TEST_PASSWORD), role=role, is_active=True))
        s.commit()
    yield
    with SessionLocal() as s:
        s.query(User).filter(User.email.in_(EMAILS.values())).delete(synchronize_session=False)
        s.commit()


def _headers(role: Role) -> dict[str, str]:
    resp = client.post("/auth/login", json={"email": EMAILS[role], "password": TEST_PASSWORD})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def footage():
    """A camera with two frames and a video with one; alerts: confirmed on the camera, confirmed on the video,
    new on the camera."""
    with SessionLocal() as s:
        camera = Camera(name="omni1302 lobby", rtsp_url="rtsp://x/omni1302", location="lobby", group_name="g",
                        domain=Domain.SURVEILLANCE, status=CameraStatus.REGISTERED)
        video = Video(filename="omni1302.mp4", path="/data/videos/omni1302.mp4", source=VideoSource.UPLOAD,
                      size_bytes=1, status=VideoStatus.READY)
        s.add_all([camera, video])
        s.flush()
        first = Segment(camera_id=camera.id, frame_index=0, timestamp_s=1_000.0,
                        thumb_path="/data/thumbs/omni1302/a.jpg", admitted=True, source_type=SegmentSourceType.CAMERA)
        second = Segment(camera_id=camera.id, frame_index=1, timestamp_s=1_004.0,
                         thumb_path="/data/thumbs/omni1302/b.jpg", admitted=True, source_type=SegmentSourceType.CAMERA)
        frame = Segment(video_id=video.id, frame_index=30, timestamp_s=34.5, thumb_path="/data/thumbs/omni1302/v.jpg",
                        admitted=True, source_type=SegmentSourceType.UPLOAD)
        s.add_all([first, second, frame])
        s.flush()
        reviewer = s.query(User.id).filter(User.email == EMAILS[Role.OPERATOR]).scalar()

        def alert(status: AlertStatus, **where) -> Alert:
            reviewed = {} if status == AlertStatus.NEW else {"reviewed_by": reviewer, "reviewed_at": T0}
            return Alert(event_type="Event coming: crime", confidence=0.93, severity=AlertSeverity.HIGH,
                         source=AlertSource.MODEL, status=status, raised_at=T0, **where, **reviewed)

        alerts = {
            "camera": alert(AlertStatus.CONFIRMED, camera_id=camera.id, segment_id=first.id),
            "video": alert(AlertStatus.CONFIRMED, video_id=video.id, segment_id=frame.id),
            "new": alert(AlertStatus.NEW, camera_id=camera.id, segment_id=second.id),
        }
        s.add_all(alerts.values())
        s.commit()
        ids = {name: a.id for name, a in alerts.items()} | {
            "camera_id": camera.id, "video_id": video.id, "first": first.id, "second": second.id, "frame": frame.id,
        }
    yield ids
    with SessionLocal() as s:
        # Deleting the alerts takes their reports and citations with them (CASCADE).
        s.query(Alert).filter(Alert.id.in_([ids["camera"], ids["video"], ids["new"]])).delete(synchronize_session=False)
        s.query(Segment).filter(Segment.id.in_([ids["first"], ids["second"], ids["frame"]])).delete(
            synchronize_session=False)
        s.query(Video).filter(Video.id == ids["video_id"]).delete()
        s.query(Camera).filter(Camera.id == ids["camera_id"]).delete()
        s.commit()


def _generate(alert_id: int, role: Role = Role.ANALYST):
    return client.post("/reports/generate", json={"alert_id": alert_id}, headers=_headers(role))


def _finish(report_id: int, footage: dict) -> None:
    """What `reporter` stores at the end: the narrative, the timeline and the citations."""
    with SessionLocal() as s:
        report = s.get(Report, report_id)
        report.status = ReportStatus.DONE
        report.narrative = "A person walks to the counter [C1@14:00:00] and leaves [C1@14:00:04]."
        report.timeline = [
            {"t": 1_000.0, "text": "A person walks to the counter.", "citation_ids": ["C1@14:00:00"]},
            {"t": 1_004.0, "text": "The person leaves. A car waits.", "citation_ids": ["C1@14:00:04"],
             "sentences": [{"text": "The person leaves. [C1@14:00:04]", "citation_ids": ["C1@14:00:04"], "grounded": True},
                           {"text": "A car waits.", "citation_ids": [], "grounded": False}]},
            {"t": "not a time", "text": 3},  # another shape: left out, not a 500
        ]
        report.model = "fake"
        report.generation = {"seconds": 1.5, "grounding": {"sentences": 3, "flagged": 1}}
        report.finished_at = datetime.now(UTC)
        s.add_all([
            ReportCitation(report_id=report_id, cite_id="C1@14:00:04", segment_id=footage["second"],
                           camera_id=footage["camera_id"], timestamp_s=1_004.0, rank=1),
            ReportCitation(report_id=report_id, cite_id="C1@14:00:00", segment_id=footage["first"],
                           camera_id=footage["camera_id"], timestamp_s=1_000.0, rank=2),
        ])
        s.commit()


def test_generate_queues_a_report_on_a_confirmed_alert(footage):
    resp = _generate(footage["camera"])

    assert resp.status_code == 202, resp.text
    assert resp.json()["status"] == "queued"
    with SessionLocal() as s:
        report = s.get(Report, resp.json()["report_id"])
        asker = s.query(User.id).filter(User.email == EMAILS[Role.ANALYST]).scalar()
        assert (report.alert_id, report.status, report.generated_by) == (footage["camera"], ReportStatus.QUEUED, asker)
        assert report.finished_at is None and report.error is None


def test_generate_again_returns_the_same_report_until_it_fails(footage):
    first = _generate(footage["camera"]).json()["report_id"]

    again = _generate(footage["camera"], Role.OPERATOR)
    assert again.status_code == 200 and again.json() == {"report_id": first, "status": "queued"}

    with SessionLocal() as s:
        report = s.get(Report, first)
        report.status, report.error, report.finished_at = ReportStatus.FAILED, "model not reachable", datetime.now(UTC)
        s.commit()
    retry = _generate(footage["camera"])
    assert retry.status_code == 202 and retry.json()["report_id"] != first


def test_only_a_confirmed_alert_gets_a_report(footage):
    assert _generate(footage["new"]).status_code == 409
    assert _generate(999_999_999).status_code == 404


def test_a_running_report_shows_its_status_and_nothing_else(footage):
    report_id = _generate(footage["video"]).json()["report_id"]

    resp = client.get(f"/reports/{report_id}", headers=_headers(Role.OPERATOR))

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert (body["status"], body["alert_id"], body["video_id"], body["video_name"]) == (
        "queued", footage["video"], footage["video_id"], "omni1302.mp4")
    assert (body["narrative"], body["timeline"], body["citations"], body["error"]) == (None, [], [], None)
    assert body["generated_by_email"] == EMAILS[Role.ANALYST] and body["event_type"] == "Event coming: crime"


def test_a_done_report_has_its_timeline_and_citations_in_time_order(footage):
    report_id = _generate(footage["camera"]).json()["report_id"]
    _finish(report_id, footage)

    body = client.get(f"/reports/{report_id}", headers=_headers(Role.ANALYST)).json()

    assert body["status"] == "done" and body["model"] == "fake" and body["finished_at"] is not None
    assert body["camera_name"] == "omni1302 lobby"
    assert [item["citation_ids"] for item in body["timeline"]] == [["C1@14:00:00"], ["C1@14:00:04"]]
    assert [c["id"] for c in body["citations"]] == ["C1@14:00:00", "C1@14:00:04"]
    # OMNI-1304: each sentence's grounding check, and how the report was made
    assert body["timeline"][0]["sentences"] == []
    assert [x["grounded"] for x in body["timeline"][1]["sentences"]] == [True, False]
    assert body["generation"]["grounding"] == {"sentences": 3, "flagged": 1}
    first = body["citations"][0]
    assert (first["segment_id"], first["camera"], first["timestamp_s"], first["rank"]) == (
        footage["first"], "omni1302 lobby", 1_000.0, 2)
    assert first["thumb_url"].endswith("/omni1302/a.jpg")


def test_list_is_newest_first_and_filters_by_camera_and_time(footage):
    on_camera = _generate(footage["camera"]).json()["report_id"]
    on_video = _generate(footage["video"]).json()["report_id"]
    with SessionLocal() as s:
        s.get(Report, on_camera).created_at = T0
        s.get(Report, on_video).created_at = T0 + timedelta(hours=1)
        s.commit()
    headers = _headers(Role.OPERATOR)

    def ids(**params) -> list[int]:
        resp = client.get("/reports", params=params, headers=headers)
        assert resp.status_code == 200, resp.text
        return [r["id"] for r in resp.json() if r["id"] in (on_camera, on_video)]

    assert ids() == [on_video, on_camera]
    assert ids(camera_id=footage["camera_id"]) == [on_camera]
    assert ids(video_id=footage["video_id"]) == [on_video]
    assert ids(**{"from": (T0 + timedelta(minutes=30)).isoformat()}) == [on_video]
    assert ids(to=(T0 + timedelta(minutes=30)).isoformat()) == [on_camera]
    assert ids(status="queued") == [on_video, on_camera]
    assert ids(status="done") == []


def test_roles_operators_and_analysts_only(footage):
    report_id = _generate(footage["camera"]).json()["report_id"]
    calls = [
        ("post", "/reports/generate", {"json": {"alert_id": footage["camera"]}}),
        ("get", "/reports", {}),
        ("get", f"/reports/{report_id}", {}),
    ]
    for method, path, kwargs in calls:
        assert getattr(client, method)(path, **kwargs).status_code == 401, path
        bad = {"Authorization": "Bearer not-a-token"}
        assert getattr(client, method)(path, headers=bad, **kwargs).status_code == 401, path
        assert getattr(client, method)(path, headers=_headers(Role.ADMIN), **kwargs).status_code == 403, path
        for role in (Role.OPERATOR, Role.ANALYST):
            assert getattr(client, method)(path, headers=_headers(role), **kwargs).status_code in (200, 202), path


def test_unknown_report_is_404(footage):
    assert client.get("/reports/999999999", headers=_headers(Role.ANALYST)).status_code == 404


def test_the_database_keeps_a_report_consistent(footage):
    with SessionLocal() as s:
        # A failed report says why; a final one says when.
        s.add(Report(alert_id=footage["camera"], status=ReportStatus.FAILED, finished_at=datetime.now(UTC)))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
        s.add(Report(alert_id=footage["camera"], status=ReportStatus.DONE))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
        # A citation is on a camera or a video, and its id is unique within the report.
        report = Report(alert_id=footage["camera"])
        s.add(report)
        s.flush()
        s.add(ReportCitation(report_id=report.id, cite_id="C1@14:00:00", timestamp_s=1.0, rank=1))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
        report = Report(alert_id=footage["camera"])
        s.add(report)
        s.flush()
        for _ in range(2):
            s.add(ReportCitation(report_id=report.id, cite_id="C1@14:00:00", camera_id=footage["camera_id"],
                                 timestamp_s=1.0, rank=1))
        with pytest.raises(IntegrityError):
            s.commit()


def test_the_reports_page_is_in_the_nav_of_the_roles_that_can_use_it():
    """OMNI-1305: one nav entry, for the roles the reports API serves (operators and analysts)."""
    for role, shown in [(Role.OPERATOR, True), (Role.ANALYST, True), (Role.ADMIN, False)]:
        paths = [route["path"] for route in client.get("/nav", headers=_headers(role)).json()]
        assert ("/reports" in paths) is shown, role
