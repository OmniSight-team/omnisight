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
