"""NFR-6a (OMNI-1505): the query service swapped for a fake behind the MCP server's `Backend` interface, with the
MCP tools unchanged, shown by the same TC-8 agent passing.

`services/mcp/agent/tc8_agent.py` is the agent that passes TC-8 on the running stack, where the MCP server calls the
real query service (search, alerts, forecast, keys in Postgres). Here the very same `run_tc8` runs, unchanged,
against the very same `build_server`, with the query service replaced by `FakeQueryService`: no database, no model,
no search index; it only answers the same contract, keys and revoking included. The tools an agent sees are
identical either way (`test_the_tools_do_not_change_with_the_backend`). The server polls every 0.1 s instead of 1 s
here so the run is quick; the real interval's latency is the stack run's (`docs/results.md`, TC-8).
"""

import asyncio
import socket
import threading
import time
from typing import ClassVar

import pytest
import uvicorn
from agent.tc8_agent import SCOPES, connect, run_tc8, tools_fingerprint
from fastmcp import Client
from omnisight_mcp.backend import BackendError, QueryBackend
from omnisight_mcp.server import build_server

KEY = "osk_swap-key-0123456789"
PUBLIC = "https://omnisight.example"
POLL_S = 0.1


def _alert(alert_id: int) -> dict:
    return {"id": alert_id, "event_type": "Event coming: crash", "domain": "traffic", "camera": {"id": 1, "name": "x"},
            "video_id": None, "segment_id": 40, "timestamp_s": 12.0, "confidence": 0.8, "expected_in_s": 3.0,
            "severity": "high", "status": "new", "raised_at": "2026-12-18T09:00:00Z", "thumb_url": "/thumbs/x.jpg"}


class FakeQueryService:
    """The query service's agent contract from memory: keys with scopes, revoking, search, analysis, alerts and the
    live poll. A different implementation behind the same interface, nothing shared with the real one."""

    SCOPE_OF: ClassVar[dict[str, str]] = {"search": "search", "analyze": "analyze", "alerts": "alerts:read", "live": "alerts:stream",
                "live_poll": "alerts:stream"}

    def __init__(self, *, broken_search: bool = False):
        self.scopes = {KEY: set(SCOPES)}
        self.revoked: set[str] = set()
        self.raised = [_alert(1)]
        self.served: list[str] = []
        self.broken_search = broken_search

    def _check(self, key: str, call: str) -> None:
        if key not in self.scopes or key in self.revoked:
            raise BackendError(401, "invalid or revoked key")
        if self.SCOPE_OF[call] not in self.scopes[key]:
            raise BackendError(403, f"key lacks scope {self.SCOPE_OF[call]}")
        self.served.append(call)

    def raise_alert(self) -> tuple[int, float]:
        new = _alert(self.raised[-1]["id"] + 1)
        self.raised.append(new)
        return new["id"], time.perf_counter()

    def revoke(self) -> None:
        self.revoked.add(KEY)

    async def search(self, key, query, k):
        self._check(key, "search")
        hit = {"segment_id": 40, "video_id": None, "filename": None, "camera": {"id": 1, "name": "x"},
               "timestamp_s": 12.0, "captured_at": "2026-12-18T09:00:00Z", "score": 0.5, "matched_by": "scene",
               "thumb_url": "/thumbs/x.jpg"}
        if self.broken_search:
            del hit["segment_id"]
        return {"results": [hit][:k], "total": 1, "elapsed_ms": 0.1}

    async def analyze(self, key, segment_id):
        self._check(key, "analyze")
        return {"segment": {"segment_id": segment_id, "video_id": None, "filename": None,
                            "camera": {"id": 1, "name": "x"}, "timestamp_s": 12.0, "thumb_url": "/thumbs/x.jpg"},
                "neighbours": [], "forecast": None, "forecast_note": "no model for this setting (fake)"}

    async def alerts(self, key, status, limit):
        self._check(key, "alerts")
        return self.raised[::-1][:limit]

    async def live(self, key):
        self._check(key, "live")
        return self.raised[::-1][:20]

    async def live_poll(self, key, after):
        self._check(key, "live_poll")
        newest = self.raised[-1]["id"]
        if after is None or newest <= after:
            return {"last_id": newest if after is None else after, "alerts": []}
        return {"last_id": newest, "alerts": [a for a in self.raised if a["id"] > after]}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def serve():
    """Start `build_server(backend)` over Streamable HTTP on a free port; returns its URL."""
    servers = []

    def start(backend) -> str:
        app = build_server(backend, PUBLIC, poll_s=POLL_S).http_app(path="/mcp")
        port = _free_port()
        uv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        thread = threading.Thread(target=uv.run, daemon=True)
        thread.start()
        servers.append((uv, thread))
        deadline = time.monotonic() + 10
        while not uv.started:
            assert time.monotonic() < deadline, "the MCP server did not start"
            time.sleep(0.05)
        return f"http://127.0.0.1:{port}/mcp"

    yield start
    for uv, thread in servers:
        uv.should_exit = True
        thread.join(timeout=5)


def _tc8(url: str, fake: FakeQueryService, n_alerts: int = 5):
    return asyncio.run(run_tc8(url, KEY, fake.raise_alert, fake.revoke, n_alerts=n_alerts, settle_s=0.3, gap_s=0.15))


def test_the_same_agent_passes_tc8_with_the_backend_swapped(serve):
    fake = FakeQueryService()
    report = _tc8(serve(fake), fake)

    assert report.passed, "\n".join(report.lines())
    assert [name for name, _, _ in report.checks] == [
        "connect", "discover tools", "discover the live resource", "valid schemas", "search_video_semantics",
        "analyze_temporal_action", "get_predictive_alerts", "read alerts://live", "live alert reaches the agent",
        "live latency < 2 s", "revoke ends the stream", "revoked key is refused"]
    assert len(report.latencies_s) == 5
    # The fake really answered every capability (no call reached anything else).
    assert {"search", "analyze", "alerts", "live", "live_poll"} <= set(fake.served)


def test_the_tools_do_not_change_with_the_backend():
    """What an agent discovers (names, descriptions, both schemas) is the same with the real query backend and the
    fake: listing tools calls no backend, so the real one needs no running service here."""

    async def fingerprint(backend) -> str:
        async with Client(build_server(backend, PUBLIC)) as client:
            return tools_fingerprint(await client.list_tools())

    real = asyncio.run(fingerprint(QueryBackend("http://127.0.0.1:9", timeout_s=1)))
    fake = asyncio.run(fingerprint(FakeQueryService()))
    assert real == fake


def test_the_agent_fails_when_a_swapped_backend_breaks_the_contract(serve):
    """The agent's checks are not a formality: a backend whose search answer lacks a field fails TC-8, by name."""
    fake = FakeQueryService(broken_search=True)
    report = _tc8(serve(fake), fake, n_alerts=1)

    assert not report.passed
    failed = {name: detail for name, ok, detail in report.checks if not ok}
    assert set(failed) == {"search_video_semantics", "analyze_temporal_action"}
    assert failed["analyze_temporal_action"].startswith("not tried")


def test_a_key_without_the_stream_scope_cannot_subscribe(serve):
    """A swapped backend still decides what a key may do; the agent sees its refusal."""
    fake = FakeQueryService()
    fake.scopes[KEY] = {"search"}
    url = serve(fake)

    async def go():
        async with connect(url, KEY) as client:
            with pytest.raises(Exception, match="key lacks scope alerts:stream"):
                async with client.listen(resource_subscriptions=["alerts://live"]):
                    pass

    asyncio.run(go())
