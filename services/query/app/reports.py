"""Incident reports (OMNI-1302, FR-7, D-74): ask for one, read one, list them.

A report is asked for on a **confirmed** alert and written in the background by `reporter`, which
moves its status `queued` -> `gathering_evidence` -> `writing` -> `done` (or `failed`, with the
reason). This router only records the request and reads what `reporter` wrote. Generating and
reading are for operators and analysts, the reviewing roles that confirm alerts (NFR-7; Phase A's
use case "Generate Forensic Dossier" is theirs).

Asking twice for the same alert does not start a second generation: while one is running, or once
one is done, the existing report is returned (200). After a failure a new one is queued (202).

A citation opens its footage at that moment (OMNI-1401): a video citation names the file to play and
the second; a camera keeps frames, not a recording (K-29), so a camera citation steps through the
camera's stored frames around it. The frames are served here, with this router's roles, and only
those near a frame the report cites. Footage that is gone (pruned, deleted file) is reported as not
available, never as an error.
"""

from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from omnisight_common import AlertStatus, Role
from omnisight_common.reports import ReportStatus
from pydantic import BaseModel, ValidationError
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, aliased

from app.db import get_db
from app.deps import require_role
from app.models import Alert, Camera, Report, ReportCitation, Segment, User, Video
from app.settings import settings
from app.videos import _thumb_url, _video_url

router = APIRouter(prefix="/reports", tags=["reports"])

REPORTERS = (Role.OPERATOR, Role.ANALYST)
ALERT_NOT_FOUND_MESSAGE = "alert not found"
NOT_CONFIRMED_MESSAGE = "only a confirmed alert gets a report"
REPORT_NOT_FOUND_MESSAGE = "report not found"
CITATION_NOT_FOUND_MESSAGE = "citation not found"
FOOTAGE_GONE_MESSAGE = "footage not available"
MAX_LIMIT = 500
# How far either side of a cited frame its footage can be stepped through (OMNI-1401).
AROUND_S = 5.0


class GenerateIn(BaseModel):
    alert_id: int


class GenerateOut(BaseModel):
    report_id: int
    status: ReportStatus


class CheckedSentence(BaseModel):
    """One sentence and its grounding check (OMNI-1304, D-74): `grounded` is false when it cites nothing or an id
    that is not in the evidence; the page shows it as "not cited", never as fact."""

    text: str
    citation_ids: list[str]
    grounded: bool


class TimelineItem(BaseModel):
    t: float
    text: str
    citation_ids: list[str]
    sentences: list[CheckedSentence] = []


class CitationOut(BaseModel):
    # The citation id the narrative uses (D-74), e.g. "C3@14:05:02" or "V12@0:34.5".
    id: str
    segment_id: int | None
    camera_id: int | None
    camera: str | None
    video_id: int | None
    video: str | None
    timestamp_s: float
    rank: int
    thumb_url: str | None
    # OMNI-1401. The cited frame at full size, through this API; None when the frame is no longer stored.
    frame_url: str | None = None
    # A video citation's file to play (nginx `/media/`), opened at `timestamp_s`; None on a camera (it keeps
    # frames, K-29) or when the file is gone.
    playback_url: str | None = None


class AroundFrame(BaseModel):
    """A stored frame of a citation's footage, near the cited one (OMNI-1401)."""

    segment_id: int
    timestamp_s: float
    frame_url: str
    cited: bool


class ReportSummary(BaseModel):
    id: int
    alert_id: int
    status: ReportStatus
    event_type: str
    camera_id: int | None
    camera_name: str | None
    video_id: int | None
    video_name: str | None
    generated_by_email: str | None
    created_at: datetime
    finished_at: datetime | None
    # OMNI-1402: what happened, in one line with its citations; None before it existed or while running.
    headline: str | None = None


class ReportOut(ReportSummary):
    narrative: str | None
    timeline: list[TimelineItem]
    citations: list[CitationOut]
    error: str | None
    model: str | None
    finalised_at: datetime | None
    # How it was made (D-74): the evidence's query, window and weights, the model, its revision, the GPU, the
    # times, the opening sentence's check and the grounding summary.
    generation: dict | None


Asker = aliased(User)


def _summary_query():
    return (
        select(Report, Alert.event_type, Alert.camera_id, Camera.name, Alert.video_id, Video.filename, Asker.email)
        .join(Alert, Alert.id == Report.alert_id)
        .outerjoin(Camera, Camera.id == Alert.camera_id)
        .outerjoin(Video, Video.id == Alert.video_id)
        .outerjoin(Asker, Asker.id == Report.generated_by)
    )


def _summary_fields(row) -> dict:
    r, event_type, camera_id, camera_name, video_id, video_name, asker = row
    return {
        "id": r.id, "alert_id": r.alert_id, "status": r.status, "event_type": event_type, "camera_id": camera_id,
        "camera_name": camera_name, "video_id": video_id, "video_name": video_name, "generated_by_email": asker,
        "created_at": r.created_at, "finished_at": r.finished_at, "headline": r.headline,
    }


def _timeline(raw) -> list[TimelineItem]:
    """The stored timeline; an entry `reporter` wrote in another shape is left out, not a 500."""
    items = []
    for entry in raw or []:
        try:
            items.append(TimelineItem.model_validate(entry))
        except ValidationError:
            continue
    return items


def _stored(path: str | None, root: str) -> bool:
    """Whether a stored file is still there, inside the storage it belongs to."""
    return path is not None and Path(path).is_relative_to(root) and Path(path).is_file()


def _frame_url(report_id: int, segment: Segment | None) -> str | None:
    if segment is None or not _stored(segment.frame_path, settings.frames_path):
        return None
    return f"/reports/{report_id}/frames/{segment.id}"


def _playback_url(video: Video | None) -> str | None:
    if video is None or not _stored(video.playback_path or video.path, settings.video_storage_path):
        return None
    return _video_url(video)


def _citations(db: Session, report_id: int) -> list[CitationOut]:
    rows = db.execute(
        select(ReportCitation, Camera.name, Video, Segment)
        .outerjoin(Camera, Camera.id == ReportCitation.camera_id)
        .outerjoin(Video, Video.id == ReportCitation.video_id)
        .outerjoin(Segment, Segment.id == ReportCitation.segment_id)
        .where(ReportCitation.report_id == report_id)
        .order_by(ReportCitation.timestamp_s, ReportCitation.rank)
    ).all()
    return [
        CitationOut(id=c.cite_id, segment_id=c.segment_id, camera_id=c.camera_id, camera=camera, video_id=c.video_id,
                    video=video.filename if video else None, timestamp_s=c.timestamp_s, rank=c.rank,
                    thumb_url=_thumb_url(segment.thumb_path if segment else None),
                    frame_url=_frame_url(report_id, segment), playback_url=_playback_url(video))
        for c, camera, video, segment in rows
    ]


def _same_footage(citation: ReportCitation):
    """The stored frames of a citation's footage: its video's, or its camera's live frames."""
    if citation.video_id is not None:
        return Segment.video_id == citation.video_id
    return and_(Segment.camera_id == citation.camera_id, Segment.video_id.is_(None))


def _near(citation: ReportCitation):
    return and_(
        _same_footage(citation),
        Segment.timestamp_s >= citation.timestamp_s - AROUND_S,
        Segment.timestamp_s <= citation.timestamp_s + AROUND_S,
    )


@router.post("/generate", response_model=GenerateOut)
def generate_report(
    payload: GenerateIn,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*REPORTERS)),
) -> GenerateOut:
    """Queue a report on a confirmed alert: 202 with a new report, 200 with the one already running or done."""
    # Locked, so two clicks at once cannot queue two reports.
    alert = db.execute(select(Alert).where(Alert.id == payload.alert_id).with_for_update()).scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=ALERT_NOT_FOUND_MESSAGE)
    if alert.status != AlertStatus.CONFIRMED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=NOT_CONFIRMED_MESSAGE)
    existing = db.scalars(
        select(Report).where(Report.alert_id == alert.id, Report.status != ReportStatus.FAILED).order_by(Report.id.desc())
    ).first()
    if existing is not None:
        db.rollback()
        return GenerateOut(report_id=existing.id, status=existing.status)
    report = Report(alert_id=alert.id, status=ReportStatus.QUEUED, generated_by=user.id)
    db.add(report)
    db.commit()
    response.status_code = status.HTTP_202_ACCEPTED
    return GenerateOut(report_id=report.id, status=report.status)


@router.get("", response_model=list[ReportSummary])
def list_reports(
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    camera_id: int | None = None,
    video_id: int | None = None,
    status_: ReportStatus | None = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=MAX_LIMIT),
    db: Session = Depends(get_db),
    _user: User = Depends(require_role(*REPORTERS)),
) -> list[ReportSummary]:
    """Every report, newest first; `from` and `to` bound when it was asked for, `camera_id` / `video_id` its
    alert's footage."""
    query = _summary_query()
    if from_ is not None:
        query = query.where(Report.created_at >= from_)
    if to is not None:
        query = query.where(Report.created_at <= to)
    for column, value in ((Alert.camera_id, camera_id), (Alert.video_id, video_id), (Report.status, status_)):
        if value is not None:
            query = query.where(column == value)
    rows = db.execute(query.order_by(Report.created_at.desc(), Report.id.desc()).limit(limit)).all()
    return [ReportSummary(**_summary_fields(row)) for row in rows]


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: int, db: Session = Depends(get_db), _user: User = Depends(require_role(*REPORTERS))
) -> ReportOut:
    """The report as it stands: while it runs, only its status; once done, the narrative, the timeline and the
    evidence frames each sentence cites; once failed, why."""
    row = db.execute(_summary_query().where(Report.id == report_id)).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=REPORT_NOT_FOUND_MESSAGE)
    report = row[0]
    return ReportOut(
        **_summary_fields(row), narrative=report.narrative, timeline=_timeline(report.timeline),
        citations=_citations(db, report.id), error=report.error, model=report.model,
        finalised_at=report.finalised_at, generation=report.generation,
    )


@router.get("/{report_id}/citations/{cite_id}/around", response_model=list[AroundFrame])
def citation_around(
    report_id: int, cite_id: str, db: Session = Depends(get_db), _user: User = Depends(require_role(*REPORTERS))
) -> list[AroundFrame]:
    """The stored frames of a citation's footage from `AROUND_S` before it to `AROUND_S` after, oldest first, each
    still on disk (OMNI-1401). How a camera citation is "played": a camera keeps frames, not a recording (K-29).
    An empty list when its footage is gone."""
    citation = db.scalars(
        select(ReportCitation).where(ReportCitation.report_id == report_id, ReportCitation.cite_id == cite_id)
    ).first()
    if citation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=CITATION_NOT_FOUND_MESSAGE)
    segments = db.scalars(
        select(Segment)
        .where(_near(citation), Segment.admitted.is_(True), Segment.frame_path.is_not(None))
        .order_by(Segment.timestamp_s, Segment.id)
    ).all()
    return [
        AroundFrame(segment_id=s.id, timestamp_s=s.timestamp_s, frame_url=f"/reports/{report_id}/frames/{s.id}",
                    cited=s.id == citation.segment_id)
        for s in segments
        if _stored(s.frame_path, settings.frames_path)
    ]


@router.get(
    "/{report_id}/frames/{segment_id}", response_class=FileResponse, responses={200: {"content": {"image/jpeg": {}}}}
)
def report_frame(
    report_id: int, segment_id: int, db: Session = Depends(get_db), _user: User = Depends(require_role(*REPORTERS))
) -> FileResponse:
    """One stored frame at full size, with this router's roles (OMNI-1401): only a frame of the report's footage
    within `AROUND_S` of a frame it cites, so a report opens no more footage than its evidence. 404 "footage not
    available" when the frame is not stored any more."""
    citations = db.scalars(select(ReportCitation).where(ReportCitation.report_id == report_id)).all()
    if not citations:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=FOOTAGE_GONE_MESSAGE)
    segment = db.scalars(
        select(Segment).where(Segment.id == segment_id, Segment.admitted.is_(True), or_(*(_near(c) for c in citations)))
    ).first()
    if segment is None or not _stored(segment.frame_path, settings.frames_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=FOOTAGE_GONE_MESSAGE)
    return FileResponse(segment.frame_path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})
