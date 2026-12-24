# Known issues

Problems found and not fixed, with the evidence and when each has to be dealt with. When
one is fixed, move it to the bottom with the date and the result that shows it.

| # | Issue | Affects | Found | Must be dealt with by |
|---|---|---|---|---|
| K-3 | `/thumbs/` and `/media/` served without a token | NFR-7 | OMNI-307/308 | Before the demo |
| K-4 | Gate cannot tell camera motion from scene motion | FR-1b, SM-2/SM-3 on CCD | OMNI-318 | Slice 7 (moved 2026-10-09: when kept frames are encoded) |
| K-6 | Re-gate takes 1.4-2.0 s, grows with length | OMNI-310 target | OMNI-310 | When long recordings are used |
| K-7 | Publishing costs 12-15 ms per frame | Upload throughput, K-1 | OMNI-311 | With K-1 |
| K-8 | Storage grows about 7.7 GB per camera per day, nothing prunes | Disk | OMNI-312 | Slice 16 (retention) |
| K-9 | Failure cases not tested | NFR-5 | OMNI-311/313/319 | Before the final NFR-5 claim |
| K-10 | Small items | - | various | Any time |
| K-13 | A stalled stream still delivers late bursts of old frames: `offline` after about 30 s, not 10, and the frame age shown is too young (the flicker back to `live` is fixed, D-17) | FR-9 (honest tile state) | OMNI-504 | Before the demo (moved 2026-10-04: not dealt with in slice 5) |
| K-16 | Ten camera starts at once: five fail with "timeout" | Resume after a restart (D-15), starting a wall | OMNI-506 | When it is seen again (not reproduced 2026-10-04) |
| K-17 | The wall's layout went back to 3x3 by itself, without a reload | FR-9 (the wall), OMNI-512 | OMNI-509 | When it is seen again (hidden by OMNI-512, cause unknown) |
| K-19 | A test run left a live worker running in ingestion for a camera that no longer exists | CPU for everything else (the dataset load), test isolation | OMNI-608 | Any time |
| K-20 | UCA-timed UCF-Crime windows are wrong twice as often as official ones, mostly by containing the event | SM-2, SM-4 (the surveillance forecaster's training data) | OMNI-609 | Slice 9, before training |
| K-21 | About 1.05 GB of frame and thumbnail files on disk have no segment row, so the dashboard's storage does not count them; playback copies (22.7 MB) are not counted either | FR-9 (storage in use), K-8 | OMNI-610 | Slice 16 (retention) |
| K-23 | On VIRAT the gate keeps almost only heartbeats: 4 of 9 demo videos kept no frame for motion (a fifth kept 3), though all have annotated events | FR-1b, FR-4 (what search can find), SM-1 | OMNI-702 | Slice 8, before SM-1 |
| K-24 | Deleting or re-gating a video leaves its old frames' points in `frame_vectors` | Disk, and a search slot: since OMNI-707 search drops them, so a query can return fewer than `k` | OMNI-705 | Slice 16 (retention deletes videos) |
| K-26 | After ai_workers sits idle for a while, the first search waits for SigLIP 2's weights to be read back from disk: over 30 s (a 503 at query's timeout), then 9 s, then about 2 s | NFR-2 on this laptop | OMNI-707 | OMNI-714 (NFR-2) |
| K-25 | This laptop encodes about 9 s a frame, so the embed queue cannot keep up: 34,769 admitted frames to backfill (UCF-Crime's 30,701 alone about 77 h), and a running camera's frames queue faster than they are encoded | FR-2 locally (D-31), CPU for every other measurement while it runs | OMNI-705 | When the hand-check frames are needed (D-35: not this sprint) |
| K-27 (fixed 2026-11-01) | `frame_vectors` held 44 of the product's 1,039 VIRAT frames, while `clip_vectors` holds all 1,039, so fused search on the product would rank most frames by clip alone | FR-4, the demo, OMNI-714's NFR-2 | OMNI-710 | Before OMNI-711's fused search is shown |
| K-28 (fixed 2026-11-01) | Collecting `scripts/tests/test_encode_virat_archive.py` sets `RABBITMQ_USER=unused` for the whole pytest run: a full `uv run pytest` gets 25 failed and 26 errors, every one a RabbitMQ login refused | Trust in the suite; OMNI-717's green run | OMNI-708, found in OMNI-710 | Before OMNI-717 |
| K-29 | A camera keeps admitted frames, never a video, so a camera search result opens a still frame and cannot play at that second | OMNI-712's playback line, for cameras | OMNI-712 | Ahmad's call: a recording is a new piece of ingestion |
| K-31 | The embed worker adds up to about 1.5 s around each batch, and one GPU at 108 ms a frame holds about 9 frames a second: 10 cameras at `cam05`'s 1.3 a second would be about 13 | NFR-1's margin, NFR-4 with search | OMNI-714 | Before NFR-1 is judged with several cameras |
| K-30 | SM-1 fails: after D-40 fused is 76.0% against 85%, with no lift on action queries (60.0%, frame only 60.0%). The clip list adds nothing on actions | SM-1, TC-4's pass, the Definition of done, the clip vectors slice 10 trains on | OMNI-713 | Ahmad and the supervisor, before slice 9 pins anything on the clip encoder |
| K-32 | 7 of the 9 VIRAT videos on the stack have no playback copy: they are MPEG-4 Part 2, which Chrome does not play, so the player stays grey and a search result cannot be watched | FR-4 on the screen (jump to that second), the demo | OMNI-X02 | Before the demo: make the missing playback copies |
| K-33 (fixed 2026-11-06) | Going back from the player to the Search page showed an empty page: the query, filters and results were not kept. Fixed: the search is kept in the page's URL and runs again on coming back; the player shows *← Search results* when opened from a result. Seen in Chrome: same query, filter and 16 results after the round trip | FR-4 on the screen (D-43) | OMNI-X03 | Ahmad asked for it the same day |
| K-34 | After restarting several services at once, nginx sent `/api` to **ingestion**: it resolves `query`'s address once, at its own start, and the restarted containers took each other's addresses | Every API call through nginx, until nginx is restarted | OMNI-908 | Any time; until then, restart nginx after restarting `query` |
| K-35 | CCD's crash and normal clips are told apart from the first half-second, before anything happens, probably by their source (crashes from dashcam videos online, normals from BDD100K), not by what leads to a crash. X16 (OMNI-904's model, full train split): validation AUC 1.0000, and every crash window warned at its first grid point, a lead time of 3.49 s, exactly the ceiling | SM-3 (lead time would measure the source), CCD's SM-2 numbers | OMNI-904, confirmed in X16 | OMNI-906, before SM-3 is claimed |
| K-36 | UCF-Crime's "something is coming" may also be recognised from the scene, not from a lead-up: the joint PFM's validation AUC is about 0.95 after one epoch and never rises; its warnings come at the start of the window (lead 27.9 s, ceiling 28.4 s), 30-60 s before the event; and its `Δt` is worse than always answering the mean (13.1 against 11.7 s). The softer form of K-35 that D-57 named | SM-3 and TC-5's lead time on UCF-Crime, the "forecasting" claim, D-57's timeline | OMNI-905 | **Confirmed on held-out (OMNI-906):** the first vector alone gives the same AUC (0.921 / 0.918) and lead (23.2 / 23.0 s), and `p(event)` falls slightly as the event nears. Future work (D-57): train without the scene (differences between consecutive vectors, or per-camera normalisation) **OMNI-914:** with the scene removed from the input (D-61) `p(event)` rises toward the event on held-out (+0.055; v1 about -0.04) and CCD goes from 0.44 to 0.99 on crashes, but UCF-Crime's AUC falls to 0.63 and top-3 to 22.5%: most of v1's score was the place |
| K-37 | OMNI-911's ticket raises a model alert when `max(p) ≥ θ_d` (D-59's rule), but D-65's `θ_d` is fitted on `1 − p(Normal)`. The served run `pfm-v5a-s1-e14` has CCD `θ` = 0.058: for a two-class head `max(p)` is always ≥ 0.5, so that rule would alert on every CCD second. Its `run.json` names the rule (`warning_rule`: `1 - p(Normal) >= theta`). `pfm_heldout.py`'s older lines (cell 3's first line, the figure's CCD lead times) still use D-59's rule; cell 5 and `pfm_measures.py` use D-65's | FR-5 (the alerts), OMNI-910/911 | OMNI-X22 | OMNI-911, before the scorer raises an alert |
| K-38 | Clip windows cannot test the rise rule fairly (D-67): a crime window is often shortened (too little footage before the event), and one under 15 s can never warn by the rise: 70 of 206 held-out crime windows against 22 of 300 normal ones (validation 52 of 114 against 8 of 240). Normal windows are full length and get more chances to jump, so the rise's per-window AUC is 0.40, below chance. A live camera always has 20 s of history | Whether the rise rule could help on live cameras (OMNI-911 keeps the level line) | OMNI-X24 | After the sprint, if live alerts are measured: the rise on continuous camera scores |
| K-39 | One lead-up can raise two model alerts: a run of warning seconds ends at the first point under `θ` (D-69), so a short dip splits it. `Shoplifting027`: alerts at 15.6 s and 18.7 s, the dip at 16-17 s (0.52, 0.58 against 0.6281) | An operator sees the same event twice (FR-5, FR-6) | OMNI-911 | Slice 12's cascade, or a run that ends only after a few seconds under `θ` |
| K-40 | The video player's back link always reads "← Search results", also when the player was opened from an alert (OMNI-909) | Small: the operator goes back to search, not to the alert | OMNI-909 | When the player is next touched: the link follows where it was opened from |
| K-41 | The flat-line check compares a float with 0.60 exactly (`flat <= FLAT_LINE_MAX`, `train_pfm.validation`), so a flat-line that is 0.60 in exact arithmetic can come out as `0.6000000000000001` and fail. Seen in OMNI-1102's dry run (the transfer arm, 4 validation videos, 2 epochs): no `best.pt`. On a full validation set an exact 0.60 is unlikely | Which epoch becomes `best.pt` (D-65, D-71), only at exactly 0.60 | OMNI-1102 | Before OMNI-1103 trains, if Ahmad wants it closed: compare with a small tolerance (a rule change, so a line in D-71 first) |
| K-42 | On the 10% slice both SM-5 arms spend much of training scoring a window's far seconds above its close ones: validation within-window AUC 0.00-0.02 in scratch's first epochs, and 0.07-0.31 for transfer from epoch 30 on. The epoch rule then picks transfer's first epochs (4 on every seed). Probable cause, not verified: event windows are mostly cut short (73% of all train, 80% of the slice) and normal ones mostly not (29%), so a short sequence, as at a window's start, says "event" (the K-38 kind). Transfer's lift is in the within-window AUC only; per-window AUC, AP and pooled AUC favour scratch  **Held-out (OMNI-1104):** scratch's within-window AUC is 0.36-0.43, below chance, so SM-5's +68.3% is large partly because scratch is poor | How SM-5's lift is read (D-71), TC-5 | OMNI-1103 | OMNI-1104 reports every measure beside the lift; after the sprint, a run with sequence length taken out (e.g. equal-length windows) |
| K-43 | Changing a camera's setting does not re-tag what is already stored: each clip vector keeps the setting it was encoded with (`embed_jobs`), and the scorer picks the footage's head from one stored vector's tag (`scorer.py`), so footage with vectors from before and after the change can be scored with the old head. The alert's setting on the page is worked out when it is read (the camera's current setting), so an older alert shows the new one | FR-5 after an admin edits a setting (OMNI-1106); the demo cameras are never edited | OMNI-1106 | When settings are edited on live cameras: store the setting on the alert when it is raised, and score by the newest vector's tag |
| K-44 | No `.dockerignore`: every image build sends the whole repo to Docker, about 7 GB (`models/` 5.6 GB, `.venv` 1.6 GB), so one build takes over 10 minutes | Build time for every service built from the repo root; not the running system | OMNI-1502 | Any time: a `.dockerignore` (a shared file, so agreed with Ahmad first). `mcp` has its own since OMNI-1502 |
| K-45 | Since a Docker Desktop restart, Python MCP clients on the host hang on `https://localhost/mcp`: `localhost` resolves to `::1` first and that connection never answers; `https://127.0.0.1/mcp` answers in 40 ms | Agents on this laptop (OMNI-1505's test agent, the demo) | OMNI-1503 | OMNI-1505: use `127.0.0.1`, or find why the IPv6 port stopped answering |
| K-46 | Docker Desktop on this laptop stopped or hung by itself four times between 16 and 20 Dec (the engine's pipe gone, or `docker ps` not answering); after the restart on 20 Dec it had **3.7 GiB** of memory, not the 7.6 GiB in CLAUDE.md, and ai_workers took about 4 minutes to load its models | Every measurement on the stack (the machine's stated conditions), and a lost run when it stops | OMNI-1503 | Ahmad and Cyrine: check Docker Desktop's resource settings (memory) before the next measured run; record the memory in each entry until then |
| K-47 | On Cyrine's laptop `uv run pytest` has 4 failures, all in `services/ingestion/tests/test_playback.py`: the tests call `ffmpeg`, which is not installed on this Windows machine (`FileNotFoundError`). 981 others pass | None on the running system (ffmpeg is in the ingestion image); the "pytest passes" check on this laptop | OMNI-1506 | Install ffmpeg on the laptop (on the PATH), or have those tests skip when it is missing (ingestion's tests, not slice 15's) |
| K-48 | A report's evidence on a real camera comes from frame vectors only: a real camera gets no clip vectors on this laptop (D-32), so Algorithm 6's two clip searches (InternVideo2's text, the alert frame's clip vector) find nothing. Seen on the stack (OMNI-1303, alert 14, camera 2456): 113 frame vectors, 0 clip vectors; the frame search found 50, the clip searches 0 | FR-7 on live cameras (B.6 line 4 runs with one of its three searches) | OMNI-1303 | When cameras get clip vectors on a GPU (OMNI-X04, Modal next week); stored videos and replay clips have both |
| K-50 | A report asked for while the Modal endpoint is scaled to zero fails at once: Modal answers **503 "no upstreams available"** while the container starts (about 80 s on 23 Dec, polled every 15 s) instead of holding the request, and the reporter does not retry. Reports 9 and 10 failed this way; "Try again" after the start works. D-74's "waits long: a cold start loads the weights" is not what happens | FR-7 (the first report after 10 idle minutes fails), the cold-start time never measured | OMNI-1402 | Before the demo: retry a 503 for a few minutes in the reporter, or keep one container warm (D-74's `min_containers=1`) |
| K-51 | The 11 WTS views (videos 3248-3258) are **traffic** footage tagged `surveillance`: an added video takes its domain from its `dataset_manifest` row (`add_from_drive.py --clip`), WTS has none, so the default stays. Their 1,100 points in both collections carry `domain = surveillance`; their sites say `traffic` (D-75) | Search's domain filter shows them as surveillance; the forecaster, if run on them, reads them with the surveillance head. Reports are not affected (the reporter filters by footage, and a site report takes its domain from the site) | OMNI-1404 | When WTS is used beyond reports: a `--domain` on `add_from_drive.py`, or the domain taken from the video's site |
| K-52 | The model can file a timeline line under the wrong bin: on report 18 it put the frames of 0:49, 0:59 and 1:00 under the bin after their own (the last under the 1:08 bin). The citation ids are real frames, so the check passes, but the entry's time is its bin's (the timeline shows 1:08 for a line citing 1:00) | FR-7 (a line's time can be a few seconds off; its citation is right) | OMNI-1405 | When a line's citations all fall in one other bin, take its time from them; or only in the write-up |
| K-53 (limit raised 2026-12-24) | A site report can fail with "the vision-language model's answer is not the dossier asked for": report 19 (site 2, from the form) did; "Try again" (report 20) worked. The answer is not stored, so the cause is not proven; report 20's used 843 of the 1,024 output tokens (`VLM_MAX_TOKENS`), and a site prompt asks for a camera in every line, so 19 most likely ran past the limit and was cut off mid-JSON | FR-7 (some site reports fail on the first try), SM-6 runs | OMNI-1405 | Done in OMNI-1406: the limit is 2,048 and a cut-off answer now fails saying so (its end is logged); reports 21-23 used 482-713 tokens, none cut off. Close after more site reports run without one |
| K-54 | The reports describe the scene but miss what happened: none of the five that met an event names it (alerts 66 and 67: no crash, no theft, OMNI-1402; WTS reports 21-23: two collisions and a near miss, OMNI-1406), and report 22 says a pedestrian is crossing on frames of him lying in the road. The citation check cannot see this: a wrong sentence citing a real frame passes. Given "a car hits a pedestrian" as the description, the model saw the fall (report 20) | SM-6 (partial), FR-7's usefulness, the poster's report example | OMNI-1406 | Before the demo, as exploration with a fixed rule: a prompt that asks first what changes between the frames, a larger model on Modal, or more frames around the moment. A content check would need a second model (D-74 chose none) |

---

## K-3 · Static routes without a token (NFR-7)

`GET /thumbs/...jpg` and `GET /media/..._playback.mp4` return 200 with no `Authorization`
header. Thumbnail paths are predictable (`/thumbs/{video_id}/{frame_index:06d}.jpg`);
`/media/` exposes whole recordings. Every API route enforces the token (TC-10).
**Fix candidates:** nginx `auth_request` to `query`, or signed short-lived URLs.

## K-4 · Camera motion looks like scene motion

On daylight dash-cam footage (CCD crash) the gate keeps 57%; four clips keep every scoreable
frame. Raising the threshold cuts fixed-camera activity too, so it is not a fix. A design
question for Algorithm 1 (e.g. compensating for global motion) before CCD is loaded at
scale.
**2026-10-09 (OMNI-608):** 67.6% kept on the 30 CCD clips of the hand-check sample (1,014 of
1,500). CCD is no longer loaded at scale (D-26); the full 4,500-clip number is measured on
Colab with the same gate code, in slice 7, where each kept frame starts costing an
embedding. Algorithm 1 stays as written.

## K-6 · Re-gate latency

1.4-2.0 s on a 10 s, 30 fps clip against "about a second"; decode 0.22 s, scoring 0.83 s
(blur 0.57 s). Every re-gate recomputes the threshold-independent part (blur, diff,
per-cell means). **Fix candidate:** store the per-cell means once at extraction, so a
re-gate is a comparison, not a decode.

## K-7 · Publish cost

One confirm per message: 3.5-4.4 s for 300 frames, 21.8-27.0 s for 1,800; a 10-minute 30 fps
recording would take about 4 minutes (extrapolated). **Fix candidate:** asynchronous or
batched confirms.

## K-8 · Storage growth

24.2 KB per admitted frame at 320x240: about 7.7 GB per camera per day in constant motion,
2.1 GB for a static scene; real cameras are larger. Nothing prunes until slice 16.
**2026-09-30 (OMNI-501):** those figures are from 0.2 s sampling (at most about 4.2 stored
frames/s). Every frame is now gated, so a scene in constant motion can store up to the
feed's own rate (15/s on the simulator), about 3.5 times as much; `cam05` stored 3.1-3.3/s.
Not measured per day.

## K-9 · Failure cases not tested

- A stream that stalls without closing (should take the 10 s read timeout)
- Several cameras dropping at once (what the jitter is for)
- A broker restart during live capture: the worker reconnects to the camera, **not to the
  broker**
- Ingestion crashing part-way through publishing a file; query crashing while an
  extraction waits
- A kill between a JPEG write and the broker's confirm (by construction, not by test)
- A broker freeze longer than the 30 s heartbeat

## K-10 · Small items

- The video archive table wraps Size and Uploaded onto several lines with long names (VIRAT)
  at 1114 px and gets a horizontal scrollbar
- Starting cameras is sequential, about 3.9 s each (37-42 s for ten)
- The playback transcode runs inside the upload request with a 150 s timeout never measured
  against a long recording
- The frontend dev server on port 3000 cannot serve `/media/`; use nginx at
  `https://localhost`
- `scripts/measure_concurrent_feeds.py` still speaks of sampled frames and reads only the
  file queue's depth; to be brought up to date when it is rerun (OMNI-509).
  `measure_capture_latency.py` was updated in OMNI-502, apart from its TC-1 live line, which
  says "frames gated" for what are stored (admitted) rows
- The camera screen does not show the new gate counters (`gated`, `admitted`, `discarded`);
  they are in `GET /cameras/{id}/stats` only
- The frontend dev server in Docker does not see file changes on this Windows machine (a new
  page folder answered 404, an edited component stayed old) until `docker compose restart
  frontend` (OMNI-506)
- A wall in a hidden Chrome window (minimised or covered) stops polling, as designed, so a
  measurement "with the wall open" needs the window visible; the NFR-4 runs now record the
  tab's visibility every second (2026-10-03)
- nginx resolves `query` and `frontend` once, when it starts. Restarting them together can
  swap their container addresses, and nginx then answers 502 for everything until it is
  restarted too (`docker compose restart nginx`; seen 2026-10-02, OMNI-507)

---

## K-13 · A stalled stream delivers late bursts of old frames

With the simulator paused (`docker compose pause mediamtx`) the worker kept receiving frames:
1 about 13 s after the pause command and 9 about 23 s after, then nothing (`GET /workers`,
every 0.5 s; the pause command itself took 3.5 s). They arrive in step with the 10 s read
timeout: in both acceptance runs the camera read `live` again at 10.5-10.6 s and 20.5-20.6 s
after the pause and went `offline` at 30.6-30.8 s, instead of about 10 s. They can only be
frames from before the pause (the source is frozen), released late; why exactly at the
timeouts (OpenCV/FFmpeg flushing buffered data when the read is interrupted is the likely
reading) is not established. The worker stamps a frame when it arrives, so each burst
rewrites the preview and the camera reads `live` for about 3 s. `frozen` itself came on time
(3.1-3.2 s after the last frame). The state follows the rule as the ticket wrote it ("a
frame arrived in the last 3 s"). Seen with `docker compose pause`; a real network stall may
or may not behave the same, not tested.
**Fix candidates:** leave `frozen` only after frames arrive steadily again (for example at
least a second's worth within a second), not on one frame; or stamp a frame with the
stream's own timestamp instead of its arrival time, so late frames read as old.

**2026-10-02 (OMNI-507, D-17), half fixed:** `live` now needs frames arriving steadily, so a
burst no longer reads as live: paused, the camera read `frozen` at 2.4 s and nothing else
until `offline`, and on the wall nine tiles went Live, Frozen, Offline with no Live between.
**Still open:** `offline` still comes about 30 s after the pause, not about 10 s, because
each burst restarts the read timeout; and the age a tile shows ("last frame 11 s ago") counts
from when the late frames *arrived*, not from when they were captured, so it understates how
old the picture is. Both are the second fix candidate above (stamp frames by the stream's own
time, or treat a worker that is not receiving for a read timeout as lost).

## K-44 · Every image build sends about 7 GB to Docker

2026-12-16, OMNI-1502: `docker compose up -d --build mcp` ran past 10 minutes, most of it sending the
build context. Seven services build with `context: .` (the repo root), and the repo has no `.dockerignore`,
so each build sends everything: `models/` 5.6 GB and `.venv` 1.6 GB, plus `.git` and `data/`. The
Dockerfiles copy only `pyproject.toml`, `uv.lock` and `services/`; the models reach `ai_workers` through a
volume (`./models/pretrained`), not the image. So nothing the images need would be lost.
**Fix candidate:** a `.dockerignore` at the root listing `.venv`, `models`, `data`, `.git`, `docs` and
`frontend` (the frontend builds from its own context). Not measured. It is a shared file outside slice 15,
so Ahmad agrees first.
**2026-12-16, OMNI-1502:** the `mcp` image has its own `services/mcp/Dockerfile.dockerignore` (Docker reads it only
for that Dockerfile; inside slice 15's folder): its context went from about 7 GB to 2.45 MB and the build took about
a minute. The other images are unchanged.

## K-45 · `https://localhost/mcp` hangs from the host, `127.0.0.1` does not

2026-12-17, OMNI-1503: after Docker Desktop was restarted, FastMCP's client on the host timed out connecting to
`https://localhost/mcp` ("Timed out while waiting for response"), and nginx logged no request. `curl -v` showed
`localhost` resolving to `::1` and `127.0.0.1` and the connection closing; the same POST to `https://127.0.0.1/mcp`
answered 200 in 40 ms, and from inside the `mcp` container in 0.37 s. The browser and httpx calls to
`https://localhost/api` kept working, so it seems to be the IPv6 connection only. Cause not found.
**Fix candidates:** use `127.0.0.1` in the test agent (done for OMNI-1503's run); or find why Docker's `::1`
forwarding stopped answering (another Docker restart may clear it).

## K-46 · Docker Desktop stops by itself, and came back with less memory

2026-12-16 to 2026-12-20 (OMNI-1502 to OMNI-1505): four times the engine either stopped (`docker ps`: "cannot find
the file specified" for `dockerDesktopLinuxEngine`) or hung (`docker ps` gave nothing within 20 s); each time Docker
Desktop was started again and the stack came back by itself. After the restart on 20 Dec, `docker info` gave
`MemTotal` 3,996,778,496 bytes (3.7 GiB) and 8 CPUs; CLAUDE.md records 7.6 GiB. ai_workers then used 1.8 GiB at
rest, warmed the frame encoder for 122 s and loaded the box detector in 110 s, and the first two TC-8 runs failed
their search while it loaded (`docs/results.md`, OMNI-1505). No `.wslconfig` in the user folder. Cause not found;
Docker Desktop's settings were not changed (they are the user's).

## K-47 · The playback tests fail on a machine without ffmpeg

2026-12-20, OMNI-1506: the full suite on `slice-15-mcp` (which is also what `main` becomes when it is merged, a fast-forward): 981 passed, 18 skipped, 4 failed in 6 min 32 s. All 4 are `test_playback.py` (OMNI-308: H.264 copy, no part file left, a rerun overwrites), each with `FileNotFoundError: [WinError 2]` from starting `ffmpeg`; `which ffmpeg` finds nothing on this laptop. Not run inside the ingestion container (it has ffmpeg) because its image has no pytest. The same 4 failed earlier in the sprint.

## K-28 · One test file's placeholder login breaks every later RabbitMQ test

2026-10-30, found in OMNI-710. `load_gate` (`scripts/encode_virat_archive.py`, OMNI-708) sets
`RABBITMQ_USER` and `RABBITMQ_PASSWORD` to `unused` so ingestion's settings load on Colab. Its
test file calls it at import, so pytest's collection leaves those values in the environment
and later tests log in with them. Evidence: `test_publisher.py` alone, 6 passed; with that file
first, 5 failed and 6 errors. Full suite, twice: 25 failed, 551 passed, 1 skipped, 26 errors, in
`test_embed_worker.py`, `test_publisher.py`, `test_embeddings.py` and `test_segment_consumer.py`.
Without that file: 569 passed, 1 skipped. OMNI-708 and OMNI-709 ran `scripts/tests` alone, so
neither saw it.
**Fix candidate, not tried:** in the test file, call `load_gate` under a fixture that restores
the environment, or have `load_gate` remove the placeholders after the settings load.
**Fixed 2026-11-01 (OMNI-717):** the test file puts the two variables back after `load_gate`. Full suite: 653 passed, 1 skipped,
8 deselected, 7 min 21 s.

## K-27 · The product's frame vectors are behind its clip vectors

2026-10-30, OMNI-710. `GET /embeddings/status`: `clips_embedded` 1,039, `frames_embedded` 44
(video 3226; D-35 proved OMNI-705 on one video). Algorithm 3 gives a missing rank ∞, so the
other 995 frames can only match through the clip list, and `mode=frame` can only return video
3226. SM-1 is not affected: it runs on the Colab archive.
**Fix candidates, neither tried:** import the frame vectors from the same
`embeddings/product/{video_id}.npz` (they agree with the laptop's at cosine 0.999979 or better
on 44 of 44, OMNI-708), which takes seconds; or D-35's backfill, about 2.5 h on this CPU.
**Seen 2026-10-30 (OMNI-711):** fused *a van parked next to a fence*, k 5, returned 5 frames of
video 3226, the only video in the frame list, ahead of the other 8 videos.
**Seen 2026-10-31 (OMNI-712, D-39):** with search per video, the other 8 videos have Action only:
their Scene answers *nothing indexed*, and Combined ranks by clip alone.
**Fixed 2026-11-01 (after OMNI-716):** `scripts/import_frame_vectors.py` imported the frame vectors of the other 8 videos from
`embeddings/product/` (995 stored, video 3226's 44 left as they were): `frame_vectors` now holds all 1,039 product frames, as `clip_vectors`
does. Seen on video 3231, *a person closing the trunk of a car*: Scene's top 5 include 108.7, 109.7 and 110.7 s, inside the annotated
closing-trunk event (89.5-119.9 s); Action's top 5 (27, 2, 1, 16, 17 s) are outside it. **But looking at the frames (87-93 s), the trunk is
open at 87 and 89 s and closed by 91 s: the closing is at about 89-91 s, a car about 200 px wide in the top right of 1920 x 1080. The
annotation's box stays on the parked car for the whole 30 s, so 108-111 s is inside the label but shows nothing happening. SM-1's answer
rule (a frame inside the event) is therefore generous for this type.**

## K-34 · nginx keeps `query`'s old address after a restart

2026-11-23, OMNI-908: after `docker compose restart ingestion consumer consumer-live query`, every call to
`https://localhost/api/...` answered from ingestion (`/api/openapi.json` listed `/extract/file`, `/workers`...;
`POST /api/auth/login` 404), while `http://localhost:8000/auth/login` (query's own port) answered 401 as it should.
nginx's `proxy_pass http://query:8000` resolves the name once, when nginx starts; the restarted containers got new
addresses and ingestion took query's old one. `docker compose restart nginx` fixed it at once. OMNI-907's single
restart of `query` did not show it (it kept its address).
**Fix candidates:** Docker's resolver in nginx (`resolver 127.0.0.11 valid=10s;` and the upstream in a variable,
so the name is looked up again); or restart nginx whenever `query` or `frontend` is restarted.

## K-32 · Most VIRAT videos cannot be played in the browser

2026-11-05, found in OMNI-X02's screen check. Video 3230 (`VIRAT_S_040000_06`) gave `MEDIA_ERR_SRC_NOT_SUPPORTED` in
Chrome: the player stays grey and a picked result's second cannot be seen. `ffprobe`: `mpeg4`, Simple Profile (MPEG-4
Part 2), as CCD. `videos.playback_path` is set for 3226 and 3231 only; 3227-3230 and 3232-3234 have none, so
`/media/` serves the original. Over all 69 dataset videos on the stack, 32 have a copy. **Not checked:** why these 7
got none, nor which of the other 30 without a copy are already H.264 (those need none). **Fix candidate, not tried:**
make the missing H.264 copies (D-7's transcode) for every video whose `playback_path` is empty and whose codec is not
H.264.

## K-31 · The embed worker's added time, and one GPU's limit

2026-10-31, OMNI-714 (`results.md`). With a 108 ms encode, the step from batch closed to upsert took p50 0.52 s and up
to 1.54 s. `_while_serviced` only checks that the encode is done between calls of `process_data_events(time_limit=1.0)`.
NFR-1 still passes, at 3.35 s. **Not measured:** several cameras. At OMNI-706's L4 speed one GPU holds about 9 frames
a second, so 10 cameras like `cam05` (about 1.3 a second on average) are by arithmetic above it, and their queue would
grow. **Fix candidates, not tried:** a shorter service interval; more than one GPU worker.

## K-30 · SM-1 fails, and fusion lowers action recall

2026-10-31, OMNI-713 (`results.md`). Recall@5 over the VIRAT archive: frame only 74.0%, clip only 46.0%,
fused 60.0%, fused at 0.5 / 0.5 68.0%; action queries 60.0%, 32.0%, 32.0%, 44.0%. In all 50 queries every
fused hit comes from the heavier list: Algorithm 3 is followed as written, but with `k0` 60, `K` 5 and
lists that hardly overlap, any weight above 0.516 takes the whole top 5.
**Also affected:** TC-4's pass (OMNI-715) needs the same 85%; the Definition of done says an action query
ranks better fused than frame only; Combined is the screen's default and measures below Scene.
**Not changed:** the default, the weights, `K` and the queries. Nothing may be chosen on this set; it has
been seen, so a change needs another query set to be judged on.
**D-40, 2026-10-31:** weights chosen on a separate tuning set. No setting beat frame only on action queries,
so the lift stays unmet with the two pinned models. On SM-1's queries: fused 76.0% (was 60.0%), frame only
74.0%; actions 60.0% (was 32.0%), no lift; scenes 92.0%. Still a fail on both parts. Combined is now no longer
below Scene. TC-4's pass and the Definition of done's lift are still not reachable with these numbers.

## K-24 · Old points left behind by a deleted or re-gated video

2026-10-28, OMNI-705. A point's id is its segment id (D-29). Deleting a video deletes its
segments (cascade) but nothing removes their points from Qdrant; a re-gate replaces a
video's segments with new ones (new ids) and the old ids' points stay. An old embed job
still in the queue can even write one after the re-gate. `GET /embeddings/status` does not
count them (it counts frames whose id has a point, D-34), but a search over `frame_vectors`
would return them, pointing at a frame that is gone.
**Fix candidates:** search drops hits whose segment id is not in `segments` (one indexed
query per page of hits); and/or delete a video's points by `video_id` when it is deleted or
re-gated. The first is needed anyway because of the queued-job race.
**2026-10-28, OMNI-707: the first is done.** `GET /search` drops a hit whose segment is gone
or no longer admitted, counts it in `dropped` and logs it (tested). The points stay, and each
takes a place in the top `k`, so such a query returns fewer than `k`. Deleting a video's
points with the video is left for slice 16, where retention deletes videos in bulk.

## K-26 · The first search after ai_workers sits idle is slow

2026-10-28, OMNI-707. ai_workers had been idle about 2 h (its embed queue empty). The first
search's text encode then ran past query's 30 s timeout (`ai_workers_timeout_s`), and query
answered 503 *the text encoder (ai_workers) is unreachable*, as designed. The same query
again took 9.0 s to encode, the next queries about 2 s (`results.md`, OMNI-707). SigLIP 2's
weights are memory-mapped (D-30); after a long idle on this 7.6 GiB machine they are no
longer in memory and are read back from disk on use, the same cost OMNI-704 saw before its
startup warm-up existed. Not seen on a GPU machine with the weights in GPU memory.
**Fix candidates, none tried:** a periodic keep-warm text encode in ai_workers; or load the
weights into memory instead of mapping them (about 4 GiB held, D-32's budget allows it).
Measure first in OMNI-714, where NFR-2 is judged.
**Measured 2026-10-31 (OMNI-714):** after tens of minutes idle (not timed), one fused query took 2.36 s, under NFR-2's 3 s.
The 30 s did not appear, but the idle was shorter than the 2 h that showed it, so this stays open.
**Seen again 2026-11-01 (OMNI-715):** the first query after the stack was started took a 10.7 s text encode (SigLIP 2),
then about 1.3-1.7 s uncached; that one query made TC-4's slowest 10.9 s, over its 3 s. Still open.

## K-25 · The embed queue cannot keep up on this laptop

2026-10-28, OMNI-705. SigLIP 2 takes about 9 s a frame on this CPU, batch 1 or 8
(`results.md`, OMNI-704). When the backfill started the stack held **34,769 admitted
frames** with no vector: VIRAT 1,039, CCD 1,014, live (2 disabled cameras) 2,015,
**UCF-Crime 30,701**. That is about 87 h of encoding with the CPU fully busy, which would
also distort NFR-1/NFR-2's local timings (OMNI-714). The ticket's "about 2.5 h" counted
VIRAT only. A running camera admits frames faster than one per 9 s, so its backlog only
grows while it runs. Expected on a machine with no GPU (D-31); recorded so the numbers are
not a surprise. The backfill queues VIRAT first, then CCD, other uploads, live, and
UCF-Crime last (`scripts/backfill_embeddings.py --only`).
**Options:** let the laptop run UCF-Crime's frames over several days, or encode the
product's UCF-Crime frames on Colab's GPU with the same code and import the points (the
D-32 pattern for clip vectors). **Decided 2026-10-28 (D-35):** neither for now; OMNI-705
is proved on one video, and only VIRAT is queued, when search needs it.
**Seen again 2026-11-14 (frontend redesign, not measured):** after a live camera had run, `ai-workers` sat at
about 420% CPU encoding its frames (8 frames in about 110 s); a search with a new sentence waited more than 25 s
for its text vector, while a sentence searched before (cached) answered in 1-2 s. The search screen was not the cause.

## K-23 · On VIRAT the gate keeps almost only heartbeats

2026-10-18, OMNI-702 (`results.md`). Loading the 9 VIRAT demo videos, Algorithm 1 kept 1,039
of 23,057 frames (4.5%): 248 for motion, 791 heartbeats [corrected 2026-10-29: was 949 / 701,
a mis-added total in `results.md`]. **4 of the 9 kept no frame for
motion at all** (scenes 0002, 0100, 0101, 0400; 0502 kept 3), though every video has
annotated VIRAT events (2-12 each: people walking, getting in and out of vehicles). VIRAT's
cameras are far away and still; the people are a few dozen pixels in a 1280x720 or
1920x1080 frame, which probably does not move enough of an 8x8 grid cell to pass the
threshold. Not measured against the annotations yet. Why it matters: search (FR-4) can only
find frames the gate kept, so a short event between two heartbeats (one a second) may have
no frame at all; and SM-1 on Colab runs the same gate first (OMNI-710).
**Fix candidates, none tried:** measure first: the share of VIRAT's annotated event
intervals that contain at least one kept frame, and at least one motion-kept frame (the
annotations give the frames). Then decide with Ahmad: a heartbeat is enough for search, or
the gate's parameters for this kind of camera are a recorded deviation. Never by changing
the defaults to make SM-1 pass.
**Measured 2026-10-30 (OMNI-709, `results.md`), the 275 evaluation videos:** 1,547 of 1,555
annotated events (99.5%) hold an admitted frame, each type 95.5-100%, so no type is out of
search's reach. 339 (21.8%) hold a motion-admitted frame; without carrying (304 of 822), 35 of
733 (4.8%). The heartbeat is what makes events findable. Still open: Ahmad's decision above.

## K-21 · Files on disk that no row accounts for

2026-10-11, during OMNI-610. `storage_gb` sums the videos' `size_bytes` and the frame bytes
of the rows in `segments` (D-28). On the dev stack the rows account for 0.99 GB of frames
and thumbnails, the volumes hold 2.04 GB. The difference is three directories with no row:
`camera-2035` (682 MB frames, 52 MB thumbnails, last written 2026-10-08) and `camera-2291`
(294 MB, 22 MB, 2026-10-09: K-19's stray worker), both cameras deleted, and video `2001`
(1.6 MB, 2026-09-24), deleted. Their rows went (hand cleanups of test runs, a stray
worker's camera removed) but their files did not. Separately, the 30 playback copies
(OMNI-308, 22.7 MB) have no size on the video row, so they are not counted either.
**Fix candidates:** delete the three orphan directories now (by hand, once Ahmad agrees);
have slice 16's retention job remove directories that no row points at; record a playback
copy's size on the video row.

## K-20 · UCA-timed lead-up windows often contain the event

The hand check (OMNI-609, `results.md`) found 5 of 15 UCA-timed UCF-Crime windows wrong
against 2 of 15 official ones; 5 of the 7 Wrongs *end too late* (the event is visible
inside the window: Arrest011, Robbery006, Stealing043 among the UCA ones). The D-21 rule
takes the earliest UCA sentence matching the class's words, and UCA's sentences often
describe the end of an act (police cuffing) or its middle, not its start. UCA times 540 of
the 680 positive UCF-Crime windows, so a forecaster trained on them as they are would partly
learn to recognise events rather than foresee them. The sample is small (intervals overlap:
UCA 42-85% correct, official 62-96%), so the size of the gap is not settled.
**Fix candidates, for slice 9:** train on official-timed windows only, or weight them up;
check more UCA windows by eye before trusting them (the sample code redraws with a new
seed); or move UCA-derived window ends earlier by a margin and measure the effect.
**2026-11-23 (OMNI-901):** fix applied, D-49: every UCA-timed window ends 8 s before the UCA
time (official-only training is impossible: every official-timed window is held-out). 182
UCA events less than 8 s into their video lost their window; 358 per length remain. A fresh
sample of 15 (`datasets/hand_check/uca_recheck.csv`, seed 901) is drawn and waits for the
check by eye; this issue closes or stays open on its result.

## K-19 · A test run left a live worker capturing for a deleted camera

2026-10-09, during OMNI-608: ingestion's `GET /workers` listed a running worker for camera
2291, started at 12:05 (when the query suite had just run against the dev database), with
38,228 frames grabbed; the `cameras` table was empty. It used about 73% of a core in
ingestion and kept the simulator busy, and it slowed the dataset load's extraction (VIRAT
55 ms per frame with it, 39 without). Stopped by hand with `POST /workers/stop`. Likely
source: a query test that reaches the real ingestion (the resume tests in
`test_live_state.py` start workers through `CaptureResumer`); not confirmed. The query tests
now use their own database (K-18), but they still share the one ingestion service.
**Fix candidates:** stop every worker a test started in its teardown; or have the resumer
stop workers whose camera no longer exists.

## K-17 · The wall's layout went back to 3x3 by itself

During the 10-feed NFR-4 run (2026-10-03) the wall had been set to 4x4 with ten tiles; 19 s
into the window it showed 3x3 again, the default, with the page not reloaded (same
navigation, the in-page recorder still running). Nothing in the app shell remounts the page
on a timer. The state is only in the page's memory, so anything that re-creates the page
component resets it; what did here is not known (the Next.js dev server is the first
suspect). OMNI-512's "remember the layout" would hide it without explaining it.
Not seen again in the 10-minute OMNI-510a run (2026-10-03): 4x4 for all 600 samples.
Since OMNI-512 (2026-10-04) the layout is remembered in the browser, so a reset of the page's
state now comes back at the chosen layout: the symptom is hidden, the cause still unknown.

## K-16 · Ten camera starts at once: five fail with "timeout"

Starting the simulator's ten feeds through `POST /cameras/{id}/start` in parallel
(`scripts/wall_cameras.py up`, 2026-10-02): five started (13.6-23.6 s each), five failed after
15.1-15.2 s with "could not start capture: timeout", which is the reachability check before
a start (`LIVE_PROBE_TIMEOUT_S` = 15 s). Run again (the other five already
running), the five started in 7.7-17.7 s. Starting is slow anyway (K-10: about 3.9 s each, sequentially), and ten
streams opened together take longer. This matters for D-15: after an ingestion restart the
resume check starts every camera at once, so with ten cameras some would fail and come back
only on the retry backoff (5 s, then 10 s ...). Measured once; the cause (ingestion's
probes, mediamtx, or the machine) not isolated.
**Fix candidates:** resume a few cameras at a time; or a longer probe timeout when many
starts are in flight.
**2026-10-03 (OMNI-509):** starting two at a time, every one of eleven runs (up to ten
cameras each) started without a single retry. The resume (D-15) still starts them all at once.
**2026-10-04 (OMNI-513, fresh stack):** not seen. Ten starts in parallel all started on the
first try (3.7-16.4 s); ingestion restarted, then killed and started, with ten capturing:
the resume started all ten at once both times, 0 failed attempts, all `live` again in
19.5-22.3 s (`scripts/verify_resume_all.py`). Left open: seen once, cause never isolated.

---

## Fixed

| # | Issue | Affected | Found | Fixed |
|---|---|---|---|---|
| K-1 | Live latency breaks 5 s while a long file is extracted | NFR-1 | OMNI-316 | OMNI-502, 2026-10-01 |
| K-5 | After an ingestion restart, workers do not resume and the camera still reads `connected` | FR-1a | OMNI-312, OMNI-319 | OMNI-504, 2026-10-02 |
| K-15 | The simulator's frame size was written as 320x240; the clips are 640x360 | Stated conditions | 2026-10-02 | OMNI-509, 2026-10-03 |
| K-2 | 10 concurrent feeds not sustained | NFR-4 | OMNI-317 | Resolved by revising NFR-4 to 3 per machine (D-19), 2026-10-03 |
| K-11 | The restart loss check read index gaps as lost frames, and waited for the wrong queue | NFR-5 (the mid-capture check) | OMNI-501 | OMNI-601, 2026-10-07 |
| K-12 | On a live feed every preview poll is a 200: OMNI-506's "mostly 304s on still scenes" could not hold | OMNI-506 acceptance | OMNI-503 | Fixed (reworded): OMNI-602, 2026-10-07 |
| K-18 | `uv run pytest` deleted every video in the dev database | Loaded datasets (OMNI-608) | OMNI-608 | OMNI-608, 2026-10-09 |
| K-14 | A live capture test failed now and then: the frame read on reconnecting was lost if the worker stopped at that instant | Test suite reliability | OMNI-504 | OMNI-701, 2026-10-18 |
| K-22 | The tampered-token test changed a base64 padding bit, so 1 run in 16 it sent a valid token | TC-10's test, suite reliability | OMNI-701 | OMNI-701, 2026-10-18 |

### K-22 · The tampered-token test passed a valid token 1 time in 16 · fixed 2026-10-18

Found in OMNI-701's repeated full runs: run 4 of 5 failed all five
`test_tc10_auth.py::test_tampered_token_returns_401` cases (200 instead of 401). The test
"tampered" a token by changing its last character to `A` (or `B` if it was `A`). An HS256
signature is 32 bytes, 43 base64url characters; the last one carries 2 unused bits, so a
token ending in `A` changed to `B` decodes to the same signature and is still valid. Checked
with PyJWT: 128 of 2,000 tokens ended in `A`, and every one stayed valid after the swap
(about 1 in 16). The token is module-scoped, so all five routes failed together. A test bug,
not an auth hole: the token really was not tampered.
**Fix (OMNI-701):** change a character in the middle of the signature (20 characters in),
which always changes the decoded bytes.
**Result:** `test_tc10_auth.py` 23 passed; full suite 5 runs in a row, all green.

### K-14 · A live capture test failed now and then · fixed 2026-10-18

`test_no_frame_is_lost_or_counted_twice_across_a_reconnection` failed once in a full run
(2026-10-02) and passed 15 times alone and in four full ingestion runs. Likely cause, read
from the code, not reproduced: `_open_stream` grabs a frame to prove the stream works and
leaves it pending; if the worker is stopped before the read loop counts it, `grabbed` ends
one below what the stream delivered, which is what the test compares. The frame is a
fraction of a second's worth at a moment the camera is being stopped anyway.
**Fix candidate:** count the pending frame in `grabbed` where it is grabbed.
**2026-10-09 (OMNI-608):** two other tests in the same file failed once in a full run,
`test_dropping_is_logged_once_per_stretch_and_summarised_not_once_per_frame` and
`test_a_continuing_stretch_of_drops_is_summarised_again_after_the_interval` (the drop
summary log line not seen yet: `assert 0 == 1`); the file passed 53 of 53 on three reruns.
**Corrected 2026-10-10 (OMNI-609): not timing.** They failed in every full run since OMNI-608
and passed alone: OMNI-608's `services/query/tests/conftest.py` ran alembic with the ini file,
and `env.py`'s `fileConfig` disabled every logger already created, `app.live_capture` among
them. Fixed by running alembic without the ini file; full suite 442 passed. Only the first
K-14 test above is the intermittent one.
**2026-10-16 (slice 6 merge):** it failed again in the full run on `master` after the merge,
`assert 75 == 76`, one below as described: 469 passed, 1 failed, 1 skipped. Passed 5 of 5
alone straight after. Second failure in about two weeks of full runs; still not fixed.
**Fix (OMNI-701, 2026-10-18):** the cause was the one read from the code, but the fix
candidate was not enough. Counting the proving frame in `grabbed` where `_open_stream` reads
it moves the failure instead of removing it: the frame is then counted but never decoded,
offered or gated, so `captured` ends one below `grabbed` (tried: `assert 10 == 11` on
`captured`). The frame is lost either way. The fix is in `_read_until_lost`: the loop runs
while a proving frame is pending **or** the worker is not stopped, so that frame is always
taken, counted, decoded and queued; the processing thread already drains the queue on a stop.
**Result:** a new test stops the worker inside the reconnection's proving grab: it failed 3 of
3 before the fix (`assert 10 == 11`, one below, K-14's shape) and passes after. Full suite 5
runs in a row, 471 passed, 1 skipped each (after K-22's fix too, found in the same runs).

### K-18 · The test suite deleted every video in the dev database · fixed 2026-10-09

Five query test files clean up with `session.query(Video).delete()` (or a camera delete
that cascades): `test_video_upload.py`, `test_video_probe.py`, `test_video_retention.py`,
`test_video_playback.py`, `test_camera_crud.py`. They run against the database in `.env`,
the same one the stack uses. Until slice 6 that held only throwaway uploads; once
OMNI-608 loads 5,065 dataset videos (hours of extraction), one `uv run pytest` deletes
their rows and segments (cascade) and unlinks `dataset_manifest.video_id` (SET NULL),
leaving the files orphaned in the volumes. Found reading the tests, not by losing data.
**Fix candidates:** run the suite against its own database (`POSTGRES_DB=omnisight_test`,
created and migrated once); or have each test delete only the rows it created.
**Fixed 2026-10-09 (OMNI-608, D-25):** `services/query/tests/conftest.py` points the tests at
`omnisight_test` before the app is imported, creates it if missing and migrates it to head.
Full query suite: 260 passed; the dev database kept its 3 users and 6,675 manifest rows.

### K-1 · Live latency breaks 5 s while a long file is extracted · fixed 2026-10-01

**Was:** live alone, worst frame 49 ms. With a 1,158-frame file extracting: 4.67-4.91 s.
With a 1,930-frame file: **6.14 s**. Live frames and the file's segments shared one queue
and one consumer; extraction publishes its frames in one burst (queue peak 323-544) and live
frames waited behind it.
**Fix (OMNI-502, D-13):** live frames on their own queue, `omnisight.segments.live`, read by
a consumer of their own, `consumer-live`.
**Result:** with the 1,930-frame file extracting, worst live frame **147 ms and 373 ms** in
two runs; the file queue peaked at 306-330 and the live queue at 0 (`results.md`, OMNI-502).
One camera; ten feeds are OMNI-509.

### K-5 · Workers are not resumed after a restart · fixed 2026-10-02

**Was:** after `docker compose restart ingestion` or a kill, `GET /workers` was empty and the
camera still read `connected` with nobody capturing, until capture was started again. No
data was lost (OMNI-319); the status was wrong.
**Fix (OMNI-504, D-15):** `cameras.capture_enabled`, and a check in query every 5 s that
starts every camera with it set and no worker; the wall's state comes from evidence (the
worker list and the newest frame), so a camera with no worker never reads `live`.
**Result (two runs):** `restart ingestion`: offline from the first poll after the command
returned, `live` again 13.5-13.6 s later, worker running; `kill` then `start`: the same,
12.3-12.5 s; no `live` reading in between (35 polls each time). `cameras.status` itself is still the last observed
reachability and is not corrected by a restart; the wall does not read it.

### K-15 · The simulator's frame size was wrong in the results · fixed 2026-10-03

The simulator's synthetic clips are 640x360, not 320x240 as `results.md` said in ten places
(OMNI-312, 316, 317, 501 to 505) and the context notes in two. Each place now carries
"[corrected 2026-10-03: the simulator's clips are 640x360, K-15]" beside the old figure,
not a silent rewrite. No measured number changes; the stated conditions do. Since OMNI-509 the
default simulator clips are real footage (`mediamtx.real.yml`), stated with their sizes.

### K-2 · 10 concurrent feeds not sustained · resolved 2026-10-03 by revising NFR-4

**Since 2026-10-03 (OMNI-509), gating every frame:** 1 feed sustained, HD or SD; 2 HD feeds
drop about 1% of their frames; 10 realistic feeds drop most of theirs (8,412-12,298 each in
10 minutes) and the worst frame takes 6.65 s. The live queue stays empty in every run: storage
keeps up. Frames are lost before the gate, in the worker's queue: ingestion gates 4.2 of 24
HD frames a second and 7-11 of 30 SD frames with ten feeds, spending 3.6-4.1 cores on about
1.9 cores of measured work (`results.md`, OMNI-509). Ingestion is one Python process with
196 threads at ten feeds.
**Fix candidates, none tried:** cap OpenCV/FFmpeg's decoder threads per stream (one or two
instead of a pool each); run the camera workers in several processes instead of one (Python's
interpreter lock); compute the 8x8 grid's cell means in one array operation instead of 64
(the same arithmetic, less Python per frame); more machines. Not candidates: skipping frames
before the gate (Algorithm 1, D-9); batching the consumer's commits (OMNI-510; the consumer is
idle).

**2026-10-03 (OMNI-510a, D-18):** with a process per camera and one thread per decoder
and per OpenCV call, ten realistic feeds gate 157 frames a second with the wall open (was
80.5) and the worst frame takes 3.87 s (was 6.65), but every feed still drops frames and
the containers use 821% of the 800% Docker has: this 4-core laptop is now the limit. Left:
the vectorised grid (less CPU per frame), and hardware with more cores; neither tried.
OMNI-510 (consumer batching) stays unneeded: the live queue peaked at 8 and did not grow.

**Before (OMNI-317, 2026-09-26, sampling every 0.2 s, superseded):** At 0.2 s sampling: 8 feeds sustained, 9 unreliable, 10 backs up within a minute (max
12-12.6 s), drops start at 15. Ceiling is total CPU on one machine: the full stack stores
50-56 frames/s, ten feeds offer about 42. At 0.5 s sampling ten feeds are sustained (worst
1.7 s). Tied to D-9 (the sampling interval is an open deviation). K-1 makes the margin at
eight smaller.
**2026-09-30 (OMNI-501):** sampling is removed and live cameras store admitted frames only,
so these numbers describe a load that no longer exists. One camera gates 15 frames/s at
36-39% of one core in ingestion; several feeds at once are not measured yet (OMNI-509).
**Fix candidates, most measured first:** a longer sampling interval (measured); batched
consumer commits (unmeasured); a separate live queue (K-1); services off the one machine.

**Resolution (2026-10-03, D-19, D-20):** not fixed, revised. With the buffer back to about 2 s
(D-20), this machine sustains 3 realistic feeds over 10 minutes with the wall open; 4 hold for
3 minutes, not 10. NFR-4 now reads 3 live feeds per machine of this class (D-19). The
vectorised grid was not tried; it could raise the number, and stays a candidate.

**2026-10-16 (OMNI-613):** the vectorised grid tried: identical scores, the gate 1.4-1.8 ms a
frame cheaper, 4 feeds over 10 minutes with no frame dropped, but one feed 2 s not `live`, so
still 3 sustained (`results.md`, OMNI-613). No software candidate is left untried.

### K-11 · The restart loss check no longer fitted live rows · fixed 2026-10-07

**Was:** `scripts/verify_definition_of_done.py` (OMNI-319) counted a gap in a session's frame
indexes as a lost frame. Since OMNI-501 a live camera stores admitted frames only, so gaps are
normal; and it waited for the file queue while live frames are on `omnisight.segments.live`
(OMNI-502).
**Fix (OMNI-601):** for live sessions the gap check is gone. Loss is a row without its file,
or fewer stored rows than the worker reported admitted, per session (the highest
`camera_stats` report seen while it ran) and per camera (the lifetime counters). It waits for
the file, live and camera queues to drain. The consumer cases now stop and kill
`consumer-live`. A self-test feeds the detector a missing row, a missing file and a short
count (each flagged) and a capture with gaps (not flagged).
**Result:** two runs (`cam02`, `cam05`), 32 of 32 checks each, 0 frames lost in all four
cases (`results.md`, OMNI-601).

### K-12 · Preview polls on a live feed are never 304 · fixed (reworded) 2026-10-07

**Was:** the preview's ETag is its write time (OMNI-503 as specified) and a live worker
rewrites it every 0.5 s, so every poll of a live feed was a 200 (960 of 960 on `cam05`,
about 387 KiB/s for 16 tiles); 304s came only while the simulator was paused (432 of 480).
OMNI-506's acceptance asked for "mostly 304s on still scenes".
**Fix (OMNI-602, Ahmad's decision):** no code change. OMNI-506's acceptance reworded to
"304s when a feed is frozen or lost; a live feed gets a new frame on every poll by design
(D-14)". OMNI-504 and OMNI-507 need the ETag to change with every new frame.
**Result:** the wall's scoreboard row reads **Pass**; the bandwidth stays as measured
(24.5 KiB per tile per second on `cam05`).

### K-49 · The kept evidence bunched up in one moment · fixed 2026-12-18

**Was:** Algorithm 6's top 12 kept the frames nearest the alert: on alert 67 (Shoplifting027) 12 frames from -1.1 s
to +0.1 s, eleven within 0.3 s, all in one 2 s bin, so the account could have one timeline line; alert 14's 12 all
in the 8 s before it (OMNI-1303).
**Fix (OMNI-1306, D-74 deviation):** at most 2 frames per 2 s bin in the top 12. On a site, at most 6 per camera
too (OMNI-1405, D-75).
**Result:** alert 67 spans 7 bins (-1.9 to +25.3 s); the three WTS site reports keep 7-9 bins (`results.md`, OMNI-1306
and OMNI-1406).
