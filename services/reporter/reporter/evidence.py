"""The evidence of a report: Algorithm 6 lines 1-10 (OMNI-1303, D-74; Phase A Appendix B.6).

    1   Q_text from the alert (D-74's deviation: no verification trace, slice 12 is skipped)
    2   its SigLIP 2 and InternVideo2 text vectors (ai_workers, the models search uses)
    3   the window: the alert's footage, captured within R = 30 s of the alert's frame
    4   three searches in it: frame_vectors by the SigLIP 2 text (K1 = 50), clip_vectors by the
        InternVideo2 text (K2 = 50), clip_vectors by the alert frame's own clip vector e_c* (K2 = 50)
    5-7 score = 0.5·sim + 0.3·temporal + 0.2·spatial, sim min-max scaled within each search's list;
        an item found more than once keeps its best score; the best N = 12
    8   2 s bins, floor(timestamp / 2 s)
    9   items from cameras whose views overlap the alert's: one camera this week, so every item
    10  a citation id per item: `C3@14:05:02` on a camera, `V12@0:34.5` on a video

The window and the footage are those of the alert's **frame** (its segment), not of the alert's
camera: a replay alert (D-70) is on the replay camera but points at a frame of the stored clip,
and the clip is where the evidence is. The window is filtered on `captured_at`, the absolute time
every point carries (a camera frame's own time; a video frame's upload time plus its offset), so
one filter serves both; `timestamp_s` is used for closeness and for the bins, within the footage.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx
from omnisight_common.frame_vectors import captured_at
from omnisight_common.segment_source_type import SegmentSourceType
from qdrant_client import QdrantClient, models
from sqlalchemy import Engine, text

from reporter.worker import Evidence, Gathered, Job

# D-74's choices, written before the code (OMNI-1300).
R_S = 30.0
K1 = 50
K2 = 50
WEIGHTS = (0.5, 0.3, 0.2)  # similarity, closeness in time, camera
TOP_N = 12
BIN_S = 2.0
# Deviation (D-74, amended 18 Dec, Ahmad): at most this many of the top N per 2 s bin. Algorithm 6 takes the top N
# as they come; on held-out video they bunched into one bin (alert 67: 12 frames within 1.3 s, K-45).
PER_BIN = 2

FRAME_QUERY = "frame_text"  # frame_vectors by SigLIP 2's text vector
CLIP_QUERY = "clip_text"  # clip_vectors by InternVideo2's text vector
CLIP_SELF = "clip_alert"  # clip_vectors by the alert frame's own clip vector (e_c*)

PAYLOAD = ["segment_id", "camera_id", "video_id", "timestamp_s", "frame_path", "thumb_path"]


class EvidenceError(RuntimeError):
    """The evidence cannot be gathered; the report fails with this message."""


@dataclass(frozen=True)
class Incident:
    """The alert, placed: its frame's footage and time (Algorithm 6's input i = (t, camera_id, ...))."""

    alert_id: int
    event_type: str
    domain: str | None
    segment_id: int
    camera_id: int | None
    video_id: int | None
    timestamp_s: float
    captured: datetime

    @property
    def footage(self) -> str:
        """The `footage` payload key of the frame's video or camera (D-44)."""
        return f"video:{self.video_id}" if self.video_id is not None else f"camera:{self.camera_id}"


@dataclass(frozen=True)
class Hit:
    """One point a search returned, with its raw similarity."""

    query: str
    segment_id: int
    camera_id: int | None
    video_id: int | None
    timestamp_s: float
    frame_path: str | None
    thumb_path: str | None
    similarity: float

    @property
    def footage(self) -> str:
        return f"video:{self.video_id}" if self.video_id is not None else f"camera:{self.camera_id}"


@dataclass(frozen=True)
class Scored:
    hit: Hit
    score: float
    sim: float  # scaled within its list
    temporal: float
    spatial: float


class TextEncoder(Protocol):
    def frame_text(self, query: str) -> list[float]: ...

    def clip_text(self, query: str) -> list[float]: ...


# ---------------------------------------------------------------------------- line 1: the query


INCIDENT = text("""
    SELECT a.id AS alert_id, a.event_type, s.id AS segment_id, s.camera_id, s.video_id, s.timestamp_s,
           s.source_type, v.created_at AS uploaded_at,
           COALESCE(ac.domain::text, sc.domain::text, vc.domain::text,
                    (SELECT m.domain::text FROM dataset_manifest m WHERE m.video_id = s.video_id LIMIT 1)) AS domain
    FROM alerts a
    LEFT JOIN segments s ON s.id = a.segment_id
    LEFT JOIN cameras ac ON ac.id = a.camera_id
    LEFT JOIN cameras sc ON sc.id = s.camera_id
    LEFT JOIN videos v ON v.id = s.video_id
    LEFT JOIN cameras vc ON vc.id = v.camera_id
    WHERE a.id = :alert_id
""")


def load_incident(engine: Engine, alert_id: int) -> Incident:
    """The alert and its frame. The setting is the alert's camera's (a replay camera is surveillance or
    traffic as set), else the frame's camera's, else its video's camera's, else the dataset the video came from."""
    with engine.connect() as conn:
        row = conn.execute(INCIDENT, {"alert_id": alert_id}).mappings().first()
    if row is None:
        raise EvidenceError("the alert no longer exists")
    if row["segment_id"] is None:
        raise EvidenceError("the alert's frame is no longer stored, so the incident cannot be placed in time")
    source = SegmentSourceType(row["source_type"])
    moment = datetime.fromisoformat(captured_at(source, row["timestamp_s"], row["uploaded_at"]))
    return Incident(
        alert_id=row["alert_id"], event_type=row["event_type"], domain=row["domain"], segment_id=row["segment_id"],
        camera_id=row["camera_id"], video_id=row["video_id"], timestamp_s=row["timestamp_s"], captured=moment,
    )


def query_text(event_type: str, domain: str | None) -> str:
    """Q_text (D-74's deviation, a fixed template, no model): "Event coming: crime" on surveillance footage
    is "surveillance footage of a crime"; a rule alert's event type is used as it is, in lower case."""
    event = event_type.strip()
    prefix = "event coming:"
    if event.lower().startswith(prefix):
        what = event[len(prefix):].strip().lower()
        return f"{domain} footage of a {what}" if domain else f"footage of a {what}"
    return event.lower()


# ---------------------------------------------------------------------------- lines 3-4: retrieval


def window_filter(incident: Incident, model: str, model_revision: str, r_s: float = R_S) -> models.Filter:
    """Line 3: the incident's footage, captured within `r_s` of its frame, vectors of the pinned model only."""
    return models.Filter(must=[
        models.FieldCondition(key="model", match=models.MatchValue(value=model)),
        models.FieldCondition(key="model_revision", match=models.MatchValue(value=model_revision)),
        models.FieldCondition(key="footage", match=models.MatchValue(value=incident.footage)),
        models.FieldCondition(key="captured_at", range=models.DatetimeRange(
            gte=incident.captured - timedelta(seconds=r_s), lte=incident.captured + timedelta(seconds=r_s))),
    ])


def _hits(query: str, points: Iterable[models.ScoredPoint]) -> list[Hit]:
    return [
        Hit(query=query, segment_id=int(p.payload["segment_id"]), camera_id=p.payload.get("camera_id"),
            video_id=p.payload.get("video_id"), timestamp_s=float(p.payload["timestamp_s"]),
            frame_path=p.payload.get("frame_path"), thumb_path=p.payload.get("thumb_path"), similarity=float(p.score))
        for p in points
    ]


@dataclass
class Collections:
    frame: str
    clip: str
    frame_model: str
    frame_revision: str
    clip_model: str
    clip_revision: str


def alert_clip_vector(qdrant: QdrantClient, c: Collections, segment_id: int) -> list[float] | None:
    """e_c*: the alert frame's own clip vector, if it has one of the pinned model."""
    points = qdrant.retrieve(collection_name=c.clip, ids=[segment_id], with_vectors=True,
                             with_payload=["model", "model_revision"])
    if not points:
        return None
    point = points[0]
    if (point.payload or {}).get("model") != c.clip_model or point.payload.get("model_revision") != c.clip_revision:
        return None
    return list(point.vector)


def retrieve(qdrant: QdrantClient, c: Collections, incident: Incident, frame_vector: list[float],
             clip_vector: list[float], alert_vector: list[float] | None) -> dict[str, list[Hit]]:
    """Line 4: the three searches, each inside the window."""
    frame_filter = window_filter(incident, c.frame_model, c.frame_revision)
    clip_filter = window_filter(incident, c.clip_model, c.clip_revision)

    def search(collection: str, vector: list[float], query_filter: models.Filter, k: int) -> list[models.ScoredPoint]:
        return qdrant.query_points(collection_name=collection, query=vector, query_filter=query_filter, limit=k,
                                   with_payload=PAYLOAD).points

    lists = {
        FRAME_QUERY: _hits(FRAME_QUERY, search(c.frame, frame_vector, frame_filter, K1)),
        CLIP_QUERY: _hits(CLIP_QUERY, search(c.clip, clip_vector, clip_filter, K2)),
    }
    if alert_vector is not None:
        lists[CLIP_SELF] = _hits(CLIP_SELF, search(c.clip, alert_vector, clip_filter, K2))
    return lists


# ---------------------------------------------------------------------------- lines 5-7: re-rank


def scaled(hits: list[Hit]) -> list[float]:
    """Min-max within one search's list (D-74): the three searches' cosines are on different scales. A list
    whose similarities are all equal (or of one item) scales to 1."""
    if not hits:
        return []
    low, high = min(h.similarity for h in hits), max(h.similarity for h in hits)
    if high == low:
        return [1.0] * len(hits)
    return [(h.similarity - low) / (high - low) for h in hits]


def rerank(lists: dict[str, list[Hit]], incident: Incident, *, r_s: float = R_S,
           weights: tuple[float, float, float] = WEIGHTS, top_n: int = TOP_N, per_bin: int | None = PER_BIN,
           bin_s: float = BIN_S) -> list[Scored]:
    """Lines 5-7: each item's score; an item (a segment) found by several searches keeps its best; the best
    `top_n`, best first (ties: closer in time, then the earlier frame). D-74's deviation: going down that order,
    an item whose 2 s bin already has `per_bin` items is passed over, so the N spread over the window; `per_bin`
    None is Algorithm 6 as written."""
    w_sim, w_time, w_cam = weights
    best: dict[int, Scored] = {}
    for hits in lists.values():
        for hit, sim in zip(hits, scaled(hits), strict=True):
            temporal = max(0.0, 1.0 - abs(hit.timestamp_s - incident.timestamp_s) / r_s)
            spatial = 1.0 if hit.footage == incident.footage else 0.0
            item = Scored(hit, w_sim * sim + w_time * temporal + w_cam * spatial, sim, temporal, spatial)
            if hit.segment_id not in best or item.score > best[hit.segment_id].score:
                best[hit.segment_id] = item
    ordered = sorted(best.values(), key=lambda s: (-s.score, -s.temporal, s.hit.timestamp_s))
    if per_bin is None:
        return ordered[:top_n]
    kept: list[Scored] = []
    in_bin: dict[int, int] = {}
    for item in ordered:
        b = time_bin(item.hit.timestamp_s, bin_s)
        if in_bin.get(b, 0) < per_bin:
            kept.append(item)
            in_bin[b] = in_bin.get(b, 0) + 1
            if len(kept) == top_n:
                break
    return kept


# ---------------------------------------------------------------------------- lines 8-10: bins, citations


def time_bin(timestamp_s: float, bin_s: float = BIN_S) -> int:
    """Line 8: floor(timestamp / 2 s)."""
    return math.floor(timestamp_s / bin_s)


def cite_id(hit: Hit, tz: ZoneInfo) -> str:
    """Line 10's `format(camera_id, timestamp)` (D-74): a camera frame by its wall-clock time to the second in
    the cameras' time zone, a video frame by its minutes:seconds into the video to the tenth."""
    if hit.video_id is not None:
        tenths = round(hit.timestamp_s * 10)
        hours, rest = divmod(tenths, 36_000)
        minutes, rest = divmod(rest, 600)
        seconds = f"{rest // 10:02d}.{rest % 10}"
        clock = f"{hours}:{minutes:02d}:{seconds}" if hours else f"{minutes}:{seconds}"
        return f"V{hit.video_id}@{clock}"
    moment = datetime.fromtimestamp(hit.timestamp_s, UTC).astimezone(tz)
    return f"C{hit.camera_id}@{moment:%H:%M:%S}"


def binned_evidence(kept: list[Scored], incident: Incident, tz: ZoneInfo, bin_s: float = BIN_S) -> list[Evidence]:
    """Lines 8-10: the kept items in time order, each with its bin and a citation id. Line 9 keeps items of
    cameras whose views overlap the alert's; on one camera that is every item (`spatial` = 1). Two frames
    that format to the same id (a camera's frames within one second) get `-2`, `-3`... in time order, so
    every id is unique within the report."""
    ranks = {s.hit.segment_id: rank for rank, s in enumerate(kept, start=1)}
    in_view = [s for s in kept if s.spatial > 0]
    evidence: list[Evidence] = []
    seen: dict[str, int] = {}
    for s in sorted(in_view, key=lambda s: (s.hit.timestamp_s, s.hit.segment_id)):
        base = cite_id(s.hit, tz)
        seen[base] = seen.get(base, 0) + 1
        cid = base if seen[base] == 1 else f"{base}-{seen[base]}"
        evidence.append(Evidence(
            cite_id=cid, segment_id=s.hit.segment_id, camera_id=s.hit.camera_id, video_id=s.hit.video_id,
            timestamp_s=s.hit.timestamp_s, rank=ranks[s.hit.segment_id], bin=time_bin(s.hit.timestamp_s, bin_s),
            frame_path=s.hit.frame_path, thumb_path=s.hit.thumb_path, score=round(s.score, 4),
        ))
    return evidence


# ---------------------------------------------------------------------------- the stage


@dataclass
class AiWorkersEncoder:
    """The text side of the two encoders, from ai_workers (the routes search uses); a vector of another model
    than the pinned one is refused, as search refuses it (D-30, D-33)."""

    base_url: str
    timeout_s: float
    c: Collections

    def _vector(self, path: str, query: str, model: str, revision: str) -> list[float]:
        try:
            response = httpx.post(f"{self.base_url}{path}", json={"q": query}, timeout=self.timeout_s)
            response.raise_for_status()
            body = response.json()
        except httpx.HTTPError as exc:
            raise EvidenceError(f"the text encoder is not reachable ({type(exc).__name__})") from exc
        if (body["model"], body["model_revision"]) != (model, revision):
            raise EvidenceError(f"ai_workers encodes with {body['model']}@{body['model_revision']}, not {model}@{revision}")
        return body["vector"]

    def frame_text(self, query: str) -> list[float]:
        return self._vector("/encode/text", query, self.c.frame_model, self.c.frame_revision)

    def clip_text(self, query: str) -> list[float]:
        return self._vector("/encode/clip-text", query, self.c.clip_model, self.c.clip_revision)


@dataclass
class EvidenceStage:
    """The `gather` stage of the reporter (worker.Stages)."""

    qdrant: QdrantClient
    encoder: TextEncoder
    c: Collections
    tz: ZoneInfo
    info: dict = field(default_factory=dict)

    def gather(self, engine: Engine, job: Job) -> Gathered:
        incident = load_incident(engine, job.alert_id)
        q_text = query_text(incident.event_type, incident.domain)
        alert_vector = alert_clip_vector(self.qdrant, self.c, incident.segment_id)
        lists = retrieve(self.qdrant, self.c, incident, self.encoder.frame_text(q_text),
                         self.encoder.clip_text(q_text), alert_vector)
        kept = rerank(lists, incident)
        evidence = binned_evidence(kept, incident, self.tz)
        if not evidence:
            raise EvidenceError("no stored frame of this footage has vectors within 30 s of the alert")
        return Gathered(evidence=evidence, info={
            "q_text": q_text, "R_s": R_S, "K1": K1, "K2": K2, "weights": list(WEIGHTS), "N": TOP_N, "bin_s": BIN_S,
            "per_bin": PER_BIN,
            "footage": incident.footage, "alert_timestamp_s": incident.timestamp_s,
            "found": {name: len(hits) for name, hits in lists.items()},
            "alert_clip_vector": alert_vector is not None,
            "bins": sorted({e.bin for e in evidence}),
        })
