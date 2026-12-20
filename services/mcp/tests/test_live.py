"""OMNI-1503: the live alert resource and its subscription stream, over the real transport with a fake backend.

As `test_tools.py`: the server runs in a thread on a free port and FastMCP's client connects with a key. The fake
backend answers the query service's live routes from memory; `raise_alert` stands in for the scorer raising one.
The server polls every 0.1 s here instead of 1 s, so the tests are quick; the real interval's delay is measured on
the running stack (`docs/results.md`, OMNI-1503).
"""

import asyncio
import contextlib
import json
import socket
import threading
import time

import pytest
import uvicorn
from fastmcp import Client
from mcp.client.subscriptions import SubscriptionLost
from omnisight_mcp.backend import BackendError
from omnisight_mcp.live import LIVE_URI
from omnisight_mcp.server import build_server

KEY = "osk_live-key-0123456789"
PUBLIC = "https://omnisight.example"
POLL_S = 0.1


def _alert(alert_id: int) -> dict:
    return {"id": alert_id, "event_type": "Event coming: crime", "domain": "surveillance", "camera": None,
            "video_id": 3, "segment_id": 7, "timestamp_s": 4.5, "confidence": 0.9, "expected_in_s": 4.0,
            "severity": "high", "status": "new", "raised_at": "2026-12-16T12:00:00Z", "thumb_url": "/thumbs/a.jpg"}


class LiveBackend:
    """The query service's live routes from memory. `refuse` fails every call; `refuse_poll` only the polls."""

    def __init__(self):
        self.alerts = [_alert(1), _alert(2)]
        self.polls: list[tuple[str, int | None]] = []
        self.reads: list[str] = []
        self.refuse: BackendError | None = None
        self.refuse_poll: BackendError | None = None

    def raise_alert(self) -> int:
        new = _alert(self.alerts[-1]["id"] + 1)
        self.alerts.append(new)
        return new["id"]

    async def live(self, key):
        self.reads.append(key)
        if self.refuse is not None:
            raise self.refuse
        return self.alerts[::-1][:20]

    async def live_poll(self, key, after):
        self.polls.append((key, after))
        if self.refuse is not None:
            raise self.refuse
        if self.refuse_poll is not None and after is not None:
            raise self.refuse_poll
        newest = self.alerts[-1]["id"]
        if after is None:
            return {"last_id": newest, "alerts": []}
        return {"last_id": max(newest, after), "alerts": [a for a in self.alerts if a["id"] > after]}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    backend = LiveBackend()
    app = build_server(backend, PUBLIC, poll_s=POLL_S).http_app(path="/mcp")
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
    fake.__init__()
    return fake


def _run(url: str, work, key: str | None = KEY):
    async def go():
        async with Client(url, auth=key) as client:
            return await work(client)

    return asyncio.run(go())


# --- The resource ---


def test_the_live_resource_is_listed(server, backend):
    resources = _run(server[0], lambda c: c.list_resources())
    assert [str(r.uri) for r in resources] == [LIVE_URI]
    assert resources[0].mime_type == "application/json"
    assert backend.reads == []


def test_reading_it_passes_the_key_and_gives_the_newest_alerts(server, backend):
    contents = _run(server[0], lambda c: c.read_resource(LIVE_URI))
    assert backend.reads == [KEY]
    body = json.loads(contents[0].text)
    assert [a["id"] for a in body["alerts"]] == [2, 1]
    assert body["alerts"][0]["thumb_url"] == PUBLIC + "/thumbs/a.jpg"


def test_a_refused_read_carries_the_reason(server, backend):
    backend.refuse = BackendError(403, "key lacks scope alerts:stream")
    with pytest.raises(Exception, match="key lacks scope alerts:stream"):
        _run(server[0], lambda c: c.read_resource(LIVE_URI))


def test_a_read_without_a_key_is_refused(server, backend):
    with pytest.raises(Exception, match="invalid or revoked key"):
        _run(server[0], lambda c: c.read_resource(LIVE_URI), key=None)
    assert backend.reads == []


# --- The subscription stream ---


def test_a_new_alert_reaches_a_subscribed_agent(server, backend):
    async def work(client):
        async with client.listen(resource_subscriptions=[LIVE_URI]) as subscription:
            assert backend.polls[0] == (KEY, None)  # the key checked, and the stream's start set, before the ack
            await asyncio.sleep(3 * POLL_S)  # nothing new yet: no event
            raised = time.perf_counter()
            backend.raise_alert()
            event = await asyncio.wait_for(anext(aiter(subscription)), timeout=5)
            waited = time.perf_counter() - raised
            contents = await client.read_resource(LIVE_URI)
            return event, waited, contents

    event, waited, contents = _run(server[0], work)
    assert event.uri == LIVE_URI
    assert waited < 1.0  # one poll interval (0.1 s here) and delivery
    assert '"id":3' in contents[0].text
    assert all(key == KEY for key, _ in backend.polls)


def test_one_event_per_batch_of_new_alerts_and_none_for_old_ones(server, backend):
    async def work(client):
        events = []
        async with client.listen(resource_subscriptions=[LIVE_URI]) as subscription:
            backend.raise_alert()
            backend.raise_alert()

            async def collect():
                async for event in subscription:
                    events.append(event)

            task = asyncio.create_task(collect())
            await asyncio.sleep(6 * POLL_S)
            task.cancel()
        return events

    assert len(_run(server[0], work)) == 1


def test_a_key_that_may_not_stream_is_refused_when_it_subscribes(server, backend):
    backend.refuse = BackendError(403, "key lacks scope alerts:stream")

    async def work(client):
        async with client.listen(resource_subscriptions=[LIVE_URI]):
            pass

    with pytest.raises(Exception, match="key lacks scope alerts:stream"):
        _run(server[0], work)


def test_subscribing_without_a_key_is_refused(server, backend):
    async def work(client):
        async with client.listen(resource_subscriptions=[LIVE_URI]):
            pass

    with pytest.raises(Exception, match="invalid or revoked key"):
        _run(server[0], work, key=None)
    assert backend.polls == []


def test_a_revoked_key_ends_the_stream_at_the_next_poll(server, backend):
    async def work(client):
        async with client.listen(resource_subscriptions=[LIVE_URI]) as subscription:
            revoked = time.perf_counter()
            backend.refuse_poll = BackendError(401, "invalid or revoked key")
            with contextlib.suppress(SubscriptionLost):  # how the SDK reports a stream the server ended
                async for _ in subscription:
                    pass
            return time.perf_counter() - revoked

    assert _run(server[0], work) < 2.0


def test_the_query_service_down_for_a_moment_does_not_end_the_stream(server, backend):
    async def work(client):
        async with client.listen(resource_subscriptions=[LIVE_URI]) as subscription:
            backend.refuse_poll = BackendError(503, "OmniSight is unreachable")
            await asyncio.sleep(3 * POLL_S)
            backend.refuse_poll = None
            backend.raise_alert()
            return await asyncio.wait_for(anext(aiter(subscription)), timeout=5)

    assert _run(server[0], work).uri == LIVE_URI


def test_a_stream_that_does_not_ask_for_alerts_never_polls(server, backend):
    async def work(client):
        async with client.listen(tools_list_changed=True):
            await asyncio.sleep(3 * POLL_S)

    _run(server[0], work)
    assert backend.polls == []
