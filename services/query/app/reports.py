"""Incident reports (OMNI-1302, FR-7, D-74): ask for one, read one, list them.

A report is asked for on a **confirmed** alert and written in the background by `reporter`, which
moves its status `queued` -> `gathering_evidence` -> `writing` -> `done` (or `failed`, with the
reason). This router only records the request and reads what `reporter` wrote. Generating and
reading are for operators and analysts, the reviewing roles that confirm alerts (NFR-7; Phase A's
use case "Generate Forensic Dossier" is theirs).

Asking twice for the same alert does not start a second generation: while one is running, or once
one is done, the existing report is returned (200). After a failure a new one is queued (202).
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from omnisight_common import AlertStatus, Role
from omnisight_common.reports import ReportStatus
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.db import get_db
from app.deps import require_role
from app.models import Alert, Camera, Report, ReportCitation, Segment, User, Video
from app.videos import _thumb_url

router = APIRouter(prefix="/reports", tags=["reports"])

REPORTERS = (Role.OPERATOR, Role.ANALYST)
ALERT_NOT_FOUND_MESSAGE = "alert not found"
NOT_CONFIRMED_MESSAGE = "only a confirmed alert gets a report"
REPORT_NOT_FOUND_MESSAGE = "report not found"
MAX_LIMIT = 500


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
        "created_at": r.created_at, "finished_at": r.finished_at,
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


def _citations(db: Session, report_id: int) -> list[CitationOut]:
    rows = db.execute(
        select(ReportCitation, Camera.name, Video.filename, Segment.thumb_path)
        .outerjoin(Camera, Camera.id == ReportCitation.camera_id)
        .outerjoin(Video, Video.id == ReportCitation.video_id)
        .outerjoin(Segment, Segment.id == ReportCitation.segment_id)
        .where(ReportCitation.report_id == report_id)
        .order_by(ReportCitation.timestamp_s, ReportCitation.rank)
    ).all()
    return [
        CitationOut(id=c.cite_id, segment_id=c.segment_id, camera_id=c.camera_id, camera=camera, video_id=c.video_id,
                    video=video, timestamp_s=c.timestamp_s, rank=c.rank, thumb_url=_thumb_url(thumb))
        for c, camera, video, thumb in rows
    ]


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
