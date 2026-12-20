"""What every outside agent's call goes through (OMNI-1501, OMNI-1503, D-73): its key, the key's scopes, its
user's role, the rate limit, and a line in the log.

A key acts as **one user** and never past that user's role. `agent_key` reads the key from the database on every
call, so a revoked key, or one whose user was disabled, is refused on its very next call; `require_scope` adds the
scope and the user's **current** role. `agent_call` is what every agent route uses: those checks, then the rate
limit, then the route, and a row in `api_requests` with the call's real status, refused calls included. Only the
key's SHA-256 is ever stored.
"""

import hashlib
import json
import logging
import math
import secrets
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from fastapi import Depends, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from omnisight_common import Role
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal, get_db
from app.deps import INSUFFICIENT_ROLE_MESSAGE
from app.models import ApiKey, ApiRequest, User

logger = logging.getLogger(__name__)


class Scope(StrEnum):
    SEARCH = "search"
    ANALYZE = "analyze"
    ALERTS_READ = "alerts:read"
    ALERTS_STREAM = "alerts:stream"


EVERY_ROLE = (Role.OPERATOR, Role.ANALYST, Role.ADMIN)
# The roles the dashboard's own route allows, per scope (D-73), so a key never does what its user could not:
# search (`search.py`: operators, analysts, admins), the alert list (`alerts.py`: every signed-in role), a
# moment's frames and forecast (every signed-in role).
SCOPE_ROLES: dict[Scope, tuple[Role, ...]] = {
    Scope.SEARCH: (Role.OPERATOR, Role.ANALYST, Role.ADMIN),
    Scope.ANALYZE: EVERY_ROLE,
    Scope.ALERTS_READ: EVERY_ROLE,
    Scope.ALERTS_STREAM: EVERY_ROLE,
}

KEY_PREFIX = "osk_"
INVALID_KEY_MESSAGE = "invalid or revoked key"

agent_bearer = HTTPBearer(auto_error=False)


def new_key() -> str:
    """`osk_` and 32 random bytes, URL-safe base64: 47 characters."""
    return KEY_PREFIX + secrets.token_urlsafe(32)


def hash_key(key: str) -> str:
    """SHA-256 hex: a random 256-bit key needs no slow hash (D-73)."""
    return hashlib.sha256(key.encode()).hexdigest()


def agent_key(
    credentials: HTTPAuthorizationCredentials | None = Depends(agent_bearer), db: Session = Depends(get_db)
) -> tuple[ApiKey, User]:
    """The key and its user, read from the database on every call: 401 for no key, an unknown or revoked one,
    or one whose user is disabled. Records when the key was last used."""
    refused = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_KEY_MESSAGE, headers={"WWW-Authenticate": "Bearer"}
    )
    if credentials is None or not credentials.credentials.startswith(KEY_PREFIX):
        raise refused
    row = db.execute(
        select(ApiKey, User).join(User, User.id == ApiKey.user_id).where(ApiKey.key_hash == hash_key(credentials.credentials))
    ).first()
    if row is None:
        raise refused
    key, user = row
    if key.revoked_at is not None or not user.is_active:
        raise refused
    key.last_used_at = datetime.now(UTC)
    db.commit()
    return key, user


def check_scope(scope: Scope, key: ApiKey, user: User) -> None:
    """403 unless the key holds `scope` and its user's **current** role may use it."""
    if scope.value not in key.scopes:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"key lacks scope {scope.value}")
    if user.role not in SCOPE_ROLES[scope]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=INSUFFICIENT_ROLE_MESSAGE)


def require_scope(scope: Scope):
    """A valid key that holds `scope` (403 if not) and whose user's **current** role may use it (403 if not)."""

    def dependency(principal: tuple[ApiKey, User] = Depends(agent_key)) -> tuple[ApiKey, User]:
        check_scope(scope, *principal)
        return principal

    return dependency


# D-73: 60 calls a minute per key, a sliding window counted from `api_requests`, so it survives a restart.
RATE_LIMIT_PER_MIN = 60
RATE_WINDOW_S = 60
# The live stream's 1 s polls (D-73): not counted against the limit (one subscription would use all of it), and
# logged only when they deliver alerts. Logged under this name so the count can leave them out.
STREAM_POLL_TOOL = "alerts://live/poll"
ARGS_SUMMARY_MAX = 200
# The query parameter as the agent knows it (the tool's argument), in the log's summary.
ARG_NAMES = {"q": "query"}


def check_rate(db: Session, key: ApiKey) -> None:
    """429 with `Retry-After` when the key made `RATE_LIMIT_PER_MIN` calls in the last minute. Counts every logged
    call of the key (refused ones too: they are calls) except stream polls and calls this limit refused, so a
    client that keeps calling while limited is let in again a minute after its last counted call."""
    count, oldest_age_s = db.execute(
        select(func.count(), func.extract("epoch", func.now() - func.min(ApiRequest.at))).where(
            ApiRequest.key_id == key.id,
            ApiRequest.at > func.now() - timedelta(seconds=RATE_WINDOW_S),
            ApiRequest.tool != STREAM_POLL_TOOL,
            ApiRequest.status != status.HTTP_429_TOO_MANY_REQUESTS,
        )
    ).one()
    if count < RATE_LIMIT_PER_MIN:
        return
    retry_s = max(1, math.ceil(RATE_WINDOW_S - float(oldest_age_s)))
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"rate limit: {RATE_LIMIT_PER_MIN} calls per minute; retry in {retry_s} s",
        headers={"Retry-After": str(retry_s)},
    )


def args_summary(request: Request) -> str | None:
    """The call's arguments in one short line, e.g. `query="person running" k=5` (at most 200 characters)."""
    parts = []
    for name, value in [*request.path_params.items(), *request.query_params.multi_items()]:
        text = str(value)
        shown = text if text.lstrip("-").isdigit() else json.dumps(text, ensure_ascii=False)
        parts.append(f"{ARG_NAMES.get(name, name)}={shown}")
    return " ".join(parts)[:ARGS_SUMMARY_MAX] or None


def _log(key_id: int | None, tool: str, request: Request, started: float, code: int) -> None:
    """One row in `api_requests`, in its own session, so it never touches the route's (a failed call may have left
    that one unusable). A failure to log is reported in the service's log, never to the agent."""
    try:
        with SessionLocal() as db:
            db.add(ApiRequest(key_id=key_id, tool=tool, args_summary=args_summary(request),
                              latency_ms=round((time.perf_counter() - started) * 1000, 2), status=code))
            db.commit()
    except Exception:
        logger.exception("could not log the agent call to %s", tool)


def agent_call(tool: str, scope: Scope, *, counted: bool = True):
    """What every agent route goes through (D-73): a valid key (401), its scope and its user's current role (403),
    the rate limit (429; not for stream polls, `counted=False`), then the route. Every call is logged as `tool`
    with its real status, refused ones included, except a stream poll that is answered with nothing new (a route
    marks what it delivered in `request.state.delivered`)."""

    def dependency(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(agent_bearer),
        db: Session = Depends(get_db),
    ) -> Iterator[tuple[ApiKey, User]]:
        started = time.perf_counter()
        key_id: int | None = None
        code = status.HTTP_200_OK
        try:
            key, user = agent_key(credentials, db)
            key_id = key.id
            check_scope(scope, key, user)
            if counted:
                check_rate(db, key)
            yield key, user
        except HTTPException as exc:
            code = exc.status_code
            if key_id is None and credentials is not None:
                # A revoked key, or one whose user was disabled, is still logged under its key, so an admin sees
                # it is still being used.
                key_id = db.scalar(select(ApiKey.id).where(ApiKey.key_hash == hash_key(credentials.credentials)))
            raise
        except RequestValidationError:
            code = status.HTTP_422_UNPROCESSABLE_CONTENT
            raise
        except Exception:
            code = status.HTTP_500_INTERNAL_SERVER_ERROR
            raise
        finally:
            if counted or code != status.HTTP_200_OK or getattr(request.state, "delivered", 0):
                _log(key_id, tool, request, started, code)

    return dependency
