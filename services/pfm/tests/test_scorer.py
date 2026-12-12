"""OMNI-911: the model's scorer (D-69): runs of warning seconds, severity, and alerts in the test database."""

import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from pfm.forecaster import HEADS, Forecaster
from pfm.model import PFM, Config
from pfm.scorer import Run, Scorer, severity, warning_runs
from pfm.settings import settings
from sqlalchemy import create_engine, text

engine = create_engine(settings.database_url)
assert settings.postgres_db == "omnisight_test", "tests must never run on the stack's database"


def test_runs_break_on_a_quiet_point_or_a_gap():
    pts = [(0, 1, 0.9), (1, 2, 0.8), (2, 3, 0.1), (3, 4, 0.7), (4, 5, 0.7), (40, 6, 0.95), (41, 7, 0.2)]
    assert warning_runs(pts, 0.5, 30.0) == [Run(1, 0, 1, 0.9), Run(4, 3, 4, 0.7), Run(6, 40, 40, 0.95)]
    assert warning_runs(pts, 0.99, 30.0) == []
    assert warning_runs([(0, 1, 0.5)], 0.5, 30.0) == [Run(1, 0, 0, 0.5)]  # at θ warns
    assert warning_runs([(3, 2, 0.6), (0, 1, 0.6)], 0.5, 30.0) == [Run(1, 0, 3, 0.6)]  # any order in


def test_severity_table():
    assert severity("crash", 0.06) == "high"
    assert (severity("crime", 0.89), severity("crime", 0.90)) == ("medium", "high")


def test_batched_scores_equal_one_window_at_a_time(tmp_path):
    torch.manual_seed(0)
    config = Config(input_dim=8, domains=["ccd", "ucf_crime"], width=16, layers=1, heads=2, ff=32,
                    input="minus_first", labels="event")
    torch.save({"config": config.to_dict(), "model": PFM(config).state_dict()}, tmp_path / "model.pt")
    (tmp_path / "run.json").write_text(json.dumps({"run_id": "t", "thresholds": {"ucf_crime": 0.5}}), encoding="utf-8")
    f = Forecaster.load(tmp_path)
    rng = np.random.default_rng(3)
    times = [k for k in range(50) if k not in (20, 21)]  # a gap, so windows differ in length
    points = [(float(t), 100 + t, list(rng.normal(size=8))) for t in times]
    serve = HEADS["surveillance"]
    got = f.scores(points, serve, [p[1] for p in points], batch=7)
    for t, i, _ in points:
        window = [p for p in points if t - len(range(30)) < p[0] <= t and (t < 22 or p[0] >= 22)][-30:]
        alone = f.score(np.array([p[2] for p in window]), "ucf_crime")
        assert got[i][0] == pytest.approx(alone, abs=1e-5), t
        assert got[i][1] >= 0  # softplus: a time ahead is never negative


class FakeQdrant:
    def __init__(self):
        self.points = {}  # id → payload

    def add(self, i, t, footage, domain="surveillance"):
        self.points[i] = {"footage": footage, "timestamp_s": t, "domain": domain}

    def collection_exists(self, _):
        return True

    def facet(self, _c, key, limit, exact):
        counts = {}
        for p in self.points.values():
            counts[p[key]] = counts.get(p[key], 0) + 1
        return SimpleNamespace(hits=[SimpleNamespace(value=k, count=v) for k, v in counts.items()])

    def scroll(self, _c, scroll_filter, limit, offset=None, with_payload=True, with_vectors=False):
        footage = scroll_filter.must[0].match.value
        since = scroll_filter.must[1].range.gt if len(scroll_filter.must) > 1 else -1e18
        hits = [SimpleNamespace(id=i, payload=p, vector=[0.0]) for i, p in sorted(self.points.items())
                if p["footage"] == footage and p["timestamp_s"] > since]
        start = offset or 0
        return hits[start:start + limit], (start + limit if start + limit < len(hits) else None)


class FakeForecaster:
    """Scores set by the test, per segment id."""

    run_id = "pfm-test"
    thresholds = {"ucf_crime": 0.6, "ccd": 0.05}

    def __init__(self):
        self.score_of, self.asked = {}, []

    def serving(self, domain):  # as `Forecaster.serving` over the built-in settings
        serve = HEADS.get(domain) if domain is not None else None
        return serve if serve is not None and serve.head in self.thresholds else None

    def scores(self, points, serve, ids):
        self.asked += list(ids)
        return {i: (self.score_of[i], 10.0 + i % 7) for i in ids}  # Δt: any number, per id


@pytest.fixture
def camera():
    made = {"cameras": [], "segments": []}
    with engine.begin() as c:
        cam = c.execute(text(
            "INSERT INTO cameras (name, rtsp_url, location, group_name, domain, status) VALUES "
            "('omni911 cam', 'rtsp://x/911', 'here', 'g', 'surveillance', 'connected') RETURNING id")).scalar_one()
    made["cameras"].append(cam)

    def frames(times) -> list[int]:
        with engine.begin() as c:
            ids = [c.execute(text(
                "INSERT INTO segments (camera_id, frame_index, timestamp_s, thumb_path, admitted, source_type, "
                "admission_reason) VALUES (:cam, 0, :ts, '/data/thumbs/911.jpg', true, 'camera', 'heartbeat') "
                "RETURNING id"), {"cam": cam, "ts": t}).scalar_one() for t in times]
        made["segments"] += ids
        return ids

    yield cam, frames
    with engine.begin() as c:
        c.execute(text("DELETE FROM alerts WHERE camera_id = ANY(:ids)"), {"ids": made["cameras"]})
        c.execute(text("DELETE FROM segments WHERE id = ANY(:ids)"), {"ids": made["segments"]})
        c.execute(text("DELETE FROM cameras WHERE id = ANY(:ids)"), {"ids": made["cameras"]})


def _alerts(cam):
    with engine.connect() as c:
        return c.execute(text(
            "SELECT segment_id, event_type, confidence, expected_in_s, severity, source, status, reasoning, video_id "
            "FROM alerts WHERE camera_id = :cam ORDER BY id"), {"cam": cam}).all()


def test_one_alert_per_run_at_its_first_point_and_never_twice(camera):
    cam, frames = camera
    footage = f"camera:{cam}"
    q, f = FakeQdrant(), FakeForecaster()
    ids = frames([1000.0 + k for k in range(6)])
    for k, i in enumerate(ids):
        q.add(i, 1000.0 + k, footage)
    f.score_of.update(zip(ids, [0.1, 0.7, 0.95, 0.3, 0.65, 0.66]))  # two runs: 1-2 and 4-5
    scorer = Scorer(engine, q, "clip_vectors", f)

    assert len(scorer.look()) == 2
    rows = _alerts(cam)
    assert [r.segment_id for r in rows] == [ids[1], ids[4]]
    first = rows[0]
    assert (first.event_type, first.severity, first.source, first.status) == ("Event coming: crime", "medium", "model", "new")
    assert first.confidence == pytest.approx(0.7) and first.video_id is None
    assert first.expected_in_s == pytest.approx(10.0 + ids[1] % 7)  # the head's Δt at the run's first point
    assert "0.700" in first.reasoning and "0.6000" in first.reasoning and "pfm-test" in first.reasoning

    # Nothing new: no scoring, no alert. The live run keeps warning: still one alert. Then a new run.
    asked = len(f.asked)
    assert scorer.look() == [] and len(f.asked) == asked
    more = frames([1006.0, 1007.0, 1008.0])
    for k, i in enumerate(more):
        q.add(i, 1006.0 + k, footage)
    f.score_of.update(zip(more, [0.9, 0.2, 0.97]))
    assert len(scorer.look()) == 1
    assert f.asked[asked:] == more  # only the new points were scored
    assert [r.segment_id for r in _alerts(cam)] == [ids[1], ids[4], more[2]]
    assert _alerts(cam)[-1].severity == "high"

    # A restart scores everything again and raises nothing twice.
    assert Scorer(engine, q, "clip_vectors", f).look() == []


def test_footage_without_a_model_is_left_alone(camera):
    cam, frames = camera
    q, f = FakeQdrant(), FakeForecaster()
    (i,) = frames([5.0])
    q.add(i, 5.0, f"camera:{cam}", domain="sports")
    assert Scorer(engine, q, "clip_vectors", f).look() == [] and f.asked == []
