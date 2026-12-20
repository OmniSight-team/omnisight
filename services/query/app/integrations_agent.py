"""The routes behind the MCP tools and the live alert stream (OMNI-1502, OMNI-1503, D-73): search, a moment's
analysis, the alert list, the live alerts and the stream's poll.

The MCP service forwards the agent's key here. Each route goes through `agent_call`: the key, its scope and its
user's current role, the rate limit, and a line in `api_requests`. Then it runs **the same function the
dashboard's route runs**, as that user: the fused search (`search.search`), the alert list (`alerts.list_alerts`)
and pfm's forecast at a segment (D-68). So an agent can never see what its user could not (NFR-7), and what it gets
is what the dashboard shows.
"""

from datetime import datetime
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from omnisight_common import AlertSeverity, AlertStatus, Domain
from pydantic import BaseModel
from qdrant_client import QdrantClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import alerts, search
from app.db import get_db
from app.embeddings import get_qdrant
from app.integrations_auth import STREAM_POLL_TOOL, Scope, agent_call
from app.models import Alert, ApiKey, Camera, Segment, User, Video
from app.settings import settings
from app.videos import _thumb_url

router = APIRouter(prefix="/agent", tags=["integrations"])

Principal = tuple[ApiKey, User]

# D-73: the analysis looks this far either side of the moment, in the same video or camera.
NEIGHBOUR_WINDOW_S = 10.0
MAX_NEIGHBOURS = 50
MAX_ALERTS = 100
SEGMENT_NOT_FOUND_MESSAGE = "segment not found"
# D-73: the live resource is the 20 newest alerts; the log names each call by the tool or resource the agent used.
LIVE_URI = "alerts://live"
LIVE_ALERTS = 20


class AgentCameraOut(BaseModel):
    id: int
    name: str


class AgentSearchHitOut(BaseModel):
    segment_id: int
    video_id: int | None
    filename: str | None
    camera: AgentCameraOut | None
    timestamp_s: float
    captured_at: datetime
    score: float
    matched_by: str
    thumb_url: str | None


class AgentSearchOut(BaseModel):
    results: list[AgentSearchHitOut]
    total: int
    elapsed_ms: float


class AgentMomentOut(BaseModel):
    segment_id: int
    video_id: int | None
    filename: str | None
    camera: AgentCameraOut | None
    timestamp_s: float
    thumb_url: str | None


class AgentNeighbourOut(BaseModel):
    segment_id: int
    timestamp_s: float
    thumb_url: str | None


class AgentForecastOut(BaseModel):
    event_coming: bool
    score: float
    theta: float
    domain: str
    model_run_id: str | None


class AgentAnalysisOut(BaseModel):
    segment: AgentMomentOut
    # The kept frames of the same video or camera within ±10 s, in time order, the moment itself left out.
    neighbours: list[AgentNeighbourOut]
    forecast: AgentForecastOut | None
    # Why there is no forecast, when there is none.
    forecast_note: str | None


class AgentAlertOut(BaseModel):
    id: int
    event_type: str
    domain: Domain | None
    camera: AgentCameraOut | None
    video_id: int | None
    segment_id: int | None
    timestamp_s: float | None
    confidence: float | None
    expected_in_s: float | None
    severity: AlertSeverity
    status: AlertStatus
    raised_at: datetime
    thumb_url: str | None


def _camera(camera_id: int | None, name: str | None) -> AgentCameraOut | None:
    return None if camera_id is None else AgentCameraOut(id=camera_id, name=name or "")


@router.get("/search", response_model=AgentSearchOut)
def agent_search(
    q: str = Query(..., max_length=1000),
    k: int = Query(5, ge=1, le=search.MAX_K),
    db: Session = Depends(get_db),
    qdrant: QdrantClient = Depends(get_qdrant),
    principal: Principal = Depends(agent_call("search_video_semantics", Scope.SEARCH)),
) -> AgentSearchOut:
    """The Search page's fused search (frame and clip vectors), every source, no per-footage cap."""
    out = search.search(
        q=q, mode=search.SearchMode.FUSED, k=k, video_id=None, camera_id=None, start=None, end=None, source=None,
        per_footage=None, db=db, qdrant=qdrant, _user=principal[1],
    )
    return AgentSearchOut(
        results=[
            AgentSearchHitOut(
                segment_id=h.segment_id, video_id=h.video_id, filename=h.filename,
                camera=None if h.camera is None else AgentCameraOut(id=h.camera.id, name=h.camera.name),
                timestamp_s=h.timestamp_s, captured_at=h.captured_at, score=h.score, matched_by=h.matched_by,
                thumb_url=h.thumb_url,
            )
            for h in out.results
        ],
        total=out.total,
        elapsed_ms=out.elapsed_ms,
    )


def _forecast(segment_id: int) -> tuple[AgentForecastOut | None, str | None]:
    """pfm's forecast at the segment (D-68), or why there is none."""
    try:
        resp = httpx.get(f"{settings.pfm_base_url}/predict/{segment_id}", timeout=settings.pfm_timeout_s)
    except httpx.HTTPError:
        return None, "the forecaster is unreachable"
    if resp.status_code == 200:
        body = resp.json()
        return AgentForecastOut(
            event_coming=body["event_coming"], score=body["score"], theta=body["theta"], domain=body["domain"],
            model_run_id=body.get("model_run_id"),
        ), None
    try:
        detail = resp.json().get("detail")
    except ValueError:
        detail = None
    if resp.status_code == 404:
        return None, "this frame has no clip vector, so the model cannot read a window ending at it"
    if resp.status_code == 422:
        return None, detail or "the model has no setting for this footage"
    return None, f"the forecaster is unavailable ({detail or resp.status_code})"


@router.get("/segments/{segment_id}/analysis", response_model=AgentAnalysisOut)
def agent_analyze(
    segment_id: Annotated[int, Path(ge=1)],
    db: Session = Depends(get_db),
    _principal: Principal = Depends(agent_call("analyze_temporal_action", Scope.ANALYZE)),
) -> AgentAnalysisOut:
    """What happens around a moment: the frame, the kept frames of the same footage within ±10 s, and the
    model's forecast where its setting has one."""
    row = db.execute(
        select(Segment, Camera.name, Video.filename)
        .outerjoin(Camera, Camera.id == Segment.camera_id)
        .outerjoin(Video, Video.id == Segment.video_id)
        .where(Segment.id == segment_id, Segment.admitted.is_(True))
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=SEGMENT_NOT_FOUND_MESSAGE)
    seg, camera_name, filename = row
    # A recording's frames, or a camera's live frames (which have no video).
    same_footage = (
        Segment.video_id == seg.video_id if seg.video_id is not None
        else (Segment.camera_id == seg.camera_id) & Segment.video_id.is_(None)
    )
    neighbours = db.execute(
        select(Segment.id, Segment.timestamp_s, Segment.thumb_path)
        .where(
            same_footage, Segment.admitted.is_(True), Segment.id != seg.id,
            Segment.timestamp_s.between(seg.timestamp_s - NEIGHBOUR_WINDOW_S, seg.timestamp_s + NEIGHBOUR_WINDOW_S),
        )
        .order_by(Segment.timestamp_s, Segment.id)
        .limit(MAX_NEIGHBOURS)
    ).all()
    forecast, note = _forecast(seg.id)
    return AgentAnalysisOut(
        segment=AgentMomentOut(
            segment_id=seg.id, video_id=seg.video_id, filename=filename, camera=_camera(seg.camera_id, camera_name),
            timestamp_s=seg.timestamp_s, thumb_url=_thumb_url(seg.thumb_path),
        ),
        neighbours=[AgentNeighbourOut(segment_id=n.id, timestamp_s=n.timestamp_s, thumb_url=_thumb_url(n.thumb_path))
                    for n in neighbours],
        forecast=forecast,
        forecast_note=note,
    )


def _alerts(status_: AlertStatus | None, limit: int, db: Session, user: User) -> list[AgentAlertOut]:
    """The Alerts page's list, newest first, without reviewers' and assignees' emails."""
    rows = alerts.list_alerts(
        status_=status_, camera_id=None, video_id=None, severity=None, source=None, domain=None, sort="newest",
        limit=limit, db=db, _user=user,
    )
    return [
        AgentAlertOut(
            id=a.id, event_type=a.event_type, domain=a.domain, camera=_camera(a.camera_id, a.camera_name),
            video_id=a.video_id, segment_id=a.segment_id, timestamp_s=a.timestamp_s, confidence=a.confidence,
            expected_in_s=a.expected_in_s, severity=a.severity, status=a.status, raised_at=a.raised_at,
            thumb_url=a.thumb_url,
        )
        for a in rows
    ]


@router.get("/alerts", response_model=list[AgentAlertOut])
def agent_alerts(
    status_: AlertStatus | None = Query(None, alias="status"),
    limit: int = Query(20, ge=1, le=MAX_ALERTS),
    db: Session = Depends(get_db),
    principal: Principal = Depends(agent_call("get_predictive_alerts", Scope.ALERTS_READ)),
) -> list[AgentAlertOut]:
    """The Alerts page's list, newest first, without reviewers' and assignees' emails."""
    return _alerts(status_, limit, db, principal[1])


class AgentLivePollOut(BaseModel):
    # The newest alert id this answer accounts for: the next poll asks for alerts after it.
    last_id: int
    # The alerts raised after `after`, oldest first; empty for the first poll, which only sets `last_id`.
    alerts: list[AgentAlertOut]


@router.get("/alerts/live", response_model=list[AgentAlertOut])
def agent_live_alerts(
    db: Session = Depends(get_db),
    principal: Principal = Depends(agent_call(LIVE_URI, Scope.ALERTS_STREAM)),
) -> list[AgentAlertOut]:
    """The live resource `alerts://live` (D-73): the 20 newest alerts, what a subscribed agent reads when told
    the resource changed."""
    return _alerts(None, LIVE_ALERTS, db, principal[1])


@router.get("/alerts/live/poll", response_model=AgentLivePollOut)
def agent_live_poll(
    request: Request,
    after: int | None = Query(None, ge=0),
    db: Session = Depends(get_db),
    principal: Principal = Depends(agent_call(STREAM_POLL_TOOL, Scope.ALERTS_STREAM, counted=False)),
) -> AgentLivePollOut:
    """What the MCP service asks every second for each subscribed agent, with that agent's key (D-73): the alerts
    raised after `after`. Not counted against the rate limit, and logged only when it delivers alerts. Without
    `after` it only answers the newest id, where the stream starts. A revoked key is refused here like anywhere,
    so its stream ends at the next poll."""
    newest = db.scalar(select(func.max(Alert.id))) or 0
    if after is None or newest <= after:
        return AgentLivePollOut(last_id=newest if after is None else after, alerts=[])
    new = sorted((a for a in _alerts(None, MAX_ALERTS, db, principal[1]) if a.id > after), key=lambda a: a.id)
    request.state.delivered = len(new)
    return AgentLivePollOut(last_id=newest, alerts=new)
