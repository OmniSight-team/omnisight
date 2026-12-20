"""What the MCP tools and the live stream call (OMNI-1502, OMNI-1503, D-73): one small interface, so the backend can be swapped (NFR-6a).

`QueryBackend` is the real one: the query service's `/integrations/agent/*` routes, with the agent's own key, so
every check (key, scope, role) and every log line happen there, next to the database. Tests use a fake that
answers the same contract.
"""

from typing import Any, Protocol

import httpx


class BackendError(Exception):
    """A refused or failed call: the HTTP status and the message the agent is shown."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class Backend(Protocol):
    async def search(self, key: str, query: str, k: int) -> dict[str, Any]: ...

    async def analyze(self, key: str, segment_id: int) -> dict[str, Any]: ...

    async def alerts(self, key: str, status: str | None, limit: int) -> list[dict[str, Any]]: ...

    async def live(self, key: str) -> list[dict[str, Any]]: ...

    async def live_poll(self, key: str, after: int | None) -> dict[str, Any]: ...


def _message(resp: httpx.Response) -> str:
    """The query service's `detail`, made readable: a string as it is, a validation list as `field: problem`."""
    try:
        detail = resp.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list):
        return "invalid arguments: " + "; ".join(
            f"{'.'.join(str(p) for p in d.get('loc', [])[1:])}: {d.get('msg')}" for d in detail if isinstance(d, dict)
        )
    return f"OmniSight answered {resp.status_code}"


class QueryBackend:
    def __init__(self, base_url: str, timeout_s: float):
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    async def _get(self, key: str, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout_s) as client:
                resp = await client.get(path, params=params, headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as exc:
            raise BackendError(503, "OmniSight is unreachable") from exc
        if resp.status_code >= 400:
            raise BackendError(resp.status_code, _message(resp))
        return resp.json()

    async def search(self, key: str, query: str, k: int) -> dict[str, Any]:
        return await self._get(key, "/integrations/agent/search", {"q": query, "k": k})

    async def analyze(self, key: str, segment_id: int) -> dict[str, Any]:
        return await self._get(key, f"/integrations/agent/segments/{segment_id}/analysis")

    async def alerts(self, key: str, status: str | None, limit: int) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit}
        if status is not None:
            params["status"] = status
        return await self._get(key, "/integrations/agent/alerts", params)

    async def live(self, key: str) -> list[dict[str, Any]]:
        """`alerts://live`: the 20 newest alerts."""
        return await self._get(key, "/integrations/agent/alerts/live")

    async def live_poll(self, key: str, after: int | None) -> dict[str, Any]:
        """The stream's poll: `{last_id, alerts}`, the alerts raised after `after` (none on the first poll)."""
        return await self._get(key, "/integrations/agent/alerts/live/poll", None if after is None else {"after": after})
