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
