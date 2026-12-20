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

## OMNI-1502 · The MCP server and its three tools

### Why this ticket exists

FR-8 asks for outside AI agents to use OmniSight through MCP (Phase A §3.3.3). This ticket builds the server and the
three tools, wired to the real query API, so an agent with a scoped key (OMNI-1501) can search, analyse a moment and
read the alerts.

### What was done

- **Query side, `app/integrations_agent.py`** (new; included by `integrations.py`, so `main.py` keeps one router
  line): `GET /integrations/agent/search`, `/segments/{id}/analysis`, `/alerts`. Each checks the key, its scope and
  its user's current role, then calls the dashboard's own function as that user: `search.search` (fused, no
  per-footage cap), `alerts.list_alerts`, and pfm's `/predict/{id}` for the forecast. The analysis gives the kept
  frames of the same video (or the same camera's live frames) within ±10 s, in time order; a missing forecast comes
  with a `forecast_note` saying why (no clip vector, no setting, pfm down or unreachable). Alerts leave out
  reviewers' and assignees' emails
- The key checks moved from `integrations.py` to **`app/integrations_auth.py`**, so the agent routes and the admin
  routes share them without a circular import
- **`services/mcp/`**: FastMCP 4.2.9, Streamable HTTP at `/mcp`. `backend.py` (a `Backend` protocol and
  `QueryBackend`, httpx to the query service with the agent's key), `schemas.py` (the tools' output models),
  `server.py` (`build_server`), `main.py`, its own `Dockerfile`. The service checks nothing and holds no secret: it
  reads the agent's `Authorization: Bearer osk_...` header and passes it on. A refusal comes back as an MCP tool
  error with the query service's message. `thumb_url` paths are made absolute with `OMNISIGHT_PUBLIC_URL`
- Shared files, own block only: the `mcp` service at the end of `docker-compose.yml`, a `location /mcp` in nginx
  (resolved per request, so nginx starts without `mcp`), one commented line in `.env.example`
- **Two small differences from D-73's table:** the analysis has no `captured_at` (the segments table does not store
  it; only Qdrant does), and the alerts tool answers `{alerts: [...]}`, not a bare list, because MCP's structured
  output must be an object
- **Lock file:** adding the package made `uv lock` try to build the `opencv-python` sdist (never installed; the
  override excludes it), which fails on Windows. A `[[tool.uv.dependency-metadata]]` entry in the root
  `pyproject.toml` gives uv its dependencies instead. In `uv.lock` only `certifi` changed version; the rest are the
  new packages. Ahmad's branch also changes `uv.lock`: re-run `uv lock` after merging
- **Build context:** the first `mcp` image build sent the whole repo (about 7 GB) and ran for 95 minutes (K-44). A
  `services/mcp/Dockerfile.dockerignore` (read by Docker only for this Dockerfile) cut it to 2.45 MB; the build then
  took about a minute. On the way Docker Desktop stopped starting containers and had to be restarted

### Verification performed

- `services/query/tests/test_integrations_agent.py`, 16 tests: scopes on every route; search passes the right
  arguments and maps the result; bad arguments 422; the analysis neighbours (in window, same footage, dropped frame
  and the moment itself left out, live camera frames); every pfm case; unknown or dropped segment 404; alerts without
  emails, status filter and limit
- `services/mcp/tests/test_tools.py`, 18 tests over real HTTP with a fake backend: the three tools discoverable,
  input and output schemas valid JSON Schema (draft 2020-12), read-only; the key and arguments passed on; answers
  match the output schema with absolute thumbnail URLs; bad arguments refused before the backend; no key refused;
  the backend's messages passed through
- **On the running stack** (2026-12-17, with OMNI-1503's run): FastMCP's client at `https://127.0.0.1/mcp` with a key
  of four scopes: the three tools listed; `search_video_semantics("a person walking", k=3)` 3 results with full
  thumbnail URLs; `analyze_temporal_action(134)` 50 neighbours and `forecast_note` "the forecaster is unavailable (no
  checkpoint ...: rules only)" (this laptop has no trained model); `get_predictive_alerts` 0 alerts (none in this
  database)

### Not verified

- A forecast in the analysis on the running stack: this laptop has no `models/trained/pfm/model.pt`; the 200 case is
  covered by the tests with a stand-in pfm
- The 9 VIRAT demo videos (OMNI-1500): still waiting on Ahmad's Drive

### Result

An agent with a key can list and call the three tools over MCP; each answer is what the dashboard shows that key's
user, and refusals carry the query service's reason.

## OMNI-1503 · Live alerts, authorisation, logging, rate limits

### Why this ticket exists

The fourth capability (the live alert stream) and what makes the integration safe to leave on: every call checked
as the dashboard would check it (NFR-7), logged, and limited per key so one agent cannot slow the product.

### What was done

- **One dependency for every agent route, `agent_call(tool, scope)`** in `integrations_auth.py`: the key (401), its
  scope and its user's current role (403), the rate limit (429), then the route; and in every case a row in
  `api_requests` with the tool, a short arguments summary (`query="person running" k=5`, at most 200 characters),
  the latency and the real status. Refused calls are logged too, under their key when the key is known (a revoked
  key still shows up), with no key otherwise. The row is written in its own session, so it never touches the
  route's (a first version committed on the route's session and expired the objects a test still held)
- **Rate limit:** 60 calls a minute per key, a sliding 60 s window counted from `api_requests` (survives a restart).
  Calls refused by the limit itself do not count, so a client that keeps trying gets back in a minute after its
  last counted call. Answer: 429, `Retry-After`, `rate limit: 60 calls per minute; retry in <n> s`
- **Two live routes:** `GET /integrations/agent/alerts/live` (the resource: the 20 newest alerts) and
  `/alerts/live/poll?after=<id>` (the stream's poll: alerts after that id, oldest first; without `after` only the
  newest id). Both need `alerts:stream`. The poll is not counted and is logged only when it delivers alerts
- **MCP side:** the resource `alerts://live`, and **`live.py`**: FastMCP 4.2.9 speaks MCP's 2026-07-28 protocol,
  where a client subscribes by opening a `subscriptions/listen` stream (no `resources/subscribe`). `LiveListen`
  replaces the SDK's listen handler and does what it does (acknowledgement first, frames tagged with the
  subscription id, other change events from the bus), plus: when the stream asks for `alerts://live`, it checks the
  stream's own key before the acknowledgement (a key without `alerts:stream` is refused with the query service's
  message), then polls every 1 s with that key and sends `notifications/resources/updated` for `alerts://live` when
  there are new alerts. A 401 or 403 at a poll ends the stream; any other failure is retried at the next poll

### Verification performed

- `services/query/tests/test_integrations_live.py`, 16 tests: live is the 20 newest without emails; both live routes
  need `alerts:stream`; the first poll only sets the start; a poll delivers what came after, oldest first; a revoked
  key refused at the next poll; every tool call logged with its arguments, latency and status (including 403, 404,
  422, an unknown key with no key id, a revoked key under its id); arguments cut to 200 characters; polls logged
  only when they deliver; over the limit 429 with the agreed message and `Retry-After`; the limit is per key; the
  window slides; polls neither count nor are limited; a revoked key refused at once whatever the limit
- `services/mcp/tests/test_live.py`, 11 tests over real HTTP (poll 0.1 s): the resource listed and read with the key;
  a refused read and a read without a key carry the reason; **a new alert reaches a subscribed client**; one event per
  batch; a key without the scope, or no key, refused at subscribe time; a revoked key ends the stream; a 503 does
  not; a stream that does not ask for alerts never polls
- Query integrations tests 68 pass, MCP tests 29 pass
- **On the running stack**, 2026-12-17, two runs (`results.md`, OMNI-1503): 10 synthetic alerts inserted into
  `alerts` while subscribed: each reached the client, median 0.62-0.68 s, max 1.06 s; each was in `alerts://live`
  when read. Revoking the key through the API ended the stream after 0.93 s, and the next tool call got `invalid or
  revoked key`. 61 calls in a row with a fresh key: 60 answered, the 61st `rate limit: 60 calls per minute; retry in
  55 s`. The log held every call with its status (200s, the 401 poll that ended the stream, the 401 tool call)

### Not verified

- An alert raised by the scorer itself (the synthetic ones are inserted into the table; the stream reads the table,
  so the path from there on is the same)
- Many subscribed agents at once, or a long-running stream (minutes, not hours)
- `https://localhost/mcp` from the host: since the Docker Desktop restart, Python clients that try `localhost`'s IPv6
  address first hang on this laptop; `127.0.0.1` answers in 40 ms (K-45)

### Result

A new alert reaches a subscribed agent in about a second, a revoked key is cut off within a second, every call is
logged, and no key can make more than 60 calls a minute.

## OMNI-1504 · The Integrations page

### Why this ticket exists

An admin needs to manage integrations without the API or code: see which keys exist and when each last called,
create and revoke them, watch what agents do, read what they can use, and confirm a setup works (FR-8).

### What was done

- **`frontend/src/app/(app)/integrations/`** (slice 15's folder), in the "Night shift" style of the Alerts page:
  - `page.tsx`: the endpoint (`<origin>/mcp`, with a copy button and a client config example); the keys table (name,
    whose user it acts as, scopes, **last called**, created, revoke with an inline confirm, revoked keys dimmed);
    **create a key** (name and the four scopes, each with the capability it opens; the key shown **once**, with Copy
    and "Test this key"); the **connection test**; the **recent calls** (when, key, tool, arguments, status in words,
    latency; filter by key; refreshed every 5 s with the keys, so "last called" moves); the documentation. Non-admins
    see "Only admins manage integrations" (the API refuses them anyway)
  - `api.ts`: the page's calls to `/api/integrations/*`. `@/lib/api-client.ts` is shared, so the page has its own
    small request helper built on its exported token functions
  - `mcp-test.ts`: the connection test is a small client of MCP's Streamable HTTP transport (JSON-RPC over `fetch`,
    the handshake-era protocol `2025-06-18`), so no MCP library is added to the shared `package.json`. It goes
    through the real `/mcp` with the key, as an agent would: connect (server, tools, resources), search "a person
    walking", analyse the first moment found, list alerts, read `alerts://live`; each step with its result or the
    server's refusal and its time. It reads the live resource once; the subscription itself is OMNI-1505's agent
  - `capabilities.tsx`: the four capabilities (what, scope, inputs, output, an example) and how to connect
- **Sidebar:** two lines in their own block after `SET_UP` (`BUILT_ROUTES.add`, `SET_UP.push`), so Ahmad's Reports
  entry does not touch the same lines. `/integrations` (admins only) was already in `omnisight_common.NAV_ROUTES`, so
  `nav.py` needed nothing
- The dev server did not see the new folder until the frontend container was restarted (Windows bind mounts send no
  file events): a new route needs `docker compose restart frontend`

### Verification performed

- `eslint` on the folder and the sidebar: no errors (one warning, the same `window.location.href` sign-out redirect
  the shared API client uses); `tsc --noEmit`: no errors in the source (two in Next's generated `.next/dev` file)
- Through nginx: `/integrations` 200; `GET /nav` for the admin includes `/integrations`
- **The connection test's exact sequence** (same headers, session id, event-stream parsing), as a script against the
  running stack at `https://127.0.0.1/mcp`: a key with four scopes passed every step (3 moments, 50 frames around the
  first with "the forecaster is unavailable ...", 0 alerts, live 0 alerts; session closed 200); a key with only
  `search`: search passed, the other three refused with `key lacks scope analyze`, `... alerts:read`,
  `... alerts:stream`; the revoked key: `invalid or revoked key`

### Not verified

- The page in a browser by Claude: Chrome rejects the dev certificate for the automated browser, and clicking past a
  certificate warning is not done for the user. Cyrine checks it on screen
- There are no frontend tests in the repository (no test runner in `package.json`)
- The page with the clearer result wording (below) has not been looked at again on screen; only lint and types
  were checked after it

### Result

Done. Cyrine checked the page at `https://localhost/integrations` with her own key: connect, search, alerts and the
live read passed, and analyse was refused with `key lacks scope analyze` because she had left that scope off, which
is the intended answer. Two changes came from her test:

- On the dev server (`localhost:3000`) the test failed with `Unexpected token '<'`, because only nginx routes `/mcp`.
  The test now says so in plain words ("no MCP server at ...: open OmniSight through nginx")
- The result lines were hard to read ("a person walking 3 ms"). Each now says what happened in a sentence ("found 3
  matching moments for \"a person walking\"", "listed 0 alerts", "key lacks scope ..."), and the time is shown as
  "took N ms". `eslint` (0 errors, the same one warning) and `tsc` (no errors) were run again after the change

## OMNI-1505 · The test agent, TC-8 and NFR-6a

### Why this ticket exists

TC-8 asks that an outside AI agent can reach every capability through MCP, including the live alerts, with no custom
integration code, and that revoking its key stops it (FR-8). NFR-6a asks that each major part can be replaced on its
own; here: a service swapped behind its interface with the MCP tools unchanged.

### What was done

- **`services/mcp/agent/tc8_agent.py`**, the test agent. It uses only FastMCP's stock client and generic MCP calls
  (list tools and resources, call a tool, read a resource, `listen`). `run_tc8(url, key, raise_alert, revoke)` runs
  twelve checks and returns a report:
  - discovery, with every input and output schema checked as JSON Schema (Draft 2020-12);
  - each tool's structured answer validated against its own output schema, and `alerts://live` against the alert
    list's;
  - synthetic alerts over the subscription, timed from commit to notification and then found in the resource;
  - revoke while subscribed: how fast the stream ends, and the next call's refusal.

  Run as a script, it is the harness for the stack: it signs in as the seeded admin from `.env`, makes a key with the
  four scopes, inserts the alerts into Postgres, revokes the key and removes the alerts. It uses `127.0.0.1` (K-45).
  It also prints a fingerprint of the tools an agent sees
- **`services/mcp/tests/test_agent_swap.py`** (NFR-6a): `FakeQueryService` is a second implementation of the
  `Backend` interface:
  - keys, scopes and revoke; search, analysis, alerts and the live poll, all from memory;
  - nothing shared with the query service.

  The tests:
  - the same `run_tc8` passes all twelve checks against `build_server(fake)` over Streamable HTTP;
  - the tools' fingerprint is the same with the real `QueryBackend` and with the fake;
  - a fake that breaks the search contract fails TC-8 by name;
  - the fake still decides scopes (a key without `alerts:stream` cannot subscribe).
- The agent's home is `services/mcp/agent/`, not `scripts/` (ownership rule); written in D-73's as-built note with
  where NFR-6a's swap is made

### Verification performed

- `uv run --package omnisight-mcp pytest services/mcp/tests`: 33 passed (4 new); `ruff check services/mcp`: clean
- **TC-8 on the running stack, four runs** (`docs/results.md`, OMNI-1505):
  - Runs 1 and 2 (right after Docker had to be started again) failed only search, with
    `the text encoder (ai_workers) is unreachable`, while ai_workers was still loading its models (K-26).
  - Runs 3 and 4 passed **12 of 12**: live latency median 0.640 s, max 1.105 s over 20 alerts; the stream ended
    0.92 s after the revoke, and the next call was refused with `invalid or revoked key`.
  - In all four runs, every alert arrived.
- The fingerprint printed by the stack run (`fe8f0f86247398c7`) equals the fake-backed server's
- The 40 synthetic alerts were removed by the harness; the 4 test keys are revoked

### Not verified

- An agent on another machine, or two at once; alerts raised by the scorer itself (inserted, as in OMNI-1503)
- A second real implementation of the query service: the swap is at the `Backend` interface, with a fake

### Result

TC-8 passes on the stack (preliminary: one machine, synthetic alerts) and NFR-6a passes. Docker Desktop stopped
again during the ticket and came back with 3.7 GiB of memory instead of 7.6 GiB (K-46).

## OMNI-1506 · Docs and merge

### Why this ticket exists

The slice ends with its record in the shared documents (the requirements tracker, the architecture diagram) and the
branch merged into `main` before Ahmad's, so his merge brings in a `main` that already has slice 15.

### What was done

- **`requirements-tracker.md`:** FR-8, NFR-6a and TC-8 filled in (Pass; TC-8 preliminary); NFR-7's row extended with
  sprint 12's agent routes and MCP tools, its earlier text kept
- **`docs/architecture/slice-15-mcp.md`:** the agent, nginx's `/mcp`, the MCP service's tools, resource and listen
  stream behind the `Backend` interface, the query service's `agent_call` checks (key, scope and role, rate limit,
  log), the admin's key routes, and the two tables; then what to know when reading it
- **Merge check:** `origin/main` has not moved since `slice-15-mcp` was branched (`a23fc38` is in the branch), so
  the merge is a fast-forward and the merged `main` is this branch. The full suite was run on it before merging

### Verification performed

- `uv run pytest` (Postgres up), the whole repository on `slice-15-mcp` with OMNI-1505 and 1506's changes: **981
  passed, 18 skipped, 4 failed** in 6 min 32 s. The 4 are `services/ingestion/tests/test_playback.py` (OMNI-308),
  each `FileNotFoundError` from starting `ffmpeg`, which this laptop does not have; recorded as K-47. Every slice-15
  test passed (query integrations 68, MCP 33)
- `git merge-base --is-ancestor origin/main HEAD`: true

### Not verified

- The merge itself: Cyrine and Ahmad run it (pull request, Ahmad merges)
- The 4 playback tests on a machine with ffmpeg

### Result

Docs done. The merge box is ticked once Ahmad has merged `slice-15-mcp` into `main`, before `slice-13-reports`.
