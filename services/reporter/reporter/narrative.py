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
LONG_SIDE = 448
INSTRUCTION = "Cite every claim by [cite_id]; introduce no facts not in evidence."
SYSTEM = (
    "You write incident reports for security operators from frames of surveillance video. "
    + INSTRUCTION
)
TEMPLATE = """An automatic detector raised an alert for: {event} ({q_text}). This is only a hint and may be \
wrong: name an event only if the frames show it.

Below are the evidence frames from the alert's footage, in time order, grouped in {bin_s:g}-second bins. Each \
frame is preceded by its citation id and its time relative to the alert (t = the alert's frame).

Write a structured incident dossier as JSON:
- "opening": {{"text": "<one sentence saying what the frames show overall>", "cite": [<citation ids>]}}
- "timeline": one entry per bin, in bin order, {{"bin": <bin number>, "sentences": [{{"text": "...", \
"cite": [<citation ids>]}}]}}, with one or two sentences describing what is visible in that bin's frames.
- "headline": {{"text": "<one short line naming what happened>", "cite": [<citation ids of the frames that \
show it>]}}, written last, only from what the frames show. If the frames do not show what happened, the text is \
exactly "{unclear}" and "cite" is empty.

Cite every sentence: in its "cite", list the citation ids of the frames it describes, for example \
["{example}"]. Describe only what is visible: people, vehicles, objects, where they are and how they move. \
Do not guess who anyone is, what they intend, or anything the frames do not show."""

# A site report (OMNI-1405, D-75): the same dossier, over several cameras that watch one place.
SITE_TEMPLATE = """{hint} This is only a hint and may be wrong: name an event only if the frames show it.

Below are the evidence frames from {count} cameras of one site, "{site}", that watch the same place from \
different positions: {cameras}. Their clocks are aligned. The frames are in time order, grouped in \
{bin_s:g}-second bins. Each frame is preceded by its citation id, its camera and its time relative to the \
incident (t = the incident's moment, seen from {own}).

Write a structured incident dossier as JSON:
- "opening": {{"text": "<one sentence saying what the frames show overall>", "cite": [<citation ids>]}}
- "timeline": one entry per bin, in bin order, {{"bin": <bin number>, "sentences": [{{"text": "...", \
"cite": [<citation ids>]}}]}}, with one or two sentences describing what is visible in that bin's frames, each \
saying which camera shows it (for example "Camera 2 shows ...").
- "headline": {{"text": "<one short line naming what happened>", "cite": [<citation ids of the frames that \
show it>]}}, written last, only from what the frames show. If the frames do not show what happened, the text is \
exactly "{unclear}" and "cite" is empty.

Cite every sentence: in its "cite", list the citation ids of the frames it describes, for example \
["{example}"]. Describe only what is visible: people, vehicles, objects, where they are and how they move. \
Do not guess who anyone is, what they intend, or anything the frames do not show."""


def schema(ids: list[str], bins: int) -> dict:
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
            # After the timeline (D-75, amended 23 Dec): the model names the event from what it has just described.
            "headline": sentence,
        },
        "required": ["opening", "timeline", "headline"],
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

    def messages(self) -> list[dict]:
        example = self.bins[0].ids[0]
        site = self.incident.site
        if site is None:
            text = TEMPLATE.format(event=self.incident.event_type, q_text=self.q_text, bin_s=self.bin_s,
                                   example=example, unclear=UNCLEAR)
        else:
            text = SITE_TEMPLATE.format(
                hint=self.hint(), count=len(site.members), site=site.name, bin_s=self.bin_s, example=example,
                unclear=UNCLEAR, own=self.camera(self.incident.footage),
                cameras=", ".join(f"{m.label} ({m.name})" for m in site.members))
        content: list[dict] = [{"type": "text", "text": text}]
        for b in self.bins:
            start, end = (rel(when(f.evidence), self.incident) for f in (b.frames[0], b.frames[-1]))
            content.append({"type": "text", "text": f"Bin {b.number} ({start} to {end}):"})
            for f in b.frames:
                where = "" if site is None else f"{self.camera(footage_key(f.evidence.camera_id, f.evidence.video_id))}, "
                content.append({"type": "text", "text": f"[{f.evidence.cite_id}] {where}{rel(when(f.evidence), self.incident)}"})
                content.append({"type": "image_url", "image_url": {
                    "url": "data:image/jpeg;base64," + base64.b64encode(f.jpeg or b"").decode()}})
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]

    def camera(self, footage: str) -> str:
        member = self.incident.site.member(footage) if self.incident.site else None
        return member.label if member else footage

    def hint(self) -> str:
        """What the incident is said to be, for a site report: the alert's type, or the operator's description."""
        own = self.camera(self.incident.footage)
        if self.incident.alert_id is not None:
            return f"An automatic detector raised an alert on {own} for: {self.incident.event_type} ({self.q_text})."
        if self.incident.description:
            return f"An operator reported an incident seen from {own}: {self.incident.description}."
        return f"An operator reported an incident seen from {own}, without describing it."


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
                "name": "dossier", "schema": schema([i for b in prompt.bins for i in b.ids], len(prompt.bins))}},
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
        first = prompt.bins[0].ids[0]
        timeline = [{"bin": b.number, "sentences": [{
            "text": f"Fake model: {len(b.frames)} frame(s) of this bin, not described.", "cite": b.ids}]}
            for b in prompt.bins]
        return Answer(json.dumps({
            "opening": {"text": "Not written by a vision-language model: the fake backend describes no frame.",
                        "cite": [first]},
            "timeline": timeline,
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

    def write(self, engine: Engine, job: Job, evidence: list[Evidence]) -> Written:
        incident = incident_of(engine, job)
        bins, missing = bins_of(evidence, read_images=self.backend.name != "fake", long_side=self.long_side)
        if not bins:
            raise ModelError("none of the evidence frames' images is stored any more")
        prompt = Prompt(incident, incident_query(incident), bins, self.bin_s)
        started = time.perf_counter()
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

