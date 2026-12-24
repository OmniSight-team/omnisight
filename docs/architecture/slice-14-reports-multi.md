# Slice 14 · Reports finished, and reports across the cameras of a site

Slice 13's report on one camera, finished and widened. An operator (or analyst) can now ask for a report on an
incident they saw, not only on an alert; when the footage belongs to a **site** (cameras or videos that watch the
same scene, with a hand-set overlap per pair), Algorithm 6 searches every camera of the site on one clock and keeps
the evidence of the cameras that see the scene. Each report gets a cited headline, its citations open the footage at
that moment, and it can be edited, finalised and downloaded as a PDF. Built in OMNI-1400 to OMNI-1406 (D-75).

```mermaid
flowchart LR
    subgraph page["Browser"]
        AL["Alerts page<br/>confirmed alert → Generate report"]
        MI["Reports page: manual incident<br/>site · 'seen on' camera · time · what you saw"]
        RP["/reports/{id}<br/>headline · timeline with each line's cameras<br/>evidence grouped by camera · Edit · Finalise · PDF"]
        CV["citation viewer<br/>a video paused at the moment<br/>or a camera's stored frames ±5 s"]
        SA["admin: /sites API<br/>members, overlaps, offsets"]
    end

    subgraph query["services/query"]
        API["POST /reports/generate {alert_id | incident}<br/>GET /reports · GET /reports/{id}<br/>PUT /reports/{id}/edit · POST /reports/{id}/finalise"]
        FRA["GET /reports/{id}/citations/{cite}/around<br/>GET /reports/{id}/frames/{segment}<br/>only frames within 5 s of a cited one"]
        PDF["GET /reports/{id}/pdf<br/>ReportLab 5.0.1, made on the server"]
        SIT["/sites: admins write, every role reads"]
    end

    PG[("Postgres<br/>reports: alert_id or incident, headline, edit, finalised<br/>report_citations<br/>sites · site_members (position, offset_s) · site_overlaps (0-1)")]

    subgraph reporter["services/reporter"]
        INC["the incident: an alert's frame, or the manual<br/>incident's nearest stored frame within 30 s<br/>its footage's site, if any"]
        EV["window: ±30 s on the site's clock<br/>one clause per member (its time − its offset)<br/>3 searches, top 50 each across the site"]
        RR["re-rank 0.5 similarity · 0.3 time · 0.2 spatial<br/>spatial = 1 own camera, overlap for another, 0 outside<br/>top 12: ≤ 2 per 2 s bin (D-74), ≤ 6 per camera on a site (D-75)"]
        FOV["line 9: drop cameras with overlap 0<br/>bins and ids: site clock for order, own time in the id"]
        NA["one model call: frames by bin, each labelled 'camera N'<br/>JSON: headline · opening · timeline, every sentence cited<br/>at most 2,048 output tokens"]
        GR["grounding: headline and every sentence<br/>cited from the evidence, else 'not cited'"]
    end

    QD[("Qdrant<br/>frame_vectors · clip_vectors")]
    VL["Modal: Qwen2.5-VL-7B (slice 13)"]

    AL & MI -->|"alert id or incident"| API
    SA --> SIT --> PG
    API -->|"queued"| PG --> INC --> EV
    EV --> QD
    EV --> RR --> FOV --> NA --> VL
    NA --> GR -->|"done or failed"| PG
    PG --> API --> RP
    RP --> CV --> FRA
    RP --> PDF
```

## What to know when reading it

- **A site is set up by hand.** An admin groups cameras or videos (all of one kind, each in at most one site),
  orders them (camera 1 = the clearest view) and sets an overlap between 0 and 1 for each pair; a pair with none is
  0. The three WTS scenarios (AI City Challenge Track 2) are sites 1-3, overlaps judged by eye on their frames
  (D-75, OMNI-1404); it is not a measured field-of-view overlap.
- **One clock per site.** A camera's time is wall-clock already; a video's is seconds from its start plus the
  member's offset (0 on WTS: the views start together). Ordering, closeness in time and the 2 s bins use the site's
  clock; a citation id keeps the footage's own time (`V3249@0:36.6`), so clicking it opens the right moment.
- **The spatial term is Algorithm 6's line 6** (the ticket said 7): 1 on the incident's camera, the pair's overlap on
  another, 0 off the site. On footage in no site it is 1 for everything, and a report is exactly slice 13's
  (reports 7 and 8 re-run as 15 and 16: the same frames, ranks and prompt).
- **Two limits on the top 12, both deviations:** at most 2 per 2 s bin (D-74), and on a site at most 6 from one
  camera (D-75, 24 Dec). Without the second, the incident's own camera filled every bin (report 17: 12 of 12 from
  one camera of four). Which cameras fill the rest is up to the three searches, which take their top 50 across the
  whole site, so a camera whose frames match the text better wins, even with a lower overlap.
- **Line 9 runs after the top 12, as Phase A orders it**, so an overlap-0 camera can take places and then be dropped:
  a report can keep fewer than 12. On the WTS sites no pair is 0, so nothing is dropped there.
- **A manual incident** is stored on the report (site, camera position, time, description) with no alert. Its
  description becomes the search text ("{domain} footage of an incident" when empty); it strongly steers what the
  model sees (report 20, told "a car hits a pedestrian", saw the fall that report 22, told "a car and a pedestrian",
  missed).
- **The headline** is written in the same call, last (the model names the event after describing the frames),
  shown first, and checked like any sentence; "Unclear from the evidence" is the one uncited line allowed.
- **Editing keeps the model's text.** The edit is stored beside it and checked the same way; "Show the model's text"
  brings the original back. Finalise makes the report read-only for good. Operators and analysts edit and finalise;
  admins read and download.
- **The citation viewer** shows a video paused at the cited second, or, for a camera (which keeps frames, not video,
  K-29), its stored frames from 5 s before to 5 s after. The report serves those frames itself, only near its own
  citations, so an analyst can open them.
- **Grounding still checks citations, not content.** `reporter.tc7` also requires 2 cameras cited on a site
  report. A sentence that cites a real frame but says the wrong thing passes: report 22 says "a pedestrian is
  crossing" on frames of him lying in the road.
- **Measured (OMNI-1406, results.md):** three WTS scenarios, one report each: 2, 3 and 2 cameras cited, order right,
  two of three pass the citation check (TC-7 second half: pass); none names the collision or near miss (SM-6:
  partial). 22-33 s per report with a warm model. Preliminary: one run each.
