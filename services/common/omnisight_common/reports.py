"""Incident reports (slice 13, D-74): the values `query` and `reporter` share, and the grounding check, which
`reporter` runs on the model's text and `query` on an operator's edit (OMNI-1403, D-75)."""

from enum import StrEnum


class ReportStatus(StrEnum):
    """A report's generation, in order; `done` and `failed` are final (OMNI-1302)."""

    QUEUED = "queued"  # asked for; waiting for the reporter
    GATHERING_EVIDENCE = "gathering_evidence"  # Algorithm 6 lines 1-10 (OMNI-1303)
    WRITING = "writing"  # line 11, the vision-language model (OMNI-1304)
    DONE = "done"
    FAILED = "failed"  # the reason is in `reports.error`


RUNNING = (ReportStatus.QUEUED, ReportStatus.GATHERING_EVIDENCE, ReportStatus.WRITING)

# The one headline that may cite nothing (D-75): it claims nothing.
UNCLEAR = "Unclear from the evidence"


def sentences(text: str) -> list[str]:
    """The sentences of `text`. A sentence ends at `.`, `!` or `?` outside brackets (a citation id such as
    `V12@0:34.5` has a dot), and takes with it the citation groups that follow its end: "A car stops. [C3@..]"."""
    out, current, depth, i = [], [], 0, 0
    while i < len(text):
        ch = text[i]
        current.append(ch)
        depth += ch == "["
        depth -= ch == "]" and depth > 0
        i += 1
        if ch in ".!?" and depth == 0:
            # the citation groups right after the end belong to this sentence
            while True:
                j = i
                while j < len(text) and text[j] == " ":
                    j += 1
                if j < len(text) and text[j] == "[":
                    k = text.find("]", j)
                    if k == -1:
                        break
                    current.append(text[i:k + 1])
                    i = k + 1
                else:
                    break
            out.append("".join(current).strip())
            current = []
    tail = "".join(current).strip()
    if tail:
        out.append(tail)
    return [s for s in out if s]


def cited(sentence: str) -> list[str]:
    """The citation ids in a sentence's brackets, in order, once each: "[A, B][C]" gives A, B, C."""
    ids: list[str] = []
    depth_start = None
    for i, ch in enumerate(sentence):
        if ch == "[":
            depth_start = i + 1
        elif ch == "]" and depth_start is not None:
            for part in sentence[depth_start:i].replace(";", ",").split(","):
                part = part.strip()
                if part and part not in ids:
                    ids.append(part)
            depth_start = None
    return ids


def ground(text: str, known: set[str]) -> list[dict]:
    """The grounding check (D-74): each sentence with its ids; `grounded` only if it cites at least one id and
    every id it cites is in the evidence."""
    checked = []
    for s in sentences(text):
        ids = cited(s)
        checked.append({"text": s, "citation_ids": ids, "grounded": bool(ids) and all(i in known for i in ids)})
    return checked


def ground_headline(text: str, known: set[str]) -> list[dict]:
    """The headline's grounding check (D-75): as any sentence, except the fixed "Unclear from the evidence" with no
    id, which claims nothing and is not flagged (`claims_nothing`). Empty for no headline (a report before it)."""
    checked = ground(text, known)
    if len(checked) == 1 and not checked[0]["citation_ids"] and checked[0]["text"].rstrip(" .").lower() == UNCLEAR.lower():
        checked[0] |= {"grounded": True, "claims_nothing": True}
    return checked
