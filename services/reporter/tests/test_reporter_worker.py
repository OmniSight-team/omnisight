"""OMNI-1302: the reporter's loop: claim, the statuses, done, failed, a restart (D-74).

Requires Postgres (`docker compose up -d`); runs on the test database (conftest). The stages are
fakes here; the real ones come with OMNI-1303 (evidence) and OMNI-1304 (the narrative).
"""

import pytest
from reporter.settings import settings
from reporter.worker import Evidence, Gathered, NotBuiltStages, Worker, Written
from sqlalchemy import create_engine, text

engine = create_engine(settings.database_url)
assert settings.postgres_db == "omnisight_test", "tests must never run on the stack's database"


@pytest.fixture
def alert():
    """A camera, one frame, one confirmed alert on it."""
    with engine.begin() as conn:
        # Reports queued by other tests in this database would be claimed first.
        conn.execute(text("DELETE FROM reports"))
        camera = conn.execute(text(
            "INSERT INTO cameras (name, rtsp_url, location, group_name, domain, status) "
            "VALUES ('omni1302w', 'rtsp://x/omni1302w', 'l', 'g', 'surveillance', 'registered') RETURNING id"
        )).scalar_one()
        segment = conn.execute(text(
            "INSERT INTO segments (camera_id, frame_index, timestamp_s, admitted, source_type) "
            "VALUES (:c, 0, 1000.0, true, 'camera') RETURNING id"
        ), {"c": camera}).scalar_one()
        alert_id = conn.execute(text(
            "INSERT INTO alerts (camera_id, segment_id, event_type, severity, source, status, reviewed_at) "
            "VALUES (:c, :s, 'Event coming: crime', 'high', 'model', 'confirmed', now()) RETURNING id"
        ), {"c": camera, "s": segment}).scalar_one()
    yield {"alert": alert_id, "camera": camera, "segment": segment}
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM alerts WHERE id = :a"), {"a": alert_id})
        conn.execute(text("DELETE FROM segments WHERE id = :s"), {"s": segment})
        conn.execute(text("DELETE FROM cameras WHERE id = :c"), {"c": camera})


def _queue(alert_id: int) -> int:
    with engine.begin() as conn:
        return conn.execute(text("INSERT INTO reports (alert_id) VALUES (:a) RETURNING id"), {"a": alert_id}).scalar_one()


def _report(report_id: int):
    with engine.connect() as conn:
        return conn.execute(text("SELECT * FROM reports WHERE id = :r"), {"r": report_id}).mappings().one()


def _citations(report_id: int) -> list[tuple]:
    with engine.connect() as conn:
        return [tuple(r) for r in conn.execute(text(
            "SELECT cite_id, segment_id, camera_id, timestamp_s, rank FROM report_citations "
            "WHERE report_id = :r ORDER BY rank"), {"r": report_id})]


class FakeStages:
    """Records the status the report had while each stage ran."""

    def __init__(self, alert: dict, fail_in: str | None = None):
        self.alert, self.fail_in, self.seen = alert, fail_in, {}

    def gather(self, engine, job):
        self.seen["gather"] = _report(job.report_id)["status"]
        if self.fail_in == "gather":
            raise RuntimeError("qdrant not reachable")
        return Gathered([Evidence("C1@00:16:40", self.alert["segment"], self.alert["camera"], None, 1000.0, 1)],
                        {"q_text": "surveillance footage of a crime"})

    def write(self, engine, job, evidence):
        self.seen["write"] = _report(job.report_id)["status"]
        if self.fail_in == "write":
            raise RuntimeError("vision-language model not reachable")
        return Written(narrative="Someone enters [C1@00:16:40].",
                       timeline=[{"t": 1000.0, "text": "Someone enters.", "citation_ids": ["C1@00:16:40"]}],
                       model="fake", generation={"temperature": 0})


def test_a_report_goes_through_every_status_to_done(alert):
    report_id = _queue(alert["alert"])
    stages = FakeStages(alert)

    job, final = Worker(engine, stages).run_one()

    assert (job.report_id, job.alert_id, final) == (report_id, alert["alert"], "done")
    assert stages.seen == {"gather": "gathering_evidence", "write": "writing"}
    report = _report(report_id)
    assert report["status"] == "done" and report["finished_at"] is not None and report["error"] is None
    assert report["narrative"] == "Someone enters [C1@00:16:40]." and report["model"] == "fake"
    assert report["timeline"] == [{"t": 1000.0, "text": "Someone enters.", "citation_ids": ["C1@00:16:40"]}]
    assert report["generation"]["evidence"] == {"q_text": "surveillance footage of a crime"}
    assert report["generation"]["temperature"] == 0
    assert report["generation"]["seconds"] >= 0
    assert _citations(report_id) == [("C1@00:16:40", alert["segment"], alert["camera"], 1000.0, 1)]


@pytest.mark.parametrize("stage", ["gather", "write"])
def test_a_failing_stage_ends_the_report_failed_with_its_reason_and_nothing_kept(alert, stage):
    report_id = _queue(alert["alert"])

    _, final = Worker(engine, FakeStages(alert, fail_in=stage)).run_one()

    report = _report(report_id)
    assert final == "failed" and report["status"] == "failed" and report["finished_at"] is not None
    assert report["error"] == {"gather": "qdrant not reachable", "write": "vision-language model not reachable"}[stage]
    assert report["narrative"] is None and _citations(report_id) == []


def test_until_the_stages_exist_a_report_fails_saying_which_ticket_builds_them(alert):
    report_id = _queue(alert["alert"])

    Worker(engine, NotBuiltStages()).run_one()

    assert _report(report_id)["error"] == "evidence retrieval is not built yet (OMNI-1303)"


def test_oldest_first_one_at_a_time_and_none_when_the_queue_is_empty(alert):
    first, second = _queue(alert["alert"]), _queue(alert["alert"])
    worker = Worker(engine, FakeStages(alert))

    assert worker.run_one()[0].report_id == first
    assert _report(second)["status"] == "queued"
    assert worker.run_one()[0].report_id == second
    assert worker.run_one() is None


def test_a_report_caught_mid_way_by_a_restart_is_queued_again(alert):
    mid, done = _queue(alert["alert"]), _queue(alert["alert"])
    with engine.begin() as conn:
        conn.execute(text("UPDATE reports SET status = 'writing' WHERE id = :r"), {"r": mid})
        conn.execute(text("UPDATE reports SET status = 'done', finished_at = now() WHERE id = :r"), {"r": done})

    assert Worker(engine, FakeStages(alert)).recover() == [mid]
    assert (_report(mid)["status"], _report(done)["status"]) == ("queued", "done")
