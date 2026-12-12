"""OMNI-910: the served forecaster: the window it reads (D-68), its score, and the answer `/predict` gives."""

import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from pfm.forecaster import HEADS, Forecaster, Head, NoClipVector, NoModelForDomain, grid_window, head_file
from pfm.model import PFM, Config, backbone_digest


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


def _fake_head(f: Forecaster, path, digest=None, seed: int = 5) -> torch.nn.Linear:
    """A sports head (a linear layer on the backbone's width), saved as a new setting's head file."""
    torch.manual_seed(seed)
    layer = torch.nn.Linear(f.model.config.width, 3)
    head_file(path, layer, digest if digest is not None else backbone_digest(f.model))
    return layer


def _footage():
    return FakeQdrant({**_points("surveillance"), **_points("traffic", footage="video:2", id0=100,
                                                            times=[k / 2 for k in range(40)]),
                       **_points("sports", footage="video:3", id0=200)})


def test_a_new_setting_is_a_registry_entry_and_the_others_answer_exactly_as_before(tmp_path):
    """NFR-6b (OMNI-1105): a fake sports setting (its head, alarm line and window) added through the run's record;
    surveillance and traffic give bit-identical answers, and every existing weight is unchanged."""
    _model(tmp_path)
    before = Forecaster.load(tmp_path)
    q = _footage()
    old = {i: before.forecast(q, "clip_vectors", i) for i in (39, 20, 139, 110)}
    weights = {k: v.clone() for k, v in before.model.state_dict().items()}
    with pytest.raises(NoModelForDomain):
        before.forecast(q, "clip_vectors", 239)  # sports: no setting yet

    layer = _fake_head(before, tmp_path / "sports_head.pt")
    run = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    run["settings"] = [{"domain": "sports", "head": "sports_fake", "event": "goal", "step_s": 1.0, "window_s": 20.0,
                        "theta": 0.4, "file": "sports_head.pt"}]
    (tmp_path / "run.json").write_text(json.dumps(run), encoding="utf-8")
    after = Forecaster.load(tmp_path)

    for i, forecast in old.items():
        assert after.forecast(q, "clip_vectors", i) == forecast  # every field, the score bit for bit
    assert all(torch.equal(after.model.state_dict()[k], v) for k, v in weights.items())
    assert after.thresholds == {"ucf_crime": 0.5, "ccd": 0.25, "sports_fake": 0.4}
    goal = after.forecast(q, "clip_vectors", 239)
    assert (goal.domain, goal.theta, goal.vectors) == ("goal", 0.4, 20)  # its own word, alarm line and window
    with torch.no_grad():  # the score is the new head's on the shared backbone
        x = torch.tensor(np.array([q.points[i][1] for i in range(220, 240)]), dtype=torch.float32).unsqueeze(0)
        h = after.model.backbone_out(x, torch.ones(1, 20, dtype=torch.bool))
        expected = 1 - torch.softmax(layer(h)[:, :-1], -1)[0, 0].item()
    assert goal.score == pytest.approx(expected, abs=1e-6) and goal.event_coming == (goal.score >= 0.4)
    assert [r["domain"] for r in before.served()] == ["surveillance", "traffic"]
    assert after.served()[0] == {"domain": "sports", "event": "goal", "head": "sports_fake", "step_s": 1.0,
                                 "window_s": 20.0, "theta": 0.4}  # the page reads it from here (OMNI-1106)


def test_a_setting_never_replaces_another_and_a_head_from_another_backbone_is_refused(tmp_path):
    _model(tmp_path)
    f = Forecaster.load(tmp_path)
    head = torch.nn.Linear(f.model.config.width, 3).state_dict()
    with pytest.raises(ValueError, match="never replaces"):
        f.add_setting("surveillance", Head("other", "x", 1.0, 30.0), 0.5, head)
    with pytest.raises(ValueError, match="never replaces"):
        f.add_setting("sports", Head("ucf_crime", "x", 1.0, 30.0), 0.5, head)  # an existing head's name
    with pytest.raises(ValueError, match="no head"):
        f.add_setting("sports", Head("nothing", "x", 1.0, 30.0), 0.5)
    assert f.serving("sports") is None and f.serving(None) is None
    assert f.serving("surveillance") == HEADS["surveillance"]

    _fake_head(f, tmp_path / "sports_head.pt", digest={"project.weight": "not this backbone"})
    run = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    run["settings"] = [{"domain": "sports", "head": "sports_fake", "event": "goal", "step_s": 1.0, "window_s": 30.0,
                        "theta": 0.4, "file": "sports_head.pt"}]
    (tmp_path / "run.json").write_text(json.dumps(run), encoding="utf-8")
    with pytest.raises(ValueError, match="another backbone"):
        Forecaster.load(tmp_path)


def test_a_domain_whose_head_has_no_alarm_line_is_not_served(tmp_path):
    _model(tmp_path)
    run = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    run["thresholds"] = {"ucf_crime": 0.5}  # traffic's head exists in the model, but the run gives it no θ
    (tmp_path / "run.json").write_text(json.dumps(run), encoding="utf-8")
    f = Forecaster.load(tmp_path)
    assert f.serving("traffic") is None and f.serving("surveillance") is not None
    assert [r["domain"] for r in f.served()] == ["surveillance"]  # the page marks traffic search only
    with pytest.raises(NoModelForDomain):
        f.forecast(_footage(), "clip_vectors", 139)
