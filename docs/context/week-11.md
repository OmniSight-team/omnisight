# Context notes — Sprint 11

Slice 11, transfer between settings and several settings in one service, 8 – 12 Dec 2026.
Tickets in `docs/tickets/week-11.md`. Entries are added as each ticket closes.

---

## OMNI-1100 · Remove the old sprint-11 plan completely

### Why this ticket exists

The first sprint-11 plan tested SM-5 on sports (SoccerNet). On 7–8 Dec, with the supervisor, sports
forecasting was dropped: SoccerNet's download is blocked and very large. SM-5 moves to traffic (CCD) →
surveillance (UCF-Crime), which are already encoded. Everything built for the SoccerNet plan had to go
before the new plan starts, so nothing in the repo, the database or the docs points to it.

### What was done

2026-12-08.

- **Where the old work was:** only on `slice-11-transfer`. It had 5 commits after `master`
  (`5f34cbb`, `492b97c`, `bf7ad1b`, `516185d`, `461c272`) and 7 uncommitted changes. `master` was clean
- **Problem with the ticket's git step as written:** the new ticket file existed only on the old branch
  (added in `5f34cbb`) and was edited but not committed. So `git checkout master` would refuse to switch,
  and forcing it would lose the file. Ahmad copied it out first, discarded the working changes,
  recreated the branch from `master` and copied it back:
  `cp docs/tickets/week-11.md ../week-11-tickets.md` · `git restore .` · `git checkout master` ·
  `git branch -D slice-11-transfer` · `git push origin --delete slice-11-transfer` ·
  `git checkout -b slice-11-transfer` · `cp ../week-11-tickets.md docs/tickets/week-11.md`
- **Database:** the migration `e7a3c9d1f2b4_soccernet_annotation_source` (it adds `soccernet_v2` to the
  `annotation_source` type; its parent is `d5f2b8c4a6e1`) was checked by Ahmad with `alembic current`. If it
  had been applied, the way back was to restore the file from `461c272` with `git show`, run
  `alembic downgrade -1`, and delete the file again
- **Drive and Colab:** Ahmad cleared `datasets/soccernet/` on Drive and the `SOCCERNET_PASSWORD` /
  `HF_TOKEN` secrets, where they existed
- **Ticket file committed** on the new branch: `794fc15`
  (`docs: add the sprint 11 tickets for transfer between traffic and surveillance`)

### Verification performed

- Branch `slice-11-transfer` starts at `master`'s `e3d034d` (`Merge branch 'slice-09-10-forecast'`);
  before the ticket-file commit, `git diff master` was empty and `git status` showed only
  `docs/tickets/week-11.md` as untracked
- `docs/decisions.md` has no D-71, so the new decision in OMNI-1101 reuses it
- `grep -ril soccernet` (excluding `.git`, `data`, `.venv`, `models`, `node_modules`) finds only files that
  were already in `master` (`CLAUDE.md`, `docs/datasets.md`, `docs/dataset-layout.md`,
  `docs/decisions.md`, `docs/tickets/week-09-10.md`), the new ticket file, and ignored build leftovers
  (`__pycache__/*.pyc`, `.pytest_cache`, `.ruff_cache`) from the deleted modules
- The migration file is gone from `services/query/alembic/versions/`

### Not verified

- The database revision was not read by Claude: `docker compose` did not respond from its shell
  (the stack was down and `docker compose up -d postgres` did not return within 2 minutes). Ahmad ran
  that check himself
- Drive and Colab cleanup was done by Ahmad and not checked here

### Result

The SoccerNet plan is gone from the branch, and `master` never had it. Sprint 11 starts again from `master`
with only the new ticket file.

---

## OMNI-1101 · The decision, before any training

### Why this ticket exists

SM-5 judges a transfer claim, so the rule that judges it has to exist before any number does, as D-64 and D-65
did. With sports dropped, Phase A's "two domains lift the third" cannot be measured as written; what replaces it
had to be fixed first.

### What was done

2026-12-08. **D-71** written in `docs/decisions.md`, with its row in the index. It reuses D-71, since the old D-71
(SoccerNet) never reached `master` (OMNI-1100). What the ticket left open, and what D-71 fixed:

- **The slice:** 10% of UCF-Crime's training videos, event and normal drawn separately: 30 of 301 event videos and
  68 of 680 normal videos (`round(0.1 × n)`), `numpy.random.default_rng(0)` on the sorted clip keys, file
  `datasets/splits/ucf_crime_slice10.csv` (made in OMNI-1102). Counted from `datasets/samples/ucf_crime.csv`'s train
  rows: 66,863 samples (13,618 event, 53,245 normal) over 981 videos, so the slice is roughly 6,700 samples
- **Backbone and head** named by the code: the backbone is `project`, `position`, `summary` and the Transformer with
  its norm; the head is `heads[domain]`, one linear layer
- **The source:** CCD only, D-65's recipe A without UCF-Crime (Fix 1, no Fix 2, since the served A has no Fix 2), its
  epoch by CCD's own within-window AUC and flat-line check
- **The budget:** both arms exactly 120 epochs with no early stop, so the steps match; `best.pt` by D-65's rule on
  UCF-Crime's full validation set
- **Frozen means eval mode too:** the transfer arm's backbone runs without dropout; the scratch arm trains with it,
  as D-65 does
- **Pass:** lift ≥ 10% **and** the difference larger than the larger seed spread; the absolute difference reported
  beside the lift, because 10% of an AUC is a big step
- **`θ_d` per run** by the 10% rule, so TC-5 can report false alarms and lead time for both arms
- **Said openly in D-71:** D-65 already found no clear gain from training the two domains together (C 0.7521 against
  B 0.7419, not claimed), and CCD's validation within-window AUC is 0.987-0.996, so the reverse direction is at the
  ceiling

### Verification performed

- The video and sample counts recomputed from the committed `datasets/samples/ucf_crime.csv` and
  `datasets/splits/ucf_crime.csv`
- CCD's validation within-window AUC checked in `results.md` (OMNI-X22): 0.9872-0.9956. The ticket said "about
  0.997"; D-71 uses the recorded range
- The backbone and head names checked in `services/pfm/pfm/model.py`

### Not verified

- That a 10% slice leaves enough UCF-Crime event windows with both `close` and `far` seconds for training to learn the
  rise; validation is the full set, so the measures are not affected

### Result

D-71 is written before any training. Nothing in it changes once a number of OMNI-1102 to OMNI-1104 exists.

---

## OMNI-1102 · The transfer code

### Why this ticket exists

D-71 needs three kinds of run the training code could not make: a backbone trained on CCD alone, a UCF-Crime head
trained on top of that backbone while it stays fixed, and the same model trained from nothing on a list of videos.
The claim "the backbone is frozen" also had to be proved, not assumed: if the backbone moved even slightly, the
transfer arm would be a fine-tuned model and SM-5 would measure something else.

### What was done

2026-12-08.

- **`services/pfm/pfm/model.py`:** `Config.freeze_backbone` (default off, so every older checkpoint and the served
  model load as before). `BACKBONE` names the parts outside the heads: `project`, `position`, `summary`, `backbone`.
  With the option on, those parameters get `requires_grad = False`, and `PFM.train()` keeps them in eval mode, so no
  dropout, while the heads train
- **`scripts/train_pfm.py`:**
  - `train(..., backbone=path)` starts a new run from another run's checkpoint: every backbone tensor is copied
    (`start_from_backbone`), and the heads stay as made, so a UCF-Crime head is fresh (the CCD source has none).
    The two must share `ARCHITECTURE` (input size, length, width, layers, heads, feed-forward, `minus_first`)
  - Only trainable parameters go to the optimiser and the gradient clip; a model with nothing frozen is unchanged
  - `backbone_digest`: the SHA-256 of every backbone tensor. The source's digest is saved in `last.pt` and
    `best.pt`; a resumed run refuses a different backbone, and a frozen run refuses one that changed
  - A frozen backbone with no `backbone` given is refused, so a random frozen backbone can never pose as the
    transfer arm
  - `Data.of_videos(keys)`: only those videos' samples, every window of each; a key with no sample is an error
- **`scripts/pfm_transfer.py`:** D-71's fixed pieces in one place: drawing the slice, the source and arm configs,
  `α`, run ids and folders. One domain only is just a config with one domain (it already worked: version C)
- **With the same seed both arms start from the same random head:** the head is made after the backbone, so
  `torch.manual_seed(s)` gives the same head weights whether the backbone is then replaced or not
- **The slice:** `datasets/splits/ucf_crime_slice10.csv`, 98 videos (30 event, 68 normal), every one a training
  video. LF line endings, like the other split files
- **K-41** recorded: the flat-line check compares a float with 0.60 exactly (below)

### Verification performed

- `scripts/tests/test_pfm_transfer.py`, **12 passed**:
  - after 3 epochs of the transfer arm, every backbone tensor's SHA-256 equals the source's, in memory and in the
    saved checkpoint, and the head has changed
  - after a backward pass, every head parameter has a non-zero gradient and every backbone parameter has none;
    in train mode the backbone gives the same output twice (dropout 0.5 set, so dropout would show)
  - the scratch arm changes its backbone; a frozen backbone with no source, or with a different width, is refused
  - a transfer run stopped after 1 epoch and resumed gives the same losses as one that never stopped; resuming with
    another backbone, or adding one to a run started without one, is refused
  - a config without `freeze_backbone` and a checkpoint without `backbone` (made before this ticket) load and resume
  - the slice takes `round(0.1 × n)` of each kind, train only, the same every time; the committed file equals the
    rule run again on the committed samples
  - the two arm configs differ only in `freeze_backbone`; the source is CCD only, with Fix 1 and no Fix 2
- All PFM script tests: **70 passed** (`test_pfm_model`, `_measures`, `_heldout`, `_choose`, `_rise`, `_runs`,
  `_samples`, `_transfer`)
- **Local dry run** (CPU, real InternVideo2 vectors read from Drive, seed 0, 2 epochs each; script in the
  session's scratchpad, not committed):
  - CCD source on 12 training videos (90 samples), validation 8 videos: `best.pt` written
  - transfer on 6 slice videos (310 samples): **387 trainable parameters of 339,587** (the head: 128 × 3 + 3),
    the backbone's digest equal to the source's after training
  - scratch on the same 6 videos: all 339,587 trainable, the backbone changed, `best.pt` written
  - 2 steps per epoch for both arms, the same; 9 s in all

### Not verified

- `services/pfm/tests` did not run: their conftest needs Postgres, and the stack was down. The served model's code
  path changed only by the new default-off option
- The dry run's numbers mean nothing as results (a few videos, 2 epochs); it shows the code runs end to end
- In the dry run the transfer arm's flat-line came out as `0.6000000000000001` and failed "≤ 0.60", so it wrote no
  `best.pt`. That is a float compared exactly with 0.60, in code this ticket did not change (`train_pfm.validation`):
  **K-41**. On the full validation set an exact 0.60 is unlikely

### Result

The training code can make the CCD-only source, the frozen-backbone transfer arm and the scratch arm on the slice,
and the backbone is proved bit-identical after training. Old checkpoints load as before.

---

## OMNI-1103 · Colab: source backbone, transfer and scratch

### Why this ticket exists

D-71's three parts (the CCD-only source, the transfer arm and the scratch arm) have to be trained on a GPU with the
vectors already on Drive, and each arm's epoch chosen on validation, before held-out is touched once in OMNI-1104.

### What was done

2026-12-11. **`notebooks/sm5_transfer_gpu.ipynb`**, five cells, built on OMNI-1102's code (`pfm_transfer`,
`train_pfm`) so the notebook holds no settings of its own:

1. **Setup:** clones `slice-11-transfer` from GitHub, mounts Drive, requires a GPU
2. **The vectors:** CCD's train and validation, and UCF-Crime's **slice and validation only** (held-out is never
   read), copied from `embeddings/pfm/{domain}/internvideo2/` once. The UCF-Crime training data is
   `of_videos(slice)`, which fails if any of the 98 videos has no sample. `α` per D-71 (UCF-Crime's from the slice).
   The budget is computed and printed: **6,510 slice samples (1,236 event), 26 steps per epoch, 3,120 steps** in
   120 epochs
3. **Source:** CCD only, seeds 0, 1, 2, up to 120 epochs, patience 30, epoch by CCD's within-window AUC with CCD's
   flat-line ≤ 0.60. `models/pfm/sm5-src/seed*/`
4. **Arms:** per seed, transfer (the seed's source `best.pt`, frozen, a fresh head) then scratch, exactly 120 epochs,
   epoch by UCF-Crime validation. After each transfer run the **frozen-backbone check**: the SHA-256 of every
   backbone tensor of its `last.pt` and `best.pt` against the source's; the notebook stops if one differs. A seed
   whose source has no `best.pt` gets no transfer run, and this is printed. `models/pfm/sm5-transfer/`, `sm5-scratch/`
5. **Validation table:** per part and seed the run id, epochs trained, within-window AUC, flat-line, per-window AUC,
   AP, mTTA, false-alarm share, `θ_d`, the frozen check and the windows counted; then the lift on validation
   (means, spreads, difference, lift %, beyond the spread or not, ≥ 10% or not) and the budget. All of it, with every
   epoch's history and the configs, in `results/sm5_validation.json` on Drive

Every run is resumable: Run all again continues each run where it stopped. Run ids `pfm-sm5-{src,tr,sc}-s{seed}-e{epoch}`;
the served run's folder (`models/pfm/v5-a/`) is not touched.

### Verification performed

- **Local smoke run of the notebook's own cells 2-5** (CPU, real vectors from Drive; few videos: 10 CCD train,
  8 CCD validation, the 98 slice videos, 16 UCF-Crime validation; seeds 0 and 1; 2 epochs; outputs in the session's
  scratchpad, not Drive): every part trained, the frozen check passed on both transfer seeds (`last.pt` and `best.pt`),
  the table and the lift printed, the JSON was written. A second run resumed every run after epoch 2 and gave the
  same table. The numbers mean nothing as results (a few videos, 2 epochs)
- The first smoke run stopped at printing "≥" on the Windows console (cp1255); the notebook now prints ">="

### Not verified

- Held-out: not read here, by design (OMNI-1104)
- Why both arms rank far seconds above close ones for much of training (K-42): the shortened-window cause is a
  count of the windows file, not a test

### Result

**The Colab run (2026-12-11):** Ahmad ran it on a **Tesla T4** at `41ae539`, one session. Sources stopped early
after 34-38 epochs (CCD within-window AUC 0.990-0.993); each arm ran its 120 epochs (about 80 s transfer, 143 s scratch
per seed). The frozen check was **True** on all three transfer seeds.

- **D-71's rule is met on validation:** transfer 0.6238 against scratch 0.5354, +0.0883, beyond the larger spread
  (0.0701), lift **+16.5%**. Numbers in `results.md` (OMNI-1103) and its scoreboard row. This is not SM-5: held-out
  decides, once, in OMNI-1104, and nothing is changed before it
- **Said openly beside it:** per-window AUC, AP and pooled AUC favour scratch; transfer wins only on ranking the
  seconds inside a window, and only in its first epochs (chosen epoch 4 on every seed), after which it falls far below
  chance. Scratch starts far below chance and climbs to about 0.5. Checked after the run: 73% of the training event
  windows are shortened against 29% of the normal ones (80% in the slice), so sequence length alone says "event",
  the probable cause. Recorded as **K-42**
- Scratch's `θ_d` is about 0.99996 (saturated scores); it does not change an AUC but matters for TC-5's false alarms
  and lead time

---

## OMNI-1104 · Held-out once: SM-5, TC-5 complete

### Why this ticket exists

D-71's rule is judged on held-out, once: OMNI-1103 only chose each arm's epoch on validation. TC-5 also asks for its
second half (transfer to another setting) in one run with its first, and SM-2 is to be reported per domain.

### What was done

2026-12-11.

- **`scripts/sm5_heldout.py`** (tested): `lift`, D-71's rule (lift ≥ 10% **and** the difference beyond the larger
  seed spread); `window_rows`, TC-5's row per window with D-65's warning rule (`1 − p(Normal) ≥ θ_d`; the older
  `pfm_heldout.windows` still uses D-59's, K-37): within-window AUC or flat-line of that window, warned, lead time and
  ceiling (event), false positive (normal); `add_gain`, each UCF-Crime window's transfer gain (transfer's within-window
  AUC, mean over its seeds, minus scratch's); `by_length`, the summary per domain and window length
- **`notebooks/sm5_heldout_gpu.ipynb`:** reads held-out UCF-Crime as X23 did (D-66's shifted event windows, the normal
  windows, the two vector folders together) and CCD's held-out clips; loads the six arm runs OMNI-1103 chose (each
  checked against `sm5_validation.json`'s epoch and run id, each transfer backbone against its source by SHA-256) and
  the served run (`pfm_runs.download`, SHA-256); predicts once; prints SM-5 with per-window AUC, AP, pooled AUC,
  flat-line and the τ [0, 8) s AUC beside it, and the lift per window length (reported, not the rule); TC-5's per-length
  table; SM-2 per domain beside the recorded values. Writes `results/sm5_heldout.json` and `results/tc5_heldout_windows.csv`
- **Held-out once, enforced:** the notebook stops at cell 2 if `results/sm5_heldout.json` already exists

### Verification performed

- `scripts/tests/test_sm5_heldout.py`, **5 passed**: the lift passes only with both conditions; each window's AUC,
  lead and false positive on hand-made windows; the rows average to exactly what `pfm_measures` gives (within-window
  AUC, flat-line, mTTA, detection, false alarms); the gain per window and per length; CCD rows have no length. With
  the PFM script tests: 57 passed
- **Dry run of the notebook's own cells on validation, not held-out** (CPU, the real models and vectors read from
  Drive, outputs in the session's scratchpad): it reproduced OMNI-1103 to four decimals (transfer 0.6238, scratch
  0.5354, +16.5%; every seed's within-window AUC, per-window AUC and AP), and the served model's recorded validation
  within-window AUC (0.8172). Two transfer seeds' false-alarm share came out 0.104 against Colab's 0.100: `θ_d` sits
  exactly on one normal window's maximum, and CPU and GPU round that window's score differently. The AUCs do not move

### Not verified

- The reverse direction (UCF-Crime → CCD): optional in D-71, not run; CCD's validation is already at 0.987-0.996
- Why scratch ranks far seconds above close ones (K-42): still a probable cause, not tested

### Result

**The held-out run (2026-12-11):** Ahmad ran it once on a **Tesla T4** at `9449d04`. Every check passed (epochs and
run ids against OMNI-1103, the transfer backbones against their sources, the served run's SHA-256).

- **SM-5 passes:** transfer 0.6771 against scratch 0.4022 on held-out UCF-Crime, +0.2749, lift **+68.3%**, beyond the
  larger spread (0.0834). Said beside it: scratch is below chance (0.36-0.43), so the ratio is large partly because
  scratch is poor (K-42, updated); per-window AUC, AP and pooled AUC lean slightly to transfer on held-out, and
  neither arm tells crime windows from normal ones
- **TC-5 is complete:** 1,199 window rows from the served model (UCF-Crime 30 s 0.807, 60 s 0.763; CCD 0.997), lead
  time and false positives per length, and the transfer gain per UCF-Crime window (+0.427 at 30 s, +0.123 at 60 s)
- **SM-2 per domain:** UCF-Crime 0.7851, CCD 0.9967, the same as recorded to four decimals
- Written the same day: `results.md` (SM-5 and TC-5 rows, SM-2's row, the OMNI-1104 entry), D-71's result in
  `decisions.md`, K-42's held-out line. Nothing in D-71 was changed after the numbers

---

## OMNI-1105 · Several settings behind one service

### Why this ticket exists

FR-5 asks for one forecasting service that serves several settings, each with its own head, and NFR-6b for a new
setting to be added without changing the existing ones. The routing by domain, the per-domain alarm lines and "no
model, no alert" were built in slices 9-10; this ticket checks them again, makes a new setting a registry entry, and
serves SM-5's result read-only for the page (OMNI-1107).

### What was done

2026-12-11.

- **The settings registry** (`services/pfm/pfm/forecaster.py`, D-72): `Forecaster.settings` holds one entry per
  domain (head, word, step, window); `serving(domain)` returns it only if the model has the head and the run gives it
  an alarm line. The forecast, the scorer (`scorer.py`) and the replay (`replay.py`) now ask `serving` instead of the
  fixed `HEADS` table. `add_setting` adds an entry, with a new head's weights if given, and refuses an existing domain
  or head. `Forecaster.load` adds the run's `settings` from `run.json`; a head file (`head_file`) carries the digest of
  the backbone it was trained on and is refused on another
- **`backbone_digest` moved** from `scripts/train_pfm.py` into `services/pfm/pfm/model.py`, so the service and the
  training scripts share one copy (`train_pfm` imports it, so OMNI-1102's tests and the notebooks are unchanged)
- **`GET /metrics/sm5`** (`services/query/app/metrics.py`, `Sm5Out`): reads `services/query/app/sm5_result.json`,
  written by `scripts/write_sm5_result.py` from OMNI-1104's held-out record. One row per seed and one with `seed` null
  (the means, D-71's lift, `passes`): `held_out_domain`, `transfer_acc`, `scratch_acc`, `lift_pct`, `budget`, `seed`,
  `passes`. Needs a login, GET only, like `/metrics/sm1`
- **The test fake** in `services/pfm/tests/test_scorer.py` got a `serving` method (the scorer now calls it)

### Verification performed

- **Routing by domain [FR-5]:** the existing test (surveillance → `ucf_crime`, 30 points, `θ` 0.5, "crime"; traffic →
  `ccd`, 10 points, "crash") passes; sports → `NoModelForDomain`, which `/predict` answers 422
- **A new setting [NFR-6b]:** a fake sports head (a random linear layer on the backbone's width) saved with the
  backbone's digest and listed in `run.json`; after loading, the surveillance and traffic forecasts are **equal field
  for field** to before (score bit for bit), every existing weight is unchanged, and sports answers with its own word
  ("goal"), alarm line (0.4) and window (20 points), its score the new head's on the shared backbone. A second entry for
  an existing domain or head is refused; a head file with another backbone's digest is refused at load; a head with no
  alarm line is not served
- **Per-domain alarm lines from the served run:** `Forecaster.load(models/trained/pfm)` gives `pfm-v5a-s1-e14` with
  CCD 0.0581 and UCF-Crime 0.6281; `serving` gives surveillance and traffic their heads and sports none
- **No model, no alert:** the scorer's test with a sports camera's footage raises nothing (passes, through `serving`)
- **`GET /metrics/sm5`:** 3 new tests: the committed file served as rows for seeds 0, 1, 2 and the mean (0.6771,
  0.4022, +68.3%, passes, the budget 98 videos / 6,510 samples / 120 epochs / 3,120 steps), each seed's lift equal to
  its own numbers; 404 with a message before a file exists; 401 without a login; 405 on POST
- Tests: `services/pfm/tests` **35 passed**; `services/query/tests/test_metrics.py` **6 passed**; the PFM script tests
  (transfer, model, held-out) **41 passed**. Docker Desktop was started for the database

### Not verified

- `/predict` and `/metrics/sm5` were not called on the running stack (only Postgres and Qdrant were up); OMNI-1107
  shows both from the running service
- No real new setting was trained; the fake head proves the mechanism only

### Result

One service serves surveillance and traffic through a registry; a new setting is an entry in the run's record with a
head on the frozen served backbone, and the others answer exactly as before. SM-5's held-out result is served
read-only at `GET /metrics/sm5`.

## OMNI-1106 · The page: settings on cameras and alerts

### Why this ticket exists

FR-5 serves several settings from one service (OMNI-1105). An operator has to see that on the page: which setting a
camera has, which setting an alert came from, and which cameras get no forecast at all because their setting has no
model (sports, since D-71 dropped sports forecasting).

### What was done

2026-12-11.

- **The page never decides which setting has a model.** pfm lists what its registry serves at `GET /settings`
  (`Forecaster.served()`: domain, word, head, step, window, `θ`; none without a model). Query passes it on at
  `GET /forecasting/settings` (`app/forecasting.py`, `app/pfm_client.py`, `ForecastingSettingOut`), one row per
  setting: `forecasting` yes or no, the word, the run id; 503 if pfm does not answer, login required. A setting added
  to the registry later (D-72) loses its mark with no change in query or the page. New setting `PFM_BASE_URL`
  (`http://pfm:8000` in `docker-compose.yml`, not in `depends_on`)
- **Alerts carry their setting** (`app/alerts.py`): `domain` on every alert, worked out when read, in the same order
  the clip vectors are tagged (`embed_jobs`): the alert's camera, else its video's camera, else the dataset the video
  was loaded from (`dataset_manifest`); none if there is none. `GET /alerts?domain=` filters on it
- **`GET /cameras/live`** gains each camera's `domain`, for the wall
- **The page** (one shared piece, `frontend/src/components/setting-badge.tsx`: `useForecasting`, `SettingBadge`,
  `SearchOnlyMark`):
  - Cameras: a **Setting** column; the add/edit form's field is now called **Setting** (was "Domain") with the
    three settings named, "(search only, no forecasting)" after one without a model, and a line under it saying what
    the chosen setting gets. Adding and editing were already admin-only (the API refuses others; the buttons show
    to admins only)
  - Camera detail: the setting beside the state, with the mark
  - Live monitoring: each tile's caption reads "location · setting", and a search-only camera carries the amber
    mark **Search only, no forecasting**
  - Alerts: a setting pill beside Forecaster/Rule, and a **Setting** filter beside Camera, Severity and Source
  - If the settings list cannot be read, the mark is left out rather than guessed
- **K-43** recorded: changing a camera's setting does not re-tag stored vectors, and an alert shows its footage's
  current setting

### Verification performed

- **pfm:** `served()` lists surveillance and traffic for the two-head model; a sports setting added through
  `run.json` appears with its word, window and `θ`; a head with no `θ` is left out (so the page would mark it). pfm
  tests **35 passed**
- **Query:** 4 new tests for `/forecasting/settings` (pfm stubbed): sports `forecasting: false` beside surveillance
  (crime) and traffic (crash); a sports setting added to pfm's list loses the mark with no change here; no model
  marks every setting; pfm down is 503, no login 401. 1 new alerts test: the camera's setting, none for a video with no
  camera or manifest, traffic once the video has a CCD manifest row, filter by each setting, a bad value 422. The live
  wall's test checks `domain`. `test_alerts`, `test_forecasting`, `test_live_state`, `test_camera_crud`: **80 passed**
- **Whole suite** (`uv run pytest`): 909 passed, 1 skipped, **1 failed**: `test_dashboard` built `CameraLiveOut` rows by hand without the new `domain`. Fixed in the test (3 rows); `test_dashboard.py` then **11 passed**
- **On the running stack** (`docker compose up -d`): pfm's real answer through query's client: model
  `pfm-v5a-s1-e14`, surveillance (crime, `θ` 0.6281) and traffic (crash, `θ` 0.0581) forecast, **sports search
  only**. The 19 alerts in the database read as surveillance 17 (13 rule, 4 model) and traffic 2 (model); the 10
  cameras as surveillance 9, traffic 1
- **Frontend:** `tsc --noEmit` clean; eslint on the changed files shows only the 4 older `window.location` warnings
  in `api-client.ts`; `/alerts`, `/cameras`, `/cameras/1` and `/live` compile and answer 200 through nginx, no error in
  the frontend log

### Not verified

- The pages were not looked at in a browser: no sports camera exists on the stack yet, so the mark has nothing to
  show. OMNI-1107 registers one and keeps the screenshots
- The query endpoint was called inside the container, not through nginx with a login (the tests cover the login)

### Result

A camera has a setting, chosen and edited by an admin; every alert shows the setting it came from and the list
filters by it; a camera whose setting has no forecasting model carries "Search only, no forecasting" on the camera
list, its page and the wall. Which settings have a model comes from pfm's registry, not from the page.

## OMNI-1107 · Proof: two settings, one service

### Why this ticket exists

FR-5's claim is one running service that forecasts for several settings with their own heads, and none for a setting
without a model. OMNI-1105 proved it in tests and OMNI-1106 put it on the page; this shows it on the running stack, in
the browser, with screenshots for the poster, and shows SM-5's result from the API.

### What was done

2026-12-12.

- **A sports camera** (`scripts/demo_sports_camera.py`, new): "Demo · sports (search only)" on the simulator's
  `cam04` loop, setting sports, set up as the replay cameras are (watch-only, rule detector off, group Replay) so the
  setting is the only difference. It cannot be a replay: a replay camera takes its setting from its clip vectors'
  tag, and no sports clip has vectors. Its picture is a surveillance loop, said in its location ("Simulator feed
  cam04, set to sports")
- **Both replays at once:** `live_replay.py --reset`, then `3246` (crash, traffic) and `3247` (shoplifting,
  surveillance) started 3 s apart with `--keep`. A first attempt to watch them from the wall went wrong on my side
  (a click opened a tile instead of the group menu), and Ahmad then switched from the operator to the admin account;
  the run itself was not repeated, since its alerts stayed unreviewed and show on the wall and the Alerts page
- **Screenshots** in `docs/evidence/settings/`: the wall (group Replay, 3x3), the Alerts page (all, Setting =
  Traffic, Setting = Sports), the camera list's Setting column, and the sports camera's edit form (opened and
  cancelled, nothing saved)
- **`GET /metrics/sm5`** called from the signed-in page (the session's token), through nginx
- The three cameras' workers stopped afterwards (`demo_sports_camera.py --stop`, `stop_worker` for the replays)

### Verification performed

- Crash alert at 2.0 s of the clip (first warning point 1.50 s, event 4.6 s), crime alerts at 16 s and 19 s
  (event 36 s): **the same as OMNI-919**. In the database: alert 66 on the traffic camera ("Event coming: crash"),
  67 and 68 on the surveillance camera ("Event coming: crime"), **none on the sports camera**
- Each replay's own check passed: embedding queue 0 before and after, 2,215 clip and 3,310 frame vectors unchanged,
  the AI workers idle
- The page: the wall shows the crash and crime banners on their tiles and "Search only, no forecasting" on the sports
  tile; the Alerts page carries Traffic / Surveillance pills, the Traffic filter lists the crash alert only, the
  Sports filter lists none; the camera list shows the setting and the mark; the edit form reads "Sports (search
  only, no forecasting)" with "Footage is searched only: there is no forecasting model for this setting."
- `/metrics/sm5`: 200, seeds 0, 1, 2 and the mean: 0.6771 against 0.4022, +68.3%, `passes: true`

### Not verified

- The sports camera has no clip vectors, so its zero alerts show "nothing to score and no registry entry", not sports
  footage scored and refused; the refusal is covered by the pfm tests (OMNI-1105)
- The wall shot was taken after the clips ended: the replay tiles read "Offline" under their banners, not "Live"
- The two replays are two `pfm.replay` processes in the one `pfm` container reading the same run, not the service's
  scorer thread (as in OMNI-919: the scorer needs live clip vectors, which the laptop cannot make)
- There is no page for SM-5; the result was read from the API in the browser, not shown on a screen

### Result

On the running stack one forecasting service raised a crash alert for the traffic camera and two crime alerts for the
surveillance camera, each from its own head, at the times OMNI-919 measured; the sports camera raised none and is
marked "Search only, no forecasting" on the wall, the camera list and the form. `GET /metrics/sm5` serves SM-5's
held-out result (+68.3%, pass).

## OMNI-1108 · Docs and merge

### Why this ticket exists

Close the sprint: the tracker says where FR-5, NFR-6b, SM-2, SM-5 and TC-5 stand after it, the architecture page
shows how settings, heads and the transfer test fit together, and the branch goes into `master` with the suite green.

### What was done

2026-12-12.

- **`docs/requirements-tracker.md`:** FR-5 (several settings behind one service, the stack's alerts, **sports
  forecasting dropped** with the supervisor because SoccerNet's download is blocked and very large; still Partial:
  two settings of three, no event type), NFR-6b (Pass with a fake head, OMNI-1105; was empty), SM-2 (per domain:
  UCF-Crime 0.7851, CCD 0.9967), SM-5 (revised by D-71, +68.3% on held-out, Pass, preliminary; was empty), TC-5
  (complete in one run, **Measured**: it has no pass mark of its own; was Partial)
- **`docs/architecture/slice-11-settings.md`** (new): one diagram of the served model (backbone, a head per setting,
  the registry, the run's `settings`), the routes the page reads, and the Colab transfer test (source, frozen-backbone
  and scratch arms, the slice, held-out once), with the points to know when reading it
- `docs/architecture/slice-09-10-forecast.md` is an empty file in the repo; not this ticket's, left as it is

### Verification performed

- `uv run pytest` (Postgres and the stack up): **910 passed, 1 skipped, 0 failed** (10 min 15 s)
- Each tracker number checked against its `results.md` entry (OMNI-1104, OMNI-1105, OMNI-1107)

### Not verified

- The Mermaid diagram was not rendered; it was checked by reading only
- The merge into `master` is Ahmad's (the third box stays open until he merges)

### Result

The tracker and the architecture page are up to date for sprint 11 and the whole suite passes; the branch is ready
to merge.
