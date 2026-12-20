"""OMNI-1501: scoped keys for outside agents, their tables and API (FR-8, NFR-7; D-73).

Requires Postgres (`docker compose up -d`); runs on the test database (conftest). A key is checked through
`/integrations/agent/whoami` and, for scopes and roles, through a small app using `require_scope`, the
dependency every agent route will use (OMNI-1503).
"""

import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from app import integrations_auth
from app.db import SessionLocal
from app.integrations_auth import Scope, require_scope
from app.main import app
from app.models import ApiKey, ApiRequest, User
from app.security import hash_password
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from omnisight_common import Role

client = TestClient(app)

TEST_PASSWORD = "Omni1501Pass!"
EMAILS = {
    Role.OPERATOR: "omni1501-operator@omnisight.local",
    Role.ANALYST: "omni1501-analyst@omnisight.local",
    Role.ADMIN: "omni1501-admin@omnisight.local",
}
INACTIVE = "omni1501-inactive@omnisight.local"

# A route that needs the search scope, as the agent's search route will (OMNI-1503).
scoped_app = FastAPI()


@scoped_app.get("/needs-search")
def _needs_search(principal=Depends(require_scope(Scope.SEARCH))) -> dict:
    return {"user_id": principal[1].id}


scoped_client = TestClient(scoped_app)


@pytest.fixture(scope="module", autouse=True)
def users():
    with SessionLocal() as s:
        for role, email in EMAILS.items():
            s.add(User(email=email, password_hash=hash_password(TEST_PASSWORD), role=role, is_active=True))
        s.add(User(email=INACTIVE, password_hash=hash_password(TEST_PASSWORD), role=Role.ANALYST, is_active=False))
        s.commit()
    yield
    with SessionLocal() as s:
        # Their keys and those keys' calls go with them (ON DELETE CASCADE).
        s.query(User).filter(User.email.in_([*EMAILS.values(), INACTIVE])).delete(synchronize_session=False)
        s.query(ApiRequest).filter(ApiRequest.key_id.is_(None)).delete()
        s.commit()


@pytest.fixture(autouse=True)
def no_keys():
    with SessionLocal() as s:
        s.query(ApiKey).delete()
        s.commit()


def _headers(role: Role) -> dict[str, str]:
    resp = client.post("/auth/login", json={"email": EMAILS[role], "password": TEST_PASSWORD})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _user_id(email: str) -> int:
    with SessionLocal() as s:
        return s.query(User.id).filter(User.email == email).scalar()


def _bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def _create(scopes=("search",), user_id=None, name="test agent") -> dict:
    body = {"name": name, "scopes": list(scopes)}
    if user_id is not None:
        body["user_id"] = user_id
    resp = client.post("/integrations/keys", json=body, headers=_headers(Role.ADMIN))
    assert resp.status_code == 201, resp.text
    return resp.json()


# --- Creating, listing, revoking ---


def test_a_key_is_shown_once_and_only_its_hash_is_stored():
    created = _create(scopes=["search", "alerts:read"])
    key = created["key"]
    assert key.startswith("osk_") and len(key) == 47
    assert created["scopes"] == ["search", "alerts:read"]
    assert created["user_id"] == _user_id(EMAILS[Role.ADMIN])
    with SessionLocal() as s:
        row = s.get(ApiKey, created["id"])
        assert row.key_hash == hashlib.sha256(key.encode()).hexdigest()
        assert key not in (row.name, row.key_hash)

    listed = client.get("/integrations/keys", headers=_headers(Role.ADMIN)).json()
    assert len(listed) == 1
    assert "key" not in listed[0] and "key_hash" not in listed[0]
    assert key not in str(listed)
    assert listed[0]["user_email"] == EMAILS[Role.ADMIN] and listed[0]["user_role"] == "admin"
    assert listed[0]["last_used_at"] is None and listed[0]["revoked_at"] is None


def test_two_keys_never_match():
    assert _create()["key"] != _create()["key"]


def test_the_list_is_newest_first_and_keeps_revoked_keys():
    first, second = _create(name="first"), _create(name="second")
    client.delete(f"/integrations/keys/{first['id']}", headers=_headers(Role.ADMIN))
    listed = client.get("/integrations/keys", headers=_headers(Role.ADMIN)).json()
    assert [k["name"] for k in listed] == ["second", "first"]
    assert listed[0]["revoked_at"] is None and listed[1]["revoked_at"] is not None
    assert second["id"] == listed[0]["id"]


@pytest.mark.parametrize(
    "body",
    [
        {"name": "x", "scopes": []},
        {"name": "x", "scopes": ["admin"]},
        {"name": "   ", "scopes": ["search"]},
        {"scopes": ["search"]},
    ],
)
def test_a_bad_key_request_is_refused(body):
    assert client.post("/integrations/keys", json=body, headers=_headers(Role.ADMIN)).status_code == 422


def test_repeated_scopes_are_kept_once():
    assert _create(scopes=["search", "search", "analyze"])["scopes"] == ["search", "analyze"]


@pytest.mark.parametrize("email", [INACTIVE, None])
def test_a_key_is_only_for_an_existing_active_user(email):
    user_id = 999_999_999 if email is None else _user_id(email)
    resp = client.post("/integrations/keys", json={"name": "x", "scopes": ["search"], "user_id": user_id},
                       headers=_headers(Role.ADMIN))
    assert resp.status_code == 422


def test_revoking_an_unknown_key_is_404_and_twice_keeps_the_first_time():
    assert client.delete("/integrations/keys/999999999", headers=_headers(Role.ADMIN)).status_code == 404
    created = _create()
    first = client.delete(f"/integrations/keys/{created['id']}", headers=_headers(Role.ADMIN)).json()
    again = client.delete(f"/integrations/keys/{created['id']}", headers=_headers(Role.ADMIN)).json()
    assert first["revoked_at"] is not None and again["revoked_at"] == first["revoked_at"]


# --- Admin only ---


@pytest.mark.parametrize(
    "method, path",
    [("post", "/integrations/keys"), ("get", "/integrations/keys"), ("delete", "/integrations/keys/1"),
     ("get", "/integrations/log")],
)
@pytest.mark.parametrize("role", [Role.OPERATOR, Role.ANALYST, None])
def test_only_admins_manage_keys_and_read_the_log(method, path, role):
    kwargs = {"json": {"name": "x", "scopes": ["search"]}} if method == "post" else {}
    headers = {} if role is None else _headers(role)
    resp = getattr(client, method)(path, headers=headers, **kwargs)
    assert resp.status_code == (401 if role is None else 403)


# --- A key on a call ---


def test_a_revoked_key_is_refused_on_its_very_next_call():
    created = _create()
    assert client.get("/integrations/agent/whoami", headers=_bearer(created["key"])).status_code == 200
    assert client.delete(f"/integrations/keys/{created['id']}", headers=_headers(Role.ADMIN)).status_code == 200
    resp = client.get("/integrations/agent/whoami", headers=_bearer(created["key"]))
    assert resp.status_code == 401 and resp.json()["detail"] == "invalid or revoked key"


@pytest.mark.parametrize("headers", [{}, _bearer("osk_not-a-real-key"), _bearer("not-even-a-key")])
def test_no_key_or_an_unknown_key_is_refused(headers):
    assert client.get("/integrations/agent/whoami", headers=headers).status_code == 401


def test_a_call_records_when_the_key_was_last_used():
    created = _create()
    client.get("/integrations/agent/whoami", headers=_bearer(created["key"]))
    listed = client.get("/integrations/keys", headers=_headers(Role.ADMIN)).json()
    assert listed[0]["last_used_at"] is not None


def test_a_key_acts_as_its_user_and_follows_that_users_current_role():
    operator = _user_id(EMAILS[Role.OPERATOR])
    created = _create(user_id=operator)
    me = client.get("/integrations/agent/whoami", headers=_bearer(created["key"])).json()
    assert me == {"key_id": created["id"], "name": "test agent", "user_id": operator, "role": "operator",
                  "scopes": ["search"]}
    with SessionLocal() as s:
        s.get(User, operator).role = Role.ANALYST
        s.commit()
    try:
        assert client.get("/integrations/agent/whoami", headers=_bearer(created["key"])).json()["role"] == "analyst"
    finally:
        with SessionLocal() as s:
            s.get(User, operator).role = Role.OPERATOR
            s.commit()


def test_a_disabled_users_key_stops_working():
    analyst = _user_id(EMAILS[Role.ANALYST])
    created = _create(user_id=analyst)
    with SessionLocal() as s:
        s.get(User, analyst).is_active = False
        s.commit()
    try:
        assert client.get("/integrations/agent/whoami", headers=_bearer(created["key"])).status_code == 401
    finally:
        with SessionLocal() as s:
            s.get(User, analyst).is_active = True
            s.commit()


def test_a_key_is_never_accepted_on_the_dashboards_routes():
    key = _create(scopes=list(Scope))["key"]
    for path in ("/integrations/keys", "/admin/ping", "/alerts", "/auth/me"):
        assert client.get(path, headers=_bearer(key)).status_code == 401


# --- Never past the user's role ---


def test_a_key_needs_the_scope_for_the_call():
    key = _create(scopes=["alerts:read"])["key"]
    resp = scoped_client.get("/needs-search", headers=_bearer(key))
    assert resp.status_code == 403 and resp.json()["detail"] == "key lacks scope search"
    assert scoped_client.get("/needs-search", headers=_bearer(_create(scopes=["search"])["key"])).status_code == 200


def test_a_key_cannot_get_a_scope_its_users_role_cannot_use(monkeypatch):
    # Today every role may search; a role the dashboard's search refused could not be given the scope.
    monkeypatch.setitem(integrations_auth.SCOPE_ROLES, Scope.SEARCH, (Role.ANALYST, Role.ADMIN))
    resp = client.post("/integrations/keys", json={"name": "x", "scopes": ["alerts:read", "search"],
                                                   "user_id": _user_id(EMAILS[Role.OPERATOR])},
                       headers=_headers(Role.ADMIN))
    assert resp.status_code == 422 and resp.json()["detail"] == "a operator cannot use scope search"


def test_a_key_loses_a_scope_when_its_users_role_no_longer_allows_it(monkeypatch):
    key = _create(scopes=["search"], user_id=_user_id(EMAILS[Role.OPERATOR]))["key"]
    assert scoped_client.get("/needs-search", headers=_bearer(key)).status_code == 200
    monkeypatch.setitem(integrations_auth.SCOPE_ROLES, Scope.SEARCH, (Role.ANALYST, Role.ADMIN))
    resp = scoped_client.get("/needs-search", headers=_bearer(key))
    assert resp.status_code == 403 and resp.json()["detail"] == "insufficient role"


def test_scope_roles_match_the_dashboards_routes():
    """If a dashboard route's roles change, this map must follow (D-73)."""
    every = {Role.OPERATOR, Role.ANALYST, Role.ADMIN}
    assert {scope: set(roles) for scope, roles in integrations_auth.SCOPE_ROLES.items()} == {
        Scope.SEARCH: every, Scope.ANALYZE: every, Scope.ALERTS_READ: every, Scope.ALERTS_STREAM: every,
    }


# --- The log ---


def test_the_log_is_newest_first_with_the_keys_name_and_filters_by_key():
    a, b = _create(name="agent a"), _create(name="agent b")
    now = datetime.now(UTC)
    with SessionLocal() as s:
        s.add_all([
            ApiRequest(key_id=a["id"], tool="search_video_semantics", args_summary='query="x" k=5', latency_ms=12.5,
                       status=200, at=now - timedelta(seconds=2)),
            ApiRequest(key_id=b["id"], tool="get_predictive_alerts", args_summary="limit=20", latency_ms=3.0,
                       status=403, at=now - timedelta(seconds=1)),
            ApiRequest(key_id=None, tool="whoami", latency_ms=1.0, status=401, at=now),
        ])
        s.commit()
    log = client.get("/integrations/log", headers=_headers(Role.ADMIN)).json()
    assert [(r["tool"], r["key_name"], r["status"]) for r in log[:3]] == [
        ("whoami", None, 401), ("get_predictive_alerts", "agent b", 403), ("search_video_semantics", "agent a", 200),
    ]
    only_a = client.get(f"/integrations/log?key_id={a['id']}", headers=_headers(Role.ADMIN)).json()
    assert [r["args_summary"] for r in only_a] == ['query="x" k=5']
