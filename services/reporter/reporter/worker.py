"""The reporter's loop (OMNI-1302): it takes queued reports one at a time and writes them (D-74).

A report asked for through `POST /reports/generate` waits as `queued`. The worker claims the oldest
(`FOR UPDATE SKIP LOCKED`, so a second worker could never take the same one), then:

    gathering_evidence  ->  Algorithm 6 lines 1-10: the evidence frames and their citation ids (OMNI-1303)
    writing             ->  line 11: the vision-language model writes the account (OMNI-1304)
    done                ->  the narrative, the timeline and the citations stored together, in one transaction

Anything that goes wrong ends the report `failed` with the reason; nothing half-written is kept. A
report caught mid-way by a restart is queued again when the worker starts.

The two stages are passed in (`Stages`): this ticket builds the loop and its statuses; the real
stages come with OMNI-1303 and OMNI-1304. Until then the default stages say so and the report fails
with that message, rather than inventing evidence. Raw SQL over the tables `query` owns, as `pfm` does.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Protocol

from omnisight_common.reports import ReportStatus
from sqlalchemy import Engine, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql.expression import bindparam

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Job:
    report_id: int
    # None for a manual incident (OMNI-1405): the report holds it.
    alert_id: int | None


@dataclass(frozen=True)
class Evidence:
    """One kept frame (Algorithm 6 line 10). `report_citations` stores the first six; the rest are for the
    writing stage (which frame to show the model, in which bin)."""

    cite_id: str
    segment_id: int | None
    camera_id: int | None
    video_id: int | None
    timestamp_s: float
    rank: int
    bin: int = 0
    frame_path: str | None = None
    thumb_path: str | None = None
    score: float | None = None
    # Its time on the site's clock (OMNI-1405): `timestamp_s` plus its member's offset; `timestamp_s` with no site.
    site_t: float | None = None


@dataclass
class Gathered:
    """What the evidence stage returns: the kept frames in time order, and how they were found (stored with the
    report under `generation.evidence`, as D-74 asks: `Q_text`, `R`, the weights, `N`...)."""

    evidence: list[Evidence]
    info: dict = field(default_factory=dict)


@dataclass
class Written:
    """What the writing stage returns (line 11)."""

    narrative: str
    # [{"t": seconds, "text": "...", "citation_ids": [...]}, ...], in time order.
    timeline: list[dict]
    model: str
    generation: dict = field(default_factory=dict)
    # One line naming what happened, with its citations (OMNI-1402, D-75); None when the answer has none.
    headline: str | None = None


class StageNotBuilt(RuntimeError):
    """A stage that a later ticket builds; the report fails with this message."""


class Stages(Protocol):
    """Each stage gets the engine, not an open connection: the writing stage waits on the model for a long
    time, and must not hold a transaction open meanwhile."""

    def gather(self, engine: Engine, job: Job) -> Gathered: ...

    def write(self, engine: Engine, job: Job, evidence: list[Evidence]) -> Written: ...


class NotBuiltStages:
    """The stages before OMNI-1303 and OMNI-1304 exist."""

    def gather(self, engine: Engine, job: Job) -> Gathered:
        raise StageNotBuilt("evidence retrieval is not built yet (OMNI-1303)")

    def write(self, engine: Engine, job: Job, evidence: list[Evidence]) -> Written:
        raise StageNotBuilt("the narrative is not built yet (OMNI-1304)")


CLAIM = text("""
    UPDATE reports SET status = 'gathering_evidence'
    WHERE id = (SELECT id FROM reports WHERE status = 'queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED)
    RETURNING id, alert_id
""")
TO_WRITING = text("UPDATE reports SET status = 'writing' WHERE id = :id AND status = 'gathering_evidence'")
CITE = text("""
    INSERT INTO report_citations (report_id, cite_id, segment_id, camera_id, video_id, timestamp_s, rank)
    VALUES (:report_id, :cite_id, :segment_id, :camera_id, :video_id, :timestamp_s, :rank)
""")
DONE = text("""
    UPDATE reports SET status = 'done', narrative = :narrative, timeline = :timeline, model = :model,
                       generation = :generation, headline = :headline, finished_at = now()
    WHERE id = :id
""").bindparams(bindparam("timeline", type_=JSONB), bindparam("generation", type_=JSONB))
FAILED = text("""
    UPDATE reports SET status = 'failed', error = :error, finished_at = now()
    WHERE id = :id AND status IN ('queued', 'gathering_evidence', 'writing')
""")
REQUEUE = text("""
    UPDATE reports SET status = 'queued' WHERE status IN ('gathering_evidence', 'writing') RETURNING id
""")


@dataclass
class Worker:
    engine: Engine
    stages: Stages

    def recover(self) -> list[int]:
        """Queue again every report a previous run left mid-way (one worker: none of them is running now)."""
        with self.engine.begin() as conn:
            ids = [row.id for row in conn.execute(REQUEUE)]
        if ids:
            log.info("queued again after a restart: reports %s", ids)
        return ids

    def claim(self) -> Job | None:
        with self.engine.begin() as conn:
            row = conn.execute(CLAIM).first()
        return None if row is None else Job(report_id=row.id, alert_id=row.alert_id)

    def run_one(self) -> tuple[Job, ReportStatus] | None:
        """Write the oldest queued report; None if there is none. Returns the status it ended in."""
        job = self.claim()
        if job is None:
            return None
        started = time.perf_counter()
        try:
            gathered = self.stages.gather(self.engine, job)
            evidence = gathered.evidence
            with self.engine.begin() as conn:
                conn.execute(TO_WRITING, {"id": job.report_id})
            written = self.stages.write(self.engine, job, evidence)
            generation = {**written.generation, "evidence": gathered.info,
                          "seconds": round(time.perf_counter() - started, 2)}
            with self.engine.begin() as conn:
                for e in evidence:
                    conn.execute(CITE, {"report_id": job.report_id, "cite_id": e.cite_id, "segment_id": e.segment_id,
                                        "camera_id": e.camera_id, "video_id": e.video_id,
                                        "timestamp_s": e.timestamp_s, "rank": e.rank})
                conn.execute(DONE, {"id": job.report_id, "narrative": written.narrative, "timeline": written.timeline,
                                    "model": written.model, "generation": generation,
                                    "headline": written.headline})
        except Exception as exc:  # any failure ends the report, with its reason, and the loop goes on
            reason = str(exc) or type(exc).__name__
            if not isinstance(exc, StageNotBuilt):
                log.exception("report %s failed", job.report_id)
            with self.engine.begin() as conn:
                conn.execute(FAILED, {"id": job.report_id, "error": reason})
            log.info("report %s failed: %s", job.report_id, reason)
            return job, ReportStatus.FAILED
        log.info("report %s done in %.1f s", job.report_id, generation["seconds"])
        return job, ReportStatus.DONE

    def run_forever(self, interval_s: float, stop: threading.Event) -> None:
        self.recover()
        while not stop.is_set():
            try:
                if self.run_one() is not None:
                    continue  # another may be waiting
            except Exception:  # the database away for a moment: try again on the next pass
                log.exception("reporter pass failed")
            stop.wait(interval_s)
