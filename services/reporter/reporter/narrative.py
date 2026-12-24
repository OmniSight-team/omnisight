"""The narrative of a report: Algorithm 6 line 11 and the grounding rule (OMNI-1304, D-74; Phase A Appendix B.6).

    11  R <- LLM.synthesize(E, template = dossier,
                            instruction = "Cite every claim by [cite_id]; introduce no facts not in evidence")

One call, as B.6 writes it: every kept frame (the stored frame image, long side 448 px), each preceded by its
citation id and its time from the alert, in time order and grouped in the 2 s bins of line 8. The dossier
template asks for one opening sentence, then one entry of one or two sentences per bin, every sentence ending
with the citation ids of the frames it describes. The answer is JSON, held to its schema by the server
(vLLM's structured output), so it is parsed, never guessed at.

The answer also names the event in a **headline** (OMNI-1402, D-75), written by the same call after the timeline,
only from what the cited frames show; the alert's type is given to the model as a hint, not as a fact. When the
frames do not show what happened the headline is exactly "Unclear from the evidence".

The grounding check is not a second model: every sentence must carry at least one citation id, and every id it
carries must be one of the report's evidence. The headline is checked like any sentence, except the fixed
"Unclear from the evidence", which claims nothing. A sentence that fails is kept with `grounded: false`, and the
pages show it as "not cited", never as fact.

**A site report (OMNI-1405, D-75)** gets its own prompt: the frames come from several cameras of one site, each
frame preceded by its citation id, its camera ("camera 2", the member's position, with the file or camera name) and
its time on the site's clock, so the model can say which view shows what. A report on footage in no site gets
exactly D-74's prompt.

Two backends behind one interface (D-74): `openai`, the real one (our vLLM deployment on Modal), and `fake`,
fixed sentences citing the ids it is given, for tests and for building the pages before Modal works. A
report written by the fake says so in its first words and stores `model = "fake"`.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import httpx
from omnisight_common.reports import (  # noqa: F401 (re-exported)
    UNCLEAR,
    cited,
    ground,
    ground_headline,
    sentences,
)
from PIL import Image
from sqlalchemy import Engine

from reporter.evidence import Incident, footage_key, incident_of, incident_query
from reporter.worker import Evidence, Job, Written

log = logging.getLogger(__name__)

# D-74's choices, written before the code (OMNI-1300).
# D-74: 448. OMNI-1408 step 2 tried 896 and did worse; back to 448 (D-75, amended 25 Dec).
LONG_SIDE = 448
INSTRUCTION = "Cite every claim by [cite_id]; introduce no facts not in evidence."
SYSTEM = (
    "You write incident reports for security operators from frames of surveillance video. "
    + INSTRUCTION
)
# OMNI-1408 step 1 (D-75, amended 25 Dec): the incident is a question to check against listed outcomes, not a fact;
# the model picks one ("outcome") and the headline says it. Each outcome is defined by what a frame can show.
OUTCOMES = {
    "traffic": {
        "collision": "a vehicle touches or hits a person, another vehicle or an object; a person hit may fall or "
                     "lie on the road",
        "near miss": "a vehicle and a person, or two vehicles, come very close and one brakes, stops or swerves, "
                     "without touching",
        "nothing": "traffic and people move normally: no collision and no near miss",
    },
    "surveillance": {
        "theft": "a person takes an item and hides it in clothing or a bag, or leaves with it without paying",
        "another crime": "a fight, an assault, a robbery, a break-in, or damage to property",
        "nothing": "people behave normally: none of the above",
    },
}
UNCLEAR_OUTCOME = "unclear"


def outcomes_of(domain: str | None) -> dict[str, str]:
    """The outcomes to check for footage of `domain`; footage of no listed domain checks all of them."""
    if domain in OUTCOMES:
        return OUTCOMES[domain]
    merged: dict[str, str] = {}
    for listed in OUTCOMES.values():
        merged |= {k: v for k, v in listed.items() if k != "nothing"}
    return merged | {"nothing": "none of the above happens"}


# OMNI-1408 step 3 (D-74's allowed deviation, D-75 amended 25 Dec): a first call describes each bin by itself, with
# no hint of what happened; the second writes the dossier from those descriptions and the frames.
# Tried and did worse than one call (1 of 5 against 3 of 5); off since (D-75, amended 25 Dec).
TWO_CALLS = False
DESCRIBE = """Below are frames of {what}, in time order, grouped in {bin_s:g}-second bins. Each frame is preceded \
by its citation id{camera} and its time.

Look at each bin by itself and describe what is visible in its frames, in one or two short sentences: people, \
vehicles, objects, where they are, how they move, and whether they touch, fall, lie on the ground or get up. \
Compare the frames inside the bin: say what changes between them. Do not guess what happens outside the bin.

Answer as JSON: {{"bins": [{{"bin": <bin number>, "sentences": [{{"text": "...", "cite": [<citation ids>]}}]}}]}}, \
one entry per bin, in bin order. Cite every sentence with the ids of the frames it describes, for example \
["{example}"]."""

DESCRIPTIONS = """Each bin was first described by itself, without knowing the question (check these against the \
frames; they can be wrong):
{lines}"""

# OMNI-1408 (D-75, amended 26 Dec): a report starts only from an alert an operator confirmed, or from an incident an
# operator reported, so the event is a fact. The model is told so, and its job is to show it in the frames and say
# which outcome it is; "nothing" is not offered. Step 1's question (QUESTION) is kept for the record, off.
EVENT_CONFIRMED = True
CONFIRMED = """{hint} This is confirmed: treat it as a fact. Your job is to show it in the frames.

Which of these is it? Check each against the frames:
{outcomes}
Choose the one the frames show. If they do not show which one, choose "{unclear_outcome}"."""

QUESTION = """{hint} Treat this as a question to check against the frames, not as a fact.

The question: what happened? Check each possible outcome against the frames:
{outcomes}
Choose the one outcome the frames show. If they do not show which one, choose "{unclear_outcome}"."""

DOSSIER = """Write a structured incident dossier as JSON:
- "opening": {{"text": "<one sentence saying what the frames show overall>", "cite": [<citation ids>]}}
- "timeline": one entry per bin, in bin order, {{"bin": <bin number>, "sentences": [{{"text": "...", \
"cite": [<citation ids>]}}]}}, with one or two sentences describing what is visible in that bin's frames{per_camera}.
- "outcome": the outcome you chose, one of {choices}.
- "headline": {{"text": "<one short line saying what happened, as the outcome you chose>", "cite": [<citation \
ids of the frames that show it>]}}. If the outcome is "{unclear_outcome}", the text is exactly "{unclear}" and \
"cite" is empty.

Cite every sentence: in its "cite", list the citation ids of the frames it describes, for example \
["{example}"]. Describe only what is visible: people, vehicles, objects, where they are, how they move, and \
whether they touch, fall, lie on the ground or get up. Do not guess who anyone is, what they intend, or anything \
the frames do not show."""

FRAMES = """

Below are the evidence frames from the alert's footage, in time order, grouped in {bin_s:g}-second bins. Each \
frame is preceded by its citation id and its time relative to the alert (t = the alert's frame).

"""
TEMPLATE = QUESTION + FRAMES + DOSSIER

# A site report (OMNI-1405, D-75): the same dossier, over several cameras that watch one place.
SITE_FRAMES = """

Below are the evidence frames from {count} cameras of one site, "{site}", that watch the same place from \
different positions: {cameras}. Their clocks are aligned. The frames are in time order, grouped in \
{bin_s:g}-second bins. Each frame is preceded by its citation id, its camera and its time relative to the \
incident (t = the incident's moment, seen from {own}).

"""
SITE_TEMPLATE = QUESTION + SITE_FRAMES + DOSSIER


def schema(ids: list[str], bins: int, outcomes: list[str] | None = None) -> dict:
    """The dossier's JSON schema (D-74, amended 18 Dec): each sentence with its `cite` list, whose items can only
    be this report's citation ids. The list may be empty: a sentence the model leaves uncited stays possible, and
    the grounding check flags it. The timeline has at most one entry per bin (D-75, amended 23 Dec): with the
    headline after it, the model otherwise went on inventing bins until its tokens ran out."""
    sentence = {
        "type": "object",
        "properties": {"text": {"type": "string"}, "cite": {"type": "array", "items": {"type": "string", "enum": ids}}},
        "required": ["text", "cite"],
    }
    return {
        "type": "object",
        "properties": {
            "opening": sentence,
            "timeline": {
                "type": "array",
                "maxItems": bins,
                "items": {
                    "type": "object",
                    "properties": {"bin": {"type": "integer"}, "sentences": {"type": "array", "items": sentence}},
                    "required": ["bin", "sentences"],
                },
            },
            # OMNI-1408: the answer to the question, one of the listed outcomes or "unclear".
            "outcome": {"type": "string", "enum": [*(outcomes or []), UNCLEAR_OUTCOME]},
            # After the timeline (D-75, amended 23 Dec): the model names the event from what it has just described.
            "headline": sentence,
        },
        "required": ["opening", "timeline", "outcome", "headline"],
    }


class ModelError(RuntimeError):
    """The narrative cannot be written; the report fails with this message."""


@dataclass(frozen=True)
class Frame:
    evidence: Evidence
    jpeg: bytes | None  # None for the fake, which looks at no image


@dataclass(frozen=True)
class Bin:
    number: int  # 1, 2, ... in time order: what the prompt and the answer call it
    frames: list[Frame]

    @property
    def ids(self) -> list[str]:
        return [f.evidence.cite_id for f in self.frames]

    @property
    def t(self) -> float:
        return when(self.frames[0].evidence)


def when(e: Evidence) -> float:
    """A frame's time on the site's clock (its own time on footage in no site)."""
    return e.site_t if e.site_t is not None else e.timestamp_s


@dataclass
class Prompt:
    incident: Incident
    q_text: str
    bins: list[Bin]
    bin_s: float
    descriptions: list[dict] | None = None  # OMNI-1408 step 3: the first call's, one {"bin", "text"} per bin
    confirmed: bool = EVENT_CONFIRMED  # the event as a fact (True) or as step 1's question (False)

    schema_name = "dossier"

    def schema(self) -> dict:
        return schema([i for b in self.bins for i in b.ids], len(self.bins), list(self.outcomes()))

    def frames(self) -> list[dict]:
        """The bins and their frames, each frame after its id, camera (on a site) and time."""
        site = self.incident.site
        content: list[dict] = []
        for b in self.bins:
            start, end = (rel(when(f.evidence), self.incident) for f in (b.frames[0], b.frames[-1]))
            content.append({"type": "text", "text": f"Bin {b.number} ({start} to {end}):"})
            for f in b.frames:
                where = "" if site is None else f"{self.camera(footage_key(f.evidence.camera_id, f.evidence.video_id))}, "
                content.append({"type": "text", "text": f"[{f.evidence.cite_id}] {where}{rel(when(f.evidence), self.incident)}"})
                content.append({"type": "image_url", "image_url": {
                    "url": "data:image/jpeg;base64," + base64.b64encode(f.jpeg or b"").decode()}})
        return content

    def messages(self) -> list[dict]:
        example = self.bins[0].ids[0]
        site = self.incident.site
        common = {
            "hint": self.hint(), "bin_s": self.bin_s, "example": example, "unclear": UNCLEAR,
            "unclear_outcome": UNCLEAR_OUTCOME,
            "outcomes": "\n".join(f"- {name}: {meaning}" for name, meaning in self.outcomes().items()),
            "choices": ", ".join(f'"{o}"' for o in [*self.outcomes(), UNCLEAR_OUTCOME]),
        }
        head = CONFIRMED if self.confirmed else QUESTION
        if site is None:
            text = (head + FRAMES + DOSSIER).format(**common, per_camera="")
        else:
            text = (head + SITE_FRAMES + DOSSIER).format(
                **common, per_camera=', each saying which camera shows it (for example "Camera 2 shows ...")',
                count=len(site.members), site=site.name, own=self.camera(self.incident.footage),
                cameras=", ".join(f"{m.label} ({m.name})" for m in site.members))
        if self.descriptions:
            text += "\n\n" + DESCRIPTIONS.format(lines="\n".join(f"- Bin {d['bin']}: {d['text']}" for d in self.descriptions))
        content: list[dict] = [{"type": "text", "text": text}, *self.frames()]
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]

    def camera(self, footage: str) -> str:
        member = self.incident.site.member(footage) if self.incident.site else None
        return member.label if member else footage

    def outcomes(self) -> dict[str, str]:
        listed = outcomes_of(self.incident.domain)
        return {k: v for k, v in listed.items() if k != "nothing"} if self.confirmed else listed

    def hint(self) -> str:
        """What the incident is said to be: the alert's type, or the operator's description."""
        # A report is made only on a confirmed alert (the API refuses any other), so saying so is always true.
        confirmed = ", and an operator confirmed it" if self.confirmed else ""
        if self.incident.site is None:
            return f"An automatic detector raised an alert for: {self.incident.event_type} ({self.q_text}){confirmed}."
        own = self.camera(self.incident.footage)
        if self.incident.alert_id is not None:
            return (f"An automatic detector raised an alert on {own} for: {self.incident.event_type} "
                    f"({self.q_text}){confirmed}.")
        if self.incident.description:
            return f"An operator reported an incident seen from {own}: {self.incident.description}."
        return f"An operator reported an incident seen from {own}, without describing it."


class DescribePrompt(Prompt):
    """OMNI-1408 step 3, the first call: each bin described by itself, with no hint of what happened."""

    schema_name = "descriptions"

    def schema(self) -> dict:
        sentence = {
            "type": "object",
            "properties": {"text": {"type": "string"},
                           "cite": {"type": "array", "items": {"type": "string", "enum": [i for b in self.bins for i in b.ids]}}},
            "required": ["text", "cite"],
        }
        return {"type": "object", "properties": {"bins": {"type": "array", "maxItems": len(self.bins), "items": {
            "type": "object", "properties": {"bin": {"type": "integer"}, "sentences": {"type": "array", "items": sentence}},
            "required": ["bin", "sentences"]}}}, "required": ["bins"]}

    def messages(self) -> list[dict]:
        site = self.incident.site
        what = "one camera's footage" if site is None else f"{len(site.members)} cameras of one site that watch the same place"
        text = DESCRIBE.format(what=what, bin_s=self.bin_s, example=self.bins[0].ids[0],
                               camera="" if site is None else ", its camera")
        return [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": [{"type": "text", "text": text}, *self.frames()]}]


def descriptions_of(content: str) -> list[dict]:
    """The first call's answer as [{"bin", "text"}], each text with its citations; bins it skipped are left out."""
    start, end = content.find("{"), content.rfind("}")
    try:
        answer = json.loads(content[start:end + 1]) if start != -1 else None
    except json.JSONDecodeError:
        answer = None
    if not isinstance(answer, dict) or not isinstance(answer.get("bins"), list):
        raise ModelError("the vision-language model's bin descriptions are not the JSON asked for")
    return [{"bin": e["bin"], "text": rendered(e)} for e in answer["bins"]
            if isinstance(e, dict) and isinstance(e.get("bin"), int) and rendered(e)]


def rel(timestamp_s: float, incident: Incident) -> str:
    """A frame's time (on the site's clock) from the incident's frame, e.g. "t-5.1 s", "t+0.0 s"."""
    d = timestamp_s - incident.t_site
    return f"t{'-' if d < 0 else '+'}{abs(d):.1f} s"


@dataclass
class Answer:
    content: str
    usage: dict = field(default_factory=dict)
    finish_reason: str | None = None  # "length": cut off at max_tokens (K-53)


class Backend(Protocol):
    name: str
    model: str
    revision: str | None
    gpu: str | None

    def complete(self, prompt: Prompt) -> Answer: ...


# ---------------------------------------------------------------------------- the frames


def jpeg_of(path: str, long_side: int = LONG_SIDE) -> bytes:
    """The stored frame, resized to `long_side` on its longer side (never enlarged), as a JPEG."""
    with Image.open(path) as image:
        image = image.convert("RGB")
        scale = long_side / max(image.size)
        if scale < 1:
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.save(out, format="JPEG", quality=90)
    return out.getvalue()


def bins_of(evidence: list[Evidence], read_images: bool, long_side: int = LONG_SIDE) -> tuple[list[Bin], list[str]]:
    """The evidence in its bins, numbered 1, 2... in time order, with each frame's image. A frame whose image is
    no longer stored is left out of the prompt and listed (the second value); its citation stays with the report."""
    by_bin: dict[int, list[Frame]] = {}
    missing = []
    for e in sorted(evidence, key=lambda e: (when(e), e.cite_id)):
        jpeg = None
        if read_images:
            if not e.frame_path or not Path(e.frame_path).is_file():
                missing.append(e.cite_id)
                continue
            jpeg = jpeg_of(e.frame_path, long_side)
        by_bin.setdefault(e.bin, []).append(Frame(e, jpeg))
    return [Bin(n, frames) for n, (_, frames) in enumerate(sorted(by_bin.items()), start=1)], missing


# ---------------------------------------------------------------------------- the backends


@dataclass
class OpenAIBackend:
    """Our vLLM server's OpenAI-compatible chat API (on Modal, D-74). Waits long: a cold start loads the
    weights (minutes); the endpoint scales to zero 10 minutes after the last call."""

    url: str
    model: str
    api_key: str
    revision: str | None
    gpu: str | None
    timeout_s: float = 1500.0
    max_tokens: int = 1024
    name: str = "openai"

    def complete(self, prompt: Prompt) -> Answer:
        if not self.url:
            raise ModelError("the vision-language model is not configured (VLM_URL is empty in .env)")
        body = {
            "model": self.model, "messages": prompt.messages(), "max_tokens": self.max_tokens, "temperature": 0,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": prompt.schema_name, "schema": prompt.schema()}},
        }
        try:
            response = httpx.post(self.url.rstrip("/") + "/chat/completions", json=body, timeout=self.timeout_s,
                                  headers={"Authorization": f"Bearer {self.api_key}"})
        except httpx.HTTPError as exc:
            raise ModelError(f"the vision-language model is not reachable ({type(exc).__name__})") from exc
        if response.status_code != 200:
            raise ModelError(f"the vision-language model answered {response.status_code}: {response.text[:200]}")
        answer = response.json()
        choice = answer["choices"][0]
        return Answer(choice["message"]["content"] or "", answer.get("usage") or {}, choice.get("finish_reason"))


@dataclass
class FakeBackend:
    """Fixed sentences citing the ids it is given (D-74: tests, and the pages before Modal works). It looks at no
    image, and says so."""

    name: str = "fake"
    model: str = "fake"
    revision: str | None = None
    gpu: str | None = None

    def complete(self, prompt: Prompt) -> Answer:
        if isinstance(prompt, DescribePrompt):
            return Answer(json.dumps({"bins": [{"bin": b.number, "sentences": [{
                "text": "Fake model: not described.", "cite": b.ids}]} for b in prompt.bins]}))
        first = prompt.bins[0].ids[0]
        timeline = [{"bin": b.number, "sentences": [{
            "text": f"Fake model: {len(b.frames)} frame(s) of this bin, not described.", "cite": b.ids}]}
            for b in prompt.bins]
        return Answer(json.dumps({
            "opening": {"text": "Not written by a vision-language model: the fake backend describes no frame.",
                        "cite": [first]},
            "timeline": timeline,
            "outcome": UNCLEAR_OUTCOME,
            "headline": {"text": "Fake model: no event named.", "cite": [first]},
        }))


# ---------------------------------------------------------------------------- the answer and the grounding check


def parse(content: str) -> dict:
    """The dossier JSON. A server held to the schema returns it whole; a stray fence or a line around it is cut."""
    start, end = content.find("{"), content.rfind("}")
    try:
        answer = json.loads(content[start:end + 1]) if start != -1 else None
    except json.JSONDecodeError:
        answer = None
    if not isinstance(answer, dict) or not rendered(answer.get("opening")) or not isinstance(answer.get("timeline"), list):
        raise ModelError("the vision-language model's answer is not the dossier asked for")
    return answer


def rendered(part) -> str:
    """A sentence object as text with its citations in brackets, as D-74 writes them: {"text": "A car stops.",
    "cite": ["C3@14:05:02"]} -> "A car stops. [C3@14:05:02]"; an entry's sentences joined; a plain string as it
    is (ids the model wrote into the text itself are read by the grounding check too)."""
    if isinstance(part, str):
        return part.strip()
    if not isinstance(part, dict):
        return ""
    if isinstance(part.get("sentences"), list):
        return " ".join(t for t in (rendered(x) for x in part["sentences"]) if t)
    text = part.get("text").strip() if isinstance(part.get("text"), str) else ""
    cite = [i.strip() for i in part.get("cite") or [] if isinstance(i, str) and i.strip()]
    return f"{text} [{', '.join(cite)}]" if text and cite else text


def account(answer: dict, bins: list[Bin], known: set[str]) -> tuple[list[dict], list[dict], list[int]]:
    """The opening's sentences, the timeline (time order, each entry its bin's time and its checked sentences)
    and the bins the model left undescribed. An entry naming no bin of the prompt is kept, placed after the
    previous one, and its sentences are checked like the others."""
    by_number = {b.number: b for b in bins}
    timeline: list[dict] = []
    last_t = bins[0].t
    for entry in answer["timeline"]:
        text = rendered(entry)
        if not isinstance(entry, dict) or not text:
            continue
        b = by_number.get(entry.get("bin")) if isinstance(entry.get("bin"), int) else None
        t = b.t if b else last_t
        last_t = t
        checked = ground(text, known)
        ids = list(dict.fromkeys(i for s in checked for i in s["citation_ids"] if i in known))
        timeline.append({"t": t, "bin": b.number if b else None, "text": text, "citation_ids": ids, "sentences": checked})
    timeline.sort(key=lambda e: e["t"])  # stable: entries of one bin keep the model's order
    described = {e["bin"] for e in timeline}
    return ground(rendered(answer["opening"]), known), timeline, [b.number for b in bins if b.number not in described]


def narrative_of(opening: list[dict], timeline: list[dict]) -> str:
    """The account as one text: the opening line, then one line per timeline entry."""
    lines = [" ".join(s["text"] for s in opening)] + [e["text"] for e in timeline]
    return "\n".join(line for line in lines if line)


# ---------------------------------------------------------------------------- the stage


@dataclass
class NarrativeStage:
    """The `write` stage of the reporter (worker.Stages)."""

    backend: Backend
    bin_s: float
    long_side: int = LONG_SIDE
    two_calls: bool = TWO_CALLS

    def write(self, engine: Engine, job: Job, evidence: list[Evidence]) -> Written:
        incident = incident_of(engine, job)
        bins, missing = bins_of(evidence, read_images=self.backend.name != "fake", long_side=self.long_side)
        if not bins:
            raise ModelError("none of the evidence frames' images is stored any more")
        started = time.perf_counter()
        descriptions, first_usage, describe_seconds = None, {}, None
        if self.two_calls:
            first = self.backend.complete(DescribePrompt(incident, incident_query(incident), bins, self.bin_s))
            if first.finish_reason == "length":
                raise ModelError("the vision-language model's bin descriptions were cut off at its token limit "
                                 "(VLM_MAX_TOKENS)")
            descriptions, first_usage = descriptions_of(first.content), first.usage
            describe_seconds = round(time.perf_counter() - started, 2)
        prompt = Prompt(incident, incident_query(incident), bins, self.bin_s, descriptions)
        answer = self.backend.complete(prompt)
        seconds = round(time.perf_counter() - started, 2)
        known = {e.cite_id for e in evidence}
        try:
            parsed = parse(answer.content)
        except ModelError:
            log.warning("report %s: an answer that is not the dossier (finish %s), ending %r", job.report_id,
                        answer.finish_reason, answer.content[-300:])
            if answer.finish_reason == "length":  # K-53
                raise ModelError("the vision-language model's answer was cut off at its token limit "
                                 "(VLM_MAX_TOKENS) before the dossier was complete") from None
            raise
        opening, timeline, undescribed = account(parsed, bins, known)
        headline = ground_headline(rendered(parsed.get("headline")), known)
        checked = headline + opening + [s for e in timeline for s in e["sentences"]]
        flagged = [s["text"] for s in checked if not s["grounded"]]
        log.info("report %s: %d sentences, %d flagged, model %.1f s", job.report_id, len(checked), len(flagged), seconds)
        return Written(
            narrative=narrative_of(opening, timeline),
            timeline=timeline,
            model=self.backend.model,
            headline=" ".join(s["text"] for s in headline) or None,
            generation={
                "backend": self.backend.name, "model": self.backend.model, "revision": self.backend.revision,
                "gpu": self.backend.gpu, "model_seconds": seconds, "usage": answer.usage,
                "finish_reason": answer.finish_reason,
                "outcome": parsed.get("outcome"), "outcomes": list(prompt.outcomes()),
                "calls": 2 if self.two_calls else 1, "descriptions": descriptions, "describe_seconds": describe_seconds,
                "describe_usage": first_usage,
                "prompt": {"instruction": INSTRUCTION, "long_side": self.long_side, "bins": len(bins),
                           "frames": sum(len(b.frames) for b in bins),
                           "images": sum(f.jpeg is not None for b in bins for f in b.frames), "frames_missing": missing},
                "headline": headline,
                "opening": opening,
                "grounding": {"sentences": len(checked), "flagged": len(flagged), "flagged_sentences": flagged,
                              "bins_undescribed": undescribed},
            },
        )


def backend_from(settings) -> Backend:
    if settings.vlm_backend == "fake":
        return FakeBackend()
    if settings.vlm_backend != "openai":
        raise ValueError(f"VLM_BACKEND must be openai or fake, not {settings.vlm_backend!r}")
    return OpenAIBackend(url=settings.vlm_url, model=settings.vlm_model, api_key=settings.vlm_api_key,
                         revision=settings.vlm_model_revision, gpu=settings.vlm_gpu,
                         timeout_s=settings.vlm_timeout_s, max_tokens=settings.vlm_max_tokens)

