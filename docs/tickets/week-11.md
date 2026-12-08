# Sprint 11 — Transfer between settings, and several settings in one service

**Slice 11 · Tue 8 Dec – Sat 12 Dec 2026 · branch `slice-11-transfer` (recreated from `master`, see OMNI-1100)**
Board: OmniSight Phase B · Assignee: Ahmad

> **By Sat 12 Dec:** the project's central research claim is tested with the data we already have: **does a backbone
> trained on one setting transfer to another setting with little data?** (SM-5, traffic → surveillance, against a
> matched from-scratch baseline). And the running service handles settings cleanly: a camera's setting picks its head,
> alerts show and filter by setting, a setting without a model raises nothing, and a new setting is added without
> touching the others.

**Covers:** FR-5 (complete) · NFR-6b · SM-2 (per domain, reported) · SM-5 · TC-5 (complete)
**Ships in:** `notebooks/` · `scripts/` · `services/pfm/` · `services/query/` · `frontend/`

**Changed with the supervisor (7–8 Dec):** sports **forecasting** is dropped (SoccerNet's download is blocked and
very large). SM-5 is tested **between traffic (CCD) and surveillance (UCF-Crime)**, which are already encoded. Sports
stays in the product only through **search**, which is general to any video.

---

## OMNI-1100 · Remove the old sprint-11 plan completely · Tue 8 Dec (first)

Everything built for the SoccerNet plan is deleted, so nothing in the repo, the database or the docs points to it.
All of it is on `slice-11-transfer` only (5 commits after `master`, plus uncommitted changes); `master` is clean.

- [x] **The database first:** if the migration `e7a3c9d1f2b4_soccernet_annotation_source` was applied, downgrade it
      (`alembic downgrade -1` in the query container) before its file is removed. Check with `alembic current`
- [x] **Git (Ahmad runs it):** discard the branch and start again from `master`:
      `git checkout master` · `git branch -D slice-11-transfer` · `git push origin --delete slice-11-transfer` ·
      `git checkout -b slice-11-transfer`. This removes, with no trace in `master`:
  - `scripts/download_soccernet.py`, `scripts/draw_soccernet_games.py`, `scripts/tests/test_download_soccernet.py`
  - `notebooks/soccernet_download.ipynb`, `datasets/splits/soccernet_games.csv`
  - `services/common/omnisight_common/datasets/soccernet.py`, its test, and its line in `datasets/__init__.py`
  - the migration `e7a3c9d1f2b4_soccernet_annotation_source.py`, the change to `scripts/build_dataset_manifest.py`
  - **docs:** decision **D-71** (SoccerNet subset, windows, split, SM-5 on sports), `docs/context/week-11.md`, and the
    SoccerNet changes to `docs/datasets.md` and `docs/dataset-layout.md`
- [x] **Drive:** delete anything the download notebook wrote under `datasets/soccernet/` (if anything)
- [x] **Colab:** remove the `SOCCERNET_PASSWORD` and `HF_TOKEN` secrets if they were added
- [x] **Check:** `git diff master` is empty except this ticket file; `grep -ri soccernet` finds only the old
      references that were in `master` before this sprint (datasets lists, the sports domain), and this ticket
- [x] **D-number:** the new decision below **reuses D-71**, since the old D-71 never reached `master`

## OMNI-1101 · The decision, before any training · Tue 8 Dec

- [x] **D-71 (new):** written and committed before any training, nothing changed once a number exists:
  - **SM-5 direction:** source **traffic (CCD)** → target **surveillance (UCF-Crime)**, the main result. The reverse
    (UCF-Crime → CCD) only if time allows, and said honestly: CCD's within-window AUC is already about 0.997, so a
    lift there cannot show (ceiling)
  - **Source backbone:** trained on **CCD only** with the served recipe (D-65): input minus the window's first vector,
    Event or Normal, distance-weighted error; then **frozen**
  - **The small slice:** a fixed share of UCF-Crime's **training videos** (for example 10%, chosen by video with a
    seed, listed in a file), the same slice for both arms
  - **Transfer arm:** frozen CCD backbone + a **fresh UCF-Crime head** trained on the slice
  - **Scratch arm:** **the same architecture**, all of it trained from random weights on the same slice
  - **Matched:** same epochs and steps, same 3 seeds, same epoch-choice rule (within-window AUC with the flat-line
    check, on UCF-Crime validation)
  - **The measure:** within-window AUC on **held-out UCF-Crime** (D-66's windows, as SM-2), per-window AUC and AP
    beside it. **Lift = (transfer − scratch) / scratch ≥ 10%**, claimed only if larger than the seed spread
  - **Recorded with every number:** budget (epochs, steps, slice size) and seed
  - **SM-2 per domain** is not re-measured: the served run's held-out results (CCD, UCF-Crime) are reported per domain,
    never averaged
  - **Deviation from Phase A:** two settings instead of three, one direction committed; sports forecasting dropped

## OMNI-1102 · The transfer code · Tue 8 Dec

- [ ] Training options for: training on **one domain only**; loading a backbone from a checkpoint and **freezing**
      it; adding a **fresh head**; training **from scratch** on a list of videos. Old checkpoints load as before
- [ ] **The backbone is really frozen:** a test that every backbone tensor is bit-identical before and after training
      the head (a hash of each), and that only the head's parameters get gradients
- [ ] The slice file: UCF-Crime training videos chosen by the decision's rule, committed
- [ ] Tests pass; a local dry run (a few videos, 2 epochs, both arms)

## OMNI-1103 · Colab: source backbone, transfer and scratch · Wed 9 Dec

- [ ] One notebook, the existing vectors on Drive (no encoding):
  1. the **CCD-only backbone** (3 seeds)
  2. **transfer:** each seed's frozen backbone + fresh UCF-Crime head on the slice
  3. **scratch:** the same architecture from random weights on the same slice, the same seeds and budget
- [ ] **Validation only:** each arm's within-window AUC, flat-line, per-window AUC, AP, and the frozen-backbone check
      printed for every run; the lift and its seed spread in one table. New run ids and folders; served run untouched

## OMNI-1104 · Held-out once: SM-5, TC-5 complete · Thu 10 Dec

- [ ] **SM-5** on held-out UCF-Crime: transfer against scratch, lift %, budget, seeds
- [ ] **TC-5, complete:** 30 s and 60 s windows on UCF-Crime and CCD; accuracy (within-window AUC), lead time,
      false-positive rate and transfer gain in **one run**, a row per window kept
- [ ] **SM-2 per domain** from the served run, reported separately
- [ ] `results.md` the same day (SM-5, TC-5, SM-2 rows and a section); D-71's result in `decisions.md`. A miss is
      written down with its reason, not tuned away

## OMNI-1105 · Several settings behind one service · Tue 8 – Wed 9 Dec

- [ ] `GET /predict/{segment_id}` routes by the camera's (footage's) domain to its head [FR-5] (exists: checked and
      tested again)
- [ ] **A new setting is a registry entry** (head, alarm line, window) loaded from the run, with no change to existing
      heads [NFR-6b]; a test registers a fake head and the others answer exactly as before
- [ ] **Per-domain alarm lines** from the served run (exists: checked)
- [ ] **A camera in a setting without a model raises no alert**, never a nonsense one (sports; exists from D-68:
      tested again)
- [ ] `GET /metrics/sm5` → `[{held_out_domain, transfer_acc, scratch_acc, lift_pct, budget, seed}]`, read-only, from
      the recorded results (filled after OMNI-1104)

## OMNI-1106 · The page: settings on cameras and alerts · Wed 9 – Thu 10 Dec

- [ ] Camera registration chooses a **setting** (traffic, surveillance, sports), editable by an admin
- [ ] Alerts show **which setting** produced them and can be **filtered** by it
- [ ] A clear mark on a camera whose setting has **no forecasting model** ("search only, no forecasting"), e.g. sports

## OMNI-1107 · Proof: two settings, one service · Fri 11 Dec

- [ ] Two replay cameras (D-70): the held-out **crash** (traffic) and the held-out **crime** (surveillance), each
      raising its own alert from the same running service; a **sports** camera raises none and shows the mark.
      Screenshots kept
- [ ] The transfer result shown from `GET /metrics/sm5`

## OMNI-1108 · Docs and merge · Sat 12 Dec

- [ ] `requirements-tracker.md`: FR-5, NFR-6b, SM-2, SM-5, TC-5 updated; sports forecasting marked dropped, with why
- [ ] `docs/architecture/`: settings, heads and the transfer protocol
- [ ] `uv run pytest` passes; Ahmad merges into `master`

---

## Rules for this sprint

- **You run every git command.** Claude Code suggests a short commit message after each ticket.
- **Every rule is written before the number it judges**; choices on validation only; held-out used once, on Thursday.
- **Nothing here starts the AI workers on live cameras on the laptop** (D-70's watch-only replay stays).
- **Report the real number**, per setting, never averaged into one figure.
