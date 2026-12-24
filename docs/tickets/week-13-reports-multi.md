# Sprint 13 · Ahmad — Slice 14: Reports finished, and reports across several cameras

**Wed 23 Dec – Thu 24 Dec 2026 · branch `slice-14-reports-multi`** · two days
Board: OmniSight Phase B · Assignee: Ahmad

> **By Thu 24 Dec:** a report can be **opened at every cited moment**, **edited, finalised and downloaded as a PDF**,
> its opening line **names what happened** when the frames show it, and a report can be built from **several cameras
> watching the same scene** (WTS, AI City Challenge Track 2), with every line saying which camera it comes from.

**Covers:** FR-7 (second half) · TC-7 (second half) · SM-6
**Algorithm:** Algorithm 6 as D-74 set it, now with its **spatial term** (line 7) and **FOV filter** (line 9) for real:
cameras of one site, with a hand-set overlap between them.
**Ships in:** `services/reporter/` · `services/query/` · `frontend/` · `notebooks/`

**Rules:** branch from today's `master` (both week-12 branches are merged). **Push at the end of each day**, even
unfinished. If a day runs over, the rest moves to **Sun 27 Dec**, not later.

---

## The plan, day by day

| Day | Ticket |
|---|---|
| **Wed 23** | OMNI-1400 · Decision first · OMNI-1401 · Clickable citations · OMNI-1402 · The report names the event · OMNI-1403 · Edit, finalise, PDF |
| **Thu 24** | OMNI-1404 · WTS: a small multi-camera set · OMNI-1405 · Reports across cameras · OMNI-1406 · TC-7 (second half) and SM-6 · OMNI-1407 · Docs and push |
| **Fri 25** | OMNI-1408 · Reports say what happened |

---

## OMNI-1400 · The decision, before any code · Wed 23 Dec

- [ ] **Git first:** `git checkout master`, `git pull origin main`, `git checkout -b slice-14-reports-multi`,
      `git push -u origin slice-14-reports-multi`
- [x] **D-75**, written before building:
  - **Sites:** a *site* is a group of cameras that watch the same place. Each pair of cameras in a site has an
    **overlap** in [0, 1], set by hand (1 = same view, 0 = unrelated). Algorithm 6's `spatial` term becomes: 1 on the
    report's own camera, the overlap for another camera of its site, 0 for cameras outside the site. The FOV filter
    (line 9) keeps only cameras of the site
  - **Where a multi-camera report starts:** from a confirmed alert on a camera that belongs to a site, **or** from a
    **manual incident** (an operator picks a site and a time) when the footage has no forecaster alert (WTS has none)
  - **Time across cameras:** cameras of one site share one clock; for WTS, a scenario's views are taken as aligned
    from their start (checked by eye in OMNI-1404, and recorded if not)
  - **Naming the event:** the report gets a **headline**: one short line naming what happened ("A pedestrian is hit
    by a car"), written by the same model call, **only from what the cited frames show**, with citations like every
    sentence; if the frames do not show it, the headline says so ("Unclear from the evidence"). The alert's type
    ("crime", "crash") is given to the model as a hint, not as a fact to repeat
  - **Editing:** an operator may edit the text and then **finalise** it; finalised reports are read-only; the
    original model text is kept next to the edit
  - **PDF:** made on the server from the same data as the Report page (library named and pinned)

## OMNI-1401 · Clickable citations · Wed 23 Dec

- [x] Every citation in the report (`[C3@14:05:02]`, `[V12@0:34.5]`) is a **link**
- [x] Clicking it opens the **video at that moment** (a player on the Report page or a modal), with the cited frame
      shown next to it
- [x] Works for a camera's recording and for an uploaded video; a citation whose footage is gone shows "footage not
      available", not an error

## OMNI-1402 · The report names the event · Wed 23 Dec

- [x] The structured answer gets a `headline` with its own `cite` list (D-75); shown at the top of the report, in
      the list, and in the PDF
- [x] The grounding check covers the headline like any sentence (uncited → flagged)
- [x] Re-run on alerts **#67 (shoplifting)** and **#66 (crash)**: does the headline name the theft and the crash?
      Recorded as it comes, good or bad

## OMNI-1403 · Edit, finalise, PDF · Wed 23 Dec

- [x] Report page: **Edit** (text only), **Save**, **Finalise**; after finalising, no more edits; `finalised_at` and
      who finalised it stored
- [x] **Download PDF:** headline, opening line, timeline with times and cameras, evidence thumbnails with their
      citation ids, alert details, model and time generated, and "edited by …" when edited
- [x] Roles: operators and admins edit and finalise; viewers only read and download
- [ ] **Push the branch tonight**

## OMNI-1404 · WTS: a small multi-camera set · Thu 24 Dec

The WTS dataset was shared with Ahmad on 8 Sep (Google Drive folder `WTS_DATASET`, train/val).

- [x] Pick **3 to 5 scenarios**, each with **2 to 4 overhead views** of the same event; download only those (not
      the whole dataset)
- [x] Each scenario becomes a **site**; each view a **camera** in it; overlaps set by hand and written in D-75
- [x] Encode them with the same pipeline as the other uploads (`uploads_to_encode` → the Colab notebook), and check
      both vector collections have them
- [x] Check by eye that the views of one scenario line up in time; if not, the offset is recorded and used
- [x] `docs/dataset-layout.md`: which scenarios, which views, where they are

## OMNI-1405 · Reports across cameras · Thu 24 Dec

- [x] **Manual incident:** an operator picks a site and a time on the Reports page → **Generate report** (same
      background job and statuses as a report from an alert)
- [x] Evidence comes from **all cameras of the site**, ranked with the new spatial term; the 2-frames-per-bin limit
      stays; the kept frames should come from **more than one camera**
- [x] Timeline lines say **which camera**; the Report page shows evidence grouped by camera
- [x] A single-camera report still works exactly as before (reports 7 and 8 unchanged when re-run)

## OMNI-1406 · TC-7 (second half) and SM-6 · Thu 24 Dec

- [x] **SM-6:** reports for **at least 2 WTS scenarios**, each citing **at least 2 cameras**
- [x] `python -m reporter.tc7` on them: every sentence cited, cameras ≥ 2
- [x] Read each report **against WTS's own captions** for that scenario: what it gets right, what it misses or
      invents. Recorded honestly
- [x] Time per report (warm model) recorded
- [ ] Screenshots into `docs/evidence/reports/`: a multi-camera report, a clicked citation, the PDF, an edited and
      finalised report
- [x] `docs/results.md` entry; TC-7 and SM-6 rows in the tracker

## OMNI-1407 · Docs and push · Thu 24 Dec

- [x] `docs/requirements-tracker.md`: FR-7, TC-7, SM-6
- [x] `docs/architecture/slice-14-reports-multi.md`: sites, manual incidents, the spatial term, PDF
- [x] `docs/known-issues.md`: anything left open
- [ ] **Push the branch.** Merge into `master` with Cyrine's next branch on Sat 2 Jan

---

## OMNI-1408 · Reports say what happened · Fri 25 Dec

**Why:** OMNI-1402 and OMNI-1406 showed the reports get the cameras and the order right, but **never name the event**:
no collision (SN19, SY1), no near miss (CY5), "Person exits the store" on the shoplifting (#67), and report 22 says
"a pedestrian is crossing" on frames that show him lying in the road. Report 20 showed the model **does see the fall
when told what to look for**. Goal: the headline and the timeline say what happened, without inventing it.

**The test set, fixed before any change:** alert **#67** (shoplifting), alert **#66** (crash), WTS **SN19** (hit),
**SY1** (hit, falls, gets up), **CY5** (near miss, **no hit**: the control that catches a model just repeating the
hint). Same incident times as OMNI-1402 and OMNI-1406.

**Pass:** at least **4 of 5** headlines name the event correctly (theft, crash, hit, hit, near miss without a hit),
**no sentence contradicts its own frames**, `reporter.tc7` still passes, and CY5 does **not** say the car hit anyone.

Try the steps **in this order**, run the whole test set after each, record each result in `docs/results.md`, and
**stop at the first step that passes**:

- [x] **Step 0 · Decision first:** amend D-75 with this plan and the pass rule above
- [ ] **Step 1 · Ask the question, don't just describe:** the prompt gives the incident type as a **question to
      check**, not a fact ("Is there a collision between a vehicle and a person? A theft? Answer from the frames:
      yes, no, or unclear, citing the frames that show it"), and lists the possible outcomes (for traffic: hit, near
      miss, nothing). The answer becomes the headline. For a manual incident the operator's description is the
      question
- [ ] **Step 2 · Sharper frames:** raise the frame size sent to the model from 448 px to **896 px** long side (the
      server's `MAX_PIXELS` in `modal_app.py` with it; redeploy), and around the incident moment keep **more frames
      close together** (for example 4 per 2 s bin within ±3 s of the incident, 2 per bin elsewhere)
- [ ] **Step 3 · Look first, then write:** two model calls: first describe **each bin by itself** (short, cited),
      then write the report **from those descriptions and the frames** (the separate deviation D-74 already allows
      for)
- [ ] **Step 4 · A stronger model**, only if steps 1-3 fail: the newest Qwen-VL that fits one Modal GPU (checked and
      pinned at that date), its GPU and cost per hour recorded; the same test set
- [ ] Re-check: single-camera reports 7 and 8 and the PDF still work
- [ ] `docs/results.md`: one table, the 5 cases × each step tried (headline, right or wrong, contradictions, `tc7`,
      time). Tracker: SM-6 and the OMNI-1402 row updated. **Push**

