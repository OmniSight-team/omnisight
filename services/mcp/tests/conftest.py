"""The MCP service's tests need no database and no stack: the backend is a fake (OMNI-1502)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
