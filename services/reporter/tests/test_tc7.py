"""OMNI-1406: the TC-7 check's rule for a report on a site: its sentences cite frames of at least 2 cameras."""

from datetime import UTC, datetime

from reporter.tc7 import check

SITE = {"name": "crossing", "members": [{"position": 1}, {"position": 2}, {"position": 3}]}
STORED = {"V1@0:10.0": "video:1", "V1@0:11.0": "video:1", "V2@0:10.0": "video:2"}


def _row(cites: list[str], site: dict | None = SITE) -> dict:
    sentence = {"text": "A car stops.", "grounded": True, "citation_ids": cites}
    return {"id": 1, "alert_id": None, "status": "done", "model": "qwen", "narrative": "A car stops.",
            "timeline": [{"t": 10.0, "sentences": [sentence]}], "error": None,
            "generation": {"opening": [sentence], "evidence": {"site": site} if site else {}},
            "created_at": datetime(2026, 12, 24, tzinfo=UTC), "finished_at": datetime(2026, 12, 24, tzinfo=UTC),
            "event_type": "Manual incident", "video_id": 1, "camera_id": None, "filename": "a.mp4"}


def test_a_site_report_citing_two_cameras_passes():
    result = check(_row(["V1@0:10.0", "V2@0:10.0"]), STORED)
    assert result["pass"] and result["cameras_cited"] == ["video:1", "video:2"] and result["site_cameras"] == 3


def test_a_site_report_citing_one_camera_fails():
    result = check(_row(["V1@0:10.0", "V1@0:11.0"]), STORED)
    assert not result["pass"]
    assert result["problems"] == ["cites 1 camera(s) of site 'crossing', fewer than 2"]


def test_a_report_on_no_site_needs_one_camera():
    assert check(_row(["V1@0:10.0"], site=None), STORED)["pass"]
