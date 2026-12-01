"""OMNI-919: the live replay feeds a clip's vectors in step with a clock and raises one alert per run, for a camera."""

from types import SimpleNamespace

import pytest
from pfm.replay import REPLAY_NOTE, Replay
from sqlalchemy import text

from test_scorer import FakeForecaster, camera, engine  # noqa: F401  (camera is a fixture)



class RangeQdrant:
    """The clip vectors of one video; remembers the latest time any read reached."""

    def __init__(self, times):
        self.times, self.ids, self.reached = times, {}, float("-inf")

    def scroll(self, _c, scroll_filter, limit, offset=None, with_payload=True, with_vectors=False):
        footage, window = scroll_filter.must[0].match.value, (scroll_filter.must[1:] or [None])[0]
        lo, hi = (window.range.gt, window.range.lte) if window is not None else (float("-inf"), float("inf"))
        self.reached = max(self.reached, hi)
        hits = [SimpleNamespace(id=self.ids[t], payload={"timestamp_s": t, "domain": "surveillance"}, vector=[0.0])
                for t in self.times if footage == "video:7" and lo < t <= hi]
        return hits, None


def test_alerts_come_in_step_with_the_clock_and_never_from_the_future(camera):
    cam, frames = camera
    times = [float(k) for k in range(1, 9)]
    q, f = RangeQdrant(times), FakeForecaster()
    q.ids = dict(zip(times, frames(times)))
    # Two runs: seconds 3-4 and 7-8 (θ 0.6); a clip of 8 s.
    f.score_of.update({q.ids[t]: s for t, s in zip(times, [0.1, 0.2, 0.7, 0.8, 0.3, 0.2, 0.65, 0.9])})
    replay = Replay(engine, q, "clip_vectors", f, video_id=7, camera_id=cam)

    raised = {}
    for t in range(1, 9):
        raised[t] = len(replay.step(float(t)))
        assert q.reached == t  # nothing later than the stream's time was ever asked for
        assert max(ts for ts, _ in replay.points.values()) <= t
    assert raised == {1: 0, 2: 0, 3: 1, 4: 0, 5: 0, 6: 0, 7: 1, 8: 0}  # one per run, at the run's first second

    with engine.connect() as c:
        rows = c.execute(text(
            "SELECT segment_id, camera_id, video_id, event_type, confidence, severity, source, reasoning "
            "FROM alerts WHERE camera_id = :cam ORDER BY id"), {"cam": cam}).all()
    assert [r.segment_id for r in rows] == [q.ids[3.0], q.ids[7.0]]
    assert all((r.camera_id, r.video_id, r.source, r.event_type) == (cam, None, "model", "Event coming: crime")
               for r in rows)
    assert rows[0].confidence == pytest.approx(0.7) and rows[1].severity == "medium"
    assert REPLAY_NOTE in rows[0].reasoning and "pfm-test" in rows[0].reasoning


def test_run_steps_on_the_clock_and_stops_after_the_last_point(camera):
    cam, frames = camera
    q, f = RangeQdrant([1.0, 2.0]), FakeForecaster()
    q.ids = dict(zip([1.0, 2.0], frames([1.0, 2.0])))
    f.score_of.update({q.ids[1.0]: 0.1, q.ids[2.0]: 0.9})
    replay = Replay(engine, q, "clip_vectors", f, video_id=7, camera_id=cam)

    now = [100.0]
    slept = []

    def sleep(s):
        slept.append(round(s, 3))
        now[0] += s

    replay.run(tick_s=1.0, end_s=2.0, clock=lambda: now[0], sleep=sleep)
    assert slept == [1.0, 1.0, 1.0]  # steps at t = 1, 2, 3 (one past the last point)
    assert len(replay.raised_runs) == 1
