"""OMNI-1404: sites, their members and overlaps (D-75).

Requires Postgres (`docker compose up -d`); runs on the test database (conftest).
"""

import pytest
from app.db import SessionLocal
from app.main import app
from app.models import Camera, Site, SiteMember, SiteOverlap, User, Video
from app.security import hash_password
from fastapi.testclient import TestClient
from omnisight_common import CameraStatus, Domain, Role, VideoSource, VideoStatus
from sqlalchemy.exc import IntegrityError

client = TestClient(app)

TEST_PASSWORD = "Omni1404Pass!"
EMAILS = {
    Role.OPERATOR: "omni1404-operator@omnisight.local",
    Role.ANALYST: "omni1404-analyst@omnisight.local",
    Role.ADMIN: "omni1404-admin@omnisight.local",
}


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
def sources():
    """Three uploaded videos (views of one scene) and two cameras."""
    with SessionLocal() as s:
        videos = [Video(filename=f"omni1404_view{i}.mp4", path=f"/data/videos/omni1404_{i}.mp4",
                        source=VideoSource.UPLOAD, size_bytes=1, status=VideoStatus.READY) for i in (1, 2, 3)]
        cameras = [Camera(name=f"omni1404 cam {i}", rtsp_url=f"rtsp://x/omni1404_{i}", location="x", group_name="g",
                          domain=Domain.TRAFFIC, status=CameraStatus.REGISTERED) for i in (1, 2)]
        s.add_all(videos + cameras)
        s.commit()
        ids = {"videos": [v.id for v in videos], "cameras": [c.id for c in cameras]}
    yield ids
    with SessionLocal() as s:
        s.query(Site).filter(Site.name.like("omni1404%")).delete(synchronize_session=False)
        s.query(Video).filter(Video.id.in_(ids["videos"])).delete(synchronize_session=False)
        s.query(Camera).filter(Camera.id.in_(ids["cameras"])).delete(synchronize_session=False)
        s.commit()


def _site(videos: list[int], **extra) -> dict:
    return {
        "name": "omni1404 crossing", "kind": "video", "domain": "traffic", "description": "WTS 20231006_27_SN19_T1",
        "members": [{"video_id": v} for v in videos],
        "overlaps": [{"a": 1, "b": 2, "overlap": 0.8}, {"a": 3, "b": 2, "overlap": 0.4}],
    } | extra


def test_admin_creates_a_site_and_everyone_reads_it(sources):
    resp = client.post("/sites", json=_site(sources["videos"]), headers=_headers(Role.ADMIN))
    assert resp.status_code == 201, resp.text
    site = resp.json()
    assert [m["position"] for m in site["members"]] == [1, 2, 3]
    assert [m["name"] for m in site["members"]] == ["omni1404_view1.mp4", "omni1404_view2.mp4", "omni1404_view3.mp4"]
    assert all(m["offset_s"] == 0 for m in site["members"])
    # Stored once per pair, shown lower position first; the pair 1-3 not given (0).
    assert site["overlaps"] == [{"a": 1, "b": 2, "overlap": 0.8}, {"a": 2, "b": 3, "overlap": 0.4}]
    with SessionLocal() as s:
        assert s.query(SiteOverlap).join(SiteMember, SiteMember.id == SiteOverlap.member_a_id).filter(
            SiteMember.site_id == site["id"]).count() == 2
    for role in (Role.OPERATOR, Role.ANALYST, Role.ADMIN):
        assert client.get(f"/sites/{site['id']}", headers=_headers(role)).json() == site
        assert site in client.get("/sites", headers=_headers(role)).json()


def test_only_admins_change_sites(sources):
    for role in (Role.OPERATOR, Role.ANALYST):
        assert client.post("/sites", json=_site(sources["videos"]), headers=_headers(role)).status_code == 403
    site = client.post("/sites", json=_site(sources["videos"]), headers=_headers(Role.ADMIN)).json()
    for role in (Role.OPERATOR, Role.ANALYST):
        h = _headers(role)
        assert client.put(f"/sites/{site['id']}/overlaps", json={"overlaps": []}, headers=h).status_code == 403
        assert client.patch(f"/sites/{site['id']}/members/2", json={"offset_s": 1}, headers=h).status_code == 403
        assert client.delete(f"/sites/{site['id']}", headers=h).status_code == 403
    assert client.get("/sites").status_code == 401


@pytest.mark.parametrize(
    "change",
    [
        {"kind": "camera"},  # video ids in a camera site
        {"members": [{"video_id": 1}]},  # one member
        {"overlaps": [{"a": 1, "b": 1, "overlap": 0.5}]},
        {"overlaps": [{"a": 1, "b": 4, "overlap": 0.5}]},
        {"overlaps": [{"a": 1, "b": 2, "overlap": 1.5}]},
        {"overlaps": [{"a": 1, "b": 2, "overlap": 0.5}, {"a": 2, "b": 1, "overlap": 0.6}]},
        {"members": [{"camera_id": 1, "offset_s": 2.0}, {"camera_id": 2}], "kind": "camera"},
    ],
)
def test_bad_sites_are_refused(sources, change):
    assert client.post("/sites", json=_site(sources["videos"], **change), headers=_headers(Role.ADMIN)).status_code == 422


def test_a_listed_twice_source_unknown_source_and_second_site_are_refused(sources):
    h = _headers(Role.ADMIN)
    v1, v2, v3 = sources["videos"]
    assert client.post("/sites", json=_site([v1, v1, v2], overlaps=[]), headers=h).status_code == 422
    assert client.post("/sites", json=_site([v1, 2_000_000_000], overlaps=[]), headers=h).status_code == 404
    assert client.post("/sites", json=_site([v1, v2], overlaps=[]), headers=h).status_code == 201
    # The name is taken; v2 is already in a site.
    assert client.post("/sites", json=_site([v3, v1], overlaps=[]), headers=h).status_code == 409
    resp = client.post("/sites", json=_site([v3, v2], name="omni1404 other", overlaps=[]), headers=h)
    assert resp.status_code == 409 and "already a member" in resp.json()["detail"]


def test_overlaps_replaced_offsets_set_and_site_deleted(sources):
    h = _headers(Role.ADMIN)
    site = client.post("/sites", json=_site(sources["videos"]), headers=h).json()
    resp = client.put(f"/sites/{site['id']}/overlaps", json={"overlaps": [{"a": 3, "b": 1, "overlap": 0.3}]},
                      headers=h)
    assert resp.status_code == 200 and resp.json()["overlaps"] == [{"a": 1, "b": 3, "overlap": 0.3}]
    assert client.put(f"/sites/{site['id']}/overlaps", json={"overlaps": [{"a": 1, "b": 9, "overlap": 0.3}]},
                      headers=h).status_code == 422
    resp = client.patch(f"/sites/{site['id']}/members/2", json={"offset_s": -1.5}, headers=h)
    assert [m["offset_s"] for m in resp.json()["members"]] == [0, -1.5, 0]
    assert client.patch(f"/sites/{site['id']}/members/7", json={"offset_s": 1}, headers=h).status_code == 404
    assert client.delete(f"/sites/{site['id']}", headers=h).status_code == 204
    assert client.get(f"/sites/{site['id']}", headers=h).status_code == 404
    with SessionLocal() as s:
        assert s.query(SiteMember).filter(SiteMember.video_id.in_(sources["videos"])).count() == 0


def test_camera_site_and_the_database_rules(sources):
    h = _headers(Role.ADMIN)
    c1, c2 = sources["cameras"]
    body = {"name": "omni1404 cams", "kind": "camera", "domain": "traffic",
            "members": [{"camera_id": c1}, {"camera_id": c2}], "overlaps": [{"a": 1, "b": 2, "overlap": 1.0}]}
    site = client.post("/sites", json=body, headers=h).json()
    assert [m["name"] for m in site["members"]] == ["omni1404 cam 1", "omni1404 cam 2"]
    assert client.patch(f"/sites/{site['id']}/members/1", json={"offset_s": 3}, headers=h).status_code == 422
    with SessionLocal() as s:
        s.add(SiteMember(site_id=site["id"], camera_id=c1, video_id=sources["videos"][0], position=3))
        with pytest.raises(IntegrityError):
            s.commit()
