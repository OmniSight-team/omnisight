"""OMNI-1304: the narrative (Algorithm 6 line 11) and the grounding check (D-74).

The model is never called here: the `openai` backend's HTTP call is replaced by a stand-in that records what
would be sent and returns a chosen answer; `fake` is the fake backend. The tests that write a report need
Postgres (`docker compose up -d`) and run on the test database (conftest).
"""

import io
import json
import re
from pathlib import Path

import httpx
import pytest
from PIL import Image
from reporter import narrative
from reporter.evidence import BIN_S
from reporter.narrative import (
    INSTRUCTION,
    FakeBackend,
    ModelError,
    NarrativeStage,
    OpenAIBackend,
    bins_of,
    cited,
    ground,
    jpeg_of,
    parse,
    rendered,
    sentences,
)
from reporter.settings import Settings, settings
from reporter.worker import Evidence, Gathered, Job, Worker
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[3]
engine = create_engine(settings.database_url)
assert settings.postgres_db == "omnisight_test", "tests must never run on the stack's database"


def _evidence(tmp_path: Path | None = None, camera: int = 7) -> list[Evidence]:
    """Five frames of one camera around an alert at 1000.0 s, in three 2 s bins: 499 (998.2, 999.1, 999.9),
    500 (1000.4) and 501 (1002.6)."""
    times = [998.2, 999.1, 999.9, 1000.4, 1002.6]
    ids = ["C7@10:00:58", "C7@10:00:59", "C7@10:00:59-2", "C7@10:01:00", "C7@10:01:02"]
    out = []
    for i, (t, cid) in enumerate(zip(times, ids, strict=True)):
        path = None
        if tmp_path is not None:
            path = str(tmp_path / f"{i}.jpg")
            Image.new("RGB", (1280, 720), (i * 40, 80, 120)).save(path)
        out.append(Evidence(cite_id=cid, segment_id=None, camera_id=camera, video_id=None, timestamp_s=t, rank=i + 1,
                            bin=int(t // BIN_S), frame_path=path))
    return out


# ---------------------------------------------------------------------------- sentences and the grounding check


def test_sentences_end_outside_brackets_and_keep_their_citations():
    text = ("A man enters at the left [V12@0:34.5]. He walks to the counter. [V12@0:35.0, V12@0:35.5][V12@0:36.0] "
            "Is anything taken? No item is visible")
    assert sentences(text) == [
        "A man enters at the left [V12@0:34.5].",
        "He walks to the counter. [V12@0:35.0, V12@0:35.5][V12@0:36.0]",
        "Is anything taken?",
        "No item is visible",
    ]
    assert cited(sentences(text)[1]) == ["V12@0:35.0", "V12@0:35.5", "V12@0:36.0"]


def test_a_sentence_without_a_citation_or_with_an_unknown_one_is_flagged():
    known = {"C7@10:00:58", "C7@10:00:59-2"}
    checked = ground("A car stops [C7@10:00:58]. A man runs away. A door opens [C7@10:00:58, C7@11:11:11]. "
                     "Two people stand [C7@10:00:59-2; C7@10:00:58].", known)

    assert [(c["grounded"], c["citation_ids"]) for c in checked] == [
        (True, ["C7@10:00:58"]),
        (False, []),
        (False, ["C7@10:00:58", "C7@11:11:11"]),
        (True, ["C7@10:00:59-2", "C7@10:00:58"]),
    ]


def test_the_answer_must_be_the_dossier():
    assert parse('```json\n{"opening": "x [A].", "timeline": []}\n```')["opening"] == "x [A]."
    for bad in ["no json at all", '{"opening": "x"}', '{"opening": 1, "timeline": []}', "{broken"]:
        with pytest.raises(ModelError, match="not the dossier"):
            parse(bad)


# ---------------------------------------------------------------------------- the prompt


def test_frames_are_sent_at_448_on_the_long_side(tmp_path):
    path = tmp_path / "big.jpg"
    Image.new("RGB", (1280, 720)).save(path)
    small = tmp_path / "small.jpg"
    Image.new("RGB", (320, 240)).save(small)

    assert Image.open(io.BytesIO(jpeg_of(str(path)))).size == (448, 252)  # D-74 (OMNI-1408 step 2's 896: off)
    assert Image.open(io.BytesIO(jpeg_of(str(small)))).size == (320, 240)  # never enlarged


def test_bins_are_numbered_in_time_order_and_a_missing_image_is_left_out(tmp_path):
    evidence = _evidence(tmp_path)
    Path(evidence[1].frame_path).unlink()

    bins, missing = bins_of(evidence, read_images=True)

    assert [b.number for b in bins] == [1, 2, 3]
    assert [b.ids for b in bins] == [["C7@10:00:58", "C7@10:00:59-2"], ["C7@10:01:00"], ["C7@10:01:02"]]
    assert missing == ["C7@10:00:59"]


class _Post:
    """Stands in for `httpx.post`: records the call and returns `answer` (a dict, an exception, or a status)."""

    def __init__(self, answer, finish_reason="stop", descriptions=None):
        self.answer, self.calls, self.finish_reason = answer, [], finish_reason
        self.describe_calls, self.descriptions = [], descriptions if descriptions is not None else {"bins": []}

    def __call__(self, url, json, timeout, headers):
        call = {"url": url, "json": json, "timeout": timeout, "headers": headers}
        if json["response_format"]["json_schema"]["name"] == "descriptions":  # OMNI-1408 step 3's first call
            self.describe_calls.append(call)
            return httpx.Response(200, json={"choices": [{"message": {"content": json_dumps(self.descriptions)},
                                                          "finish_reason": "stop"}], "usage": {"prompt_tokens": 7}},
                                  request=httpx.Request("POST", url))
        self.calls.append(call)
        if isinstance(self.answer, Exception):
            raise self.answer
        if isinstance(self.answer, int):
            return httpx.Response(self.answer, text="no GPU", request=httpx.Request("POST", url))
        content = json_dumps(self.answer)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}, "finish_reason": self.finish_reason}],
                                         "usage": {"prompt_tokens": 9}},
                              request=httpx.Request("POST", url))


def json_dumps(value) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def _backend(**kw) -> OpenAIBackend:
    return OpenAIBackend(**{"url": "https://vlm.example/v1", "model": "Qwen/Qwen2.5-VL-7B-Instruct",
                            "api_key": "wk-a.ws-b", "revision": "cc59", "gpu": "L4 (Modal)", **kw})


# ---------------------------------------------------------------------------- the stage, on the test database


@pytest.fixture
def alert():
    """A camera, the alert's frame at 1000.0 s, one confirmed crime alert on it."""
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM reports"))
        camera = conn.execute(text(
            "INSERT INTO cameras (name, rtsp_url, location, group_name, domain, status) "
            "VALUES ('omni1304', 'rtsp://x/omni1304', 'l', 'g', 'surveillance', 'registered') RETURNING id"
        )).scalar_one()
        segment = conn.execute(text(
            "INSERT INTO segments (camera_id, frame_index, timestamp_s, admitted, source_type) "
            "VALUES (:c, 0, 1000.0, true, 'camera') RETURNING id"
        ), {"c": camera}).scalar_one()
        alert_id = conn.execute(text(
            "INSERT INTO alerts (camera_id, segment_id, event_type, severity, source, status, reviewed_at) "
            "VALUES (:c, :s, 'Event coming: crime', 'high', 'model', 'confirmed', now()) RETURNING id"
        ), {"c": camera, "s": segment}).scalar_one()
        report = conn.execute(text(
            "INSERT INTO reports (alert_id, status) VALUES (:a, 'queued') RETURNING id"), {"a": alert_id}).scalar_one()
    yield {"alert": alert_id, "report": report, "camera": camera}
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM alerts WHERE id = :a"), {"a": alert_id})
        conn.execute(text("DELETE FROM segments WHERE id = :s"), {"s": segment})
        conn.execute(text("DELETE FROM cameras WHERE id = :c"), {"c": camera})


def test_one_call_sends_every_frame_with_its_id_in_time_order(alert, tmp_path, monkeypatch):
    evidence = _evidence(tmp_path)
    post = _Post({"opening": "A person crosses the shop [C7@10:00:58].", "timeline": [
        {"bin": 1, "text": "A person stands at the door [C7@10:00:58]."},
        {"bin": 2, "text": "The person walks to the shelf. [C7@10:00:59, C7@10:01:00] A second person watches."},
        {"bin": 3, "text": "The shelf is empty [C7@09:00:00]."},
    ]})
    monkeypatch.setattr(narrative.httpx, "post", post)

    written = NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), evidence)

    [call] = post.calls
    body = call["json"]
    assert call["url"] == "https://vlm.example/v1/chat/completions"
    assert call["headers"] == {"Authorization": "Bearer wk-a.ws-b"} and call["timeout"] == 1500.0
    assert body["temperature"] == 0 and body["response_format"]["type"] == "json_schema"
    system, user = body["messages"]
    assert INSTRUCTION in system["content"]
    labels = [part["text"] for part in user["content"] if part["type"] == "text"][1:]
    assert labels == [
        "Bin 1 (t-1.8 s to t-0.1 s):", "[C7@10:00:58] t-1.8 s", "[C7@10:00:59] t-0.9 s", "[C7@10:00:59-2] t-0.1 s",
        "Bin 2 (t+0.4 s to t+0.4 s):", "[C7@10:01:00] t+0.4 s",
        "Bin 3 (t+2.6 s to t+2.6 s):", "[C7@10:01:02] t+2.6 s",
    ]
    assert sum(part["type"] == "image_url" for part in user["content"]) == 5
    assert "surveillance footage of a crime" in user["content"][0]["text"]

    # the account, in time order, each sentence checked
    assert [e["t"] for e in written.timeline] == [998.2, 1000.4, 1002.6]
    assert [[s["grounded"] for s in e["sentences"]] for e in written.timeline] == [[True], [True, False], [False]]
    assert written.timeline[1]["citation_ids"] == ["C7@10:00:59", "C7@10:01:00"]
    assert written.narrative.splitlines()[0] == "A person crosses the shop [C7@10:00:58]."
    assert len(written.narrative.splitlines()) == 4
    g = written.generation
    assert (written.model, g["model"], g["revision"], g["gpu"], g["backend"]) == (
        "Qwen/Qwen2.5-VL-7B-Instruct", "Qwen/Qwen2.5-VL-7B-Instruct", "cc59", "L4 (Modal)", "openai")
    assert g["grounding"]["sentences"] == 5 and g["grounding"]["flagged"] == 2
    assert g["grounding"]["flagged_sentences"] == ["A second person watches.", "The shelf is empty [C7@09:00:00]."]
    assert g["prompt"]["images"] == 5 and g["model_seconds"] >= 0 and g["usage"] == {"prompt_tokens": 9}


def test_a_bin_the_model_skips_is_recorded(alert, tmp_path, monkeypatch):
    monkeypatch.setattr(narrative.httpx, "post", _Post({"opening": "Frames [C7@10:00:58].", "timeline": [
        {"bin": 1, "text": "A door [C7@10:00:58]."}, {"bin": 9, "text": "Something [C7@10:01:02]."}]}))

    written = NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))

    assert written.generation["grounding"]["bins_undescribed"] == [2, 3]
    assert [e["bin"] for e in written.timeline] == [1, None]  # bin 9 is no bin of the prompt: kept, checked


@pytest.mark.parametrize(("answer", "message"), [
    (httpx.ConnectError("refused"), r"not reachable \(ConnectError\)"),
    (httpx.ReadTimeout("slow"), r"not reachable \(ReadTimeout\)"),
    (503, "answered 503"),
])
def test_a_model_that_cannot_answer_fails_the_report_with_the_reason(alert, tmp_path, monkeypatch, answer, message):
    monkeypatch.setattr(narrative.httpx, "post", _Post(answer))
    with pytest.raises(ModelError, match=message):
        NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))


def test_an_answer_cut_off_at_the_token_limit_says_so(alert, tmp_path, monkeypatch):
    monkeypatch.setattr(narrative.httpx, "post", _Post('{"opening": {"text": "A car [C7@10:00:58]', "length"))
    with pytest.raises(ModelError, match="cut off at its token limit"):
        NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))
    # Not cut off: the old message.
    monkeypatch.setattr(narrative.httpx, "post", _Post("no JSON here"))
    with pytest.raises(ModelError, match="not the dossier"):
        NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))


def test_no_endpoint_configured_fails_without_calling(alert, tmp_path, monkeypatch):
    post = _Post({})
    monkeypatch.setattr(narrative.httpx, "post", post)
    with pytest.raises(ModelError, match="not configured"):
        NarrativeStage(_backend(url=""), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))
    assert post.calls == []


class _Gather:
    def __init__(self, evidence):
        self.evidence = evidence

    def gather(self, engine, job):
        return Gathered(self.evidence, {"q_text": "surveillance footage of a crime"})


def test_the_worker_stores_a_fake_report_that_says_so(alert):
    """The whole loop with the fake: the report is done, every sentence cited, and it says no model wrote it."""
    stage = NarrativeStage(FakeBackend(), BIN_S)

    class Stages:
        gather = _Gather(_evidence(camera=alert["camera"])).gather
        write = stage.write

    _job, status = Worker(engine, Stages()).run_one()

    assert status == "done"
    with engine.connect() as conn:
        row = conn.execute(text("SELECT narrative, timeline, model, generation FROM reports WHERE id = :r"),
                           {"r": alert["report"]}).mappings().one()
    assert row["model"] == "fake" and row["narrative"].startswith("Not written by a vision-language model")
    assert len(row["timeline"]) == 3 and all(s["grounded"] for e in row["timeline"] for s in e["sentences"])
    assert row["generation"]["grounding"]["flagged"] == 0
    assert row["generation"]["evidence"]["q_text"] == "surveillance footage of a crime"
    assert row["generation"]["backend"] == "fake" and row["generation"]["prompt"]["images"] == 0


def test_the_stored_revision_is_the_one_modal_deploys():
    deployed = re.search(r'^MODEL_REVISION = "([0-9a-f]+)"', (ROOT / "services/reporter/modal_app.py").read_text(),
                         re.MULTILINE).group(1)
    assert Settings.model_fields["vlm_model_revision"].default == deployed
    assert Settings.model_fields["vlm_model"].default == "Qwen/Qwen2.5-VL-7B-Instruct"


def test_citations_are_part_of_the_answer_and_limited_to_the_evidence(alert, tmp_path, monkeypatch):
    """D-74, amended 18 Dec: each sentence comes with its `cite` list, which the schema limits to the report's ids;
    a sentence left with an empty list is still flagged."""
    assert rendered({"text": "A car stops.", "cite": ["V1@0:01.0", "V1@0:01.5"]}) == "A car stops. [V1@0:01.0, V1@0:01.5]"
    assert rendered({"text": "A car stops.", "cite": []}) == "A car stops."
    post = _Post({"opening": {"text": "A person crosses the shop.", "cite": ["C7@10:00:58"]}, "timeline": [
        {"bin": 1, "sentences": [{"text": "A person stands at the door.", "cite": ["C7@10:00:58", "C7@10:00:59"]},
                                 {"text": "Someone else may be outside.", "cite": []}]},
        {"bin": 2, "sentences": [{"text": "The person walks to the shelf.", "cite": ["C7@10:01:00"]}]},
    ]})
    monkeypatch.setattr(narrative.httpx, "post", post)

    written = NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))

    enum = post.calls[0]["json"]["response_format"]["json_schema"]["schema"]["properties"]["opening"]["properties"]["cite"]
    assert enum["items"]["enum"] == [e.cite_id for e in _evidence()]
    assert written.narrative.splitlines()[0] == "A person crosses the shop. [C7@10:00:58]"
    assert [[s["grounded"] for s in e["sentences"]] for e in written.timeline] == [[True, False], [True]]
    assert written.timeline[0]["citation_ids"] == ["C7@10:00:58", "C7@10:00:59"]
    assert written.generation["grounding"]["flagged_sentences"] == ["Someone else may be outside."]


# --- OMNI-1402: the report names the event (D-75) ---


def test_the_confirmed_alert_is_a_fact_whose_outcome_is_picked_before_the_headline(alert, tmp_path, monkeypatch):
    """OMNI-1408: the confirmed alert is a fact to show in the frames, the outcomes of the footage's domain are
    listed without "nothing", the model picks one before the headline, and the choice is stored."""
    post = _Post({"opening": {"text": "A person crosses the shop.", "cite": ["C7@10:00:58"]},
                  "timeline": [{"bin": 1, "sentences": [{"text": "A person stands.", "cite": ["C7@10:00:58"]}]}],
                  "outcome": "theft",
                  "headline": {"text": "A person takes an item from the shelf.", "cite": ["C7@10:01:00"]}})
    monkeypatch.setattr(narrative.httpx, "post", post)

    written = NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))

    body = post.calls[0]["json"]
    schema_ = body["response_format"]["json_schema"]["schema"]
    assert list(schema_["properties"]) == ["opening", "timeline", "outcome", "headline"]
    assert schema_["required"] == ["opening", "timeline", "outcome", "headline"]
    assert schema_["properties"]["outcome"]["enum"] == ["theft", "another crime", "unclear"]
    assert schema_["properties"]["timeline"]["maxItems"] == 3  # one entry per bin at most
    assert schema_["properties"]["headline"]["properties"]["cite"]["items"]["enum"] == [e.cite_id for e in _evidence()]
    prompt = body["messages"][1]["content"][0]["text"]
    assert ", and an operator confirmed it." in prompt and "This is confirmed: treat it as a fact." in prompt
    assert "not as a fact" not in prompt and "- nothing:" not in prompt and '"Unclear from the evidence"' in prompt
    assert "- theft: a person takes an item and hides it" in prompt and 'If they do not show which one, choose "unclear"' in prompt
    assert written.generation["outcome"] == "theft"
    assert written.headline == "A person takes an item from the shelf. [C7@10:01:00]"
    assert written.generation["headline"] == [{"text": written.headline, "citation_ids": ["C7@10:01:00"],
                                               "grounded": True}]
    assert written.generation["grounding"]["sentences"] == 3 and written.generation["grounding"]["flagged"] == 0


@pytest.mark.parametrize(("headline", "grounded", "flagged"), [
    ({"text": "A car hits a pedestrian.", "cite": []}, False, 1),  # names an event, cites nothing: flagged
    ({"text": "Unclear from the evidence", "cite": []}, True, 0),  # the fixed line claims nothing
    ({"text": "Unclear from the evidence.", "cite": []}, True, 0),
    ({"text": "A car hits a pedestrian.", "cite": ["C7@09:00:00"]}, False, 1),  # an id not in the evidence
])
def test_the_headline_is_checked_like_any_sentence(alert, tmp_path, monkeypatch, headline, grounded, flagged):
    monkeypatch.setattr(narrative.httpx, "post", _Post({
        "opening": {"text": "A person crosses.", "cite": ["C7@10:00:58"]}, "timeline": [], "headline": headline}))

    written = NarrativeStage(_backend(), BIN_S).write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))

    [checked] = written.generation["headline"]
    assert checked["grounded"] is grounded
    assert written.generation["grounding"]["flagged"] == flagged
    assert checked.get("claims_nothing", False) is (headline["text"].startswith("Unclear"))


def test_the_worker_stores_the_headline(alert):
    stage = NarrativeStage(FakeBackend(), BIN_S)

    class Stages:
        gather = _Gather(_evidence(camera=alert["camera"])).gather
        write = stage.write

    Worker(engine, Stages()).run_one()

    with engine.connect() as conn:
        headline = conn.execute(text("SELECT headline FROM reports WHERE id = :r"), {"r": alert["report"]}).scalar_one()
    assert headline == "Fake model: no event named. [C7@10:00:58]"


def test_each_bin_is_described_by_itself_first_then_the_dossier_is_written_from_it(alert, tmp_path, monkeypatch):
    """OMNI-1408 step 3: a first call describes each bin with no hint of the event; the second gets those
    descriptions with the question and the frames."""
    post = _Post({"opening": {"text": "A person crosses the shop.", "cite": ["C7@10:00:58"]},
                  "timeline": [{"bin": 1, "sentences": [{"text": "A person stands.", "cite": ["C7@10:00:58"]}]}],
                  "outcome": "nothing", "headline": {"text": "Unclear from the evidence", "cite": []}},
                 descriptions={"bins": [{"bin": 1, "sentences": [{"text": "A man reaches into a bag.",
                                                                   "cite": ["C7@10:00:59"]}]}]})
    monkeypatch.setattr(narrative.httpx, "post", post)

    stage = NarrativeStage(_backend(), BIN_S, two_calls=True)  # step 3, off by default since it did worse
    written = stage.write(engine, Job(alert["report"], alert["alert"]), _evidence(tmp_path))

    [first], [second] = post.describe_calls, post.calls
    first_text = first["json"]["messages"][1]["content"][0]["text"]
    assert "Look at each bin by itself" in first_text
    assert "crime" not in first_text and "question" not in first_text  # no hint of what happened
    assert first["json"]["response_format"]["json_schema"]["schema"]["properties"]["bins"]["maxItems"] == 3
    second_text = second["json"]["messages"][1]["content"][0]["text"]
    assert "- Bin 1: A man reaches into a bag. [C7@10:00:59]" in second_text
    assert "This is confirmed: treat it as a fact." in second_text
    g = written.generation
    assert g["calls"] == 2 and g["descriptions"] == [{"bin": 1, "text": "A man reaches into a bag. [C7@10:00:59]"}]
    assert g["describe_usage"] == {"prompt_tokens": 7} and g["describe_seconds"] <= g["model_seconds"]
