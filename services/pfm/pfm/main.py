"""The PFM service: the rule detector (OMNI-908) and the served forecaster (OMNI-910).

No host port (like ingestion): nothing outside the Docker network reaches it.

The forecaster is loaded **once**, when the module is imported (`pfm.forecaster`). Without a checkpoint the service
still runs the rules, `/health` says why the model is not loaded, and `/predict` answers 503.
"""

import logging
import threading
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from qdrant_client import QdrantClient
from sqlalchemy import create_engine

from pfm.detector import Detector
from pfm.forecaster import Forecaster, NoClipVector, NoModelForDomain
from pfm.settings import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger(__name__)

engine = create_engine(settings.database_url, pool_pre_ping=True)
detector = Detector(
    engine,
    lookback_s=settings.rules_lookback_s,
    max_gap_s=settings.rules_max_gap_s,
    quiet_s=settings.rules_quiet_s,
    max_history_s=settings.rules_max_history_s,
    tz=ZoneInfo(settings.rules_timezone),
)

forecaster: Forecaster | None = None
model_reason: str | None = None
try:
    forecaster = Forecaster.load(Path(settings.pfm_model_dir))
    log.info("forecaster %s loaded, θ %s", forecaster.run_id, forecaster.thresholds)
except FileNotFoundError as exc:
    model_reason = f"no checkpoint ({exc}): rules only"
    log.warning(model_reason)

qdrant = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port, timeout=settings.qdrant_timeout_s)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop = threading.Event()
    worker = threading.Thread(
        target=detector.run_forever, args=(settings.rules_interval_s, stop), name="rule-detector", daemon=True
    )
    worker.start()
    yield
    stop.set()
    worker.join(timeout=10)


app = FastAPI(title="omnisight-pfm", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    model = (
        {"loaded": False, "reason": model_reason}
        if forecaster is None
        else {"loaded": True, "model_run_id": forecaster.run_id, "thresholds": forecaster.thresholds}
    )
    return {
        "status": "ok" if detector.last_error is None else "degraded",
        "rules": {
            "running": True,
            "interval_s": settings.rules_interval_s,
            "last_look_at": detector.last_look_at,
            "alerts_raised": detector.raised,
            "error": detector.last_error,
        },
        "model": model,
    }


@app.get("/predict/{segment_id}")
def predict(segment_id: int) -> dict:
    """The forecast at a stored segment (OMNI-910): `{event_coming, score, theta, domain, model_run_id}`."""
    if forecaster is None:
        raise HTTPException(503, model_reason)
    try:
        return asdict(forecaster.forecast(qdrant, settings.clip_collection, segment_id))
    except NoClipVector:
        raise HTTPException(404, f"segment {segment_id} has no clip vector") from None
    except NoModelForDomain as exc:
        raise HTTPException(422, f"no model for the footage's domain {exc.args[0]!r}") from None
