"""OMNI-1303: the evidence of a report, Algorithm 6 lines 1-10 (D-74), on hand-made data.

The pure steps (the query, the scaling, the re-rank, the bins, the citation ids) on made-up hits; then the
whole stage on an in-memory Qdrant (as search's tests use) with points written by `frame_point` /
`clip_point`, and an alert in the test database (conftest). The text encoder is a fake: fixed vectors.
"""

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
    FramePayload,
    ensure_frame_collection,
    frame_point,
)
from omnisight_common.frame_vectors import captured_at as captured_at_of
from omnisight_common.segment_source_type import SegmentSourceType
from qdrant_client import QdrantClient
from reporter.evidence import (
    CLIP_QUERY,
    CLIP_SELF,
    FRAME_QUERY,
    Collections,
    EvidenceError,
    EvidenceStage,
    Hit,
    Incident,
    binned_evidence,
    cite_id,
    query_text,
    rerank,
    scaled,
    time_bin,
)
from reporter.settings import settings
from reporter.worker import Job
from sqlalchemy import create_engine, text

engine = create_engine(settings.database_url)
assert settings.postgres_db == "omnisight_test", "tests must never run on the stack's database"

TZ = ZoneInfo("Asia/Jerusalem")
T = 1_765_710_000.0  # the alert frame's time on the camera (Unix s): 2025-12-14 13:00:00 in Jerusalem
C = Collections(frame="omni1303_frames", clip="omni1303_clips", frame_model="siglip", frame_revision="r1",
                clip_model="iv2", clip_revision="r2")


def _incident(**kw) -> Incident:
    base = {"alert_id": 1, "event_type": "Event coming: crime", "domain": "surveillance", "segment_id": 100,
            "camera_id": 3, "video_id": None, "timestamp_s": T, "captured": datetime.fromtimestamp(T, UTC)}
    return Incident(**(base | kw))


def _hit(segment_id: int, t: float, similarity: float, query: str = FRAME_QUERY, camera_id: int | None = 3,
         video_id: int | None = None) -> Hit:
    return Hit(query, segment_id, camera_id, video_id, t, f"/f/{segment_id}.jpg", None, similarity)


# ---------------------------------------------------------------------------- the pure steps


def test_the_query_comes_from_the_alert_and_its_setting():
    assert query_text("Event coming: crime", "surveillance") == "surveillance footage of a crime"
    assert query_text("Event coming: crash", "traffic") == "traffic footage of a crash"
    assert query_text("Event coming: crime", None) == "footage of a crime"
    assert query_text("Sustained motion in zone", "surveillance") == "sustained motion in zone"


def test_similarity_is_scaled_within_each_list():
    hits = [_hit(1, T, 0.2), _hit(2, T, 0.4), _hit(3, T, 0.3)]
    assert scaled(hits) == pytest.approx([0.0, 1.0, 0.5])
    assert scaled([_hit(1, T, 0.7), _hit(2, T, 0.7)]) == [1.0, 1.0]
    assert scaled([]) == []


def test_rerank_weighs_similarity_time_and_camera_and_keeps_an_items_best_score():
    incident = _incident()
    lists = {
        # Most similar, but 30 s away (temporal 0): 0.5 * 1 + 0 + 0.2.
        FRAME_QUERY: [_hit(1, T + 30, 0.9), _hit(2, T, 0.1), _hit(3, T + 15, 0.5)],
        # Segment 2 again, the best of this list: its best score is kept, once.
        CLIP_QUERY: [_hit(2, T, 0.8, CLIP_QUERY), _hit(4, T - 6, 0.2, CLIP_QUERY)],
    }
    kept = rerank(lists, incident)

    assert [s.hit.segment_id for s in kept] == [2, 1, 3, 4]  # 1.0, 0.7, 0.6, 0.44
    by_id = {s.hit.segment_id: s for s in kept}
    assert by_id[2].score == pytest.approx(0.5 * 1 + 0.3 * 1 + 0.2)  # from the clip list, not the frame list's 0
    assert by_id[1].score == pytest.approx(0.5 * 1 + 0.3 * 0 + 0.2)
    assert by_id[3].score == pytest.approx(0.5 * 0.5 + 0.3 * 0.5 + 0.2)
    assert by_id[4].temporal == pytest.approx(0.8)
    assert len(rerank(lists, incident, top_n=2)) == 2


def test_at_most_two_frames_per_bin_spread_the_top_n_over_the_window():
    """D-74's deviation (18 Dec): going down the score order, a frame whose 2 s bin already has two is passed over;
    with `per_bin=None` it is Algorithm 6 as written. Eight frames in one bin next to the alert, four further out."""
    incident = _incident(video_id=12, timestamp_s=16.0)
    near = [_hit(i, 16.0 + i / 100, 0.9, camera_id=None, video_id=12) for i in range(8)]  # bin 8, the best
    far = [_hit(20 + i, 16.0 - 2 * (i + 1), 0.5, camera_id=None, video_id=12) for i in range(4)]  # bins 7, 6, 5, 4
    lists = {FRAME_QUERY: near + far}

    as_written = rerank(lists, incident, per_bin=None, per_bin_near=None, top_n=6)
    limited = rerank(lists, incident, top_n=6, per_bin_near=None)

    assert {time_bin(s.hit.timestamp_s) for s in as_written} == {8}
    assert [s.hit.segment_id for s in limited] == [0, 1, 20, 21, 22, 23]
    assert max(sum(time_bin(s.hit.timestamp_s) == b for s in limited) for b in range(4, 9)) == 2


def test_a_bin_near_the_moment_keeps_four():
    """OMNI-1408 step 2: a bin reaching within 3 s of the alert keeps up to four; one further out keeps two."""
    incident = _incident(video_id=12, timestamp_s=16.0)
    near = [_hit(i, 16.0 + i / 100, 0.9, camera_id=None, video_id=12) for i in range(8)]  # bin 8, at the moment
    far = [_hit(20 + i, 6.0 + i / 100, 0.9, camera_id=None, video_id=12) for i in range(8)]  # bin 3, 10 s before
    kept = rerank({FRAME_QUERY: near + far}, incident, top_n=16, per_bin_near=4)  # step 2's values (off since)

    assert sum(time_bin(s.hit.timestamp_s) == 8 for s in kept) == 4
    assert sum(time_bin(s.hit.timestamp_s) == 3 for s in kept) == 2


def test_citation_ids_name_the_footage_and_the_moment():
    assert cite_id(_hit(1, 34.5, 0, camera_id=None, video_id=12), TZ) == "V12@0:34.5"
    assert cite_id(_hit(1, 3723.44, 0, camera_id=None, video_id=12), TZ) == "V12@1:02:03.4"
    assert cite_id(_hit(1, 5.0, 0, camera_id=None, video_id=7), TZ) == "V7@0:05.0"
    assert cite_id(_hit(1, T, 0), TZ) == "C3@13:00:00"  # UTC 11:00, Jerusalem +2 in December


def test_bins_are_in_time_order_with_unique_ids():
    incident = _incident()
    # Three camera frames within one second (the same id by format), and others; given best first.
    lists = {FRAME_QUERY: [_hit(5, T + 4.9, 0.9), _hit(6, T + 0.2, 0.8), _hit(7, T + 0.5, 0.7), _hit(8, T + 0.9, 0.6),
                           _hit(9, T - 3.0, 0.5)]}
    evidence = binned_evidence(rerank(lists, incident, per_bin=None), incident, TZ)

    assert [e.segment_id for e in evidence] == [9, 6, 7, 8, 5]
    assert [e.timestamp_s for e in evidence] == sorted(e.timestamp_s for e in evidence)
    assert [e.bin for e in evidence] == [time_bin(e.timestamp_s) for e in evidence]
    assert [e.bin for e in evidence] == sorted(e.bin for e in evidence)
    ids = [e.cite_id for e in evidence]
    assert len(set(ids)) == len(ids)
    assert ids[1:4] == ["C3@13:00:00", "C3@13:00:00-2", "C3@13:00:00-3"]
    assert sorted(e.rank for e in evidence) == [1, 2, 3, 4, 5]


def test_a_two_second_bin_is_floor_of_the_time_over_two():
    assert [time_bin(t) for t in (0.0, 1.99, 2.0, 3.5, 4.0, -0.5)] == [0, 0, 1, 1, 2, -1]


# ---------------------------------------------------------------------------- the whole stage


class FakeEncoder:
    def frame_text(self, query: str) -> list[float]:
        self.query = query
        return _vector(FRAME_VECTOR_SIZE, 0)

    def clip_text(self, query: str) -> list[float]:
        return _vector(CLIP_VECTOR_SIZE, 0)


def _vector(size: int, lean: float) -> list[float]:
    """A unit-ish vector pointing mostly along axis 0, leaning towards axis 1 by `lean` (0 = the query)."""
    v = [0.0] * size
    v[0], v[1] = 1.0, lean
    return v


def _payload(segment_id: int, t: float, *, camera_id=None, video_id=None, model="siglip", revision="r1",
             uploaded_at=None) -> FramePayload:
    source = SegmentSourceType.CAMERA if camera_id is not None else SegmentSourceType.UPLOAD
    return FramePayload(segment_id=segment_id, video_id=video_id, camera_id=camera_id, source_type=source,
                        domain="surveillance", timestamp_s=t, captured_at=captured_at_of(source, t, uploaded_at),
                        frame_path=f"/data/frames/{segment_id}.jpg", thumb_path=f"/data/thumbs/{segment_id}.jpg",
                        model=model, model_revision=revision)


@pytest.fixture
def stored():
    """In the test database: a camera with frames, a second camera, a video (with its upload time), and two
    confirmed alerts: one on the camera's frame at T, one on the replay camera pointing at the video's frame.
    In Qdrant: frame and clip points of all of them, some outside the window, one of another model."""
    with engine.begin() as conn:
        def row(sql: str, **params) -> int:
            return conn.execute(text(sql), params).scalar_one()

        cam = row("INSERT INTO cameras (name, rtsp_url, location, group_name, domain, status) VALUES "
                  "('omni1303 a', 'rtsp://x/1303a', 'l', 'g', 'surveillance', 'registered') RETURNING id")
        other = row("INSERT INTO cameras (name, rtsp_url, location, group_name, domain, status) VALUES "
                    "('omni1303 b', 'rtsp://x/1303b', 'l', 'g', 'surveillance', 'registered') RETURNING id")
        replay = row("INSERT INTO cameras (name, rtsp_url, location, group_name, domain, status) VALUES "
                     "('omni1303 replay', 'rtsp://x/1303r', 'l', 'Replay', 'traffic', 'registered') RETURNING id")
        video = row("INSERT INTO videos (filename, path, source, size_bytes, status) VALUES "
                    "('omni1303.mp4', '/data/videos/omni1303.mp4', 'upload', 1, 'ready') RETURNING id")
        uploaded_at = conn.execute(text("SELECT created_at FROM videos WHERE id = :v"), {"v": video}).scalar_one()

        indexes = iter(range(1000))

        def segment(t: float, camera_id=None, video_id=None) -> int:
            source = "camera" if camera_id is not None else "upload"
            return row("INSERT INTO segments (camera_id, video_id, frame_index, timestamp_s, admitted, source_type) "
                       "VALUES (:c, :v, :i, :t, true, :s) RETURNING id",
                       c=camera_id, v=video_id, i=next(indexes), t=t, s=source)

        # The camera: inside the window at -25, -3, 0 (the alert), +0.4, +12, +29; outside at -40, +31.
        cam_times = [-40, -25, -3, 0, 0.4, 12, 29, 31]
        cam_segments = {dt: segment(T + dt, camera_id=cam) for dt in cam_times}
        other_segment = segment(T, camera_id=other)
        # The video: the alert frame at 34.5 s; frames at 10, 50, 64.6 (outside: 34.5 + 30 = 64.5).
        video_times = [10.0, 34.5, 50.0, 64.6]
        video_segments = {t: segment(t, video_id=video) for t in video_times}

        def alert(camera_id: int, segment_id: int, event: str) -> int:
            return row("INSERT INTO alerts (camera_id, segment_id, event_type, severity, source, status, reviewed_at) "
                       "VALUES (:c, :s, :e, 'high', 'model', 'confirmed', now()) RETURNING id",
                       c=camera_id, s=segment_id, e=event)

        on_camera = alert(cam, cam_segments[0], "Event coming: crime")
        on_replay = alert(replay, video_segments[34.5], "Event coming: crash")

    qdrant = QdrantClient(":memory:")
    ensure_frame_collection(qdrant, C.frame)
    ensure_clip_collection(qdrant, C.clip)
    frames, clips = [], []
    for i, (dt, sid) in enumerate(cam_segments.items()):
        frames.append(frame_point(_payload(sid, T + dt, camera_id=cam), _vector(FRAME_VECTOR_SIZE, 0.1 * i)))
        clips.append(clip_point(_payload(sid, T + dt, camera_id=cam, model="iv2", revision="r2"),
                                _vector(CLIP_VECTOR_SIZE, 0.1 * i)))
    # The other camera, at the same moment, most similar of all: must never appear.
    frames.append(frame_point(_payload(other_segment, T, camera_id=other), _vector(FRAME_VECTOR_SIZE, 0)))
    # A frame of another model inside the window: must never appear.
    stale = 9_000_000 + cam
    frames.append(frame_point(_payload(stale, T + 1, camera_id=cam, revision="old"),
                              _vector(FRAME_VECTOR_SIZE, 0)))
    for i, (t, sid) in enumerate(video_segments.items()):
        frames.append(frame_point(_payload(sid, t, video_id=video, uploaded_at=uploaded_at),
                                  _vector(FRAME_VECTOR_SIZE, 0.2 * i)))
        clips.append(clip_point(_payload(sid, t, video_id=video, uploaded_at=uploaded_at, model="iv2", revision="r2"),
                                _vector(CLIP_VECTOR_SIZE, 0.2 * i)))
    qdrant.upsert(C.frame, points=frames)
    qdrant.upsert(C.clip, points=clips)

    yield {"qdrant": qdrant, "camera": cam, "other": other, "replay": replay, "video": video,
           "cam_segments": cam_segments, "other_segment": other_segment, "video_segments": video_segments,
           "stale": stale, "on_camera": on_camera, "on_replay": on_replay}

    with engine.begin() as conn:
        conn.execute(text("DELETE FROM alerts WHERE id IN (:a, :b)"), {"a": on_camera, "b": on_replay})
        conn.execute(text("DELETE FROM segments WHERE camera_id IN (:a, :b) OR video_id = :v"),
                     {"a": cam, "b": other, "v": video})
        conn.execute(text("DELETE FROM videos WHERE id = :v"), {"v": video})
        conn.execute(text("DELETE FROM cameras WHERE id IN (:a, :b, :c)"), {"a": cam, "b": other, "c": replay})


def _stage(stored) -> tuple[EvidenceStage, FakeEncoder]:
    encoder = FakeEncoder()
    return EvidenceStage(stored["qdrant"], encoder, C, TZ), encoder


def test_only_the_alerts_footage_within_thirty_seconds_and_of_the_pinned_model(stored):
    stage, encoder = _stage(stored)

    gathered = stage.gather(engine, Job(report_id=1, alert_id=stored["on_camera"]))

    seg = stored["cam_segments"]
    kept = {e.segment_id for e in gathered.evidence}
    assert kept == {seg[dt] for dt in (-25, -3, 0, 0.4, 12, 29)}
    assert not kept & {seg[-40], seg[31], stored["other_segment"], stored["stale"]}
    assert all(e.camera_id == stored["camera"] and e.video_id is None for e in gathered.evidence)
    assert encoder.query == "surveillance footage of a crime"
    times = [e.timestamp_s for e in gathered.evidence]
    assert times == sorted(times)
    assert [e.bin for e in gathered.evidence] == sorted(e.bin for e in gathered.evidence)
    ids = [e.cite_id for e in gathered.evidence]
    assert len(set(ids)) == len(ids) and all(i.startswith(f"C{stored['camera']}@") for i in ids)
    info = gathered.info
    assert (info["q_text"], info["R_s"], info["N"], info["bin_s"], info["weights"]) == (
        "surveillance footage of a crime", 30.0, 12, 2.0, [0.5, 0.3, 0.2])
    assert info["found"] == {FRAME_QUERY: 6, CLIP_QUERY: 6, CLIP_SELF: 6} and info["alert_clip_vector"] is True


def test_a_replay_alert_finds_its_evidence_in_the_clip_its_frame_belongs_to(stored):
    """D-70: the alert is on the replay camera, its frame is the stored video's."""
    stage, encoder = _stage(stored)

    gathered = stage.gather(engine, Job(report_id=1, alert_id=stored["on_replay"]))

    vid = stored["video_segments"]
    assert {e.segment_id for e in gathered.evidence} == {vid[10.0], vid[34.5], vid[50.0]}  # not 64.6
    assert [e.cite_id for e in gathered.evidence] == [f"V{stored['video']}@0:{t}" for t in ("10.0", "34.5", "50.0")]
    assert encoder.query == "traffic footage of a crash"  # the replay camera's setting
    assert gathered.info["footage"] == f"video:{stored['video']}"


def test_no_vectors_in_the_window_is_a_clear_failure(stored):
    stage, _ = _stage(stored)
    stored["qdrant"].delete_collection(C.frame)
    stored["qdrant"].delete_collection(C.clip)
    ensure_frame_collection(stored["qdrant"], C.frame)
    ensure_clip_collection(stored["qdrant"], C.clip)

    with pytest.raises(EvidenceError, match="no stored frame of this footage has vectors within 30 s"):
        stage.gather(engine, Job(report_id=1, alert_id=stored["on_camera"]))


def test_an_alert_whose_frame_is_gone_cannot_be_placed(stored):
    with engine.begin() as conn:
        conn.execute(text("UPDATE alerts SET segment_id = NULL WHERE id = :a"), {"a": stored["on_camera"]})
    stage, _ = _stage(stored)

    with pytest.raises(EvidenceError, match="frame is no longer stored"):
        stage.gather(engine, Job(report_id=1, alert_id=stored["on_camera"]))
