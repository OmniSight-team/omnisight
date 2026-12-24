"""The evidence of a report: Algorithm 6 lines 1-10 (OMNI-1303, D-74; Phase A Appendix B.6).

    1   Q_text from the alert (D-74's deviation: no verification trace, slice 12 is skipped)
    2   its SigLIP 2 and InternVideo2 text vectors (ai_workers, the models search uses)
    3   the window: the alert's footage, captured within R = 30 s of the alert's frame
    4   three searches in it: frame_vectors by the SigLIP 2 text (K1 = 50), clip_vectors by the
        InternVideo2 text (K2 = 50), clip_vectors by the alert frame's own clip vector e_c* (K2 = 50)
    5-7 score = 0.5·sim + 0.3·temporal + 0.2·spatial, sim min-max scaled within each search's list;
        an item found more than once keeps its best score; the best N = 12
    8   2 s bins, floor(timestamp / 2 s)
    9   items from cameras whose views overlap the alert's (overlap > 0)
    10  a citation id per item: `C3@14:05:02` on a camera, `V12@0:34.5` on a video

The window and the footage are those of the alert's **frame** (its segment), not of the alert's
camera: a replay alert (D-70) is on the replay camera but points at a frame of the stored clip,
and the clip is where the evidence is. The window is filtered on `captured_at`, the absolute time
every point carries (a camera frame's own time; a video frame's upload time plus its offset), so
one filter serves both; `timestamp_s` is used for closeness and for the bins, within the footage.

**Across cameras (OMNI-1405, D-75).** When the incident's footage is a member of a site, the report is a site
report: the three searches cover every member, each within R of the incident on the **site's clock** (a member's
`timestamp_s` plus its offset; a camera's `timestamp_s` is already wall-clock time), one clause per member in one
search; `temporal` and the bins use the site clock; `spatial` is 1 on the incident's own footage and the hand-set
overlap on another member (line 6); line 9 drops the members whose overlap with it is 0. An incident is a confirmed
alert, or a **manual incident** (a site, the member it is seen from, a time and an optional description) for
footage that has no alert; its frame is the member's stored frame nearest that time. A report on footage in no site
is exactly D-74's.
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
# D-74: 12. OMNI-1408 step 2 tried 16 with more frames near the moment and did worse; back to 12 (D-75, 25 Dec).
TOP_N = 12
BIN_S = 2.0
# Deviation (D-74, amended 18 Dec, Ahmad): at most this many of the top N per 2 s bin. Algorithm 6 takes the top N
# as they come; on held-out video they bunched into one bin (alert 67: 12 frames within 1.3 s, K-49).
PER_BIN = 2
# OMNI-1408 step 2: a bin that reaches within NEAR_S of the incident keeps up to PER_BIN_NEAR, so the moment itself is
# seen in more frames close together. Tried with 4 and did worse; off (None) since (D-75, amended 25 Dec).
NEAR_S = 3.0
PER_BIN_NEAR: int | None = None
# Deviation (D-75, amended 24 Dec, Ahmad): on a site, at most this many of the top N from one camera. Every WTS view
# keeps about a frame a second, so the incident's own camera (spatial 1) filled both places of every bin and the
# other cameras never got in (report 17: 12 of 12 from one camera).
PER_CAMERA = TOP_N // 2

FRAME_QUERY = "frame_text"  # frame_vectors by SigLIP 2's text vector
CLIP_QUERY = "clip_text"  # clip_vectors by InternVideo2's text vector
CLIP_SELF = "clip_alert"  # clip_vectors by the alert frame's own clip vector (e_c*)

PAYLOAD = ["segment_id", "camera_id", "video_id", "timestamp_s", "frame_path", "thumb_path"]


class EvidenceError(RuntimeError):
    """The evidence cannot be gathered; the report fails with this message."""


def footage_key(camera_id: int | None, video_id: int | None) -> str:
    """The `footage` payload key of a video or a camera (D-44)."""
    return f"video:{video_id}" if video_id is not None else f"camera:{camera_id}"


@dataclass(frozen=True)
class Member:
    """One camera or video of a site, as the evidence needs it (D-75)."""

    position: int
    footage: str
    name: str
    offset_s: float
    overlap: float  # with the incident's own footage: 1 on itself, the hand-set value, 0 when none is set

    @property
    def label(self) -> str:
        """What the prompt and the timeline call it: "camera 2"."""
        return f"camera {self.position}"


@dataclass(frozen=True)
class SiteView:
    id: int
    name: str
    members: tuple[Member, ...]
    domain: str | None = None

    def member(self, footage: str) -> Member | None:
        return next((m for m in self.members if m.footage == footage), None)


@dataclass(frozen=True)
class Incident:
    """The incident, placed: its frame's footage and time (Algorithm 6's input i = (t, camera_id, ...)); an alert,
    or a manual incident (`alert_id` None, `description` the operator's, if any). `site` when the footage is a site
    member (OMNI-1405)."""

    alert_id: int | None
    event_type: str
    domain: str | None
    segment_id: int
    camera_id: int | None
    video_id: int | None
    timestamp_s: float
    captured: datetime
    site: SiteView | None = None
    description: str | None = None

    @property
    def footage(self) -> str:
        """The `footage` payload key of the frame's video or camera (D-44)."""
        return footage_key(self.camera_id, self.video_id)

    def offset(self, footage: str) -> float:
        member = self.site.member(footage) if self.site else None
        return member.offset_s if member else 0.0

    def site_time(self, timestamp_s: float, footage: str) -> float:
        """A frame's time on the site's clock: its own `timestamp_s` plus its member's offset (0 with no site)."""
        return timestamp_s + self.offset(footage)

    @property
    def t_site(self) -> float:
        return self.site_time(self.timestamp_s, self.footage)

    def spatial(self, footage: str) -> float:
        """Line 6: 1 on the incident's own footage; on another member of its site the hand-set overlap; else 0."""
        if footage == self.footage:
            return 1.0
        member = self.site.member(footage) if self.site else None
        return member.overlap if member else 0.0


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
    site = load_site(engine, footage_key(row["camera_id"], row["video_id"]))
    # An uploaded video has no camera and, outside the datasets, no setting: its site's, if it is in one (OMNI-1405).
    domain = row["domain"] or (site.domain if site else None)
    return Incident(
        alert_id=row["alert_id"], event_type=row["event_type"], domain=domain, segment_id=row["segment_id"],
        camera_id=row["camera_id"], video_id=row["video_id"], timestamp_s=row["timestamp_s"], captured=moment,
        site=site,
    )


SITE = text("""
    SELECT s.id AS site_id, s.name AS site_name, s.domain::text AS site_domain, m.id AS member_id, m.position, m.camera_id, m.video_id, m.offset_s,
           COALESCE(c.name, v.filename) AS name, own.id AS own_id
    FROM site_members own
    JOIN sites s ON s.id = own.site_id
    JOIN site_members m ON m.site_id = s.id
    LEFT JOIN cameras c ON c.id = m.camera_id
    LEFT JOIN videos v ON v.id = m.video_id
    WHERE (CAST(:video_id AS integer) IS NOT NULL AND own.video_id = :video_id)
       OR (CAST(:video_id AS integer) IS NULL AND own.camera_id = :camera_id)
    ORDER BY m.position
""")
OVERLAPS = text("""
    SELECT CASE WHEN member_a_id = :own THEN member_b_id ELSE member_a_id END AS other, overlap
    FROM site_overlaps WHERE member_a_id = :own OR member_b_id = :own
""")


def load_site(engine: Engine, footage: str) -> SiteView | None:
    """The site the footage is a member of, with each member's overlap with it (D-75); None if it is in none."""
    kind, _, number = footage.partition(":")
    ids = {"video_id": int(number) if kind == "video" else None, "camera_id": int(number) if kind == "camera" else None}
    with engine.connect() as conn:
        rows = conn.execute(SITE, ids).mappings().all()
        if not rows:
            return None
        own = rows[0]["own_id"]
        overlap = {r.other: r.overlap for r in conn.execute(OVERLAPS, {"own": own})}
    members = tuple(
        Member(position=r["position"], footage=footage_key(r["camera_id"], r["video_id"]), name=r["name"],
               offset_s=r["offset_s"], overlap=1.0 if r["member_id"] == own else overlap.get(r["member_id"], 0.0))
        for r in rows
    )
    return SiteView(id=rows[0]["site_id"], name=rows[0]["site_name"], members=members, domain=rows[0]["site_domain"])


MANUAL = text("SELECT incident FROM reports WHERE id = :id")
NEAREST = text("""
    SELECT s.id AS segment_id, s.timestamp_s, s.source_type, v.created_at AS uploaded_at
    FROM segments s LEFT JOIN videos v ON v.id = s.video_id
    WHERE s.admitted AND ((CAST(:video_id AS integer) IS NOT NULL AND s.video_id = :video_id)
                          OR (CAST(:video_id AS integer) IS NULL AND s.camera_id = :camera_id AND s.video_id IS NULL))
      AND s.timestamp_s BETWEEN :t - :r AND :t + :r
    ORDER BY abs(s.timestamp_s - :t), s.id
    LIMIT 1
""")
MANUAL_EVENT = "Manual incident"


def load_manual(engine: Engine, report_id: int, r_s: float = R_S) -> Incident:
    """A manual incident (OMNI-1405): the report's stored incident, placed on the member's stored frame nearest its
    time (within R), which stands in for an alert's frame (its clip vector is line 4's e_c*)."""
    with engine.connect() as conn:
        manual = conn.execute(MANUAL, {"id": report_id}).scalar()
        if not manual:
            raise EvidenceError("the report has neither an alert nor a manual incident")
        camera_id, video_id = manual.get("camera_id"), manual.get("video_id")
        if video_id is not None:
            t = float(manual["at_s"])
        else:
            t = datetime.fromisoformat(manual["at"]).timestamp()
        row = conn.execute(NEAREST, {"video_id": video_id, "camera_id": camera_id, "t": t, "r": r_s}).mappings().first()
    site = load_site(engine, footage_key(camera_id, video_id))
    if site is None or site.id != manual["site_id"]:
        raise EvidenceError("the incident's footage is no longer a member of its site")
    if row is None:
        raise EvidenceError(f"no stored frame of {manual.get('footage_name') or 'the footage'} within {r_s:g} s of "
                            "the incident")
    moment = datetime.fromisoformat(captured_at(SegmentSourceType(row["source_type"]), row["timestamp_s"],
                                                row["uploaded_at"]))
    return Incident(
        alert_id=None, event_type=MANUAL_EVENT, domain=site.domain, segment_id=row["segment_id"], camera_id=camera_id,
        video_id=video_id, timestamp_s=row["timestamp_s"], captured=moment, site=site,
        description=(manual.get("description") or "").strip() or None,
    )


def incident_of(engine: Engine, job: Job) -> Incident:
    """The job's incident: its alert's, or its manual incident's."""
    return load_incident(engine, job.alert_id) if job.alert_id is not None else load_manual(engine, job.report_id)


def incident_query(incident: Incident) -> str:
    """Q_text of an incident: an alert's from its type (below); a manual incident's is its description, else the
    fixed template from the site's domain, "traffic footage of an incident" (D-75)."""
    if incident.alert_id is None:
        if incident.description:
            return incident.description
        return f"{incident.domain} footage of an incident" if incident.domain else "footage of an incident"
    return query_text(incident.event_type, incident.domain)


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
    """Line 3: the incident's footage, captured within `r_s` of its frame, vectors of the pinned model only. On a
    site (D-75): every member, each within `r_s` of the incident on the site's clock, one clause per member."""
    if incident.site is not None:
        t = incident.t_site
        return models.Filter(
            must=[
                models.FieldCondition(key="model", match=models.MatchValue(value=model)),
                models.FieldCondition(key="model_revision", match=models.MatchValue(value=model_revision)),
            ],
            should=[
                models.Filter(must=[
                    models.FieldCondition(key="footage", match=models.MatchValue(value=m.footage)),
                    models.FieldCondition(key="timestamp_s", range=models.Range(
                        gte=t - r_s - m.offset_s, lte=t + r_s - m.offset_s)),
                ])
                for m in incident.site.members
            ],
        )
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
           bin_s: float = BIN_S, per_camera: int | None = PER_CAMERA, per_bin_near: int | None = PER_BIN_NEAR,
           near_s: float = NEAR_S) -> list[Scored]:
    """Lines 5-7: each item's score; an item (a segment) found by several searches keeps its best; the best
    `top_n`, best first (ties: closer in time, then the earlier frame). D-74's deviation: going down that order,
    an item whose 2 s bin already has `per_bin` items is passed over, so the N spread over the window. D-75's: on
    a site, an item whose camera already has `per_camera` items is passed over too, so the N spread over the
    cameras; off a site there is one camera and no such limit. `per_bin` and `per_camera` None is Algorithm 6 as
    written. OMNI-1408: a bin reaching within `near_s` of the incident takes `per_bin_near` instead of `per_bin`."""
    w_sim, w_time, w_cam = weights
    best: dict[int, Scored] = {}
    for hits in lists.values():
        for hit, sim in zip(hits, scaled(hits), strict=True):
            temporal = max(0.0, 1.0 - abs(incident.site_time(hit.timestamp_s, hit.footage) - incident.t_site) / r_s)
            spatial = incident.spatial(hit.footage)
            item = Scored(hit, w_sim * sim + w_time * temporal + w_cam * spatial, sim, temporal, spatial)
            if hit.segment_id not in best or item.score > best[hit.segment_id].score:
                best[hit.segment_id] = item
    ordered = sorted(best.values(),
                     key=lambda s: (-s.score, -s.temporal, incident.site_time(s.hit.timestamp_s, s.hit.footage)))
    cap = per_camera if incident.site is not None else None
    if per_bin is None and cap is None:
        return ordered[:top_n]
    kept: list[Scored] = []
    in_bin: dict[int, int] = {}
    on_camera: dict[str, int] = {}

    def limit(b: int) -> int | None:
        near = per_bin_near is not None and b * bin_s < incident.t_site + near_s and (b + 1) * bin_s > incident.t_site - near_s
        return per_bin_near if near else per_bin

    for item in ordered:
        b = time_bin(incident.site_time(item.hit.timestamp_s, item.hit.footage), bin_s)
        if per_bin is not None and in_bin.get(b, 0) >= limit(b):
            continue
        if cap is not None and on_camera.get(item.hit.footage, 0) >= cap:
            continue
        kept.append(item)
        in_bin[b] = in_bin.get(b, 0) + 1
        on_camera[item.hit.footage] = on_camera.get(item.hit.footage, 0) + 1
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
    """Lines 8-10: the kept items in time order (the site's clock), each with its bin and a citation id. Line 9
    keeps items of cameras whose views overlap the incident's (`spatial` > 0): on one camera, every item. Two
    frames that format to the same id (a camera's frames within one second) get `-2`, `-3`... in time order, so
    every id is unique within the report. A citation id keeps the footage's own time (D-75)."""
    ranks = {s.hit.segment_id: rank for rank, s in enumerate(kept, start=1)}
    in_view = [s for s in kept if s.spatial > 0]
    evidence: list[Evidence] = []
    seen: dict[str, int] = {}

    def when(s: Scored) -> float:
        return incident.site_time(s.hit.timestamp_s, s.hit.footage)

    for s in sorted(in_view, key=lambda s: (when(s), s.hit.segment_id)):
        base = cite_id(s.hit, tz)
        seen[base] = seen.get(base, 0) + 1
        cid = base if seen[base] == 1 else f"{base}-{seen[base]}"
        evidence.append(Evidence(
            cite_id=cid, segment_id=s.hit.segment_id, camera_id=s.hit.camera_id, video_id=s.hit.video_id,
            timestamp_s=s.hit.timestamp_s, rank=ranks[s.hit.segment_id], bin=time_bin(when(s), bin_s),
            frame_path=s.hit.frame_path, thumb_path=s.hit.thumb_path, score=round(s.score, 4), site_t=when(s),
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
        incident = incident_of(engine, job)
        q_text = incident_query(incident)
        alert_vector = alert_clip_vector(self.qdrant, self.c, incident.segment_id)
        lists = retrieve(self.qdrant, self.c, incident, self.encoder.frame_text(q_text),
                         self.encoder.clip_text(q_text), alert_vector)
        kept = rerank(lists, incident)
        evidence = binned_evidence(kept, incident, self.tz)
        if not evidence:
            raise EvidenceError("no stored frame of this footage has vectors within 30 s of the alert")
        site = {}
        if incident.site is not None:
            cited = {footage_key(e.camera_id, e.video_id) for e in evidence}
            site = {"site": {
                "id": incident.site.id, "name": incident.site.name, "t_site": incident.t_site,
                "members": [{"position": m.position, "footage": m.footage, "name": m.name, "offset_s": m.offset_s,
                             "overlap": m.overlap, "kept": sum(footage_key(e.camera_id, e.video_id) == m.footage
                                                                for e in evidence)}
                            for m in incident.site.members],
                "found": len({h.segment_id for hits in lists.values() for h in hits}),
                "dropped_by_fov": len(kept) - len(evidence),
                "cameras_cited": len(cited),
            }}
        if incident.alert_id is None:
            site["manual"] = {"description": incident.description, "anchor_segment_id": incident.segment_id}
        return Gathered(evidence=evidence, info={
            "q_text": q_text, "R_s": R_S, "K1": K1, "K2": K2, "weights": list(WEIGHTS), "N": TOP_N, "bin_s": BIN_S,
            "per_bin": PER_BIN, "per_bin_near": PER_BIN_NEAR, "near_s": NEAR_S, "per_camera": PER_CAMERA if incident.site is not None else None,
            "footage": incident.footage, "alert_timestamp_s": incident.timestamp_s,
            "found": {name: len(hits) for name, hits in lists.items()},
            "alert_clip_vector": alert_vector is not None,
            "bins": sorted({e.bin for e in evidence}),
            **site,
        })
