"""The reporter service (slice 13): `python -m reporter`. No port: it reads the database and Qdrant, asks
ai-workers for text vectors, and writes the reports.

The evidence stage is Algorithm 6 lines 1-10 (OMNI-1303); the writing stage is line 11 and the grounding check
(OMNI-1304), through the vision-language model `VLM_BACKEND` names.
"""

import logging
import signal
import threading
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from qdrant_client import QdrantClient
from sqlalchemy import Engine, create_engine

from reporter.evidence import BIN_S, AiWorkersEncoder, Collections, EvidenceStage
from reporter.narrative import NarrativeStage, backend_from
from reporter.settings import settings
from reporter.worker import Evidence, Gathered, Job, Worker, Written

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("reporter")


@dataclass
class Pipeline:
    """The evidence (OMNI-1303), then the narrative (OMNI-1304)."""

    evidence: EvidenceStage
    narrative: NarrativeStage

    def gather(self, engine: Engine, job: Job) -> Gathered:
        return self.evidence.gather(engine, job)

    def write(self, engine: Engine, job: Job, evidence: list[Evidence]) -> Written:
        return self.narrative.write(engine, job, evidence)


def main() -> None:
    stop = threading.Event()
    # `docker compose stop` sends SIGTERM: finish the pass, then leave. A report caught mid-way is queued again
    # at the next start (`Worker.recover`).
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    collections = Collections(
        frame=settings.frame_collection, clip=settings.clip_collection,
        frame_model=settings.frame_model_id, frame_revision=settings.frame_model_revision,
        clip_model=settings.clip_model_id, clip_revision=settings.clip_model_revision,
    )
    qdrant = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port, timeout=settings.qdrant_timeout_s)
    encoder = AiWorkersEncoder(settings.ai_workers_base_url, settings.ai_workers_timeout_s, collections)
    backend = backend_from(settings)
    stages = Pipeline(EvidenceStage(qdrant, encoder, collections, ZoneInfo(settings.report_timezone)),
                      NarrativeStage(backend, BIN_S))
    worker = Worker(create_engine(settings.database_url, pool_pre_ping=True), stages)
    log.info("reporter started (model: %s, %s), looking for queued reports every %.1f s",
             backend.name, backend.model, settings.poll_interval_s)
    worker.run_forever(settings.poll_interval_s, stop)


if __name__ == "__main__":
    main()
