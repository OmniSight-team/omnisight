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

---

## OMNI-1501 · Scoped keys: tables and API

### Why this ticket exists

An outside agent must reach OmniSight without a login (FR-8), but only with what it was given (NFR-7). D-73 fixed
how: a key that acts as one user, with scopes, stored only as a hash, revocable at once. This ticket builds the keys,
the call log's table and the admin API, before the MCP server (OMNI-1502) has anything to check against.

### What was done

2026-12-14.

- **Tables**, one migration `2638bc129ee8_api_keys_and_api_requests` with `down_revision` `d5f2b8c4a6e1` (the head of
  `main` on Sunday, as the shared rules ask): `api_keys(id, name, user_id, key_hash, scopes, created_at,
  last_used_at, revoked_at)` and `api_requests(id, key_id, tool, args_summary, latency_ms, status, at)`. Scopes are a
  JSONB list, so `models.py` needed no new import (Ahmad also edits it). A deleted user takes their keys, a deleted
  key its log rows; `key_id` is NULL for a call with no known key (logged from OMNI-1503). Indexes: `key_hash`
  unique, `(key_id, at)` for the rate limit's count, `at` for the log
- **`services/query/app/integrations.py`**, admin only:
  - `POST /integrations/keys {name, scopes, user_id?}` → `{id, name, key, scopes, user_id}`, 201; the key
    (`osk_` + `secrets.token_urlsafe(32)`, 47 characters) is in this answer only. `user_id` is D-73's optional
    "an active user the admin names"; without it the key is the admin's
  - `GET /integrations/keys`: every key, revoked ones too, newest first, with its user's email and role; never the
    key or its hash
  - `DELETE /integrations/keys/{id}`: sets `revoked_at`; a second revoke keeps the first time; 404 if unknown
  - `GET /integrations/log?key_id=&limit=`: the calls, newest first, with the key's name
- **The check every agent call will use** (OMNI-1503 puts it on the tools' routes): `agent_key` reads the key from
  the database on every call (401 `invalid or revoked key` for none, unknown, revoked, or a disabled user) and
  records `last_used_at`; `require_scope(scope)` adds 403 `key lacks scope …` and 403 `insufficient role` when the
  user's **current** role may not use it. `SCOPE_ROLES` copies the role list of the dashboard's route for each scope
  (today every role, for all four). At creation, a scope the user's role cannot use is refused (422)
- **`GET /integrations/agent/whoami`** (added, not in the ticket): who a key acts as and its scopes, valid key, no
  scope. It was needed to test "refused on its very next call" before the tools exist, and is what OMNI-1504's
  connection test calls first
- **`main.py`**: the router's import and include each on its own line, in alphabetical place (after `forecasting`),
  away from where Ahmad's `reports` lines go

### Verification performed

- `services/query/tests/test_integrations_keys.py`, 36 tests, pass: the key shown once and only its SHA-256 stored;
  the list without key or hash; bad requests 422; inactive or unknown user 422; admin only (operator and analyst 403,
  no login 401, on all four routes); **a revoked key refused on its very next call**; a key acts as its user and
  follows a role change; a disabled user's key refused; a key is never accepted on the dashboard's routes (401 on
  `/integrations/keys`, `/admin/ping`, `/alerts`, `/auth/me`); wrong scope 403; **never past the user's role**: a
  scope the role cannot use refused at creation, and taken away at call time when the role no longer allows it
  (both shown by narrowing `SCOPE_ROLES` in the test, since today every role may use every scope); the log newest
  first and filtered by key
- `services/query/tests`, all **465 pass** (3 min 30 s)
- The migration on the test database: `downgrade -1` to `d5f2b8c4a6e1`, `upgrade head` back to `2638bc129ee8`
- **On the running stack** (migrated, query restarted), through nginx at `https://localhost/api`: created a key
  (`search`, `alerts:read`) as the admin → `whoami` 200 → `DELETE` 200 → `whoami` 401 `invalid or revoked key`; the
  list shows it used and revoked

### Not verified

- The whole repository's `uv run pytest`: on this laptop the environment has only the shared package, so
  ingestion's, pfm's and ai_workers' tests fail to import `cv2` before running (25 collection errors). Not caused by
  this ticket; their code is untouched
- Rate limiting and writing to `api_requests`: OMNI-1503

### Result

Keys can be created, listed and revoked by an admin, are stored only as a hash, and are refused on their next call
once revoked. A key cannot be given, or keep using, a scope its user's role does not allow.
