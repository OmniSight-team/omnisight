"""The reporter service (slice 13): `python -m reporter`. No port: it only reads and writes the database.

The stages are the not-built ones until OMNI-1303 (evidence) and OMNI-1304 (the narrative): a
report asked for now ends `failed` with the message naming the ticket that builds the missing stage.
"""

import logging
import signal
import threading

from sqlalchemy import create_engine

from reporter.settings import settings
from reporter.worker import NotBuiltStages, Worker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("reporter")


def main() -> None:
    stop = threading.Event()
    # `docker compose stop` sends SIGTERM: finish the pass, then leave. A report caught mid-way is queued again
    # at the next start (`Worker.recover`).
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    worker = Worker(create_engine(settings.database_url, pool_pre_ping=True), NotBuiltStages())
    log.info("reporter started, looking for queued reports every %.1f s", settings.poll_interval_s)
    worker.run_forever(settings.poll_interval_s, stop)


if __name__ == "__main__":
    main()
