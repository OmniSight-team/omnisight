"""OMNI-910: the served forecaster: the window it reads (D-68), its score, and the answer `/predict` gives."""

import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from pfm.forecaster import HEADS, Forecaster, NoClipVector, NoModelForDomain, grid_window
from pfm.model import PFM, Config


def test_grid_window_takes_the_latest_frame_of_each_step_and_stops_at_a_gap():
    # Frames every 0.5 s from 0 to 10 s, then none in (6, 7], ids = time × 10.
    times = [k / 2 for k in range(21) if not 6 < k / 2 <= 7]
    points = [(s, int(s * 10)) for s in times]
    assert grid_window(points, 10.0, 1.0, 30) == [80, 90, 100]  # 10, 9, 8; 7 has nothing in (6, 7]
    assert grid_window(points, 5.0, 1.0, 30) == [0, 10, 20, 30, 40, 50]  # back to the footage's start
    assert grid_window(points, 5.0, 1.0, 3) == [30, 40, 50]  # at most `count` points
    assert grid_window(points, 5.0, 0.5, 4) == [35, 40, 45, 50]
    # A grid point between frames takes the latest one before it, never one after it.
    assert grid_window([(0.2, 1), (1.4, 2), (2.6, 3)], 3.0, 1.0, 5) == [1, 2, 3]
    assert grid_window([(0.2, 1)], 3.0, 1.0, 5) == []


def _model(tmp_path, **over) -> tuple[PFM, dict]:
    torch.manual_seed(0)
    config = Config(input_dim=8, domains=["ccd", "ucf_crime"], width=16, layers=1, heads=2, ff=32,
                    input="minus_first", labels="event", **over)
    model = PFM(config).eval()
    torch.save({"config": config.to_dict(), "model": model.state_dict(), "epoch": 3}, tmp_path / "model.pt")
    run = {"run_id": "pfm-test", "thresholds": {"ucf_crime": 0.5, "ccd": 0.25}}
    (tmp_path / "run.json").write_text(json.dumps(run), encoding="utf-8")
    return model, run


def test_load_and_score_match_the_model_as_trained(tmp_path):
    model, _ = _model(tmp_path)
    f = Forecaster.load(tmp_path)
    assert f.run_id == "pfm-test" and f.thresholds == {"ucf_crime": 0.5, "ccd": 0.25}
    x = np.random.default_rng(1).normal(size=(7, 8)).astype(np.float32)
    # Training's batches pad every window to `max_length` with a mask; one window alone needs none.
    padded = torch.zeros(1, model.config.max_length, 8)
    padded[0, :7] = torch.from_numpy(x)
    mask = torch.zeros(1, model.config.max_length, dtype=torch.bool)
    mask[0, :7] = True
    with torch.no_grad():
        logits, _ = model(padded, mask, "ucf_crime")
    expected = 1 - torch.softmax(logits, -1)[0, 0].item()
    assert f.score(x, "ucf_crime") == pytest.approx(expected, abs=1e-5)


def test_no_checkpoint_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        Forecaster.load(tmp_path)


class FakeQdrant:
    """`retrieve` and `scroll` over points `{id: (payload, vector)}`, filtering on footage and the time range."""

    def __init__(self, points):
        self.points = points

    def retrieve(self, _collection, ids, with_payload=True, with_vectors=False):
        return [SimpleNamespace(id=i, payload=self.points[i][0], vector=self.points[i][1]) for i in ids if i in self.points]

    def scroll(self, _collection, scroll_filter, limit, offset, with_payload, with_vectors):
        footage, span = scroll_filter.must[0].match.value, scroll_filter.must[1].range
        hits = [SimpleNamespace(id=i, payload=p, vector=v) for i, (p, v) in sorted(self.points.items())
                if p["footage"] == footage and span.gt < p["timestamp_s"] <= span.lte]
        start = offset or 0
        return hits[start:start + limit], (start + limit if start + limit < len(hits) else None)


def _points(domain, footage="video:1", times=range(40), id0=0):
    rng = np.random.default_rng(2)
    return {id0 + k: ({"footage": footage, "timestamp_s": float(s), "domain": domain}, list(rng.normal(size=8)))
            for k, s in enumerate(times)}


def test_forecast_reads_the_domains_window_and_compares_with_its_theta(tmp_path):
    _model(tmp_path)
    f = Forecaster.load(tmp_path)
    points = {**_points("surveillance"), **_points("surveillance", footage="video:2", id0=100)}
    q = FakeQdrant(points)
    got = f.forecast(q, "clip_vectors", 39)
    assert got.vectors == HEADS["surveillance"].points == 30  # the last 30 s at 1 s, not the other video's
    expected = f.score(np.array([points[i][1] for i in range(10, 40)]), "ucf_crime")
    assert got.score == pytest.approx(expected)
    assert (got.domain, got.theta, got.model_run_id) == ("crime", 0.5, "pfm-test")
    assert got.event_coming == (got.score >= 0.5)
    assert f.forecast(q, "clip_vectors", 5).vectors == 6  # the footage's start

    traffic = FakeQdrant(_points("traffic", times=[k / 2 for k in range(40)]))
    got = f.forecast(traffic, "clip_vectors", 39)
    assert (got.domain, got.theta, got.vectors) == ("crash", 0.25, 10)  # the last 5 s at 0.5 s


def test_forecast_refuses_a_segment_without_a_vector_or_a_domain_without_a_model(tmp_path):
    _model(tmp_path)
    f = Forecaster.load(tmp_path)
    with pytest.raises(NoClipVector):
        f.forecast(FakeQdrant(_points("surveillance")), "clip_vectors", 999)
    with pytest.raises(NoModelForDomain):
        f.forecast(FakeQdrant(_points("sports")), "clip_vectors", 3)
