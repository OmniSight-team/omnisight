"""OMNI-1105: write `services/query/app/sm5_result.json`, the file `GET /metrics/sm5` serves, from SM-5's held-out
record (`results/sm5_heldout.json`, OMNI-1104, D-71). It copies numbers; it measures nothing.

One row per seed (transfer seed `s` against scratch seed `s`, each run's held-out within-window AUC) and one row with
`seed: null`: the means over the seeds, the lift D-71 judges, and whether it passes. `lift_pct` is
(transfer − scratch) / scratch × 100. `budget` is the arms' training budget (the slice and the steps).

    uv run python scripts/write_sm5_result.py                       # from G:/My Drive/omnisight/results
    uv run python scripts/write_sm5_result.py --record "<path to sm5_heldout.json>"
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = Path("G:/My Drive/omnisight/results/sm5_heldout.json")
OUT = ROOT / "services" / "query" / "app" / "sm5_result.json"
DOMAIN = "surveillance"  # held-out UCF-Crime; the source is traffic (CCD), D-71
BUDGET_KEYS = ("slice_videos", "slice_event_videos", "slice_samples", "epochs", "steps")


def rows(record: dict) -> list[dict]:
    budget = {k: int(record["budget"][k]) for k in BUDGET_KEYS}
    auc = {}
    for rid, run in record["runs"].items():
        if run["part"] in ("transfer", "scratch"):
            auc[run["part"], run["seed"]] = record["measures_ucf_crime"][rid]["all"]["within_window_auc"]
    seeds = sorted({s for part, s in auc if (("transfer", s) in auc and ("scratch", s) in auc)})
    out = [{"held_out_domain": DOMAIN, "transfer_acc": auc["transfer", s], "scratch_acc": auc["scratch", s],
            "lift_pct": 100.0 * (auc["transfer", s] - auc["scratch", s]) / auc["scratch", s], "budget": budget,
            "seed": s, "passes": None} for s in seeds]
    sm5 = record["sm5"]
    out.append({"held_out_domain": DOMAIN, "transfer_acc": sm5["mean"]["transfer"], "scratch_acc": sm5["mean"]["scratch"],
                "lift_pct": sm5["lift_pct"], "budget": budget, "seed": None, "passes": sm5["passes"]})
    return out


def main() -> int:
    args = sys.argv[1:]
    path = Path(args[args.index("--record") + 1]) if "--record" in args else RECORD
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("split") != "held_out":
        raise SystemExit(f"{path} is not the held-out record (split {record.get('split')!r})")
    result = {"measure": "within_window_auc", "measured_at": "2026-12-11T00:00:00+00:00", "commit": record["commit"],
              "rows": rows(record)}
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\r\n")  # CRLF, as sm1_result.json
    for r in result["rows"]:
        print(r["seed"], round(r["transfer_acc"], 4), round(r["scratch_acc"], 4), f"{r['lift_pct']:+.1f}%", r["passes"])
    print(OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
