FROM python:3.13-slim

RUN pip install --no-cache-dir uv

WORKDIR /workspace

# The whole workspace, so uv resolves omnisight-mcp from the one lock file.
COPY pyproject.toml uv.lock ./
COPY services ./services

RUN uv sync --frozen --package omnisight-mcp

EXPOSE 8000

# OMNI-1502, D-73: the MCP server over Streamable HTTP at /mcp, reached only through nginx.
CMD ["uv", "run", "--package", "omnisight-mcp", "uvicorn", "omnisight_mcp.main:app", \
     "--app-dir", "services/mcp", "--host", "0.0.0.0", "--port", "8000", "--reload"]
