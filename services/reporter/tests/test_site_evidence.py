"""OMNI-1405: evidence across the cameras of a site (D-75): the spatial term, the site's clock, the window over every
member, the FOV filter, and the manual incident. Pure steps on made-up hits; then the whole stage on an in-memory
Qdrant and a site in the test database (conftest), as `test_evidence.py` does for one camera.
"""

import json
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from omnisight_common.clip_vectors import (
    CLIP_VECTOR_SIZE,
    clip_point,
    ensure_clip_collection,
)
from omnisight_common.frame_vectors import (
    FRAME_VECTOR_SIZE,
    ensure_frame_collection,
    frame_point,
)
from qdrant_client import QdrantClient
from reporter.evidence import (
    FRAME_QUERY,
    EvidenceError,
    EvidenceStage,
    Hit,
    Incident,
    Member,
    SiteView,
    binned_evidence,
    rerank,
    window_filter,
)
from reporter.narrative import Bin, Frame, Prompt
from reporter.worker import Job
from sqlalchemy import text
from test_evidence import C, FakeEncoder, _payload, _vector, engine

TZ = ZoneInfo("Asia/Jerusalem")
SITE = SiteView(id=7, name="crossing", members=(
    Member(1, "video:1", "own.mp4", 0.0, 1.0),
    Member(2, "video:2", "near.mp4", 2.0, 0.5),  # starts 2 s after the site clock: its 10 s is the site's 12 s
    Member(3, "video:3", "unrelated.mp4", 0.0, 0.0),
))


def _incident(**kw) -> Incident:
    base = {"alert_id": None, "event_type": "Manual incident", "domain": "traffic", "segment_id": 100,
            "camera_id": None, "video_id": 1, "timestamp_s": 12.0, "captured": datetime(2026, 12, 24, tzinfo=UTC),
            "site": SITE, "description": "a car hits a pedestrian"}
    return Incident(**(base | kw))


def _hit(segment_id: int, video_id: int, t: float, similarity: float) -> Hit:
    return Hit(FRAME_QUERY, segment_id, None, video_id, t, f"/f/{segment_id}.jpg", None, similarity)


# ---------------------------------------------------------------------------- the pure steps


def test_spatial_is_the_overlap_and_time_is_the_sites_clock():
    incident = _incident()
    assert [incident.spatial(f) for f in ("video:1", "video:2", "video:3", "video:9")] == [1.0, 0.5, 0.0, 0.0]
    assert incident.t_site == 12.0
    # Video 2 at its own 10 s is the site's 12 s: as close in time as the incident's own frame.
    kept = rerank({FRAME_QUERY: [_hit(1, 1, 12.0, 0.9), _hit(2, 2, 10.0, 0.9), _hit(3, 2, 12.0, 0.1)]}, incident)
    by_id = {s.hit.segment_id: s for s in kept}
    assert by_id[1].temporal == by_id[2].temporal == 1.0
    assert (by_id[1].spatial, by_id[2].spatial) == (1.0, 0.5)
    assert by_id[1].score - by_id[2].score == pytest.approx(0.2 * 0.5)


def test_bins_use_the_sites_clock_and_ids_the_footages_own_time():
    incident = _incident()
    kept = rerank({FRAME_QUERY: [_hit(1, 1, 12.5, 0.9), _hit(2, 2, 10.5, 0.8), _hit(3, 3, 20.0, 1.0)]}, incident)
    evidence = binned_evidence(kept, incident, TZ)
    # Line 9: video 3 has overlap 0 with the incident's footage, so it is dropped though it ranked.
    assert {e.video_id for e in evidence} == {1, 2}
    assert len(kept) == 3
    # Both are at the site's 12.5 s, one bin; each id keeps its own video's time.
    assert [(e.cite_id, e.bin, e.site_t) for e in evidence] == [("V1@0:12.5", 6, 12.5), ("V2@0:10.5", 6, 12.5)]


def _dense(incident_video: int = 1) -> list[Hit]:
    """Two frames a second's apart in each of 15 bins on cameras 1 and 2 (report 17's shape): camera 1's always
    score higher, by its spatial term."""
    hits = []
    for b in range(15):
        for k, t in enumerate((2.0 * b, 2.0 * b + 1.0)):
            hits.append(_hit(1000 + 2 * b + k, 1, t, 0.9))
            hits.append(_hit(2000 + 2 * b + k, 2, t - 2.0, 0.9))  # video 2's own time: offset +2 s
    return hits


def test_on_a_site_at_most_half_of_n_come_from_one_camera():
    incident = _incident()
    # Without the cap (Algorithm 6 plus D-74), camera 1 takes both places of every bin.
    # N = 12 and two per bin everywhere, as when the limit was set (OMNI-1405).
    uncapped = rerank({FRAME_QUERY: _dense()}, incident, per_camera=None, top_n=12, per_bin_near=None)
    assert {s.hit.video_id for s in uncapped} == {1}
    kept = rerank({FRAME_QUERY: _dense()}, incident, top_n=12, per_camera=6, per_bin_near=None)
    assert len(kept) == 12
    assert sorted(s.hit.video_id for s in kept).count(1) == 6
    assert sorted(s.hit.video_id for s in kept).count(2) == 6
    # The six of camera 1 are still its best: the ones nearest the incident's 12 s (9 and 15 tie; the earlier wins).
    assert sorted(s.hit.timestamp_s for s in kept if s.hit.video_id == 1) == [9.0, 10.0, 11.0, 12.0, 13.0, 14.0]


def test_off_a_site_one_camera_keeps_all_n():
    incident = _incident(site=None, alert_id=5, event_type="Event coming: crash", description=None)
    kept = rerank({FRAME_QUERY: [h for h in _dense() if h.video_id == 1]}, incident)
    assert len(kept) == 12  # N
    assert {s.hit.video_id for s in kept} == {1}


def test_the_window_has_one_clause_per_member_on_the_sites_clock():
    f = window_filter(_incident(), "siglip", "r1")
    assert [c.key for c in f.must] == ["model", "model_revision"]
    clauses = {c.must[0].match.value: (c.must[1].range.gte, c.must[1].range.lte) for c in f.should}
    assert clauses == {"video:1": (-18.0, 42.0), "video:2": (-20.0, 40.0), "video:3": (-18.0, 42.0)}


def test_the_site_prompt_names_each_frames_camera_and_its_site_time():
    incident = _incident(timestamp_s=12.0)
    evidence = binned_evidence(rerank({FRAME_QUERY: [_hit(1, 1, 12.5, 0.9), _hit(2, 2, 10.5, 0.8)]}, incident),
                               incident, TZ)
    prompt = Prompt(incident, "a car hits a pedestrian", [Bin(1, [Frame(e, b"") for e in evidence])], 2.0)
    texts = [part["text"] for part in prompt.messages()[1]["content"] if part["type"] == "text"]
    assert 'of one site, "crossing"' in texts[0]
    assert "camera 1 (own.mp4), camera 2 (near.mp4), camera 3 (unrelated.mp4)" in texts[0]
    assert "An operator reported an incident seen from camera 1: a car hits a pedestrian." in texts[0]
    assert texts[2:] == ["[V1@0:12.5] camera 1, t+0.5 s", "[V2@0:10.5] camera 2, t+0.5 s"]


def test_a_report_on_footage_in_no_site_gets_the_one_camera_prompt():
    incident = _incident(site=None, alert_id=5, event_type="Event coming: crash", description=None)
    evidence = binned_evidence(rerank({FRAME_QUERY: [_hit(1, 1, 12.5, 0.9)]}, incident), incident, TZ)
    texts = [p["text"] for p in Prompt(incident, "traffic footage of a crash", [Bin(1, [Frame(evidence[0], b"")])],
                                       2.0).messages()[1]["content"] if p["type"] == "text"]
    assert texts[0].startswith("An automatic detector raised an alert for: Event coming: crash")
    assert texts[2] == "[V1@0:12.5] t+0.5 s"


# ---------------------------------------------------------------------------- the whole stage


@pytest.fixture
def site_stored():
    """Three videos of one site (overlaps 1-2 0.5, 1-3 0; video 2 offset +2 s), frames every 2 s from 0 to 60 s
    in each (line 9 dropping an overlap-0 view is `test_bins_use_the_sites_clock...`); a confirmed alert on video 1's frame at 30 s; a manual incident at 20 s seen from video 1."""
    with engine.begin() as conn:
        def row(sql: str, **params) -> int:
            return conn.execute(text(sql), params).scalar_one()

        videos = [row("INSERT INTO videos (filename, path, source, size_bytes, status) VALUES "
                      f"('omni1405_{i}.mp4', '/data/videos/omni1405_{i}.mp4', 'upload', 1, 'ready') RETURNING id")
                  for i in (1, 2, 3)]
        site = row("INSERT INTO sites (name, kind, domain) VALUES ('omni1405 crossing', 'video', 'traffic') RETURNING id")
        members = [row("INSERT INTO site_members (site_id, video_id, position, offset_s) VALUES (:s, :v, :p, :o) "
                       "RETURNING id", s=site, v=v, p=p, o=o)
                   for p, (v, o) in enumerate(zip(videos, (0.0, 2.0, 0.0), strict=True), start=1)]
        conn.execute(text("INSERT INTO site_overlaps VALUES (:a, :b, 0.5), (:a, :c, 0.0)"),
                     {"a": members[0], "b": members[1], "c": members[2]})
        uploaded = {v: conn.execute(text("SELECT created_at FROM videos WHERE id = :v"), {"v": v}).scalar_one()
                    for v in videos}
        segments: dict[tuple[int, float], int] = {}
        for v in videos:
            for i, t in enumerate(range(0, 61, 2)):
                segments[(v, float(t))] = row(
                    "INSERT INTO segments (video_id, frame_index, timestamp_s, admitted, source_type) "
                    "VALUES (:v, :i, :t, true, 'upload') RETURNING id", v=v, i=i, t=float(t))
        alert = row("INSERT INTO alerts (video_id, segment_id, event_type, severity, source, status, reviewed_at) "
                    "VALUES (:v, :s, 'Event coming: crash', 'high', 'model', 'confirmed', now()) RETURNING id",
                    v=videos[0], s=segments[(videos[0], 30.0)])
        manual = {"site_id": site, "site_name": "omni1405 crossing", "position": 1, "video_id": videos[0],
                  "footage_name": "omni1405_1.mp4", "at_s": 20.3, "description": "a car hits a pedestrian"}
        report = row("INSERT INTO reports (incident, status) VALUES (CAST(:m AS jsonb), 'queued') RETURNING id",
                     m=json.dumps(manual))

    try:
        qdrant = QdrantClient(":memory:")
        ensure_frame_collection(qdrant, C.frame)
        ensure_clip_collection(qdrant, C.clip)
        frames, clips = [], []
        for (v, t), sid in segments.items():
            # Video 2 the most like the query, video 1 next; video 3 (overlap 0) the least.
            lean = {videos[0]: 0.05, videos[1]: 0.0, videos[2]: 0.2}[v]
            frames.append(frame_point(_payload(sid, t, video_id=v, uploaded_at=uploaded[v]), _vector(FRAME_VECTOR_SIZE, lean)))
            clips.append(clip_point(_payload(sid, t, video_id=v, uploaded_at=uploaded[v], model="iv2", revision="r2"),
                                    _vector(CLIP_VECTOR_SIZE, lean)))
        qdrant.upsert(C.frame, points=frames)
        qdrant.upsert(C.clip, points=clips)
        yield {"qdrant": qdrant, "videos": videos, "site": site, "alert": alert, "report": report, "segments": segments}
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM reports WHERE id = :r"), {"r": report})
            conn.execute(text("DELETE FROM alerts WHERE id = :a"), {"a": alert})
            conn.execute(text("DELETE FROM sites WHERE id = :s"), {"s": site})
            conn.execute(text("DELETE FROM segments WHERE video_id = ANY(:v)"), {"v": videos})
            conn.execute(text("DELETE FROM videos WHERE id = ANY(:v)"), {"v": videos})


def _gather(site_stored, job: Job):
    encoder = FakeEncoder()
    return EvidenceStage(site_stored["qdrant"], encoder, C, TZ).gather(engine, job), encoder


def test_a_manual_incident_gathers_from_the_sites_overlapping_members_on_its_clock(site_stored):
    v1, v2, _ = site_stored["videos"]
    gathered, encoder = _gather(site_stored, Job(report_id=site_stored["report"], alert_id=None))

    assert encoder.query == "a car hits a pedestrian"
    cited = {e.video_id for e in gathered.evidence}
    assert cited == {v1, v2}
    # The incident's frame is video 1's nearest to 20.3 s: 20 s on the site's clock.
    for e in gathered.evidence:
        assert abs(e.site_t - 20.0) <= 30.0
        assert e.site_t == e.timestamp_s + (2.0 if e.video_id == v2 else 0.0)
    assert [e.site_t for e in gathered.evidence] == sorted(e.site_t for e in gathered.evidence)
    site = gathered.info["site"]
    assert site["name"] == "omni1405 crossing" and site["cameras_cited"] == 2
    assert [(m["position"], m["overlap"], m["offset_s"]) for m in site["members"]] == [(1, 1.0, 0.0), (2, 0.5, 2.0),
                                                                                    (3, 0.0, 0.0)]
    assert site["members"][2]["kept"] == 0
    assert gathered.info["manual"]["anchor_segment_id"] == site_stored["segments"][(v1, 20.0)]


def test_an_alert_on_a_site_member_is_a_site_report(site_stored):
    gathered, encoder = _gather(site_stored, Job(report_id=1, alert_id=site_stored["alert"]))
    assert encoder.query == "traffic footage of a crash"
    assert gathered.info["site"]["id"] == site_stored["site"]
    assert site_stored["videos"][2] not in {e.video_id for e in gathered.evidence}


def test_a_manual_incident_whose_footage_left_its_site_fails_clearly(site_stored):
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM site_members WHERE video_id = :v"), {"v": site_stored["videos"][0]})
    with pytest.raises(EvidenceError, match="no longer a member of its site"):
        _gather(site_stored, Job(report_id=site_stored["report"], alert_id=None))


def test_a_manual_incident_with_no_frame_near_its_time_fails_clearly(site_stored):
    with engine.begin() as conn:
        conn.execute(text("UPDATE reports SET incident = jsonb_set(incident, '{at_s}', '500') WHERE id = :r"),
                     {"r": site_stored["report"]})
    with pytest.raises(EvidenceError, match="no stored frame of omni1405_1.mp4 within 30 s"):
        _gather(site_stored, Job(report_id=site_stored["report"], alert_id=None))


def test_a_traffic_site_states_the_operators_incident_as_a_fact_and_asks_collision_or_near_miss():
    """OMNI-1408: the operator's report is a fact; a traffic site lists collision and near miss, not "nothing"."""
    incident = _incident(description="a car nearly hits a pedestrian")
    evidence = binned_evidence(rerank({FRAME_QUERY: [_hit(1, 1, 12.5, 0.9), _hit(2, 2, 10.5, 0.8)]}, incident), incident, TZ)
    prompt = Prompt(incident, "a car nearly hits a pedestrian", [Bin(1, [Frame(e, b'') for e in evidence])], 2.0)
    text = prompt.messages()[1]["content"][0]["text"]
    assert text.startswith("An operator reported an incident seen from camera 1: a car nearly hits a pedestrian. "
                           "This is confirmed: treat it as a fact.")
    assert "- collision: " in text and "- near miss: " in text and "- nothing: " not in text
    assert list(prompt.outcomes()) == ["collision", "near miss"]


def test_step_1s_question_is_kept_and_offers_nothing():
    """OMNI-1408 step 1, kept off: the incident as a question to check, with "nothing" among the outcomes."""
    incident = _incident(description="a car and a pedestrian")
    evidence = binned_evidence(rerank({FRAME_QUERY: [_hit(1, 1, 12.5, 0.9)]}, incident), incident, TZ)
    prompt = Prompt(incident, "a car and a pedestrian", [Bin(1, [Frame(e, b'') for e in evidence])], 2.0, confirmed=False)
    text = prompt.messages()[1]["content"][0]["text"]
    assert text.startswith("An operator reported an incident seen from camera 1: a car and a pedestrian. Treat this")
    assert list(prompt.outcomes()) == ["collision", "near miss", "nothing"]
