"""Scoped keys for outside AI agents (OMNI-1501, D-73).

An agent connects to the MCP service with a key instead of a login. The key acts as **one user** and never
past that user's role: at creation a scope the user's role cannot use is refused, and at every call the key,
its scopes and the user's current role are checked again (`integrations_auth`). Only the key's
SHA-256 is stored; the key itself is returned once, by the create call. Revoking sets `revoked_at`, and since
every call reads the key from the database, the very next call is refused.

Keys are created, listed and revoked by admins only, who also read the log of calls (`api_requests`, filled
by the agent routes in OMNI-1503). A key is never accepted on the dashboard's routes: those take a login token.
The agent's own routes (`integrations_agent`) are included in this router, so `main.py` has one line for both.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from omnisight_common import Role
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_role
from app.integrations_agent import router as agent_router
from app.integrations_auth import SCOPE_ROLES, Scope, agent_key, hash_key, new_key
from app.models import ApiKey, ApiRequest, User

router = APIRouter(prefix="/integrations", tags=["integrations"])


KEY_NOT_FOUND_MESSAGE = "key not found"
INACTIVE_USER_MESSAGE = "a key's user must be an existing, active user"
MAX_LOG_LIMIT = 500


class KeyCreateIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    scopes: list[Scope] = Field(min_length=1)
    # The user the key acts as; none: the admin creating it.
    user_id: int | None = None


class KeyCreatedOut(BaseModel):
    id: int
    name: str
    # The only time the key is ever shown.
    key: str
    scopes: list[Scope]
    user_id: int


class KeyOut(BaseModel):
    id: int
    name: str
    user_id: int
    user_email: str
    user_role: Role
    scopes: list[Scope]
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class RequestLogOut(BaseModel):
    id: int
    key_id: int | None
    key_name: str | None
    tool: str
    args_summary: str | None
    latency_ms: float
    status: int
    at: datetime


class WhoAmIOut(BaseModel):
    key_id: int
    name: str
    user_id: int
    role: Role
    scopes: list[Scope]


def _key_out(key: ApiKey, user: User) -> KeyOut:
    return KeyOut(
        id=key.id, name=key.name, user_id=user.id, user_email=user.email, user_role=user.role, scopes=key.scopes,
        created_at=key.created_at, last_used_at=key.last_used_at, revoked_at=key.revoked_at,
    )


@router.post("/keys", response_model=KeyCreatedOut, status_code=status.HTTP_201_CREATED)
def create_key(
    payload: KeyCreateIn, db: Session = Depends(get_db), admin: User = Depends(require_role(Role.ADMIN))
) -> KeyCreatedOut:
    user = db.get(User, admin.id if payload.user_id is None else payload.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=INACTIVE_USER_MESSAGE)
    scopes = list(dict.fromkeys(payload.scopes))
    beyond = [scope.value for scope in scopes if user.role not in SCOPE_ROLES[scope]]
    if beyond:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"a {user.role.value} cannot use scope {', '.join(beyond)}",
        )
    key = new_key()
    row = ApiKey(name=payload.name, user_id=user.id, key_hash=hash_key(key), scopes=[s.value for s in scopes])
    db.add(row)
    db.commit()
    return KeyCreatedOut(id=row.id, name=row.name, key=key, scopes=scopes, user_id=user.id)


@router.get("/keys", response_model=list[KeyOut])
def list_keys(db: Session = Depends(get_db), _admin: User = Depends(require_role(Role.ADMIN))) -> list[KeyOut]:
    """Every key, revoked ones too, newest first. Never the key or its hash."""
    rows = db.execute(
        select(ApiKey, User).join(User, User.id == ApiKey.user_id).order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
    ).all()
    return [_key_out(key, user) for key, user in rows]


@router.delete("/keys/{key_id}", response_model=KeyOut)
def revoke_key(
    key_id: int, db: Session = Depends(get_db), _admin: User = Depends(require_role(Role.ADMIN))
) -> KeyOut:
    """Revoked at once: the key's next call is refused. Revoking twice keeps the first time."""
    key = db.get(ApiKey, key_id)
    if key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=KEY_NOT_FOUND_MESSAGE)
    if key.revoked_at is None:
        key.revoked_at = datetime.now(UTC)
        db.commit()
    return _key_out(key, db.get(User, key.user_id))


@router.get("/log", response_model=list[RequestLogOut])
def request_log(
    key_id: int | None = None,
    limit: int = Query(100, ge=1, le=MAX_LOG_LIMIT),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role(Role.ADMIN)),
) -> list[RequestLogOut]:
    """The agents' calls, newest first."""
    query = select(ApiRequest, ApiKey.name).outerjoin(ApiKey, ApiKey.id == ApiRequest.key_id)
    if key_id is not None:
        query = query.where(ApiRequest.key_id == key_id)
    rows = db.execute(query.order_by(ApiRequest.at.desc(), ApiRequest.id.desc()).limit(limit)).all()
    return [
        RequestLogOut(
            id=r.id, key_id=r.key_id, key_name=name, tool=r.tool, args_summary=r.args_summary,
            latency_ms=r.latency_ms, status=r.status, at=r.at,
        )
        for r, name in rows
    ]


@router.get("/agent/whoami", response_model=WhoAmIOut)
def whoami(principal: tuple[ApiKey, User] = Depends(agent_key)) -> WhoAmIOut:
    """Who a key acts as and what it may do: the MCP service's check that a key works (OMNI-1504's connection
    test). Needs a valid key, no scope."""
    key, user = principal
    return WhoAmIOut(key_id=key.id, name=key.name, user_id=user.id, role=user.role, scopes=key.scopes)


router.include_router(agent_router)
