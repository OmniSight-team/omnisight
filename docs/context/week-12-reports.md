# Context notes — Sprint 12 · Ahmad (slice 13, incident reports)

Slice 13, incident reports, 13 – 19 Dec 2026. Tickets in `docs/tickets/week-12-reports.md`; the rules for working
beside Cyrine's slice 15 are in `docs/tickets/week-12-shared-rules.md`. Entries are added as each ticket closes.

---

## OMNI-1300 · The decision, before any code

### Why this ticket exists

Algorithm 6 leaves the model, the window, the re-rank weights, the bin size and the citation format open, and the
verification trace it starts from does not exist (slice 12 skipped). These are fixed in writing before any report
code, so the build and TC-7 are measured against choices made in advance.

### What was done

2026-12-14.

- **Git:** step 1 of the shared rules done. `master` with the sprint-12 tickets pushed to `main` on GitHub
  (`c76c00b`), then the setup commands fixed for the branch name (`a23fc38`: a local `master` pushes with
  `git push origin master:main`; Cyrine's clone uses `main`). D-74 was first committed on `master` by mistake
  (`4be3657`, not pushed); Ahmad created `slice-13-reports` at that commit, reset `master` to `a23fc38` and pushed
  the branch. `master` and `main` both at `a23fc38`, `slice-13-reports` at `4be3657` on GitHub
- **Decision number:** the ticket said D-72, but D-72 already exists (OMNI-1105, 11 Dec), and Cyrine's branch
  `slice-15-mcp` was already pushed with her ticket saying D-73. Ahmad's decision became **D-74**; the shared rules
  and the reports ticket changed to match, Cyrine's side unchanged
- **Read first:** Phase A §3.5.6 and Appendix B.6 (Algorithm 6), FR-7, SM-6, TC-7, A.3 (Qwen2.5-VL); the `alerts`
  table (`camera_id` or `video_id`, `segment_id`, `status` new / confirmed / dismissed); the two Qdrant
  collections `frame_vectors` and `clip_vectors`
- **The model checked on Hugging Face (14 Dec):** `Qwen/Qwen2.5-VL-7B-Instruct` exists, Apache-2.0, 8B, bf16, with
  a vLLM snippet on its card. Newer Qwen models that take images: Qwen3.5-2B / 4B / 9B (Mar 2026), and Qwen3.6,
  Qwen3.8 and Qwen4, which are all 27B or larger. No FP8 or AWQ version of the small Qwen3.5 models was seen on the
  first listing page. Kept: Phase A's Qwen2.5-VL-7B
- **D-74 written:** the model and how it is served and reached; one client with a fake; only confirmed alerts; the
  query made from the alert (a **Deviation**, no verification trace); ±30 s; B.6's three retrievals; re-rank
  0.5 / 0.3 / 0.2, top 12; 2 s bins; `[C3@14:05:02]` / `[V12@0:34.5]` citations; one synthesis call; the
  grounding rule; what is stored; privacy
- **Where D-74 differs from the ticket's examples, Phase A wins:** 2 s bins (ticket: "for example 5 s"), citation
  ids `format(camera, timestamp)` (ticket: `[E3]`), one synthesis call (OMNI-1304 describes one call per bin; that
  would be a deviation from line 11, written only if the single call fails), and no small local model (the laptop
  has no GPU)

### Verification performed

- D-72 and D-73 checked as taken (`docs/decisions.md`, `docs/tickets/week-12-mcp.md`, `slice-15-mcp` on GitHub)
- Algorithm 6's steps compared line by line with D-74: lines 2–11 kept as written; line 1 is the one deviation

### Not verified

- The model's commit hash (pinned at the first download, OMNI-1301)
- Whether an official 4-bit Qwen2.5-VL-7B exists, for a T4 (OMNI-1301)
- Whether 12 frames at 448 px fit in one call within the model's context and an acceptable time (OMNI-1304)
- The licences of the Qwen3.5 models (not needed, not chosen)

### Result

D-74 agreed before any code; `slice-13-reports` created from `master` and pushed. OMNI-1300 done.

---

## OMNI-1301 · The vision–language model on a GPU (Modal)

### Why this ticket exists

D-74 puts Qwen2.5-VL on a GPU of our own; the laptop has none. Every later ticket (the narrative, the pages, TC-7)
needs the model answering from the laptop, and its cost and how to start and stop it have to be known.

### What was done

2026-12-14 (in progress).

- **First on Google Cloud, then changed:** a VM plan was written first (a setup script for an L4 VM, SSH tunnel,
  firewall rules to Ahmad's IP, guide section). Ahmad changed the ticket the same day: Google Cloud's GPUs were out of
  stock everywhere, so **Modal**. The VM script (`scripts/gpu/vlm_setup.sh`, never committed) and its
  `.gitattributes` line are to be removed; the guide section, `.env.example` and the check script were rewritten
- **D-74 amended first** (the ticket's first box): our own deployment on Modal, not an outside model API; one L4,
  4 cores, 32 GiB; about $1.19 an hour while a container runs, from Modal's per-second prices read on 14 Dec
  (L4 $0.000206, core $0.0000131, GiB $0.00000222); 10 minutes idle then scale to zero; at most one container;
  protected by Modal's proxy auth; the model revision pinned. Modal's docs and the client were read for each
  setting, not taken from memory:
  - `@app.server(...)` parameters from the SDK reference (`gpu`, `cpu`, `memory`, `volumes`, `port`,
    `startup_timeout`, `scaledown_window`, `min_containers`, `max_containers`, `unauthenticated`); Modal's vLLM
    example for the image (CUDA 12.9 devel, Python 3.12, `vllm==0.21.0`, `transformers==5.8.1`) and the
    `@modal.enter` / `@modal.exit` start and stop
  - GPU names: `"L4"` is valid; `"A10G"` is not (Modal lists `"A10"`)
  - `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET`: not on the docs pages read, confirmed in the Modal client's own source
    (`modal.config`, 1.7.0). Proxy tokens: `modal workspace proxy-tokens create`, sent as `Bearer wk-….ws-…`
    (the CLI's help)
- **The revision:** `Qwen/Qwen2.5-VL-7B-Instruct` @ `cc594898137f460bfe9f0759e9844b3ce807cfb5`, from Hugging
  Face's API on 14 Dec (last modified 6 Apr 2025; five safetensors files)
- `services/reporter/modal_app.py` (new): the app `omnisight-vlm`, class `Server`; vLLM serves the pinned model on
  port 8000, bf16, 16k context, up to 16 images of at most 448 × 448 pixels, no video; weights in the volume
  `omnisight-hf-cache`, vLLM's compile cache in `omnisight-vllm-cache`; `VLM_MIN_CONTAINERS=1` at deploy keeps one
  warm for a demo. `services/reporter/pyproject.toml` (new, no dependencies yet): `services/*` are workspace
  members, so the folder needs one; `uv.lock` gains the member (6 lines). Modal itself is not a dependency: the
  deploy runs `uv run --with modal`
- `scripts/check_vlm.py` (new): 8 frames spread evenly over a clip, long side 448 px, JPEG, one chat call with each
  frame's time; 6 calls, the first reported as **cold** (nothing is sent before it, so it carries the whole start),
  the other 5 as **warm** (p50, max); timeout 25 minutes for the first ever start, which also downloads the weights
- `.env.example`: the slice 13 block (`VLM_URL`, `VLM_MODEL`, `VLM_API_KEY`, `MODAL_TOKEN_ID`,
  `MODAL_TOKEN_SECRET`), per the shared rules. `docs/operations-guide.md` section 10: set up once, deploy, check,
  list, logs, keep warm, stop, cost. `scripts/README.md`: the check script
- **The clip for the check:** `Shoplifting027_x264.mp4`, held-out in `datasets/splits/ucf_crime.csv`, already in
  `My Drive/omnisight/uploads_to_encode/` (OMNI-919's proof clip)

### Verification performed

- `modal_app.py` imported with the Modal client 1.7.0: the app and the `@app.server` arguments are accepted
- The check script's frame reading on a local CCD clip (`000026.mp4`: 8 frames, 0.3–4.7 s, about 25 KB each);
  `ruff` clean on both files

### Not verified

- Everything on Modal: no account yet (Ahmad creates it and sets up billing)
- Whether vLLM 0.21.0 serves Qwen2.5-VL with these arguments, the cold and warm times, and the description
- Whether Modal holds a request open through a cold start of several minutes, or answers first with an error the
  client must retry

### Closed (18 Dec)

Ahmad ran `check_vlm.py` on Modal: `Qwen/Qwen2.5-VL-7B-Instruct` served on an A10G (no L4 was free; the GPU is a
fallback list, D-74), warm p50 1.13 s, max 1.38 s. Call 1 hit a warm container, so there is no cold number, and
Ahmad chose to skip measuring it: recorded as **not measured** in `results.md`. Every report in OMNI-1306 also ran
warm, so whether Modal holds a request open through a cold start stays unverified. OMNI-1301 closed.

---

## OMNI-1302 · Reports: tables, API and background generation

### Why this ticket exists

FR-7 needs a report to be asked for on a confirmed alert, written in the background (the model takes seconds to
minutes) and read back with its timeline and evidence. The tables, the API and the loop come first, so OMNI-1303
(evidence) and OMNI-1304 (the narrative) only fill in the two stages.

### What was done

2026-12-14.

- **The tables** (`services/query/app/models.py`, at the end of the file as the shared rules ask; migration
  `e1a7c3d9b5f2_create_reports.py` from `master`'s head `d5f2b8c4a6e1`): the ticket's columns, plus what D-74 and the
  API need. `reports`: `timeline` (JSONB, the account sentence by sentence with its citation ids), `error` (why it
  failed), `generation` (JSONB, what D-74 stores: model revision, GPU, time taken, `Q_text`, `R`, weights, `N`) and
  `finished_at`. `report_citations`: `cite_id` (D-74's `C3@14:05:02` / `V12@0:34.5`) and `video_id` (an alert can be
  on a video). The database keeps it consistent: a final report has `finished_at`, a failed one has `error`, a
  citation is on a camera or a video, and a citation id is unique within its report. A report goes with its alert
  (CASCADE); a pruned frame leaves its citation (SET NULL)
- **The statuses** (`omnisight_common/reports.py`, new, shared by `query` and `reporter`): `queued`,
  `gathering_evidence`, `writing`, `done`, `failed` (the ticket's words, with underscores)
- **The API** (`services/query/app/reports.py`, two lines in `main.py`):
  - `POST /reports/generate {alert_id}`: 404 if there is no alert, 409 if it is not confirmed; 202 with a new
    `queued` report; **200 with the existing one** while one is running or once one is done (two clicks never start
    two generations, and the GPU is not paid twice); after a failure a new one is queued. The alert row is locked,
    so two requests at once cannot both queue
  - `GET /reports/{id}`: status, alert's event, camera or video, who asked, the narrative, the timeline, the
    citations in time order with camera, time, rank and thumbnail, the error, the model
  - `GET /reports?from=&to=&camera_id=`, plus `video_id` and `status`: newest first; `from` / `to` bound when it was
    asked for
  - **Roles:** operators and analysts generate and read; admins and others get 403, no token 401. The ticket says
    "operators and analysts generate and read"; Phase A's use case "Generate Forensic Dossier" is theirs too. Today
    `/nav` shows Incident Reports to analysts and admins: OMNI-1305 changes that entry to the reviewing roles
- **The background generation: a new `reporter` service** (`services/reporter/`, its Dockerfile and a block at the
  end of `docker-compose.yml`), as `pfm` is: no port, raw SQL over the tables `query` owns. It claims the oldest
  queued report (`FOR UPDATE SKIP LOCKED`), sets `gathering_evidence`, runs the evidence stage, sets `writing`,
  runs the writing stage, then stores the narrative, the timeline and the citations in **one transaction** as
  `done`. Any error ends it `failed` with the reason and keeps nothing half-written. At start it queues again any
  report a restart caught mid-way. Why a service and not a background task in `query`: a report outlives a
  `query` restart, and the slow part (the model) never holds an API worker
- **The stages are passed in:** OMNI-1303 and OMNI-1304 build them. Until then the service runs `NotBuiltStages`,
  and a report asked for now ends `failed` with "evidence retrieval is not built yet (OMNI-1303)", rather than
  inventing evidence. The stages get the engine, not an open connection, so the writing stage never holds a
  transaction open while it waits on the model
- `services/reporter/pyproject.toml` now has its dependencies (common, SQLAlchemy, psycopg, pydantic-settings);
  `uv.lock` gains them

### Verification performed

- `services/query/tests/test_reports.py` (9 tests) and `services/reporter/tests/test_reporter_worker.py` (6), on the
  test database: 15 passed. They cover 202 then 200 for the same alert, a new one after a failure, 409 / 404,
  a running report showing only its status, a done one with its timeline (an entry of another shape left out) and
  citations in time order, the list's order and filters, 401 / 403 / 200 on all three routes, the database
  constraints, every status in order while the stages run, a failure in either stage (reason kept, nothing
  stored), the not-built message, oldest first one at a time, and the restart
- The migration rendered as SQL, downgraded and upgraded again on the test database; one Alembic head
- `ruff`: only B008 (`Depends` / `Query` in defaults), the codebase's FastAPI pattern, as in `alerts.py`
- **The whole suite:** 925 passed, 1 skipped. A first run with only Postgres up had 25 failed and 26 errors, all
  in tests that need RabbitMQ or Qdrant (the publisher, the consumers, the embedding jobs); with both started,
  none failed
- **On the running stack** (Docker Desktop started for it; `postgres`, `rabbitmq`, `qdrant`, `query`, `reporter`):
  - the stack's database migrated with the documented command: `d5f2b8c4a6e1 -> e1a7c3d9b5f2`
  - **found and fixed:** the first `reporter` container stopped with "No module named reporter": the package is not
    installed (`package = false`) and was not on the path. `pfm` gets around it with uvicorn's `--app-dir`; the
    reporter's Dockerfile now sets `PYTHONPATH=/workspace/services/reporter`. After that it starts and logs
    "reporter started, looking for queued reports every 2.0 s". The tests could not catch this: they put the
    folder on the path themselves
  - through the real API on the stack's one confirmed alert (#14, camera 2456, "Sustained motion in zone"), with a
    token minted inside `query` for the seeded operator (no password typed): `POST /reports/generate` → 202,
    report 1 `queued`; again → 200, the same report; 2 s later `GET /reports/1` → `failed`, "evidence retrieval is
    not built yet (OMNI-1303)", `finished_at` set, no narrative or citations; the reporter's log the same; no token
    → 401. Report 1 is left in the stack's database as the record of this check

### Not verified

- A report reaching `done` on the stack: it needs OMNI-1303 and OMNI-1304's stages

### Result

The tables, the API and the background loop work on the running stack; every report fails with a clear message
until the evidence and the narrative stages exist (OMNI-1303, OMNI-1304).

---

## OMNI-1303 · Evidence: retrieve, re-rank, time bins, citations

### Why this ticket exists

Algorithm 6 lines 1-10: before the model writes anything, the report needs the frames it may cite, each with an
id, in time order. FR-7's "every claim cited" depends on this list being right: only the alert's footage, only
the incident window.

### What was done

2026-12-15.

- `services/reporter/reporter/evidence.py` (new), D-74 line by line:
  - **Line 1:** the alert, its frame and its setting from the database (`load_incident`); `Q_text` by D-74's
    template ("Event coming: crime" on surveillance → "surveillance footage of a crime"; a rule alert's event type
    in lower case)
  - **Line 2:** both text vectors from `ai-workers`' `/encode/text` and `/encode/clip-text`, the routes search uses,
    refused if they come from another model than the pinned one
  - **Line 3:** the window as a Qdrant filter: the frame's `footage`, `captured_at` within ±30 s, the pinned model
  - **Line 4:** the three searches, `K1 = K2 = 50`; `e_c*` is the alert frame's own clip vector (`retrieve` by its
    segment id), its search skipped when it has none
  - **Lines 5-7:** `score = 0.5·sim + 0.3·temporal + 0.2·spatial`, `sim` min-max scaled per list (an all-equal list
    scales to 1), an item's best score kept, top 12
  - **Lines 8-10:** 2 s bins, line 9 keeping every frame of the one footage, citation ids in time order
- **Settled while building, written into D-74 (amended 15 Dec):** the footage and time are the alert's **frame's**
  (a replay alert is on the replay camera but its frame is the stored clip's); the window is filtered on
  `captured_at`; ties go to the closer, then earlier frame; the camera's clock is Asia/Jerusalem; a repeated id
  gets `-2`, `-3`; no evidence or no frame → the report fails, saying so
- `worker.py`: the evidence stage now returns `Gathered` (the frames, and how they were found); the worker stores
  the second part with the report as `generation.evidence`. `Evidence` carries the bin, the frame path and the
  score for OMNI-1304
- `__main__.py`: the service runs the real evidence stage; the writing stage is still OMNI-1304's, so a report now
  gathers its evidence and then fails with "the narrative is not built yet (OMNI-1304)"
- Service wiring: `qdrant-client` and `httpx` in the reporter's dependencies; `QDRANT_HOST` and
  `AI_WORKERS_BASE_URL` in its compose block, Qdrant in its `depends_on` (`ai-workers` not, as for `query`: it
  takes minutes to load, and without it a report fails saying the text encoder is not reachable); settings for
  the encoders' URL and the time zone

### Verification performed

- `services/reporter/tests/test_evidence.py` (10 tests, hand-made data as the ticket asks):
  - the pure steps: the query from the alert and its setting; the scaling; the re-rank's arithmetic (an item
    found twice keeps its best score; order 1.0, 0.7, 0.6, 0.44); the id formats (`V12@0:34.5`, `V12@1:02:03.4`,
    `C3@13:00:00` in Jerusalem time); 2 s bins as floor(t / 2); three frames in one second → `-2`, `-3`
  - the whole stage on an in-memory Qdrant and the test database: a camera with frames at -40, -25, -3, 0, +0.4,
    +12, +29, +31 s → exactly the six inside the window; **never** the frames at -40 and +31, the other camera's
    frame at the same moment (the most similar of all), or a frame of another model revision; bins in time order;
    ids unique. A replay alert finds its evidence in the stored clip (10, 34.5, 50 s; not 64.6), with the replay
    camera's setting in the query. No vectors in the window → a clear failure; a pruned alert frame → a clear failure
- The worker's 6 tests, updated for `Gathered`: 16 passed in all
- **On the running stack** (`postgres`, `qdrant`, `query`, `ai-workers`, `reporter`; the reporter's image rebuilt
  for its new dependencies): `POST /reports/generate` on alert 14 → report 2 `queued` (202; report 1 had failed, so
  a new one); it ended `failed` with "the narrative is not built yet (OMNI-1304)", i.e. the evidence stage passed.
  The same stage run inside the container on alert 14 (camera 2456, a rule alert): `Q_text` "sustained motion in
  zone"; the frame search found 50 (the limit), both clip searches 0 (the camera has 113 frame vectors and no clip
  vectors, D-32); 12 kept frames from 7.9 s to 0.07 s before the alert, 5 bins, ids unique
  (`C2456@14:47:29` to `C2456@14:47:29-5`), in 1.2 s
- `ruff` clean on the reporter

### Not verified

- The clip searches on real data: the stack's one confirmed alert is on a camera without clip vectors. Stored videos
  (3246, 3247) have both kinds, but their alerts are not confirmed, and confirming one is an operator's decision
- A report reaching `done`: OMNI-1304

### Found

- **K-48:** on a real camera only the frame search finds anything (no clip vectors on this laptop)
- **K-49:** the kept frames bunch up: all 12 in the 8 s before alert 14, 5 in one second, none after it. That is
  Algorithm 6 with D-74's weights as written; whether to spread them is for OMNI-1304 / 1306, as a deviation first

### Result

The evidence of a report is gathered as Algorithm 6 lines 1-10 say, only from the alert's footage within 30 s,
in time order with unique citation ids, on hand-made data and on the stack.

## OMNI-1304 · The narrative, from the evidence only

### Why this ticket exists

Algorithm 6 line 11: the model writes the account from the evidence frames, and FR-7's "every claim cited" is
enforced: a sentence that does not cite the evidence must never read as fact.

### What was done

2026-12-16.

- **Ticket vs D-74, said before building:** the ticket describes one model call per bin; D-74 follows B.6's one
  call over all the evidence. Built as one call, with the frames grouped by bin in the prompt and one answer entry
  per bin, which meets the ticket's "one or two sentences per bin, cited with that bin's ids". Per-bin calls stay
  a deviation, used only if the one call proves too slow or too long
- `services/reporter/reporter/narrative.py` (new):
  - **The prompt:** D-74's instruction as the system message; the alert's event and `Q_text`; then "Bin 1 (t-1.8 s
    to t-0.1 s):" and each frame as `[cite_id] t-1.8 s` followed by its image (the stored frame, long side brought
    down to 448 px, JPEG)
  - **The answer:** JSON (`opening`, `timeline: [{bin, text}]`) held to its schema by vLLM's structured output,
    temperature 0
  - **The grounding check:** sentences split outside brackets (ids like `V12@0:34.5` have dots), each keeping the
    citation groups after it; `grounded` only with at least one id, all in the evidence. Flagged sentences are kept,
    marked, and listed under `generation.grounding`
  - **Two backends** (D-74): `openai` (our vLLM on Modal: `VLM_URL`, `VLM_API_KEY`, 25 min timeout for a cold
    start) and `fake` (fixed sentences citing each bin's ids, opening "Not written by a vision-language model",
    `model = fake`). Not configured / not reachable / an error status / not the dossier → the report fails with
    that reason
  - **Stored:** the narrative, the timeline (time, bin, valid ids, checked sentences), and under `generation` the
    backend, model, revision, GPU, the model's time and tokens, frames and images sent, the grounding summary
- `settings.py`: `VLM_BACKEND`, `VLM_URL`, `VLM_MODEL`, `VLM_API_KEY`, `VLM_MODEL_REVISION` (the pinned hash),
  `VLM_GPU`, timeout, max tokens. `__main__.py` runs the real writing stage. Compose: the reporter mounts
  `frame_storage` read-only (the images). `pillow` added to the reporter
- `query`: the report's API now returns each timeline entry's `sentences` (with `grounded`) and the
  `generation` record, for OMNI-1305's page to show "not cited"
- D-74 amended (16 Dec) with the details above; `.env.example` and the operations guide gained `VLM_BACKEND`

### Verification performed

- `services/reporter/tests/test_narrative.py` (13 tests): sentence splitting with dotted ids and trailing citation
  groups; uncited and unknown-id sentences flagged; a non-dossier answer refused; 1280 × 720 → 448 × 252 and a
  320 × 240 frame not enlarged; bins numbered in time order, a missing image left out and listed; **the call
  itself** (HTTP replaced by a stand-in): one request, Bearer key, the 25 min timeout, structured output, every
  frame's id and time in order with 5 images, the account in time order with 2 of 5 sentences flagged; a skipped
  bin recorded; connection refused / timeout / 503 / no URL → the report's reason; the whole worker loop with the
  fake → `done`; the stored revision equals `modal_app.py`'s pin. Reporter tests: 29 passed. The report API's
  tests: 9 passed (the done-report test now checks `sentences` and `generation`)
  - Four tests failed at first because of their own data (frames put in the wrong 2 s bins, a camera id with no
    row), and one showed the fake stored "5 images" though it reads none: the code now stores the images actually
    sent (0 for the fake) and the frames separately
- **On the running stack** (reporter image rebuilt): alert 14 → report 3, with `VLM_BACKEND=openai` and no
  `VLM_URL`: `failed`, "the vision-language model is not configured (VLM_URL is empty in .env)", no narrative. Then
  one pass with the fake inside the reporter container → report 4 `done` in 1.4 s: 12 frames in 5 bins, 6
  sentences, 0 flagged, read back through `GET /reports/4` (5 timeline entries, 12 citations). The same evidence's
  real prompt: all 12 images read from `/data/frames`, 320 × 240, 174 kB in all. The evidence differed from
  OMNI-1303's run (now frames up to 14:47:30): camera 2456 is still live, so its window keeps filling
- `ruff` clean on the reporter (the query router's B008 is the codebase's accepted FastAPI pattern)

### Not verified

- **Anything the real model writes:** the Modal endpoint is not set up yet (OMNI-1301). Whether Qwen follows the
  template, cites properly, how many sentences get flagged, and how long a call takes are for OMNI-1301's check and
  OMNI-1306
- K-49 (the evidence bunching in time) is not touched: whether it hurts the account shows only with the real model

### Result

The writing stage is built as D-74 says: one call, one entry per bin, every sentence checked against the evidence
and flagged if it is not cited, with the model, its revision, the GPU and the times stored. Proven with a stand-in
and the fake; the real model's output waits on Modal.

## OMNI-1305 · The pages: Generate, Report, Reports list

### Why this ticket exists

FR-7 is something an operator does: confirm an alert, ask for its report, read the account with its evidence, and
find it again later. The grounding rule also has to be visible: a sentence the check flagged must read as "not
cited", never as fact.

### What was done

2026-12-17.

- **Alerts page** (`alerts/page.tsx`, shared): a confirmed alert gets **Generate report** (operators and analysts).
  It calls `POST /reports/generate` and opens the report; asking again opens the same report (the API's rule)
- **Report page** (`reports/[id]/page.tsx`, new):
  - While it runs: the three steps (waiting, gathering the evidence, writing the account) with the current one
    lit, the seconds so far, and a note that the model's first start can take minutes; refreshed every 2 s
  - When done: event, footage, window (±30 s around the alert, from `generation.evidence`), the grounding summary;
    the opening sentence and the timeline, each citation a link to its frame in the gallery; a flagged sentence
    in muted italics with a **not cited** tag; an id outside the evidence in red; the evidence gallery in time
    order (thumbnail, id, camera or video, time; a video frame opens the player there); how it was made (model,
    revision, GPU, times, the evidence query). A report written by the fake says so in a banner at the top
  - When failed: the reason, "nothing was written", and **Try again** (a new report on the same alert)
- **Reports list** (`reports/page.tsx`, new): newest first; filters for camera, from/to day (sent as the start and
  end of the day in the browser's zone) and status; refreshed every 3 s while one is still running
- `reports/shared.tsx`: the wording (event, footage, status), the times and the controls both pages use
- **Shared files, one entry each, as the shared rules say:**
  - `nav.py`: the existing `/reports` entry was set for analysts and admins, but the reports API (OMNI-1302)
    serves operators and analysts and refuses admins. Set to **operators and analysts**, so no one sees a page
    that refuses them
  - `sidebar.tsx`: `/reports` is a built page, under "Watch" after Alerts
  - `api-client.ts`: a "Slice 13" block at the end (types, `generateReport`, `getReport`, `listReports`)

### Verification performed

- `tsc --noEmit` clean; ESLint: no finding in the new code (4 older warnings in `api-client.ts`)
- `test_reports.py` gained a nav test (operator and analyst see `/reports`, admin does not): with the auth tests,
  39 passed
- **In the browser on the running stack** (`https://localhost`, Ahmad signed in as the operator):
  - Sidebar shows "Incident reports"; Alerts → Confirmed → alert 14 shows **Generate report**; clicking it opened
    report 4 (the fake's, done the day before): the banner, the window 14:47:00 to 14:48:00, "Every sentence (6)
    cites the evidence", the timeline with its citation links, the 12-frame gallery, the "how it was made" line
  - The list: 4 reports newest first with their status; From and To set to 16 Dec → the two of that day
  - The running state: with the reporter stopped, a queued report (report 5, on alert 14, put in the stack's
    database for this check) showed "Waiting for the reporter"; once the reporter was started again, the page
    turned to **Failed** by itself: "the text encoder is not reachable (ConnectError)", because `ai-workers` was
    not started that day. A real failure, shown as it should be
  - No console errors

### Not verified

- **A "not cited" sentence on screen:** the fake's sentences all cite their ids, so the stack has no flagged
  sentence to show. The data it uses is checked (API test with a flagged sentence); its look waits for the real
  model's reports, or OMNI-1306
- The steps "gathering" and "writing" seen live: the stack's report failed at the first step. Their look is the
  same component as "waiting"
- Admin's view: by the API test only

### Result

An operator can ask for a report on a confirmed alert, watch it run, read the account with every citation linked
to its frame, and find it again in the list by day and camera. Report 5 stays in the stack's database as the
record of the running-state check.

## OMNI-1306 · TC-7 (first half) and the proof

### Why this ticket exists

TC-7's first half: a report on a confirmed alert from held-out footage must be a structured dossier, every event
timestamped and cited, written by the real model, with its time recorded. This is the slice's proof.

### What was done

2026-12-18.

- **Before Modal (morning):** the held-out alerts **#67** (crime, `Shoplifting027` at 15.6 s) and **#66** (crash,
  CCD `000284` at 1.5 s) found; their evidence run read-only: both use all three searches, but #67's 12 frames lie
  within 1.3 s in one bin (added to K-49). `services/reporter/reporter/tc7.py` written: the TC-7 check per report
  (done, not the fake, opening, every entry timed, every sentence grounded, every id stored; the time three ways)
- **Modal up (Ahmad, evening):** `check_vlm.py` passed warm; the proxy token had to be allowed into the `main`
  environment; no L4 was free, so the GPU became the fallback list L4 → A10G → L40S. Documented in §10 and D-74
  (amended 18 Dec, with the cost per GPU from Modal's prices); `modal_app.py` now prints its GPU at each start (from
  the next deploy); the reporter stores the GPU as "L4, A10G or L40S (Modal)" and a result names the one it got,
  read with `nvidia-smi` in the container: an **A10G** for every call today. `results.md`: the check (warm p50
  1.13 s, max 1.38 s, cold not yet)
- **TC-7 on #67 as written (Ahmad: first, and record it):** #67 confirmed, **Generate report** → report 6 in 17.7 s
  (model 4.67 s). **Fail:** 3 of 3 sentences carry no citation; one bin, one timeline line. Recorded
- **The report page showed video evidence in camera time** (`02:00:15` instead of `0:15.5`): a replay alert sits on
  a camera, but its evidence is the stored video. Fixed: the page reads the footage from `generation.evidence`
  and each citation's own video; the window's start is clamped at 0:00 on a video. (The dev server does not see
  edits on the Windows mount; `docker compose restart frontend` after each)
- **The per-bin limit (approved by Ahmad):** `PER_BIN = 2` in `evidence.py`'s re-rank, `per_bin=None` keeps
  Algorithm 6 as written; a test; D-74 deviation. #67's evidence: 7 bins over -1.9 to +25.3 s
- **The citations, still none with the limit** (#67 unstored: 8 of 8 uncited): the model fills the JSON shape and
  ignores "end every sentence with the ids in brackets". **Fix (D-74 amendment):** each sentence is
  `{"text", "cite": [ids]}` in the structured answer, the ids limited to the report's by an enum in the schema, the
  list allowed empty so an uncited sentence is still possible and still flagged. Stored and checked as before
  (`rendered` turns it into "text [ids]"). Tests: the schema's enum, the rendering, an empty list flagged
- **#67 with both, unstored:** 8 of 8 cited, 7 bins. **#66 in the product:** confirmed, Generate → report 7 in
  17.4 s (model 13.63 s): **5 of 5 cited, 3 timestamped lines, TC-7 check PASS**. Read by eye against the frames:
  mostly right; "a red vehicle enters from the left" at 2.0-2.4 s is not in those frames; the cut-in (the crash)
  is not described
- Screenshots in `docs/evidence/reports/`: confirmed alerts with Generate, progress (waiting, writing), report 7,
  report 6, the list
- **#67 stored with the final pipeline (report 8):** the API hands back report 6 for #67, so report 8 was queued for
  #67 with one `INSERT` into the stack's `reports` table; the reporter ran it as usual: 12 frames in 7 bins, 4 lines,
  **5 of 5 cited**, reporter 26.4 s, model 18.0 s, A10G. `python -m reporter.tc7 8 7 6`: 8 PASS, 7 PASS, 6 FAIL

### Verification performed

- Reporter tests: 31 passed (the per-bin test, the `cite` test, the old text form still parsed); ruff clean;
  `tsc` clean after the page fix
- On the stack: reports 6 and 7 through the browser as the operator; `python -m reporter.tc7 6 7`: 6 FAIL, 7 PASS;
  the GPU from `nvidia-smi` in the serving container (NVIDIA A10, 23,028 MiB) for both
- The page after the fix: report 6 shows `Shoplifting027_x264.mp4`, window 0:00.0 to 0:45.6, times 0:14.4...

### Not verified

- Report 8 (#67, final pipeline) was queued straight into the database, since the API returns report 6 for #67; its
  time is the reporter's, not a click-to-done time, and its text was not read against the frames
- The cold start (every call today hit a warm container); a run on an L4 or L40S
- Whether each cited frame shows what its sentence says: one sentence of report 7 does not, and nothing checks it

### Result

TC-7's first half fails with D-74 as written (no citations, one bin) and passes with the
per-bin limit and the cited answer on two stored held-out alerts: report 7 (#66, 17.4 s) and report 8 (#67,
26.4 s in the reporter), both 5 of 5 cited, A10G warm. TC-7's first half passes.

---

## OMNI-1307 · Docs and merge

### Why this ticket exists

The week ends with the reports written into the tracker and the architecture, and both branches merged into `master`
in the agreed order: Cyrine's first, then this one with one `alembic merge heads` migration.

### What was done

- **`requirements-tracker.md`:** FR-7 (first half, single camera) and TC-7 (first half: report 6 fails as written,
  reports 7 and 8 pass with D-74's two changes). FR-6 keeps the threshold result and now says the four-tier cascade is
  **skipped** (slice 12 dropped: tier 3 would put Qwen in the live alert path and delay every alert), and that the
  vision–language model is used in the reports instead. TC-6 marked **Skipped**; "Skipped" added to the status list
- **`docs/architecture/slice-13-reports.md`:** the reporter and Algorithm 6 on one camera: the pages, the API, the
  worker's stages, the three searches, the re-rank with the per-bin limit, the one model call on Modal, the grounding
  check, and what is not covered
- **D-74's index row** in `decisions.md` brought up to date: the GPU fallback list and its cost range, the per-bin
  deviation and the `cite` list (the full entry already had them)
- **The merge, checked without merging** (`git merge-tree`, read-only): `slice-15-mcp` as on GitHub (`8643bdb`,
  Cyrine's OMNI-1500 and 1501 only) against this branch conflicts in two files, both expected by the shared rules:
  `docs/decisions.md` (the index: D-73 and D-74 rows side by side; keep both) and `services/query/app/models.py`
  (her tables and ours, both at the end; keep both). `main.py` merges by itself. Migrations: two heads from
  `d5f2b8c4a6e1`, hers `2638bc129ee8` and ours `e1a7c3d9b5f2`

### The merge (23 Dec)

- Ahmad merged `slice-15-mcp` (`54e29f9`, OMNI-1500 to 1506) into `master` first: no conflicts, `master` had not
  moved. Then `slice-13-reports`: **7 conflicts**, all both sides adding their own block at the same place, all kept:
  `.env.example`, `docker-compose.yml` (the `mcp` and `reporter` services), `services/query/app/models.py` (her
  `api_keys` / `api_requests`, then `reports` / `report_citations`), `docs/decisions.md` (D-73 then D-74, index and
  entries), `docs/results.md` (her rows and entries, then ours), `docs/known-issues.md`, and
  `docs/requirements-tracker.md` row by row (FR-8 and TC-8 hers; FR-6, FR-7, TC-6, TC-7 ours)
- **Issue numbers clashed:** both branches used K-44 and K-45. Cyrine's K-44 to K-47 stay; ours became **K-48** (a
  real camera's evidence is frame vectors only) and **K-49** (the evidence bunching, dealt with by the per-bin limit),
  everywhere this branch named them (`known-issues.md`, `decisions.md` D-74, `results.md`, this file, the architecture
  page, a comment in `evidence.py`)
- **The merge migration:** `f3c9a2e7d4b1_merge_reports_and_integrations.py`, down from `2638bc129ee8` (hers) and
  `e1a7c3d9b5f2` (ours), no schema change; `alembic heads`: one head, `f3c9a2e7d4b1`

### Verification performed

- `uv run pytest` on the merged tree (Postgres, RabbitMQ and Qdrant up): **1,052 passed, 1 skipped**, 9 deselected
  (the suite's default markers), 7 min 41 s. A first run failed to collect 28 files (`No module named 'torch'`):
  a plain `uv sync` had installed only the root project; `uv sync --all-packages` put the services' packages back
- `ruff` clean on `models.py`; `docker compose config` valid; `tsc --noEmit` clean on the frontend

### Not verified

- The stack itself after the merge (`alembic upgrade head` on the stack's database, the `mcp` and `reporter`
  containers side by side): not run
