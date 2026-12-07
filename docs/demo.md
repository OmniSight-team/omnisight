# Demo: alerts, five minutes (slices 9 and 10)

For Wed 2 Dec. Fresh stack: `docker compose up -d`, open **https://localhost**, sign in as the operator
(`scripts/seed_operator.py`; admin can look but not review). The `pfm` service needs about a minute after
start to score; the three model alerts are on the two added clips (`Crash-1500/000284`, `Shoplifting027`).

## 1. The inbox (1 min)

Alerts, tab **To review**. Cards for the forecaster and for the rules, each with its severity, where, and
how long ago. The sidebar badge and the dashboard's "Needs a look" show the same count.

## 2. A model alert (2 min)

Filter **Source = Forecaster**. Three cards:

| Alert | Says | Expected in (model) | Real time left |
|---|---|---|---|
| Crash, `Crash-1500/000284`, at 1.5 s | A crash may be coming | about 3 s | 3.1 s |
| Crime, `Shoplifting027`, at 15.6 s | A crime may be coming | about 12 s | 20.4 s |
| Crime, `Shoplifting027`, at 18.7 s | A crime may be coming | about 11 s | 17.3 s |

Each shows the score as a bar with a tick at the threshold; hover for the exact numbers. Say it plainly:
the time is an estimate and not learned better than the mean; the crime ones are 6-8 s short. The domain
is crash or crime, not a crime type. One lead-up gave two alerts (K-39). Click **Open video**: the player
opens at that second. Sort **Soonest expected** puts the crash first; rule alerts come last.

## 3. Review (30 s)

Confirm one, Dismiss another, Assign a third: each leaves the list at once and the badge drops.

## 4. The numbers (1.5 min)

| Requirement | Target | Measured | Result |
|---|---|---|---|
| SM-3, early warning on CCD | mTTA 1.80 s (revised, D-2) | 2.74 s, 242 of 243 clips warned, 11.1% of normal clips falsely | Pass |
| SM-2, UCF-Crime within-window AUC | 0.70 (revised, D-65) | 0.7851 shifted (D-66); 0.5736 unshifted | Pass shifted, fail unshifted |
| NFR-3, a forecast | under 2 s | p50 66 ms, max 722 ms | Pass |
| TC-5 | early, accurate, bounded false alarms | 1,273 windows; unseen domain not tested | Partial |

Where to see them: `docs/results.md`. Be ready to say why SM-2 is two numbers: the unshifted held-out windows
follow position in the window more than the coming event (D-66); and that the Phase A targets were our own
choices.

## 5. Live replay: the alert while it plays (OMNI-919)

Say it first: **the vectors of these two clips were computed in advance on Colab; the laptop has no GPU.** Each clip
plays as a camera at real speed and its vectors are fed to the model second by second in step with it; with a GPU
(OMNI-X04) they would be made live and the rest is the same.

Open **Live Monitoring**, group **Replay** (or the Alerts page, in a second window). From the repo folder, with the stack up:

```
uv run python scripts/live_replay.py 3246 --camera "Demo · crash (replay)"
uv run python scripts/live_replay.py 3247 --camera "Demo · shoplifting (replay)"
```

About a minute each. The tile appears with a held picture for 10 s, then the clip plays. In stream seconds: the
crash alert comes at **2.0 s**, the crash at 4.6 s (2.6 s before); the shoplifting alerts at **16 s** and **19 s**, the
event at 36 s. The tile shows "A crash may be coming" with the expected time and score; the Alerts page and the badge
follow within 2 s.

The script checks, before and after, that the embedding queue is 0, the vector counts and a search probe are
unchanged and the AI workers are idle (a replay is watch-only: nothing is ingested).

Add `--wait` to load the model first and start the camera with Enter (the camera shows a held picture for 15 s first, so the wall can load its player; `--lead` changes it). The
replay tile plays as video.

To run again: `uv run python scripts/live_replay.py --reset` (deletes the replay cameras' alerts), then the command.
If `mediamtx` was started before this change: `docker compose restart mediamtx` once.

## If something goes wrong

- No model alerts: `docker compose logs pfm`; `/health` on `pfm` says whether the model loaded.
- Alerts page empty: the **To review** tab shows only new ones; try **All**.
- Replay: "no clip vectors" means the video id is wrong (the two ids are 3246 and 3247); a tile that stays "Stopped" or no alert: `docker compose logs pfm ingestion mediamtx`.

---

# Earlier walk: search (slices 7 and 8)

For the supervisor. Start on a fresh stack: `docker compose up -d`, open **https://localhost**
(not port 3000: playback only works through nginx) and sign in. All 9 VIRAT videos have both
scene and action vectors. Allow the first search a few seconds: after an idle the text model
loads from disk (K-26).

## 1. A scene query (1 min)

Videos, open any VIRAT video, type **a blue car**, press Search (Combined is the default).
Expect: five thumbnails with their time, a badge (Scene, Action or Scene + action), a score, and
the time taken (well under 3 s). Click a hit: the player jumps to that second. Scene finds
small, far objects too. This is the strong side: scene queries found the right footage for
92% of the 25 test queries.

## 2. An action query, and where it fails (1 min)

Open video **3231** (`VIRAT_S_040103_00_000000_000120`), click **Compare**, type **a person
unloading an object from a car**.
Expect: Scene and Combined put four of five hits between 104 and 111 s, where a person takes a
pink bag from an open trunk (102 to 110 s, left of the frame). Action's hits (1, 2, 15, 16, 27 s)
miss. Click a Scene hit at about 109 s to see it in the player. Say it plainly: action search
is no better than scene search yet (60% against 60% on the 25 action queries).

## 3. Playback from any hit (30 s)

Click any result: the player seeks to that second. (A live camera's result opens its stored
frame instead: a camera keeps frames, not a recording, K-29.)

## 4. The numbers (2 min)

| Requirement | Target | Measured | Result |
|---|---|---|---|
| NFR-2, results in under 3 s | 3 s | max 2.02 s on this laptop's CPU, 217 ms with a GPU text encode (1,800 requests) | Pass |
| NFR-1, capture to searchable | 5 s | 3.35 s with the GPU's encode time; 270 s on this laptop's CPU | Pass on the combined figure (D-31) |
| SM-1, recall@5 on 50 labelled queries | 85%, with a lift on actions | 76.0% fused, 74.0% frame only; action 60% against 60% | Fail (K-30) |
| TC-4, the same queries over 35,704 frames | 85%, every query under 3 s | 74% fused; search at most 0.2 s; one cold first query 10.9 s | Fail (D-37, K-26) |

Where to see them: `docs/results.md`; the SM-1 figures are what `GET /metrics/sm1` serves. Be ready
to say why SM-1 fails, from what was measured: the clip list adds nothing on action queries
(K-30); 12 of the 50 queries are found by no mode; and the 85% target was our own choice in
Phase A. D-40 records the weights we chose to improve it; the models were not changed.

## If something goes wrong

- *The search model is unavailable:* `ai_workers` is still loading; wait a minute.
- First search slow (up to about 10 s): K-26, repeat it.
- Scene column empty: the video has no scene vectors; every VIRAT product video should have
  them (K-27 fixed). Uploaded or live footage is encoded at about 9 s a frame on this
  CPU, so it fills in slowly: the "searchable so far" line shows how far.
