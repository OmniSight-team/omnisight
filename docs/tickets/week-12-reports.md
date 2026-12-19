# Sprint 12 · Ahmad — Slice 13: Incident reports

**Sun 13 Dec – Sat 19 Dec 2026 · branch `slice-13-reports`** · read `week-12-shared-rules.md` first
Board: OmniSight Phase B · Assignee: Ahmad

> **By Sat 19 Dec:** a confirmed alert can be turned into a **written incident report**, assembled automatically from
> the footage: a chronological account, every sentence tied to the frames behind it, an evidence gallery, and a
> reports list. The description of what happened comes from a **vision–language model (Qwen-VL) on a GPU**.

**Covers:** FR-7 (first half) · TC-7 (first half)
**Algorithm:** Algorithm 6 (Phase A): retrieve evidence for the incident's time window from both vector collections,
re-rank it, group it into time bins with citation ids, and generate a narrative that uses only that evidence.
**Ships in:** `services/reporter/` (new) · `services/query/` · `frontend/` · `notebooks/`

**Scope this week:** **single-camera reports** first (the plan's own fallback). Multi-camera assembly (AI City),
clickable citations, PDF export, editing and SM-6 are **slice 14, next week**.

---

## The plan, day by day

| Day | Ticket |
|---|---|
| **Sun 13** | OMNI-1300 · Decision first · OMNI-1301 · The vision–language model on a GPU (Modal, into Mon) |
| **Mon 14** | OMNI-1302 · Reports: tables, API and background generation |
| **Tue 15** | OMNI-1303 · Evidence: retrieve, re-rank, time bins, citations |
| **Wed 16** | OMNI-1304 · The narrative, from the evidence only |
| **Thu 17** | OMNI-1305 · The pages: Generate, Report, Reports list |
| **Fri 18** | OMNI-1306 · TC-7 (first half) and the proof |
| **Sat 19** | OMNI-1307 · Docs and merge (after Cyrine's branch) |

---

## OMNI-1300 · The decision, before any code · Sun 13 Dec

- [x] **Git first:** the steps in `week-12-shared-rules.md` ("Before anything", steps 1 and 3): push `master` with
      these tickets, then create and push `slice-13-reports` from it

- [x] **D-74** (D-72 was taken by OMNI-1105), written before building:
  - **The model:** Qwen2.5-VL-7B (or the newest Qwen-VL release at that date, checked and pinned), on a **GPU**;
    how it is served (an OpenAI-compatible server such as vLLM on the GPU machine) and how the system reaches it (a
    URL in `.env`)
  - **One interface, two backends:** the reporter talks to "a vision–language model" through one small client; the
    **GPU endpoint** is the real one, and a **small local model or a fake** is used only for tests and when the GPU
    machine is off (the report then says it was not generated)
  - **The incident window:** for example 30 s before the alert to 30 s after it, from the alert's camera or video
  - **Evidence:** how many frames per time bin, their size, and the citation id format (e.g. `[E3]`)
  - **Grounding rule:** the narrative may state only what the cited frames show; every sentence carries at least one
    citation; a sentence without one is flagged, not shown as fact
  - **Privacy:** footage is sent only to the project's own GPU machine, never to an outside API

## OMNI-1301 · The vision–language model on a GPU (Modal) · Sun 13 – Mon 14 Dec

**Changed (Ahmad, 14 Dec):** not Google Cloud (its GPUs were out of stock everywhere), but **Modal**: a serverless GPU
service that starts the model when it is called and bills per second. The same Modal account is used next week to
run the search and forecasting models for the live cameras.

- [x] **Amend D-74 first:** the model runs on **our own deployment on Modal** (our code, our model weights, our
      account), not on an outside model API; footage goes only to that deployment. The GPU type (for example L4 or
      A10G, enough for Qwen2.5-VL-7B), the idle timeout, and the cost per hour recorded
- [x] **Ahmad:** creates the Modal account and sets up billing himself; the token goes only into `.env` (never the
      repo)
- [x] `services/reporter/modal_app.py` (or similar): Qwen-VL served on Modal behind an **OpenAI-compatible
      endpoint**, protected by a key; it **scales to zero** when idle, so it costs nothing while unused
- [x] A check from the laptop: 8 frames from a held-out crime clip → a short, sensible description; the time per call
      recorded, **cold** (first call, the model loading) and **warm** (p50, max). Cold: not measured (skipped,
      Ahmad 18 Dec)
- [x] `docs/operations-guide.md`: how to deploy, call, stop and check it, its cost per hour, and how to keep it warm
      for a demo
- [x] **Until it works:** the rest of the week goes on with the fake backend (D-74's "two backends")

## OMNI-1302 · Reports: tables, API and background generation · Mon 14 Dec

- [x] Tables (one migration, from Sunday's `master` head): `reports(id, alert_id, narrative, status, generated_by,
      model, created_at, finalised_at)` and `report_citations(id, report_id, segment_id, camera_id, timestamp_s,
      rank)`
- [x] `POST /reports/generate {alert_id}` → `{report_id, status}`: only for a **confirmed** alert; generation runs in
      the **background** with a status (`queued`, `gathering evidence`, `writing`, `done`, `failed`)
- [x] `GET /reports/{id}` → `{narrative, timeline:[{t, text, citation_ids}], citations:[{id, segment_id, camera,
      timestamp_s, thumb_url}], status}`
- [x] `GET /reports?from=&to=&camera_id=` for the list
- [x] Roles: operators and analysts generate and read; the same rules as alerts; tests for 200 / 403 / 401

## OMNI-1303 · Evidence: retrieve, re-rank, time bins, citations · Tue 15 Dec

- [x] From the alert: a short query (the setting, "event coming", the camera), and the incident window
- [x] Retrieve from **both** collections (scene and action vectors), **scoped to the window** and the camera
- [x] **Re-rank** by similarity, **closeness in time** to the alert, and camera (similarity alone gives poor evidence)
- [x] Group into **time bins** (for example 5 s) and give every kept frame a **citation id**
- [x] Tested on hand-made data: frames outside the window never appear; bins are in time order; ids are unique

## OMNI-1304 · The narrative, from the evidence only · Wed 16 Dec

- [x] For each time bin: its frames go to the vision–language model, which describes what is seen (one or two
      sentences, cited with that bin's ids)
- [x] The bins' descriptions become a **chronological account** (a short opening line, then the timeline), each
      sentence keeping its citations
- [x] **Grounding check:** a sentence without a citation, or citing a frame outside the evidence, is flagged
- [x] The model, its version and the time taken are stored with the report

## OMNI-1305 · The pages · Thu 17 Dec

- [x] **Generate report** on a confirmed alert (Alerts page), with a **progress state** while it runs
- [x] **Report page:** the chronological account; the **evidence gallery** (each frame with camera and time); which
      camera and over what window
- [x] **Reports list:** everything generated, searchable by date and camera, newest first
- [x] "Reports" in the sidebar and `/nav` for the reviewing roles (one entry, see the shared rules)

## OMNI-1306 · TC-7 (first half) and the proof · Fri 18 Dec

- [x] **TC-7, first half:** for one confirmed alert from a held-out clip (the replay crash or crime), generate a
      report and confirm it is a structured dossier with every event timestamped and cited; repeat for a second
      alert. Time to generate recorded
- [x] Screenshots: Generate → progress → the report → the list
- [x] `results.md`: TC-7 (first half), the generation time, the model and the GPU

## OMNI-1307 · Docs and merge · Sat 19 Dec

- [x] `requirements-tracker.md`: FR-7 (first half), TC-7 (first half); FR-6 marked **skipped** (verification
      cascade) with the reason, and the vision–language model's new place in the reports
- [x] `docs/architecture/`: the reporter and Algorithm 6
- [ ] After Cyrine's branch is merged: merge `slice-13-reports`, add the `alembic merge heads` migration,
      `uv run pytest` passes
