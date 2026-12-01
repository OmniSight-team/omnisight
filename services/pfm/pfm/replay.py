"""OMNI-919: live replay. A stored clip's vectors are fed to the forecaster in step with a stream's clock.

The laptop has no GPU, so a camera gets no clip vectors (OMNI-X04 is the real fix). The held-out clips already
have theirs, made on Colab. `scripts/live_replay.py` streams the clip as a camera; this module, run in this
service's container, plays the same clip's vectors in step with that stream:

- at stream time `t` it has read only the clip vectors with `timestamp_s <= t` (the Qdrant filter says so; nothing
  later is ever fetched), so it knows what a GPU making the vectors live would know;
- each vector is scored with the same window (D-68), the same model and the same `θ_d` as the scorer (D-69), and
  the warning runs are the scorer's too (`warning_runs`);
- the first point of each run raises one model alert **for the replay camera**, at `t`, with its domain, score,
  expected time and severity (OMNI-911's rules). The alert points at the clip's frame (a stored segment of the
  video), so the Alerts page shows its thumbnail.

    docker compose exec -T pfm python -m pfm.replay <video_id> <camera_id>          # waits for "go" on stdin
    docker compose exec -T pfm python -m pfm.replay <video_id> <camera_id> --now    # starts the clock at once

Printed lines: `REPLAY_ALERT <id> t=<stream seconds> first=<point seconds>` per alert, `REPLAY_DONE ...` at the end.
"""

import argparse
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from qdrant_client import QdrantClient, models
from sqlalchemy import Engine, create_engine, text

from pfm.forecaster import HEADS, Forecaster, Head
from pfm.scorer import RAISE, severity, warning_runs
from pfm.settings import settings

log = logging.getLogger(__name__)

# The alert's reasoning ends with this, so the Alerts page and a reader can tell a replay from a live camera.
REPLAY_NOTE = "replay: vectors computed in advance on Colab"


@dataclass
class Replay:
    engine: Engine
    client: QdrantClient
    collection: str
    forecaster: Forecaster
    video_id: int
    camera_id: int
    footage: str = field(init=False)
    serve: Head | None = field(default=None, init=False)
    # id -> (timestamp_s, vector): only points up to the latest `step`'s `t`.
    points: dict[int, tuple[float, list[float]]] = field(default_factory=dict)
    scored: dict[int, tuple[float, float, float]] = field(default_factory=dict)  # id -> (t, score, Δt)
    seen_to: float = float("-inf")
    raised_runs: set[int] = field(default_factory=set)  # first point id of each run that has its alert

    def __post_init__(self) -> None:
        self.footage = f"video:{self.video_id}"

    def _read_up_to(self, t: float) -> None:
        """Clip vectors of the footage in `(seen_to, t]`: never a point after `t`."""
        must = [
            models.FieldCondition(key="footage", match=models.MatchValue(value=self.footage)),
            models.FieldCondition(key="timestamp_s", range=models.Range(gt=self.seen_to, lte=t)),
        ]
        offset = None
        while True:
            page, offset = self.client.scroll(self.collection, scroll_filter=models.Filter(must=must), limit=256,
                                              offset=offset, with_payload=["timestamp_s", "domain"], with_vectors=True)
            for p in page:
                self.points[int(p.id)] = (float(p.payload["timestamp_s"]), p.vector)
                if self.serve is None:
                    self.serve = HEADS.get(p.payload.get("domain"))
            if offset is None:
                break
        self.seen_to = t

    def step(self, t: float) -> list[int]:
        """The stream is at `t` seconds: read what has arrived, score it, raise the alerts of new runs. Returns the
        ids of the alerts raised."""
        self._read_up_to(t)
        if self.serve is None or self.serve.head not in self.forecaster.thresholds:
            return []
        new = [i for i in self.points if i not in self.scored]
        if new:
            got = self.forecaster.scores([(ts, i, v) for i, (ts, v) in self.points.items()], self.serve, new)
            self.scored.update({i: (self.points[i][0], s, dt) for i, (s, dt) in got.items()})
        theta = self.forecaster.thresholds[self.serve.head]
        raised = []
        for run in warning_runs([(ts, i, s) for i, (ts, s, _) in self.scored.items()], theta, self.serve.window_s):
            if run.first_id in self.raised_runs:
                continue
            expected = self.scored[run.first_id][2]
            with self.engine.begin() as conn:
                alert = conn.execute(RAISE, {
                    "camera": self.camera_id, "video": None, "segment": run.first_id,
                    "event_type": f"Event coming: {self.serve.event}", "confidence": run.score, "expected": expected,
                    "severity": severity(self.serve.event, run.score),
                    "reason": f"1 − p(Normal) {run.score:.3f} ≥ θ {theta:.4f}, Δt {expected:.1f} s "
                              f"({self.forecaster.run_id}); {REPLAY_NOTE}",
                }).scalar_one()
            self.raised_runs.add(run.first_id)
            raised.append(alert)
            print(f"REPLAY_ALERT {alert} t={t:.2f} first={run.first_t:.2f}", flush=True)
        return raised

    def last_point_s(self) -> float:
        """When the footage's last clip vector is (read once, before the clock starts: only to know when to stop)."""
        top = 0.0
        offset = None
        must = [models.FieldCondition(key="footage", match=models.MatchValue(value=self.footage))]
        while True:
            page, offset = self.client.scroll(self.collection, scroll_filter=models.Filter(must=must), limit=1000,
                                              offset=offset, with_payload=["timestamp_s"], with_vectors=False)
            top = max([top, *(float(p.payload["timestamp_s"]) for p in page)])
            if offset is None:
                return top

    def run(self, tick_s: float, end_s: float, clock=time.monotonic, sleep=time.sleep) -> None:
        """Step at `t = tick, 2·tick, ...` of the clock started now, until `end_s`."""
        start = clock()
        k = 1
        while k * tick_s <= end_s + tick_s:
            wait = start + k * tick_s - clock()
            if wait > 0:
                sleep(wait)
            self.step(k * tick_s)
            k += 1
        print(f"REPLAY_DONE alerts={len(self.raised_runs)} points={len(self.points)} end={end_s:.1f}", flush=True)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="pfm.replay", description=__doc__.split("\n\n")[0])
    parser.add_argument("video_id", type=int)
    parser.add_argument("camera_id", type=int)
    parser.add_argument("--tick", type=float, default=1.0, help="seconds between steps (default 1)")
    parser.add_argument("--now", action="store_true", help="start the clock at once, not on a line from stdin")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    forecaster = Forecaster.load(Path(settings.pfm_model_dir))
    client = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port, timeout=settings.qdrant_timeout_s)
    replay = Replay(create_engine(settings.database_url, pool_pre_ping=True), client, settings.clip_collection,
                    forecaster, args.video_id, args.camera_id)
    end = replay.last_point_s()
    if end <= 0:
        print(f"video {args.video_id} has no clip vectors", file=sys.stderr)
        return 1
    print(f"REPLAY_READY video={args.video_id} camera={args.camera_id} last_point={end:.1f}", flush=True)
    if not args.now:
        if sys.stdin.readline().strip() != "go":  # "go": the stream has reached the clip's first second
            print("REPLAY_CANCELLED: no go before stdin closed", flush=True)
            return 2  # an interrupted run must not play its vectors on its own
    replay.run(args.tick, end)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
