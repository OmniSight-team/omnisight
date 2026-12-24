# Context notes — Sprint 13 · Ahmad (slice 14, reports finished and across cameras)

Slice 14, 23 – 24 Dec 2026. Tickets in `docs/tickets/week-13-reports-multi.md`. Entries are added as each ticket
closes.

---

## OMNI-1400 · The decision, before any code

### Why this ticket exists

Slice 13 built Algorithm 6 on one camera; the spatial term and the FOV filter were set to "all 1". Multi-camera
reports, manual incidents, the headline, editing and the PDF each leave choices open, and they are fixed in writing
before any code, so OMNI-1401 to 1406 are built and measured against choices made in advance.

### What was done

2026-12-23.

- **Git:** the branch commands (`git checkout master`, `git pull origin main`, `git checkout -b
  slice-14-reports-multi`, `git push -u origin slice-14-reports-multi`) are Ahmad's to run; at the start of the
  session `master` was at `414b8f5`, the same commit as `origin/main`, with only the new ticket file untracked
- **Read first:** Phase A §3.5.6 and Appendix B.6 (Algorithm 6), TC-7 ("≥ 2 incident scenarios, each spanning ≥ 2
  overlapping cameras", AI City Challenge footage); D-74 and its amendments; the `cameras`, `videos`, `alerts`,
  `reports` and `report_citations` tables; the reports API's roles (`REPORTERS = operator, analyst`) and the roles
  that exist (`operator`, `analyst`, `admin`)
- **D-75 written:** sites of cameras or videos with hand-set pairwise overlaps; the spatial term and the FOV filter;
  retrieval on a site as one search per query with a clause per member; where a report starts (confirmed alert, or a
  manual incident of site, member and time); one clock per site (video offsets, 0 by default); every line naming its
  footage; the headline in the same call with the alert type only a hint and "Unclear from the evidence" as the one
  uncited line allowed; editing beside the model's text and finalising read-only; roles; the PDF
- **Where D-75 differs from the ticket, and why:**
  - The spatial term is B.6's **line 6**, not 7 (line 7 is the top N)
  - A **manual incident** also names the member it is seen from, not only a site and a time: B.6's incident is
    `(t, camera_id, …)` and the spatial term is measured from that camera
  - A site member can be an **uploaded video**, not only a camera: the WTS views come in through the upload pipeline
  - **Roles:** no viewer role exists. Operators and analysts (who already make reports, D-74) edit and finalise;
    admins read and download only, instead of the ticket's "operators and admins edit"
- **The PDF library:** ReportLab, newest on PyPI on 23 Dec is 5.2.0 (`pip index versions reportlab`); chosen as pure
  Python with wheels for 3.13 (the `query` image is `python:3.13-slim`), so no system libraries are added. `query`
  already mounts the thumbnails volume (`docker-compose.yml`), which the PDF's evidence images need

### Verification performed

- B.6's lines quoted from the Phase A PDF (text extracted with `pypdf`): line 6 `λ3*spatial_overlap(x.camera_id,
  i.camera_id)`, line 9 `E ← keep items from FOV-overlapping cameras within each bin`
- `docs/decisions.md` still CRLF after the edit; D-75 added to the index table and as a section at the end

### Not verified

- No code yet. Whether WTS views of one scenario line up in time, and the overlaps between them, are OMNI-1404's
- Whether K1 = K2 = 50 shared by a site's members leaves enough frames per camera is measured in OMNI-1405

### Result

D-75 written before any code. The git step is Ahmad's.

---

## OMNI-1401 · Clickable citations

### Why this ticket exists

A report's citations (`[C3@14:05:02]`, `[V12@0:34.5]`) only scrolled to a thumbnail in the evidence gallery. To check
a sentence, the operator has to see the footage at the cited moment, beside the frame the model was shown.

### What was done

2026-12-23.

- **API** (`services/query/app/reports.py`): each citation now carries `frame_url` (the cited frame at full size,
  through the API) and `playback_url` (a video citation's file, nginx `/media/`); each is `null` when the file is
  no longer on disk. Two routes, with the reports' roles (operators and analysts):
  - `GET /reports/{id}/citations/{cite_id}/around`: the stored frames of the citation's footage from 5 s before
    to 5 s after (`AROUND_S`), oldest first, the cited one marked; empty when the footage is gone
  - `GET /reports/{id}/frames/{segment_id}`: one stored frame, only if it is on the footage of one of the
    report's citations and within 5 s of it; 404 "footage not available" otherwise
- **Why the report serves its own frames:** the camera frame route (`/cameras/{id}/frames/{seg}/image`) is for
  operators and admins, but reports are for operators and analysts (D-74), so an analyst could not have opened a
  camera citation. The report's route opens no more than its evidence and 5 s around it
- **A camera citation "plays" as a flip-book:** a camera keeps admitted frames, never a recording (K-29), so the
  ticket's "camera's recording" does not exist. The viewer steps through the camera's stored frames ±5 s (Earlier,
  Play, Later), at the pace they were captured (the gap to the next frame, 0.08 to 1 s), starting on the cited one
- **Page** (`frontend/src/app/(app)/reports/citation-viewer.tsx`, `reports/[id]/page.tsx`): every known citation id
  in a sentence and every evidence picture is a button that opens a modal: the footage at that moment on the
  left (a video paused at the second; a camera's flip-book), the cited frame on the right. Footage that is gone
  shows "Footage not available": no file, a frame not stored, a video the browser cannot play. The evidence
  picture of a video no longer navigates away to the player page; the modal replaces it
- **A slip on the way:** `npx prettier --write` (not a tool of this project) reformatted `page.tsx` and
  `api-client.ts` whole and changed them to LF. Both were restored from `HEAD` with `git show` (read-only) and only
  this ticket's edits applied again, with CRLF

### Verification performed

- `uv run pytest services/query/tests/test_reports.py`: 15 passed, 5 of them new (frame and file named per
  citation; footage gone → `null` and 404 "footage not available"; the frames around a camera citation, the far
  frame and the other footage left out; only frames near the evidence open; 401 / 403 for admins / 200)
- `eslint` on the reports pages: no errors (the warnings left are `api-client.ts`'s older ones); `tsc --noEmit`:
  no errors in `src`
- **In Chrome** (Ahmad signed in; the `frontend` container was restarted, then nginx, as its dev server did not
  see the edits through the Windows mount): report 4, citation `C2456@14:47:24` opened the modal on "frame 5 of
  12 · the cited frame", the cited frame beside it; Play stepped to frame 12 (+5.0 s) and stopped, Later then
  disabled. Report 8, citation `V3247@0:33.6` opened `Shoplifting027_x264.mp4` paused at 0:33 of 1:02 beside the
  cited frame, the same moment. Close closed it; no console errors
- On the running stack (after restarting `query`, then nginx, K-34), the new code read reports 4 and 8:
  report 4 (camera 2456): 12 citations, 12 frames still stored, no file to play (camera), 8 stored frames around
  its first citation (about one a second, -4.1 s to +4.9 s); report 8 (`Shoplifting027`, video 3247): 12 frames,
  12 playable, 98 frames around its first citation

### Not verified

- A citation whose footage was really pruned on the stack (covered by the tests with files removed)

### Result

Citations open the footage at that moment, for a video and for a camera (as its stored frames), with "footage not
available" when it is gone. Seen working in Chrome on reports 4 (camera) and 8 (video).

---

## OMNI-1402 · The report names the event

### Why this ticket exists

Reports 7 and 8 describe the frames but never say what happened: #67's never names the theft, #66's never the
crash. The ticket adds one line that names the event, held to the same rule as every sentence: only from the cited
frames, cited or flagged.

### What was done

2026-12-23.

- **Reporter** (`narrative.py`): the JSON answer gets `headline: {text, cite}` after the timeline; the prompt now
  opens with the alert as a hint ("only a hint and may be wrong: name an event only if the frames show it") and
  asks for exactly "Unclear from the evidence" with no ids when the frames do not show what happened.
  `ground_headline` checks it like any sentence, except that fixed line (`claims_nothing`). The fake writes
  "Fake model: no event named." The grounding summary counts the headline
- **Stored** in a new column `reports.headline` (migration `a7d2e9c4f1b3`, applied to the stack), its check in
  `generation.headline`. `reporter.tc7` counts it among "every sentence cited" and prints it
- **API and pages:** `headline` in the report and in the list; the Report page shows it in a box above "What
  happened" (citations clickable, "not cited" when flagged, a note under "Unclear from the evidence"); the list
  shows it under each report's title, without its ids
- **Written last, not first (changes D-75 as written this morning):** the model names the event after describing
  the bins, so it decides from what it has written, not before looking. Recorded as a D-75 amendment
- **The loop and its fix:** with the headline after the timeline, #66's answer ran out of tokens: the model went
  on writing bins 4, 5, 6... of a 3-bin prompt (a probe in the reporter's container, nothing stored, showed
  1,024 completion tokens and the raw text). Fix: `maxItems` = the number of bins on the timeline array; the same
  probe then ended in 452 tokens. D-75 amendment
- **The Modal cold start fails a report (K-50):** the first two reports (9, 10) failed at once with 503 "no
  upstreams available": the endpoint was scaled to zero and Modal does not hold the request while it starts
  (about 80 s, polled `/v1/models` every 15 s). Not fixed here (outside the ticket); `known-issues.md`
- **The runs, all queued straight into `reports`** (the API returns the existing report for an alert, as for report
  8): 9 (#67) and 10 (#66) failed cold; 11 (#67, before `maxItems`) done, headline "Person inspects store displays
  and interacts with staff." uncited; 12 (#66, before `maxItems`) failed on the loop; **13 (#67) and 14 (#66)** with
  the final code. Reports 7 and 8 untouched

### Verification performed

- `uv run pytest services/reporter/tests`: 37 passed (new: the schema's order, `required` and `maxItems`, the hint
  and the fixed line in the prompt; the headline checked like a sentence, four cases; the worker stores it)
- `uv run pytest services/query/tests/test_reports.py`: 16 passed (new: the headline in the report and the list)
- `python -m reporter.tc7 13 14 8 7`: 13 **FAIL** (its headline uncited), 14, 8, 7 **PASS**
- In Chrome: report 13 shows "not cited" on "Person exits the store", report 14 "Unclear from the evidence" with its
  note, the list shows both headlines

### Not verified

- Each cited frame against its sentence, by eye
- More than one run per alert; the cold start's time (K-50)

### Result

The headline is built: asked for, checked, stored, shown. On the two held-out alerts it **does not name the
event**: #67 "Person exits the store" (uncited, flagged), #66 "Unclear from the evidence". Recorded in
`results.md` as it came.

---

## OMNI-1403 · Edit, finalise, PDF

### Why this ticket exists

A report is evidence an operator signs off: the model's text has to be correctable by a person, then frozen, and it
has to leave the system as a document. The model's own words must stay, so what the model wrote and what a person
changed are never confused.

### What was done

2026-12-23.

- **Database** (migration `b8e3f0a5c2d4`, applied to the stack): `reports.edited` (JSONB), `edited_by`,
  `edited_at`, `finalised_by` (`finalised_at` was already there); checks: an edit says when, and only a `done`
  report is edited or finalised
- **The grounding check moved to `omnisight_common.reports`** (`sentences`, `cited`, `ground`, `ground_headline`,
  `UNCLEAR`), unchanged, so `query` checks an edit with the same code `reporter` checks the model with;
  `reporter.narrative` imports them under the same names (its 37 tests pass as they were)
- **API** (`app/reports.py`): `PUT /reports/{id}/edit` (headline, opening, one text per model timeline entry; each
  sentence checked; replaces an earlier edit; 409 once finalised or before done; 422 if the entries do not match);
  `POST /reports/{id}/finalise` (409 if not done or already finalised); `GET /reports/{id}/pdf` (409 before done).
  The report gives `edited`, `edited_by_email`, `edited_at`, `finalised_by_email`; the list's headline is the
  edited one when there is one
- **Roles (D-75):** generate, edit, finalise: operators and analysts. Read, the citation frames, the PDF: also
  admins; the Reports page is now in the admins' menu. The ticket's "operators and admins edit, viewers read" does
  not fit the three roles there are; recorded in D-75 this morning
- **PDF** (`app/report_pdf.py`, ReportLab): headline, opening, timeline (time, footage, text), evidence
  thumbnails with ids, the alert (event, severity, source, confidence, raised, status, footage, window), how it was
  made (model and revision, GPU, generated, model call, asked by, the model's grounding, the query), "[not cited]"
  on flagged sentences, "Edited by … on …" and "Finalised by … on …", a footer with the report number and the
  download time. Camera times in Asia/Jerusalem (`REPORT_TIMEZONE`, as the citation ids)
- **ReportLab 5.0.1, not 5.2.0:** `uv add reportlab==5.2.0` moved Pillow 12.3.0 → 13.0.0 in the shared lock
  (5.2.0 and 5.1.x need Pillow 13); 5.0.1 asks for Pillow ≥ 9. My local uv (0.11.3) also rewrote the lock to
  revision 3; the lock was restored from `HEAD` (`git show`) and made again with the containers' uv 0.14.0: only
  `reportlab 5.0.1` added, every other version unchanged (checked by comparing the two locks' package lists). D-75
  amended; the `query` image rebuilt
- **Page** (`reports/report-actions.tsx`, `reports/[id]/page.tsx`): Download PDF for everyone; Edit and Finalise for
  operators and analysts until finalised; the editor (headline, opening, each timeline line by its time; Save,
  Cancel); "Edited by … on …" with "Show the model's text" / "Show the edited text"; "Finalised · read-only" and
  who and when; Finalise asks for confirmation. The Grounding line counts the text shown ("Grounding (edit)"). A
  failed report's "Try again" is hidden from admins (they cannot generate)
- **A slip on the way:** moving the grounding functions, I cut `narrative.py` with offsets taken before an earlier
  cut, which removed the wrong lines; ruff caught it (undefined `content`, `parse`). The file was restored from
  `HEAD` with `git show` and the move done again
- **PDF layout fix:** the footage column broke `Shoplifting027_x264.mp4` in two; widened (17 / 48 mm)

### Verification performed

- `uv run pytest services/query/tests/test_reports.py`: 22 passed (new: an edit stored beside the model's text and
  checked, the model's text untouched, the list showing the edited headline; the timeline entries kept and the
  opening required, "Unclear from the evidence" not flagged in an edit; finalised read-only, 409 on a second
  finalise; nothing edited, finalised or printed before `done`, 404 on no report; admins 403 on edit and finalise,
  200 on the PDF; the PDF's headers, its thumbnail and its text: the edited headline, "Edited by", "Finalised by",
  "[not cited]", the ids, the footage, the event). The role and nav tests changed for admins reading
- `test_tc10_auth.py`: 29 passed; reporter tests: 37 passed
- Report 13's PDF made in the `query` container and read: 2 pages, every part above present, the thumbnails of
  all 12 frames
- In Chrome as the operator, report 13: Download PDF, Edit and Finalise shown; Edit → the headline changed to "A
  person walks through the store and leaves. [V3247@0:40.9]" → Save: the headline shows cited, "Edited by
  operator@omnisight.local on Wed, Dec 23, 14:59"; "Show the model's text" brings back "Person exits the store"
  flagged, with the model's grounding (1 of 9)
- In Chrome, with Ahmad's yes: Finalise on report 13 (edited before). The confirm says "Finalise this report? After
  this nobody can edit it."; afterwards the page shows "Finalised · read-only" and "Finalised by
  operator@omnisight.local on Wed, Dec 23, 15:04", Edit is gone, and the row has `finalised_at` and `finalised_by` set
  with the edit kept. Download PDF then saved `incident-report-13.pdf` (194,741 bytes, 2 pages): it prints the
  finalised and edited lines, the edited headline with its citation, the timeline table, the 12 evidence thumbnails,
  the alert and how it was made (grounding of the model text: 9 sentences, 1 not cited)

### Not verified

- The page as an admin (needs an admin sign-in)

### Result

Reports can be edited (text only, the model's kept, each sentence checked), finalised (read-only after) and
downloaded as a PDF made on the server; admins read and download. Branch to be pushed tonight.

## OMNI-1404 · WTS: a small multi-camera set

### Why this ticket exists

A report across cameras (OMNI-1405) needs footage of one event filmed from several places at once, and Algorithm 6's
spatial term needs to know which footage belongs together and how much each pair sees of the same scene. WTS has
both: staged pedestrian-vehicle events, several fixed overhead cameras per event, and a caption per phase.

### What was done

- **Found the data.** `omnisight/data/wts_demo` on Drive was empty; `omnisight/data/wts.lnk` points to the shared
  `[EXTERNAL]WTS_DATASET` folder, where everything is zipped: `videos.zip` alone is 41.8 GB. Python's `zipfile`
  reads it in place through Google Drive for desktop (the list of its 1,523 entries in 1 s), so nothing was
  downloaded whole
- **Picked three scenarios** from the captions (`annotations/caption.zip`, 1.8 MB, read into the scratchpad): of 77
  train scenarios with 3 or 4 overhead views and an overhead caption, 67 describe a collision; the three smallest
  from three different days: `20231006_27_SN19_T1` (4 views, 145 MB), `20230707_25_SY1_T1` (3, 186 MB),
  `20230929_31_CY5_T1` (4, 204 MB). With Ahmad's yes, the 11 overhead views were copied out of the zip into
  `data/wts/videos/train/{scenario}/overhead_view/` and into `My Drive/omnisight/uploads_to_encode/` (535 MB)
- **Sites** (D-75): tables `sites`, `site_members`, `site_overlaps` (migration `c9f4a1b6d3e5`), router
  `app/sites.py` (`/sites`: admins create, replace overlaps, set an offset, delete; operators, analysts and admins
  read). `create_site()` is shared by the API and `scripts/wts_sites.py`, which finds each view by its SHA-256
  (D-47) and makes the three sites once the videos are in
- **Overlaps and time, by eye:** a sheet per scenario of every view at three moments (start of the captioned event,
  start of the collision phase, during it), in `docs/evidence/wts/`. Each view got a visibility of the event (0.8 in
  full view, 0.5 at the edge or partly hidden, 0.2 far), the overlap of a pair is the lower of the two; written in
  D-75's 24 Dec amendment. In CY5 the white car near the pedestrian is close in `.11_1` and `.13_4` and tiny at the
  top of `.12_3` and `.12_4` (both WTS reference views list `.12_4`); a full-size frame at 32.3 s confirmed it is the
  same car and person
- `docs/dataset-layout.md`: a WTS section (where it is, the zip, the captions, the three scenarios, traps)

### Verification performed

- `uv run pytest services/query/tests/test_sites.py`: 12 passed (create and read by every role; only admins change;
  seven malformed sites refused with 422; a source listed twice, an unknown one, a taken name, a source already in a
  site; overlaps replaced, an offset set, a site deleted with its members; a camera site, no offset on a camera, the
  database refusing a member that is both). `test_reports.py` still 22 passed
- `ffprobe` on the 11 copies: 1920×1080, 30 fps; every view of a scenario the same frame count (2,070, 2,206, 2,151)
- `uv run python scripts/wts_sites.py --check` on the running stack, before Colab: reaches `query`, lists the 11
  views as not in the system yet
- Ahmad ran `notebooks/encode_upload_gpu.ipynb` on Colab (uploaded from the laptop, GPU runtime, `UPLOAD = False`):
  11 ready folders. `scripts/add_from_drive.py 2 ... 12`: all 11 added as videos 3248-3258, about 1 3/4 min each on
  the laptop (Algorithm 1 scores every one of the ~2,100 frames of a 1080p 30 fps view; the slow part is the frame
  rows through RabbitMQ), `PASS`. Frames kept: SY1 152, 104, 288; CY5 71 each; SN19 68 each, 1,100 in all
- Qdrant counted directly, by `video_id`: `frame_vectors` 1,100 and `clip_vectors` 1,100, per video equal to its kept
  frames
- `uv run python scripts/wts_sites.py`: sites 1 (SN19, 4 members), 2 (SY1, 3), 3 (CY5, 4), members most visible
  first, offsets 0, the overlaps of D-75's amendment

### Not verified

- The overlaps are Claude's judgement on three frames per view; Ahmad to look at `docs/evidence/wts/`
- Found outside the ticket: the WTS points are tagged `surveillance` in Qdrant (K-51)

### Result

Three WTS scenarios (11 overhead views) are in the system with both vectors and are sites 1-3, with hand-set
overlaps and no offsets. Reports across them are OMNI-1405.

## OMNI-1405 · Reports across cameras

### Why this ticket exists

A report so far looks at one camera. On a site (OMNI-1404) the same moment is filmed from several places, and an
operator may see something no detector raised. This ticket lets a report start from a site and a time, and makes
Algorithm 6 search every camera of the site, with the spatial term (line 6) and the FOV filter (line 9) Phase A
wrote for that.

### What was done

- **Manual incident:** `reports.incident` (JSON) next to a now optional `alert_id`, one of the two always set
  (migration `d0a5b2c7e4f6`). `POST /reports` takes `incident` {site, camera position, time as seconds into a
  video or a wall-clock time for cameras, optional description}; checked (the camera exists in the site, the time
  is inside the video) and always queued as a new report. On the Reports page a form for operators and analysts:
  site, "Seen on" camera, time, description, **Generate report**
- **The reporter across a site** (`evidence.py`): the incident's footage brings its site (members, offsets,
  overlaps). The window has one clause per member on the site's clock; temporal and bins use the site's clock;
  spatial is 1 on the incident's camera, the overlap on another, 0 outside the site; line 9 drops what has overlap
  0. A manual incident's anchor is the nearest stored frame to its time within 30 s
- **The prompt on a site** names each frame's camera and the site's cameras; off a site it is unchanged
  (byte-identical, checked against the code before this ticket)
- **The Report page** shows the site, the incident, each timeline line's cameras (chips from its citations) and
  the evidence grouped by camera with its overlap; the list says "Site …"; the PDF lists the site's cameras with
  overlap, offset and frames cited
- **First real report (17)** on site 1, camera 1 at 0:46.5: done, every sentence cited, but **all 12 frames from
  camera 1**. Each WTS view keeps about a frame a second, so the incident's camera had 2 frames in every bin and,
  with spatial 1 against 0.5, took both places of every bin
- **With Ahmad's yes, at most 6 of 12 from one camera on a site** (D-75 amended 24 Dec, a deviation): passed over
  like a full bin. Re-run as report 18: 6 frames of camera 1, 6 of camera 4
- Why camera 4 (overlap 0.2) and not 2 or 3 (0.5): each search takes its top 50 across the site; the clip
  searches returned only camera 1, the frame search mostly camera 4 (37), some of camera 2 (10, lower
  similarity), none of camera 3. Algorithm 6 as written; recorded in D-75
- Found outside the ticket: the model filed three lines of report 18 under the bin after their own, so those
  lines carry the wrong time (K-52)

### Verification performed

- Reporter tests 48 passed (11 in `test_site_evidence.py`: spatial and site clock, bins, the window's clauses,
  line 9, the site prompt and the one-camera prompt, the 6-per-camera limit and none off a site, a manual
  incident and an alert on a site member end to end, footage that left its site, no frame near the time); query
  `test_reports_manual`, `test_reports`, `test_sites` 41 passed; ruff, `tsc --noEmit` and eslint clean
- **Single camera unchanged:** alerts 66 and 67 re-run as reports 15 and 16 keep exactly the frames and ranks of
  reports 7/8 and 13/14 (same evidence JSON); only the model's wording differs, as it does between any two runs.
  tc7: 15 pass, 16 fails on an uncited headline (as report 13 did)
- **Across cameras on the real stack** (site 1, SN19, camera 1 at 0:46.5, no description, warm model):

  | Report | Limit | Cameras cited | Frames per camera | tc7 | Report / model time |
  |---|---|---|---|---|---|
  | 17 | none | 1 | 12 | pass (4 sentences) | 35.1 s / 19.0 s |
  | 18 | 6 per camera | 2 | 6 + 6 (cameras 1 and 4) | fail: headline uncited (1 of 11) | 33.5 s / 23.3 s |

  And from the form in the browser (site 2, SY1, camera 1 at 0:33, "a car hits a pedestrian"):

  | Report | Cameras cited | Frames per camera | tc7 | Report / model time |
  |---|---|---|---|---|
  | 19 | - | - | failed: "the answer is not the dossier asked for" | - |
  | 20 ("Try again" on 19) | 2 | 6 + 6 (cameras 1 and 2) | pass (12 of 12 cited, headline too) | 34.1 s / 29.4 s |

  Report 19's answer was not kept; the same call repeated by hand came back whole, and report 20's used 843 of
  the 1,024 output tokens, so 19 most likely ran past the limit and was cut off (K-53)

  Report 18's timeline describes a parked car with people near it on camera 1, then a pedestrian crossing on
  camera 4. Its headline "Pedestrian crossing the street" has no citation, the same failure as reports 13 and 16

- **In Chrome, signed in as operator:** the form lists the sites and, per site, its cameras by position; it
  queued report 19 and opened its page with the progress steps; "Try again" queued report 20. Reports 18 and 20
  show the site, "evidence from 2 of N cameras", the incident and its description, each timeline line's camera
  and the evidence grouped by camera with its overlap ("where it was seen from" on the incident's camera)
- **Fixed on the way:** report 20's "Seen from" named camera 2. The page took the first video citation's name,
  which on a site can be another camera (camera 2's 0:09 came first); on a site it now names the report's own
  footage, as the title does

### Not verified

- Site 3, a camera site (only video sites exist), and an admin's view of a site report
- Sites 2 and 3 in full, and reports read against WTS's captions: OMNI-1406

### Result

A report can start from a site and a time, searches every camera of the site, and with the 6-per-camera limit
cites more than one camera (reports 18 and 20: 2 cameras each). The form works in the browser. Single-camera
reports are unchanged. A site report's longer answer can run past the model's token limit (K-53).

## OMNI-1406 · TC-7 (second half) and SM-6

### Why this ticket exists

TC-7 asks for an evidence-grounded report across at least 2 overlapping cameras on at least 2 incidents; SM-6 asks
whether such reports get the cameras, the order and the facts right. OMNI-1405 made the reports; this ticket
measures them on the three WTS scenarios against WTS's own captions.

### What was done

- **K-53 first:** the model's output limit raised from 1,024 to 2,048 tokens (`VLM_MAX_TOKENS`; the Modal server's
  context is 16,384), and an answer cut off at the limit now fails saying so, with its end in the log. Test added
- **`reporter.tc7` counts cameras:** a site report must cite frames of at least 2 cameras in its sentences; it
  prints "N of M cameras cited". Tests added (`test_tc7.py`)
- **A run rule fixed before the runs:** camera 1 of each site, the middle of the caption's last phase, the
  description "a car and a pedestrian". Reports 21-23 queued one after the other, warm model
- **Read each report** against the captions and a sheet of its 12 cited frames
  (`docs/evidence/reports/frames-report-{21,22,23}.jpg`)
- **Screenshots** in `docs/evidence/reports/`: report 22's header, its timeline with cameras, a clicked citation
  (0:36.6, the pedestrian on the road, next to a line saying he is crossing), its evidence by camera, and report
  13 edited and finalised. The PDF could not be captured: Chrome's PDF viewer is closed to the browser tools, and
  the PDF is served as a download

### Verification performed

- Reporter tests 52 passed; ruff clean
- `reporter.tc7 21 22 23`: 22 and 23 PASS, 21 FAIL (uncited headline); 2, 3, 2 cameras cited
- Times 21.7-33.0 s in the reporter, 18.1-25.7 s in the model; output 482-713 tokens, none cut off
- The full reading is in `results.md` (OMNI-1406 entry)

### Not verified

- More than one run per scenario; a camera site; other descriptions or incident times
- The PDF screenshot (for Ahmad to take)

### Result

TC-7's second half passes on two scenarios (reports 22, 23: 3 and 2 cameras, every line timestamped and cited).
SM-6 is partly met: cameras and order are right in all three, but no report names the collision or the near miss,
and report 22's lines contradict their own frames. Given "a car hits a pedestrian" (report 20), the model did see
the fall.

## OMNI-1407 · Docs and push

### Why this ticket exists

The slice's state written where the next person looks first: the tracker rows, one diagram of how a report across
cameras is made, and what is still open.

### What was done

- **`requirements-tracker.md`:** FR-7 now **Pass** (alert or manual incident, single camera or a site, headline,
  citation viewer, edit, finalise, PDF); TC-7 **Pass** on both halves (second half: reports 22 and 23); SM-6
  **Partial** (cameras and order right on three WTS scenarios, the event missed in all three)
- **`docs/architecture/slice-14-reports-multi.md`:** the diagram (pages, query routes, Postgres tables, the
  reporter's steps from the incident to the grounding) and what to know: sites set by hand, one clock per site,
  the spatial term (line 6), the two limits on the top 12, line 9 after them, manual incidents, the headline,
  editing, the citation viewer, what the grounding does not check, and the measured numbers
- **`known-issues.md`:** K-49 (bunched evidence) moved to the fixed section, as fixed on 18 Dec; **K-54** added:
  the reports miss what happened, and the citation check cannot see it. Still open from this slice: K-50 (cold
  start 503), K-51 (WTS tagged surveillance), K-52 (a line under the wrong bin), K-53 (limit raised, to close
  after more site reports), K-54
- The diagram was not run through a Mermaid renderer (that would send it to an outside service); it uses only
  the syntax of slice 13's, which renders

### Not verified

- OMNI-1406's PDF screenshot is still missing (`docs/evidence/reports/11-pdf-report-20.jpg`, for Ahmad)

### Result

The slice's docs are up to date; the branch is ready to push and to merge into `master` with Cyrine's next branch
on Sat 2 Jan.

## OMNI-1408 · Reports say what happened

### Why this ticket exists

Reports got the cameras and the order right but never named the event (K-54). The ticket set a fixed test set of
five cases and steps to try in order (D-75, amended 25 Dec).

### What was done

- **Step 1** (the incident as a question, with the domain's outcomes listed): 3 of 5. Kept
- **Step 2** (896 px frames, 4 per bin near the moment, N = 16; Modal redeployed with `MAX_PIXELS = 896 * 896`):
  1 of 5. Switched off
- **Step 3** (each bin described by itself first, then the dossier): 1 of 5. Switched off (`TWO_CALLS = False`)
- **Step 4** (a stronger model): Qwen4-35B-A3B runs only on vLLM's unreleased main branch, so Qwen3.8-27B-FP8 on an
  L40S was chosen and the Modal app edited for it. Ahmad stopped it before the deploy and asked what was wrong with
  the current way; the edits were undone, `modal_app.py` restored to the committed file and redeployed (448 px)
- **The change kept instead** (Ahmad's decision): a report starts only from a confirmed alert or an operator's own
  report, so the prompt states the event as a fact and drops "nothing" from the outcomes (`EVENT_CONFIRMED = True`,
  D-75 amended 26 Dec). The WTS cases now carry an operator's words ("a car hits a pedestrian", "a car nearly hits
  a pedestrian")
- `scripts/report_frame_sheet.py`: a sheet of a report's cited frames, to judge sentences against frames

### Verification performed

- Reporter tests: 56 pass (one new test keeps step 1's question; the confirmed prompt is tested on an alert and a site)
- The five cases run on the stack for every step (reports 24-43), each sentence judged against its frame sheet in
  `docs/evidence/reports/omni-1408/`; `tc7` saved per step

### Not verified

- No second run of the confirmed prompt; the model's text changes between runs
- Single-camera reports 7 and 8 and the PDF not re-checked after the prompt change (39 and 40 are the same alerts)

### Result

Confirmed event: 4 of 5 headlines right and CY5 a near miss with no hit, but sentences contradicting their frames
in 3 of 5 and #67 still "unclear". Numbers in `results.md` (OMNI-1408).
