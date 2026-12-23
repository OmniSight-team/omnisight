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
