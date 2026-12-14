# Sprint 12 — working side by side (Ahmad and Cyrine) · Sun 13 – Sat 19 Dec 2026

Two slices run in parallel this week, one person each, so that both finish by Saturday **without touching each
other's work** and a new week can start clean.

| | Ahmad | Cyrine |
|---|---|---|
| Slice | **13 · Incident reports** (`week-12-reports.md`) | **15 · Integrations (MCP)** (`week-12-mcp.md`) |
| Branch | `slice-13-reports` | `slice-15-mcp` |
| Tickets | OMNI-1300 – 1307 | OMNI-1500 – 1506 |
| Owns (writes only here) | `services/reporter/` (new), `services/query/app/reports*.py`, `frontend/src/app/(app)/reports/` | `services/mcp/` (new), `services/query/app/integrations*.py`, `frontend/src/app/(app)/integrations/` |

**Changed from the original plan:** slice 12 (the verification cascade) is **skipped**: Qwen is not put in the live
alert path, where it would delay alerts. The vision–language model is used **in the reports** instead, after an
operator confirms an alert, where a short wait is fine. The MCP tool for reports (`get_incident_report`) is **next
week**, once reports exist.

## Before anything (Sunday morning, in this order)

**1. Ahmad: put everything on `master` and push it.**

```
git checkout master
git status                      # leftover sprint-11 changes: commit them first, or ask Claude Code what they are
git add docs/tickets/week-12-*.md
git commit -m "docs: add the sprint 12 tickets for reports and MCP"
git push origin master:main     # local master pushes to main on GitHub; a plain `git push` refuses
```

**2. Cyrine: pull `main`, update the running system, start her branch.**

On GitHub the branch is `main`, so in her clone it is `main` too (Ahmad's local `master` is the same branch).

```
git checkout main
git status                      # must be clean; if not, commit or stash her own changes first
git pull
docker compose up -d --build
docker compose exec -w /workspace/services/query query uv run --package omnisight-query alembic upgrade head
git checkout -b slice-15-mcp
git push -u origin slice-15-mcp
```

Then she tells Claude Code: *"Read `docs/tickets/week-12-shared-rules.md` and `docs/tickets/week-12-mcp.md`, then
start OMNI-1500."*

**3. Ahmad: start his branch from the same `master`.**

```
git checkout master
git pull
git checkout -b slice-13-reports
git push -u origin slice-13-reports
```

Then: *"Read `docs/tickets/week-12-shared-rules.md` and `docs/tickets/week-12-reports.md`, then start OMNI-1300."*

## Rules so the two branches merge cleanly

1. **Both branches start from the same `master`** on Sunday morning (after sprint 11's merge). Each person runs their
   own git commands; Claude Code suggests a short commit message after each ticket.
2. **Only your own folders** (the table above). Anything else is shared and changes only as listed here.
3. **Shared files, each person adds only their own block, at the end, without editing other lines:**
   - `docker-compose.yml`: Ahmad adds a `reporter` service (if one is needed), Cyrine adds an `mcp` service
   - `services/query/app/main.py`: each adds **one line** to include their router
   - `services/query/app/models.py`: each adds **their own tables at the end of the file**
   - `services/query/app/nav.py` and the sidebar: each adds **one entry** (Reports; Integrations)
   - `.env.example`: each adds their own variables under a comment with their slice name
4. **Database migrations:** each person writes **one migration** whose `down_revision` is the head of `master` on
   Sunday. Two heads are expected; **Ahmad adds one `alembic merge heads` migration** when merging on Saturday.
5. **Merge order on Saturday:** Cyrine's branch first, then Ahmad's (with the merge migration). `uv run pytest` passes
   after each merge.
6. **Decision numbers:** Cyrine takes **D-73**, Ahmad takes **D-74** (D-72 was already taken by OMNI-1105), so they
   never collide.
7. **A short check-in each evening:** what was done, anything that touches a shared file.
8. **Nothing starts the AI workers on live cameras on the laptop** (D-70 stays). Search for Cyrine uses the videos and
   encoded vectors from Ahmad's shared Drive, added with `scripts/add_from_drive.py`.
