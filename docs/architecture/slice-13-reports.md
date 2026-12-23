# Slice 13 · Incident reports: Algorithm 6 on one camera, written by Qwen2.5-VL

An operator (or analyst) confirms an alert and asks for a report. A background `reporter` service gathers the
evidence around the alert (Algorithm 6, Phase A §3.5.6 and Appendix B.6, on **one camera**), sends it to
Qwen2.5-VL-7B on our own Modal deployment, and stores a cited account: an opening and a timeline, every sentence
pointing at the frames it rests on. A sentence that cites nothing is flagged, never shown as fact. Built in OMNI-1300
to OMNI-1306 (D-74).

```mermaid
flowchart LR
    subgraph page["Browser"]
        AL["Alerts page<br/>confirmed alert → Generate report"]
        RP["/reports/{id}<br/>progress every 2 s · the account with citations<br/>'not cited' tag · evidence frames · footage · window"]
        RL["/reports<br/>list, filters: camera, date, status"]
    end

    subgraph query["services/query"]
        API["POST /reports/generate · GET /reports · GET /reports/{id}<br/>operator and analyst only · a confirmed alert only<br/>one report per alert unless it failed"]
    end

    PG[("Postgres<br/>reports: status, account, generation details<br/>report_citations: id, segment, camera / video, time, rank")]

    subgraph reporter["services/reporter (one at a time, polls every 2 s)"]
        CL["claim the oldest queued<br/>FOR UPDATE SKIP LOCKED"]
        EV["evidence (Algorithm 6, lines 1-10)<br/>Q_text from the alert (no trace: slice 12 skipped)<br/>±30 s of the alert's footage, pinned model revisions"]
        RR["re-rank 0.5 similarity · 0.3 closeness in time · 0.2 camera<br/>top 12, at most 2 per 2 s bin (deviation, D-74)<br/>2 s bins · ids C3@14:05:02 / V12@0:34.5"]
        NA["narrative (line 11): one model call<br/>frames ≤ 448 px, grouped by bin<br/>JSON answer: each sentence {text, cite: [ids]}<br/>ids limited to the report's by the schema"]
        GR["grounding: a sentence is cited only if<br/>it names ids, all from the evidence<br/>else flagged 'not cited'"]
    end

    AW["ai-workers<br/>SigLIP 2 and InternVideo2 text encoders"]
    QD[("Qdrant<br/>frame_vectors · clip_vectors")]
    FR[("frame and thumb volumes")]

    subgraph modal["Modal (our account, D-74)"]
        VL["vLLM 0.21.0 · Qwen2.5-VL-7B-Instruct @ cc59489<br/>GPU: L4, else A10G, else L40S<br/>proxy token · scales to zero after 10 min · at most 1 container"]
    end

    FK["fake backend (tests, VLM_BACKEND=fake)<br/>marked 'Not written by a vision-language model'"]

    AL -->|"alert id"| API
    API -->|"queued"| PG
    PG --> CL --> EV
    EV -->|"Q_text"| AW
    EV -->|"3 searches: frame by text,<br/>clip by text, clip by the alert's clip"| QD
    EV --> RR --> NA
    FR -->|"images"| NA
    NA -->|"OpenAI-compatible call"| VL
    NA -.->|"or"| FK
    NA --> GR -->|"done, or failed with the reason"| PG
    PG --> API --> RP & RL
```

## What to know when reading it

- **One camera only.** Algorithm 6 assembles evidence across cameras with overlapping views; this slice uses only the
  alert's own footage (the plan's fallback). Multi-camera assembly, the view overlap and SM-6 are slice 14.
- **The query comes from the alert, not from a verification trace.** Algorithm 6 starts from the cascade's trace;
  slice 12 (the cascade) is skipped, so `Q_text` is made from the alert with a fixed template (D-74, deviation).
  Qwen is kept out of the live alert path and used here, after an operator confirms, where a short wait is fine.
- **A replay alert's evidence is the stored clip.** A replay camera's alert frame belongs to a stored video, so the
  window is that video's ±30 s and the citations are `V{video}@m:ss.s`; a live camera's are `C{camera}@hh:mm:ss`.
  On the laptop live cameras have no clip vectors (D-32), so only the frame search finds anything for them (K-48).
- **Two changes from Phase A, both in D-74 (18 Dec):** at most 2 frames per 2 s bin in the top 12 (as written, alert
  67's 12 frames fell within 1.3 s, one bin, a one-line "timeline"); and the citations are a `cite` list inside the
  structured answer (as written, the model wrote no bracketed ids). Report 6 is the run as written, kept as the record.
- **One model call per report**, as Algorithm 6's line 11 says: all bins and their frames in one prompt, one answer.
- **Grounding checks citations, not content.** A sentence must cite ids from this report's evidence; whether the
  frames show what the sentence says is not checked (no second model, D-74). Report 7 has one sentence its frames do
  not show.
- **Statuses:** queued → gathering_evidence → writing → done, or failed with the reason (no evidence in the window,
  the model not set up or unreachable, an answer that does not parse). Nothing half-written is kept; a report caught
  by a restart is queued again.
- **The model runs only on our Modal deployment** (our code, our pinned weights, our account; footage goes nowhere
  else). Without `VLM_URL` a report fails with "not configured"; the fake backend is for tests and the pages only,
  and its reports say so.
- **Measured (OMNI-1301, OMNI-1306, results.md):** a warm call p50 1.13 s (8 frames); a report 17–26 s from request to
  done with a warm model on an A10G. The cold start was not measured.
