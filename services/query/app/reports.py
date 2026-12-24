"""Incident reports (OMNI-1302, FR-7, D-74): ask for one, read one, list them.

A report is asked for on a **confirmed** alert and written in the background by `reporter`, which
moves its status `queued` -> `gathering_evidence` -> `writing` -> `done` (or `failed`, with the
reason). This router only records the request and reads what `reporter` wrote. Generating, editing
and finalising are for operators and analysts, the reviewing roles that confirm alerts (NFR-7; Phase
A's use case "Generate Forensic Dossier" is theirs); admins read and download only (D-75).

Asking twice for the same alert does not start a second generation: while one is running, or once
one is done, the existing report is returned (200). After a failure a new one is queued (202).

A citation opens its footage at that moment (OMNI-1401): a video citation names the file to play and
the second; a camera keeps frames, not a recording (K-29), so a camera citation steps through the
camera's stored frames around it. The frames are served here, with this router's roles, and only
those near a frame the report cites. Footage that is gone (pruned, deleted file) is reported as not
available, never as an error.

A report can also start from a **manual incident** (OMNI-1405, D-75), for footage that has no forecaster alert:
a site, the member it is seen from (its position, 1 by default) and a time, with an optional one-line description.
It is written by the same job, across the site's cameras.

A finished report can be edited, text only, and then finalised (OMNI-1403, D-75): the model's text
stays as it was and the edit is stored beside it, each sentence checked as the model's are; a
finalised report is read-only. `GET /reports/{id}/pdf` makes the PDF from the same data.
"""

from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from omnisight_common import AlertStatus, Role
from omnisight_common.reports import ReportStatus, ground, ground_headline
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import Integer, and_, cast, func, literal, or_, select
from sqlalchemy.orm import Session, aliased

from app.db import get_db
from app.deps import require_role
from app.models import (
    Alert,
    Camera,
    Report,
    ReportCitation,
    Segment,
    Site,
    SiteMember,
    User,
    Video,
)
from app.settings import settings
from app.videos import _thumb_url, _video_url

router = APIRouter(prefix="/reports", tags=["reports"])

REPORTERS = (Role.OPERATOR, Role.ANALYST)
# Who may read and download a report (D-75): the reporters, and admins read-only.
READERS = (Role.OPERATOR, Role.ANALYST, Role.ADMIN)
ALERT_NOT_FOUND_MESSAGE = "alert not found"
NOT_CONFIRMED_MESSAGE = "only a confirmed alert gets a report"
REPORT_NOT_FOUND_MESSAGE = "report not found"
CITATION_NOT_FOUND_MESSAGE = "citation not found"
FOOTAGE_GONE_MESSAGE = "footage not available"
NOT_DONE_MESSAGE = "only a finished report can be edited or finalised"
NO_PDF_MESSAGE = "only a finished report has a PDF"
FINALISED_MESSAGE = "this report is finalised: it can no longer be edited"
TIMELINE_MESSAGE = "an edit keeps the timeline's entries: one text for each"
ALERT_OR_INCIDENT_MESSAGE = "give an alert_id or an incident, not both"
SITE_NOT_FOUND_MESSAGE = "site not found"
MEMBER_NOT_FOUND_MESSAGE = "the site has no member at that position"
VIDEO_TIME_MESSAGE = "a video site's incident needs at_s, the seconds into the chosen video"
CAMERA_TIME_MESSAGE = "a camera site's incident needs at, the wall-clock time"
OUTSIDE_VIDEO_MESSAGE = "at_s is outside the video"
MANUAL_EVENT = "Manual incident"
# The longest text one field of an edit may hold.
MAX_EDIT_CHARS = 4_000
MAX_LIMIT = 500
# How far either side of a cited frame its footage can be stepped through (OMNI-1401).
AROUND_S = 5.0


class ManualIncidentIn(BaseModel):
    """A manual incident (OMNI-1405, D-75): the site, the member it is seen from (its position in the site), and the
    time: `at_s`, seconds into that video, on a video site; `at`, the wall-clock time, on a camera site."""

    site_id: int
    position: int = Field(1, ge=1)
    at_s: float | None = Field(None, ge=0)
    at: datetime | None = None
    description: str | None = Field(None, max_length=300)


class GenerateIn(BaseModel):
    alert_id: int | None = None
    incident: ManualIncidentIn | None = None


class GenerateOut(BaseModel):
    report_id: int
    status: ReportStatus


class CheckedSentence(BaseModel):
    """One sentence and its grounding check (OMNI-1304, D-74): `grounded` is false when it cites nothing or an id
    that is not in the evidence; the page shows it as "not cited", never as fact."""

    text: str
    citation_ids: list[str]
    grounded: bool
    # The headline "Unclear from the evidence": it claims nothing, so it needs no citation (D-75).
    claims_nothing: bool = False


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
    # None on a report of a manual incident (OMNI-1405).
    alert_id: int | None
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
    # OMNI-1405: the manual incident (None on an alert's report), and the site the report spans: the manual
    # incident's, or for an alert the one its footage belongs to (known once the evidence is gathered).
    incident: dict | None = None
    site_name: str | None = None


class Edited(BaseModel):
    """An operator's edit (OMNI-1403), each sentence checked as the model's are."""

    headline: list[CheckedSentence]
    opening: list[CheckedSentence]
    timeline: list[TimelineItem]


class EditIn(BaseModel):
    """The edited text: the headline (None on a report that has none), the opening line, and one text for each of
    the model's timeline entries, in their order (an empty one drops the line). Citations are typed as in the
    model's text, ids in brackets: "A car stops. [C3@14:05:02]"."""

    headline: str | None = Field(None, max_length=MAX_EDIT_CHARS)
    opening: str = Field(min_length=1, max_length=MAX_EDIT_CHARS)
    timeline: list[str] = Field(max_length=200)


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
    # OMNI-1403: the edit beside the model's text (None if never edited), who edited it last and when; who finalised.
    edited: Edited | None = None
    edited_by_email: str | None = None
    edited_at: datetime | None = None
    finalised_by_email: str | None = None


Asker = aliased(User)


# The footage a report is on: its alert's, or its manual incident's member (OMNI-1405).
REPORT_CAMERA = func.coalesce(Alert.camera_id, cast(Report.incident["camera_id"].astext, Integer))
REPORT_VIDEO = func.coalesce(Alert.video_id, cast(Report.incident["video_id"].astext, Integer))


def _summary_query():
    return (
        select(Report, func.coalesce(Alert.event_type, literal(MANUAL_EVENT)), REPORT_CAMERA, Camera.name,
               REPORT_VIDEO, Video.filename, Asker.email)
        .outerjoin(Alert, Alert.id == Report.alert_id)
        .outerjoin(Camera, Camera.id == REPORT_CAMERA)
        .outerjoin(Video, Video.id == REPORT_VIDEO)
        .outerjoin(Asker, Asker.id == Report.generated_by)
    )


def _site_name(r: Report) -> str | None:
    if r.incident:
        return r.incident.get("site_name")
    site = ((r.generation or {}).get("evidence") or {}).get("site")
    return site.get("name") if isinstance(site, dict) else None


def _summary_fields(row) -> dict:
    r, event_type, camera_id, camera_name, video_id, video_name, asker = row
    return {
        "id": r.id, "alert_id": r.alert_id, "status": r.status, "event_type": event_type, "camera_id": camera_id,
        "camera_name": camera_name, "video_id": video_id, "video_name": video_name, "generated_by_email": asker,
        "created_at": r.created_at, "finished_at": r.finished_at, "headline": _headline(r),
        "incident": r.incident, "site_name": _site_name(r),
    }


def _headline(r: Report) -> str | None:
    """The headline as it reads now: the edited one if the report was edited (OMNI-1403), else the model's."""
    if r.edited is not None:
        return " ".join(s["text"] for s in r.edited.get("headline") or []) or None
    return r.headline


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
    """Queue a report on a confirmed alert: 202 with a new report, 200 with the one already running or done. Or on
    a manual incident (OMNI-1405): always a new report, 202."""
    if (payload.alert_id is None) == (payload.incident is None):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=ALERT_OR_INCIDENT_MESSAGE)
    if payload.incident is not None:
        report = Report(incident=_manual(db, payload.incident), status=ReportStatus.QUEUED, generated_by=user.id)
        db.add(report)
        db.commit()
        response.status_code = status.HTTP_202_ACCEPTED
        return GenerateOut(report_id=report.id, status=report.status)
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


def _manual(db: Session, incident: ManualIncidentIn) -> dict:
    """The manual incident as it is stored with the report: checked against its site, with the names it had."""
    site = db.get(Site, incident.site_id)
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=SITE_NOT_FOUND_MESSAGE)
    member = db.scalar(select(SiteMember).where(SiteMember.site_id == site.id, SiteMember.position == incident.position))
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=MEMBER_NOT_FOUND_MESSAGE)
    stored = {"site_id": site.id, "site_name": site.name, "position": member.position,
              "description": (incident.description or "").strip() or None}
    if member.video_id is not None:
        video = db.get(Video, member.video_id)
        if incident.at_s is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=VIDEO_TIME_MESSAGE)
        if video.duration_s is not None and incident.at_s > video.duration_s:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=OUTSIDE_VIDEO_MESSAGE)
        return stored | {"video_id": video.id, "footage_name": video.filename, "at_s": incident.at_s}
    if incident.at is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=CAMERA_TIME_MESSAGE)
    at = incident.at if incident.at.tzinfo else incident.at.replace(tzinfo=ZoneInfo(settings.report_timezone))
    camera = db.get(Camera, member.camera_id)
    return stored | {"camera_id": camera.id, "footage_name": camera.name, "at": at.isoformat()}


@router.get("", response_model=list[ReportSummary])
def list_reports(
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    camera_id: int | None = None,
    video_id: int | None = None,
    status_: ReportStatus | None = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=MAX_LIMIT),
    db: Session = Depends(get_db),
    _user: User = Depends(require_role(*READERS)),
) -> list[ReportSummary]:
    """Every report, newest first; `from` and `to` bound when it was asked for, `camera_id` / `video_id` its
    alert's footage."""
    query = _summary_query()
    if from_ is not None:
        query = query.where(Report.created_at >= from_)
    if to is not None:
        query = query.where(Report.created_at <= to)
    for column, value in ((REPORT_CAMERA, camera_id), (REPORT_VIDEO, video_id), (Report.status, status_)):
        if value is not None:
            query = query.where(column == value)
    rows = db.execute(query.order_by(Report.created_at.desc(), Report.id.desc()).limit(limit)).all()
    return [ReportSummary(**_summary_fields(row)) for row in rows]


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: int, db: Session = Depends(get_db), _user: User = Depends(require_role(*READERS))
) -> ReportOut:
    """The report as it stands: while it runs, only its status; once done, the narrative, the timeline and the
    evidence frames each sentence cites; once failed, why."""
    row = db.execute(_summary_query().where(Report.id == report_id)).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=REPORT_NOT_FOUND_MESSAGE)
    return _report_out(db, row)


def _email(db: Session, user_id: int | None) -> str | None:
    user = db.get(User, user_id) if user_id is not None else None
    return user.email if user else None


def _report_out(db: Session, row) -> ReportOut:
    report = row[0]
    return ReportOut(
        **_summary_fields(row), narrative=report.narrative, timeline=_timeline(report.timeline),
        citations=_citations(db, report.id), error=report.error, model=report.model,
        finalised_at=report.finalised_at, generation=report.generation,
        edited=Edited.model_validate(report.edited) if report.edited else None,
        edited_by_email=_email(db, report.edited_by), edited_at=report.edited_at,
        finalised_by_email=_email(db, report.finalised_by),
    )


def _for_change(db: Session, report_id: int) -> Report:
    """The report, locked, if it can still change: done and not finalised."""
    report = db.execute(select(Report).where(Report.id == report_id).with_for_update()).scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=REPORT_NOT_FOUND_MESSAGE)
    if report.status != ReportStatus.DONE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=NOT_DONE_MESSAGE)
    if report.finalised_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=FINALISED_MESSAGE)
    return report


def _reread(db: Session, report_id: int) -> ReportOut:
    return _report_out(db, db.execute(_summary_query().where(Report.id == report_id)).first())


@router.put("/{report_id}/edit", response_model=ReportOut)
def edit_report(
    report_id: int, payload: EditIn, db: Session = Depends(get_db), user: User = Depends(require_role(*REPORTERS))
) -> ReportOut:
    """Save an edit of the text (OMNI-1403, D-75), replacing an earlier edit; the model's text is kept as it was.
    Every sentence is checked as the model's are: one with no id, or an id not in the evidence, is "not cited".
    409 once finalised, or before the report is done; 422 if the timeline's entries are not one text each."""
    report = _for_change(db, report_id)
    model_timeline = _timeline(report.timeline)
    if len(payload.timeline) != len(model_timeline):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=TIMELINE_MESSAGE)
    known = set(db.scalars(select(ReportCitation.cite_id).where(ReportCitation.report_id == report_id)).all())
    timeline = []
    for item, text in zip(model_timeline, payload.timeline, strict=True):
        checked = ground(text.strip(), known)
        ids = list(dict.fromkeys(i for c in checked for i in c["citation_ids"] if i in known))
        timeline.append({"t": item.t, "text": text.strip(), "citation_ids": ids, "sentences": checked})
    headline = (payload.headline or "").strip()
    report.edited = {
        "headline": ground_headline(headline, known) if headline else [],
        "opening": ground(payload.opening.strip(), known),
        "timeline": timeline,
    }
    report.edited_by, report.edited_at = user.id, datetime.now(UTC)
    db.commit()
    return _reread(db, report_id)


@router.post("/{report_id}/finalise", response_model=ReportOut)
def finalise_report(
    report_id: int, db: Session = Depends(get_db), user: User = Depends(require_role(*REPORTERS))
) -> ReportOut:
    """Finalise a finished report, edited or not (OMNI-1403, D-75): from now on it is read-only. 409 if it is not
    done or already finalised."""
    report = _for_change(db, report_id)
    report.finalised_at, report.finalised_by = datetime.now(UTC), user.id
    db.commit()
    return _reread(db, report_id)


@router.get("/{report_id}/citations/{cite_id}/around", response_model=list[AroundFrame])
def citation_around(
    report_id: int, cite_id: str, db: Session = Depends(get_db), _user: User = Depends(require_role(*READERS))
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
    report_id: int, segment_id: int, db: Session = Depends(get_db), _user: User = Depends(require_role(*READERS))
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


@router.get("/{report_id}/pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def report_pdf(
    report_id: int, db: Session = Depends(get_db), _user: User = Depends(require_role(*READERS))
) -> Response:
    """The report as a PDF (OMNI-1403, D-75), made now from the data `GET /reports/{id}` returns: the edited text if
    there is one. 409 before the report is done."""
    from app.report_pdf import build  # ReportLab is loaded only when a PDF is asked for

    row = db.execute(_summary_query().where(Report.id == report_id)).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=REPORT_NOT_FOUND_MESSAGE)
    if row[0].status != ReportStatus.DONE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=NO_PDF_MESSAGE)
    report = _report_out(db, row)
    thumbs = dict(db.execute(
        select(ReportCitation.cite_id, Segment.thumb_path)
        .outerjoin(Segment, Segment.id == ReportCitation.segment_id)
        .where(ReportCitation.report_id == report_id)
    ).all())
    alert = db.get(Alert, report.alert_id) if report.alert_id is not None else None
    pdf = build(report, alert, thumbs, settings.thumbs_path, ZoneInfo(settings.report_timezone))
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="incident-report-{report_id}.pdf"'})
