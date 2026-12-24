"""TC-7, first half (OMNI-1306): is a generated report a structured dossier, every event timestamped and cited?

Reads finished reports from the stack's database and checks each against D-74's dossier and grounding rule;
prints one block per report and, with `--json`, writes the same as JSON. Writes nothing to the database. Run it
inside the stack after generating the reports from the Alerts page:

    docker compose exec reporter /workspace/.venv/bin/python -m reporter.tc7 6 7
    docker compose exec reporter /workspace/.venv/bin/python -m reporter.tc7 6 7 --json /workspace/services/reporter/tc7.json

A report passes when: it is `done`; a vision-language model wrote it (not the fake); it has an opening line and
at least one timeline entry; every entry has a time and at least one sentence; every sentence (the opening's
too) is grounded, i.e. cites at least one id and only ids of the report's evidence; every cited id is a stored
citation. From OMNI-1402 (D-75) the headline is one of those sentences ("Unclear from the evidence" claims nothing
and passes); a report made before it has none, and is not failed for that. TC-7's second half (OMNI-1406): a
report on a site must cite frames of at least 2 of its cameras in its sentences. The time to generate is recorded three ways: from the request to the end (what the operator waits),
the reporter's own run, and the model's call alone.
"""

from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy import create_engine, text

from reporter.settings import settings

REPORT = text("""
    SELECT r.id, r.alert_id, r.status, r.model, r.narrative, r.timeline, r.generation, r.error, r.created_at,
           r.finished_at, COALESCE(a.event_type, 'Manual incident') AS event_type,
           COALESCE(s.video_id, CAST(r.incident->>'video_id' AS integer)) AS video_id,
           COALESCE(s.camera_id, CAST(r.incident->>'camera_id' AS integer)) AS camera_id,
           COALESCE(v.filename, r.incident->>'footage_name') AS filename
    FROM reports r LEFT JOIN alerts a ON a.id = r.alert_id
    LEFT JOIN segments s ON s.id = a.segment_id LEFT JOIN videos v ON v.id = s.video_id
    WHERE r.id = :id
""")
CITATIONS = text("SELECT cite_id, camera_id, video_id FROM report_citations WHERE report_id = :id")
MIN_CAMERAS = 2  # TC-7: "each spanning >= 2 overlapping cameras"


def footage(camera_id: int | None, video_id: int | None) -> str:
    return f"video:{video_id}" if video_id is not None else f"camera:{camera_id}"


def check(row, stored: dict[str, str]) -> dict:
    """`stored`: each stored citation id and its footage (`video:3256`)."""
    g = row["generation"] or {}
    headline = g.get("headline") or []
    opening = g.get("opening") or []
    timeline = row["timeline"] or []
    sentences = headline + opening + [s for e in timeline for s in e.get("sentences", [])]
    cited = {i for s in sentences for i in s["citation_ids"]}
    problems = []
    if row["status"] != "done":
        problems.append(f"status {row['status']}: {row['error']}")
    if row["model"] == "fake" or g.get("backend") == "fake":
        problems.append("written by the fake backend, not a vision-language model")
    if not opening:
        problems.append("no opening line")
    if not timeline:
        problems.append("no timeline")
    for n, e in enumerate(timeline, start=1):
        if not isinstance(e.get("t"), int | float):
            problems.append(f"timeline entry {n} has no time")
        if not e.get("sentences"):
            problems.append(f"timeline entry {n} has no sentence")
    flagged = [s["text"] for s in sentences if not s["grounded"]]
    if flagged:
        problems.append(f"{len(flagged)} of {len(sentences)} sentences not cited")
    unknown = sorted(cited - set(stored))
    if unknown:
        problems.append(f"cites ids that are not stored citations: {unknown}")
    site = (g.get("evidence") or {}).get("site")
    cameras = sorted({stored[i] for i in cited if i in stored})
    if site and len(cameras) < MIN_CAMERAS:
        problems.append(f"cites {len(cameras)} camera(s) of site {site['name']!r}, fewer than {MIN_CAMERAS}")
    waited = (row["finished_at"] - row["created_at"]).total_seconds() if row["finished_at"] else None
    return {
        "report": row["id"], "alert": row["alert_id"], "event": row["event_type"],
        "footage": row["filename"] or f"camera {row['camera_id']}",
        "pass": not problems, "problems": problems,
        "model": row["model"], "revision": g.get("revision"), "gpu": g.get("gpu"),
        "seconds_request_to_done": round(waited, 1) if waited is not None else None,
        "seconds_reporter": g.get("seconds"), "seconds_model": g.get("model_seconds"),
        "usage": g.get("usage"),
        "evidence_frames": len(stored), "bins": len((g.get("evidence") or {}).get("bins", [])),
        "site": site["name"] if site else None, "site_cameras": len(site["members"]) if site else None,
        "cameras_cited": cameras,
        "timeline_entries": len(timeline), "sentences": len(sentences), "flagged": flagged,
        "bins_undescribed": (g.get("grounding") or {}).get("bins_undescribed"),
        "headline": " ".join(s["text"] for s in headline) or None,
        "narrative": row["narrative"],
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("reports", type=int, nargs="+")
    parser.add_argument("--json")
    args = parser.parse_args(argv)
    engine = create_engine(settings.database_url)
    results = []
    with engine.connect() as conn:
        for report_id in args.reports:
            row = conn.execute(REPORT, {"id": report_id}).mappings().first()
            if row is None:
                print(f"report {report_id}: no such report")
                continue
            stored = {r.cite_id: footage(r.camera_id, r.video_id) for r in conn.execute(CITATIONS, {"id": report_id})}
            results.append(check(row, stored))
    for r in results:
        print(f"report {r['report']} (alert {r['alert']}, {r['event']}, {r['footage']}): "
              f"{'PASS' if r['pass'] else 'FAIL'}")
        for p in r["problems"]:
            print(f"  - {p}")
        print(f"  model {r['model']} @ {r['revision']} on {r['gpu']}; request to done {r['seconds_request_to_done']} s, "
              f"reporter {r['seconds_reporter']} s, model call {r['seconds_model']} s")
        print(f"  {r['evidence_frames']} frames in {r['bins']} bins -> {r['timeline_entries']} timeline entries, "
              f"{r['sentences']} sentences, {len(r['flagged'])} not cited")
        if r["site"]:
            print(f"  site {r['site']}: {len(r['cameras_cited'])} of {r['site_cameras']} cameras cited "
                  f"({', '.join(r['cameras_cited'])})")
        if r["headline"]:
            print(f"  HEADLINE: {r['headline']}")
        print("  " + (r["narrative"] or "").replace("\n", "\n  "))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as out:
            json.dump(results, out, indent=2, default=str)
    return 0 if results and all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
