"""Site-wide authentication for SFR (everything except /health, /mcp and OAuth).

One shared key, SFR_API_KEY:
  * Services (TPRM, GRC) send it as ``X-API-Key: <key>`` (or ``Authorization: Bearer <key>``).
  * People open /login, enter the same key, and get a signed session cookie.

Rollout switches (environment):
  * SFR_API_KEY unset                  -> site open, nothing checked.
  * SFR_API_KEY set, SFR_AUTH_ENFORCE off -> requests without the key are let
    through but logged ("accept, don't require"), so callers can be switched
    over first.
  * SFR_API_KEY set, SFR_AUTH_ENFORCE=true -> requests without the key get 401
    (API/non-HTML) or a redirect to /login (browser pages).

/mcp and /oauth/* keep their own token check (app/auth.py).
"""

from __future__ import annotations

import hashlib
import hmac
import html
import logging
import time
import urllib.parse
from http.cookies import SimpleCookie

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config import settings

logger = logging.getLogger(__name__)

COOKIE_NAME = "sfr_session"
SESSION_SECONDS = 7 * 24 * 3600

# Paths that never need the site key.
_EXEMPT_EXACT = {"/health", "/login", "/logout"}
_EXEMPT_EXACT |= {"/mcp", "/.well-known/oauth-authorization-server"}
_EXEMPT_PREFIXES = ("/mcp/", "/oauth/", "/static/")

# Failed-login throttle (per client IP, in memory, single worker).
_MAX_FAILS = 10
_FAIL_WINDOW = 15 * 60
_fails: dict[str, list[float]] = {}

router = APIRouter(tags=["site-auth"], include_in_schema=False)


def _key() -> str:
    return settings.sfr_api_key


def _sign(expires: int) -> str:
    mac = hmac.new(_key().encode(), f"sfr-session:{expires}".encode(), hashlib.sha256)
    return f"{expires}.{mac.hexdigest()}"


def _session_valid(value: str) -> bool:
    try:
        expires_s, _ = value.split(".", 1)
        expires = int(expires_s)
    except ValueError:
        return False
    if expires < time.time():
        return False
    return hmac.compare_digest(value, _sign(expires))


def _key_matches(candidate: str) -> bool:
    return bool(candidate) and hmac.compare_digest(candidate.encode(), _key().encode())


def _safe_next(target: str) -> str:
    """Only allow local paths as a post-login destination."""
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return "/"


def _credentials_ok(headers: dict[bytes, bytes]) -> bool:
    api_key = headers.get(b"x-api-key", b"").decode("utf-8", "replace")
    if _key_matches(api_key):
        return True
    # Admin scripts already send X-API-Key = ADMIN_API_KEY (checked again by
    # the admin endpoints themselves), so the gate lets that key through too.
    admin = settings.admin_api_key
    if api_key and admin and hmac.compare_digest(api_key.encode(), admin.encode()):
        return True
    auth = headers.get(b"authorization", b"").decode("utf-8", "replace")
    if auth.startswith("Bearer ") and _key_matches(auth[len("Bearer "):]):
        return True
    cookie_header = headers.get(b"cookie", b"").decode("utf-8", "replace")
    if cookie_header:
        cookie = SimpleCookie()
        try:
            cookie.load(cookie_header)
        except Exception:
            return False
        morsel = cookie.get(COOKIE_NAME)
        if morsel and _session_valid(morsel.value):
            return True
    return False


class SiteAuthMiddleware:
    """Pure ASGI gate (safe with SSE/streaming; no body buffering)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not _key():
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if (
            scope.get("method") == "OPTIONS"  # CORS preflight carries no credentials
            or path in _EXEMPT_EXACT
            or path.startswith(_EXEMPT_PREFIXES)
        ):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        if _credentials_ok(headers):
            await self.app(scope, receive, send)
            return

        if not settings.sfr_auth_enforce:
            client = scope.get("client")
            logger.warning(
                "SFR auth (not enforced): no valid key on %s %s from %s",
                scope.get("method"), path, client[0] if client else "?",
            )
            await self.app(scope, receive, send)
            return

        wants_html = (
            b"text/html" in headers.get(b"accept", b"")
            and not path.startswith("/api/")
        )
        if wants_html:
            query = scope.get("query_string", b"").decode()
            target = path + (f"?{query}" if query else "")
            location = "/login?next=" + urllib.parse.quote(target, safe="")
            response = RedirectResponse(location, status_code=303)
        else:
            from fastapi.responses import JSONResponse

            response = JSONResponse(
                {"detail": "Authentication required (X-API-Key header)"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        await response(scope, receive, send)


# ── Login page ────────────────────────────────────────────────────────

_LOGIN_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SFR – Sign in</title>
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f6f8;display:flex;
justify-content:center;align-items:center;min-height:100vh;margin:0}}
.card{{background:#fff;border-radius:12px;box-shadow:0 4px 20px rgba(0,0,0,.1);padding:32px;
width:100%;max-width:360px}}
h1{{font-size:20px;margin:0 0 16px}}
input{{width:100%;padding:10px;border:1px solid #ccc;border-radius:8px;font-size:15px;
box-sizing:border-box;margin-bottom:12px}}
button{{width:100%;padding:11px;border:0;border-radius:8px;background:#0066cc;color:#fff;
font-size:15px;font-weight:600;cursor:pointer}}
.err{{color:#b00020;font-size:14px;margin-bottom:12px}}
</style></head><body><div class="card">
<h1>SFR – Shared Framework Repository</h1>
{error}
<form method="POST" action="/login">
<input type="hidden" name="next" value="{next}">
<input type="password" name="key" placeholder="Access key" autofocus required>
<button type="submit">Sign in</button>
</form></div></body></html>"""


def _login_page(next_url: str, error: str = "", status: int = 200) -> HTMLResponse:
    err = f'<div class="err">{html.escape(error)}</div>' if error else ""
    return HTMLResponse(
        _LOGIN_HTML.format(error=err, next=html.escape(next_url, quote=True)),
        status_code=status,
    )


@router.get("/login")
async def login_form(next: str = "/"):
    return _login_page(_safe_next(next))


@router.post("/login")
async def login_submit(request: Request):
    form = await request.form()
    next_url = _safe_next(str(form.get("next", "/")))
    if not _key():
        return RedirectResponse(next_url, status_code=303)
    ip = request.client.host if request.client else "?"
    now = time.time()
    recent = [t for t in _fails.get(ip, []) if now - t < _FAIL_WINDOW]
    if len(recent) >= _MAX_FAILS:
        _fails[ip] = recent
        logger.warning("SFR login throttled for %s", ip)
        return _login_page(next_url, "Too many attempts. Try again later.", 429)
    if not _key_matches(str(form.get("key", ""))):
        recent.append(now)
        _fails[ip] = recent
        logger.warning("SFR login failed from %s", ip)
        return _login_page(next_url, "Wrong key.", 401)
    _fails.pop(ip, None)
    response = RedirectResponse(next_url, status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        _sign(int(time.time()) + SESSION_SECONDS),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto") == "https",
        samesite="lax",
    )
    return response


@router.get("/logout")
async def logout():
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response
