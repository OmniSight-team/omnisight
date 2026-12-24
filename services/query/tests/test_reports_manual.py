"""OMNI-1405: a report on a manual incident (D-75): a site, the member it is seen from, a time.

Requires Postgres (`docker compose up -d`); runs on the test database (conftest). The report is written by
`reporter`; here a finished one is written directly, as `reporter` would.
"""

from datetime import UTC, datetime

import pytest
from app.db import SessionLocal
from app.main import app
from app.models import Camera, Report, Site, SiteMember, User, Video
from app.security import hash_password
from fastapi.testclient import TestClient
from omnisight_common import CameraStatus, Domain, Role, VideoSource, VideoStatus
from omnisight_common.reports import ReportStatus

client = TestClient(app)

TEST_PASSWORD = "Omni1405Pass!"
EMAILS = {
    Role.OPERATOR: "omni1405-operator@omnisight.local",
    Role.ANALYST: "omni1405-analyst@omnisight.local",
    Role.ADMIN: "omni1405-admin@omnisight.local",
}


@pytest.fixture(scope="module", autouse=True)
def users():
    with SessionLocal() as s:
        for role, email in EMAILS.items():
            s.add(User(email=email, password_hash=hash_password(TEST_PASSWORD), role=role, is_active=True))
        s.commit()
    yield
    with SessionLocal() as s:
        s.query(Report).filter(Report.generated_by.in_(
            s.query(User.id).filter(User.email.in_(EMAILS.values())))).delete(synchronize_session=False)
        s.query(User).filter(User.email.in_(EMAILS.values())).delete(synchronize_session=False)
        s.commit()


def _headers(role: Role) -> dict[str, str]:
    resp = client.post("/auth/login", json={"email": EMAILS[role], "password": TEST_PASSWORD})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def sites():
    """A video site (two views, 69 s long) and a camera site (two cameras)."""
    with SessionLocal() as s:
        videos = [Video(filename=f"omni1405_view{i}.mp4", path=f"/data/videos/omni1405_{i}.mp4", duration_s=69.0,
                        source=VideoSource.UPLOAD, size_bytes=1, status=VideoStatus.READY) for i in (1, 2)]
        cameras = [Camera(name=f"omni1405 cam {i}", rtsp_url=f"rtsp://x/omni1405_{i}", location="x", group_name="g",
                          domain=Domain.TRAFFIC, status=CameraStatus.REGISTERED) for i in (1, 2)]
        s.add_all(videos + cameras)
        s.flush()
        video_site = Site(name="omni1405 crossing", kind="video", domain=Domain.TRAFFIC)
        camera_site = Site(name="omni1405 lot", kind="camera", domain=Domain.TRAFFIC)
        s.add_all([video_site, camera_site])
        s.flush()
        s.add_all([SiteMember(site_id=video_site.id, video_id=v.id, position=i) for i, v in enumerate(videos, 1)]
                  + [SiteMember(site_id=camera_site.id, camera_id=c.id, position=i) for i, c in enumerate(cameras, 1)])
        s.commit()
        ids = {"video_site": video_site.id, "camera_site": camera_site.id, "videos": [v.id for v in videos],
               "cameras": [c.id for c in cameras]}
    yield ids
    with SessionLocal() as s:
        s.query(Report).filter(Report.incident["site_id"].astext.in_(
            [str(ids["video_site"]), str(ids["camera_site"])])).delete(synchronize_session=False)
        s.query(Site).filter(Site.id.in_([ids["video_site"], ids["camera_site"]])).delete(synchronize_session=False)
        s.query(Video).filter(Video.id.in_(ids["videos"])).delete(synchronize_session=False)
        s.query(Camera).filter(Camera.id.in_(ids["cameras"])).delete(synchronize_session=False)
        s.commit()


def _generate(role: Role, **incident):
    return client.post("/reports/generate", json={"incident": incident}, headers=_headers(role))


def test_a_manual_incident_on_a_video_site_queues_a_report(sites):
    resp = _generate(Role.OPERATOR, site_id=sites["video_site"], position=2, at_s=45.2,
                     description="  a car hits a pedestrian ")
    assert resp.status_code == 202, resp.text
    report_id = resp.json()["report_id"]
    with SessionLocal() as s:
        stored = s.get(Report, report_id)
        assert stored.alert_id is None and stored.status == ReportStatus.QUEUED
        assert stored.incident == {"site_id": sites["video_site"], "site_name": "omni1405 crossing", "position": 2,
                                   "description": "a car hits a pedestrian", "video_id": sites["videos"][1],
                                   "footage_name": "omni1405_view2.mp4", "at_s": 45.2}
    report = client.get(f"/reports/{report_id}", headers=_headers(Role.ANALYST)).json()
    assert (report["alert_id"], report["event_type"], report["video_id"], report["video_name"], report["site_name"]) == (
        None, "Manual incident", sites["videos"][1], "omni1405_view2.mp4", "omni1405 crossing")
    listed = client.get(f"/reports?video_id={sites['videos'][1]}", headers=_headers(Role.ADMIN)).json()
    assert [r["id"] for r in listed] == [report_id]
    # Every request is a new incident: a second one is a second report.
    again = _generate(Role.ANALYST, site_id=sites["video_site"], at_s=45.2)
    assert again.status_code == 202 and again.json()["report_id"] != report_id


def test_a_camera_site_takes_a_wall_clock_time(sites):
    resp = _generate(Role.OPERATOR, site_id=sites["camera_site"], at="2026-12-24T14:05:02")
    assert resp.status_code == 202, resp.text
    with SessionLocal() as s:
        incident = s.get(Report, resp.json()["report_id"]).incident
    # A time without a zone is the cameras' (Asia/Jerusalem).
    assert incident["camera_id"] == sites["cameras"][0] and incident["position"] == 1
    assert datetime.fromisoformat(incident["at"]) == datetime(2026, 12, 24, 12, 5, 2, tzinfo=UTC)


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"alert_id": 1, "incident": {"site_id": 1, "at_s": 1}}, 422),
        ({}, 422),
        ({"incident": {"site_id": 2_000_000_000, "at_s": 1}}, 404),
    ],
)
def test_an_alert_or_an_incident_never_both_nor_neither(sites, body, code):
    assert client.post("/reports/generate", json=body, headers=_headers(Role.OPERATOR)).status_code == code


def test_a_bad_incident_is_refused(sites):
    assert _generate(Role.OPERATOR, site_id=sites["video_site"], position=3, at_s=1).status_code == 404
    assert _generate(Role.OPERATOR, site_id=sites["video_site"]).json()["detail"].startswith("a video site")
    assert _generate(Role.OPERATOR, site_id=sites["video_site"], at_s=70).status_code == 422
    assert _generate(Role.OPERATOR, site_id=sites["camera_site"], at_s=10).json()["detail"].startswith("a camera site")
    assert _generate(Role.ADMIN, site_id=sites["video_site"], at_s=1).status_code == 403


def test_a_finished_manual_report_reads_and_prints(sites, monkeypatch):
    from reportlab import rl_config

    monkeypatch.setattr(rl_config, "pageCompression", 0)
    report_id = _generate(Role.OPERATOR, site_id=sites["video_site"], at_s=30.0,
                          description="a car hits a pedestrian").json()["report_id"]
    with SessionLocal() as s:
        r = s.get(Report, report_id)
        r.status, r.finished_at, r.narrative, r.timeline, r.model = (
            ReportStatus.DONE, datetime.now(UTC), "Fake.", [], "fake")
        r.generation = {"evidence": {"site": {"id": sites["video_site"], "name": "omni1405 crossing", "members": [
            {"position": 1, "footage": f"video:{sites['videos'][0]}", "name": "omni1405_view1.mp4", "offset_s": 0,
             "overlap": 1, "kept": 0}]}}}
        s.commit()
    pdf = client.get(f"/reports/{report_id}/pdf", headers=_headers(Role.ADMIN))
    assert pdf.status_code == 200
    body = pdf.content.decode("latin-1")
    for text in ("The incident", "a car hits a pedestrian", "omni1405 crossing", "The cameras of site", "0:30.0"):
        assert text in body, text
    assert "The alert" not in body
