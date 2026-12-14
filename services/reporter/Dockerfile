FROM python:3.13-slim

RUN pip install --no-cache-dir uv

WORKDIR /workspace

# The whole workspace, so uv can resolve omnisight-reporter and omnisight-common together (as pfm's image does).
COPY pyproject.toml uv.lock ./
COPY services ./services

RUN uv sync --frozen --package omnisight-reporter

# The package is `reporter` (not installed: `package = false`), found on this path, as pfm's is through --app-dir.
ENV PYTHONPATH=/workspace/services/reporter

# No port: the reporter only reads and writes the database (OMNI-1302).
CMD ["uv", "run", "--package", "omnisight-reporter", "python", "-m", "reporter"]
