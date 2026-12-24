from datetime import datetime, time

from omnisight_common import (
    AdmissionReason,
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
from omnisight_common.datasets import AnnotationSource
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _enum_column(enum_cls: type, name: str):
    return Enum(enum_cls, name=name, values_callable=lambda cls: [member.value for member in cls])


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="role", values_callable=lambda enum_cls: [member.value for member in enum_cls]),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Camera(Base):
    __tablename__ = "cameras"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    rtsp_url: Mapped[str] = mapped_column(String, nullable=False)
    location: Mapped[str] = mapped_column(String, nullable=False)
    # "group" is a reserved word in SQL; the column and the attribute are both
    # named group_name to sidestep it rather than quoting a reserved word forever.
    group_name: Mapped[str] = mapped_column(String, nullable=False)
    domain: Mapped[Domain] = mapped_column(_enum_column(Domain, "domain"), nullable=False)
    status: Mapped[CameraStatus] = mapped_column(_enum_column(CameraStatus, "camera_status"), nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # OMNI-504: whether someone wants this camera captured. Set by a successful
    # start, cleared by stop, disable and delete. Not what the camera is doing
    # (that is `GET /cameras/live`, from evidence); what it should be doing, so a
    # restarted ingestion can be told to resume it (app/capture_resume.py).
    capture_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # The rule detector's settings (OMNI-908, D-52). The zone: a rectangle in fractions of
    # the frame, (0, 0) the top left; the whole frame by default.
    zone_left: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    zone_top: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    zone_right: Mapped[float] = mapped_column(Float, nullable=False, default=1.0, server_default="1")
    zone_bottom: Mapped[float] = mapped_column(Float, nullable=False, default=1.0, server_default="1")
    # N: seconds of motion in the zone, in a row, that raise "sustained motion in zone".
    sustained_motion_s: Mapped[float] = mapped_column(Float, nullable=False, default=10.0, server_default="10")
    # The camera's watched hours, local time (`RULES_TIMEZONE`): motion outside them raises
    # "activity outside hours". Both NULL: no hours set, that rule is off for the camera.
    # `active_from` after `active_until` is a span over midnight (22:00-06:00).
    active_from: Mapped[time | None] = mapped_column(Time)
    active_until: Mapped[time | None] = mapped_column(Time)

    __table_args__ = (
        CheckConstraint(
            "0 <= zone_left AND zone_left < zone_right AND zone_right <= 1 "
            "AND 0 <= zone_top AND zone_top < zone_bottom AND zone_bottom <= 1",
            name="ck_cameras_zone_inside_frame",
        ),
        CheckConstraint("sustained_motion_s > 0", name="ck_cameras_sustained_motion_positive"),
        CheckConstraint("(active_from IS NULL) = (active_until IS NULL)", name="ck_cameras_hours_both_or_neither"),
    )


class Video(Base):
    __tablename__ = "videos"

    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    path: Mapped[str] = mapped_column(String, nullable=False)
    camera_id: Mapped[int | None] = mapped_column(
        ForeignKey("cameras.id"), nullable=True, index=True
    )
    source: Mapped[VideoSource] = mapped_column(_enum_column(VideoSource, "video_source"), nullable=False)
    duration_s: Mapped[float | None] = mapped_column(Float)
    fps: Mapped[float | None] = mapped_column(Float)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[VideoStatus] = mapped_column(_enum_column(VideoStatus, "video_status"), nullable=False)
    # Why the video is `failed`. Set by extraction, which runs after the request
    # that started it has already returned, so there is nowhere else to say why.
    error: Mapped[str | None] = mapped_column(String)
    retention_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A browser-playable H.264 copy of `path`, beside it, never in its place
    # (OMNI-308) — extraction and gating always read `path`, the original.
    # NULL when the original is already H.264 and needs no copy, or when one
    # hasn't been attempted or produced yet.
    playback_path: Mapped[str | None] = mapped_column(String)
    # The Algorithm 1 parameters that produced the video's *current* segment
    # rows — set by extraction (from ingestion's settings) and updated by
    # re-gating (OMNI-306, from whatever the caller supplied). NULL until the
    # first successful extraction. This is what "records the parameters used,
    # so a result can be reproduced" means: one video, one set of numbers that
    # explains its current `admitted` flags, not a log of every run tried.
    gate_stride_s: Mapped[float | None] = mapped_column(Float)
    gate_grid_size: Mapped[int | None] = mapped_column(Integer)
    gate_cell_threshold: Mapped[float | None] = mapped_column(Float)
    gate_min_active_cells: Mapped[int | None] = mapped_column(Integer)
    # Names the extraction currently in progress (OMNI-311), set when it is
    # claimed. Every segment message carries the id of the run that produced
    # it, so the consumer can drop a message left over from a run that failed
    # or was replaced instead of writing an old run's frame into a newer run's
    # video. NULL until a video is first extracted.
    extraction_id: Mapped[str | None] = mapped_column(String)
    # OMNI-X05 (D-47): the SHA-256 of the file's bytes, hex, set at upload. What a vector
    # file made on Colab is named by, so a renamed copy still finds it. NULL for a video
    # stored before D-47 (`scripts/import_upload_vectors.py` fills it in).
    fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    # OMNI-X05: this extraction's vectors come from a Colab file, so the consumer queues no
    # CPU embed job for its frames. Set when an extraction starts, from whether the file is
    # there and was made with the pinned models and the gate's settings.
    colab_vectors: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class Segment(Base):
    """One analysed frame: where it came from, where its files are, and what
    the motion gate decided. Both a file extractor and a live worker write rows
    here, so nothing downstream can tell the two sources apart."""

    __tablename__ = "segments"
    __table_args__ = (
        # Slice 8 asks "what happened in this recording between t1 and t2".
        Index("ix_segments_video_id_timestamp_s", "video_id", "timestamp_s"),
        # Part B writes live frames against a camera and reads them by time.
        Index("ix_segments_camera_id_timestamp_s", "camera_id", "timestamp_s"),
        # One row per frame of a video (OMNI-311). A message is delivered at
        # least once — a consumer that dies between committing a row and
        # acknowledging it gets the same message again — so the database, not
        # the consumer's memory, is what stops that becoming a duplicate row.
        # Partial: a live frame has no video, and OMNI-312 decides what
        # identifies one of those.
        Index(
            "uq_segments_video_id_frame_index",
            "video_id",
            "frame_index",
            unique=True,
            postgresql_where=text("video_id IS NOT NULL"),
        ),
        # The same guarantee for a live frame (OMNI-312), which has no video and
        # so is not covered by the index above. What identifies one is the
        # camera and the moment it was captured: a redelivered message carries
        # the same timestamp, and two different frames never share one because
        # the worker takes one sample per interval.
        Index(
            "uq_segments_camera_id_timestamp_s",
            "camera_id",
            "timestamp_s",
            unique=True,
            postgresql_where=text("video_id IS NULL"),
        ),
        # A segment always came from somewhere: an uploaded file, a camera, or both.
        CheckConstraint("video_id IS NOT NULL OR camera_id IS NOT NULL", name="ck_segments_has_a_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # NULL for a live frame: it has a camera but no uploaded file. CASCADE means
    # deleting a video takes its rows with it; the frame and thumbnail files are
    # removed by delete_video, because a database cascade cannot touch the disk.
    video_id: Mapped[int | None] = mapped_column(
        ForeignKey("videos.id", ondelete="CASCADE"), nullable=True
    )
    # NULL for an upload. No ondelete: a camera that still has live frames must
    # be disabled, not deleted (see delete_camera).
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id"), nullable=True)
    frame_index: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp_s: Mapped[float] = mapped_column(Float, nullable=False)
    # NULL unless the frame was admitted (OMNI-303 rework): a row is written
    # for every gated frame, but a JPEG only for the ones actually worth
    # looking at — writing one per decoded frame of a 30 fps video is not
    # affordable at slice 6 scale.
    frame_path: Mapped[str | None] = mapped_column(String)
    thumb_path: Mapped[str | None] = mapped_column(String)
    # NULL means "not scored yet"; the gate stores a real score on every frame,
    # admitted or not, so a decision can always be inspected.
    motion_score: Mapped[float | None] = mapped_column(Float)
    admitted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    source_type: Mapped[SegmentSourceType] = mapped_column(
        _enum_column(SegmentSourceType, "segment_source_type"), nullable=False
    )
    # The causal clip window Algorithm 1 records on an admitted frame,
    # [clip_start_s, clip_end_s] = [t-2Δ, t] (OMNI-304, pseudocode lines 7-8).
    # NULL on a frame that was not admitted. The window names a span of the
    # *source* video; slice 8 cuts the actual clip bytes from it when needed,
    # rather than this ticket writing one file per admitted frame.
    clip_start_s: Mapped[float | None] = mapped_column(Float)
    clip_end_s: Mapped[float | None] = mapped_column(Float)
    # Why the frame was admitted (OMNI-305): "motion" or "heartbeat". NULL on
    # a frame that was not admitted — there is nothing to name a reason for.
    admission_reason: Mapped[AdmissionReason | None] = mapped_column(
        _enum_column(AdmissionReason, "admission_reason")
    )
    # The bytes of the frame and thumbnail JPEGs this frame wrote (OMNI-610); 0 when it
    # wrote none. Measured by ingestion, which wrote them, so storage is a sum, not a disk walk.
    file_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # Which of Algorithm 1's G x G cells moved (mean > τ), bit r*G + c, row 0 at the top,
    # and G (OMNI-908, D-52). Recorded by the gate, not used by it; the rule detector reads
    # it for its zone. NULL on a frame that was not scored, and on rows from before it.
    motion_cells: Mapped[int | None] = mapped_column(BigInteger)
    motion_grid: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SegmentHourly(Base):
    """Segment counts per hour and source (OMNI-610, D-28), so the dashboard never counts
    `segments`. Written only by the triggers on `segments` (migration 9b4e6d2a7c31), in the
    same transaction as the rows they count; never by application code. The hour is the
    rows' `created_at` truncated to the hour in UTC."""

    __tablename__ = "segment_hourly"

    hour: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    source_type: Mapped[SegmentSourceType] = mapped_column(
        _enum_column(SegmentSourceType, "segment_source_type"), primary_key=True
    )
    segments: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    admitted: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    file_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")


class CameraStats(Base):
    __tablename__ = "camera_stats"

    # One row per camera. Deleted with the camera: counters mean nothing without it.
    camera_id: Mapped[int] = mapped_column(
        ForeignKey("cameras.id", ondelete="CASCADE"), primary_key=True
    )
    # Frames decoded from the stream and offered to the pipeline, and of those the
    # ones dropped because it could not keep up (OMNI-314). Cumulative across every
    # capture session the camera has had.
    captured: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    dropped: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    # What the gate did with the frames it was shown (OMNI-501). A live camera
    # stores admitted frames only, so these are the only record of the discarded
    # ones. `captured = gated + dropped` and `gated = admitted_motion +
    # admitted_heartbeat + discarded`, for everything captured since these
    # columns were added.
    gated: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    admitted_motion: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    admitted_heartbeat: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    discarded: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    # When the newest frame was read from the stream.
    last_frame_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Everything below is bookkeeping for one capture session (OMNI-314). A live
    # worker reports its own running totals, not increments, and the consumer
    # adds to the counters above only what it has not already counted for that
    # worker, so a report delivered twice or late cannot count the same frames
    # twice.
    session_id: Mapped[str | None] = mapped_column(String)
    session_captured: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    session_dropped: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    session_gated: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    session_admitted_motion: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    session_admitted_heartbeat: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    session_discarded: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    # When the current session began; NULL once the worker has said it stopped.
    session_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Frames processed per second, as the worker last reported it, and when.
    fps_effective: Mapped[float | None] = mapped_column(Float)
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DatasetManifest(Base):
    """One row per clip of every dataset, from its annotation files (OMNI-604), whether
    or not the clip is loaded into the product. Written by
    `scripts/build_dataset_manifest.py`; `split` is set once by OMNI-605 and `video_id`
    when the clip is uploaded (OMNI-608)."""

    __tablename__ = "dataset_manifest"
    __table_args__ = (UniqueConstraint("dataset", "clip_key", name="uq_dataset_manifest_clip"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset: Mapped[str] = mapped_column(String, nullable=False, index=True)
    # The dataset's own identity: the filename for UCF-Crime, `subset/id` for CCD, the
    # base name for VIRAT.
    clip_key: Mapped[str] = mapped_column(String, nullable=False)
    domain: Mapped[Domain] = mapped_column(_enum_column(Domain, "domain"), nullable=False)
    event_class: Mapped[str | None] = mapped_column(String)
    event_start_s: Mapped[float | None] = mapped_column(Float)
    event_end_s: Mapped[float | None] = mapped_column(Float)
    annotation_source: Mapped[AnnotationSource] = mapped_column(
        _enum_column(AnnotationSource, "annotation_source"), nullable=False
    )
    split: Mapped[str | None] = mapped_column(String)
    video_id: Mapped[int | None] = mapped_column(ForeignKey("videos.id", ondelete="SET NULL"))
    # Where the video sits, relative to the dataset's folder on Drive and in the mirror.
    video_relpath: Mapped[str] = mapped_column(String, nullable=False)
    # What only one dataset has: UCF-Crime's official list and second interval, CCD's
    # source video and conditions, VIRAT's scene and event counts.
    attributes: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))


class EventWindow(Base):
    """A lead-up window derived from a manifest clip (OMNI-607, D-24): positive windows end
    where an event starts, negative ones sit in normal videos. Written by
    `scripts/build_event_windows.py` from the committed `datasets/windows/*.csv`; the hand
    check (OMNI-609) sets `verified`, `verified_by` and `verified_at`."""

    __tablename__ = "event_windows"
    __table_args__ = (
        # One window per clip, kind and length. CCD's length is NULL (as long as the footage),
        # so NULLs must count as equal.
        UniqueConstraint(
            "manifest_id", "kind", "nominal_length_s", name="uq_event_windows_window", postgresql_nulls_not_distinct=True
        ),
        CheckConstraint("window_start_s >= 0 AND window_end_s > window_start_s", name="ck_event_windows_bounds"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    manifest_id: Mapped[int] = mapped_column(
        ForeignKey("dataset_manifest.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String, nullable=False)  # positive / negative
    # L (30 or 60 s on UCF-Crime); NULL on CCD, where a window is as long as the footage.
    nominal_length_s: Mapped[float | None] = mapped_column(Float)
    window_start_s: Mapped[float] = mapped_column(Float, nullable=False)
    window_end_s: Mapped[float] = mapped_column(Float, nullable=False)
    length_s: Mapped[float] = mapped_column(Float, nullable=False)
    # Less footage than L before the event: the window starts at 0 instead.
    shortened: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    event_class: Mapped[str] = mapped_column(String, nullable=False)
    domain: Mapped[Domain] = mapped_column(_enum_column(Domain, "domain"), nullable=False)
    split: Mapped[str] = mapped_column(String, nullable=False)
    # True: derived automatically from an annotation, not drawn by hand.
    derived: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    # NULL until the hand check looks at it; then whether the window is right.
    verified: Mapped[bool | None] = mapped_column(Boolean)
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Why the hand check marked it wrong (OMNI-609); NULL when verified or not checked.
    verify_reason: Mapped[str | None] = mapped_column(String)


class Alert(Base):
    """An alert raised on footage (OMNI-907): by a rule (slice 9) or by the PFM (slice 10). The plan's
    data model plus `video_id` (a model alert can be on an added video, not a camera) and `assigned_to`.
    Reviewing it (confirm or dismiss) is recorded with who and when, once."""

    __tablename__ = "alerts"
    __table_args__ = (
        # On a camera or on a video, never both and never neither.
        CheckConstraint("(camera_id IS NULL) <> (video_id IS NULL)", name="ck_alerts_camera_or_video"),
        # A reviewed alert says when; a new one has no review. (Who is SET NULL if that user is deleted.)
        CheckConstraint("(status = 'new') = (reviewed_at IS NULL)", name="ck_alerts_review_recorded"),
        Index("ix_alerts_status_raised_at", "status", "raised_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # No ondelete, as on segments: a camera with history is disabled, not deleted.
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id"), index=True)
    # A deleted video takes its alerts with it, as it takes its segments.
    video_id: Mapped[int | None] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    # The frame the alert points at (its thumbnail and moment). SET NULL: pruning old live
    # frames (slice 16) must not delete the decision made on them.
    segment_id: Mapped[int | None] = mapped_column(ForeignKey("segments.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String, nullable=False)
    # The PFM's max(p); NULL on a rule alert.
    confidence: Mapped[float | None] = mapped_column(Float)
    # The PFM's time to the event when it was raised; NULL on a rule alert.
    expected_in_s: Mapped[float | None] = mapped_column(Float)
    severity: Mapped[AlertSeverity] = mapped_column(_enum_column(AlertSeverity, "alert_severity"), nullable=False)
    status: Mapped[AlertStatus] = mapped_column(
        _enum_column(AlertStatus, "alert_status"), nullable=False, default=AlertStatus.NEW, server_default="new"
    )
    source: Mapped[AlertSource] = mapped_column(_enum_column(AlertSource, "alert_source"), nullable=False)
    # A rule's one-line reason now; the verification cascade's trace from slice 12.
    reasoning: Mapped[str | None] = mapped_column(String)
    # The cascade's last tier (slice 12); NULL until then.
    tier_reached: Mapped[int | None] = mapped_column(Integer)
    raised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


# --- Slice 15 · Integrations (MCP), Cyrine (OMNI-1501, D-73) ---


class ApiKey(Base):
    """A scoped key an outside agent uses instead of a login (D-73). It acts as one user and never past that
    user's role; only its SHA-256 is kept, the key itself is shown once. Revoked = `revoked_at` set, refused on
    the very next call."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    # A deleted user takes their keys with them.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    # A list of D-73's scopes: `search`, `analyze`, `alerts:read`, `alerts:stream`.
    scopes: Mapped[list] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApiRequest(Base):
    """One call an agent made (D-73): the tool, a short summary of its arguments, how long it took and the HTTP
    status. Refused calls too; `key_id` is NULL when no known key was given. Also what the rate limit counts."""

    __tablename__ = "api_requests"
    __table_args__ = (Index("ix_api_requests_key_id_at", "key_id", "at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    key_id: Mapped[int | None] = mapped_column(ForeignKey("api_keys.id", ondelete="CASCADE"))
    tool: Mapped[str] = mapped_column(String, nullable=False)
    args_summary: Mapped[str | None] = mapped_column(String(200))
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

# --- Slice 13 · incident reports (Ahmad, OMNI-1302, D-74) ---
# Kept together at the end of the file (week-12 shared rules), so this block merges cleanly.
from omnisight_common.reports import ReportStatus


class Report(Base):
    """An incident report on a confirmed alert (FR-7, Algorithm 6). Asked for through the API, written in the
    background by `reporter`, which moves `status` along `ReportStatus` and fills the rest. The ticket's columns
    plus `timeline` (the account, sentence by sentence, with their citation ids), `error` (why it failed),
    `generation` (what D-74 stores with a report: the model and its revision, the GPU, the time taken, `Q_text`,
    `R`, the weights, `N`) and `finished_at` (when it reached `done` or `failed`). `finalised_at` is slice 14's
    (an analyst finalising an edited report)."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "(status IN ('done', 'failed')) = (finished_at IS NOT NULL)", name="ck_reports_finished_when_final"
        ),
        CheckConstraint("(status = 'failed') = (error IS NOT NULL)", name="ck_reports_error_when_failed"),
        CheckConstraint("(alert_id IS NULL) <> (incident IS NULL)", name="ck_reports_alert_or_incident"),
        CheckConstraint("(edited IS NULL) = (edited_at IS NULL)", name="ck_reports_edit_recorded"),
        CheckConstraint("(finalised_at IS NULL AND edited IS NULL) OR status = 'done'",
                        name="ck_reports_final_only_when_done"),
        Index("ix_reports_status_id", "status", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # A report goes with its alert (and so with a deleted video, as alerts do).
    alert_id: Mapped[int | None] = mapped_column(ForeignKey("alerts.id", ondelete="CASCADE"), index=True)
    # OMNI-1405 (D-75): a report on a manual incident instead of an alert, for footage with no forecaster alert:
    # {"site_id", "site_name", "position", "camera_id" | "video_id", "footage_name", "at_s" (a video's own seconds)
    # | "at" (a camera's wall-clock time, ISO), "description"}. A report has an alert or a manual incident, never both.
    incident: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[ReportStatus] = mapped_column(
        _enum_column(ReportStatus, "report_status"), nullable=False, default=ReportStatus.QUEUED,
        server_default="queued",
    )
    narrative: Mapped[str | None] = mapped_column(String)
    # One line naming what happened, with its citations (OMNI-1402, D-75); its grounding check is in
    # `generation.headline`. NULL on a report made before it.
    headline: Mapped[str | None] = mapped_column(String)
    # [{"t": seconds, "text": "...", "citation_ids": ["C3@14:05:02", ...]}, ...], in time order.
    timeline: Mapped[list | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(String)
    # Who asked for it. SET NULL: deleting a user must not delete the record.
    generated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # The model that wrote it, e.g. "Qwen/Qwen2.5-VL-7B-Instruct@cc594898" or "fake".
    model: Mapped[str | None] = mapped_column(String)
    generation: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # OMNI-1403 (D-75). An operator's edit of the text, beside the model's (`narrative`, `timeline`, `headline` stay
    # as the model wrote them): {"headline": [checked sentences], "opening": [...], "timeline": [{"t", "text",
    # "citation_ids", "sentences"}]}, each sentence checked as the model's are. Who edited it last and when; who
    # finalised it (then read-only). SET NULL: deleting a user must not delete the record.
    edited: Mapped[dict | None] = mapped_column(JSONB)
    edited_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalised_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class ReportCitation(Base):
    """One evidence frame of a report, with its citation id (D-74: `[C3@14:05:02]` on a camera, `[V12@0:34.5]` on a
    video). The ticket's columns plus `cite_id` and `video_id` (an alert can be on a video, not a camera)."""

    __tablename__ = "report_citations"
    __table_args__ = (
        UniqueConstraint("report_id", "cite_id", name="uq_report_citations_report_cite"),
        CheckConstraint("(camera_id IS NULL) <> (video_id IS NULL)", name="ck_report_citations_camera_or_video"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    cite_id: Mapped[str] = mapped_column(String, nullable=False)
    # SET NULL: pruning old live frames (slice 16) must not delete the report that cited them.
    segment_id: Mapped[int | None] = mapped_column(ForeignKey("segments.id", ondelete="SET NULL"))
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id"))
    video_id: Mapped[int | None] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"))
    timestamp_s: Mapped[float] = mapped_column(Float, nullable=False)
    # Its place after the re-rank (1 = best), Algorithm 6 line 7.
    rank: Mapped[int] = mapped_column(Integer, nullable=False)


class Site(Base):
    """A group of footage sources that watch the same place (OMNI-1404, D-75), set up by an admin. A site holds one
    kind of member only, all cameras or all uploaded videos, so its members share one clock: the frames' wall-clock
    time for cameras, seconds from the start plus the member's `offset_s` for videos. `domain` says what kind of
    footage it is (a manual incident's fixed query comes from it, D-74)."""

    __tablename__ = "sites"
    __table_args__ = (
        CheckConstraint("kind IN ('camera', 'video')", name="ck_sites_kind"),
        UniqueConstraint("name", name="uq_sites_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    domain: Mapped[Domain] = mapped_column(_enum_column(Domain, "domain"), nullable=False)
    # Where the site comes from, e.g. the WTS scenario it was built from; free text.
    description: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SiteMember(Base):
    """One camera or uploaded video of a site; a source is in at most one site (D-75). `position` orders the members
    (the first is the one a manual incident proposes). `offset_s` puts a video on the site's clock: site time = the
    video's own seconds + `offset_s` (0 when the views start together); always 0 for a camera."""

    __tablename__ = "site_members"
    __table_args__ = (
        CheckConstraint("(camera_id IS NULL) <> (video_id IS NULL)", name="ck_site_members_camera_or_video"),
        CheckConstraint("camera_id IS NULL OR offset_s = 0", name="ck_site_members_camera_no_offset"),
        UniqueConstraint("camera_id", name="uq_site_members_camera"),
        UniqueConstraint("video_id", name="uq_site_members_video"),
        UniqueConstraint("site_id", "position", name="uq_site_members_site_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True)
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id", ondelete="CASCADE"))
    video_id: Mapped[int | None] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    offset_s: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")


class SiteOverlap(Base):
    """How much two members of a site see of the same scene, in [0, 1], set by hand (D-75): 1 the same view, 0
    unrelated. Stored once per pair, the lower member id first; a pair with no row is 0."""

    __tablename__ = "site_overlaps"
    __table_args__ = (
        CheckConstraint("member_a_id < member_b_id", name="ck_site_overlaps_pair_order"),
        CheckConstraint("overlap >= 0 AND overlap <= 1", name="ck_site_overlaps_range"),
    )

    member_a_id: Mapped[int] = mapped_column(ForeignKey("site_members.id", ondelete="CASCADE"), primary_key=True)
    member_b_id: Mapped[int] = mapped_column(ForeignKey("site_members.id", ondelete="CASCADE"), primary_key=True)
    overlap: Mapped[float] = mapped_column(Float, nullable=False)
