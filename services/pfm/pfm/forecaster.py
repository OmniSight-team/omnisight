"""OMNI-910: the served forecaster, `pfm-v5a-s1-e14` (D-65's rule, OMNI-X22), and how it reads a window (D-68).

**Loaded once** at start from `models/trained/pfm/` (`scripts/pfm_runs.py download`): `model.pt` and its `run.json`,
which gives `model_run_id` and the validation thresholds `θ_d` (D-65). No checkpoint: `load` raises
`FileNotFoundError` and the service runs the rules alone.

**The forecast** for a segment: `score = 1 − p(Normal)` from the footage's domain head; `event_coming` when
`score ≥ θ_d` (D-65, K-37). No event type (the head answers event or Normal, D-62) and no time until the event
(`Δt` is not learned, `results.md` X22).

**The window (D-68).** Training read clip vectors on a fixed grid (D-54): UCF-Crime every 1 s, CCD every 0.5 s, from
the window's start (D-55). Stored footage has a clip vector per kept frame (Algorithm 2), not per grid point. So the
window is built back from the segment's time `t`: grid points `t, t − step, ...`, at most `window_s / step` of them,
each taking the latest kept frame in `(g − step, g]`; the window stops at the first grid point with no frame (a gap
in the footage), or at the footage's start, as a shortened training window does. UCF-Crime reads the last 30 s (30
points), CCD the last 5 s (10 points, the most a CCD sample has).
"""

import json
import math
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from omnisight_common import Domain
from qdrant_client import QdrantClient, models

from pfm.model import PFM, Config

CHECKPOINT, RECORD = "model.pt", "run.json"
# A grid point and a frame at "the same" time: timestamps are stored to the microsecond.
EPS = 1e-6


@dataclass(frozen=True)
class Head:
    """How one footage domain is served: the model's head, the word shown, and the window (D-68)."""

    head: str  # the model's domain (`ucf_crime`, `ccd`)
    event: str  # what is coming, as shown (`crime`, `crash`)
    step_s: float
    window_s: float

    @property
    def points(self) -> int:
        return int(round(self.window_s / self.step_s))


# Sports has no model (slice 10 trains surveillance and traffic only).
HEADS = {
    Domain.SURVEILLANCE: Head("ucf_crime", "crime", step_s=1.0, window_s=30.0),
    Domain.TRAFFIC: Head("ccd", "crash", step_s=0.5, window_s=5.0),
}


class NoClipVector(LookupError):
    """The segment has no clip vector (not encoded, or not admitted)."""


class NoModelForDomain(LookupError):
    """The footage's domain has no head."""


@dataclass(frozen=True)
class Forecast:
    segment_id: int
    event_coming: bool
    score: float
    theta: float
    domain: str  # `crime` or `crash`
    model_run_id: str
    vectors: int  # how many grid points the window had


def grid_window(points: list[tuple[float, int]], t: float, step_s: float, count: int) -> list[int]:
    """D-68: the ids of the window ending at `t`, oldest first. `points` are the footage's `(timestamp_s, id)`
    (any order); grid point `g = t - k·step` takes the latest one in `(g - step, g]`. Stops at the first miss."""
    points = sorted(points)
    return _grid(points, [p[0] for p in points], t, step_s, count)


def _grid(points: list[tuple[float, int]], times: list[float], t: float, step_s: float, count: int) -> list[int]:
    """`grid_window` on points already sorted by time (`times` their times)."""
    chosen = []
    for k in range(count):
        g = t - k * step_s
        i = bisect_right(times, g + EPS) - 1
        if i < 0 or times[i] <= g - step_s + EPS:
            break
        chosen.append(points[i][1])
    return chosen[::-1]


class Forecaster:
    def __init__(self, model: PFM, run: dict) -> None:
        self.model, self.run = model.eval(), run
        self.run_id: str = run["run_id"]
        self.thresholds: dict[str, float] = {d: float(v) for d, v in run["thresholds"].items()}

    @classmethod
    def load(cls, folder: Path) -> "Forecaster":
        """The checkpoint and its record from `folder`, on the CPU; `FileNotFoundError` if either is missing."""
        checkpoint, record = folder / CHECKPOINT, folder / RECORD
        for path in (checkpoint, record):
            if not path.is_file():
                raise FileNotFoundError(path)
        run = json.loads(record.read_text(encoding="utf-8"))
        state = torch.load(checkpoint, map_location="cpu", weights_only=False)
        model = PFM(Config(**state["config"]))
        model.load_state_dict(state["model"])
        return cls(model, run)

    @torch.no_grad()
    def score(self, vectors: np.ndarray, head: str) -> float:
        """`1 − p(Normal)` for one window of clip vectors `(n, dim)`, oldest first."""
        x = torch.from_numpy(np.asarray(vectors, np.float32)).unsqueeze(0)
        mask = torch.ones(x.shape[:2], dtype=torch.bool)
        logits, _ = self.model(x, mask, head)
        return float(1.0 - torch.softmax(logits.float(), dim=-1)[0, 0])

    @torch.no_grad()
    def scores(self, points: list[tuple[float, int, list[float]]], serve: Head, ids,
               batch: int = 256) -> dict[int, tuple[float, float]]:
        """`(1 − p(Normal), Δt)` at each of `ids`, each with its D-68 window over `points` (`(timestamp_s, id, vector)`
        of one footage, any order, holding at least each window's span). Windows batched, padded with a mask.
        `Δt` is the head's estimate in seconds (OMNI-912; not learned better than the mean, X22)."""
        points = sorted(points, key=lambda p: (p[0], p[1]))
        keyed = [(p[0], p[1]) for p in points]
        times = [p[0] for p in points]
        vector = {p[1]: p[2] for p in points}
        at = {p[1]: p[0] for p in points}
        wanted = [i for i in ids if i in at]
        windows = {i: _grid(keyed, times, at[i], serve.step_s, serve.points) for i in wanted}
        out = {}
        for start in range(0, len(wanted), batch):
            part = [i for i in wanted[start:start + batch] if windows[i]]
            if not part:
                continue
            length = max(len(windows[i]) for i in part)
            x = np.zeros((len(part), length, len(vector[part[0]])), np.float32)
            mask = np.zeros((len(part), length), bool)
            for row, i in enumerate(part):
                w = windows[i]
                x[row, :len(w)] = [vector[j] for j in w]
                mask[row, :len(w)] = True
            logits, dt = self.model(torch.from_numpy(x), torch.from_numpy(mask), serve.head)
            p_normal = torch.softmax(logits.float(), dim=-1)[:, 0].numpy()
            out.update({i: (float(1.0 - p), float(d)) for i, p, d in zip(part, p_normal, dt.float().numpy())})
        return out

    def forecast(self, client: QdrantClient, collection: str, segment_id: int) -> Forecast:
        """The forecast at a stored segment, its window read from Qdrant's clip vectors (D-68)."""
        found = client.retrieve(collection, ids=[segment_id], with_payload=["footage", "timestamp_s", "domain"])
        if not found:
            raise NoClipVector(segment_id)
        payload = found[0].payload or {}
        serve = HEADS.get(payload.get("domain"))  # a StrEnum key matches its string
        if serve is None or serve.head not in self.thresholds:
            raise NoModelForDomain(payload.get("domain"))
        t = float(payload["timestamp_s"])
        span = models.Filter(must=[
            models.FieldCondition(key="footage", match=models.MatchValue(value=payload["footage"])),
            models.FieldCondition(key="timestamp_s", range=models.Range(gt=t - serve.window_s - serve.step_s,
                                                                         lte=t + EPS)),
        ])
        vectors, times, offset = {}, [], None
        while True:
            page, offset = client.scroll(collection, scroll_filter=span, limit=256, offset=offset,
                                         with_payload=["timestamp_s"], with_vectors=True)
            for p in page:
                vectors[int(p.id)] = p.vector
                times.append((float(p.payload["timestamp_s"]), int(p.id)))
            if offset is None:
                break
        ids = grid_window(times, t, serve.step_s, serve.points)
        if not ids:
            raise NoClipVector(segment_id)
        s = self.score(np.array([vectors[i] for i in ids]), serve.head)
        if math.isnan(s):
            raise ValueError(f"segment {segment_id}: the score is NaN")
        theta = self.thresholds[serve.head]
        return Forecast(segment_id, s >= theta, s, theta, serve.event, self.run_id, len(ids))
