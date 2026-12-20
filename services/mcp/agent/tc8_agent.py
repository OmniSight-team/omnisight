"""The test agent for TC-8 (OMNI-1505, FR-8, D-73): an outside AI agent's view of OmniSight over MCP.

It uses only FastMCP's stock client and the generic MCP calls (list tools and resources, call a tool, read a
resource, subscribe), so it holds no OmniSight-specific integration code. `run_tc8` is the whole check; it is also
what `services/mcp/tests/test_agent_swap.py` runs against a swapped backend (NFR-6a).

The checks (TC-8):
  1. Discovery: the three tools and `alerts://live` are listed; every input and output schema is a valid JSON Schema.
  2. Each capability answers with a well-formed response: every tool's structured result validates against its own
     output schema, and the live resource against the alert list's schema.
  3. Live: subscribed to `alerts://live`, a synthetic alert reaches the agent; the time from the alert's commit to
     the agent's notification is recorded (target < 2 s, D-73), and the new alert is in the resource it then reads.
  4. Revoke: revoking the key while subscribed ends the stream within 2 s, and the agent's next call is refused.

Reproduce on the running stack (`docker compose up -d`), from the repo root:

    uv run python services/mcp/agent/tc8_agent.py               # 10 synthetic alerts
    uv run python services/mcp/agent/tc8_agent.py --alerts 20

The harness (not the agent) signs in as the seeded admin from `.env` to create a key with the four scopes and to
revoke it, and writes the synthetic alerts straight into Postgres (`localhost`, the port in `.env`), as the scorer
would; it removes them at the end. It talks to `https://127.0.0.1/mcp`, not `localhost` (K-45).
"""

import argparse
import asyncio
import contextlib
import hashlib
import json
import statistics
import sys
import time
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError
from mcp.client.subscriptions import SubscriptionLost

TOOLS = ("search_video_semantics", "analyze_temporal_action", "get_predictive_alerts")
LIVE_URI = "alerts://live"
SCOPES = ["search", "analyze", "alerts:read", "alerts:stream"]
QUERY = "a person walking"
LATENCY_TARGET_S = 2.0
REVOKE_TARGET_S = 2.0
REVOKED_MESSAGE = "invalid or revoked key"


@dataclass
class Report:
    checks: list[tuple[str, bool, str]] = field(default_factory=list)
    latencies_s: list[float] = field(default_factory=list)
    revoke_s: float | None = None
    tools_fingerprint: str = ""

    def check(self, name: str, ok: bool, detail: str) -> bool:
        self.checks.append((name, ok, detail))
        return ok

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(ok for _, ok, _ in self.checks)

    def lines(self) -> list[str]:
        out = [f"{'PASS' if ok else 'FAIL'}  {name}: {detail}" for name, ok, detail in self.checks]
        out.append(f"tools fingerprint: {self.tools_fingerprint}")
        out.append(f"TC-8: {'PASS' if self.passed else 'FAIL'}")
        return out


def connect(url: str, key: str, *, verify: bool = False) -> Client:
    """A plain MCP client over Streamable HTTP, the key in the Authorization header."""
    return Client(StreamableHttpTransport(url, auth=key, verify=verify))


def tools_fingerprint(tools: list[Any]) -> str:
    """SHA-256 of the tools as an agent sees them (name, description, both schemas): equal means unchanged."""
    shape = sorted(
        ({"name": t.name, "description": t.description, "input": t.input_schema, "output": t.output_schema}
         for t in tools),
        key=lambda t: t["name"],
    )
    return hashlib.sha256(json.dumps(shape, sort_keys=True).encode()).hexdigest()[:16]


def _schema_problem(schema: dict[str, Any] | None) -> str | None:
    if not isinstance(schema, dict):
        return "missing"
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        return exc.message
    return None


def _invalid(data: Any, schema: dict[str, Any]) -> str | None:
    try:
        Draft202012Validator(schema).validate(data)
    except ValidationError as exc:
        return f"{'/'.join(str(p) for p in exc.absolute_path) or '(root)'}: {exc.message}"
    return None


async def discover(client: Client, report: Report) -> dict[str, dict[str, Any]]:
    """Check 1. Returns each tool's output schema, for check 2."""
    tools = await client.list_tools()
    resources = await client.list_resources()
    by_name = {t.name: t for t in tools}
    report.tools_fingerprint = tools_fingerprint(tools)
    missing = [n for n in TOOLS if n not in by_name]
    report.check("discover tools", not missing,
                 f"{len(tools)} listed: {', '.join(sorted(by_name))}" + (f"; missing {missing}" if missing else ""))
    uris = [str(r.uri) for r in resources]
    report.check("discover the live resource", LIVE_URI in uris, f"resources: {', '.join(uris) or 'none'}")
    problems = [
        f"{n} {kind}: {p}"
        for n in TOOLS if n in by_name
        for kind, schema in (("input", by_name[n].input_schema), ("output", by_name[n].output_schema))
        if (p := _schema_problem(schema))
    ]
    report.check("valid schemas", not problems and not missing,
                 "; ".join(problems) or f"{2 * len(TOOLS)} schemas (input and output of each tool) are valid JSON Schema")
    return {n: by_name[n].output_schema for n in TOOLS if n in by_name}


async def _call(client: Client, report: Report, name: str, args: dict[str, Any], schema: dict[str, Any] | None,
                describe: Callable[[dict[str, Any]], str]) -> dict[str, Any] | None:
    """Call one tool and record whether its answer is well-formed; `describe` says what came back."""
    started = time.perf_counter()
    result = await client.call_tool(name, args, raise_on_error=False)
    took = (time.perf_counter() - started) * 1000
    if result.is_error:
        report.check(name, False, f"refused: {result.content[0].text if result.content else '?'}")
        return None
    data = result.structured_content
    problem = "no structured result" if data is None else (_invalid(data, schema) if schema else "no output schema")
    report.check(name, problem is None, problem or f"well-formed, {took:.0f} ms; {describe(data)}")
    return data if problem is None else None


async def exercise(client: Client, report: Report, schemas: dict[str, dict[str, Any]], query: str) -> None:
    """Check 2: each of the four capabilities, its answer validated against its schema."""
    found = await _call(client, report, "search_video_semantics", {"query": query, "k": 3},
                        schemas.get("search_video_semantics"),
                        lambda d: f"{len(d['results'])} moments for \"{query}\"")
    if found and found["results"]:
        segment_id = found["results"][0]["segment_id"]
        await _call(client, report, "analyze_temporal_action", {"segment_id": segment_id},
                    schemas.get("analyze_temporal_action"),
                    lambda d: f"segment {segment_id}, {len(d['neighbours'])} frames around it")
    else:
        report.check("analyze_temporal_action", False, "not tried: the search found no moment to analyse")
    await _call(client, report, "get_predictive_alerts", {"limit": 5}, schemas.get("get_predictive_alerts"),
                lambda d: f"{len(d['alerts'])} alerts")
    body = await read_live(client)
    alerts_schema = schemas.get("get_predictive_alerts")
    problem = _invalid(body, alerts_schema) if alerts_schema else "no alert schema to check against"
    report.check(f"read {LIVE_URI}", problem is None, problem or f"well-formed, {len(body['alerts'])} alerts")


async def read_live(client: Client) -> dict[str, Any]:
    return json.loads((await client.read_resource(LIVE_URI))[0].text)


async def live_and_revoke(client: Client, report: Report, raise_alert: Callable[[], tuple[int, float]],
                          revoke: Callable[[], None], *, n_alerts: int, settle_s: float, gap_s: float) -> None:
    """Checks 3 and 4, on one subscription. `raise_alert` commits one synthetic alert and returns its id and the
    `perf_counter` at commit; `revoke` revokes the agent's key."""
    missing: list[int] = []
    async with client.listen(resource_subscriptions=[LIVE_URI]) as sub:
        stream = aiter(sub)
        await asyncio.sleep(settle_s)
        for i in range(n_alerts):
            await asyncio.sleep(gap_s * (1 + (i % 3) * 0.37))  # not in step with the server's poll
            alert_id, raised = raise_alert()
            try:
                await asyncio.wait_for(anext(stream), timeout=10)
            except TimeoutError:
                missing.append(alert_id)
                continue
            report.latencies_s.append(time.perf_counter() - raised)
            if alert_id not in [a["id"] for a in (await read_live(client))["alerts"]]:
                missing.append(alert_id)
        lat = report.latencies_s
        report.check(
            "live alert reaches the agent", len(lat) == n_alerts and not missing,
            f"{len(lat)} of {n_alerts} notified, each then read from {LIVE_URI}"
            + (f"; missing {missing}" if missing else ""))
        if lat:
            report.check(
                f"live latency < {LATENCY_TARGET_S:g} s", max(lat) < LATENCY_TARGET_S,
                f"median {statistics.median(lat):.3f} s, min {min(lat):.3f}, max {max(lat):.3f} (n={len(lat)})")

        revoke()
        revoked = time.perf_counter()
        ended = "still open after 10 s"
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(10):
                try:
                    async for _ in sub:
                        pass
                    ended = "ended"
                except SubscriptionLost:
                    ended = "ended"
        report.revoke_s = time.perf_counter() - revoked
    report.check("revoke ends the stream", ended == "ended" and report.revoke_s < REVOKE_TARGET_S,
                 f"{ended} {report.revoke_s:.2f} s after the revoke")
    after = await client.call_tool("get_predictive_alerts", {"limit": 1}, raise_on_error=False)
    text = after.content[0].text if after.content else ""
    report.check("revoked key is refused", after.is_error and REVOKED_MESSAGE in text,
                 f"next call: {text!r}" if after.is_error else "next call was answered")


async def run_tc8(url: str, key: str, raise_alert: Callable[[], tuple[int, float]], revoke: Callable[[], None], *,
                  n_alerts: int = 10, query: str = QUERY, settle_s: float = 1.5, gap_s: float = 1.0,
                  verify: bool = False) -> Report:
    report = Report()
    async with connect(url, key, verify=verify) as client:
        info = client.server_info
        report.check("connect", True, f"{info.name} {info.version}, protocol {client.protocol_version}, at {url}"
                     if info else f"connected to {url}")
        schemas = await discover(client, report)
        await exercise(client, report, schemas, query)
        await live_and_revoke(client, report, raise_alert, revoke, n_alerts=n_alerts, settle_s=settle_s, gap_s=gap_s)
    return report


# --- The harness for the running stack (not part of the agent) -----------------------------------------------


def _stack_harness(base: str):
    import httpx
    from dotenv import dotenv_values
    from sqlalchemy import create_engine, text

    env = dotenv_values(Path(__file__).resolve().parents[3] / ".env")
    db = create_engine(f"postgresql+psycopg://{env['POSTGRES_USER']}:{env['POSTGRES_PASSWORD']}@localhost:"
                       f"{env.get('POSTGRES_PORT') or '5432'}/{env['POSTGRES_DB']}")
    api = httpx.Client(base_url=base + "/api", verify=False, timeout=30)
    login = api.post("/auth/login", json={"email": env["ADMIN_EMAIL"], "password": env["ADMIN_PASSWORD"]})
    login.raise_for_status()
    api.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    with db.connect() as c:
        row = c.execute(text("SELECT id, video_id FROM segments WHERE video_id IS NOT NULL ORDER BY id LIMIT 1")).first()
    if row is None:
        sys.exit("no footage in the database: add a video first (CLAUDE.md, 'Adding videos')")
    return api, db, text, row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="https://127.0.0.1", help="OmniSight through nginx (default: %(default)s)")
    parser.add_argument("--alerts", type=int, default=10, help="synthetic alerts to time (default: %(default)s)")
    parser.add_argument("--query", default=QUERY)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")  # the dev certificate is self-signed

    api, db, text, (segment_id, video_id) = _stack_harness(args.base)
    created = api.post("/integrations/keys", json={"name": "TC-8 test agent", "scopes": SCOPES})
    created.raise_for_status()
    key_id, key = created.json()["id"], created.json()["key"]
    raised_ids: list[int] = []

    def raise_alert() -> tuple[int, float]:
        with db.begin() as c:
            alert_id = c.execute(text(
                "INSERT INTO alerts (video_id, segment_id, event_type, confidence, expected_in_s, severity, source) "
                "VALUES (:v, :s, 'Event coming: crime (synthetic, TC-8)', 0.9, 4.0, 'high', 'model') RETURNING id"),
                {"v": video_id, "s": segment_id}).scalar_one()
        raised = time.perf_counter()
        raised_ids.append(alert_id)
        return alert_id, raised

    def revoke() -> None:
        api.delete(f"/integrations/keys/{key_id}").raise_for_status()

    try:
        report = asyncio.run(run_tc8(args.base + "/mcp", key, raise_alert, revoke, n_alerts=args.alerts,
                                     query=args.query))
    finally:
        api.delete(f"/integrations/keys/{key_id}")  # already revoked when the run got that far
        if raised_ids:
            with db.begin() as c:
                c.execute(text("DELETE FROM alerts WHERE id = ANY(:ids)"), {"ids": raised_ids})
    print("\n".join(report.lines()))
    print(f"synthetic alerts raised and removed: {len(raised_ids)}; key {key_id} revoked")
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
