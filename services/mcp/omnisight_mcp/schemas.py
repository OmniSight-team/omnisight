"""What each MCP tool returns (D-73): its output schema, which every agent sees when it lists the tools."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AlertStatus = Literal["new", "confirmed", "dismissed"]


class Camera(BaseModel):
    id: int
    name: str


class SearchHit(BaseModel):
    segment_id: int = Field(description="The moment's id; pass it to analyze_temporal_action")
    video_id: int | None = Field(description="The recording it is in; null for a live camera frame")
    filename: str | None
    camera: Camera | None
    timestamp_s: float = Field(description="Seconds into the recording, or the live frame's time")
    captured_at: datetime
    score: float = Field(description="Higher is closer; a rank score, compare within one answer only")
    matched_by: str = Field(description="Which index found it: frame, clip or both")
    thumb_url: str | None


class SearchResult(BaseModel):
    results: list[SearchHit]
    total: int
    elapsed_ms: float


class Moment(BaseModel):
    segment_id: int
    video_id: int | None
    filename: str | None
    camera: Camera | None
    timestamp_s: float
    thumb_url: str | None


class Neighbour(BaseModel):
    segment_id: int
    timestamp_s: float
    thumb_url: str | None


class Forecast(BaseModel):
    event_coming: bool = Field(description="True when the score is at or above theta")
    score: float = Field(description="1 - p(Normal) over the window ending at this moment")
    theta: float = Field(description="The setting's alarm line")
    domain: str = Field(description="The setting: surveillance or traffic")
    model_run_id: str | None


class Analysis(BaseModel):
    segment: Moment
    neighbours: list[Neighbour] = Field(
        description="The kept frames of the same recording or camera within 10 s either side, in time order"
    )
    forecast: Forecast | None = Field(description="The model's forecast at this moment; null when it has none")
    forecast_note: str | None = Field(description="Why there is no forecast, when there is none")


class Alert(BaseModel):
    id: int
    event_type: str
    domain: str | None
    camera: Camera | None
    video_id: int | None
    segment_id: int | None = Field(description="The moment the alert points at; pass it to analyze_temporal_action")
    timestamp_s: float | None
    confidence: float | None
    expected_in_s: float | None = Field(description="The model's time to the event when raised; null on a rule alert")
    severity: str
    status: AlertStatus
    raised_at: datetime
    thumb_url: str | None


class Alerts(BaseModel):
    alerts: list[Alert]
