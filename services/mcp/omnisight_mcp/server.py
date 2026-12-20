"""OmniSight's MCP server (OMNI-1502, OMNI-1503, D-73; Phase A §3.3.3): what an outside AI agent can call.

Three tools, wired to the query service through `Backend`: `search_video_semantics`, `analyze_temporal_action`,
`get_predictive_alerts`; and the live resource `alerts://live`, which an agent can subscribe to (`live.py`). The
agent's key comes in its HTTP `Authorization` header and is passed on with every call; this service checks nothing
itself and holds no secret, so what an agent may do is decided in one place, the query service, which also logs
every call and applies the rate limit. A refusal or failure comes back as an MCP error carrying the query service's
message.
"""

from typing import Annotated, Any

from fastmcp import FastMCP
from fastmcp.exceptions import ResourceError, ToolError
from fastmcp.server.dependencies import get_http_headers
from mcp_types import SubscriptionsListenRequestParams
from pydantic import Field

from omnisight_mcp.backend import Backend, BackendError
from omnisight_mcp.live import LIVE_URI, POLL_S, LiveListen
from omnisight_mcp.schemas import Alerts, AlertStatus, Analysis, SearchResult

INSTRUCTIONS = (
    "OmniSight indexes surveillance and traffic video by meaning. Search it in plain words, analyse a moment "
    "(its frames either side and the forecasting model's view), and read the predictive alerts. Every call needs "
    "an OmniSight API key in the Authorization header (Bearer osk_...); a key only reaches what its scopes allow."
)
NO_KEY_MESSAGE = "invalid or revoked key"
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
READ_ONLY_RESOURCE = {"readOnlyHint": True}


def _key(error: type[Exception] = ToolError) -> str:
    """The agent's key from the HTTP request; refused here only when there is none at all."""
    auth = get_http_headers(include={"authorization"}).get("authorization", "")
    scheme, _, key = auth.partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        raise error(NO_KEY_MESSAGE)
    return key.strip()


def build_server(backend: Backend, public_url: str, *, poll_s: float = POLL_S) -> FastMCP:
    mcp = FastMCP(name="OmniSight", instructions=INSTRUCTIONS, mask_error_details=True)
    base = public_url.rstrip("/")

    def absolute(value: Any) -> Any:
        """Every `thumb_url` made a full URL an agent can open (the query API gives `/thumbs/...` paths)."""
        if isinstance(value, dict):
            return {
                k: (base + v if k == "thumb_url" and isinstance(v, str) and v.startswith("/") else absolute(v))
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [absolute(v) for v in value]
        return value

    async def call(method: str, *args: Any) -> Any:
        try:
            return absolute(await getattr(backend, method)(_key(), *args))
        except BackendError as exc:
            raise ToolError(exc.message) from None

    @mcp.tool(annotations=READ_ONLY)
    async def search_video_semantics(
        query: Annotated[str, Field(min_length=1, max_length=1000, description="What to find, in plain words")],
        k: Annotated[int, Field(ge=1, le=50, description="How many moments to return")] = 5,
    ) -> SearchResult:
        """Find the moments in OmniSight's footage that match a description, best first.

        Searches both the scene index (what a frame shows) and the action index (what happens over a short clip)
        and merges them. Each result is one moment: its recording or camera, its time and a thumbnail.
        Needs the key's `search` scope.
        """
        return SearchResult.model_validate(await call("search", query, k))

    @mcp.tool(annotations=READ_ONLY)
    async def analyze_temporal_action(
        segment_id: Annotated[int, Field(ge=1, description="A moment's id, from a search result or an alert")],
    ) -> Analysis:
        """What happens around one moment: the moment, the kept frames of the same recording or camera within
        10 s either side in time order, and the forecasting model's view at that moment (whether an event is
        coming, its score and the alarm line) where the setting has a model. Needs the key's `analyze` scope.
        """
        return Analysis.model_validate(await call("analyze", segment_id))

    @mcp.tool(annotations=READ_ONLY)
    async def get_predictive_alerts(
        status: Annotated[AlertStatus | None, Field(description="Only alerts in this state; none: every state")] = None,
        limit: Annotated[int, Field(ge=1, le=100, description="At most this many")] = 20,
    ) -> Alerts:
        """The alerts OmniSight raised, newest first: an event the model expects soon ("Event coming: crime /
        crash", with its confidence and expected time) or a camera rule. Each points at a moment that
        analyze_temporal_action can open. Needs the key's `alerts:read` scope.
        """
        return Alerts.model_validate({"alerts": await call("alerts", status, limit)})

    @mcp.resource(LIVE_URI, name="live_alerts", mime_type="application/json", annotations=READ_ONLY_RESOURCE)
    async def live_alerts() -> str:
        """The 20 newest alerts, newest first, same fields as get_predictive_alerts. Subscribe to it (a
        `subscriptions/listen` stream asking for `alerts://live`) to be told within about a second when a new alert
        is raised, then read it again and tell new alerts by `id`. Needs the key's `alerts:stream` scope.
        """
        try:
            alerts = await backend.live(_key(ResourceError))
        except BackendError as exc:
            raise ResourceError(exc.message) from None
        return Alerts.model_validate({"alerts": absolute(alerts)}).model_dump_json()

    # Subscriptions: the SDK's listen handler, plus `alerts://live` fed by polling with each stream's key.
    bus = mcp._mcp_server.subscriptions
    if bus is not None:
        mcp._mcp_server.add_request_handler(
            "subscriptions/listen", SubscriptionsListenRequestParams, LiveListen(bus, backend, poll_s=poll_s)
        )

    return mcp
