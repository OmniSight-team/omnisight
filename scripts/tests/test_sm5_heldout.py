"""OMNI-1104 (D-71): SM-5's lift rule and TC-5's window rows, on hand-made windows."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_load("pfm_model", ROOT / "scripts" / "pfm_model.py")
train_mod = _load("train_pfm", ROOT / "scripts" / "train_pfm.py")
measures_mod = _load("pfm_measures", ROOT / "scripts" / "pfm_measures.py")
sm5 = _load("sm5_heldout", ROOT / "scripts" / "sm5_heldout.py")


def _ucf():
    """UCF-Crime-like windows on a 1 s grid, `t_s` 0..29: event windows end 8 s before the event (τ = 37 - t),
    so `close` τ [8, 13) is t 25-29 and `far` τ [20, 30) is t 8-17. `e1|30` rises, `e2|60` falls, `e3|30` is too short
    for `far`; normal `n1|30` is flat, `n2|30` climbs."""
    samples = []
    def window(clip, length, event, ts):
        for t in ts:
            samples.append({"label": "Abuse" if event else "Normal", "tau_s": str(37.0 - t) if event else "",
                            "clip_key": clip, "nominal_length_s": length, "t_s": str(float(t)), "split": "held_out"})
    window("e1", "30", True, range(30))
    window("e2", "60", True, range(30))
    window("e3", "30", True, range(20, 30))
    window("n1", "30", False, range(30))
    window("n2", "30", False, range(30))
    data = train_mod.Data(None, samples, range(len(samples)), "ucf_crime").for_labels("event")
    score = np.zeros(len(samples))
    for i, s in enumerate(samples):
        t = float(s["t_s"])
        score[i] = {"e1": t / 30, "e2": 1 - t / 30, "e3": 0.9, "n1": 0.2, "n2": t / 40}[s["clip_key"]]
    p = np.c_[1 - score, score]
    return data, p


def test_the_lift_passes_only_at_ten_percent_and_beyond_the_larger_spread():
    ok = sm5.lift([0.66, 0.70, 0.68], [0.58, 0.60, 0.59])
    assert ok["difference"] == pytest.approx(0.09) and ok["lift_pct"] == pytest.approx(100 * 0.09 / 0.59)
    assert ok["margin"] == pytest.approx(0.04) and ok["passes"]
    small = sm5.lift([0.64, 0.65, 0.66], [0.60, 0.60, 0.60])  # beyond the spread, under 10%
    assert small["beyond_spread"] and not small["meets_target"] and not small["passes"]
    wide = sm5.lift([0.50, 0.90, 0.70], [0.55, 0.60, 0.57])  # over 10%, inside the spread
    assert wide["meets_target"] and not wide["beyond_spread"] and not wide["passes"]
    with pytest.raises(ValueError):
        sm5.lift([], [0.5])


def test_a_row_per_window_with_its_own_within_window_auc_lead_and_false_positive():
    data, p = _ucf()
    rows = {(r["clip_key"], r["length_s"]): r for r in sm5.window_rows(data, p, theta=0.85, model="m")}
    assert len(rows) == 5
    assert rows["e1", "30"]["within_window_auc"] == 1.0 and rows["e2", "60"]["within_window_auc"] == 0.0
    assert rows["e3", "30"]["within_window_auc"] is None  # no far second
    assert rows["n1", "30"]["flat_line"] == 0.5 and rows["n2", "30"]["flat_line"] == 1.0
    # e1 reaches 0.85 at t = 26 (26/30 = 0.867): τ = 11; e2 at t = 0..4 (1 - t/30 >= 0.85): τ = 37
    assert rows["e1", "30"]["lead_s"] == 11.0 and rows["e2", "60"]["lead_s"] == 37.0
    assert rows["e3", "30"]["lead_s"] == 17.0 and rows["e3", "30"]["ceiling_s"] == 17.0
    assert not rows["n1", "30"]["false_positive"] and not rows["n2", "30"]["false_positive"]  # n2 peaks at 0.725
    assert rows["e1", "30"]["model"] == "m" and rows["e1", "30"]["kind"] == "event"


def test_the_rows_average_to_the_same_numbers_as_pfm_measures():
    data, p = _ucf()
    rows = sm5.window_rows(data, p, theta=0.85, model="m")
    every = sm5.by_length([{**r, "length_s": "all"} for r in rows])["ucf_crime all"]
    m = measures_mod.measures(data, p, theta=0.85)
    assert every["within_window_auc"] == pytest.approx(m["within_window_auc"])
    assert every["flat_line"] == pytest.approx(m["flat_line"])
    assert every["lead_s"] == pytest.approx(m["mtta_s"]) and every["detection_rate"] == pytest.approx(m["detection_rate"])
    assert every["false_positive_rate"] == pytest.approx(m["false_alarm_windows"])
    per = sm5.by_length(rows)
    assert set(per) == {"ucf_crime 30", "ucf_crime 60"} and per["ucf_crime 60"]["event_windows"] == 1


def test_the_gain_is_transfer_minus_scratch_per_window_over_the_seeds_that_have_it():
    data, p = _ucf()
    rows = sm5.window_rows(data, p, theta=0.85, model="served")
    transfer = [{"e1|30": 0.8, "e2|60": 0.4}, {"e1|30": 0.6, "e2|60": None}]
    scratch = [{"e1|30": 0.5, "e2|60": 0.5}, {"e1|30": 0.5, "e2|60": 0.3}]
    sm5.add_gain(rows, transfer, scratch)
    gain = {(r["clip_key"], r["length_s"]): r["transfer_gain"] for r in rows}
    assert gain["e1", "30"] == pytest.approx(0.2) and gain["e2", "60"] == pytest.approx(0.0)
    assert gain["e3", "30"] is None and gain["n1", "30"] is None
    assert sm5.by_length(rows)["ucf_crime 30"]["transfer_gain"] == pytest.approx(0.2)


def test_window_auc_matches_the_rows_and_the_ccd_rows_have_no_length():
    data, p = _ucf()
    auc = sm5.window_auc(data, p)
    assert auc["e1|30"] == 1.0 and auc["e3|30"] is None and auc["n2|30"] == 1.0
    samples = [{"label": "Crash" if k else "Normal", "tau_s": str(5.0 - 0.5 * i) if k else "", "clip_key": f"c{k}",
                "nominal_length_s": "", "t_s": str(0.5 * i), "split": "held_out"} for k in (0, 1) for i in range(10)]
    ccd = train_mod.Data(None, samples, range(20), "ccd").for_labels("event")
    rows = sm5.window_rows(ccd, np.tile([0.9, 0.1], (20, 1)), theta=0.5, model="m")
    assert {r["length_s"] for r in rows} == {"clip"} and {r["domain"] for r in rows} == {"ccd"}
