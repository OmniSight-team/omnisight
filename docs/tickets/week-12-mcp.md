# Sprint 12 · Cyrine — Slice 15: Integrations (MCP)

**Sun 13 Dec – Sat 19 Dec 2026 · branch `slice-15-mcp`** · read `week-12-shared-rules.md` first
Board: OmniSight Phase B · Assignee: Cyrine

> **By Sat 19 Dec:** an outside AI agent can connect to OmniSight with a **scoped key** (no login), **search footage**,
> **analyse a moment**, **list alerts** and **receive new alerts live**. Revoking the key stops it at once. An
> Integrations page shows the keys, their scopes and a log of every call.

**Covers:** FR-8 · NFR-6a · NFR-7 (for integrations) · TC-8
**Ships in:** `services/mcp/` (new) · `services/query/` · `frontend/` · `docs/`

**Not this week:** the reports tool (`get_incident_report`). It comes **next week**, once Ahmad's reports exist.

---

## The plan, day by day

| Day | Ticket |
|---|---|
| **Sun 13** | OMNI-1500 · Set up, and the decision |
| **Mon 14** | OMNI-1501 · Scoped keys: tables and API |
| **Tue 15** | OMNI-1502 · The MCP server and its three tools |
| **Wed 16** | OMNI-1503 · Live alerts, the same authorisation, logging and rate limits |
| **Thu 17** | OMNI-1504 · The Integrations page |
| **Fri 18** | OMNI-1505 · The test agent, TC-8 and NFR-6a |
| **Sat 19** | OMNI-1506 · Docs and merge (first, before Ahmad's branch) |

---

## OMNI-1500 · Set up, and the decision · Sun 13 Dec

- [x] **Git first:** the steps in `week-12-shared-rules.md` ("Before anything", step 2): pull `master`, update the
      running system (build, migrations), create and push `slice-15-mcp`; `seed_admin.py` if her database is new
- [ ] **Data for search:** from Ahmad's shared Drive, add the 9 VIRAT demo videos **with their encoded vectors**
      using `scripts/add_from_drive.py`; one search returns results on the Search page
      *(2026-12-14: Ahmad's shared `ready` folder holds 3 videos, not the 9 VIRAT ones; those 3 are already in with
      both vectors and a fused search returns results. The 9 VIRAT wait on Ahmad sharing their ready folders)*
- [x] **D-73**, written before building:
  - **FastMCP** (version pinned) and the transport (HTTP, so an agent connects over the network)
  - **The four capabilities** and their exact inputs and outputs:
    `search_video_semantics(query, k)`, `analyze_temporal_action(segment_id)` (what happens around that moment:
    the segment, its neighbours in time, and the model's forecast where the setting has one),
    `get_predictive_alerts(status, limit)`, and the **live alert stream** (a resource)
  - **Keys:** format, stored only as a hash, shown once at creation; **scopes** (`search`, `analyze`, `alerts:read`,
    `alerts:stream`); each key belongs to a user and never exceeds that user's role
  - **Rate limit** per key (calls per minute) and what the agent gets when it is hit

## OMNI-1501 · Scoped keys: tables and API · Mon 14 Dec

- [x] Tables (one migration, from Sunday's `master` head): `api_keys(id, name, user_id, key_hash, scopes,
      created_at, last_used_at, revoked_at)` and `api_requests(id, key_id, tool, args_summary, latency_ms, status,
      at)`
- [x] `POST /integrations/keys {name, scopes}` → `{id, key, scopes}` (the key shown **once**);
      `DELETE /integrations/keys/{id}` revokes **immediately**; `GET /integrations/keys`; `GET /integrations/log`
- [x] Admin only for creating and revoking; tests: a revoked key is refused on its very next call; a key can never
      reach more than its user's role

## OMNI-1502 · The MCP server and its three tools · Tue 15 Dec

- [x] `services/mcp/`: a FastMCP server, its own container (its block in `docker-compose.yml`, see the shared rules)
- [x] The three tools **wired to the real backend** (the query service's API), not stubs:
  `search_video_semantics`, `analyze_temporal_action`, `get_predictive_alerts`
- [x] Every tool's schema valid against the MCP specification; well-formed responses and clear errors
- [x] Tests with a fake backend for speed, plus one run against the real stack

## OMNI-1503 · Live alerts, authorisation, logging, rate limits · Wed 16 Dec

- [x] **The live alert resource:** a new alert reaches a connected agent (a stream, or polling as the minimal form);
      a synthetic alert is used to measure how long it takes
- [x] **The same authorisation as the interface:** every call checks the key, its scopes and its user's role
      [NFR-7]; an agent can never see what its user could not
- [x] **Every call logged** in `api_requests` (tool, short args summary, latency, status)
- [x] **Rate limiting** per key, so one integration cannot slow the product
- [x] Tests: wrong scope → refused; revoked key → refused at once; over the limit → refused with the agreed answer

## OMNI-1504 · The Integrations page · Thu 17 Dec

- [x] **Integrations** page (admin): connected keys, **when each last called**, their scopes
- [x] **Create a key** (choose scopes; the key shown once, with a copy button) and **revoke** it
- [x] **Recent request log**, so unexpected use is visible
- [x] **Plain documentation** of the four capabilities (inputs, outputs, an example)
- [x] **A connection test** button that calls each capability with the key and shows the result, so setup can be
      confirmed without writing code
- [x] "Integrations" in the sidebar and `/nav` for admins (one entry, see the shared rules)

## OMNI-1505 · The test agent, TC-8 and NFR-6a · Fri 18 Dec

- [x] **A test agent** (a small script using an MCP client) that connects with a scoped key and exercises all four
      capabilities end to end, with no custom integration code
- [x] **TC-8:** all four capabilities discoverable with valid schemas and well-formed responses; a **synthetic alert
      reaches the agent** over the live stream, its latency recorded; revoking the key stops the agent at once
- [x] **NFR-6a:** one service swapped behind its interface (for example the search backend replaced by a fake that
      answers the same contract) with the MCP tools unchanged, shown by the same tests passing
- [x] `results.md`: TC-8 and NFR-6a rows, the latency of the live alert

## OMNI-1506 · Docs and merge · Sat 19 Dec

- [x] `requirements-tracker.md`: FR-8, NFR-6a, NFR-7 (integrations), TC-8
- [x] `docs/architecture/`: the MCP service, keys and scopes
- [ ] Cyrine's branch is merged **first** on Saturday; `uv run pytest` passes
