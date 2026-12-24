# Decisions

Choices that change what the system does or how a requirement is measured, each with the
reason and the evidence. Departures from Phase A's Algorithm 1 (§3.5.1, Appendix B.1) are
marked **Deviation**. Measurements themselves are in `results.md`.

| # | Decision | Date | Status |
|---|---|---|---|
| D-1 | CCD replaces DoTA as the traffic dataset | 2026-09-20 | Done |
| D-2 | SM-3 measured as mean time-to-accident, target set from CCD in slice 6 | 2026-09-20 | Done (target 1.80 s, D-23) |
| D-3 | Files: every decoded frame is gated, no sampling step | 2026-09-23 | Done |
| D-4 | **Deviation:** blur before differencing | 2026-09-23 | Done |
| D-5 | **Addition:** a row for every frame of a file, image files only for admitted frames; live cameras store admitted frames only | 2026-09-23, 09-30 | Done |
| D-6 | Re-gating decodes the source again | 2026-09-23 | Done |
| D-7 | H.264 playback copy made at upload | 2026-09-24 | Done |
| D-8 | Durable queue: persistent messages, confirm per publish, ack after commit | 2026-09-25 | Done |
| D-9 | Live capture gates every frame; the sampling deviation is removed | 2026-09-30 | Done |
| D-10 | Live worker drops frames when downstream is slow, and counts them | 2026-09-26 | Done |
| D-11 | Reconnect with exponential backoff and jitter | 2026-09-26 | Done |
| D-12 | Camera start waits for the stream to open, not for a frame | 2026-09-26 | Done |
| D-13 | Live frames on a queue and a consumer of their own | 2026-10-01 | Done |
| D-14 | The wall's preview: one file per camera, ETag from its write time, served by query | 2026-10-01 | Done |
| D-15 | Camera state from evidence; query, not ingestion, resumes capture | 2026-10-02 | Done |
| D-16 | The rewind buffer is the stored admitted frames, not a separate buffer | 2026-10-02 | Done |
| D-17 | Live needs frames arriving steadily, not one fresh frame (K-13) | 2026-10-02 | Done |
| D-18 | Each camera's worker in a process of its own; one thread per decoder and per OpenCV call | 2026-10-03 | Done |
| D-19 | **NFR-4 revised:** 3 live feeds per machine of this class, sustained over 10 minutes (was 10) | 2026-10-03 | Done |
| D-20 | The live worker's buffer holds about 2 s of frames (`LIVE_QUEUE_SIZE` 10 → 60) | 2026-10-03 | Done |
| D-21 | UCF-Crime training event times come from UCA, picked by a written rule | 2026-10-07 | Done |
| D-22 | The train / validation / held-out split, fixed once | 2026-10-08 | Done |
| D-23 | The SM-3 target rule, written before CCD's footage was measured | 2026-10-08 | Done (mTTA ≥ 1.80 s) |
| D-24 | How lead-up windows are cut, and when an event gets none | 2026-10-09 | Done |
| D-25 | Dataset footage enters through the upload function | 2026-10-09 | Done |
| D-26 | Model measurements on Colab; the product holds only the hand-check sample (and, since OMNI-702, a 9-video VIRAT demo sample); since 2026-11-15 only the VIRAT sample | 2026-10-09, 10-18, 11-15 | Done |
| D-27 | The hand-check criterion, written before any window was checked | 2026-10-10 | Done |
| D-28 | The dashboard's rollup is kept by triggers on `segments` | 2026-10-11 | Done |
| D-29 | **Deviation:** `frame_vectors` point id = segment id (B.2 line 4); `captured_at` absolute for every source; payload times to the microsecond | 2026-10-19 | Done |
| D-30 | The SigLIP 2 checkpoint (`google/siglip2-so400m-patch14-384` @ `e8e48729`), float32, lowercased text padded to 64 tokens | 2026-10-19 | Done |
| D-31 | The encoder's speed is measured on a GPU (Colab); the laptop proves it works; NFR-1, NFR-2 = local stack times + GPU encode time | 2026-10-19 | Done |
| D-32 | The laptop loads only InternVideo2's text side; clip vectors of the product's footage are made on Colab | 2026-10-28 | Done |
| D-33 | **Deviation:** the InternVideo2 checkpoint (`OpenGVLab/InternVideo2_CLIP_S` @ `1f9fca13`), 512-D not 768, float32, its model code copied into the repo | 2026-10-28 | Done |
| D-34 | Embed jobs: a frame's domain, and the model pin shared by every service | 2026-10-28 | Done |
| D-35 | OMNI-705 is proved on one video; the archive is not backfilled | 2026-10-28 | Done |
| D-36 | Search is open to operators, analysts and admins (Phase A), not operators and admins only (the ticket) | 2026-10-28 | Done |
| D-37 | **Deviation:** TC-4 runs on the VIRAT evaluation archive only (about 30,000 estimated), not 100,000 embeddings with distractors | 2026-10-29 | Done |
| D-38 | Algorithm 3's classifier: logistic regression on the SigLIP 2 text vector, in a small file in `services/common` | 2026-10-30 | Done |
| D-39 | **Deviation:** no Search screen; search lives inside the video player and the live camera viewer, on that footage only | 2026-10-31 | Revised by D-43 |
| D-40 | **Deviation:** fused search uses fixed weights per kind of query, chosen on a tuning set, not the classifier's own weights | 2026-10-31 | Done |
| D-41 | SM-1 and TC-4 reported as measured, against chance and the frame-only baseline, not pass or fail against Phase A's 85% (no published evidence for it) | 2026-11-04 | Done |
| D-42 | **Addition (not Phase A):** labelled boxes on search results from YOLO-World, pinned, in `ai_workers`, as a separate request after the search | 2026-11-05 | Done |
| D-43 | The Search page comes back over all footage (Phase A's Search screen), with a `source` filter; the search in the player and the viewer stays. Revises D-39 | 2026-11-06 | Done |
| D-44 | **Deviation:** the Search page shows at most 2 moments of one video or camera, grouped inside Qdrant's search; B.3's plain top K stays everywhere else | 2026-11-06 | Done |
| D-45 | The upload limit is raised from 500 MB to 2,048 MB, for the demo set; the 900 s extraction timeout stays | 2026-11-08 | Done |
| D-47 | A video is known by its fingerprint (SHA-256 of the file); Colab's ready folders are added by a host script, not a mount | 2026-11-20 | Done |
| D-49 | UCA-timed UCF-Crime windows end 8 s before the UCA time (K-20); the windows are rebuilt once for it. Revises D-24 | 2026-11-23 | Done |
| D-50 | The clip encoder stays InternVideo2_CLIP_S (D-33): Cosmos-Embed1-336p tested on SM-1 (OMNI-X14) and did not meet the rule written before the run | 2026-11-23 | Done |
| D-51 | The alerts inbox: three severity levels, "unread" is "not reviewed yet", a review is final, and only operators and analysts review or assign | 2026-11-23 | Done |
| D-52 | The rule detector: Algorithm 1 records which cells moved (recorded, not decided on); a run of motion, one alert per run; each rule's own pause; severities; settings on the camera | 2026-11-23 | Done |
| D-53 | The PFM reads InternVideo2 clip vectors: on CCD's validation Cosmos-Embed1 was not ahead (AUC 0.9998 against 1.0000, lead time equal); UCF-Crime is encoded with InternVideo2 | 2026-11-25 | Done |
| D-54 | The PFM's clip vectors on a fixed time grid: every 0.5 s on CCD, 1 s on UCF-Crime, anchored at each window's last frame; Algorithm 2's 1 s clip at each point | 2026-11-24 | Done |
| D-55 | A PFM sample's sequence starts at its window's start, not the video's (CCD: else length tells the class). Changes OMNI-903's "all the footage before t" | 2026-11-25 | Done |
| D-56 | The PFM's choices Phase A leaves open: a summary token, positions counted back from t, 2 layers of width 128, softplus Δt, α = 1, one batch per domain per step; X16 measures the last epoch | 2026-11-25 | Done |
| D-57 | How the PFM is presented: an early warning that tells the operator where to look, not a model that predicts the future; a probability timeline, two levels of claim, chosen clear examples; future work: one big event, reinforcement learning from operators' feedback | 2026-11-25 | Agreed (direction; details at OMNI-906, 912, 913) |
| D-58 | A UCF-Crime negative window ends at the video's last decoded frame, not past it: 35 normal videos decode 1-20 frames fewer than their container's duration says; their 54 windows are capped, no other window moves | 2026-11-25 | Done |
| D-59 | The joint PFM: one model for CCD and UCF-Crime, D-56's config except each domain's Δt term weighed by 1 / var(τ); 3 seeds, the epoch and seed chosen on UCF-Crime's validation ROC-AUC; θ_d by the 10% rule on validation; the run record is a file on Drive, not a table | 2026-11-26 | Agreed (written before training) |
| D-60 | The PFM on held-out: OMNI-905's model and θ_d unchanged; SM-2 per positive window at its last grid point (CCD: top-1 and AUC beside the trivial top-3); SM-3 at the first warning; a scene control (the window's first vector alone) beside every number | 2026-11-27 | Agreed (written before the run) |
| D-61 | **Deviation:** the PFM's input may be each clip vector minus its window's first (`minus_first`), so the place cancels out (K-36); trained as D-59; it replaces v1 in the product only if, on UCF-Crime's validation, AUC ≥ 0.70 and the rise ≥ +0.05 | 2026-11-27 | Agreed (written before training) |
| D-62 | **Deviation:** the PFM may answer only "an event is coming" or Normal (`Config.labels = "event"`: UCF-Crime's 13 event classes merged; CCD unchanged), trained as v2; it replaces v2 only if, on UCF-Crime's validation, its AUC beats v2's by more than the larger seed spread and its rise is not below v2's | 2026-11-27 | Agreed (written before training) |
| D-63 | **Revision:** SM-2 becomes "an event is coming": held-out UCF-Crime ROC-AUC ≥ 0.70, with false alarms per hour and lead time reported beside it; Phase A's "the true event in the top 3" is still reported for models with classes | 2026-11-27 | Agreed (written before the measurement) |
| D-64 | **Revision:** SM-2 measured within each window (a sample near the event against an earlier one of the same window, held-out UCF-Crime ≥ 0.70); the pooled AUC still reported. **Amended before training:** only the event-only model is trained again, each seed's epoch chosen by UCF-Crime's validation within-window AUC; the served model is its best seed by that measure if its flat-line check is ≤ 0.60; v2 is measured for reference only | 2026-11-27 | Agreed (written before any of these numbers was computed; amended before training) |
| D-65 | **Deviation** (Algorithm 4) and **revision** (SM-2's range): the forecaster trained to forecast: Fix 1 distance-weighted class error, Fix 2 ranking inside the window, versions A, B, C; eight measures; the epoch by UCF-Crime's within-window AUC among epochs passing the flat-line check (≤ 0.60); SM-2 `close` τ [8, 13) s | 2026-11-28 | Agreed (written before training); SM-3 pass, SM-2 fail (OMNI-X22) |
| D-66 | **Revision** (how SM-2 is measured): held-out UCF-Crime's event windows shifted 8 s earlier, as training's (D-49's rule); A stays served, B for reference only; the unshifted 0.5736 kept beside | 2026-11-28 | Agreed (written before the run); SM-2 0.7851, pass (OMNI-X23) |
| D-67 | **Revision** (the alert rule, UCF-Crime): warn when the score rises by `δ` over the same camera's mean of 20-5 s before, `δ` set on validation normal windows at a false-alarm share of 5% (2%, 10% beside); CCD keeps the level line; it wins only with more held-out crime windows warned at 5% | 2026-11-29 | Agreed (written before the run); rise lost, level line stays (OMNI-X24) |
| D-68 | How the served forecaster reads a window from stored footage: grid points back from the segment's time (UCF-Crime 1 s, the last 30 s; CCD 0.5 s, the last 5 s), each the latest kept frame's clip vector in the step before it, stopping at a gap or the footage's start; the answer is `event_coming`, `score`, `θ_d`, the domain word, no event type and no time | 2026-11-28 | Agreed (OMNI-910) |
| D-69 | How the model raises alerts: every footage with clip vectors scored (D-68's window), a second warns at `1 − p(Normal) ≥ θ_d`; one alert per run of warning seconds, at its first; "Event coming: crime / crash", the score as confidence, no time; severity crash high, crime high from 0.90 else medium | 2026-11-29 | Agreed (OMNI-911) |
| D-71 | **Deviation** (SM-5): traffic (CCD) → surveillance (UCF-Crime); a CCD-only backbone frozen with a fresh head against the same model from scratch, both on 10% of UCF-Crime's training videos, 3 seeds, 120 epochs each; held-out within-window AUC, lift ≥ 10% and beyond the seed spread | 2026-12-08 | Agreed (written before training); SM-5 pass on held-out, +68.3% (OMNI-1104) |
| D-72 | A setting is one registry entry on the loaded forecaster (head, word, window, alarm line); a new one comes in the run's `run.json` with a head trained on the served backbone, frozen, checked by digest; it never replaces an entry or a head | 2026-12-11 | Done (OMNI-1105) |
| D-73 | **Deviation** (§3.3.3: MCP inside the query service): MCP is its own `mcp` service (FastMCP 4.2.9, Streamable HTTP at `https://localhost/mcp`), a thin client of the query API; three tools and a live alert resource; scoped keys `osk_…` stored as SHA-256, acting as one user and never beyond that user's role; every check, log and the rate limit (60 calls/min per key, 429 → tool error) in the query service | 2026-12-14 | Agreed (written before building, OMNI-1500) |
| D-74 | Incident reports (Algorithm 6, single camera): Qwen2.5-VL-7B-Instruct served by vLLM on our own Modal deployment (one GPU: L4, else A10G, else L40S, amended 18 Dec; scales to zero, about $1.19–2.44 an hour while running; amended 14 Dec from Google Cloud), one client with a fake for tests; **Deviation:** the query from the alert, not a verification trace (slice 12 skipped); ±30 s window, three retrievals, re-rank 0.5 / 0.3 / 0.2, top 12 (**Deviation**, 18 Dec: at most 2 per 2 s bin), 2 s bins, citations as a `cite` list in the structured answer (18 Dec), `[C3@14:05:02]` / `[V12@0:34.5]` citations, one synthesis call; an uncited sentence is flagged | 2026-12-14 | Agreed (OMNI-1300, written before building) |
| D-75 | Reports finished and across cameras (slice 14): **sites** of cameras or videos with hand-set overlaps; Algorithm 6's spatial term (1 own, overlap in the site, 0 outside) and FOV filter (overlap > 0); a report from a confirmed alert or a **manual incident** (site, member, time); one clock per site (video offsets, 0 by default); a cited **headline** in the same call ("Unclear from the evidence" when not shown, the alert type only a hint); edit text, then finalise read-only, the model's text kept; operators and analysts edit, admins read (no viewer role); PDF by ReportLab 5.0.1 in `query` (amended 23 Dec from 5.2.0, which needs Pillow 13) | 2026-12-23 | Agreed (OMNI-1400, written before building) |

---

## D-1 · CCD replaces DoTA · 2026-09-20

**Why:** DoTA cannot be obtained. All three Google Drive links in its repository (the 55 GB
frame archive, the split archives, the extras folder) return 404; GitHub issue #43 has
access requests with no reply. The repository's `DoTA_urls.txt` lists the 184 YouTube
sources; every one was probed with `yt-dlp --simulate` on 2026-09-20: **0 alive, 184
dead**, while a control URL resolved on the same machine and version.

**Instead:** CCD (Car Crash Dataset): 1,500 crash clips and 3,000 normal clips as video
files, with per-frame accident labels, built for accident anticipation.

**Knock-on:** CCD replaces DoTA for SM-2, SM-5 and TC-5; `data/dota/` renamed `data/ccd/`;
`datasets.md`, `dataset-layout.md` and the slice plan updated.

## D-2 · SM-3 revised · 2026-09-20

**Why:** Phase A §4.1 set SM-3 at "warnings fire at least 15 seconds before the event". The
DoTA annotations survive in the repository, so its timings could still be measured, across
all 4,677 clips at 10 fps:

| Measure | Value |
|---|---|
| Median clip length | 9.9 s |
| Mean footage before the anomaly | 3.8 s |
| **Median footage before the anomaly** | **3.6 s** |
| 90th percentile | 5.8 s |
| Maximum | 23.0 s |
| Clips with at least 5 s before | 903 of 4,677 (19.3%) |
| Clips with at least 10 s before | 41 of 4,677 (0.9%) |
| **Clips with at least 15 s before** | **8 of 4,677 (0.2%)** |

The 15 s target was unreachable on the dataset Phase A assigned to it, under any model.
Dash-cam accident datasets are trimmed tight around the crash (CCD clips are 5 s, DADA-2000
around 10 s), and published accident anticipation reports time-to-accident in low single
digits.

**Instead:** SM-3 keeps its intent (warn early enough to act) and becomes **mean
time-to-accident (mTTA)** on CCD, the literature's standard metric. The target is set in
slice 6 from CCD's measured pre-event distribution, **before any model is trained**, and
the full distribution is reported with the mean. Phase A's 15 s, this analysis and the
revised target all go in the Phase B book. Taken in week 4, before any forecasting code.

## D-3 · Files: every decoded frame is gated · 2026-09-23

**Why:** the first implementation sampled one frame a second and gated the samples with a
5-sample buffer. Algorithm 1 has no sampling step, and the sampling made every 5 s CCD clip
fall entirely inside the warm-up (0 scored; `results.md`, OMNI-303/304).

**Instead:** every decoded frame is gated; the buffer is time-based, warm-up while
`Buffer.duration < 2Δ`, Δ = `MOTION_STRIDE_S` = 0.5 s; each frame is compared with the
buffered frame nearest `t - Δ`; the admitted frame carries its causal clip
`[t - 2Δ, t]` (`clip_start_s`, `clip_end_s`). Timestamps are compared with a 1e-6 s
epsilon so floating-point error cannot flip a frame back into warm-up.

## D-4 · Deviation: blur before differencing · 2026-09-23

**Why:** without it, two frames of a still scene differ pixel by pixel from sensor noise,
which forces a higher cell threshold (missing real motion) or admits noise as motion.

**What:** `cv2.GaussianBlur`, kernel `MOTION_BLUR_KERNEL` = 21, before the difference.
**Cost:** 0.57 s of 0.83 s scoring on a 300-frame 30 fps clip (OMNI-310). The same 21 px
kernel is a larger share of a 320x240 frame than of 1280x720; effect not measured.

## D-5 · Addition: a row for every frame, files only for admitted frames · 2026-09-23

**Why:** the UI shows discarded frames with their reason and score, so every frame needs a
row; writing a JPEG for every frame is the disk cost sampling used to avoid. Algorithm 1
only forwards admitted frames; the rows for discarded ones are an addition, not a change to
what is admitted.

**Live cameras store admitted frames only** (OMNI-501, 2026-09-30) — a row per frame at
15 fps is about 1.3 million rows per camera per day; the counters keep the gate explainable
(`camera_stats`: `gated`, `admitted_motion`, `admitted_heartbeat`, `discarded`, beside
`captured` and `dropped`). The row for every frame stays for files, where the threshold
slider needs the discarded scores.

**Heartbeat (step 5):** `HEARTBEAT_INTERVAL_S` = 1.0 s, untuned.

## D-6 · Re-gating decodes the source again · 2026-09-23

**Why:** only admitted frames have a JPEG, so re-scoring stored images could only ever
discard more; lowering the threshold could never bring a frame back. That is a correctness
problem, not a speed one. The plan said gating runs from stored frames so the slider is
fast; the build does not do that.

**Cost:** 0.3 s on a 5 s 10 fps clip, 1.4-2.0 s on a 10 s 30 fps clip, growing with length
(open in `known-issues.md`).

## D-7 · H.264 playback copy at upload · 2026-09-24

**Why:** CCD is MPEG-4 Part 2, which browsers do not play. A non-H.264 upload gets a
transcoded copy (`videos.playback_path`) made inside the upload request; the original is
kept for decoding. 0.66 s on a 5 s clip. `/thumbs/` and `/media/` are served by nginx
straight from the volumes so the grid and player do not go through the API; that is also
why they have no token check (open in `known-issues.md`).

## D-8 · Durable queue · 2026-09-25

**What:** persistent messages, each publish waits for the broker's confirm, the consumer
acknowledges only after the database commit. **Why:** NFR-5; it survived a consumer kill and
a broker recreate with 1,800 of 1,800 frames (OMNI-311). **Cost:** 12-15 ms per frame,
because confirms are one at a time; batching them was not built (open in
`known-issues.md`).

## D-9 · Live capture gates every frame · opened 2026-09-26, done 2026-09-30

**Was (a deviation, 2026-09-26 to 09-30):** the live worker read the stream frame by frame
but gated and published only one frame per `LIVE_SAMPLE_INTERVAL_S` = 0.2 s (about 4.2
frames/s from a 15 fps feed), the same kind of sampling D-3 removed from files. The reason
given in the code was that a live stream "cannot afford to" gate every frame. At 0.2 s this
machine sustained 8 feeds, not 10 (OMNI-317).

**Now (OMNI-501):** Algorithm 1 as written, no sampling. Every decoded frame of a live
stream goes through the same `MotionGate` and `process_frame()` as a file, with the same
settings (Δ, grid, threshold, active cells, blur, heartbeat). `LIVE_SAMPLE_INTERVAL_S` is
removed. The deviation is closed; D-4 (blur) is the only one left in the gate.

**Why sampling was the wrong lever:** the load in OMNI-317 came from storing a row for
every sampled frame, not from gating. The live worker now publishes only admitted frames
(D-5), so the gate sees 15 frames/s and the queue sees what it admits.

**Evidence:** `cam05`, two 60 s runs: 15.0 frames/s gated, 0 dropped, 3.1-3.3 frames/s
admitted and stored, ingestion at 36-39% of one core (`results.md`, OMNI-501). One camera
only; ten feeds are measured in OMNI-509.

## D-10 · Live worker drops and counts · 2026-09-26

In-process queue of 10 frames and a broker backlog limit of 2,000 (`LIVE_MAX_BACKLOG`);
beyond either, frames are dropped, counted (`captured = published + dropped + queued`) and
logged as a summary about every 5 s. Memory stays flat instead of growing (OMNI-314). Sizes
untuned. A dropped frame was never accepted, so NFR-5 does not count it.

## D-11 · Reconnect with backoff · 2026-09-26

First retry 1 s, doubling, cap 30 s, jitter 20%, so a dead camera is not retried every
100 ms and ten cameras do not retry in step. Recovery takes up to the cap plus the source's
first keyframe (11.4-20.5 s measured, OMNI-313).

## D-12 · Camera start waits for the stream to open · 2026-09-26

The reachability check before a start waits for the stream to open, not for a frame; the
worker's own first frame confirms it. Waiting for a frame twice made a start take about 17 s
and failed healthy starts, because the simulator's first frame takes 3-5 s. Start is now
about 7 s (OMNI-312).

## D-13 · Live frames on a queue and a consumer of their own · 2026-10-01

**Why:** NFR-1. Live frames and a file's segments shared one queue and one consumer, first in
first out, and an extraction publishes its frames in one burst; a live frame waited behind
it, 6.14 s with a 1,930-frame file (K-1, OMNI-316).

**What (OMNI-502):** live workers publish to `omnisight.segments.live`; file extraction keeps
`omnisight.segments`. A second consumer service, `consumer-live`, runs the same image and
code with `CONSUMER_ROLE=live` and reads the live queue only, not even the camera queue, so
nothing waits in front of a live frame inside the process either. `consumer` keeps the file
queue and the camera status and stats queue. Both queues are declared the same way (durable,
with a dead-letter queue); messages are persistent and confirmed by the same publisher, and
acknowledged after the commit by the same callback (D-8, NFR-5). `LIVE_MAX_BACKLOG` now
measures the live queue only, so a large upload no longer makes live capture drop frames.

**Not chosen:** a priority queue on one consumer (live frames would still share that one
consumer's throughput with the file, and wait behind messages it already holds; not
measured), batched commits (OMNI-510, only if NFR-4 needs it).

## D-14 · The wall's preview · 2026-10-01

**Why:** FR-9. Sixteen tiles must not be sixteen video streams; a tile needs the current
frame about once a second.

**What (OMNI-503):** each live worker writes the frame the stream just delivered, admitted
or not, to `/data/previews/camera-{id}.jpg` (volume `preview_storage`) at most every
`LIVE_PREVIEW_INTERVAL_S` = 0.5 s, longest side at most 640 px, JPEG quality 70. It is
written on the capture thread, before the gate and the queue, so it shows the stream even
when the pipeline drops frames; a failed write is counted and never stops capture. The file
is written to a temporary name and renamed over the old one. The worker removes it when it
ends. `GET /cameras/{id}/preview` in query serves it with the token check (operator or
admin), not through nginx, so K-3 does not grow. `ETag` is the file's write time in
nanoseconds, read from the open file so the tag and the bytes are the same frame;
`If-None-Match` with it gives a 304 and no body; `Cache-Control: no-cache`; `Last-Modified`
lets a client show the frame's age. 404 with the reason when there is no file, or when the
camera's last stats report says it is not being captured (stopped, or silent for
`CAMERA_STATS_STALE_S`), so a file left behind by a killed worker is not served as current.

**Consequence:** the ETag changes on every write, so on a live feed a tile polling once a
second gets a new JPEG every time, still scene or not; a 304 means no new frame was written
(a frozen or lost feed). That is what makes the ETag usable as liveness (OMNI-504, OMNI-507),
and it is why OMNI-506's "mostly 304s on still scenes" does not hold as written (K-12).

## D-15 · Camera state from evidence; query resumes capture · 2026-10-02

**Why:** FR-9, *see immediately which feeds are healthy*, and K-5: after an ingestion
restart nothing captured, while the camera still read `connected`.

**State (OMNI-504):** `GET /cameras/live` works out each camera's state on every request
from ingestion's worker list (`GET /workers`) and the preview's write time (OMNI-503), never
from a stored status. `live`: a worker is reading and the newest frame is at most
`LIVE_STALE_AFTER_S` = 3 s old. `frozen`: a worker is reading, the frame is older.
`offline`: the worker is reconnecting or still connecting, or capture was asked for and
there is no worker, or ingestion cannot be reached. `stopped`: no worker and nobody asked for
one. The existing `cameras.status` is left as it was, the last observed reachability; the
wall does not use it.

**Resume:** `cameras.capture_enabled`, set by a start that worked, cleared by stop, disable
and delete. The ticket says ingestion resumes capture on startup, but ingestion has no
database and so cannot know which cameras were being captured. **Query does it instead**:
every `CAPTURE_RESUME_INTERVAL_S` = 5 s it reads ingestion's worker list and starts every
`capture_enabled` camera without one, through the same call as the Start button, each start
on its own thread; a camera whose start fails is retried after 5, 10, 20, 40 s, then every
60 s. The effect asked for is the same (capture comes back with nobody pressing Start), and
it also covers query restarting and a worker that failed. Ingestion stays a service nothing
but query calls, and that calls nothing but the broker.

**Not chosen:** ingestion reading `cameras` from Postgres on startup (a database dependency
for the service that only touches video); ingestion calling an internal route on query (a
second direction of calls, and a route that would need its own protection).

## D-16 · The rewind buffer is the stored admitted frames · 2026-10-02

**Data model:** there is no separate short-term buffer. A live camera stores every frame the
gate admits (OMNI-501), each as a `segments` row (`video_id` null) with a full JPEG under
`/data/frames/camera-{id}/` and a thumbnail; the heartbeat admits at least one a second on a
still scene, more when something moves. That **is** the last few minutes, on disk, so
`GET /cameras/{id}/buffer?minutes=N` (1-10, default 5, OMNI-505) reads those rows: admitted
frames whose capture time is in the last N minutes, oldest first. No second copy is kept,
and nothing is held in memory.

**What it is:** a flip-book of stills at the gate's pace, not video: about one frame a
second on a still scene, up to the feed's frame rate in constant motion; frames the gate
discarded are not in it.

**Images:** each frame carries `thumb_url` (nginx, `/thumbs/`, no token, as every thumbnail
since OMNI-307, K-3) and `frame_url`, a new route, `GET /cameras/{id}/frames/{segment_id}/image`,
which serves the full frame through query with the token check, so full frames are still
never served by nginx.

**Not covered here:** how long frames are kept (until retention, slice 16; K-8) and the
response size of ten minutes of a busy camera (no paging).

## D-17 · Live needs frames arriving steadily, not one fresh frame · 2026-10-02

**Why:** K-13. With the simulator paused, the worker still received late bursts of old
frames at each 10 s read timeout; each burst rewrote the preview, and by OMNI-504's rule (a
frame in the last 3 s) the camera read `live` for about 3 s, twice. On the wall that is a
frozen picture looking live, which OMNI-507 forbids.

**What (OMNI-507):** the live worker keeps the arrival times of the last
`LIVE_STEADY_WINDOW_S` = 3 s of frames and reports `receiving` in its snapshot: at least two
frames that arrived at least `LIVE_STEADY_MIN_SPAN_S` = 1 s apart. A healthy 15 fps stream
has about forty spread over the window; a burst lands within milliseconds; a 1 fps camera
still counts. `GET /cameras/live` now reads `live` only when the worker is running **and**
receiving **and** the newest frame is at most 3 s old; running otherwise is `frozen`. This
changes D-15's rule for `live`; the other states are unchanged.

**Evidence:** `verify_camera_states.py` with the simulator paused: before, `live` at 10.5 s
and 20.5 s; after, `frozen` at 2.4 s and nothing else until `offline` (`results.md`,
OMNI-507). On the wall, nine tiles went Live, Frozen, Offline with no Live in between.

**Cost:** a camera that has just started or reconnected reads `frozen` for about a second
before `live`, until a second of steady frames has arrived. Not chosen: hysteresis in the
browser (each client would decide on its own, and the API would still say `live`).

## D-18 · Each camera's worker in a process of its own; one thread per decoder and per OpenCV call · 2026-10-03

**Why:** NFR-4 (K-2). OMNI-509 found ten realistic feeds losing most of their frames before
the gate, with ingestion spending about twice the gate's measured work: one Python process
running every camera's threads, and each stream's decoder starting a thread per CPU (196
threads for ten cameras on 8 CPUs).

**What (OMNI-510a):** `LIVE_WORKER_PROCESSES` (on): each camera's `LiveWorker` runs in a child
process (`app/worker_process.py`, started with "spawn"); the parent's registry and routes talk
to it through a pipe, and a child that dies reads as failed and is resumed (D-15).
`LIVE_DECODER_THREADS` = 1: one decoder thread per stream (it keeps up with 1280x720 at 24 fps).
`OPENCV_THREADS` = 1: one thread per OpenCV call, process-wide; the cameras are the
parallelism. **Every frame is still gated** (Algorithm 1, D-9); nothing is skipped.

**Evidence (`results.md`, OMNI-510a):** ten realistic feeds, 3 minutes, without the wall:
gated 80 → 108 frames a second with the decoder cap, 118 with both thread caps, 228 with processes as well (of 282
offered). The 10-minute rerun with the wall open: 157 frames a second gated, worst latency
6.65 s → 3.87 s, all containers at 821% of the 800% Docker has. Still not sustained (K-2).

**Cost:** about 90 MiB more memory per camera (ingestion peaked at 903 MiB with ten); a start
takes a second or two longer while the child process comes up. File extraction (uploads) runs
its blur on one thread now too; not measured.

## D-19 · NFR-4 revised: 3 live feeds per machine of this class · 2026-10-03

**Phase A's NFR-4:** handle 10 or more live video feeds at once without slowing down.

**Why it is revised:** measured unreachable on the development machine with Algorithm 1 as
written (every frame gated, D-9), and the reason measured, as D-1 and D-2 did for DoTA and
SM-3. OMNI-509: 1 feed sustained, 10 realistic feeds losing most of their frames, with
storage idle; the loss was in ingestion. OMNI-510a (D-18) removed most of ingestion's
overhead and 10 feeds still did not fit: the containers needed more than the 800% of CPU
Docker has. The limit is this 4-core machine, not a part of the design.

**The revised requirement:** **3 live feeds per machine of this class** (Intel i7-1165G7, 4
cores / 8 threads; Docker with 8 CPUs and 7.6 GiB; everything on the one machine), every frame
gated, on realistic surveillance footage with about one 1280x720 feed in three, with the camera
wall open and polling, **sustained** under the definition fixed before any NFR-4 run (OMNI-509:
no frame dropped, every frame stored within 5 s, the live queue not growing, every feed `live`
at every second), **over 10 minutes**. More cameras by adding machines: each camera's worker
already runs in a process of its own (D-18) and cameras share nothing in ingestion. That is
the design's answer, **not measured** here.

**How the number was chosen:** from the measurement, not from what passes. The definition was
not changed. A ladder with the wall visible (`results.md`, NFR-4 revision): 4 mixed feeds
sustained over 3 minutes but **not** over 10 (8 frames dropped, 1-4 seconds not `live` per
feed, from hiccups on a machine at 331%); 3 mixed feeds sustained over 10 minutes (0 dropped,
worst 166 ms, always `live`). The 10-minute run decides. Phase A's 10, the measurements and
this revision all go in the Phase B book.

**2026-10-16 (OMNI-613): the one-operation grid tried; the number stays 3.** The cell means
computed in one array operation (identical scores, Algorithm 1 unchanged) make the gate's step
1.4-1.8 ms a frame cheaper. With the wall open, 5 feeds now hold for 3 minutes (they did not),
and 4 feeds over 10 minutes drop nothing at 229% (8 dropped at 331% before), but one feed read
not `live` for 2 seconds, so 4 is still not sustained under the unchanged definition; 5 over
10 minutes fails the same way. `results.md`, OMNI-613. Every software candidate in K-2 has now
been tried; what is left is hardware.

## D-20 · The live worker's buffer holds about 2 s of frames · 2026-10-03

**Why:** the bounded queue between a camera's capture and its gate (OMNI-314) held 10 frames,
sized when only sampled frames went through it (about 2 s at 5 a second). Once every frame was
gated (OMNI-501) it held a third of a second of a 30 fps stream, and a moment's hiccup dropped
frames even with the machine mostly idle: 2-6 mixed feeds dropped 4 to 1,345 frames in 3
minutes at 150-422% CPU.

**What:** `LIVE_QUEUE_SIZE` = 60: 2 s at 30 fps, 2.5 s at 24 fps. Nothing is skipped; a short
hiccup is absorbed instead of dropped. **Cost:** memory, at most about 166 MB per 1280x720
camera while its queue is full. **Evidence:** 4 mixed feeds, 3 minutes, wall hidden: 406
frames dropped with 10, 0 with 60.

## D-21 · UCF-Crime training event times come from UCA, picked by a written rule · 2026-10-07

**Why:** lead-up windows are derived by working backward from each event (Phase A §3.4,
§3.6), and UCF-Crime times its anomalies for the 290 test videos only. The 810 training
anomalies have a class and no time.

**Obtained:** UCA (Yuan et al., CVPR 2024) from the project's GitHub repository, commit
`e478cb5b`, Apache-2.0, academic use. Unlike DoTA (D-1) it downloads: every file, every size
equal to the repository's (`dataset-layout.md`). Its 1,854 video names all match the official
lists; 804 of the 810 training anomalies are covered.

**Where every UCF-Crime event time comes from:**

| Videos | Source | Timed |
|---|---|---|
| 140 official test anomalies | `Temporal_Anomaly_Annotation_for_Testing_Videos.txt` (frame numbers at 30 fps) | 140 |
| 810 official training anomalies | UCA, by the rule below | **594** |
| of which not in UCA | - | 6, no time |
| of which in UCA, no segment matches | - | 210, no time |
| 950 normal videos | no event | - |

**The rule** (the semi-automatic step Phase A names), written into
`scripts/uca_event_times.py` from training-video descriptions only, **before** the agreement
below was computed, and not changed after: each class has a list of word patterns naming
its act ("collided", "crash" for RoadAccidents; "shot", "gun" for Shooting; ...). The event is
the UCA segment with the earliest start whose sentence matches; start and end are that
segment's. **No match, no time:** the video gets no window. The 216 untimed training videos
are listed by the script. Inspected samples miss for wording the rule does not list
("a burst of flames" for an explosion, a fight in a robbery) or because no sentence describes
the act; no bug was found. Widening the patterns could time more, but the agreement would
then have to be measured again on data already seen, so it was left as written.

**Agreement** (`results.md`, OMNI-603): on the 140 official test anomalies, the rule times
110; its start against the official start: **median 3.0 s, mean 11.3 s** apart, 34% within
1 s, 66% within 5 s, 85% within 10 s; UCA tends to start earlier (median -0.8 s).

**What this means for the windows:** a UCA-derived window ends about 3 s from where the
official annotation would put the event (median), with a tail of large misses. Training
windows (UCA) and held-out windows (official) are therefore not equally exact. OMNI-609's
hand check samples both sources and compares them; if UCA windows are wrong noticeably more
often, it goes in `known-issues.md` before slice 9.

**Not used:** UCA's own Train / Val / Test split (it is not the official one; OMNI-605 fixes
the split from the official lists); its descriptions of non-crime events.

## D-22 · The train / validation / held-out split, fixed once · 2026-10-08

**Why:** every measurement from slice 9 on compares models on the same clips. Phase A asks
for "held-out clips" (SM-2) and "a held-out validation split" to set alert thresholds
(§3.5.4.2) but gives no fractions, so they are chosen here, before any window is used.

**The rule** (`omnisight_common.datasets.split`, seed **605**, inputs sorted before every
shuffle):

| Dataset | Held-out | Validation | Train |
|---|---|---|---|
| UCF-Crime | the official 290 test videos, exactly | 15% of the official training list, per class, and within a class per timed / untimed | the rest |
| CCD | 15% of crash clips, by whole source video; 15% of normal clips | the same | the rest |
| VIRAT | evaluation only (SM-1); no training split | - | - |

**Why 15%:** UCF-Crime's official test set is 290 of 1,900, 15%; validation and CCD's two
held-back parts use the same share, so the parts are comparable in size across the two
training datasets. Not tuned against anything.

**Choices inside the rule:**
- UCF-Crime validation is also stratified by timed / untimed, so validation keeps the same
  share of videos that get lead-up windows as train (the ticket asked for class only)
- CCD crash clips are assigned by `youtube_id`, whole groups at a time, in shuffled order,
  to held-out until it reaches 15%, then validation, then train. A group is never split,
  so held-out overshoots by part of one group: 243 crash clips instead of 225. CCD normals
  (BDD100K) have no source-video field and are split per clip
- Split names: `train`, `validation`, `held_out`, `evaluation`

**The split never moves:** the committed `datasets/splits/*.csv` are the split.
`scripts/build_dataset_split.py` rebuilds it and stops, writing nothing, if a rebuilt file
differs from the committed one; a test checks the rebuild byte for byte. `.gitattributes`
keeps `datasets/` byte-exact (no line-ending conversion) so the hashes hold on every
checkout. Counts and hashes: `results.md`, OMNI-605.

## D-23 · The SM-3 target rule, written before CCD's footage was measured · 2026-10-08

**Why:** D-2 sets SM-3's target from CCD's pre-event footage, before any model is trained,
so it cannot be chosen to flatter a result. The rule comes first, then the numbers.

**The rule** (OMNI-606's recommendation, adopted unchanged):

> **SM-3 target = mean time-to-accident (mTTA) of at least half the median pre-event
> footage in CCD's held-out crash clips.**

- *Pre-event footage* of a crash clip = seconds from the clip's first frame to its first
  accident frame = index of the first `1` in `binlabels` / 10 fps (`event_start_s` in the
  manifest)
- *Held-out crash clips* = the 243 crash clips with `split = held_out` (D-22)
- Warning at the very first frame is the ceiling any model can reach; half of the median
  means warning, on average, within the first half of the typical lead-up
- The value is used as computed, not rounded to a friendlier number

**Disclosed:** OMNI-604's sanity check printed the median start over all 1,500 crash clips
(3.6 s) before this entry was written. The rule is the one written in the ticket file when
the sprint was planned, before that; it is not changed here.

**Applied** (`scripts/ccd_pre_event.py`, `results.md` OMNI-606): held-out median pre-event
footage **3.60 s**, so **SM-3 target: mTTA ≥ 1.80 s**. The ceiling (warning at the first
frame) is the held-out mean, 3.68 s.

**What the distribution says:** every CCD crash clip has between 3.0 and 4.9 s before the
accident (none under 1 s); the accident always falls in the last 2 s of the 5 s clip. That
is how CCD was cut, not how long real lead-ups are, so the target measures early warning
within CCD's window, not the 15 s Phase A asked for (D-2).

## D-24 · How lead-up windows are cut, and when an event gets none · 2026-10-09

**Why:** Phase A derives lead-up windows "by working backward from each known event"
(§3.4, §3.6) and runs the predictor on "30s and 60s" windows (TC-5), but does not say what
happens at the edges: an event near the start of its video, a video with two events, a
dataset whose clips are 5 s long, or where negative windows come from. The rules are fixed
here, in `omnisight_common.datasets.windows`, before the windows are used.

**The rules** (seed **607**, inputs sorted before any random draw):

| Case | Rule |
|---|---|
| Positive, UCF-Crime | `[event_start - L, event_start)` for L = 30 s and 60 s. Half-open: a window never contains any part of the event |
| Less than L before the event | the window starts at 0 instead, keeps its nominal L, and is flagged `shortened` |
| Second interval (16 UCF-Crime test videos) | no window: its lead-up runs through the first event. Skipped and counted, per L |
| Event at 0 s | no window (no footage before it). Skipped and counted |
| Event after the probed end of its video | no window. Skipped and counted |
| Anomaly with no time (216 UCF-Crime training videos, D-21) | no window. Recorded as skipped, per L, so every anomaly is accounted for |
| Positive, CCD | one window `[0, accident_start)`, as long as the footage is (3.0-4.9 s, D-23). Its nominal length is empty: no 30 s or 60 s window exists on CCD and none is made |
| Negative, UCF-Crime | one window per normal video and L, start drawn uniformly from `[0, duration - L]` (floored to the millisecond); a video shorter than L gives `[0, duration)`, flagged `shortened` |
| Negative, CCD | one window per normal clip; its length drawn from the crash windows of the **same split**, so negatives have the positives' length distribution; position drawn as above |
| Split | every window takes its clip's split from `datasets/splits/` (D-22) |

**Duration and fps from each video's own probe, never assumed.** The full videos are on
Drive; `scripts/probe_dataset_videos.py` runs `ffprobe` on every UCF-Crime and CCD file in
Colab and writes `video_probe.csv` (fps, frame count, duration). The derivation stops if any
video has no probe. UCF-Crime's official frame numbers stay converted at 30 fps (its readme);
every video not at 30 fps (CCD: 10 fps) is listed in `results.md`, not silently re-timed.

**Shortened windows are kept, not dropped.** A positive window of 1 s before an event is
still lead-up footage; dropping it would remove most UCF-Crime events whose annotated start
sits in the first seconds. The flag and the real `length_s` travel with every window, so
training can filter by length without the windows being re-derived.

**Fixed once, like the split:** `scripts/build_event_windows.py` exports
`datasets/windows/{dataset}.csv` and `{dataset}_skipped.csv` and refuses to overwrite an
existing file with different content; `event_windows` rows are inserted, never replaced, so
OMNI-609's hand-check verdicts survive a rerun. Counts and hashes: `results.md`, OMNI-607.

**Disclosed:** before this entry was written, the build script was smoke-tested once with
stand-in durations (UCA's, 600 s otherwise) to check that it runs end to end; that output
was deleted. The rules above were in the code before that run and were not changed after it.

## D-25 · Dataset footage enters through the upload function · 2026-10-09

**Why:** the sprint rule is that dataset footage is ordinary footage: no back door into the
product.

**How:**
- `POST /videos/upload`'s body became `store_video()` (sniff, stream to storage, row,
  probe), unchanged in behaviour; `POST /datasets/{name}/load` calls the same function for
  each clip, read from the mirror mounted read-only into `query` at `/datasets`, then
  extracts it like any video, one clip at a time. Only two things differ: `source =
  dataset`, and `retention_until` is NULL, never a date. `scripts/backfill_retention.py`
  now skips dataset rows, which it would otherwise have given a date
- Resumable without a queue of its own: a clip is done when its video is `ready` with a
  finished extraction; each call takes the clips not done yet. The manifest link is written
  in the video row's own transaction, so a restart never stores a clip twice
- Which clips: D-26

**Tests on their own database** (K-18): the query tests now run on `omnisight_test`,
created and migrated by their `conftest.py`, so `uv run pytest` can never delete footage
loaded into the stack.

**Considered and reverted the same day:** for the full load the ticket first planned
(5,065 clips), the upload limit was raised to 2,048 MB (19 files over 500 MB) and the
extract timeout to 2,400 s (two hour-long videos). D-26 dropped the full load, so both are
back to 500 MB and 900 s: no change to the product without a reason that still holds.

## D-26 · Model measurements on Colab; the product holds only the hand-check sample · 2026-10-09

**Why:** OMNI-608 planned to load CCD (4,500), VIRAT (275) and UCF-Crime held-out (290)
into the product, so models could later be measured inside it. Measured first (`results.md`,
OMNI-608): 50 GB, 2.13M frames, **about 20-23 h of extraction on this machine** with the
simulator stopped, 27-34 h with it running. But real users never see dataset footage: they
connect cameras and upload files. The system is aimed at organisations that already run
GPUs, and the model measurements (SM-1 to SM-4: embeddings, search quality, forecasting)
need one; this laptop has none. Running them through a CPU-only local stack would measure
the laptop, not the method.

**Decision (Ahmad, 2026-10-09):**
- **Model measurements run on Colab** (GPU), from Drive, with the same code
  (`services/common`) and the committed split, windows and sample files. The "real running
  stack" rule in `CLAUDE.md` applies to system measurements (latency, throughput, data loss,
  storage, the dashboard), not to model accuracy
- **The product holds only what it needs to show:** the 60 clips of OMNI-609's hand-check
  sample (30 UCF-Crime: 15 official, 15 UCA, every class; 30 CCD), drawn once with seed 609
  into `datasets/hand_check/sample.csv`, loaded through D-25's path. The window view plays
  them
- VIRAT is not loaded; SM-1's search evaluation runs on Colab

**Not a Phase A deviation:** Phase A does not say where the success metrics are computed.
It is a change to this sprint's plan (OMNI-608's "what goes in").

**What it costs:** the dashboard's "real footage volumes" are the sample's (60 clips), not
5,065. The CCD retention on all 4,500 clips (K-4) is a property of Algorithm 1, not of the
stack, so it moves to a Colab run of the same gate code.

**Amended 2026-10-18 (OMNI-702): the product also holds a VIRAT demo sample.** Search
(slice 7) needs real surveillance footage with people and vehicles to be demonstrated at
all, and none of the 60 hand-check clips is VIRAT, Phase A's search dataset. So the
product also holds **one VIRAT video per scene**, drawn once with seed 702 from the 275
videos with events into `datasets/demo/virat_sample.csv`
(`omnisight_common.datasets.demo`, `scripts/build_virat_demo_sample.py`) and loaded through
D-25's path (`POST /datasets/virat/load`). SM-1 still runs on Colab over all 275.
- **9 scenes, not 11.** Only videos the product accepts are eligible: a file over the
  500 MB upload limit would be refused like any upload. Scenes `0000` (5 videos) and `0001`
  (2) have none under it (642-1,608 MB, 9,075-29,580 frames each, also far past the 900 s
  extraction timeout on this machine), so they are left out before the draw. The limits are
  not raised for demo footage: D-25 tried that for the full load and reverted it the same
  day. Decided with Ahmad. Those two scenes are searchable on Colab only
- A first draw without the size rule (not committed) picked 1,456 MB and 1,111 MB videos for
  scenes 0000 and 0001; the rule was added and the sample redrawn, which also changes the
  other scenes' picks
- The 9 videos: 1,120.6 MB, 23,057 frames in all (OMNI-608's probe), the largest 490.6 MB

**Amended 2026-11-15 (Ahmad): the product keeps only the VIRAT demo sample.** The hand check is
done and its 60 verdicts are stored per window (`event_windows`, linked to `dataset_manifest`, not
to a video), so the 60 hand-check clips were deleted, with the one test upload and every saved
camera frame (5,282). What was removed: 61 videos (1.05 GB), their frame and thumbnail files, the
camera frames' files, and the Qdrant points of all of it (frame_vectors 1,666 → 1,039; clip_vectors
1,039, all VIRAT, unchanged), plus the embed queue's 2,660 jobs for those frames and orphan files
left by earlier deletes (a video `2001`, test cameras `2035` and `2291`, four September uploads).
The deletes followed `DELETE /videos/{id}`'s order (rows, then files); that endpoint does not
remove vectors, so the points were deleted directly. The 4 cameras stay, with no frames.
- **Kept:** the 9 VIRAT videos, 23,057 frame rows (1,039 kept), and their vectors
- **What it costs:** the Windows screen (OMNI-609) has no clip to play; Datasets shows CCD and
  UCF-Crime as 0 of 30 loaded. Reloading them is `POST /datasets/{name}/load` with the `data/`
  subset present (about 36 min of extraction on this laptop)

## D-27 · The hand-check criterion, written before any window was checked · 2026-10-10

**Why:** OMNI-609 checks 60 derived lead-up windows by eye (Phase A: "check a sample by
hand"). The criterion is fixed first, so the agreement rate cannot drift to fit what is seen.

**The criterion** (the ticket's, adopted unchanged):

> **A window is correct when it ends where the event visibly begins (within 1.5 s) and shows
> none of the event.**

- *Where the event visibly begins:* the first moment the annotated event (the clip's class:
  the crash, the robbery, the fight ...) can be seen happening, judged by watching, not by
  the annotation
- *The act itself, not who will do it* (added 2026-10-10 during the check, at Arrest011,
  before judging it): the event begins at the first moment of the act, not when the people
  who will do it appear. Arrest: the first act of restraint, a physical one (grab, push
  down) or holding the person at gunpoint (added at Arrest030), not police standing nearby;
  restraint by guards or bystanders counts when they then hold the person for the police; robbery: the threat or the grab, not the robber walking in;
  fighting: the first blow; road accident: the impact; burglary: the first act of breaking
  in (forcing a door or window, breaking glass, climbing in), or, when the entry is out of
  view, the first moment the intruder is inside or starts taking things (added at Burglary); shooting:
  the first shot, pointing the gun being lead-up (added at Shooting039); robbery: the first
  threat or grab, a gun pointed at the victim included (Robbery006); stealing: the first
  act of taking (grabbing the item, breaking into or opening the vehicle, starting to carry or
  drive it off), looking around being lead-up; shoplifting: the moment the item is hidden
  (pocket, bag, clothes), not picking it up to look at it (added at Stealing). What comes before the act is lead-up,
  which is what a window should contain
- *Within 1.5 s:* the window's end may sit up to 1.5 s before or after that moment. The
  ticket said 1 s; widened to 1.5 s by Ahmad on 2026-10-10, **after 2 of the 60 windows had
  been checked** (Abuse004, Abuse028, both Verified under 1 s; a wider tolerance can only turn
  a Wrong into a correct, so both verdicts stand). Why: judging the start of an event by eye to under a
  second is not reliable, and 1.5 s is still well inside UCA's median 3.0 s distance from the
  official times (D-21), so the check can still tell a good time from a poor one
- *Shows none of the event:* if the event is visibly under way more than 1.5 s before the
  window ends, the window is wrong, whatever the reason
- **Wrong** is recorded with a short reason, one of: *ends too late* (the window contains the
  event), *ends too early* (more than 1.5 s of quiet footage between the window's end and the
  event), *wrong event* (the annotated moment is not the clip's class at all), or *cannot
  tell* (the footage does not show it clearly), plus free text
- **Which window:** one per sampled clip. On UCF-Crime the 30 s and 60 s windows of a clip end
  at the same event start, so the 30 s one is checked; on CCD the clip's only window. The
  verdict is stored on the checked window

**The sample:** `datasets/hand_check/sample.csv` (D-26), drawn before this entry: 30 UCF-Crime
(15 official, 15 UCA), 30 CCD.

## D-28 · The dashboard's rollup is kept by triggers on `segments` · 2026-10-11

**Why:** OMNI-610 asks for an hourly rollup "updated by the consumer in the same
transaction as the insert, so the counts can never drift from the rows" (NFR-5). Inserting
is not the only way `segments` changes: a failed or replaced extraction deletes a video's
rows (`extraction.py`), a re-gate rewrites `admitted` and the files in place (OMNI-306), a
deleted video takes its rows by cascade. Counting in the consumer's Python alone would drift
the first time any of those ran.

**What was built:**

- `segment_hourly (hour, source_type, segments, admitted, file_bytes)`, one row per UTC hour
  of the rows' `created_at` and per source (`upload`, `camera`; dataset footage is an upload)
- Four statement-level triggers on `segments` (insert, update, delete, truncate). Each
  statement adds one aggregated upsert per hour and source it touched, from its transition
  table, so it runs inside the statement's own transaction: the consumer's insert, the
  extraction's delete, the re-gate's update and the cascade each change the rollup in the
  same commit as the rows, or not at all. Application code never writes the rollup
- The rollup reflects the rows that exist: deleting a video takes its frames out of the hour
  they were stored in. The activity chart is "what is held, by when it was stored", not a
  log of everything ever stored
- `segments.file_bytes`: the bytes of the frame and thumbnail JPEGs a row wrote, measured by
  ingestion right after writing them and carried on the message (`SegmentMessage.file_bytes`,
  default 0 so a message queued before it still parses). The consumer cannot see the frame
  volumes, and walking the disk on every dashboard load is what the rollup is there to avoid
- The migration counts the rows already in the table; `scripts/backfill_dashboard_rollup.py`
  fills `file_bytes` on old rows from the disk and rebuilds the rollup, rerunnable

**Not a Phase A deviation:** Phase A does not say how FR-9's figures are computed. It is a
choice of mechanism inside the ticket: the update still happens in the consumer's
transaction, through the database rather than the consumer's code.

**What it costs:** every insert into `segments` runs one extra upsert. Not measured against
the consumer's throughput (OMNI-610 context). `storage_gb` counts only files that have a row:
files left on disk with no row are invisible to it (K-21).

## D-29 · `frame_vectors`: point id = segment id, an absolute `captured_at`, times to the microsecond · 2026-10-19

**Deviation:** Appendix B.2 line 4 sets the identifier shared by a frame's entries to
`frame_id = hash(camera_id, timestamp)`. An uploaded file has no camera, so two files would
give their frames at the same second the same id, and one would overwrite the other. **The
point id is the segment id** (`segments.id`): unique for every source, and the id slice 8's
`clip_vectors` will use for the same frame, which is what line 4's identifier is for
(matching a frame entry to its clip entry). It also makes a write idempotent: a redelivered
message upserts the same point instead of adding a second (shown in TC-3, OMNI-703).

**`captured_at` for every source.** The payload carries an absolute time so one filter
covers cameras and files: a live frame's capture time (its `timestamp_s` is Unix time); for
an uploaded file, which carries no wall-clock time, the upload time (`videos.created_at`)
plus `timestamp_s`. RFC 3339 in UTC, to the microsecond, under a datetime payload index.
A file's `captured_at` is therefore when it was uploaded, not when it was filmed.

**`timestamp_s` in the payload is rounded to the microsecond.** Qdrant 1.19.1 did not read
back exactly a float needing 17 significant digits: in TC-3's first run, 66 of 1,000 upload
timestamps (frame index over 23.976 fps) came back one unit in the last place off
(`results.md`, OMNI-703). Rounded to 6 decimals, a timestamp (up to Unix time) has at most
16 digits, an integer below 2^53 over a power of ten, and round-trips exactly. `segments`
keeps the full value; the payload differs from it by under half a microsecond.

**Where:** `services/common/omnisight_common/frame_vectors.py`; Qdrant `v1.19.1` in
`docker-compose.yml`, no host port, `infra/qdrant/production.yaml`.

## D-30 · The SigLIP 2 checkpoint, pinned, and how it runs · 2026-10-19

**The model:** `google/siglip2-so400m-patch14-384` at revision
**`e8e487298228002f3d8a82e0cd5c8ea9c567f57f`** (Hugging Face, last modified 2025-02-21),
1152-D image and text embeddings, Phase A's dimension. Pinned in `ai_workers` settings
(`frame_model_id`, `frame_model_revision`); the same revision runs locally and on Colab.
Changing either is a new model: stored vectors would no longer compare with new ones.

**How it runs (`services/ai_workers/app/encoder.py`):**

- `AutoModel` / `AutoProcessor`, **float32** on both machines, so local and Colab compute the
  same numbers. The embedding is `get_image_features(...).pooler_output` /
  `get_text_features(...).pooler_output` (transformers 5.20.1 returns an output object, not
  a tensor), then L2-normalised; 1152 dimensions and unit length asserted on every batch
- Frames are read from the stored full-frame JPEG (`frame_path`) and resized by the
  checkpoint's own processor (384x384, bilinear, mean and std 0.5)
- **Text:** lowercased and padded to `max_length=64` with truncation, as SigLIP 2 was trained.
  The processor does neither by default in this version (a test shows it gives a shorter
  sequence), so the encoder does both explicitly; pinned by `test_encoder.py`
- **CPU wheels:** PyTorch comes from its CPU-only index for `ai_workers` (root
  `pyproject.toml`), so the image carries no CUDA libraries (1.59 GB). Colab uses its own
  GPU build of PyTorch with the same encoder code
- **The checkpoint** sits in `models/pretrained/siglip2-so400m-patch14-384/` (never
  committed), downloaded at the pinned revision if missing; a `REVISION` file says which
  revision the folder holds, and a folder with another one is brought to the pinned one
- **Warm-up at startup:** the weights are memory-mapped and read on first use. Without a
  warm-up the first text query took 31.5 s; the service now encodes one blank image and one
  text before `/health` reports it loaded

**Not a Phase A deviation:** Phase A names SigLIP 2 and 1152 dimensions; the checkpoint,
precision and text preparation are choices inside that.

## D-31 · The encoder's speed is measured on a GPU (Colab); the laptop proves it works · 2026-10-19

**Why:** Phase A puts the AI Workers on a GPU (§3.3.2: *"SigLIP 2 and InternVideo2 on GPU,
horizontally scalable"*). This laptop has none: on its CPU SigLIP 2 takes about 9 s per frame
(`results.md`, OMNI-704), slower than one camera's admitted frames arrive and longer than
NFR-1's 5 s on its own. That number describes a machine Phase A did not design for, not the
system. **Ahmad's decision.**

**What changes:**

- **On the laptop:** the encoder is checked for correctness only (TC-2: every admitted frame
  gets a 1152-D unit vector, no error). Slow is acceptable there. Laptop CPU timings are kept
  in `results.md` as "dev machine, no GPU", for information, never pass/fail
- **On Colab's GPU:** the encoder's cost per frame (batch 1 and 8) and per query is
  measured with the same code (`services/ai_workers/app/encoder.py`) and the same pinned
  checkpoint (D-30)
- **NFR-1 and NFR-2** (OMNI-708, OMNI-709): judged as the stack's own times measured
  locally (capture, gate, queue, store, Qdrant, the API) plus the encode time measured on
  the GPU, reported as a combined figure and labelled so. The laptop's end-to-end times with
  CPU encoding are reported too, as information

**GPU used (2026-10-28, Ahmad):** Colab's A100 is often not free and the runtime falls back
to an **L4**. The timings are taken on whichever GPU the runtime gets, named in the result
(OMNI-706 ran on an L4). An L4 is slower than an A100, so an L4 figure is an upper bound.

**Revises:** OMNI-704's "measure on this machine" for the encoder's speed, and the sprint
table's "NFR-1 and NFR-2 are system measurements" (D-26) for the encoding step only.
The GPU measurement is done with OMNI-710 (the Colab ticket), on the same notebook run.

## D-32 · The laptop loads only InternVideo2's text side · 2026-10-28

**Ahmad's decision** (written in the sprint's ticket file on Wed 28, recorded here with
OMNI-706). InternVideo2's video side does not belong on the laptop: with SigLIP 2 already
taking about 4.2 GiB of Docker's 7.6 GiB, and SigLIP 2 already at 9 s a frame on this CPU,
a second video model would not fit beside it and would be slower still. So:

- **Clip vectors** of the product's footage (the 9 VIRAT videos, the 60 hand-check clips)
  are encoded on Colab and imported from Drive (OMNI-708, OMNI-710)
- **On the laptop,** a new upload or a camera gets a frame vector only; fused search ranks
  it by the frame list alone (Algorithm 3 already gives a missing rank the value ∞)
- **On a GPU machine** the same `ai_workers` code also encodes clips (`clip_encoder.py`,
  `video=True`)
- **ai_workers here** loads `ClipTextEncoder(video=False)`: the text tower's weights only

**Measured** (`results.md`, OMNI-706): with both text encoders loaded, ai_workers' process
is 3.84 GiB after 400 queries, 4.17 GiB at peak; InternVideo2's text takes 131 ms a query
(median), SigLIP 2's 1,097 ms.

**Not a Phase A deviation:** Phase A puts the AI Workers on a GPU (§3.3.2); this is where
the laptop stands in for one.

## D-33 · The InternVideo2 checkpoint, pinned, and how it runs · 2026-10-28

**The model:** `OpenGVLab/InternVideo2_CLIP_S` at revision
**`1f9fca1389fd883defc652634d95a21121c85a8c`** (Hugging Face, last modified 2025-05-22,
Apache-2.0). Pinned in `CommonSettings` (`clip_model_id`, `clip_model_revision`), like
SigLIP 2 (D-30, D-34): clip vectors are made on Colab and searched here with the text
side, so both sides must be this exact revision.

**Chosen by the ticket's three checks, not by name** (OpenGVLab's InternVideo2 checkpoints
on Hugging Face, 2026-10-28):

| Checkpoint | 8 frames at 224 | Dimension | Text side on the laptop | Result |
|---|---|---|---|---|
| `InternVideo2-Stage2_1B-224p-f4` | No: 4 frames (`f4`); gated, one 2.8 GB `.pt` | Not read (gated) | Not read (gated) | Fails the first check |
| `InternVideo2-CLIP-1B-224p-f8` | Yes (`f8`) | Not read (gated) | Not checkable: gated, and the repository holds only a 14 MB `1B_clip.pth`, far too small to be the model, so the rest comes from elsewhere | Not one usable checkpoint |
| `InternVideo2-Stage2_6B`, `InternVideo2-CLIP-6B-224p-f8` | — | — | A 6B model | Not checked further: too large |
| `InternVideo2_distillation_models` | Yes (`f8`) | — | `stage1/`: video only, no text side; `clip/`: 2-9 MB files, heads only | No text side |
| **`InternVideo2_CLIP_S`** | **Yes** (config `num_frames` 8, `img_size` 224; run) | **512** (run) | **63M parameters, 131 ms a query beside SigLIP 2** | **Passes all three** |

Its video side is a 24-layer InternVideo2 ViT (1024 wide, patch 14, 309M parameters); its
text side is MobileCLIP's text transformer (63M). It is a small InternVideo2 retrieval
model, not the 1B or 6B the paper reports.

**Deviation (dimension):** Phase A writes a 768-D clip embedding (Appendix B.2, line 3).
This checkpoint's video features are 768-D, but the space where video and text meet is
512-D (`vision_align` and the text projection), and only that space can be searched with a
query. So `clip_vectors` is 512-D: the collection follows the model, as the ticket says.
Confirmed by running it (one VIRAT clip and texts: 512-D, finite, norm 1.0).

**How it runs (`services/ai_workers/app/clip_encoder.py`):**

- **The model code is copied into the repo** (`services/ai_workers/app/internvideo2/`),
  not run from the download. The checkpoint ships its code as `.py` files beside the
  weights; running those means executing files downloaded from the internet (Claude Code's
  permission check refused it), they could change upstream, and they import `flash_attn`,
  which cannot be installed without CUDA. The copy is inference only: the flash-attention
  and fused paths (the config turns them off), training-only parts and the image-only path
  removed, module and parameter names unchanged. Only `config.json` and `model.safetensors`
  are downloaded; every weight loads with every key matched (`strict=True`), and a test
  checks no part of the checkpoint is left out (only the training temperature is unused)
- **float32 on both machines** (the weights are stored half in float16), as D-30
- **Frames:** `uniform_indices` is Algorithm 2's `uniform_subsample`: 8 frames, the middle
  of each eighth of the span, as the checkpoint's own "middle" sampling; a span under 8
  frames repeats its last frame. Each frame resized to 224 x 224 (bicubic, aspect ratio not
  kept), scaled to [0, 1], ImageNet mean and std: the checkpoint's own transform
- **Text:** open_clip's ViT-B-16 tokenizer, the one the checkpoint was trained with; it
  lowercases and cleans the text itself; 77 tokens. Nothing added (a test shows upper and
  lower case give the same vector)
- **The checkpoint** sits in `models/pretrained/internvideo2-clip-s/` (never committed;
  746 MB) and on Colab in `MyDrive/omnisight/models/pretrained/internvideo2-clip-s/`,
  downloaded at the pinned revision if missing, with a `REVISION` file (D-30's
  `ensure_checkpoint`)
- **Licences:** InternVideo2's code Apache-2.0 (OpenGVLab); the text encoder Copyright
  Apple Inc., MobileCLIP's licence; both named in the copied files

**Checked on Colab** (`notebooks/encoders_gpu.ipynb`, NVIDIA L4; `results.md`, OMNI-706):
the same vectors as on the laptop's CPU (one clip, similarity 0.0967 on both). **The motion
check is weak:** 2 of 10 clips rank their own caption first, 4 of 10 a caption of their own
type, and opening and closing a trunk are not told apart. Recorded as measured. The
checkpoint is kept: it is the only one that passes the ticket's three checks, and search
quality is judged by SM-1 (OMNI-713) with both streams fused, not by this 10-clip check.

## D-34 · Embed jobs: a frame's domain, and the model pin shared by every service · 2026-10-28

**A frame's domain** (`FramePayload.domain`, OMNI-703) is not stored on a segment. The
embed job (OMNI-705) takes it from, in order: the live frame's camera, the video's camera,
the dataset the video was loaded from (`dataset_manifest.domain`), and otherwise
**`surveillance`**. A plain upload with no camera has no domain recorded anywhere; Phase A's
main domain is surveillance. If uploads get a domain of their own later, the job takes it
from there instead.

**The pinned checkpoint moved to `CommonSettings`** (`frame_model_id`,
`frame_model_revision`; values unchanged from D-30). ai_workers writes vectors of that model
and query counts (and will search) only vectors of that model, so both read the same pin.

**`frames_embedded` counts frames, not points:** an admitted frame counts when a point of
the pinned model has its segment id. A point whose segment no longer exists (K-24) is not
counted.

**Not a Phase A deviation:** choices inside Algorithm 2's payload and storage.

## D-35 · OMNI-705 is proved on one video; the archive is not backfilled · 2026-10-28

**Ahmad's decision.** The ticket's goal is durability: every admitted frame reaches the
encoder and ends with exactly one point, even through a kill. That is shown on one VIRAT
video (3226, 44 frames; `results.md`, OMNI-705), not by encoding everything stored.

**Revises** OMNI-705's backfill line ("queue every admitted segment ... the 60 hand-check
clips, the 9 VIRAT videos") and its acceptance ("after the backfill, `frames_embedded =
frames_total` for every video"). The stack holds 34,769 admitted frames, about 87 h on this
CPU (K-25); the ticket's 2.5 h counted VIRAT only. The 60 hand-check clips (CCD and
UCF-Crime) are not searched in this sprint, and SM-1 is measured on VIRAT only (OMNI-713, on
Colab). The other VIRAT videos are queued when search needs them
(`scripts/backfill_embeddings.py queue --only virat`, about 2.5 h); the rest when something
needs it.

## D-36 · Who may search: operators, analysts and admins · 2026-10-28

**Why:** OMNI-707's ticket says *"Operator and admin"*. Phase A says *"Users (operators and
analysts) upload video (Upload Video), search it in plain language"* (§3.4, use cases), and
the analyst is the role that works with stored footage (`/windows` is analyst and admin,
OMNI-609). Phase A is the spec, so `GET /search` takes all three roles; a request without a
valid token is refused as on every route (NFR-7, tested).

**Not a Phase A deviation:** it follows Phase A where the ticket did not.

## D-37 · TC-4 runs on the VIRAT evaluation archive only, not 100,000 embeddings · 2026-10-29

**Deviation. Ahmad's decision.** Phase A's TC-4 pre-loads both collections with at least
100,000 embeddings. TC-4 runs instead on every admitted frame of the 275 VIRAT evaluation
videos (OMNI-708), whatever count Algorithm 1 gives; no CCD or UCF-Crime distractors.

**Why:** every vector costs a GPU encode of both streams, about 0.4 s a frame on Colab's L4
(SigLIP 2 about 110 ms, InternVideo2 about 300 ms; `results.md`, OMNI-706), so 100,000 is
about 11 GPU hours. The gate keeps about 1.3 frames a second of VIRAT video (1,039 from 13.5
min, OMNI-702), so the evaluation set is estimated at about 30,000 frames (an estimate from
9 videos; OMNI-708 records the real count). The other ~70,000 would be distractors with no
correct answers, most of the GPU time, and add nothing to SM-1.

**What stays:** TC-4's pass rule (fused recall@5 at least 85%, every query under 3 s) and
its queries (the SM-1 set). Every vector is real and every query has ground truth.

**What is lost:** search speed is shown at the VIRAT archive's size, not at 100,000; TC-4's
row in `results.md` states the size it ran at and that 100,000 was not verified.

## D-38 · Algorithm 3's modality classifier · 2026-10-30

**Why:** B.3 line 1 is `(w_f, w_c) <- C(q)`, softmax weights; §3.5.3 calls C *"a small classifier"*
and says no more. The ticket numbered this D-34, which OMNI-705 had already taken.

**What C is:** logistic regression on the query's SigLIP 2 text vector (1152-D), scikit-learn's
defaults, nothing searched for. A two-class logistic regression is a softmax over the logits
`(z, 0)`, so `w_f` is the probability of *scene* and `w_c = 1 - w_f` of *action*. Trained on
`datasets/eval/modality_train.csv` (100 queries, none in the SM-1 set) by
`scripts/train_modality_classifier.py`; 98.0% in 5-fold cross-validation (`results.md`).

**Where it runs:** the coefficients are `omnisight_common/modality_classifier.json` (25 KB),
versioned in the repo with the text encoder's pin and the training file's SHA-256. Computing the
weights is one dot product, so `fusion.py` needs no scikit-learn or PyTorch, and query and Colab
run the same code. scikit-learn is only in the dev group, for training. Only `ai_workers` loads
an encoder, as before: C reads the vector ai_workers gave. A file of another text encoder is
refused, a 503 in the product.

**Equal scores:** B.3 line 9 does not order them. They come out by segment id, so the same query
always gives the same answer. Not a step of the ranking: it only decides what B.3 leaves open.

**Not a Phase A deviation:** Phase A names a classifier and its output, not its kind. Fusion
follows B.3 line by line, with `K` both the size of each list and of the result.

## D-39 · **Deviation:** search lives inside the player and the camera viewer · 2026-10-31

**Ahmad's decision,** during OMNI-712. No Search page and no Search entry in the nav. A user
searches one piece of footage where they are watching it:

- **An uploaded video:** a search box under the player, on that video only. A result moves the
  player to that second
- **A camera:** a Search view in the enlarged live viewer, on that camera's stored frames, any
  day through a date range. A result opens that frame

**Departs from:** the product document's Search screen (Phase A Appendix, *"Users find moments by
typing a plain-language query; results are ranked clips with their camera, timestamp, and match
score"*), and OMNI-712's camera filter and nav lines. FR-4 (*"search for the stored video"*) and
FR-9 (*"search for videos"*) are now met per video or per camera; **no screen searches across the
archive.**

**Kept:** `GET /search` without a scope still searches everything, so SM-1 (OMNI-713, on Colab),
NFR-2 (OMNI-714) and TC-4 (OMNI-715) are measured as Phase A writes them. `video_id` is one more
filter inside both vector searches, on the payload index from OMNI-703.

**What it cannot do on this laptop (not hidden on the screen, which shows *searchable so far: N
of M frames by scene, C by action*):**

- New footage gets scene vectors only (D-32) at about 9 s a frame (K-25), so a new upload fills
  in over minutes and a running camera falls behind; Action finds nothing there
- A camera stores admitted frames, never a recording: nothing in ingestion creates a camera
  video. So a camera hit opens a still frame, not playback at that second (K-29)
- Stored footage not encoded (D-35, K-27) shows 0 scene vectors until it is

**Upload now starts extraction.** The Video Archive's upload never called `POST
/videos/{id}/extract`, so an upload had no frames, no vectors and nothing to search. The screen
now calls it right after a successful upload; the API's own upload route is unchanged.

**Open:** OMNI-716's comparison view and OMNI-717's demo were written *"from the search screen"*.
The comparison belongs in the video player, on one video.

## D-40 · **Deviation:** fixed weights per kind of query in fused search · 2026-10-31

**Ahmad's decision,** after SM-1 failed (OMNI-713, K-30): improve the results with the two pinned models,
85% not required; no model changes. **Departs from** Appendix B.3 line 1, *`(w_f, w_c) <- C(q)`*: C still
says what the query describes, but the weights are `tuned_weights`: `w_f` 0.5 for a scene, 0.6 for an action.

**Why:** with C's own weights every action query went to the clip list, the weaker one, and fused fell to
32.0% on actions against frame only's 60.0%.

**How it was chosen:** `datasets/eval/sm1_dev_queries.csv`, 50 new queries, written and fixed before any
search, none in the SM-1 set or C's training set. `scripts/tune_fusion.py`, 205 settings: list depth 5, 20,
50, 100, 200 and `w_f` per kind, on the same archive and labels. Best overall recall, then actions, then
the shallower list, then the weights nearest 0.5. The numbers are in `results.md`; they flatter the choice,
as any choice among 205 on 50 queries does, so the result is the run on SM-1's queries. SM-1's queries
were not read, but the idea came from studying their first result: stated, not hidden.

**What it does, plainly:** above 0.516 a list takes the whole top 5 when the lists share nothing, so on action
queries the search is frame only in all but the order, and the clip list adds nothing there. No setting
of the 205 beat frame only on action queries, so **SM-1's lift on actions stays unmet.** The clip list does
help on scene queries, in the even blend.

**Also tried and not taken:** longer candidate lists, the expected fix: each depth above 5 scored lower at
its best. `K` stays 5 (D-38) and `k0` stays B.3's 60.

**The 2 s margin:** a hit within 2 s of an event is reported beside the strict number, never instead of it.
`fused_classifier` stays in the result, so B.3 as written is still shown beside the product's search.

**Result on SM-1's queries:** 76.0% (B.3 as written 60.0%, frame only 74.0%); actions 60.0%, no lift; scenes
92.0%. SM-1 still fails on both parts; the target is not revised here (`results.md`, K-30).

## D-41 · SM-1 and TC-4 are reported as measured, not as pass or fail against Phase A's 85% · 2026-11-04

**Ahmad's decision,** after checking what is published for the two models (2026-11-04).

**Why:** Phase A set SM-1's 85% (and TC-4's) and the "lift on action queries" without published
evidence for this task. What is published:

- SigLIP 2 So400m/14 at 384, zero-shot recall@1: COCO text to image 55.8, Flickr30k 85.7
  (Tschannen et al., 2025, Table 1)
- InternVideo2 Stage 2, zero-shot MSR-VTT text to video recall@1: 1B 51.9, 6B 55.9 (Wang et al.,
  2024, Table 9). `InternVideo2_CLIP_S` (D-33) has no published retrieval number
- Nothing published on text search over VIRAT or other surveillance footage; the UCA paper
  (Yuan et al., CVPR 2024) finds surveillance footage much harder than ordinary video datasets
- Single-frame models match multi-frame ones on popular video–text benchmarks (Lei et al.,
  2022, "static appearance bias"), and most models are near chance at telling forward from
  reversed video (*Which Way Does Time Flow?*, 2025). No lift on actions agrees with this

These are recall@1 with one right answer; ours is recall@5 with any matching frame, so they are
not compared number to number. They show that no published result supports 85% here.

**What changes:** SM-1's and TC-4's status is **Measured**, reported against chance (25.1%) and
the frame-only baseline. The numbers do not change: SM-1 76.0% fused (60.0% with B.3 as written,
74.0% frame only), actions 60.0% against 60.0%; TC-4 74% on 35,704 frames (D-37). Phase A's 85%
stays written beside them as the target that was not met. K-30 stays open as a finding.

**Not done:** no new target chosen from our own result.

## D-42 · **Addition (not Phase A):** labelled boxes on search results from YOLO-World · 2026-11-05

**What:** an extra on top of FR-4, not a Phase A requirement. Search says which frame matches; an
open-vocabulary detector says where in it, from the same words. Each result thumbnail, and the player
paused at a picked result's second (or the live viewer's stored frame), shows the box and its label.

**The model, pinned:** YOLO-World `yolov8s-worldv2.pt`, SHA-256
**`9b2c17ab6124a913e9b3a5c170617920d91b0f01111a8479da69f00e2cf27792`** (25.9 MB, the ultralytics
assets release v8.3.0), run by `ultralytics==8.4.202`. Downloaded to `models/pretrained/yolo-world` on
the first start if missing, like D-30; a file with another hash is never used. Its prompts are encoded
by OpenAI CLIP ViT-B/32 (338 MB, same folder; the `clip` package checks the file's SHA-256 itself).
**Licence:** ultralytics and the weights are AGPL-3.0, fine for a college project that is not
distributed as a product; recorded here.

**How it runs (`services/ai_workers/app/detector.py`):** only `ai_workers` loads it. `POST /detect`
reads the stored full-frame JPEG (`frame_path`), keeps boxes with score at least `detect_min_score`
(0.25, YOLO-World's default), at most `detect_max_boxes` (3) a frame, in fractions of the frame's width
and height. If the detector cannot load, the encoders and search carry on and `/detect` answers 503.
`query`'s `GET /search/boxes` turns that, or any failure, into empty lists: boxes never cause an error,
and `GET /search` itself is unchanged (NFR-2).

**The prompts (`services/common/omnisight_common/box_prompts.py`):** the query as typed, then the
prompt for each object word it contains, from a fixed list (person, man, woman, people → *person*;
car, vehicle, truck, van → *car*; bike, bicycle → *bicycle*; bag; box; object). Whole words only,
no plurals. A constant, not tuned.

**Two choices beyond the ticket, so the acceptance holds:**

- **Overlapping boxes are merged across prompts** (ultralytics' `agnostic_nms`). By default it merges
  only boxes of the same prompt, so one car got a box for *a blue car* and another for *car*
- **The label is the object word** when the box was found by the whole query: *car*, not *a blue car*.
  A query with no object word labels its boxes with itself

**Packaging:** ultralytics would `pip install` CLIP from GitHub at run time; it is a dependency instead,
pinned to commit `7ffa84b` of ultralytics' CLIP fork (an archive URL, so the image needs no git).
ultralytics also asks for the full `opencv-python`, which needs libGL the slim image does not have; a uv
override leaves it out and the headless build (already ingestion's) provides `cv2`. Usage events to
Ultralytics are turned off (`sync: False`).

**Not done:** a box that follows the object while the video plays (tracking).
## D-43 · The Search page comes back, beside the search in the player and the viewer · 2026-11-06

**Ahmad's decision.** Revises D-39. A **Search** page in the menu, for operators, analysts and
admins (D-36), searches every footage the user may see at once: uploaded videos, dataset clips and
camera frames. It is Phase A's own Search screen (Appendix: *"results are ranked clips with their
camera, timestamp, and match score"*).

**Why:** the point of the system is that the user does not know *where* or *when* something
happened. With search only inside one video or one camera (D-39), no screen searched the archive,
so FR-4 was Partial.

**Kept:** the search panel under the video player and in the live viewer stays as it is (D-39),
on that footage only. Fusion stays D-40's. `GET /search` without a scope already searched
everything (D-39, "Kept"); the page uses it.

**Added for the page:** a `source` filter (`camera`, `upload`, `dataset`) inside both Qdrant
searches, on a new `dataset` payload field (the dataset's name, or empty for an upload that is
not a dataset clip), since dataset clips are stored as uploads and Qdrant could not tell them
apart.

**Closes D-39's "Open" note:** Compare (OMNI-716) is no longer only in the player, on one video;
it works from the Search page too, over everything.

## D-44 · **Deviation:** the Search page shows at most 2 moments of one video or camera · 2026-11-06

**Ahmad's request,** after trying the Search page: *a person holding an umbrella* filled all 16 results with one VIRAT
video (`VIRAT_S_010005_01`), and only one other video reached the top 50 (at rank 39). One video's frames a second
apart look alike, so they all score alike; the page should show the best moments from different footage.

**Departs from:** Appendix B.3, which ranks the top K frames overall, and Phase A's *"results are ranked clips"* only in
that the ranking now keeps at most 2 of each video or camera on the Search page.

**How:** `GET /search?per_footage=N`. Each vector search is grouped inside Qdrant (`query_points_groups` on the new
payload key `footage`, `video:{id}` or `camera:{id}`): the `k` best videos or cameras, each with up to N of its best hits.
`fused` merges the two grouped lists by B.3's rule (lines 4-9 unchanged) and keeps at most N of each footage, then the
first `k`. The page asks for N = 2 and k = 16. `footage` is computed on `FramePayload`, so every write path stores it;
`scripts/backfill_search_payload.py` set it on the 1,110 frame and 1,039 clip points already stored.

**Kept:** without `per_footage`, search is B.3 exactly as before. The player's and the live viewer's search (one footage
anyway), SM-1, TC-4 and NFR-2 do not use it.

**Result:** the umbrella query, k 16: 8 different sources in Scene (2 each), 9 in Combined. The search step costs about
50-80 ms more (frame median 65 ms against 16 ms; fused 148 ms against 72 ms, 20 cached repeats each), far inside 3 s.
In Combined the umbrella video is fourth, not first: the clip list's grouping ranks other footage above it, and B.3's
weights decide (D-40).

**Not done:** the 62 of 74 videos and cameras with no vectors at all (dataset clips never encoded on this laptop, D-32)
still cannot appear; grouping does not change that.

## D-45 · The upload limit is raised from 500 MB to 2,048 MB · 2026-11-08

**Ahmad's decision,** before the demo set (`docs/tickets/extra-demo-set.md`): long footage (UCF-Crime's long videos,
SoccerNet at 720p) is what the demo set exists to show, and 500 MB would refuse some of it.

**Reverses** D-25's "reverted the same day" and the D-26 amendment's "the limits are not raised for demo footage".
Those said the limit stays at 500 MB until there is a reason that still holds; the demo set is that reason. Not a
Phase A change: the limit is a setting of OMNI-205, not a requirement.

**How:** `settings.max_upload_size_mb` 2,048 (`services/query/app/settings.py`) and nginx's `client_max_body_size
2048m` (`infra/nginx/default.conf`), kept equal as the nginx comment asks. Every upload gets the new limit, not only
dataset clips: one path for all footage (D-25).

**Kept:** the 900 s extraction timeout. A file under 2,048 MB can still fail extraction if it is long (VIRAT scenes
`0000` and `0001` were also past 900 s, D-26); the demo set chooses videos that fit, or cuts them.

**Not changed:** the VIRAT demo sample (`datasets/demo/virat_sample.csv`) was drawn under the 500 MB rule and stays as
committed; `omnisight_common.datasets.demo.MAX_BYTES` keeps 500 MB, so a re-run gives the same 9 videos.

## D-47 · A video is known by its fingerprint, the SHA-256 of its file · 2026-11-20

**Addition (not Phase A).** OMNI-X05 makes a video's vectors on Colab and adds them to the system later. The two
sides need a name for "the same video" that a rename does not change and that proves the system's copy is the file
Colab encoded: the SHA-256 of the file's bytes. Stored on `videos.fingerprint` (hashed while the upload streams to
disk); it names the folder on Drive (`omnisight/ready/{fingerprint}/`).

**How the vectors get in:** `scripts/add_from_drive.py`, run on the host, copies a ready folder into `query` and adds
it, as the VIRAT imports do. Not a mount: Docker Desktop does not see Google Drive for desktop's `G:` drive (a mount
of it comes up empty). Not a button yet (Ahmad, 2026-11-20).

**Kept:** the vectors are only used if made with the pinned models (D-30, D-33) and ingestion's extraction settings,
and only if every admitted frame matches; otherwise nothing is imported and the frames go to the CPU encoder (D-32).

## D-49 · UCA-timed windows end 8 s before the UCA time · 2026-11-23

**Why:** K-20. In the hand check (OMNI-609), 5 of 15 UCA-timed windows were wrong against 2 of 15 official ones,
mostly because they *contain* the event: UCA's sentence often describes the act once it is under way. A forecaster
trained on them would partly learn to recognise events instead of foreseeing them.

**Which fix:** K-20 listed three. *Train on official-timed windows only* is not possible: all 140 official-timed
windows are held-out (they are the official test videos), and every train and validation positive (540 per length)
is UCA-timed. *Check every UCA window by eye* is too slow. So: **move every UCA-timed window's end 8 s earlier,
keeping its length L**: `[t_UCA - 8 - L, t_UCA - 8)`, flagged `uca_margin` in `datasets/windows/ucf_crime.csv`.
The event time stays the UCA time, `window_end_s + 8` (OMNI-903 needs it for `τ`).

**Why 8 s,** from the annotations only, never from a model:

| Evidence | 0 s (before) | 3 s | 5 s | 8 s |
|---|---|---|---|---|
| Hand check, UCA "ends too late" Wrongs cleared (late by 2.8, 8.9, 40.6 s) | 0 of 3 | 1 | 1 | **2** |
| 110 test videos with both times (OMNI-603): UCA more than 1.5 s after the official start, past the margin | 18 (16%) | 14 | 11 | **8 (7%)** |
| Train + validation UCA windows kept (per length) | 540 | 437 | 402 | **358** |

8 s is the smallest whole-second margin that clears every late UCA Wrong in the hand check except Stealing043 (40.6 s
late, a mislabel no margin fixes), and it halves the share of UCA times inside the event on the test videos. The
cost: 182 UCA events start less than 8 s into their video, so they have no footage before the margin and get no
window (new skip reason). These were the shortest lead-ups. Official-timed and CCD windows are unchanged.

**What the UCF-Crime head learns from this:** on train and validation it never sees the last 8 s before a UCA time
(`τ ≥ 8 s` for UCA samples); on the held-out windows (official times) `τ` goes down to 0. SM-2 reads held-out
windows as they are.

**Rebuilt once, not silently:** `build_event_windows.py --replace` (D-24's "fixed once" kept for every other
rebuild). It writes the CSVs only: `event_windows` keeps the OMNI-607 windows and OMNI-609's verdicts on them
(UCF-Crime is no longer loaded in the product, so the check screen does not use them). The hand-check sample keeps
drawing from the OMNI-607 pool (`hand_check.windowed_clips`), so it still redraws byte for byte.

**The re-check criterion, written before any clip is watched:** a fresh sample of 15 UCA-timed 30 s windows (seed
901, round-robin over the classes, none from OMNI-609's sample), `datasets/hand_check/uca_recheck.csv`, watched from
the Drive copy. For each clip the checker writes the second where the act visibly begins, by D-27's per-class rules
(`none` if never seen, `?` if unclear). A window is **clean** when the act begins no earlier than 1.5 s (D-27's
tolerance) before the window's end. D-27's "ends too early" no longer applies: the window ends 8 s early on purpose.
Also reported, to compare with OMNI-609's 10 of 15: whether the UCA time itself is within 1.5 s of the act.
`scripts/uca_recheck.py report` computes both.

## D-50 · The clip encoder stays InternVideo2: Cosmos-Embed1 tested and not adopted · 2026-11-23

**Why it was tested:** InternVideo2 gives no lift on action queries (K-30), and OMNI-902 is about to train the PFM on
clip vectors, after which changing the encoder means encoding every training window again.

**The rule, written before the run** (`docs/tickets/extra-cosmos-experiment.md`): switch if, with the better of two
spacings (A: 8 frames over 1 s, Algorithm 2's window; B: over 4 s, as Cosmos was trained), fused recall@5 on the 25
action queries is above frame only's **and** fused overall is at least 76.0%. Weights re-chosen for Cosmos on the
tuning queries only.

**Result (results.md, OMNI-X14):** A was the better spacing. Fused 74.0% overall, 60.0% on actions, frame only 60.0%:
**neither condition met. Keep InternVideo2.** OMNI-X15 (the switch) is not done; OMNI-902 trains on InternVideo2's
clip vectors; Algorithm 2's 1 s window stays.

**What is worth keeping from it:**
- Cosmos's clip stream alone is better than InternVideo2's (54% against 46% overall, 44% against 32% on actions) and
  finds four action queries frame search misses, two of them closing a trunk. The fusion (D-40: depth 5, frame ranks
  weighted 0.6) throws them away. A better fusion, chosen on new queries, is where an action lift could come from
- It is not slower: 177 ms per clip in BF16 against InternVideo2's 186 ms in float32, the same 64 clips on an A100
- B (4 s) is worse than A on VIRAT's short events

**How Cosmos had to run:** its code needs transformers 4.51.3 and fails on the repo's 5.20.1 (a removed helper, then
transformers 5's weight setup). Patching transformers was dropped; Cosmos ran in a process of its own, with 4.51.3
installed beside the notebook's. A switch would have needed the same in `ai_workers`.

## D-51 · The alerts inbox: severity, unread, one review, who may review · 2026-11-23

**Why:** OMNI-907 builds the plan's `alerts` table and API. The plan names the columns and routes but leaves four
things open; they are fixed here, before the rule detector (OMNI-908) and the page (OMNI-909) rely on them.
D-50 is OMNI-X14's (the Cosmos experiment, not decided yet).

- **Severity is `low`, `medium` or `high`.** Phase A attaches "an estimated severity" (§3.5.5, from the VLM in
  slice 12) without a scale. Three levels are enough to sort and filter an inbox; OMNI-911 sets them from the
  confidence and the event type by a short fixed table
- **"Unread" means not reviewed yet** (`status = new`). The plan's `GET /alerts/unread_count` has no per-user
  read state, and adding one is not asked for. The sidebar badge is the inbox's open work, the same for every user
- **A review is final.** Confirm or dismiss only a `new` alert; a second decision is refused (409), so the
  stored reviewer and time are always the one decision made. The row is locked while it is decided, so two
  reviewers at once cannot both win. Assigning works only on a `new` alert, and only to an active operator or
  analyst (422 otherwise); assigning again replaces the assignee
- **Who may do what** (NFR-7): reading the inbox and the count is open to every role that has the Alerts screen in
  `/nav` (operator, analyst, admin); confirming, dismissing and assigning only to operators and analysts, as the
  ticket says. Admin gets 403 on those: administration is not review

**Beyond the plan's columns:** `video_id` and `assigned_to` (the ticket's), and exactly one of `camera_id` or
`video_id` (a check in the table). A deleted video takes its alerts with it; a camera with alerts is disabled,
not deleted, as with segments; `segment_id` is set to NULL if its frame is pruned, so the decision stays.
"Soonest expected" sorts by the moment the event is expected, `raised_at + expected_in_s`, not by the bare
`expected_in_s`, which is only true at the moment the alert was raised.

## D-52 · The rule detector: what it reads, what a run is, one alert per run · 2026-11-23

**Why:** OMNI-908, slice 9's stand-in for the model: the plan's two "deliberately simple" rules, sustained motion
in a zone and activity outside configured hours, raising alerts into D-51's inbox.

**What Algorithm 1 now records (an addition, not a change):** lines 4-5 compute the mean of each of the G x G cells
and count those above τ; the count was kept (`motion_score`), the cells were not. The gate now also returns which
cells moved, `motion_cells` (a bitmask, bit r*G + c, row 0 at the top, a signed BIGINT) and `motion_grid` (G), carried
through the queue to `segments`. No line of the pseudocode changes and no decision depends on it: the score, the
admission and the clip window are what they were (the gate's tests pass unchanged). Above 64 cells no mask is kept.

**What a frame counts as:** only frames from a camera (no video), and only those the gate admitted **for motion**; a
heartbeat is not motion. "In the zone": at least one moved cell whose centre lies inside the camera's rectangle.

**A run, and one alert per run:** the frames that count, in time order, with no pause between neighbours longer than
the rule's own pause.
- **Sustained motion in zone:** pause 2 s ("in a row"); fires at the frame where the run reaches N seconds
- **Activity outside hours:** pause **60 s**. The first version used 2 s for both and raised 11 alerts in 40 s on the
  simulator's `cam08`, whose motion comes in 1-1.5 s bursts 7-15 s apart: one person moving about is one stretch of
  activity, not one alert per burst. Fires at the run's first frame
- A run already has its alert when an alert of the same rule on the same camera points at a frame inside the run.
  The detector keeps no state between looks: it reads the last 2 minutes and follows a run that reaches the window's
  start back to its real start, so neither a restart nor a long run raises a second alert

**Severity (D-51's levels), a fixed table:** sustained motion `medium`, activity outside hours `high` (activity when
nobody should be there).

**Settings, on the camera** (`PATCH /cameras/{id}`, admin, as every camera setting): the zone (fractions of the frame,
the whole frame by default), N (`sustained_motion_s`, 10 s by default) and the watched hours (none by default, which
turns that rule off; a start after the end spans midnight). Local time is `RULES_TIMEZONE`, Asia/Jerusalem. No zone
drawing on screen in this sprint (the ticket). In `pfm`: look every 2 s, read back 2 minutes, the two pauses.

**Where it runs:** `services/pfm`, its package named `pfm` (not `app`, so its tests share one run with the other
services'), no host port. It writes `alerts` rows with raw SQL against the tables `query`'s migrations own.

## D-54 · The PFM's clip vectors on a fixed time grid · 2026-11-24

**Why a grid, not the gate's frames:** Algorithm 4 reads a sequence of clip vectors ending at `t`. The gate keeps
frames at uneven times (motion, heartbeats), so a sequence of kept frames would mean a different time span each
time, and how much of it is motion would leak into the input. On a fixed grid every sample covers the same time
at the same spacing, in training and when served (OMNI-910 reads the same grid).

**The steps:** CCD every **0.5 s** (Δ, the gate's own interval): its footage before an accident is 3.0-4.9 s (D-23),
so 0.5 s gives 6-10 vectors per sample. UCF-Crime every **1 s** (OMNI-902's ticket): its windows are 30 and 60 s, so
30-60 vectors, and half the encoding of 0.5 s.

**Anchored at each window's last frame,** the last frame before the window's end (on a positive, before the event
starts), then back by the step: the latest sample is as close to the event as the footage allows (CCD: `τ` 0.1 s),
and the grid never reads a frame of the event itself. Back to the video's start on CCD (the PFM reads all the footage
before `t`); on UCF-Crime to the window's start minus its length.

**The clip at a grid point** is Algorithm 2's: 8 evenly spaced frames from the 1 s before `t`, through ai_workers'
own `window_span` and `uniform_indices`, cut at 0 s at a video's start (a short span pads with its last frame).

`scripts/encode_pfm_windows.py`; CCD: 39,233 clips per encoder.

## D-55 · A PFM sample's sequence starts at its window's start · 2026-11-25

**Why:** OMNI-903's ticket gives CCD's samples "all the footage before `t`". Every CCD crash window starts at 0 s
(the clip's first frame), but a normal window starts anywhere in `[0, 5 - L]` (D-24). With the whole footage, a
normal sample has on average more vectors than a crash sample at the same point of its window: one vector is a
crash in 12.8% of crash samples and 3.1% of normal ones, ten vectors 1.5% against 6.3%. The model could tell the
class from the length (the mask) and not from what it sees.

**Decision:** a sample's sequence is the grid vectors from its window's start to `t`. On a crash window that is
still all the footage before `t` (its window starts at 0 s); on a normal one it stops at the window's start. D-24
drew the normal windows' lengths from the crash windows' of the same split, so the lengths now match: every share
within 0.2 points (`results.md`, OMNI-903). UCF-Crime the same: the 30 s and 60 s windows TC-5 asks for, from
their start. So UCF-Crime's grid needs no footage before its windows: it is encoded with no
context (`context_s = 0`), not D-54's "the window's start minus its length".

**Not changed:** the grid (D-54) and the vectors already encoded: a window's grid points are a subset of its
video's grid, so no re-encoding.

`scripts/pfm_samples.py`; `datasets/samples/ccd.csv`.

## D-56 · The PFM's choices Phase A leaves open · 2026-11-25

Algorithm 4 (Appendix B.4) fixes the shape: a shared Transformer backbone, a head per domain giving `p` and `Δt`,
`κ = 1 - H(p) / log|C_d|`, and `L = Σ_d λ_d [CE + α · MSE(Δt, τ)]`. It does not give sizes or how `h` is taken.
Chosen once, before any result, not tuned (`scripts/pfm_model.py`, `Config`, saved with every checkpoint):

- **`h` is a learned summary token's output,** put in front of the window; the padding is masked out
- **Positions count back from `t`** (0 = the newest vector): the sequences end at `t` and have different lengths,
  so "the vector 2 s before now" gets the same position in every sample
- **Size:** 2 pre-norm layers, width 128, 4 heads, feed-forward 256, dropout 0.1. Small, because the data is:
  CCD's train split is 24,533 samples of at most 10 vectors
- **`Δt` through softplus** (a time ahead is never negative); the MSE on positive samples only, in seconds;
  **`α = 1`, every `λ_d = 1`**
- **Training:** AdamW, learning rate 3e-4, weight decay 0.01, batches of 256, gradient norm clipped at 1, 30 epochs.
  Each step draws one batch per domain and sums their losses (B.4's `Σ_d`); with CCD alone, one batch
- **X16 measures the last epoch,** no early stopping: choosing an epoch on validation and then reporting validation
  would favour whichever encoder's curve is noisier
- **X16's warning threshold:** the lowest `θ` at which at most 10% of validation's normal windows warn
  (OMNI-905's example rule), the same rule for both encoders

## D-53 · The PFM reads InternVideo2 clip vectors · 2026-11-25

**Why the question:** X14 (D-50) kept InternVideo2 for search, but Cosmos-Embed1's clip vectors alone were better on
action queries, and the PFM reads clip vectors alone. OMNI-X16 let the forecasting task decide, with a rule written
before training: Cosmos only if its mean validation AUC beats InternVideo2's by more than the larger seed spread and
its lead time is not lower; a tie keeps InternVideo2, which the product already runs.

**Result** (`results.md`, OMNI-X16; CCD validation, 3 seeds each, the same samples and config): AUC InternVideo2
1.0000 (spread 0.0000), Cosmos 0.9998 (spread 0.0003); lead time 3.49 s for both; top-1 0.9992 against 0.9955.
Cosmos is not ahead. **InternVideo2 stays.**

**What follows:** OMNI-902 encodes UCF-Crime with InternVideo2 only; OMNI-910 and OMNI-911 read the clip vectors
search already stores; the Colab upload path and a later GPU machine need no third vector set and no second
transformers process. The rest of the sprint is unchanged.

**Limit:** CCD did not separate the encoders: both are at its ceiling, and K-35 says why (the clip's look gives the
class). So this says Cosmos is not needed for CCD, not that InternVideo2 forecasts better. UCF-Crime, where both
classes are the same kind of footage, was not used: the ticket decided before UCF-Crime is encoded, to encode it once.

## D-57 · How the PFM is presented, and its future work · 2026-11-25

A discussion between Ahmad and Claude, after X16 (D-53, K-35), about what the forecaster is for. Agreed as the
direction; nothing in the sprint changes because of it. The details are settled in the tickets named below.

**What it is in the product.** An operator watches many cameras. Every second the PFM reads a camera's last 30-60 s
and gives the likely event, how soon, and how sure (for example *Shoplifting 64%, in about 8 s*). Above the
threshold, an alert reaches the Alerts page (slice 9's inbox); the operator watches the clip and confirms or
dismisses it. **Its honest use is attention: which screen to look at now, a few seconds early.** It is a reference
for the operator, not a guarantee and not a life saver.

**How it is presented (poster, report, demo).** Not "we built a model that predicts the future", but "we built a
working system that can raise early alerts, measured honestly, and a base for further research".

- **Where it is believable:** events with a visible lead-up: a fight (arguing, pushing before the first punch), a
  road accident (a car too fast or drifting), robbery or burglary (loitering at a door or till, a masked person
  coming in), shoplifting (looking around, heading to the exit)
- **Where it is doubtful, said openly:** many UCF-Crime clips show nothing unusual before the event (the street
  before an explosion is quiet); the scene can give away the class (a shop camera means Shoplifting), a softer form
  of K-35, which is risk by place, not forecasting; 13 classes with 19-68 videos each is small, so "something is
  coming" should work better than "which crime"

**What makes it convincing.**
1. **A timeline:** one held-out UCF-Crime video, the model's top probability second by second, the event's start
   marked. It rises before the line, or it does not. One picture explains the idea better than any number
   (OMNI-906 for the poster's figure, OMNI-912 for the live demo)
2. **Two levels of claim,** both reported: "something abnormal is coming" (event against Normal: ROC-AUC, lead time)
   and "which crime" (top-3, SM-2) (OMNI-906)
3. **3-4 demo examples where the lead-up is visible** (a fight, a road accident), chosen from held-out results, and
   said plainly that it fails on the quiet ones (OMNI-913)

**Future work** (for the report's future-work section, OMNI-913):
- **One specific big event or site** (a stadium, a festival, one large event a year): Phase A's cross-domain
  transfer protocol (§3.5.4.3) already does it: keep the shared backbone, train a fresh head on a small slice of the
  new site's footage
- **Reinforcement learning from the operators:** every confirm or dismiss on the Alerts page is a reward. A policy
  could learn when to alert and when to stay quiet per camera, or which alerts to show first, instead of a fixed
  threshold. The inbox already collects that feedback

## D-58 · A negative window ends at the video's last decoded frame · 2026-11-25

**What happened:** OMNI-902's first UCF-Crime run encoded 1,413 of 1,448 videos; 35 failed with "the video ends
before frames [...]". All are normal videos whose negative window reaches the end of the file. D-24 cut those windows
from the container's `duration`, but the video stream ends earlier (by 1 to 20 frames, under 0.7 s; most likely an
audio track or edit list longer than the picture). For all 35, the decoded count equals ffprobe's `nb_frames`.

**What was done:** the measured counts are committed in `datasets/windows/ucf_crime_decoded_frames.csv` (35 rows,
from the run's errors). The window builder still draws each negative window's position from the duration, as before,
then caps its end at the end of the last decoded frame (floored to the millisecond) and flags it `shortened`. So the
seeded draws are unchanged and only those videos' windows move: 54 of 2,896 rows in `datasets/windows/ucf_crime.csv`
(SHA-256 was `022524af...`, now `29de2d5c...`); CCD and the skipped lists are unchanged. UCF-Crime's grid is now
82,777 clips (was 82,909).

**Why not `nb_frames` for every video:** by `nb_frames`, 329 videos would end early, but 294 of them decoded past it
in the run; only the decoder's own count is trusted, and only where it was measured.

## D-59 · How the joint PFM is trained, chosen and recorded · 2026-11-26

Written before the training run (OMNI-905, `notebooks/pfm_train_joint_gpu.ipynb`).

- **One model for both domains:** D-56's backbone and a head per domain; each step one batch from each domain's
  train split, the losses summed (B.4, `λ_d = 1`). An epoch is UCF-Crime's 262 batches; CCD's 96 repeat within it.
  Both lengths (30 s and 60 s) train, and the 7,200 samples that are the same under both stay (OMNI-903)
- **Deviation from D-56, `α`:** each domain's `Δt` term is weighed by `α_d = 1 / var(τ)` of its train positives
  (`Config.alphas`). D-56 set `α = 1` on CCD, where `τ` is under 5 s (var 1.46). UCF-Crime's `τ` reaches 67 s
  (var 209): with `α = 1` its squared error starts near 856 against a class loss near 2.6, so the shared backbone
  would learn mostly timing. With `1 / var(τ)`, "always the mean `τ`" costs 1 in both domains, the order of the
  class loss. About 0.68 (CCD) and 0.0048 (UCF-Crime), computed in the notebook and saved in the config. Not tuned.
  X16 (CCD alone, `α = 1`) is unaffected
- **No class weights:** Normal is 77% of UCF-Crime's samples, but the choice below (ROC-AUC) and the thresholds do
  not depend on the classes' balance; D-56's plain cross-entropy stays
- **The choice, on validation only:** 3 seeds, 30 epochs each; after every epoch the ROC-AUC of "an event" against
  Normal on UCF-Crime's validation samples. The model is the best (seed, epoch) of the 90 (the earlier one on a tie).
  CCD is measured too but cannot choose: it is at its ceiling (K-35). Held-out is not touched (OMNI-906)
- **The thresholds `θ_d`:** on the chosen model, per domain, X16's rule: the lowest `θ` at which at most 10% of the
  domain's validation negative windows warn (a sample warns when its most likely class is an event and `max(p) ≥ θ`)
- **The `model_runs` record is a file, not a table:** training runs on Colab, which cannot reach the product's
  database. The chosen weights go to `MyDrive/omnisight/models/pfm/runs/{run_id}/model.pt` with `run.json` (run id,
  config, domains, epochs trained and chosen, seed, `θ_d`, the validation measures, commit, the samples' and the
  checkpoint's SHA-256); `models/pfm/model_runs.json` lists the runs and names the chosen one.
  `scripts/pfm_runs.py download` copies it to `models/trained/pfm/` (checked by SHA-256), where OMNI-910 reads
  `run.json` for `model_run_id` and `θ_d`

## D-60 · How the PFM is measured on held-out data · 2026-11-27

Written before the held-out run (OMNI-906, `notebooks/pfm_heldout_gpu.ipynb`, `scripts/pfm_heldout.py`).

- **The model and the thresholds are fixed:** OMNI-905's chosen run (`pfm-joint-v1-s1-e8`, read from
  `model_runs.json` and checked by SHA-256) and its `θ_d` from validation. Nothing is chosen or refit on held-out
- **A warning** is X16's: a sample's most likely class is an event and `max(p) ≥ θ_d`
- **SM-2, per positive window:** is the window's class in the top 3 at its **last** grid point, the moment with the
  most lead-up seen, just before the event. One answer per window, so a long window does not count more. The
  share over all positive samples is reported beside it. **CCD has one event class (Crash) besides Normal, so
  its top-3 is always met:** it is reported, with top-1 and the ROC-AUC of Crash against Normal beside it as the
  real measure
- **SM-3, on CCD's held-out crash clips:** the model runs along the clip (every 0.5 s grid point from the clip's
  start); the first warning's time to the accident is the clip's lead time. Mean over the clips that warn, the
  quartiles and a histogram, and how many clips never warn. Target **≥ 1.80 s** (D-23; Phase A's 15 s was revised
  with DoTA's replacement by CCD, D-2). The ceiling (a warning at the first grid point) is reported beside it
- **UCF-Crime's lead time:** the same, any event class; the first warning of the **true** class is reported beside
- **False alarms:** the share of held-out negative windows with any warning, per domain
- **TC-5, first half:** one row per window (CCD's clips, UCF-Crime's 30 s and 60 s windows separately): top-3
  at the last point, warned, lead time; `results/omni906_windows.csv` on Drive
- **The scene control (K-35, K-36):** the same model given, for every sample, only its window's first grid
  vector: the scene, none of the lead-up. Every measure above is reported for it too. Read: where the control
  matches the model, that number comes from recognising the scene, not from a lead-up, and the lead time is
  stated as such (D-57). The timeline (mean `p(event)` per bin of time to the event, model and control) is the
  figure for it
- **The failure analysis:** per class, the windows' top-3, warnings, lead time and `p(event)` at the first and
  last grid point

## D-61 · The scene removed from the PFM's input, and when it replaces v1 · 2026-11-27

Written before training (OMNI-914, `notebooks/pfm_train_minus_first_gpu.ipynb`).

**Why:** OMNI-906 measured that the joint PFM (`pfm-joint-v1-s1-e8`) answers from the place: given only its
window's first vector it scores the same on held-out (UCF-Crime AUC 0.921 against 0.918, lead 23.2 against 23.0 s),
and its `p(event)` does not rise as the event nears (K-35, K-36).

- **Deviation from Algorithm 4's input:** with `Config.input = "minus_first"` every vector of a window is replaced by
  itself minus the window's first vector, inside the model (`PFM.backbone_out`), so training, evaluation and serving
  all do it the same way. What the whole window shares (the camera, the place, the light) cancels; what changes
  stays. On UCF-Crime's vectors the differences are of the same order as the vectors (mean norm 0.28 against 1.0),
  so nothing is rescaled. The first position is always zero, and a one-vector window says nothing but its length.
  Checkpoints saved before this are `raw`
- **Everything else is D-59's:** both domains, the per-domain `α`, 3 seeds × 30 epochs, the epoch on UCF-Crime's
  validation ROC-AUC, `θ_d` by the 10% rule on validation. A new run id (`pfm-joint-v2-mf-s{seed}-e{epoch}`); v1 stays
  on Drive
- **The rise:** the mean `p(event)` of UCF-Crime's positive samples in the last 10 s before the event, minus that of
  those 20-30 s before it. A forecaster's is positive; a scene recogniser's is about 0 (v1's on held-out: about -0.04)
- **Which model the product serves (OMNI-910), on validation only:** v2 becomes the chosen run if its UCF-Crime
  validation AUC is at least **0.70** (it must still tell an event from normal) **and** its rise is at least **+0.05**
  (it must get more sure as the event nears). Otherwise v1 stays chosen, and v2 is reported. Held-out chooses nothing
- **Measured on held-out** with `notebooks/pfm_heldout_gpu.ipynb` (D-60's measures, now with the rise). The
  first-vector control is empty on a `minus_first` model by construction (the first vector minus itself), so its
  evidence is the timeline and the rise, beside v1's
- **Not done here:** other ways to remove the scene (differences between consecutive vectors, normalising per
  camera); same-camera normal footage (OMNI-915)
- **Amended during the run, 2026-11-27: up to 120 epochs with early stopping (patience 15), not 30.** Seed 0's
  validation AUC was still rising at epoch 30 (0.6196 at epoch 1, 0.6998 at 22, 0.7105 at 30, its best). A seed now
  stops once 15 epochs in a row have not beaten its best validation score; the best epoch is kept as before. Chosen
  once, instead of adding epochs after each look. `train()` lets a run grow its `epochs` (nothing else may change),
  so the checkpoints already made (seed 0 at 30, seed 1 at 12) continue and make the same epochs as a straight run.
  Seen on validation only, as D-59 allows. **Said plainly:** 0.71 is just above the rule's 0.70, which was set
  before; the rule's thresholds stay as written, and each seed's score at epoch 30 is reported beside its best
- **Amended again, 2026-11-27: patience 30, from scratch.** With patience 15 seed 2 stopped at epoch 18 (its best
  at epoch 3, 0.643), before the slow climb seed 0 showed after epoch 20. Patience 30, and all three seeds trained
  again from epoch 1 in a new folder (`models/pfm/joint-minus-first-p30/`), so every seed ran under the same rule;
  the earlier folder (`joint-minus-first/`) is kept as it was and chooses nothing. Rule and thresholds unchanged

## D-62 · The PFM answers only "an event is coming", and when it replaces v2 · 2026-11-27

Written before training (OMNI-916, `notebooks/pfm_train_event_gpu.ipynb`).

**Why:** the product needs "something will happen, and when", not which crime. Which crime is weak: v2
(`pfm-joint-v2-mf-s2-e55`) has the true class in its top 3 for 22.5% of held-out positive windows, its event windows
split across 13 classes of 4-46 windows each. One "event" class gives the head all of them at once.

- **Deviation from Algorithm 4's heads:** with `Config.labels = "event"` UCF-Crime's head has two classes, Normal and
  Event; CCD's (Normal, Crash) is the same either way. The `Δt` output, the loss (CE + `α` · MSE) and `κ` are unchanged.
  The samples keep their own class name (`Data.label`), so the per-class analysis still works. Checkpoints saved
  before this are `classes`
- **Everything else is v2's (D-59, D-61):** `minus_first`, both domains, the same `α`, samples and splits, 3 seeds, up
  to 120 epochs with early stopping (patience 30), the epoch on UCF-Crime's validation ROC-AUC, `θ_d` by the 10% rule
  on validation. A new run id (`pfm-joint-v3-ev-s{seed}-e{epoch}`); v2 stays on Drive
- **Which model the product serves, on validation only:** the new model replaces v2 if its UCF-Crime validation
  ROC-AUC is higher than v2's (0.7293) by **more than the larger seed spread** (the new model's best minus worst
  seed, or v2's 0.0194, whichever is larger) **and** its rise is **not below v2's** (+0.076), both measured in the
  same notebook on the same samples. Otherwise v2 stays chosen. Held-out chooses nothing
- **Reported on validation beside v2,** both domains: AUC, the rise, false alarms, positive windows warned, lead time
- **Held-out once, only for the chosen model** (`notebooks/pfm_heldout_gpu.ipynb`), with the first-vector control
  (empty by construction on a `minus_first` model). If v2 stays chosen it is run again, for D-63's false alarms per
  hour
- **Not done here:** a merged model without `minus_first`; weighting the classes

## D-63 · SM-2 revised: "an event is coming" instead of "which event" · 2026-11-27

Written before the measurement (OMNI-916).

**Why:** Phase A's SM-2 is "the real event in the top 3 for ≥ 70% of held-out positive windows". The product's
alert says that something is coming and when, not which crime; and with one event class (D-62) top-3 is always met,
so the old wording would pass by construction. Measured: v1 46.8% (from the place, K-36), v2 22.5%.

- **SM-2 now:** on held-out UCF-Crime, **ROC-AUC of event against Normal ≥ 0.70** (the floor D-61 already used for
  "it still tells an event from normal"), for the model the product serves
- **Reported beside it, no target:** false alarms per hour of normal footage (`pfm_heldout.false_alarms_per_hour`:
  each run of consecutive warning samples on a negative window is one alarm, over the hours those samples cover; the
  30 s and 60 s windows of a video overlap, so some footage counts twice) and the lead time at the first warning
- **Phase A's top-3** is still reported for models with classes (v1, v2), as history; not for a merged model
- **Not changed:** SM-3 (CCD's lead time, D-23)

## D-64 · Measures that fit forecasting, SM-2 on them, and which model is served · 2026-11-27

Written before any of these numbers was computed (OMNI-917, `scripts/pfm_measures.py`,
`notebooks/pfm_measures_gpu.ipynb`). Measuring only: no training, the checkpoints already on Drive.

**Why:** the AUC so far pools every sample of every window. A sample 30 s before the event counts as "event" though
nothing is visible yet, and samples of different videos are compared, so a model can score by telling places apart
(K-36). OMNI-916 shows it: the event-only model ties v2 on that AUC (0.7315 against 0.7293) but rises twice as much
(+0.170 against +0.076). **Said openly:** the rise was seen before this rule was written, and the within-window AUC
asks nearly the same question, so it is likely to favour the event-only model. The flat-line check is the guard: a
score that only climbs with time, whatever the footage, passes the first measure but fails the check.

**The measures** (all on `1 − p(Normal)`, the same for a model with classes and a merged one; tested on hand-made
windows):

1. **Within-window AUC (the main one).** Inside each event window, every `close` sample against every `far` sample
   of the same window: the share where `close` scores higher, ties half. Mean over the windows that have both; the
   number skipped is reported
   - UCF-Crime: `close` τ in [0, 10) s, `far` τ in [20, 30) s, D-61's rise ranges (the ticket said `far` τ ≥ 20 s;
     narrowed so a 60 s window's `far` is the same as a 30 s window's). Windows whose lead-up is under 20 s are
     skipped
   - CCD (about 3.5 s of lead-up, a 0.5 s grid): `close` τ in [0, 1) s, `far` τ in [2.5, 5) s
2. **Flat-line check on normal windows.** The same, inside each normal window, with `τ' = t_last − t` (time before
   the window's last sample) in place of `τ` and the same ranges. About 0.5 is right; well above means the score
   climbs with time anyway
3. **Per-window AUC.** Each window's highest score; event windows against normal windows
4. **AP and mTTA** (accident anticipation's measures). Every distinct window score is a warning line; at each, an
   event window is a hit if any of its samples reaches it (its TTA the `τ` of the first that does), a normal
   window a false alarm if any does. AP: the step area under precision-recall; mTTA: the mean TTA of the hits,
   averaged over the lines with at least one hit. Beside them the **detection rate** at the run's `θ_d` (the 10%
   rule, unchanged)
5. **The pooled AUC**, unchanged

**Which model the product serves** (UCF-Crime validation): the two served candidates are `pfm-joint-v2-mf-s2-e55`
and `pfm-joint-v3-ev-s0-e118` (each its own best seed already; no seed is re-picked, `θ_d` unchanged). The
event-only model replaces v2 only if its within-window AUC beats v2's by **more than the larger seed spread** of
that measure (best minus worst of each model's three `best.pt`) **and** its flat-line check is **≤ 0.60**.
Otherwise v2 stays. All three seeds of both, both domains, all five measures reported in one table.

- **SM-2 revised again:** held-out UCF-Crime **within-window AUC ≥ 0.70** for the served model, in place of D-63's
  pooled AUC; the pooled AUC, false alarms per hour and lead time are reported beside it
- **Held-out once, only for the served model** (`notebooks/pfm_heldout_gpu.ipynb`), all five measures; replaces
  D-62's held-out step
- **Not changed:** SM-3 (CCD's lead time, D-23); the 10% rule for `θ_d`

**Amended before training (2026-11-27, OMNI-917 changed by Ahmad):** the epochs of both models were chosen by the
pooled AUC, so judging their checkpoints by the within-window AUC would judge them at epochs the wrong measure
picked. And the product asks "is something coming, and when", the event-only model's own question. So:

- **Only the event-only model is trained again,** every setting as OMNI-916 (D-62: `minus_first`,
  `labels="event"`, both domains, the same samples, splits and `α`, 3 seeds, up to 120 epochs, patience 30). What
  changes: after every epoch `train_pfm.validation` measures both domains' validation, and **UCF-Crime's
  within-window AUC picks `best.pt`** and drives the patience (the first epoch on a tie). Every epoch's five
  measures go into the history. New folder `models/pfm/joint-event-ww/`, run id `pfm-joint-v4-ev-ww-s{seed}-e{epoch}`;
  the old runs stay on Drive and choose nothing
- **The served model** is the seed with the highest UCF-Crime validation within-window AUC (the lowest seed on a
  tie), at its `best.pt`, `θ_d` by the 10% rule on validation, **if its flat-line check on UCF-Crime's validation
  normal windows is ≤ 0.60**. If it fails, no new model is served: v2 stays served (as OMNI-910 uses today) and the
  failure is recorded; held-out is not run on a model that fails
- **v2 is no longer a candidate.** Its old checkpoint (`pfm-joint-v2-mf-s2-e55`) is measured once on the same
  validation, all five measures, for reference only. The margin over v2 (above) is dropped
- **Held-out once, only for the served model,** all five measures and false alarms per hour; SM-2 as above

## D-65 · The forecaster trained to forecast: Algorithm 4 revised · 2026-11-28

**Deviation** from Phase A's Algorithm 4, and **revision** of SM-2's range (D-64). Written and committed before the
first training step of `extra-forecaster.md` (OMNI-X17 to X22). **Nothing here changes once a number of these runs
exists.** It replaces D-64's training and choice (OMNI-917's open items and OMNI-918 are not run); D-56, D-59, D-61
and D-62 stay where this does not override them.

**Why:** (1) every second of an event window was labelled "Event" at full strength, even 30 s before the event, so
training asked "say Event everywhere" instead of "rise as the event nears, stay flat on normal footage"; (2) the
pooled AUC compared seconds of different videos and counted far seconds as events (K-36; "Auditing Frame-Level AUC",
arXiv 2608.11985); (3) accident anticipation weights each second by its distance to the event (DSA, DSTA, AdaLEA:
arXiv 2106.10197, 1804.02675), and early detection adds a ranking loss so the score does not drop as the event nears
(Ma et al., CVPR 2016); (4) joint training of CCD and UCF-Crime was never tested against UCF-Crime alone.

**Seen before this was written, said openly:**
- OMNI-916's event-only model rose toward the event more than v2 (+0.170 against +0.076, validation), and the
  within-window AUC asks nearly that question. The **flat-line check is the guard**: a score that only climbs with
  time, whatever the footage, passes the within-window AUC but fails the check, and such an epoch cannot be chosen
- Held-out UCF-Crime and CCD were already measured for v1 and v2 (OMNI-906, OMNI-914), with the older measures
- The data facts (checked 27 Nov, no model involved): UCF-Crime's train and validation windows all end 8-9 s before
  the event (UCA's times, D-49); held-out's end at the event (official times: 248 of 280 windows have a second under
  1 s before it). CCD's windows reach the crash (τ from 0.1 s) with about 3.5 s of lead-up. **This is why UCF-Crime's
  `close` range is [8, 13) s** and not D-64's [0, 10) s, which train and validation never reach

**Algorithm 4, then and now**

| | Phase A | Now |
|---|---|---|
| Input | the window's clip vectors | each clip vector minus the window's first (`minus_first`, D-61) |
| Labels | each dataset's classes | Event or Normal (`labels="event"`, D-62) |
| Class error | cross-entropy, every second equal | cross-entropy weighted by distance to the event (Fix 1) |
| Extra error | none | ranking inside the same window (Fix 2) |
| Time error | MSE of `Δt` | unchanged |
| Main measure | the true event in the top 3 | within-window AUC + flat-line check |
| `θ_d` | on validation | unchanged: the 10% rule on validation normal windows (D-59) |

**The measures** (OMNI-X18). Every one scores a grid point ("second"; 1 s on UCF-Crime, 0.5 s on CCD, D-54) by
`1 − p(Normal)`. Each is tested on hand-made windows with a known answer.

1. **Within-window AUC (the main one).** Inside each event window, every `close` second against every `far` second
   of the same window: the share where `close` scores higher, ties half. The mean over the windows that have both;
   the number skipped is reported
   - UCF-Crime: `close` τ in **[8, 13) s**, `far` τ in **[20, 30) s**, the same on validation and held-out
   - CCD: `close` τ in [0, 1) s, `far` τ in [2.5, 5) s
   - Held-out UCF-Crime only: also with `close` τ in [0, 8) s (closer than training saw), reported separately; it
     is not SM-2
2. **Flat-line check.** The same inside each normal window, with `τ' = t_last − t` (time back from the window's last
   second) in place of `τ`, the same ranges. About 0.5 is right; **≤ 0.60 is required** (UCF-Crime's, for the choice)
3. **Lead time (mTTA):** over the event windows warned at `θ_d`, the mean `τ` of each one's first second at or above
   `θ_d` (D-64's AP-averaged mTTA is not used)
4. **Detection rate:** the share of event windows with any second at or above `θ_d`
5. **False alarms:** the share of normal windows with any second at or above `θ_d`; and alarms per hour of normal
   footage, a run of consecutive warning seconds being one alarm, the hours being the normal windows' summed spans
6. **AP:** every distinct window maximum is a warning line; at each, an event window is a hit if any of its seconds
   reaches it, a normal window a false alarm if any does; the step area under precision-recall
7. **Per-window AUC:** each window's highest score, event windows against normal windows
8. **Pooled AUC:** every second of every window in one pile; for comparison only

**Fix 1: distance weights** (OMNI-X19; a `Config` option, off by default, so older checkpoints load as before). An
event second's cross-entropy is multiplied by `w = exp(−max(0, τ − τ0) / s)`: UCF-Crime `τ0 = 8 s, s = 10 s`; CCD
`τ0 = 0 s, s = 1 s` (DSTA's setting). Normal seconds weigh 1. A batch's class error is `Σ w·CE / Σ w`. The time
error (MSE of `Δt` on event seconds) is unchanged.

**Fix 2: ranking inside the same window** (OMNI-X20; a `Config` option, off by default). Each step, beside the usual
batch, one extra batch per dataset of **64 windows** drawn at random from that dataset's train windows (event and
normal as they come; a window too short for the gap is not drawn), **two seconds from each**, drawn at random with
the later at least 5 s after the earlier (UCF-Crime) or 1 s (CCD). Each second is an ordinary sample (its sequence
from the window's start, D-55, minus the first vector). With `score = 1 − p(Normal)`:
- event window: `max(0, 0.1 − (score_late − score_early))`
- normal window: `max(0, score_late − score_early)`

The ranking error is the mean over the pairs, times `λ_rank = 1`.

**Training** (OMNI-X21). One step's total = for each dataset, weighted class error + `α_d` × time error + ranking
error (B and C only), the datasets' totals added; `α_d = 1 / var(τ)` of that dataset's train positives (D-59).
Unchanged: one shared Transformer (width 128, 2 layers, 4 heads), one head per dataset (chance of Event, `Δt`);
`minus_first`; Event or Normal; the fixed split (D-22) and the committed samples; AdamW, lr 3e-4, weight decay 0.01,
batch 256, gradient clip 1.0; up to 120 epochs, patience 30; seeds 0, 1, 2.

| Version | Datasets | Fix 1 | Fix 2 |
|---|---|---|---|
| A | CCD + UCF-Crime | ✓ | |
| B | CCD + UCF-Crime | ✓ | ✓ |
| C | UCF-Crime only | ✓ | ✓ |

- **The epoch:** after every epoch all eight measures on validation go into the history. An epoch may become
  `best.pt` only if its UCF-Crime flat-line check is ≤ 0.60; among those, the highest UCF-Crime within-window AUC
  wins (the first epoch on a tie). The patience counts epochs since the last such improvement. A seed with no
  passing epoch has no `best.pt` and is recorded as failed
- Run ids `pfm-v5{a,b,c}-s{seed}-e{epoch}`, folders `models/pfm/v5-{a,b,c}/`; the old runs stay on Drive and choose
  nothing. Order on Colab: B, A, C

**The choice and held-out** (OMNI-X22):
- **Served model:** among the seeds of A and B that have a `best.pt`, the one with the highest UCF-Crime validation
  within-window AUC (on a tie the lower seed, then A); `θ_d` by the 10% rule on its validation. C is not served (it
  has no CCD head). If no seed of A or B passed, nothing new is served (the product keeps its current model), the
  failure is recorded and held-out is not run
- **What Fix 2 adds:** A's and B's mean and spread (best minus worst seed) of the UCF-Crime validation within-window
  AUC; a difference is claimed only if it is larger than the larger spread. **Does sharing help:** B against C the
  same way; if C is clearly better, a follow-up ticket trains separate models per dataset
- **Held-out once, only for the served model,** all eight measures plus the τ [0, 8) s within-window AUC:
  - **SM-2 (revised; replaces D-64's range):** held-out UCF-Crime within-window AUC **≥ 0.70**, `close` [8, 13) s,
    `far` [20, 30) s
  - **SM-3 (unchanged, D-23):** lead time **≥ 1.80 s** on held-out CCD, measured as measure 3 at `θ_d`
- Phase A's Algorithm 4 is rewritten after the results, not before

**Result (OMNI-X22, 2026-11-28):** every seed had a passing epoch. Served: **`pfm-v5a-s1-e14`** (A, seed 1, epoch
14; UCF-Crime validation within-window AUC 0.8172, flat-line 0.568; `θ` CCD 0.0581, UCF-Crime 0.6281). Fix 2: A
0.7911 against B 0.7419, within A's spread (0.052), not claimed. Sharing: C 0.7521 against B, not claimed; no
follow-up. Held-out: **SM-3 passes** (2.74 s, 242 of 243 warned); **SM-2 fails** (0.5736 against 0.70; 30 s
windows 0.44, 60 s 0.70 with a flat-line of 0.70). Nothing above is changed by the result, and SM-2's target is not
revised. Phase A's Algorithm 4 is rewritten with these numbers after the sprint. The served run's warning rule is
`1 − p(Normal) ≥ θ_d`, not D-59's `max(p) ≥ θ_d` (K-37).

## D-66 · Held-out UCF-Crime measured like training: event windows shifted 8 s earlier · 2026-11-28

**Revision** of how SM-2 is measured (D-65's ranges unchanged). Written before any number of OMNI-X23 exists;
**nothing here changes once one does.** It is a second look at held-out, after D-65's result (SM-2 0.5736 against
0.70), and is recorded as such: nothing is chosen on it.

**Why:** UCF-Crime's train and validation windows end 8 s before the event (D-49), so the `close` seconds (τ 8-13 s)
are always the last 5 s of the window. Held-out's windows end at the event (official times), so those seconds sit
17-22 s after a 30 s window's start (47-52 s in a 60 s one). The model reads each second from the window's start
(D-55) against its first vector (`minus_first`, D-61), so on held-out it meets those seconds at another place in the
window than it was trained and chosen on. Trimming the last 8 s would not help: a second's score depends only on the
window's start up to that second, so SM-2 would be the same number.

**The rule:**
- **Held-out UCF-Crime's event windows are rebuilt by D-49's rule,** as if their times were UCA's: 30 s:
  `[event − 38, event − 8)`, 60 s: `[event − 68, event − 8)`. Too little footage: the window starts at 0, flagged
  `shortened`; an event 8 s or less into its video: no window (it is counted). The event is at the window's end
  + 8 s; the windows are flagged `shift_8s`. Normal windows unchanged; CCD unchanged
- **The grid:** a point every 1 s back from each window's last frame, as OMNI-902 (D-54); an end 8 s earlier is
  240 frames earlier at 30 fps, so every point is on the video's existing grid. The vectors that do not exist yet
  (the 60 s windows' up to 8 s before the old 60 s window) are encoded on Colab with OMNI-902's encoder, pins and
  clip into `embeddings/pfm/ucf_crime/internvideo2_shift8/`, only those points; the existing folder is not touched
- **The served model stays `pfm-v5a-s1-e14`** (D-65), with validation's `θ_d`. Nothing is refit
- **For reference only:** B's best seed by D-65's rule on validation (`pfm-v5b-s1-e14`, UCF-Crime within-window AUC
  0.7560), registered but not chosen, and reported as "not chosen by the rule". Whatever A and B show, the served
  model does not change
- **SM-2 (D-65's target and ranges):** within-window AUC ≥ 0.70 on the shifted held-out UCF-Crime, `close` τ
  [8, 13) s, `far` τ [20, 30) s. The unshifted 0.5736 stays recorded beside it. Also reported: the other seven
  measures, per length (30 s / 60 s), the windows each range keeps and skips, and, for reading only, the unshifted
  within-window AUC on the same videos (so a change from the shift is not mistaken for one from the fewer videos)
- **SM-3 is not touched**

**Result (OMNI-X23, 2026-11-28):** the 222 missing grid points encoded (31 videos, none failed). Served model
`pfm-v5a-s1-e14`: **SM-2 0.7851 on the shifted windows, pass** (30 s 0.8071, 60 s 0.7631); unshifted 0.5736 kept
beside it, the same on the 103 videos measured, so the change is the shift alone. The 60 s normal windows still
climb (flat-line 0.6969, over 0.60), so part of the 60 s rise is time. B for reference only, not chosen: 0.7361,
flatter (0.3891). Per-window AUC 0.5123: the model ranks seconds inside a window, not windows. Nothing above
changes, and the served model is unchanged.

## D-67 · The rise rule: UCF-Crime warns when a camera's score jumps, not when it is high · 2026-11-29

**Revision** of the alert rule (D-59's level line `1 − p(Normal) ≥ θ_d`, D-65) for UCF-Crime. Written before any
number of OMNI-X24 exists; **nothing here changes once one does.** Said openly: the rule was thought of after seeing
X23's held-out result (within-window AUC 0.7851, per-window AUC 0.5123). Nothing is trained; the model is unchanged.

**Why:** on held-out UCF-Crime (shifted windows, D-66) the served model's score rises toward the crime inside a
window, but its level does not tell a crime window from a normal one, so one fixed line for every camera warns on
only 15% of crime windows (31 of 206), and moving the line catches crimes and normal footage at the same rate. Each
camera has its own usual level; a live camera's recent scores are known, so the alarm can ask whether this camera's
score just jumped.

**The rule:**
- **Score** of a second: `1 − p(Normal)`. **The rise** at a second `t`: `rise(t) = score(t) − mean(score of the
  same window's seconds in [t − 20 s, t − 5 s))` (live: the same camera). It exists only if that baseline holds at
  least 10 s of footage (10 grid points at 1 s); otherwise the second cannot warn, so a window's first 15 s never do
- **A second warns** when `rise(t) ≥ δ`. **`δ`** is set on **UCF-Crime validation normal windows** only: the
  lowest `δ` at which at most a share `F` of them have a warning second. **`F` = 5% is the main level**; 2% and 10%
  are reported beside it. Held-out is given validation's `δ`
- **CCD keeps the level line** (its windows hold about 3.5 s, too short for the baseline): `θ` set on CCD validation
  normal windows at the same three `F`
- **The model:** the served `pfm-v5a-s1-e14`. B (`pfm-v5b-s1-e14`) beside it for reference only, not chosen
- **Held-out UCF-Crime:** the shifted event windows (D-66) and the unchanged normal windows. CCD held-out as X22
- **The measures,** at each `F`, validation and held-out, UCF-Crime overall and per window length (30 s, 60 s):
  detection rate (crime windows with a warning second; every measured second is before the event), lead time (mean
  `τ` of each warned crime window's first warning), false alarms (share of normal windows warned, and alarms per
  hour of normal footage, a run of warning seconds being one alarm), the per-window AUC and AP of the rise (each
  window's largest rise; a window with no rise counts as the lowest), and the level line's detection, lead and
  false alarms at the same `F` beside it. CCD at the three `F` with the level line: detection, lead, false alarms
- **The rise rule wins** only if, at **`F` = 5%**, it warns on **more held-out UCF-Crime crime windows** than the
  level line, both lines set on validation at 5%. The two rules' held-out false-alarm shares are reported beside it
  (they are set on validation, so neither is exactly 5% on held-out). If it wins, OMNI-911 raises UCF-Crime alerts
  with it, `services/pfm` keeping each camera's last 20 s of scores, `δ` from here; if not, the level line stays

**Result (OMNI-X24, 2026-11-29):** the rise rule loses. At `F` = 5%, held-out UCF-Crime, the served run warns on 12
of 206 crime windows by the rise and 25 by the level line (false alarms 0.037 and 0.047); fewer at 2% and 10%, on
validation too, and for B. The rise's per-window AUC is 0.40 (held-out), below chance, in part because 70 of the 206
crime windows are under 15 s and can never warn, against 22 of 300 normal ones (K-38). **The level line stays** the
alert rule, at the served run's `θ_d`; nothing above changes.

## D-68 · How the served forecaster reads a window from stored footage · 2026-11-28

**Why:** training read clip vectors on a fixed grid (D-54: UCF-Crime every 1 s, CCD every 0.5 s), each sample from
its window's start to `t` (D-55). Stored footage has a clip vector per **kept frame** (Algorithm 2), at the gate's
uneven times, and a live camera has no window start. OMNI-910's ticket asks for "the same time grid as training".

**Decision** (`services/pfm/pfm/forecaster.py`):
- **The grid** is built back from the segment's time `t`: `t, t − step, ...`. Each grid point `g` takes the latest
  kept frame in `(g − step, g]`, the frame whose 1 s clip ends nearest before `g`, never one after it. The window
  stops at the first grid point with no frame (a gap in the footage) or at the footage's start, as a shortened
  training window starts at the video's start
- **The length:** UCF-Crime the last **30 s** (30 points), CCD the last **5 s** (10 points, the most a CCD sample
  has). For UCF-Crime 30 s and not 60 s: on held-out (X23), the 30 s normal windows stay flat (flat-line 0.34) while
  the 60 s ones drift up with time (0.70, over D-65's 0.60), so a 60 s window would read time as a coming event
- **The answer:** `score = 1 − p(Normal)` from the domain's head; `event_coming = score ≥ θ_d`, with the served
  run's validation `θ_d` from its `run.json` (D-65; UCF-Crime 0.6281, CCD 0.0581; K-37). The domain shown is
  `crime` (surveillance footage) or `crash` (traffic); sports has no model (422). **No event type** (the model answers
  event or Normal, D-62) and **no time until the event** (`Δt` is not learned, `results.md` X22)
- The model's code moved from `scripts/pfm_model.py` to `services/pfm/pfm/model.py` (the script re-exports it), so
  training and serving share one copy

**Not changed:** the model, its thresholds and the alert rule (the level line, D-67). Where the kept frames sit on
the grid exactly, the window is training's: on real validation samples the service's score equals
`train_pfm.predict`'s to 3e-7 (OMNI-910).

## D-69 · How the model raises alerts · 2026-11-29

Written before the scorer's code (OMNI-911).

- **What is scored:** every footage (video or camera) with clip vectors in Qdrant. Each pass asks Qdrant how many
  points each footage has (a facet on `footage`); a footage whose count changed has its new points scored, each with
  D-68's window. Scores are kept in memory per footage, so a pass costs nothing when nothing new arrived; a restart
  scores everything once again
- **A warning second:** `score = 1 − p(Normal) ≥ θ_d`, the served run's validation `θ_d` (D-65; UCF-Crime 0.6281, CCD
  0.0581). The level line (D-67)
- **A run:** a footage's scored points in time order that all warn. A point that does not warn ends it, and so does a
  gap longer than the domain's window (D-68: 30 s crime, 5 s crash), which is new footage, not the same moment.
  **One alert per run, at its first point.** Whether a run already has its alert is read from `alerts` (a model alert
  on the same footage, on a segment inside the run), as the rule detector does (OMNI-908): a restart never raises a
  run twice, and a live run that keeps warning stays one alert
- **The alert:** `source = model`; `event_type` "Event coming: crime" (surveillance) or "Event coming: crash"
  (traffic): no event type, the model answers event or Normal (D-62); `confidence` the score at the first warning
  point; `expected_in_s` empty, `Δt` is not learned (`results.md` X22); `reasoning` the score, `θ_d` and the run id
- **Severity, a fixed table (by hand, not measured):** a crash is **high** (CCD's lead time is under 3 s, SM-3: no
  time to wait); a crime is **high** from a score of 0.90, else **medium**. A model alert is never low
- **The rules:** unchanged, on their own thread for the cameras. Without a model the scorer does not start, `/health`
  says so, and the rules carry on alone

## D-70 · Live replay: a stored clip played as a camera · 2026-12-01

OMNI-919, for the meeting of Wed 2 Dec. **Not a Phase A algorithm; a demonstration path** until a GPU makes clip
vectors live (OMNI-X04).

- **What it is:** a held-out clip streamed into MediaMTX as a camera at real speed, and its **stored** clip vectors
  (made on Colab) fed to the forecaster second by second in step with that stream. At stream time `t` only the vectors
  with `timestamp_s ≤ t` are read. The model, `θ_d`, D-68's window and D-69's runs are the scorer's (`pfm.scorer`
  functions reused); the alert is the same row, for the **replay camera** (`camera_id`, no `video_id`), pointing at the
  clip's frame
- **Watch-only (Ahmad, 1 Dec):** a replay camera is shown, not ingested. `ingestion`'s worker has a `watch_only`
  mode (`/workers/start` takes `watch_only`, default false): it writes the camera's preview and nothing else, so no
  frame reaches the gate, the disk, the embedding queue, the AI workers or Qdrant. Real cameras are unchanged. A
  replay camera never gets `capture_enabled`, so the resume check cannot turn it into a normal worker. Why: the first
  version captured it normally, and its frames filled the embedding queue and stalled the CPU
- **Said openly:** the camera is in the group **Replay**, its location reads "Replay: vectors computed in advance on
  Colab", its tile has a "Replay" label, and the alert's reasoning ends with the same words
- **The held first frame:** the stream starts with the clip's first frame held for 10 s (`tpad`), so the camera is
  already on the wall when the clip begins. The clock of the replay starts when the stream reaches the
  clip (ffmpeg's progress, every 0.2 s)
- **Rules off on a replay camera:** `sustained_motion_s` 3600 and no active hours, so only the model raises alerts on it
- **The wall plays a replay camera as video (Ahmad, 1 Dec):** the wall's tiles are stills fetched once a second, which
  made the clip look cut. A replay tile shows MediaMTX's HLS player (low-latency, about 1 s behind) in an iframe,
  through nginx at `/replay-stream/replay<video id>/`, which passes on only paths `replay<number>`; real cameras stay
  stills and are not reachable that way. The forecaster waits `--delay` s (default 1) after the clip starts to match
  the player. `--wait` does the slow setup and starts the camera on Enter
- **A new stream path for every run (`replay<video>_<run>`):** MediaMTX gives each HLS player a session cookie tied to the
  stream's muxer. A player left open from an earlier run kept its old session and got 401 on every playlist reload
  ("network error, status 401"). A fresh path gives a fresh session; the camera's location names the path, so the
  wall's player reloads. One camera per clip (found by `replay<video>_`), whatever name is typed; a run stops its
  worker and its publisher however it ends, and starts by clearing any left over (`--delete` removes every replay camera)
- **Wall and Alerts polling every 2 s** while visible (the sidebar badge too), was 15 s: the alert shows within about 2 s
- **Not changed:** the scorer on stored videos (the same clips still carry their OMNI-911 alerts on the video); a real
  camera still gets no clip vectors on this laptop

## D-71 · SM-5: does a traffic backbone transfer to surveillance with little data · 2026-12-08

**Deviation** from Phase A's SM-5, and the rule that judges it. Written and committed before any training of
OMNI-1102 to OMNI-1104; **nothing here changes once a number of these runs exists.** D-65's recipe and measures stay
where this does not override them.

**Why:** Phase A's SM-5 is "pre-training on two domains lifts the third by at least 10%". Sports forecasting is dropped
(supervisor, 7–8 Dec: SoccerNet's download is blocked and very large), so there is no third domain. The two settings
already encoded are traffic (CCD) and surveillance (UCF-Crime). The question becomes: does a backbone trained on one
setting help the other when the other has little data, against the same model trained from nothing on that data?

**Seen before this was written, said openly:**
- D-65 found no clear gain from training CCD and UCF-Crime together: UCF-Crime alone (C) 0.7521 against both (B)
  0.7419 on validation, not claimed. That was with all of UCF-Crime's training data; transfer may still not show here
- The served model's held-out numbers per domain (SM-2 0.7851 on UCF-Crime, SM-3 2.74 s on CCD) are known
- CCD's within-window AUC is already near the top on validation (0.987-0.996 for A and B, OMNI-X22), so a lift
  *into* CCD cannot show

**The direction:** source **traffic (CCD)** → target **surveillance (UCF-Crime)**, the main result. The reverse
(UCF-Crime → CCD) only if time allows, by the same rule, and reported with the ceiling said beside it.

**The parts** (`services/pfm/pfm/model.py`, `PFM`):
- **Backbone:** `project`, `position`, `summary` and `backbone` (the Transformer, with its final norm): everything that
  turns a window's vectors into one summary
- **Head:** `heads[domain]`, one linear layer from the summary to Event or Normal and `Δt`

**The source backbone:** trained on **CCD only**, D-65's recipe A without UCF-Crime: `minus_first`, Event or Normal,
Fix 1 (CCD `τ0 = 0 s, s = 1 s`), no Fix 2, `α = 1 / var(τ)` of CCD's train positives; width 128, 2 layers, 4 heads;
AdamW lr 3e-4, weight decay 0.01, batch 256, gradient clip 1.0; up to 120 epochs, patience 30; seeds 0, 1, 2. Its epoch:
among the epochs whose **CCD** flat-line check is ≤ 0.60, the highest **CCD** validation within-window AUC (the first
on a tie). Run ids `pfm-sm5-src-s{seed}-e{epoch}`, folder `models/pfm/sm5-src/`.

**The small slice:** **10% of UCF-Crime's training videos**, by video, the event and normal videos drawn separately so
the slice keeps their share: **30 of the 301 event videos and 68 of the 680 normal videos** that have training samples
(`round(0.1 × n)`), drawn with `numpy.random.default_rng(0)` from the sorted clip keys. A chosen video brings all its
windows (30 s and 60 s) and their samples from `datasets/samples/ucf_crime.csv`. Listed in
`datasets/splits/ucf_crime_slice10.csv`, committed before training. The same slice for both arms and every seed.

**The two arms** (UCF-Crime: Fix 1 with `τ0 = 8 s, s = 10 s`, no Fix 2, `α = 1 / var(τ)` of the **slice's** event
samples):
- **Transfer:** seed `s`'s source backbone loaded and **frozen** (no gradient, held in eval mode, so no dropout), and a
  **fresh** UCF-Crime head from random weights; only the head is trained. Run ids `pfm-sm5-tr-s{seed}-e{epoch}`,
  folder `models/pfm/sm5-transfer/`
- **Scratch:** **the same architecture**, backbone and head from random weights, all of it trained (dropout as in
  D-65). Run ids `pfm-sm5-sc-s{seed}-e{epoch}`, folder `models/pfm/sm5-scratch/`
- **Matched:** the same slice, seeds 0, 1, 2 (the seed sets the head's start, the order of batches and, for scratch,
  the backbone's start), the same optimiser and settings as the source, and the **same budget: exactly 120 epochs, no
  early stop**, so both arms take the same number of steps (`120 × ⌈slice samples / 256⌉`)
- **The epoch, both arms:** after every epoch D-65's measures on **UCF-Crime's full validation set**. Among the epochs
  whose UCF-Crime flat-line check is ≤ 0.60, the highest within-window AUC (`close` τ [8, 13) s, `far` τ [20, 30) s)
  becomes `best.pt` (the first on a tie). A seed with no passing epoch is recorded as failed and counts in neither
  mean
- **`θ_d` for each run:** D-59's 10% rule on UCF-Crime's validation normal windows, for the false-alarm and lead-time
  numbers TC-5 needs
- The served run (`pfm-v5a-s1-e14`) is not touched and nothing here is served

**The measure (SM-5, replacing Phase A's):**
- On **held-out UCF-Crime**, D-66's shifted windows, each arm's three `best.pt`: **within-window AUC** (D-65's
  ranges), with per-window AUC and AP beside it
- **Lift = (mean transfer − mean scratch) / mean scratch** over the seeds, in %. The absolute difference is
  reported beside it, because 0.5 is chance on an AUC and 10% of an AUC is a large step (0.70 → 0.77)
- **SM-5 passes** if the lift is **≥ 10%** and the difference of the means is **larger than the larger seed spread**
  (best minus worst seed of each arm). A lift inside the spread is reported and not claimed
- **Recorded with every number:** the slice (videos, samples), epochs, steps, the chosen epoch and the seed
- Choices on validation only. Held-out is run **once** (OMNI-1104), for all six runs together

**TC-5, complete:** one script run on held-out gives a row per window kept: UCF-Crime (shifted 30 s and 60 s) and CCD
from the served model (accuracy as within-window AUC, lead time and false-positive rate at its `θ_d`), and UCF-Crime's
transfer gain from the two arms (transfer minus scratch, per window length).

**SM-2 per domain** is not measured again: the served run's held-out numbers (UCF-Crime, D-66; CCD, OMNI-X22) are
reported per domain, never averaged into one figure.

**Deviation from Phase A:** two settings instead of three; one direction committed (traffic → surveillance), the
reverse optional; the measure is D-65's within-window AUC, not Phase A's accuracy; sports forecasting dropped (sports
stays in the product through search only).

**Result (OMNI-1103 and OMNI-1104, 2026-12-11):** every seed of both arms had a passing epoch; the frozen backbone was
bit-identical to its source on all three transfer seeds. Validation: transfer 0.6238 against scratch 0.5354 (+16.5%).
**Held-out, once: transfer 0.6771 (spread 0.0834) against scratch 0.4022 (spread 0.0608), +0.2749, lift +68.3%: SM-5
passes.** Said beside it: scratch is below chance on held-out (K-42), so the ratio is large partly because scratch is
poor; per-window AUC, AP and pooled AUC lean slightly to transfer on held-out (they leaned to scratch on validation),
and neither arm tells crime windows from normal ones. The reverse direction was not run. Nothing above is changed by
the result.

## D-72 · A new setting is a registry entry, its head on the served backbone · 2026-12-11

OMNI-1105, for NFR-6b ("new prediction types can be added without changing existing parts").

- **The registry:** the forecaster holds one entry per footage domain: the model's head, the word an alert shows, the
  window (D-68) and the alarm line `θ_d`. The forecast, the scorer and the replay find a domain's entry only through
  `Forecaster.serving`; a domain with no entry, or whose head has no `θ_d`, gets no forecast and no alert. The
  entries start from the two built in (surveillance, traffic) and the run's thresholds, so the served run is unchanged
- **Adding a setting:** an entry in the run's `run.json` (`settings`: domain, head, word, step, window, `θ_d`, a head
  file). The head is trained on the **served run's backbone, frozen** (OMNI-1102's option, the transfer arm of D-71),
  so nothing shared moves; its file carries that backbone's digest and is refused on any other. An entry never
  replaces a domain or a head
- **Why not a new model per setting:** one service, one backbone in memory, and the existing heads' answers stay
  bit-identical (tested: a fake sports head added, surveillance and traffic forecasts equal field for field)
- **Not built:** training a head for a real new setting; sports stays without one (search only)

## D-73 · Integrations: the MCP service, scoped keys, the live alert stream · 2026-12-14

OMNI-1500, for FR-8, NFR-7 (integrations) and TC-8. Written before building.

**Deviation (Phase A §3.3.3).** Phase A puts the FastMCP server inside the query service ("FastAPI for REST, FastMCP
for MCP"). It is built as **its own service, `services/mcp/`**, a thin client of the query API. Why: the sprint's
ownership split (`week-12-shared-rules.md`), NFR-6a (the MCP side can be replaced or restarted without touching the
API the dashboard uses), and a failing agent cannot take the dashboard's API down with it. What Phase A asks of it is
unchanged: FastMCP, a persistent session, three tools and one live alert stream, no custom integration code.

- **Library and transport:** `fastmcp==4.2.9` (the newest on PyPI on 2026-12-14; if it does not install or its API
  breaks, the newest that works is pinned and written here). **Streamable HTTP**, the MCP specification's network
  transport, at `https://localhost/mcp` through nginx (TLS, as everything else). The `mcp` container is not exposed
  otherwise
- **Where the checks live:** in the query service (`app/integrations*.py`), next to the database. The MCP service
  forwards the agent's key on every call to `/integrations/agent/*`; those routes check the key, log the call, apply
  the rate limit and then run **the same functions the dashboard's routes run** (search, the alert list, the
  forecast), with the key's user. So an agent can never see what its user could not (NFR-7), and swapping a backend
  leaves the tools unchanged (NFR-6a, OMNI-1505)

**The four capabilities**

| Capability | Input | Output |
|---|---|---|
| `search_video_semantics` (tool) | `query` (text, 1–1000 chars), `k` (1–50, default 5) | `{results: [{segment_id, video_id, filename, camera {id, name} \| null, timestamp_s, captured_at, score, matched_by, thumb_url}], total, elapsed_ms}`: the Search page's fused search (D-44's per-footage cap not applied) |
| `analyze_temporal_action` (tool) | `segment_id` (int) | `{segment {segment_id, video_id, filename, camera, timestamp_s, captured_at, thumb_url}, neighbours: [{segment_id, timestamp_s, thumb_url}], forecast {event_coming, score, theta, domain, model_run_id} \| null, forecast_note}`: the kept frames of the same video or camera within **±10 s**, in time order; the forecast is pfm's `/predict/{segment_id}` (D-68); where the setting has no model or the frame no clip vector, `forecast` is null and `forecast_note` says why |
| `get_predictive_alerts` (tool) | `status` (`new` / `confirmed` / `dismissed`, optional), `limit` (1–100, default 20) | `[{id, event_type, domain, camera {id, name} \| null, video_id, segment_id, timestamp_s, confidence, expected_in_s, severity, status, raised_at, thumb_url}]`, newest first: the Alerts page's list, without reviewers' and assignees' emails |
| `alerts://live` (resource, subscribable) | — | the 20 newest alerts, same fields. When a new alert is raised, every subscribed session gets the MCP `notifications/resources/updated` for `alerts://live` and reads it; the agent tells new ones by `id` |

- **Live stream, how it is fed:** for each subscribed session the MCP service asks the query service every **1 s**
  for alerts after the last id it saw, with that session's key. Target for TC-8: a synthetic alert reaches the agent
  in **< 2 s** (Phase A gives no number; 1 s poll plus delivery). Polling is the ticket's "minimal form" made
  push-like; if FastMCP 4.2.9 cannot send resource-updated notifications, the agent polls the resource and that is
  written here
- **Verified alerts:** Phase A streams alerts that passed the verification cascade; slice 12 is skipped, so the
  stream carries the model's alerts as raised (the same ones the Alerts page shows)
- **URLs:** `thumb_url` is made absolute with `OMNISIGHT_PUBLIC_URL` (default `https://localhost`)

**Keys**

- **Format:** `osk_` + 32 random bytes, URL-safe base64 (`secrets.token_urlsafe(32)`), 47 characters. Stored only as
  its **SHA-256** hex (a random 256-bit key needs no slow hash), unique; returned **once**, by the create call
- **Scopes:** `search` (the search tool), `analyze` (the analysis tool), `alerts:read` (the alerts tool),
  `alerts:stream` (the live resource). A call outside the key's scopes is refused
- **Owner and role:** a key acts as **one user**: the admin who creates it, or an active user the admin names
  (`user_id`, optional). At creation a scope the user's role cannot use is refused; at every call the user's
  current role is checked against the same role list as the dashboard's route (search: operator, analyst, admin;
  alerts and analysis: every signed-in role). A disabled user's keys stop working
- **Revoking:** sets `revoked_at`; every call reads the key from the database, so the very next call is refused
  (and the live stream stops at its next poll, ≤ 1 s)
- **Admin only:** create, revoke, list keys, read the log

**Answers when refused** (the query service's HTTP status; the MCP tool returns an MCP tool error with the message)

| Case | Status | Message |
|---|---|---|
| No key, unknown key, revoked key | 401 | `invalid or revoked key` |
| Scope missing | 403 | `key lacks scope <scope>` |
| User's role cannot do it | 403 | `insufficient role` |
| Over the rate limit | 429, `Retry-After` | `rate limit: 60 calls per minute; retry in <n> s` |

- **Rate limit:** **60 calls per minute per key**, a sliding 60 s window counted from `api_requests` (so it survives
  a restart). Tool calls and resource reads count; the live stream's 1 s polls do not (one subscription would
  otherwise use the whole budget)
- **Log:** every tool call and resource read is a row in `api_requests`: tool, a short arguments summary
  (≤ 200 characters, e.g. `query="person running" k=5`), latency in ms, HTTP status, time. A stream poll is logged
  only when it delivers alerts. Refused calls are logged too
- **Not this week:** `get_incident_report` (next week, once Ahmad's reports exist)

**As built (OMNI-1502, OMNI-1503, 2026-12-17).** Small differences from the above, none changing what an agent may do:

- **Subscribing:** FastMCP 4.2.9 speaks MCP's 2026-07-28 protocol, where a client subscribes by opening a
  `subscriptions/listen` stream (there is no `resources/subscribe`). The stream asks for `alerts://live`; the update
  is still `notifications/resources/updated`. `services/mcp/omnisight_mcp/live.py` replaces the SDK's listen handler
  to poll with the stream's own key; the key is checked when the stream opens, so a key without `alerts:stream` is
  refused there
- **The poll** is its own route, `/integrations/agent/alerts/live/poll?after=<id>`, logged as `alerts://live/poll`
  (so the rate limit can leave it out). A refused poll is logged too (it is the one that ends a stream)
- **Rate limit count:** calls refused by the limit itself (429) do not count, so a client that keeps trying gets back
  in a minute after its last counted call; refused calls of other kinds (401, 403, 404, 422) count
- **Log:** a refused call with a known key (revoked, or its user disabled) is logged under that key, so an admin sees
  it is still in use; only an unknown key gives a row with no key
- **Outputs:** the analysis has no `captured_at` (the segments table does not store it, only Qdrant does); the alerts
  tool and the live resource answer `{alerts: [...]}`, not a bare list (MCP's structured output must be an object)

**As built (OMNI-1505, 2026-12-20).**

- **The test agent** is `services/mcp/agent/tc8_agent.py`, not under `scripts/` as CLAUDE.md puts measuring scripts:
  the sprint's ownership rule keeps Cyrine's work inside `services/mcp/`. It uses FastMCP's stock client only
- **NFR-6a is shown at the `Backend` interface** (`omnisight_mcp/backend.py`): the query service is swapped for an
  in-memory fake that answers the same contract, and the unchanged TC-8 agent passes against it. Swapping the HTTP
  service itself (a fake query API behind `QueryBackend`) was not built; the interface the MCP tools depend on is
  `Backend`, so that is where the swap is shown

## D-74 · Incident reports: the model, the evidence and the grounding rule · 2026-12-14

OMNI-1300, written before any report code. Algorithm 6 (§3.5.6, Appendix B.6), **single camera** this week (the
plan's fallback); multi-camera assembly, FOV overlap and SM-6 are slice 14. Numbered D-74: D-72 was taken by
OMNI-1105 and Cyrine's branch already uses D-73.

- **The model:** `Qwen/Qwen2.5-VL-7B-Instruct`, the model Phase A names (A.3), Apache-2.0, bf16, its revision
  (commit hash) pinned at the first download in OMNI-1301 and stored with every report. Checked on Hugging Face on
  14 Dec: the newest small Qwen models that take images are Qwen3.5-4B and -9B (Mar 2026); not chosen, because
  Phase A names 2.5-VL, its licence and vLLM serving are confirmed, and a 9B in bf16 leaves little room on 24 GB.
  Changing it later is one setting. **Revision pinned (OMNI-1301):** `cc594898137f460bfe9f0759e9844b3ce807cfb5`, the
  repo's head on 14 Dec, unchanged since 6 Apr 2025
- **Served (amended 14 Dec, Ahmad: Modal, not Google Cloud, whose GPUs were out of stock everywhere):** our own
  deployment on **Modal**, a serverless GPU service: our code (`services/reporter/modal_app.py`), our pinned model
  weights (in a Modal volume of our account), our account. It is not an outside model API: no one else's model sees
  the frames. vLLM's OpenAI-compatible server, `vllm==0.21.0` with `transformers==5.8.1` (the versions Modal's own
  vLLM example pins), bf16, 16k context, up to 16 images of at most 448 × 448 pixels per call
  - **GPU:** one **L4** (24 GB, the 7B in bf16 fits with room for the context); 4 CPU cores, 32 GiB of memory
  - **Cost while a container runs:** about **$1.19 an hour** (Modal's prices on 14 Dec, per second: L4 $0.000206 →
    $0.74/h; 4 cores × $0.0000131 → $0.19/h; 32 GiB × $0.00000222 → $0.26/h). Nothing while scaled to zero; the
    weights' volume is inside the free 1 TiB. The Starter plan includes $30 of compute a month
  - **Scales to zero:** a container stops after **10 minutes** without a request (`scaledown_window`), so a run of
    reports shares one start; **at most one container** (`max_containers=1`), so the cost can never multiply. For a
    demo, one is kept warm by deploying with `min_containers=1` and back to 0 after it
  - **The key:** the endpoint keeps Modal's default protection (`unauthenticated=False`): a request without a proxy
    auth token of our workspace is refused by Modal before any container starts, so a stranger cannot even start the
    GPU. The client sends it as `Authorization: Bearer <token id>.<token secret>`, the OpenAI scheme. The system
    reads `VLM_URL`, `VLM_MODEL` and `VLM_API_KEY` (that token) from `.env`; Modal's own deploy token also lives
    only in `.env` or the Modal client's settings, never in the repo
- **One client, two backends:** the reporter calls "a vision–language model" through one small client. `openai` is
  the real one (the GPU endpoint); `fake` returns fixed sentences citing the ids it was given, for tests only. No
  small local model: the laptop has no GPU and would take minutes per call. When the endpoint cannot be reached the
  report ends `failed` with that reason; no narrative is written without the model
- **Only a confirmed alert** gets a report (FR-7: after an operator confirms)
- **Deviation (line 1, the query):** Phase A summarises the verification trace (`coc_trace`), which does not exist
  because slice 12 is skipped. `Q_text` is made from the alert itself with a fixed template, no model: its setting
  and event, e.g. "surveillance footage of a crime" for "Event coming: crime", "traffic footage of a crash" for
  "Event coming: crash"; a rule alert uses its event type ("motion in a restricted zone")
- **The window (line 3):** `R = 30 s`, timestamps in `[t − 30 s, t + 30 s]`, `t` the alert's segment time, on the
  alert's own footage (`camera_id` or `video_id`). 30 s is the crime forecaster's window (D-68); a CCD clip is
  shorter, so it is covered whole
- **Retrieval (line 4), the three queries Phase A has:** `frame_vectors` with SigLIP 2's text vector of `Q_text`
  (`K1 = 50`); `clip_vectors` with InternVideo2's text vector (`K2 = 50`); `clip_vectors` with the alert segment's own
  clip vector `e_c*` (`K2 = 50`), skipped when that segment has none. An item found more than once keeps its best score
- **Re-rank (lines 5–7):** `score = 0.5·sim + 0.3·temporal + 0.2·spatial`. `sim` is min–max scaled within each
  query's list, as the three queries' cosines are on different scales; `temporal = 1 − |x.t − t| / R`; `spatial` is 1
  on the alert's own camera or video, 0 otherwise (all 1 this week; slice 14 brings camera overlap). The weights are
  chosen by hand, not tuned, and said so. **Top `N = 12`** kept
- **Bins (lines 8–9):** 2 s, `floor(timestamp / 2 s)` as B.6 writes it (the ticket's "for example 5 s" gives way to
  Phase A). Line 9's FOV filter keeps everything on one camera
- **Citations (line 10):** `format(camera, timestamp)`: `[C3@14:05:02]` on a camera (wall-clock time), `[V12@0:34.5]`
  on a video (minutes:seconds into it). The ticket's `[E3]` gives way to Phase A's format
- **Synthesis (line 11), one call as B.6 writes it:** all kept frames (the stored frame image, long side 448 px),
  each preceded by its citation id and time, in time order, with the dossier template (one opening line, then one
  timeline line per bin) and the instruction "Cite every claim by [cite_id]; introduce no facts not in evidence".
  If one call proves too slow or too long for the model, describing each bin by itself is a separate deviation,
  recorded then
- **Grounding rule:** each sentence must carry at least one citation id from the evidence. A sentence with none, or
  citing an id not in the evidence, is **flagged** and shown as "not cited", never as fact. No second model checks
  the first
- **Stored with the report:** the model and its revision, the GPU, the time taken, `Q_text`, `R`, the weights and `N`
- **Amended 15 Dec (OMNI-1303), details the build had to settle; Algorithm 6's steps unchanged:**
  - **The footage and the time are the alert's frame's**, not the alert camera's: a replay alert (D-70) is on the
    replay camera but points at a frame of the stored clip, which is where the evidence is. An alert whose frame was
    pruned (`segment_id` empty) cannot be placed in time and its report fails, saying so
  - **The window (line 3) is filtered on `captured_at`**, the indexed absolute time every point carries (a camera
    frame's own time, a video frame's upload time plus its offset), plus the frame's `footage` key and the pinned
    model; `timestamp_s` gives the closeness in time and the bins, within the one footage
  - **Ties in the re-rank:** closer in time first, then the earlier frame
  - **Citation ids:** a camera frame's wall-clock time in the cameras' zone (Asia/Jerusalem, as `pfm`'s rules). Two
    frames that format to the same id (a camera stores several frames in a second) get `-2`, `-3`, in time order,
    so every id is unique in the report: `[C2456@14:47:29-2]`
  - **The query of a rule alert** is its event type in lower case ("sustained motion in zone")
  - **No frame with vectors in the window:** the report fails, saying so; nothing is written without evidence
  - **Stored with the report** under `generation.evidence`: `Q_text`, `R`, `K1`, `K2`, the weights, `N`, the bin
    size, the footage, how many each search found, whether the alert frame had a clip vector, the bins
- **Amended 16 Dec (OMNI-1304), details the writing stage had to settle; line 11 unchanged (one call):**
  - **The ticket's "for each time bin" is met inside the one call:** the prompt groups the frames under "Bin 1",
    "Bin 2"... (numbered in time order), and the template asks for one entry of one or two sentences per bin, each
    sentence ending with the ids of the frames it describes. Each frame is preceded by `[cite_id]` and its time from
    the alert (`t-5.1 s`); the alert's event and `Q_text` open the prompt
  - **The answer is JSON** (`opening`, `timeline: [{bin, text}]`), held to that schema by vLLM's structured output
    (`response_format: json_schema`), temperature 0, at most 1,024 tokens; an answer that is not that JSON fails
    the report, saying so
  - **Image size:** the long side is brought **down** to 448 px, never up: a live camera stores 320 × 240 frames,
    sent as they are
  - **A frame whose image is no longer stored** (retention) is left out of the prompt and listed with the report;
    its citation stays. None left → the report fails
  - **The grounding check's sentences:** a sentence ends at `.`, `!` or `?` outside brackets (an id such as
    `V12@0:34.5` has a dot) and keeps the citation groups right after it ("A car stops. [C3@14:05:02]"); ids inside
    one bracket may be separated by commas. The opening sentence is checked like the timeline's. A timeline entry
    naming no bin of the prompt is kept (placed after the previous one) and checked; a bin the model skipped is
    listed (`bins_undescribed`)
  - **Stored:** the narrative (the opening line, then one line per entry); the timeline, each entry with its time
    (its bin's first frame), its valid ids and its checked sentences (`grounded` true or false); under
    `generation`: the backend, the model, its revision (`VLM_MODEL_REVISION`, kept equal to `modal_app.py`'s pin by
    a test), the GPU, the model's own time and token counts, the frames and images sent, the opening's check and
    the grounding summary (sentences, flagged, the flagged sentences)
  - **The fake** (`VLM_BACKEND=fake`) writes one line per bin citing that bin's ids, opening with "Not written by a
    vision-language model", `model = fake`, no image read: a report it writes says it was not generated, as the
    ticket asks
- **Amended 18 Dec (OMNI-1301), found at the first deploy (Ahmad):**
  - **The GPU is a fallback list, `["L4", "A10G", "L40S"]`:** no L4 was free, so Modal now takes the first of the
    three that is. All fit the 7B in bf16 (L4 and A10G 24 GB, L40S 48 GB); the model, its revision and vLLM's
    settings are the same on each. The check's container got an **A10G** (`nvidia-smi`: NVIDIA A10, 23,028 MiB).
    The container prints its GPU's name at each start, so a result can name the GPU it ran on; the report stores
    `L4, A10G or L40S (Modal)`, and a measurement in `results.md` names the one it got
  - **Cost by GPU** (Modal's prices on 18 Dec, per second, with the same 4 cores and 32 GiB): L4 $0.000206 →
    about **$1.19 an hour** in all; A10G $0.000275 → about **$1.44**; L40S $0.000553 → about **$2.44**. Still
    nothing while scaled to zero, still at most one container
  - **The proxy token is scoped:** on our workspace a proxy token is tied to environments and starts with none, so
    the endpoint refused it until `modal workspace proxy-tokens allow <token id> main` (the environment the app is
    deployed in). The protection itself is unchanged
- **Deviation (lines 5-7, the top N), 18 Dec (OMNI-1306, approved by Ahmad):** going down the re-rank's order, a
  frame whose 2 s bin already holds **2** kept frames is passed over, until 12 are kept (`PER_BIN = 2`). Algorithm 6
  keeps the top N as they come. **Why:** on held-out video the top 12 bunched next to the alert: alert 67
  (`Shoplifting027`) kept 12 frames within 1.3 s, all in one bin, so the dossier could have only one timeline line
  (K-49), and TC-7 failed on it as written (report 6, `results.md`). A stored video keeps several frames per tenth
  of a second and the temporal weight favours those nearest the alert. **What stays:** the three searches, the
  weights, `N = 12`, the bins and the citations; the order within the kept frames is still the score's. The
  number in each bin is chosen by hand, not tuned. `generation.evidence.per_bin` records it with each report
- **Amended 18 Dec (OMNI-1306), the citations are part of the answer:** each sentence of the JSON answer is
  `{"text": …, "cite": [ids]}`, the opening one sentence and each timeline entry `{"bin", "sentences": […]}`, and
  vLLM's structured output limits `cite`'s items to **this report's citation ids** (an enum in the schema). The
  stored text is each sentence followed by its ids in brackets, as before, and the grounding check reads it as
  before. **Why:** with the ids asked for inside the text, Qwen2.5-VL-7B wrote none: 3 of 3 sentences uncited on
  alert 67 as written (report 6), and 8 of 8 with the per-bin limit (an unstored run). **What stays honest:** the
  list may be **empty**, so a sentence the model leaves uncited is still flagged "not cited"; ids the model writes
  into the text itself are still read and checked. What the schema cannot check, and nothing else does (no second
  model, as decided), is whether a cited frame shows what its sentence says
- **Privacy:** frames are sent only to our own deployment on Modal (above), over HTTPS, never to an outside model
  API; Modal runs the container as Google Cloud would have run the VM. The keys live in `.env`, never in the
  repository

## D-75 · Reports finished, and reports across several cameras · 2026-12-23

OMNI-1400, written before any slice-14 code. Algorithm 6 (§3.5.6, Appendix B.6) as D-74 set it, now with its
spatial term (B.6 **line 6**; the ticket says 7) and its FOV filter (**line 9**) for real. Everything D-74 decided
stays unless it is named here.

- **Sites:** a *site* is a group of footage sources that watch the same place, set up by hand by an admin through
  the API (no editor page this slice). A member is a **camera or an uploaded video**: the WTS views of OMNI-1404 are
  uploaded videos, so the ticket's "camera" covers both. A site holds one kind only (all cameras or all videos), so
  its members share one clock (below); a source is in at most one site. Each pair of members has an **overlap** in
  [0, 1], set by hand (1 = same view, 0 = unrelated), stored once per pair; a pair with no value is 0. The WTS
  overlaps, and how they were judged, are added here in OMNI-1404
- **The spatial term (line 6):** `spatial(x)` is 1 on the report's own footage, `overlap(own, x)` on another member
  of its site, 0 outside the site. Weights stay 0.5 / 0.3 / 0.2, `N = 12`, at most 2 per 2 s bin (D-74, 18 Dec). A
  report on footage that is in no site is exactly D-74's; re-running reports 7 and 8 unchanged is the check
- **Retrieval on a site (lines 3–4):** the same three searches, each still **one** search, whose filter is "any
  member of the site, within ±R of t on the site's clock" (one clause per member). `K1 = K2 = 50` as before, shared
  by the site's members: not raised per camera, not tuned
- **The FOV filter (line 9):** after the bins, an item is kept only if its footage has overlap > 0 with the report's
  own footage (its own always). Retrieval is already limited to the site, so this drops the members set to 0. It runs
  after the top N, in B.6's order, so a report can keep fewer than 12 frames; the count is stored
- **Where a report starts:** (a) a **confirmed alert**, as before; when the alert's footage is a site member, the
  report is a site report. (b) a **manual incident**, for footage with no forecaster alert (WTS has none): an
  operator or analyst picks a **site**, the **member it is seen from** and a **time**, with an optional one-line
  description, and asks for a report; same background job, same statuses. The member is asked for because B.6's
  incident is `(t, camera_id, …)` and the spatial term is measured from it; the page proposes the site's first
  member. `Q_text` of a manual incident is its description, else the fixed template from the site's domain
  ("traffic footage of an incident"), no model, as D-74. A report has an alert or a manual incident, never both;
  the manual incident (site, member, time, description, who) is stored with the report
- **Time across members:** members of one site share **one clock**. Cameras: the frames' wall-clock time
  (`captured_at`), as D-74. Videos: seconds from the video's start **plus the member's offset**, 0 by default: a WTS
  scenario's views are taken as aligned from their start. OMNI-1404 checks this by eye; an offset found is stored on
  the member and written here. The window, `temporal` and the bins (`floor(site time / 2 s)`) use the site clock, so
  two views of the same moment share a bin. Citation ids keep D-74's format and the footage's **own** time
  (`[V12@0:34.5]` is 34.5 s into V12), so a clicked citation opens that video at that moment
- **Every line says which camera:** the ids already name the footage (`C3`, `V12`); the timeline shows the name of
  each cited footage beside its line, the Report page groups the evidence by footage, and the prompt gives each
  frame's footage name with its id and time, so the model can say which view it describes
- **The headline:** the structured answer gets `headline: {text, cite}` before the opening, in the **same** call
  (line 11 stays one call). The instruction: one short line naming what happened, **only from what the cited frames
  show**. The alert's type (or the manual description) is given as a **hint** ("the alert was raised for crime; it
  may be wrong; name an event only if the frames show it"), not as a fact to repeat. If the frames do not show what
  happened, the headline is exactly **"Unclear from the evidence"**, with no ids. `cite` is limited to the report's
  ids by the schema, like every sentence. **Grounding:** the headline is checked like any sentence (uncited →
  flagged), except that one fixed line, which claims nothing. Shown at the top of the report, in the list and in
  the PDF; reports made before it have none
- **Editing and finalising:** on a `done` report only. The **text** may be edited (headline, opening, each
  timeline line), saved as often as needed, then **finalised**. The model's text is kept as it was (`narrative`,
  `timeline`, the headline); the edit is stored beside it, in the same shape, with who edited it last and when.
  The grounding check runs on the edited text too, so an edited sentence without an id is shown "not cited" like a
  model one. Evidence and citations cannot be edited. Finalised (`finalised_at`, `finalised_by`): read-only; the
  API refuses any edit (409) and the page hides Edit
- **Roles (differs from the ticket):** the ticket says "operators and admins edit, viewers only read". There is no
  viewer role (operator, analyst, admin), and reports have been for operators and analysts since D-74, as alert
  review is (D-51). So **operators and analysts** generate, edit and finalise; **admins** read and download only
  (reports open to them read-only from this slice); setting up sites is admin-only
- **The PDF:** made on the server, in the `query` service, by **ReportLab 5.2.0** (BSD licence, pinned with `==`;
  wheels for Python 3.13, no system libraries in the slim image), from the same data `GET /reports/{id}` returns,
  with the evidence thumbnails read from the thumbnails volume `query` already mounts. Contents: the headline, the
  opening line, the timeline with times and footage names, the evidence thumbnails with their citation ids, the
  alert's or manual incident's details, the model with its revision and when it was generated, "not cited" on
  flagged sentences, and "edited by … on …" / "finalised by … on …" when so. An edited report prints the edited
  text and says the model's original is kept in the system. Made on each request, not stored; anyone who may read
  a report may download it
- **Amended 23 Dec (OMNI-1402), the headline as built:**
  - **Written last, shown first:** in the JSON answer the headline comes **after** the timeline (the schema's
    order is the order the model writes in), so it names the event from what it has just described, not before
    looking. It is still shown at the top of the report, in the list and in the PDF
  - **The timeline holds at most one entry per bin** (`maxItems` = the prompt's bins). **Why:** with the headline
    after it, Qwen2.5-VL-7B kept inventing bins on alert 66 (bins 4, 5, 6... of a 3-bin prompt) until the 1,024
    tokens ran out, never reaching the headline, and the report failed "not the dossier asked for" (report 12).
    With the limit the same call ended in 452 tokens. The ids were already limited to the evidence the same way
  - **The hint, as worded:** "An automatic detector raised an alert for: Event coming: crime (surveillance
    footage of a crime). This is only a hint and may be wrong: name an event only if the frames show it." No
    example headline is given, so no event is suggested to the model
  - **Stored:** the headline text with its ids in brackets in `reports.headline` (a new column), its check in
    `generation.headline`; it counts in the grounding summary and in `reporter.tc7`'s "every sentence cited"
- **Amended 23 Dec (OMNI-1403), editing and the PDF as built:**
  - **ReportLab 5.0.1, not 5.2.0:** 5.2.0 (and 5.1.x) require Pillow 13, which would have moved Pillow from 12.3.0
    to 13.0.0 for every service in the workspace (`uv.lock` is shared: the reporter, ingestion and the AI workers
    read images with it). 5.0.1 asks for Pillow ≥ 9, so only ReportLab is added. Pinned `==5.0.1`; the lock was
    made with the containers' uv (0.14), so it changes nothing else
  - **The edit:** the headline, the opening and one text per model timeline entry, in the model's order and with
    its times (an empty text drops that line; entries cannot be added); citations typed in brackets as the model's
    are. Stored in `reports.edited` with each sentence checked by the same code as the model's (the grounding check
    moved to `omnisight_common.reports`, shared by `reporter` and `query`); `edited_by`, `edited_at`; each save
    replaces the previous edit. `finalised_by`, `finalised_at`. The database refuses an edit or a finalisation on
    a report that is not `done`
  - **Where the edit shows:** the Report page, the list's headline and the PDF use the edit; "Show the model's text"
    on the page shows the model's. The grounding summary of `generation` stays the model's
  - **The PDF** uses the evidence **thumbnails** (the small images nginx serves), not the full frames
- **Amended 24 Dec (OMNI-1404), sites as built and the WTS sites:**
  - **Tables:** `sites` (name, kind `camera` or `video`, domain, description), `site_members` (a camera **or** a
    video, its `position` in the site, `offset_s`; a source in at most one site, enforced by unique keys; a camera's
    offset is always 0) and `site_overlaps` (one row per pair, lower member id first, overlap in [0, 1]). API
    `/sites`: admins create, replace the overlaps, set a member's offset and delete; operators, analysts and admins
    read. Members are named by position (1, 2, ...), and overlaps are given between positions
  - **Three WTS scenarios**, each a `video` site in the `traffic` domain, one member per overhead view (made by
    `scripts/wts_sites.py`): `20231006_27_SN19_T1` (4 views), `20230707_25_SY1_T1` (3), `20230929_31_CY5_T1` (4).
    The smallest train scenarios whose captions describe a collision, from three recording days
  - **How the overlaps were set:** the overlap is meant as "how much of the same scene two views see". For a WTS
    scenario the scene that matters is the event, so each view got a **visibility** of it, judged by eye on frames
    at the start of the captioned event and during the collision phase (`docs/evidence/wts/sheet_{scenario}.jpg`): **0.8** the event in full view, **0.5** in
    view but at the frame's edge or partly hidden, **0.2** far in the background. The overlap of two views is the
    **lower** of their two visibilities. No view of the three scenarios misses the event, so no pair is 0 and the
    FOV filter (line 9) drops nothing here; OMNI-1405's tests exercise it
    - SN19: `.12_2` 0.8, `.13_1` 0.5, `.14_1` 0.5, `.11_1` 0.2
    - SY1: `Camera3_2` 0.8, `Camera2_1` 0.5, `Camera4_0` 0.2
    - CY5: `.13_4` 0.8, `.11_1` 0.5, `.12_3` 0.2, `.12_4` 0.2

    Members are listed most visible first, so a manual incident proposes the clearest view. Judged by Claude during
    OMNI-1404 on three frames per view, for Ahmad to check: not a measured field-of-view overlap
  - **Time:** every view of a scenario has the same frame count (2,070, 2,206, 2,151 at 30 fps), and the car meets
    the pedestrian at the same second in each view on the frames above. The views are taken as starting together:
    **every offset is 0**, as D-75 assumed
- **Amended 24 Dec (OMNI-1405), reports across cameras as built:**
  - **Deviation: at most 6 of the 12 from one camera** (`PER_CAMERA = N / 2`, Ahmad's yes on 24 Dec). On a site,
    going down the score order, a frame whose camera already has 6 kept frames is passed over, as a frame whose bin
    already has 2 is (D-74). Off a site there is one camera and no such limit, so a single-camera report is
    unchanged. **Why:** every WTS view keeps about one frame a second, so the incident's own camera (spatial 1)
    had two frames in every 2 s bin, always a little above the others, and took all 12 places: report 17 (site 1,
    camera 1 at 0:46.5) cited one camera of four. With the limit, the same incident (report 18) cites 6 + 6 from
    two cameras
  - **Which cameras fill the other 6 is up to the searches.** Each of the three searches takes its top K (50)
    across the whole site, not per camera, so a camera whose frames match better takes most of them. On report 18
    the two clip searches returned only camera 1, the frame search 37 frames of camera 4, 10 of camera 2 and none
    of camera 3; camera 4 (overlap 0.2) filled the six places, camera 2 (0.5) scored lower (similarity 0.36 against
    1.0). That is Algorithm 6 as written (lines 3-4), kept
  - **Line 9 after the limits:** a camera of overlap 0 can take one of a bin's 2 places (and count
    towards its own 6), and is then removed by line 9, so a report can keep fewer than 12 (Phase A's order: top N, then the FOV
    filter)
  - **A manual incident** is stored on the report (`reports.incident`, JSON: site, member, time, description;
    `alert_id` empty). Its anchor frame, the one the window and `clip_alert` start from, is the site member's
    admitted frame nearest the given time, within R (30 s); none there and the report fails saying so. Its search
    text is the operator's description, else "{domain} footage of an incident"; the domain of footage with none
    (an upload) is its site's
  - **The prompt on a site** names each frame's camera ("[V3256@0:46.0] camera 1, t+0.5 s"), lists the site's
    cameras, says their clocks are aligned and asks each timeline line to say which camera shows it. Off a site
    the prompt is byte for byte the one before this ticket
- **Amended 24 Dec (OMNI-1406), measuring reports across cameras:**
  - **The model's output limit is 2,048 tokens**, not D-74's 1,024: a site report's answer (a camera named in each
    line) reached 843 tokens, and report 19 failed with an answer that was most likely cut off (K-53). An answer
    cut off at the limit now fails saying so. The server's context (16,384) holds it
  - **`reporter.tc7` counts cameras:** a report on a site passes only if its sentences cite frames of at least 2 of
    its cameras (TC-7: "each spanning ≥ 2 overlapping cameras")
  - **SM-6 is read by hand** against WTS's captions and the cited frames, on Phase A's checklist (right cameras, right
    order, claims grounded in the evidence); no second model checks content (D-74)
- **Amended 25 Dec (OMNI-1408), making the reports say what happened; the plan, written before any change:**
  - **Why:** the reports get the cameras and the order right but never name the event (OMNI-1402, OMNI-1406,
    K-54), while report 20, told "a car hits a pedestrian", saw the fall
  - **The test set, fixed now:** alert #67 (UCF-Crime shoplifting), alert #66 (CCD crash), and the three WTS
    incidents of OMNI-1406 with the same rule (camera 1, the middle of the caption's last phase, the description
    "a car and a pedestrian"): SN19 (hit), SY1 (hit, falls, gets up), CY5 (near miss, **no hit**: the control
    against a model that repeats the question). **Before:** reports 13, 14, 21, 22, 23
  - **Pass:** at least 4 of 5 headlines name the event rightly (theft, crash, hit, hit, near miss without a hit),
    no sentence contradicts its own frames, `reporter.tc7` passes, and CY5 does not say the car hit anyone
  - **The steps, in order, stopping at the first that passes:** (1) the incident as a question to check, with the
    possible outcomes listed; (2) sharper frames (896 px) and more of them near the moment; (3) two calls,
    describe each bin by itself first (the deviation D-74 allows); (4) a stronger model. The whole test set after
    each step, each result in `results.md`
  - **Choices made with the plan (Claude's recommendations, 24 Dec):** the manual incidents keep the neutral
    description, so the question does not carry the answer; the outcome list does the work. A step that passes
    is run a second time on all five before it counts, since the model's text changes between runs. "Contradicts
    its own frames" is judged by hand on a sheet of each report's cited frames, one judge (Claude). In step 2 the
    server's image limit (16 a call) and context (16,384 tokens) are raised with the frame size, and more than 12
    frames changes Algorithm 6's N, to be recorded if step 2 is reached
- **Amended 26 Dec (OMNI-1408), the event is a fact, not a question (Ahmad's decision):**
  - **What was tried:** steps 1-3 as planned (`results.md`, OMNI-1408): 3, 1 and 1 of 5. Steps 2 and 3 are
    switched off in the code (`LONG_SIDE = 448`, `TOP_N = 12`, `PER_BIN_NEAR = None`, `TWO_CALLS = False`); N
    stays 12 and the Modal server is back to its committed settings (448 px)
  - **Step 4 not run:** the newest Qwen vision model, Qwen4-35B-A3B (3 Dec), runs only on vLLM's unreleased main
    branch; the newest one a released vLLM (0.35.0) serves is Qwen3.8-27B-FP8, which needs an L40S. Ahmad stopped
    it before the deploy, so nothing was spent, and chose the change below instead
  - **The change:** a report is only ever made on an alert an operator confirmed (the API refuses any other) or on
    an incident an operator reported, so the event is known to be real when the model writes. The prompt now says
    so ("This is confirmed: treat it as a fact. Your job is to show it in the frames.") and lists the domain's
    outcomes **without "nothing"**; "unclear" stays. On an alert the hint adds ", and an operator confirmed it".
    `EVENT_CONFIRMED = True` in `narrative.py`; step 1's question is kept, off. This reverses the 18 Dec choice
    (above) of giving the alert type only as a hint
  - **The test set changed with it:** the WTS incidents carry what an operator would write, "a car hits a
    pedestrian" (SN19, SY1) and "a car nearly hits a pedestrian" (CY5); CY5 is now the control against a model
    that turns a near miss into a hit
  - **Risk:** the model can now write the event where its frames do not show it; the citations and the operator's
    review before finalising are what catch that
