"""The MCP service's ASGI app (OMNI-1502, D-73): Streamable HTTP at `/mcp`, reached through nginx."""

from omnisight_mcp.backend import QueryBackend
from omnisight_mcp.server import build_server
from omnisight_mcp.settings import settings

mcp = build_server(QueryBackend(settings.query_base_url, settings.query_timeout_s), settings.omnisight_public_url)
app = mcp.http_app(path="/mcp")
