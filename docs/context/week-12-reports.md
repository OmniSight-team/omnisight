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
