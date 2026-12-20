"""OMNI-1502: the MCP server's three tools, over the real transport (Streamable HTTP) with a fake backend.

The server runs in a thread on a free local port; an MCP client (FastMCP's) connects with a key, as an outside
agent would. The fake backend answers the query service's contract and records what it was asked, so these tests
check the MCP side alone: discovery, schemas, the key passed on, well-formed answers and clear errors. The same
tools against the real query service are checked on the running stack (`docs/context/week-12-mcp.md`).
"""

import asyncio
import socket
import threading
import time
from typing import Any

import httpx
import jsonschema
import pytest
import uvicorn
from fastmcp import Client
from fastmcp.exceptions import ToolError
from omnisight_mcp.backend import BackendError, _message
from omnisight_mcp.server import build_server

KEY = "osk_test-key-0123456789"
PUBLIC = "https://omnisight.example"
HIT = {"segment_id": 7, "video_id": 3, "filename": "a.mp4", "camera": None, "timestamp_s": 4.5,
       "captured_at": "2026-12-15T12:00:00Z", "score": 0.03, "matched_by": "both", "thumb_url": "/thumbs/a.jpg"}
ANALYSIS = {
    "segment": {"segment_id": 7, "video_id": 3, "filename": "a.mp4", "camera": None, "timestamp_s": 4.5,
                "thumb_url": "/thumbs/a.jpg"},
    "neighbours": [{"segment_id": 6, "timestamp_s": 2.0, "thumb_url": "/thumbs/b.jpg"}],
    "forecast": {"event_coming": True, "score": 0.93, "theta": 0.5, "domain": "surveillance", "model_run_id": "r1"},
    "forecast_note": None,
}
ALERT = {"id": 1, "event_type": "Event coming: crime", "domain": "surveillance", "camera": {"id": 2, "name": "gate"},
         "video_id": None, "segment_id": 7, "timestamp_s": 4.5, "confidence": 0.91, "expected_in_s": None,
         "severity": "high", "status": "new", "raised_at": "2026-12-15T12:00:00Z", "thumb_url": None}


class FakeBackend:
    """The query service's contract, answered from memory; `refuse` makes every call fail with that error."""

    def __init__(self):
        self.calls: list[tuple[str, str, tuple]] = []
        self.refuse: BackendError | None = None

    async def _answer(self, name: str, key: str, args: tuple, value: Any) -> Any:
        self.calls.append((name, key, args))
        if self.refuse is not None:
            raise self.refuse
        return value

    async def search(self, key, query, k):
        return await self._answer("search", key, (query, k), {"results": [HIT], "total": 1, "elapsed_ms": 12.0})

    async def analyze(self, key, segment_id):
        return await self._answer("analyze", key, (segment_id,), ANALYSIS)

    async def alerts(self, key, status, limit):
        return await self._answer("alerts", key, (status, limit), [ALERT])


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    backend = FakeBackend()
    app = build_server(backend, PUBLIC).http_app(path="/mcp")
    port = _free_port()
    uv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=uv.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not uv.started:
        assert time.monotonic() < deadline, "the MCP server did not start"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp", backend
    uv.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def backend(server):
    fake = server[1]
    fake.calls.clear()
    fake.refuse = None
    return fake


def _run(url: str, work, key: str | None = KEY):
    async def go():
        async with Client(url, auth=key) as client:
            return await work(client)

    return asyncio.run(go())


# --- Discovery and schemas ---


def test_the_three_tools_are_discoverable_with_valid_schemas(server, backend):
    tools = _run(server[0], lambda c: c.list_tools())
    assert sorted(t.name for t in tools) == ["analyze_temporal_action", "get_predictive_alerts", "search_video_semantics"]
    for tool in tools:
        assert tool.description and tool.input_schema["type"] == "object"
        jsonschema.Draft202012Validator.check_schema(tool.input_schema)
        assert tool.output_schema is not None and tool.output_schema["type"] == "object"
        jsonschema.Draft202012Validator.check_schema(tool.output_schema)
        assert tool.annotations.read_only_hint is True
    # Listing the tools calls nothing behind them.
    assert backend.calls == []


def test_the_server_says_who_it_is(server, backend):
    async def work(client):
        return client.server_info, client.instructions

    info, instructions = _run(server[0], work)
    assert info.name == "OmniSight" and "API key" in instructions


# --- Each tool, wired to the backend with the agent's key ---


def _tool(url: str, name: str, args: dict, key: str | None = KEY):
    return _run(url, lambda c: c.call_tool(name, args), key=key)


def test_search_passes_the_key_and_arguments_and_answers_to_its_schema(server, backend):
    result = _tool(server[0], "search_video_semantics", {"query": "a person running", "k": 3})
    assert backend.calls == [("search", KEY, ("a person running", 3))]
    assert result.structured_content == {
        "results": [HIT | {"thumb_url": PUBLIC + "/thumbs/a.jpg"}], "total": 1, "elapsed_ms": 12.0,
    }
    assert not result.is_error


def test_search_k_defaults_to_5(server, backend):
    _tool(server[0], "search_video_semantics", {"query": "a car"})
    assert backend.calls == [("search", KEY, ("a car", 5))]


def test_analysis_answers_with_the_moment_neighbours_and_forecast(server, backend):
    result = _tool(server[0], "analyze_temporal_action", {"segment_id": 7})
    assert backend.calls == [("analyze", KEY, (7,))]
    body = result.structured_content
    assert body["forecast"] == ANALYSIS["forecast"] and body["forecast_note"] is None
    assert body["segment"]["thumb_url"] == PUBLIC + "/thumbs/a.jpg"
    assert body["neighbours"] == [{"segment_id": 6, "timestamp_s": 2.0, "thumb_url": PUBLIC + "/thumbs/b.jpg"}]


def test_alerts_pass_the_filter_and_answer_a_list(server, backend):
    result = _tool(server[0], "get_predictive_alerts", {"status": "new", "limit": 5})
    assert backend.calls == [("alerts", KEY, ("new", 5))]
    assert result.structured_content == {"alerts": [ALERT]}
    _tool(server[0], "get_predictive_alerts", {})
    assert backend.calls[-1] == ("alerts", KEY, (None, 20))


# --- Clear errors ---


@pytest.mark.parametrize(
    "name, args",
    [("search_video_semantics", {"query": "", "k": 5}), ("search_video_semantics", {"query": "x", "k": 51}),
     ("analyze_temporal_action", {"segment_id": 0}), ("get_predictive_alerts", {"status": "open"}),
     ("get_predictive_alerts", {"limit": 101}), ("search_video_semantics", {"k": 5})],
)
def test_bad_arguments_are_refused_before_the_backend(server, backend, name, args):
    with pytest.raises(ToolError):
        _tool(server[0], name, args)
    assert backend.calls == []


def test_no_key_is_refused_before_the_backend(server, backend):
    with pytest.raises(ToolError, match="invalid or revoked key"):
        _tool(server[0], "search_video_semantics", {"query": "x"}, key=None)
    assert backend.calls == []


@pytest.mark.parametrize(
    "error",
    [BackendError(401, "invalid or revoked key"), BackendError(403, "key lacks scope search"),
     BackendError(429, "rate limit: 60 calls per minute; retry in 12 s"), BackendError(503, "OmniSight is unreachable")],
)
def test_a_refusal_comes_back_as_a_tool_error_with_its_message(server, backend, error):
    backend.refuse = error
    with pytest.raises(ToolError, match=error.message.replace("(", r"\(")):
        _tool(server[0], "search_video_semantics", {"query": "x"})


def test_the_query_services_messages_are_made_readable():
    def resp(status, body):
        return httpx.Response(status, json=body)

    assert _message(resp(403, {"detail": "key lacks scope analyze"})) == "key lacks scope analyze"
    assert _message(resp(422, {"detail": [{"loc": ["query", "k"], "msg": "Input should be less than or equal to 50"}]})) \
        == "invalid arguments: k: Input should be less than or equal to 50"
    assert _message(httpx.Response(502, text="bad gateway")) == "OmniSight answered 502"
