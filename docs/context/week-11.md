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
