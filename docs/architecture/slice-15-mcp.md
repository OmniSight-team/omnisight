# Slice 15 · Integrations: the MCP service, keys and scopes

An outside AI agent connects to OmniSight over **MCP** (Model Context Protocol) with an **API key** an admin made for
it. It can search the footage, analyse a moment, list the alerts and subscribe to new ones, and nothing its key's
scopes or its user's role do not allow. The MCP service is its own container and decides nothing: every check, log
line and limit is in the query service, next to the database. Built in OMNI-1500 to OMNI-1505 (D-73).

```mermaid
flowchart LR
    AG["outside AI agent<br/>any MCP client<br/>Authorization: Bearer osk_…"]
    ADM["admin in the browser<br/>Integrations page"]

    subgraph nginx["nginx · TLS · https://localhost"]
        NM["/mcp<br/>stream passed on as it comes"]
        NA["/api/*"]
    end

    subgraph mcp["services/mcp · FastMCP 4.2.9, Streamable HTTP (no database, no secret)"]
        T1["tool search_video_semantics(query, k)"]
        T2["tool analyze_temporal_action(segment_id)"]
        T3["tool get_predictive_alerts(status, limit)"]
        R1["resource alerts://live<br/>the 20 newest alerts"]
        LS["subscriptions/listen (live.py)<br/>polls every 1 s with the stream's key<br/>→ notifications/resources/updated"]
        BE{{"Backend interface (backend.py)<br/>QueryBackend: the agent's key on every call"}}
    end

    subgraph query["services/query"]
        AC["agent_call (integrations_auth.py)<br/>1 key: SHA-256 lookup, not revoked, user active → 401<br/>2 scope and user's current role → 403<br/>3 60 calls / min per key, sliding → 429 + Retry-After<br/>4 log the call"]
        AR["/integrations/agent/*<br/>search · segments/{id}/analysis · alerts<br/>alerts/live · alerts/live/poll?after="]
        SAME["the dashboard's own functions<br/>fused search · alert list · pfm /predict"]
        KM["/integrations/keys (create, list, revoke)<br/>/integrations/log<br/>admin only, signed-in token"]
    end

    PG[("Postgres<br/>api_keys: hash, scopes, user, revoked_at, last_used_at<br/>api_requests: tool, args, latency, status")]

    AG -->|"MCP over HTTPS"| NM --> T1 & T2 & T3 & R1 & LS
    T1 & T2 & T3 & R1 & LS --> BE -->|"HTTP, Bearer key"| AR
    AR --> AC
    AC -->|"allowed: run as the key's user"| SAME
    AC <--> PG
    ADM --> NA --> KM <--> PG
    ADM -.->|"connection test: the real /mcp, with a key"| NM
```

## What to know when reading it

- **Two kinds of credential, never mixed.** People sign in with a token and use `/api/*`; agents use an `osk_…` key
  and only reach MCP. A key is refused on every dashboard route, and a person's token cannot call the agent routes.
- **A key is a user with fewer rights.** It acts as the user it was made for (the admin, or one the admin names) and
  carries scopes: `search`, `analyze`, `alerts:read`, `alerts:stream`. Each call needs the scope **and** the user's
  current role for that route, so a key never does more than its user could, and loses a right when its user does.
  A disabled user's keys stop working.
- **Stored as a hash, shown once.** Only the SHA-256 of a key is kept; the admin sees the key once, at creation.
  Revoking sets `revoked_at`; every call reads the key from the database, so the next call is refused and a live
  stream ends at its next poll (0.92 s measured, OMNI-1505).
- **The MCP service holds nothing.** It passes the agent's key on with every call and turns the query service's
  answer or refusal into an MCP answer or error. So what an agent may do is decided in one place, and the MCP side
  can be restarted or replaced without touching the API the dashboard uses (Deviation from Phase A §3.3.3, which put
  FastMCP inside the query service; D-73).
- **Live alerts are polled, then pushed.** FastMCP 4.2.9 speaks MCP's 2026-07-28 protocol: an agent opens a
  `subscriptions/listen` stream for `alerts://live`. For each stream the MCP service asks the query service every
  second for alerts after the last id it saw, and sends `notifications/resources/updated` when there are any; the
  agent then reads the resource. Polls are not rate-limited and are logged only when they deliver.
- **Every call is logged, refusals too.** `api_requests` has the tool, a short summary of its arguments, its latency
  and its status. A refused call with a known key (revoked, wrong scope) is logged under that key, so the admin sees
  it is still being used. The Integrations page shows the log, refreshed every 5 s.
- **Swapping a part (NFR-6a).** The tools depend only on the `Backend` interface. The same TC-8 test agent passes
  against the real query service and, unchanged, against an in-memory fake; the tools an agent sees are identical
  either way (OMNI-1505).
- **Known limits** (`results.md`, `known-issues.md`): the stream carries the model's alerts as raised (the
  verification cascade, slice 12, was skipped); live latency is measured with synthetic alerts on one machine; host
  clients use `https://127.0.0.1/mcp` on this laptop because `localhost` over IPv6 hangs (K-45); there is no report
  tool yet (`get_incident_report` waits for slice 13's reports).
