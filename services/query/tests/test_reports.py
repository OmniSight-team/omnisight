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


def test_roles_operators_and_analysts_generate_admins_only_read(footage):
    """D-74's roles, and D-75's: admins read reports (OMNI-1403) but do not ask for them."""
    report_id = _generate(footage["camera"]).json()["report_id"]
    calls = [
        ("post", "/reports/generate", {"json": {"alert_id": footage["camera"]}}, False),
        ("get", "/reports", {}, True),
        ("get", f"/reports/{report_id}", {}, True),
    ]
    for method, path, kwargs, admin_reads in calls:
        assert getattr(client, method)(path, **kwargs).status_code == 401, path
        bad = {"Authorization": "Bearer not-a-token"}
        assert getattr(client, method)(path, headers=bad, **kwargs).status_code == 401, path
        admin = getattr(client, method)(path, headers=_headers(Role.ADMIN), **kwargs).status_code
        assert admin == (200 if admin_reads else 403), path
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
    """OMNI-1305: one nav entry, for the roles the reports API serves (operators and analysts; admins read, D-75)."""
    for role, shown in [(Role.OPERATOR, True), (Role.ANALYST, True), (Role.ADMIN, True)]:
        paths = [route["path"] for route in client.get("/nav", headers=_headers(role)).json()]
        assert ("/reports" in paths) is shown, role


# --- OMNI-1401: a citation opens its footage at that moment ---


@pytest.fixture
def stored(footage, tmp_path, monkeypatch):
    """The fixture's frames and video stored on disk (in a scratch folder standing for the volumes), plus a third
    camera frame 20 s later, too far from any citation to be opened; a finished report citing both camera frames
    and the video frame."""
    from app.settings import settings

    frames, videos = tmp_path / "frames", tmp_path / "videos"
    frames.mkdir()
    videos.mkdir()
    monkeypatch.setattr(settings, "frames_path", frames.as_posix())
    monkeypatch.setattr(settings, "video_storage_path", videos.as_posix())
    for name in ("a", "b", "v", "far"):
        (frames / f"{name}.jpg").write_bytes(b"\xff\xd8 " + name.encode())
    (videos / "omni1302.mp4").write_bytes(b"video")
    report_id = _generate(footage["camera"]).json()["report_id"]
    _finish(report_id, footage)
    with SessionLocal() as s:
        s.get(Segment, footage["first"]).frame_path = str(frames / "a.jpg")
        s.get(Segment, footage["second"]).frame_path = str(frames / "b.jpg")
        s.get(Segment, footage["frame"]).frame_path = str(frames / "v.jpg")
        s.get(Video, footage["video_id"]).path = (videos / "omni1302.mp4").as_posix()
        far = Segment(camera_id=footage["camera_id"], frame_index=2, timestamp_s=1_024.0, admitted=True,
                      frame_path=str(frames / "far.jpg"), source_type=SegmentSourceType.CAMERA)
        s.add(far)
        s.add(ReportCitation(report_id=report_id, cite_id="V1@0:34.5", segment_id=footage["frame"],
                             video_id=footage["video_id"], timestamp_s=34.5, rank=3))
        s.commit()
        far_id = far.id
    yield {"report": report_id, "far": far_id, "frames": frames, "videos": videos}
    with SessionLocal() as s:
        s.query(Segment).filter(Segment.id == far_id).delete()
        s.commit()


def test_each_citation_names_its_frame_and_a_video_its_file(footage, stored):
    body = client.get(f"/reports/{stored['report']}", headers=_headers(Role.OPERATOR)).json()
    by_id = {c["id"]: c for c in body["citations"]}

    camera, video = by_id["C1@14:00:00"], by_id["V1@0:34.5"]
    assert camera["frame_url"] == f"/reports/{stored['report']}/frames/{footage['first']}"
    assert camera["playback_url"] is None  # a camera keeps frames, not a recording (K-29)
    assert video["frame_url"] == f"/reports/{stored['report']}/frames/{footage['frame']}"
    assert video["playback_url"] == "/media/omni1302.mp4" and video["timestamp_s"] == 34.5


def test_footage_that_is_gone_is_not_available_not_an_error(footage, stored):
    (stored["frames"] / "a.jpg").unlink()
    (stored["videos"] / "omni1302.mp4").unlink()
    headers = _headers(Role.ANALYST)

    body = client.get(f"/reports/{stored['report']}", headers=headers).json()
    by_id = {c["id"]: c for c in body["citations"]}
    assert by_id["C1@14:00:00"]["frame_url"] is None and by_id["V1@0:34.5"]["playback_url"] is None

    gone = client.get(f"/reports/{stored['report']}/frames/{footage['first']}", headers=headers)
    assert gone.status_code == 404 and gone.json()["detail"] == "footage not available"


def test_a_camera_citation_steps_through_the_frames_around_it(footage, stored):
    resp = client.get(f"/reports/{stored['report']}/citations/C1@14:00:04/around", headers=_headers(Role.ANALYST))

    assert resp.status_code == 200, resp.text
    # 1000 and 1004 are within 5 s of 1004; 1024 is not; the video frame is other footage.
    assert [(f["segment_id"], f["cited"]) for f in resp.json()] == [(footage["first"], False), (footage["second"], True)]
    assert client.get(f"/reports/{stored['report']}/citations/C9@00:00:00/around",
                      headers=_headers(Role.ANALYST)).status_code == 404


def test_a_report_opens_only_frames_near_its_evidence(footage, stored):
    headers = _headers(Role.ANALYST)
    for segment in ("first", "second", "frame"):
        resp = client.get(f"/reports/{stored['report']}/frames/{footage[segment]}", headers=headers)
        assert resp.status_code == 200 and resp.headers["content-type"] == "image/jpeg", segment
    assert client.get(f"/reports/{stored['report']}/frames/{stored['far']}", headers=headers).status_code == 404


def test_citation_footage_roles_the_report_readers(footage, stored):
    paths = [f"/reports/{stored['report']}/frames/{footage['first']}",
             f"/reports/{stored['report']}/citations/C1@14:00:00/around"]
    for path in paths:
        assert client.get(path).status_code == 401, path
        for role in (Role.ADMIN, Role.OPERATOR):  # admins read reports from D-75
            assert client.get(path, headers=_headers(role)).status_code == 200, path


def test_the_headline_is_in_the_report_and_the_list(footage):
    """OMNI-1402: the headline `reporter` stored, in the report and in the list; none on a running report."""
    report_id = _generate(footage["camera"]).json()["report_id"]
    headers = _headers(Role.ANALYST)
    assert client.get(f"/reports/{report_id}", headers=headers).json()["headline"] is None
    _finish(report_id, footage)
    with SessionLocal() as s:
        s.get(Report, report_id).headline = "A person leaves the shop. [C1@14:00:04]"
        s.commit()

    assert client.get(f"/reports/{report_id}", headers=headers).json()["headline"] == (
        "A person leaves the shop. [C1@14:00:04]")
    listed = [r for r in client.get("/reports", headers=headers).json() if r["id"] == report_id]
    assert listed[0]["headline"] == "A person leaves the shop. [C1@14:00:04]"


# --- OMNI-1403: edit, finalise, PDF (D-75) ---


def _edit(report_id: int, role: Role = Role.OPERATOR, **body):
    payload = {"headline": "A person leaves. [C1@14:00:04]", "opening": "A person crosses the shop. [C1@14:00:00]",
               "timeline": ["A person walks in. [C1@14:00:00]", "The person leaves. [C1@14:00:04] A van waits."]}
    return client.put(f"/reports/{report_id}/edit", json=payload | body, headers=_headers(role))


@pytest.fixture
def done(footage):
    report_id = _generate(footage["camera"]).json()["report_id"]
    _finish(report_id, footage)
    with SessionLocal() as s:
        s.get(Report, report_id).headline = "Model headline. [C1@14:00:00]"
        s.commit()
    return report_id


def test_an_edit_is_stored_beside_the_model_text_and_checked(footage, done):
    resp = _edit(done)

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["edited_by_email"] == EMAILS[Role.OPERATOR] and body["edited_at"] is not None
    edited = body["edited"]
    assert [s["grounded"] for s in edited["headline"]] == [True]
    assert [s["grounded"] for s in edited["opening"]] == [True]
    # the edit keeps the model's times; an edited sentence with no id is "not cited", like a model one
    assert [e["t"] for e in edited["timeline"]] == [1_000.0, 1_004.0]
    assert [[s["grounded"] for s in e["sentences"]] for e in edited["timeline"]] == [[True], [True, False]]
    # the model's text is untouched; the list shows the edited headline
    assert body["narrative"].startswith("A person walks to the counter") and body["headline"] == (
        "A person leaves. [C1@14:00:04]")
    with SessionLocal() as s:
        assert s.get(Report, done).headline == "Model headline. [C1@14:00:00]"


def test_an_edit_keeps_the_timeline_entries_and_needs_an_opening(done):
    assert _edit(done, timeline=["only one"]).status_code == 422
    assert _edit(done, opening="").status_code == 422
    unclear = _edit(done, headline="Unclear from the evidence").json()["edited"]["headline"]
    assert unclear == [{"text": "Unclear from the evidence", "citation_ids": [], "grounded": True,
                        "claims_nothing": True}]


def test_finalised_is_read_only(done):
    assert _edit(done).status_code == 200
    resp = client.post(f"/reports/{done}/finalise", headers=_headers(Role.ANALYST))

    assert resp.status_code == 200, resp.text
    assert resp.json()["finalised_at"] is not None and resp.json()["finalised_by_email"] == EMAILS[Role.ANALYST]
    again = _edit(done)
    assert again.status_code == 409 and again.json()["detail"] == "this report is finalised: it can no longer be edited"
    assert client.post(f"/reports/{done}/finalise", headers=_headers(Role.ANALYST)).status_code == 409


def test_only_a_done_report_is_edited_finalised_or_printed(footage):
    queued = _generate(footage["video"]).json()["report_id"]
    assert _edit(queued).status_code == 409
    assert client.post(f"/reports/{queued}/finalise", headers=_headers(Role.OPERATOR)).status_code == 409
    assert client.get(f"/reports/{queued}/pdf", headers=_headers(Role.OPERATOR)).status_code == 409
    assert client.put("/reports/999999999/edit", json={"opening": "x", "timeline": []},
                      headers=_headers(Role.OPERATOR)).status_code == 404


def test_edit_and_finalise_roles_admins_only_read(done):
    for call in (lambda h: _edit(done, role=Role.ADMIN),
                 lambda h: client.post(f"/reports/{done}/finalise", headers=h)):
        assert call(_headers(Role.ADMIN)).status_code == 403
    assert client.put(f"/reports/{done}/edit", json={"opening": "x", "timeline": []}).status_code == 401
    assert client.get(f"/reports/{done}/pdf", headers=_headers(Role.ADMIN)).status_code == 200


def test_the_pdf_carries_the_report(footage, done, tmp_path, monkeypatch):
    """The PDF is made from the report's data: the edited text when edited, who edited and finalised it."""
    from app.settings import settings

    monkeypatch.setattr(settings, "thumbs_path", tmp_path.as_posix())
    from PIL import Image
    from reportlab import rl_config

    monkeypatch.setattr(rl_config, "pageCompression", 0)  # the page's text readable in the bytes

    thumb = tmp_path / "a.jpg"
    Image.new("RGB", (64, 48), "gray").save(thumb)
    with SessionLocal() as s:
        s.get(Segment, footage["first"]).thumb_path = thumb.as_posix()
        s.commit()
    _edit(done)
    client.post(f"/reports/{done}/finalise", headers=_headers(Role.OPERATOR))

    resp = client.get(f"/reports/{done}/pdf", headers=_headers(Role.ANALYST))

    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == f'attachment; filename="incident-report-{done}.pdf"'
    assert resp.content.startswith(b"%PDF") and b"/Image" in resp.content  # the thumbnail is in it
    text = resp.content.decode("latin-1")
    for expected in ["Incident report #", "A person leaves.", "Edited by " + EMAILS[Role.OPERATOR],
                     "Finalised by " + EMAILS[Role.OPERATOR], "[not cited]", "A van waits.", "C1@14:00:00",
                     "omni1302 lobby", "Event coming: crime"]:
        assert expected in text, expected
