"""OMNI-911: the model raises the alerts (D-69).

Each pass asks Qdrant how many clip vectors each footage has (a facet on `footage`). A footage whose count changed
has its new points scored with D-68's window (`Forecaster.scores`); scores stay in memory per footage, so a pass
with nothing new costs one facet call. A second warns at `1 − p(Normal) ≥ θ_d`; a **run** is the warning points in
time order with no point below `θ_d` and no gap longer than the domain's window between them; one alert per run, at
its first point. Whether a run has its alert is read from `alerts`, as the rule detector does (OMNI-908), so a
restart never raises it twice and a live run that keeps warning stays one alert.

Raw SQL over the tables `query` owns: this service writes `alerts` rows only.
"""

import logging
import time
from dataclasses import dataclass, field

from qdrant_client import QdrantClient, models
from sqlalchemy import Engine, text

from pfm.forecaster import HEADS, Forecaster, Head

log = logging.getLogger(__name__)

# D-69: a crash comes within seconds (SM-3's lead is under 3 s); a crime is high only when the model is sure.
CRIME_HIGH_FROM = 0.90


def severity(domain: str, score: float) -> str:
    """D-69's fixed table (by hand, not measured)."""
    if domain == "crash":
        return "high"
    return "high" if score >= CRIME_HIGH_FROM else "medium"


@dataclass(frozen=True)
class Run:
    first_id: int
    first_t: float
    last_t: float
    score: float  # at the first point


def warning_runs(points: list[tuple[float, int, float]], theta: float, max_gap_s: float) -> list[Run]:
    """D-69's runs over one footage's `(timestamp_s, id, score)`: consecutive points (time order) at or above `theta`,
    broken by a point below it or by a gap over `max_gap_s`."""
    runs, current, last_t = [], None, None
    for t, i, s in sorted(points):
        if current is not None and (s < theta or t - last_t > max_gap_s):
            runs.append(current)
            current = None
        if s >= theta:
            current = Run(i, t, t, s) if current is None else Run(current.first_id, current.first_t, t, current.score)
        last_t = t
    if current is not None:
        runs.append(current)
    return runs


ALREADY = text("""
    SELECT 1 FROM alerts a JOIN segments s ON s.id = a.segment_id
    WHERE a.source = 'model' AND a.video_id IS NOT DISTINCT FROM :video AND a.camera_id IS NOT DISTINCT FROM :camera
      AND s.timestamp_s BETWEEN :start AND :end
    LIMIT 1
""")
RAISE = text("""
    INSERT INTO alerts (camera_id, video_id, segment_id, event_type, confidence, expected_in_s, severity, source,
                        reasoning)
    VALUES (:camera, :video, :segment, :event_type, :confidence, :expected, :severity, 'model', :reason)
    RETURNING id
""")
EPS = 1e-6


@dataclass
class Scorer:
    engine: Engine
    client: QdrantClient
    collection: str
    forecaster: Forecaster
    counts: dict[str, int] = field(default_factory=dict)
    # footage → id → (t, score, Δt)
    scored: dict[str, dict[int, tuple[float, float, float]]] = field(default_factory=dict)
    raised: int = 0
    last_pass_at: float | None = None
    last_error: str | None = None

    def _footage(self) -> dict[str, int]:
        if not self.client.collection_exists(self.collection):
            return {}
        hits = self.client.facet(self.collection, key="footage", limit=100_000, exact=True).hits
        return {str(h.value): int(h.count) for h in hits}

    def _points(self, footage: str, with_vectors=False, since: float | None = None) -> list:
        must = [models.FieldCondition(key="footage", match=models.MatchValue(value=footage))]
        if since is not None:
            must.append(models.FieldCondition(key="timestamp_s", range=models.Range(gt=since)))
        out, offset = [], None
        while True:
            page, offset = self.client.scroll(self.collection, scroll_filter=models.Filter(must=must), limit=1000,
                                              offset=offset, with_payload=["timestamp_s", "domain"],
                                              with_vectors=with_vectors)
            out += page
            if offset is None:
                return out

    def _score(self, footage: str, serve: Head) -> None:
        """Score the footage's points not scored yet."""
        mine = self.scored.setdefault(footage, {})
        points = self._points(footage)
        new = [p for p in points if int(p.id) not in mine]
        if not new:
            return
        earliest = min(float(p.payload["timestamp_s"]) for p in new)
        span = self._points(footage, with_vectors=True, since=earliest - serve.window_s - serve.step_s)
        got = self.forecaster.scores([(float(p.payload["timestamp_s"]), int(p.id), p.vector) for p in span], serve,
                                     [int(p.id) for p in new])
        at = {int(p.id): float(p.payload["timestamp_s"]) for p in new}
        mine.update({i: (at[i], s, dt) for i, (s, dt) in got.items()})

    def _raise(self, conn, footage: str, serve: Head, theta: float) -> list[int]:
        kind, _, number = footage.partition(":")
        ids = {"video": int(number) if kind == "video" else None, "camera": int(number) if kind == "camera" else None}
        points = [(t, i, s) for i, (t, s, _) in self.scored[footage].items()]
        raised = []
        for run in warning_runs(points, theta, serve.window_s):
            seen = {**ids, "start": run.first_t - EPS, "end": run.last_t + EPS}
            if conn.execute(ALREADY, seen).first() is not None:
                continue
            alert = conn.execute(RAISE, {
                **ids, "segment": run.first_id, "event_type": f"Event coming: {serve.event}",
                "confidence": run.score, "expected": self.scored[footage][run.first_id][2], "severity": severity(serve.event, run.score),
                "reason": f"1 − p(Normal) {run.score:.3f} ≥ θ {theta:.4f}, Δt {self.scored[footage][run.first_id][2]:.1f} s "
                          f"({self.forecaster.run_id})",
            }).scalar_one()
            raised.append(alert)
            log.info("model alert %s: %s, %s coming, score %.3f", alert, footage, serve.event, run.score)
        return raised

    def look(self) -> list[int]:
        """One pass over every footage whose clip vectors changed; returns the ids of the alerts raised."""
        raised = []
        for footage, count in self._footage().items():
            if self.counts.get(footage) == count:
                continue
            first = self._points_one(footage)
            serve = HEADS.get(first) if first is not None else None
            if serve is not None and serve.head in self.forecaster.thresholds:
                self._score(footage, serve)
                with self.engine.begin() as conn:
                    raised += self._raise(conn, footage, serve, self.forecaster.thresholds[serve.head])
            self.counts[footage] = count
        self.raised += len(raised)
        self.last_pass_at = time.time()
        return raised

    def _points_one(self, footage: str) -> str | None:
        """The footage's domain, from one of its points."""
        page, _ = self.client.scroll(self.collection, scroll_filter=models.Filter(must=[
            models.FieldCondition(key="footage", match=models.MatchValue(value=footage))]), limit=1,
            with_payload=["domain"], with_vectors=False)
        return page[0].payload.get("domain") if page else None

    def run_forever(self, interval_s: float, stop) -> None:
        """A pass every `interval_s` until `stop` is set; a failed pass is logged and kept for /health."""
        while not stop.is_set():
            try:
                self.look()
                self.last_error = None
            except Exception as exc:
                self.last_error = f"{type(exc).__name__}: {exc}"
                log.exception("model pass failed")
            stop.wait(interval_s)
