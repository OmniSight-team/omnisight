# Context notes — Sprint 12 · Cyrine (Slice 15: Integrations, MCP)

13 – 19 Dec 2026, branch `slice-15-mcp`. Tickets in `docs/tickets/week-12-mcp.md`; Ahmad's slice 13 is in
`week-12-reports.md`, its notes in its own file. Entries are added as each ticket closes.

---

## OMNI-1500 · Set up, and the decision

### Why this ticket exists

FR-8 asks that outside software can use search, analysis, prediction and live alerts. Phase A (§3.3.3) says how:
an MCP server built with FastMCP, three tools and one live alert stream over a persistent session. Before any code,
the transport, the four capabilities' inputs and outputs, the keys, scopes and the rate limit had to be fixed, so
the next five tickets build to one written contract.

### What was done

2026-12-14 (a day late: the ticket was Sunday's).

- **Git:** `slice-15-mcp` exists locally and on GitHub, level with `origin/main` (`a23fc38`). The database was
  already at the head migration `d5f2b8c4a6e1`, which is the `down_revision` OMNI-1501's migration takes. The admin
  user exists, so `seed_admin.py` was not needed
- **Data for search, only partly done:** Ahmad's shared `ready` folder (a Drive shortcut, read with
  `add_from_drive.py --ready "G:/.shortcut-targets-by-id/<id>/ready"`) holds **3** videos (`park-gemini.mp4`,
  `000284.mp4`, `Shoplifting027_x264.mp4`), all already in this database with scene and action vectors: 1,176
  admitted segments. The **9 VIRAT demo videos are not in that folder**: they were loaded on Ahmad's stack by the
  upload path and Colab vectors (OMNI-702, OMNI-710), never as `ready` folders. Waiting on Ahmad
- **Phase A read** (the book's docx, `OmniSight_Project_Book_PhaseA_v7N.docx`): §3.3.3, FR-8, TC-8. Phase A places
  FastMCP **inside** the query service; the ticket gives it its own container. Recorded as a deviation in D-73
- **What the backend already offers**, checked so the tools are wired to real routes: the fused search
  (`GET /search`), the alert list (`GET /alerts`, filters and limit), pfm's forecast at a segment
  (`GET /predict/{segment_id}`, D-68). Roles: operator, analyst, admin; search allows all three, alerts every
  signed-in role
- **FastMCP version:** 4.2.9 is the newest on PyPI (released 2026-12-12); `mcp` (the SDK) is 2.3.0
- **D-73 written** in `decisions.md`: the separate `mcp` service as a thin client of the query API; Streamable HTTP
  at `https://localhost/mcp`; the four capabilities' inputs and outputs; keys (`osk_…`, SHA-256, shown once, acting
  as one user, never past that user's role); scopes; every check, log and the 60-calls-per-minute limit in the query
  service; the refusal answers (401, 403, 429)

### Verification performed

- `add_from_drive.py --ready …` listed the 3 ready videos as "in the system, scene + action in"
- One fused search through the real API (`/api/search?q=a person walking&mode=fused&k=3`, as the admin) returned 3
  results from `park-gemini.mp4`, in 19.4 s (the first call loads the text encoder)
- `alembic current` = `alembic heads` = `d5f2b8c4a6e1`

### Not verified

- The search on the **9 VIRAT** videos: they are not on this machine
- Whether FastMCP 4.2.9 can send resource-updated notifications (D-73's live stream); checked when the server is
  built (OMNI-1502 / 1503)
- There are **no alerts** in this database, so `get_predictive_alerts` and the stream will be tested with synthetic
  alerts (as TC-8 asks)

### Result

The contract is written (D-73) and the branch and database are ready for OMNI-1501. Search works on the 3 shared
videos; the 9 VIRAT ones are still to come from Ahmad.
