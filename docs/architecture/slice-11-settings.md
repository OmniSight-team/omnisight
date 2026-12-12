# Slice 11 · Settings: one forecasting service, a head per setting, and the transfer test

A camera has a **setting** (surveillance, traffic or sports). The one `pfm` service holds one model: a shared
backbone and one head per setting it forecasts for. A **registry** says which setting is served by which head, with
its window and alarm line; a setting with no entry is searched but never forecast, and the page marks it. SM-5 asks
whether a backbone trained on one setting helps another that has little data. Built in OMNI-1100 to OMNI-1107
(D-71, D-72).

```mermaid
flowchart LR
    subgraph served["services/pfm · served run pfm-v5a-s1-e14 (models/trained/pfm)"]
        BB["shared backbone<br/>project · position · summary · Transformer<br/>width 128, 2 layers, 4 heads"]
        HU["head ucf_crime<br/>Event / Normal + Δt"]
        HC["head ccd<br/>Event / Normal + Δt"]
        REG{{"settings registry (D-72)<br/>surveillance → ucf_crime · 30 s window, 1 s step · θ 0.6281 · 'crime'<br/>traffic → ccd · 5 s window, 0.5 s step · θ 0.0581 · 'crash'<br/>sports → no entry"}}
        RUN["run.json 'settings'<br/>a new entry + head file<br/>(refused unless trained on this backbone's digest)"]
        SC["scorer / replay<br/>serving(domain): head or None"]
        API1["GET /settings · GET /predict/{segment}"]
    end

    CV[("clip_vectors<br/>payload domain = camera's setting,<br/>else video's camera, else dataset")]
    PG[("Postgres<br/>cameras.domain · alerts")]

    subgraph query["services/query"]
        FS["GET /forecasting/settings<br/>one row per setting: forecasting yes / no"]
        AL["GET /alerts?domain=<br/>each alert's setting"]
        CAM["cameras (admin edits the setting)<br/>GET /cameras/live: domain"]
        SM5["GET /metrics/sm5<br/>sm5_result.json"]
    end

    subgraph page["Browser"]
        UI["camera form: Setting · Setting column<br/>wall tile and camera page: 'Search only, no forecasting'<br/>Alerts: setting pill + filter"]
    end

    subgraph colab["Colab GPU (D-71) · the transfer test, never served"]
        SRC["source: CCD only, recipe A<br/>seeds 0-2"]
        TR["transfer arm: source backbone frozen<br/>fresh UCF-Crime head, only the head trains"]
        SCR["scratch arm: same model,<br/>everything from random"]
        SL["10% slice of UCF-Crime train<br/>98 videos, 6,510 samples · 120 epochs, 3,120 steps"]
        HO["held-out once (OMNI-1104)<br/>within-window AUC, lift"]
    end

    BB --> HU & HC
    REG --> SC
    RUN --> REG
    CV -->|"window up to now"| SC
    SC -->|"head for the setting"| BB
    SC -->|"run ≥ θ: one alert"| PG
    API1 --> FS
    REG --> API1
    PG --> AL & CAM
    FS & AL & CAM & SM5 --> UI
    SRC -->|"backbone digest checked"| TR
    SL --> TR & SCR
    TR & SCR --> HO -->|"write_sm5_result.py"| SM5
```

## What to know when reading it

- **One model, one head per setting.** The backbone turns a window of clip vectors (each minus the window's first,
  D-65) into one summary; a setting's head turns that into Event or Normal and a time. Surveillance uses the
  `ucf_crime` head on a 30 s window, traffic the `ccd` head on 5 s; each has its own alarm line `θ_d` from the 10%
  rule on its validation normal windows (D-59, D-65).
- **The registry decides, nothing else.** The scorer, the replay and `/predict` ask `serving(domain)`; it returns an
  entry only if the model has its head and the run gives it a `θ`. No entry: no score, no alert, never a nonsense one
  (`/predict` answers 422). The page asks the same registry (`GET /settings`, passed on by query), so it never decides
  by itself which setting has a model.
- **A new setting joins without touching the others (NFR-6b).** It is an entry in the run's `run.json` with a head file
  trained on the served backbone; the file carries the backbone's digest and is refused on another backbone, and an
  entry never replaces an existing domain or head. Tested with a fake sports head: surveillance and traffic answer bit
  for bit as before (OMNI-1105). No real new setting was trained.
- **Sports has no entry.** Sports forecasting was dropped with the supervisor (SoccerNet cannot be downloaded); a
  sports camera is searched only and marked "Search only, no forecasting" (OMNI-1106, 1107).
- **Where a setting comes from.** The admin sets it on the camera. Each clip vector is tagged with its footage's
  setting when encoded (camera, else the video's camera, else the dataset it was loaded from), and the scorer picks the
  head from that tag; an alert shows the same setting, worked out when read. Changing a camera's setting does not
  re-tag what is stored (K-43).
- **The transfer test (SM-5, D-71) is a training experiment, not part of the service.** Source: a backbone trained on
  CCD alone. Transfer: that backbone frozen (its digest checked unchanged after training) with a fresh UCF-Crime head;
  scratch: the same model trained from random. Both on the same 10% slice of UCF-Crime's training videos, the same
  seeds and the same 3,120 steps; each run's epoch picked on validation; held-out used once. Result: within-window
  AUC 0.6771 against 0.4022, **+68.3%, pass**, with scratch below chance (K-42). Served read-only at
  `GET /metrics/sm5`; nothing from it is served as a model.
- **Known limits** (`results.md`, `known-issues.md`): one direction only (traffic → surveillance; CCD is too near its
  ceiling to show a lift); both arms rank far seconds above close ones during training (K-42); live cameras make no
  clip vectors on the laptop, so the proof uses replay cameras (D-70).
