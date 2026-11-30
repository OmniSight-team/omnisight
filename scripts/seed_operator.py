"""A local operator account, for trying what only operators and analysts may do (OMNI-909: confirm,
dismiss and assign alerts). The admin account cannot review alerts (NFR-7).

Reads `OPERATOR_EMAIL` and `OPERATOR_PASSWORD` from `.env` (never committed; `.env.example` has the
names). Like `seed_admin.py`, it does nothing if the account already exists.

    uv run python scripts/seed_operator.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "query"))

from omnisight_common import Role  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402


def env(name: str) -> str:
    """From the environment, else from `.env`."""
    if os.environ.get(name):
        return os.environ[name]
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name:
            return value.strip()
    raise SystemExit(f"{name} is not set in .env")


def seed_operator() -> None:
    email, password = env("OPERATOR_EMAIL"), env("OPERATOR_PASSWORD")
    with SessionLocal() as session:
        if session.query(User).filter_by(email=email).first():
            print(f"operator account already exists: {email}")
            return
        session.add(User(email=email, password_hash=hash_password(password), role=Role.OPERATOR, is_active=True))
        session.commit()
        print(f"seeded operator account: {email}")


if __name__ == "__main__":
    seed_operator()
