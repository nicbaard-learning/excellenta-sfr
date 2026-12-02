"""Site-wide key check (app/site_auth.py). No database needed: /health, /login,
and the gate itself answer before any query."""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

KEY = "test-key-123"
client = TestClient(app, follow_redirects=False)
HTML = {"accept": "text/html"}


@pytest.fixture
def enforced(monkeypatch):
    monkeypatch.setattr(settings, "sfr_api_key", KEY)
    monkeypatch.setattr(settings, "sfr_auth_enforce", True)


def test_open_when_no_key_configured(monkeypatch):
    monkeypatch.setattr(settings, "sfr_api_key", "")
    monkeypatch.setattr(settings, "sfr_auth_enforce", True)
    assert client.get("/login").status_code == 200  # nothing blocks it


def test_api_without_key_is_401(enforced):
    r = client.get("/api/frameworks")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_api_with_wrong_key_is_401(enforced):
    assert client.get("/api/frameworks", headers={"X-API-Key": "nope"}).status_code == 401


def test_docs_and_openapi_are_gated(enforced):
    assert client.get("/openapi.json").status_code == 401
    assert client.get("/docs", headers=HTML).status_code == 303


def test_page_redirects_to_login_with_next(enforced):
    r = client.get("/frameworks?x=1", headers=HTML)
    assert r.status_code == 303
    assert r.headers["location"] == "/login?next=%2Fframeworks%3Fx%3D1"


def test_health_login_and_static_are_exempt(enforced):
    assert client.get("/health").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/static/css/sfr.css").status_code != 401


def test_key_headers_pass_the_gate(enforced):
    # Reaches the app (any status except 401/303 from the gate).
    for headers in ({"X-API-Key": KEY}, {"Authorization": f"Bearer {KEY}"}):
        r = client.get("/api/does-not-exist", headers=headers)
        assert r.status_code == 404


def test_not_enforced_lets_requests_through_and_logs(monkeypatch, caplog):
    monkeypatch.setattr(settings, "sfr_api_key", KEY)
    monkeypatch.setattr(settings, "sfr_auth_enforce", False)
    with caplog.at_level("WARNING"):
        r = client.get("/api/does-not-exist")
    assert r.status_code == 404
    assert "not enforced" in caplog.text


def test_login_flow_sets_cookie_that_opens_the_site(enforced):
    login_client = TestClient(app, follow_redirects=False)  # own cookie jar
    bad = login_client.post("/login", data={"key": "nope", "next": "/x"})
    assert bad.status_code == 401
    assert "sfr_session" not in bad.cookies

    ok = login_client.post("/login", data={"key": KEY, "next": "/api/does-not-exist"})
    assert ok.status_code == 303
    assert ok.headers["location"] == "/api/does-not-exist"
    cookie = ok.cookies.get("sfr_session")
    assert cookie

    with_cookie = TestClient(app, follow_redirects=False, cookies={"sfr_session": cookie})
    assert with_cookie.get("/api/does-not-exist").status_code == 404


def test_forged_or_expired_cookie_rejected(enforced):
    forged = TestClient(app, follow_redirects=False, cookies={"sfr_session": "9999999999.abc"})
    assert forged.get("/api/frameworks").status_code == 401
    expired = TestClient(app, follow_redirects=False, cookies={"sfr_session": "1.abc"})
    assert expired.get("/api/frameworks").status_code == 401


def test_login_next_cannot_leave_the_site(enforced):
    r = TestClient(app, follow_redirects=False).post(
        "/login", data={"key": KEY, "next": "//evil.example"}
    )
    assert r.headers["location"] == "/"


def test_admin_key_in_x_api_key_passes_the_gate(enforced, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_key", "admin-key-456")
    r = client.get("/api/does-not-exist", headers={"X-API-Key": "admin-key-456"})
    assert r.status_code == 404
    # Reload endpoint reaches its own check (wrong body is not a 401 from the gate).
    r = client.post("/api/system/reload-requirements", headers={"X-API-Key": "admin-key-456"})
    assert r.status_code != 401


def test_empty_admin_key_never_matches(enforced, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_key", "")
    assert client.get("/api/frameworks", headers={"X-API-Key": ""}).status_code == 401


def test_mcp_lookalike_paths_are_not_exempt(enforced):
    assert client.get("/mcpanything").status_code == 401
    assert client.get("/.well-known/other").status_code == 401


def test_login_is_throttled_after_repeated_failures(enforced):
    from app import site_auth

    site_auth._fails.clear()
    for _ in range(site_auth._MAX_FAILS):
        assert client.post("/login", data={"key": "bad"}).status_code == 401
    assert client.post("/login", data={"key": KEY}).status_code == 429
    site_auth._fails.clear()


def test_mcp_keeps_its_own_token_check(enforced):
    # Gate passes /mcp through; the MCP middleware still demands its Bearer token.
    r = client.get("/mcp/sse", headers={"host": "localhost"})
    assert r.status_code == 401
    assert b"Bearer token required" in r.content
