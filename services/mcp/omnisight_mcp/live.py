"""The live alert stream (OMNI-1503, D-73): `alerts://live`, pushed to every agent that subscribes to it.

On MCP's 2026-07-28 protocol a client subscribes by opening a `subscriptions/listen` stream; the response to that
request is the stream. `LiveListen` serves it as the SDK's own `ListenHandler` does (the acknowledgement first,
every frame tagged with the subscription id, the server's other change events forwarded from the bus) and adds one
thing: when the stream asks for `alerts://live`, a poller asks the query service every second, **with this
stream's own key**, for alerts raised after the last one it saw, and sends `notifications/resources/updated` for
`alerts://live` when there are any. The agent then reads the resource and tells new alerts by `id`.

The key is checked when the stream opens (a key without `alerts:stream` is refused there, with the query service's
message) and again at every poll, so a revoked key's stream ends within a second. A query service that is down
for a moment is just asked again at the next poll.
"""

from __future__ import annotations

import logging
from typing import Any

import anyio
from fastmcp.server.dependencies import get_http_headers
from mcp.server.subscriptions import ResourceUpdated, ServerEvent, SubscriptionBus
from mcp.shared.exceptions import MCPError
from mcp.shared.subscriptions import (
    SUBSCRIPTION_ID_META_KEY,
    event_matches,
    event_to_notification,
)
from mcp_types import (
    INTERNAL_ERROR,
    INVALID_REQUEST,
    SubscriptionFilter,
    SubscriptionsAcknowledgedNotification,
    SubscriptionsAcknowledgedNotificationParams,
    SubscriptionsListenRequestParams,
    SubscriptionsListenResult,
)

from omnisight_mcp.backend import Backend, BackendError

logger = logging.getLogger(__name__)

LIVE_URI = "alerts://live"
POLL_S = 1.0  # D-73: one poll a second per subscribed stream; TC-8's target is < 2 s from raise to agent
NO_KEY_MESSAGE = "invalid or revoked key"
# A refusal that will not change by asking again: the stream ends.
REFUSED = (401, 403)


def _bearer(ctx: Any) -> str | None:
    """The stream's key, from its own HTTP request (`Authorization: Bearer osk_...`)."""
    headers = getattr(ctx.request, "headers", None)
    auth = headers.get("authorization", "") if headers is not None else (
        get_http_headers(include={"authorization"}).get("authorization", ""))
    scheme, _, key = auth.partition(" ")
    return key.strip() if scheme.lower() == "bearer" and key.strip() else None


def _honored(requested: SubscriptionFilter) -> SubscriptionFilter:
    """What the stream will deliver: every kind asked for (as the SDK's handler answers)."""
    return SubscriptionFilter(
        tools_list_changed=True if requested.tools_list_changed else None,
        prompts_list_changed=True if requested.prompts_list_changed else None,
        resources_list_changed=True if requested.resources_list_changed else None,
        resource_subscriptions=list(requested.resource_subscriptions) if requested.resource_subscriptions else None,
    )


class LiveListen:
    """Serves `subscriptions/listen`, with `alerts://live` fed by polling the query service with the stream's key."""

    def __init__(self, bus: SubscriptionBus, backend: Backend, *, poll_s: float = POLL_S,
                 max_subscriptions: int = 1024, max_buffered_events: int = 1024):
        self._bus = bus
        self._backend = backend
        self._poll_s = poll_s
        self._max_subscriptions = max_subscriptions
        self._max_buffered_events = max_buffered_events
        self._open = 0

    async def __call__(self, ctx: Any, params: SubscriptionsListenRequestParams) -> SubscriptionsListenResult:
        subscription_id = ctx.request_id
        if subscription_id is None:
            raise MCPError(INVALID_REQUEST, "subscriptions/listen requires a request id")
        if self._open >= self._max_subscriptions:
            raise MCPError(INTERNAL_ERROR, "Subscription limit reached")
        honored = _honored(params.notifications)
        uris = frozenset(honored.resource_subscriptions or ())
        meta: dict[str, Any] = {SUBSCRIPTION_ID_META_KEY: subscription_id}

        live_key: str | None = None
        last_id = 0
        if LIVE_URI in uris:
            # Checked before the acknowledgement, so a key that may not stream is refused with a clear reason.
            live_key = _bearer(ctx)
            if live_key is None:
                raise MCPError(INVALID_REQUEST, NO_KEY_MESSAGE)
            try:
                last_id = (await self._backend.live_poll(live_key, None))["last_id"]
            except BackendError as exc:
                raise MCPError(INVALID_REQUEST, exc.message) from None

        send, recv = anyio.create_memory_object_stream[ServerEvent](self._max_buffered_events)

        def deliver(event: ServerEvent) -> None:
            if event_matches(honored, uris, event):
                try:
                    send.send_nowait(event)
                except anyio.ClosedResourceError:
                    pass
                except anyio.WouldBlock:
                    logger.warning("listen stream %r backlog full; ending the stream", subscription_id)
                    send.close()

        unsubscribe = self._bus.subscribe(deliver)
        self._open += 1
        try:
            await ctx.session.send_notification(
                SubscriptionsAcknowledgedNotification(
                    params=SubscriptionsAcknowledgedNotificationParams(notifications=honored, _meta=meta)
                ),
                related_request_id=subscription_id,
            )
            async with anyio.create_task_group() as tg:
                if live_key is not None:
                    tg.start_soon(self._poll, live_key, last_id, deliver, send)
                async for event in recv:
                    await ctx.session.send_notification(
                        event_to_notification(event, meta), related_request_id=subscription_id
                    )
                tg.cancel_scope.cancel()
        finally:
            try:
                unsubscribe()
            except Exception:
                logger.exception("bus unsubscribe raised; continuing stream cleanup")
            self._open -= 1
            send.close()
            recv.close()
        return SubscriptionsListenResult(_meta=meta)

    async def _poll(self, key: str, last_id: int, deliver: Any, send: Any) -> None:
        """Every `poll_s`: alerts after `last_id`? Then `alerts://live` changed. A refused key ends the stream."""
        while True:
            await anyio.sleep(self._poll_s)
            try:
                answer = await self._backend.live_poll(key, last_id)
            except BackendError as exc:
                if exc.status in REFUSED:
                    logger.info("live stream ended: %s", exc.message)
                    send.close()
                    return
                continue  # the query service is down for a moment: ask again at the next poll
            if answer["alerts"]:
                deliver(ResourceUpdated(uri=LIVE_URI))
            last_id = answer["last_id"]
