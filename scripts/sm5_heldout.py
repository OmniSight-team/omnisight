"""OMNI-1104 (D-71): SM-5's lift and TC-5's rows on held-out, measured once. Nothing is refit: each run's `θ_d` is
its validation one.

- **`lift`** (SM-5, D-71): the seeds' mean within-window AUC of transfer against scratch. `lift_pct` =
  (mean transfer − mean scratch) / mean scratch × 100; **passes** if it is ≥ 10 **and** the difference is larger
  than the larger seed spread (best minus worst seed of each arm)
- **`window_rows`** (TC-5): one row per window: its within-window AUC (an event window: D-65's `close` seconds
  against its `far` ones; a normal window: the same with time back from its end, the flat-line check), whether it
  warned (`1 − p(Normal) ≥ θ_d` at any second, D-65's rule), an event window's lead time (the `τ` of its first
  warning) and ceiling (the `τ` of its first second), a normal window's false positive. `None` where a window has
  no `close` or no `far` second
- **`add_gain`**: each UCF-Crime row's transfer gain: the window's within-window AUC, mean over the transfer seeds,
  minus the same over the scratch seeds (the windows are the same in every run)

Run from `notebooks/sm5_heldout_gpu.ipynb`. Tests: `uv run pytest scripts/tests/test_sm5_heldout.py`.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pfm_measures
from train_pfm import Data

TARGET_PCT = 10.0  # D-71


def lift(transfer: list[float], scratch: list[float]) -> dict:
    """D-71's rule on each seed's within-window AUC (a failed seed is left out before calling)."""
    if not transfer or not scratch:
        raise ValueError("both arms need at least one seed")
    mean = {"transfer": float(np.mean(transfer)), "scratch": float(np.mean(scratch))}
    spread = {"transfer": float(max(transfer) - min(transfer)), "scratch": float(max(scratch) - min(scratch))}
    diff, margin = mean["transfer"] - mean["scratch"], max(spread.values())
    pct = 100.0 * diff / mean["scratch"]
    return {"mean": mean, "spread": spread, "seeds": {"transfer": len(transfer), "scratch": len(scratch)},
            "difference": diff, "lift_pct": pct, "margin": margin, "beyond_spread": diff > margin,
            "meets_target": pct >= TARGET_PCT, "passes": diff > margin and pct >= TARGET_PCT}


def _windows(data: Data):
    """Each window in first-seen order: its key, rows in time order, and whether it is an event window."""
    for w in dict.fromkeys(data.window):
        rows = np.flatnonzero(data.window == w)
        rows = rows[np.argsort(data.t_s[rows], kind="stable")]
        kinds = set((data.y[rows] != 0).tolist())
        if len(kinds) > 1:
            raise ValueError(f"window {w} mixes event and normal samples")
        yield w, rows, kinds.pop()


def window_auc(data: Data, p: np.ndarray) -> dict[str, float | None]:
    """Per window: its within-window AUC (event) or flat-line value (normal), `None` if it lacks a part."""
    r, score, out = pfm_measures.RANGES[data.domain], 1.0 - p[:, 0], {}
    for w, rows, event in _windows(data):
        near, early = pfm_measures._parts(data, rows, event, r["close"], r["far"])
        out[w] = pfm_measures._higher(score[near], score[early]) if len(near) and len(early) else None
    return out


def window_rows(data: Data, p: np.ndarray, theta: float, model: str) -> list[dict]:
    """TC-5: a row per window of `data` (the module docstring)."""
    score, auc, out = 1.0 - p[:, 0], window_auc(data, p), []
    warns = score >= theta
    for w, rows, event in _windows(data):
        clip, length = w.rsplit("|", 1)
        hit = rows[warns[rows]]
        row = {"model": model, "domain": data.domain, "clip_key": clip, "length_s": length or "clip",
               "kind": "event" if event else "normal", "samples": len(rows),
               "within_window_auc": auc[w] if event else None, "flat_line": None if event else auc[w],
               "warned": bool(len(hit)), "theta": theta, "max_score": float(score[rows].max())}
        if event:
            row.update({"lead_s": float(data.tau[hit[0]]) if len(hit) else None,
                        "ceiling_s": float(data.tau[rows[0]])})
        else:
            row["false_positive"] = bool(len(hit))
        out.append(row)
    return out


def add_gain(rows: list[dict], transfer: list[dict[str, float | None]], scratch: list[dict[str, float | None]]) -> None:
    """Set each event row's `transfer_gain` (in place): mean of `transfer`'s window AUCs minus mean of `scratch`'s
    (`window_auc` of each seed), over the seeds where the window has one; `None` if either arm has none."""
    def mean(per_seed, key):
        values = [s[key] for s in per_seed if s.get(key) is not None]
        return float(np.mean(values)) if values else None
    for row in rows:
        if row["kind"] != "event":
            row["transfer_gain"] = None
            continue
        key = f"{row['clip_key']}|{'' if row['length_s'] == 'clip' else row['length_s']}"
        t, s = mean(transfer, key), mean(scratch, key)
        row["transfer_gain"] = None if t is None or s is None else t - s


def by_length(rows: list[dict]) -> dict[str, dict]:
    """TC-5's summary per window length (and domain): within-window AUC (mean over the event windows that have
    one), flat-line, lead time (mean over warned event windows), detection, false-positive rate, transfer gain."""
    out = {}
    for key in dict.fromkeys((r["domain"], r["length_s"]) for r in rows):
        part = [r for r in rows if (r["domain"], r["length_s"]) == key]
        ev, no = [r for r in part if r["kind"] == "event"], [r for r in part if r["kind"] == "normal"]
        def mean(values):
            values = [v for v in values if v is not None]
            return (float(np.mean(values)) if values else None), len(values)
        auc, n_auc = mean(r["within_window_auc"] for r in ev)
        flat, n_flat = mean(r["flat_line"] for r in no)
        lead, warned = mean(r["lead_s"] for r in ev)
        gain, n_gain = mean(r.get("transfer_gain") for r in ev)
        out[f"{key[0]} {key[1]}"] = {
            "event_windows": len(ev), "normal_windows": len(no), "within_window_auc": auc, "auc_windows": n_auc,
            "flat_line": flat, "flat_windows": n_flat, "lead_s": lead, "warned_windows": warned,
            "detection_rate": warned / len(ev) if ev else None,
            "false_positive_rate": float(np.mean([r["false_positive"] for r in no])) if no else None,
            "transfer_gain": gain, "gain_windows": n_gain}
    return out
