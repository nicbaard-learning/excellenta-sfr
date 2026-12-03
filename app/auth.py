"""
Self-hosted OAuth 2.0 for the SFR MCP server.

Implements the Authorization Code flow with PKCE so that Claude.ai's
web connector can authenticate. Uses only Python stdlib (hmac, hashlib, secrets).

Endpoints:
    GET  /.well-known/oauth-authorization-server   — OAuth metadata (auto-discovery)
    GET  /oauth/authorize                           — Authorization endpoint
    POST /oauth/token                               — Token exchange endpoint

The MCP SSE app (mounted at /mcp) is wrapped with Bearer token validation.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
import urllib.parse
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.config import settings

logger = logging.getLogger(__name__)

# ── Configuration ──────────────────────────────────────────────────────
# These should be set via environment variables for production
CLIENT_ID = settings.mcp_oauth_client_id or "sfr-mcp"
CLIENT_SECRET = settings.mcp_oauth_client_secret or secrets.token_hex(32)
JWT_SECRET = settings.mcp_jwt_secret or secrets.token_hex(32)

# Base URL for constructing OAuth URLs (override for production)
# If not set, determined from request's host header
BASE_URL = settings.mcp_oauth_base_url or ""

# Token expiry (seconds)
TOKEN_EXPIRY = 86400  # 24 hours
AUTH_CODE_EXPIRY = 300  # 5 minutes

# In-memory auth code store (single-use, expiring)
# In production, consider using a database or Redis
auth_codes: dict[str, dict[str, Any]] = {}

# ── Router ─────────────────────────────────────────────────────────────
router = APIRouter(tags=["oauth"])


# ── Token management (HMAC-signed, no external deps) ──────────────────


def _make_token(sub: str, scope: str = "mcp") -> str:
    """Create an HMAC-SHA256 signed access token (stateless)."""
    now = int(time.time())
    payload = json.dumps(
        {
            "sub": sub,
            "scope": scope,
            "iat": now,
            "exp": now + TOKEN_EXPIRY,
            "jti": secrets.token_hex(16),
        },
        separators=(",", ":"),
    )
    payload_b64 = base64.urlsafe_b64encode(payload.encode()).rstrip(b"=").decode()
    sig = hmac.new(JWT_SECRET.encode(), payload_b64.encode(), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_token(token: str) -> dict[str, Any] | None:
    """Verify an HMAC-signed access token and return its payload."""
    try:
        parts = token.split(".")
        if len(parts) != 2:
            return None
        payload_b64, sig = parts
        expected_sig = hmac.new(
            JWT_SECRET.encode(), payload_b64.encode(), hashlib.sha256
        ).hexdigest()
        if hmac.compare_digest(sig, expected_sig):
            # Pad payload for decoding
            padding = 4 - len(payload_b64) % 4
            if padding != 4:
                payload_b64 += "=" * padding
            payload = json.loads(base64.urlsafe_b64decode(payload_b64))
            if payload.get("exp", 0) > time.time():
                return payload
    except Exception:
        logger.warning("Token verification failed", exc_info=True)
    return None


# ── OAuth Endpoints ───────────────────────────────────────────────────


def _get_base_url(request: Request) -> str:
    """Determine the base URL for constructing OAuth URLs."""
    if BASE_URL:
        return BASE_URL.rstrip("/")
    # Fall back to request's host header
    proto = request.headers.get("x-forwarded-proto", "https")
    host = request.headers.get("host", "localhost:8000")
    return f"{proto}://{host}"  # nosemgrep: python.flask.security.injection.raw-html-concat.raw-html-format, python.flask.security.audit.directly-returned-format-string.directly-returned-format-string


@router.get("/.well-known/oauth-authorization-server")
async def well_known_oauth(request: Request):
    """OAuth 2.0 Authorization Server Metadata (RFC 8414).

    This lets Claude.ai auto-discover OAuth endpoints without manual config.
    """
    base = _get_base_url(request)
    return {
        "issuer": base,
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/oauth/token",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code"],
        "code_challenge_methods_supported": ["S256", "plain"],
        "token_endpoint_auth_methods_supported": ["client_secret_basic", "none"],
    }


@router.get("/oauth/authorize")
async def oauth_authorize(
    request: Request,
    response_type: str = "code",
    client_id: str = "",
    redirect_uri: str = "",
    state: str = "",
    code_challenge: str = "",
    code_challenge_method: str = "S256",
):
    """OAuth 2.0 Authorization Endpoint.

    Shows a consent page with two options:
      1. Auto-Redirect (default) — redirects the browser back to the client's
         redirect_uri with the code, as per standard OAuth 2.0.
      2. Manual Code (fallback) — displays the authorization code for the user
         to copy and paste into their MCP client.

    Perplexity, Cursor, and most MCP clients use the redirect flow.
    Claude.ai's web connector may need the manual-code fallback.
    """
    # Validate required params
    if response_type != "code":
        return HTMLResponse("<h1>Invalid response_type</h1>", status_code=400)
    if not redirect_uri:
        return HTMLResponse("<h1>Missing redirect_uri</h1>", status_code=400)

    # Accept any client_id — Claude.ai's web connector generates its own.
    # Log unknown ones so we can track them, but don't reject.
    if client_id and client_id != CLIENT_ID:
        logger.info("OAuth authorize with unrecognised client_id=%r — accepting anyway", client_id)

    # Render consent page with both flows
    base = _get_base_url(request)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Authorize MCP Connection</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
           background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
           display: flex; justify-content: center; align-items: center;
           min-height: 100vh; margin: 0; padding: 16px; }}
    .card {{ background: white; border-radius: 16px; box-shadow: 0 8px 32px rgba(0,0,0,0.15);
             padding: 40px; max-width: 460px; width: 100%; }}
    .icon {{ font-size: 48px; margin-bottom: 12px; }}
    h1 {{ font-size: 22px; margin: 0 0 4px; color: #1a1a2e; }}
    .subtitle {{ color: #666; font-size: 14px; line-height: 1.5; margin: 0 0 24px; }}
    .details {{ text-align: left; background: #f8f9fa; border-radius: 10px; padding: 16px;
               margin-bottom: 24px; font-size: 13px; border: 1px solid #e9ecef; }}
    .details dt {{ font-weight: 600; color: #1a1a2e; margin-top: 8px; }}
    .details dt:first-child {{ margin-top: 0; }}
    .details dd {{ margin: 4px 0 0 0; color: #666; word-break: break-all; }}
    .details dd code {{ background: #e9ecef; padding: 2px 6px; border-radius: 4px;
                        font-size: 12px; font-family: 'SF Mono', 'Consolas', monospace; }}
    .btn {{ display: inline-flex; align-items: center; justify-content: center; gap: 8px;
            width: 100%; padding: 14px 24px; border-radius: 10px;
            font-size: 15px; font-weight: 600; border: none; cursor: pointer;
            transition: all 0.2s ease; }}    
    .btn-primary {{ background: #0066cc; color: white; }}
    .btn-primary:hover {{ background: #0052a3; transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,102,204,0.3); }}
    .btn-secondary {{ background: white; color: #555; border: 1.5px solid #d0d0d0; margin-top: 10px; }}
    .btn-secondary:hover {{ background: #f8f9fa; border-color: #b0b0b0; }}
    .divider {{ display: flex; align-items: center; gap: 12px; margin: 20px 0; color: #aaa; font-size: 13px; }}
    .divider::before, .divider::after {{ content: ''; flex: 1; height: 1px; background: #e0e0e0; }}
    .footer {{ text-align: center; margin-top: 20px; padding-top: 16px;
               border-top: 1px solid #e9ecef; }}
    .footer a {{ color: #888; font-size: 13px; text-decoration: none; }}
    .footer a:hover {{ color: #555; text-decoration: underline; }}
    .badge {{ display: inline-block; background: #e8f4fd; color: #0066cc; font-size: 11px;
              font-weight: 600; padding: 2px 8px; border-radius: 12px; margin-left: 6px; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="icon">🔐</div>
    <h1>Authorize Connection</h1>
    <p class="subtitle">A request was made to connect to the <strong>SFR Compliance Action Engine</strong>.</p>

    <div class="details">
      <dl>
        <dt>Application</dt>
        <dd><code>{urllib.parse.quote(client_id)}</code></dd>
        <dt>Capabilities</dt>
        <dd>Framework recommendations, evidence checklists, compliance translation,
            maturity assessment, roadmaps, risk intelligence, audit readiness</dd>
        <dt>Redirect URI</dt>
        <dd><code>{urllib.parse.quote(redirect_uri)}</code></dd>
      </dl>
    </div>

    <form method="POST" action="/oauth/approve">
      <input type="hidden" name="client_id" value="{client_id}">
      <input type="hidden" name="redirect_uri" value="{redirect_uri}">
      <input type="hidden" name="state" value="{state}">
      <input type="hidden" name="code_challenge" value="{code_challenge}">
      <input type="hidden" name="code_challenge_method" value="{code_challenge_method}">
      <input type="hidden" name="mode" value="redirect" id="mode-input">

      <button type="submit" name="action" value="approve" class="btn btn-primary" onclick="document.getElementById('mode-input').value='redirect'">
        Authorize &amp; Continue
      </button>

      <div class="divider">or</div>

      <button type="submit" name="action" value="approve" class="btn btn-secondary" onclick="document.getElementById('mode-input').value='manual'">
        Show Authorization Code
      </button>
    </form>

    <div class="footer">
      <a href="#" onclick="document.getElementById('mode-input').value='manual'; this.closest('form').submit(); return false;">
        Can't connect? Use manual code instead
      </a>
    </div>
    <p style="margin-top:12px;font-size:12px;color:#999;text-align:center;">
      By authorizing, you grant this client access to read compliance data
      through the SFR MCP server.
    </p>
  </div>
</body>
</html>"""
    return HTMLResponse(html)


@router.post("/oauth/approve")
async def oauth_approve(request: Request):
    """Handle the authorization consent form submission.

    Supports two modes (set via the `mode` form field):
      - "redirect" (default): redirects back to the client's redirect_uri with
        the code and state (standard OAuth 2.0 Authorization Code flow).
      - "manual": displays the authorization code on a success page for the
        user to copy and paste into their MCP client.

    Perplexity, Cursor, and most MCP clients use the redirect flow.
    Claude.ai's web connector may need the manual-code fallback.
    """
    form = await request.form()
    action = form.get("action", "")
    client_id = form.get("client_id", "")
    redirect_uri = form.get("redirect_uri", "")
    state = form.get("state", "")
    code_challenge = form.get("code_challenge", "")
    code_challenge_method = form.get("code_challenge_method", "S256")
    mode = form.get("mode", "redirect")

    if action not in ("", "approve"):
        return HTMLResponse("<h1>Authorization declined</h1>", status_code=403)

    # Generate single-use auth code
    code = secrets.token_urlsafe(32)
    auth_codes[code] = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": code_challenge_method,
        "expires_at": time.time() + AUTH_CODE_EXPIRY,
    }

    if mode == "manual":
        # Show success page with the code — user copies it into their MCP client
        html = _manual_code_page(code, client_id)
        return HTMLResponse(html)

    # Default: redirect back to the client's redirect_uri with the code and state
    # (standard OAuth 2.0 Authorization Code flow — used by Perplexity, Cursor, etc.)
    params = urllib.parse.urlencode({"code": code, "state": state})
    separator = "&" if "?" in redirect_uri else "?"
    redirect_url = f"{redirect_uri}{separator}{params}"
    return RedirectResponse(url=redirect_url, status_code=302)


@router.post("/oauth/token")
async def oauth_token(request: Request):
    """OAuth 2.0 Token Endpoint.

    Claude.ai exchanges the authorization code for an access token here.
    """
    # Support both form-encoded and JSON bodies
    try:
        body = await request.json()
    except Exception:
        body = dict(await request.form())

    grant_type = body.get("grant_type", "authorization_code")
    code = body.get("code", "")
    redirect_uri = body.get("redirect_uri", "")
    client_id = body.get("client_id", "")
    client_secret = body.get("client_secret", "")
    code_verifier = body.get("code_verifier", "")

    # Validate grant type
    if grant_type != "authorization_code":
        return JSONResponse(
            {"error": "unsupported_grant_type"}, status_code=400
        )

    # Validate auth code
    if code not in auth_codes:
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "Code not found or already used"},
            status_code=400,
        )

    stored = auth_codes.pop(code)  # Single-use

    if stored["expires_at"] < time.time():
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "Code expired"},
            status_code=400,
        )

    if client_id and stored["client_id"] and client_id != stored["client_id"]:
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "Client ID mismatch"},
            status_code=400,
        )

    # PKCE verification (simplified - accepts if challenge matches verifier)
    if stored.get("code_challenge") and code_verifier:
        if stored["code_challenge_method"] == "S256":
            expected_challenge = base64.urlsafe_b64encode(
                hashlib.sha256(code_verifier.encode()).digest()
            ).rstrip(b"=").decode()
            if stored["code_challenge"] != expected_challenge:
                return JSONResponse(
                    {"error": "invalid_grant", "error_description": "PKCE verification failed"},
                    status_code=400,
                )

    # Issue access token
    access_token = _make_token(sub=client_id or CLIENT_ID)

    return {
        "access_token": access_token,
        "token_type": "bearer",  # nosec B105 - OAuth token type, not a password
        "expires_in": TOKEN_EXPIRY,
        "scope": "mcp",
    }


# ── Manual-code success page ──────────────────────────────────────────


def _manual_code_page(code: str, client_id: str) -> str:
    """Render the manual authorization code page (fallback for clients that
    can't handle the redirect flow, e.g. Claude.ai's web connector)."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Authorization Successful</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
           background: linear-gradient(135deg, #22c55e 0%, #16a34a 100%);
           display: flex; justify-content: center; align-items: center;
           min-height: 100vh; margin: 0; padding: 16px; }}
    .card {{ background: white; border-radius: 16px; box-shadow: 0 8px 32px rgba(0,0,0,0.15);
             padding: 40px; max-width: 520px; width: 100%; text-align: center; }}
    .icon {{ font-size: 48px; margin-bottom: 12px; }}
    h1 {{ font-size: 22px; margin: 0 0 4px; color: #166534; }}
    p {{ color: #666; font-size: 14px; line-height: 1.5; margin: 0 0 20px; }}
    .code-box {{ background: #f8f9fa; border: 2px dashed #22c55e; border-radius: 10px;
                 padding: 20px; font-family: 'SF Mono', 'Cascadia Code', 'Consolas', monospace;
                 font-size: 14px; word-break: break-all; user-select: all;
                 margin-bottom: 20px; cursor: pointer; transition: all 0.2s; }}
    .code-box:hover {{ background: #f0fdf4; border-color: #16a34a; }}
    .code-box.copied {{ background: #f0fdf4; border-color: #15803d; }}
    .hint {{ font-size: 12px; color: #999; margin-bottom: 20px; }}
    .btn {{ display: inline-flex; align-items: center; justify-content: center; gap: 8px;
            padding: 12px 32px; border-radius: 10px; font-size: 15px; font-weight: 600;
            border: none; cursor: pointer; transition: all 0.2s ease;
            background: #22c55e; color: white; }}
    .btn:hover {{ background: #16a34a; transform: translateY(-1px); box-shadow: 0 4px 12px rgba(34,197,94,0.3); }}
    .btn-success {{ background: #15803d; }}
    .steps {{ text-align: left; background: #f8f9fa; border-radius: 10px; padding: 16px;
              margin-bottom: 20px; border: 1px solid #e9ecef; }}
    .steps ol {{ margin: 8px 0 0; padding-left: 20px; }}
    .steps li {{ color: #555; font-size: 13px; line-height: 1.8; }}
    .state-info {{ font-size: 11px; color: #999; margin-top: 16px; padding-top: 16px;
                   border-top: 1px solid #eee; }}
  </style>
  <script>
    function copyCode() {{
      const code = document.getElementById('auth-code');
      const text = code.textContent;
      navigator.clipboard.writeText(text).then(() => {{
        const btn = document.getElementById('copy-btn');
        code.classList.add('copied');
        btn.textContent = '✓ Copied!';
        btn.classList.add('btn-success');
        setTimeout(() => {{ btn.textContent = 'Copy Code'; btn.classList.remove('btn-success'); code.classList.remove('copied'); }}, 3000);
      }}).catch(() => {{
        // Fallback: select the text
        const range = document.createRange();
        range.selectNodeContents(code);
        window.getSelection().removeAllRanges();
        window.getSelection().addRange(range);
      }});
    }}
  </script>
</head>
<body>
  <div class="card">
    <div class="icon">✅</div>
    <h1>Authorization Successful</h1>
    <p>Your MCP connection has been authorized. Complete the setup by copying the code below into your client.</p>

    <div class="steps">
      <strong style="font-size:13px;color:#333;">How to complete the connection:</strong>
      <ol>
        <li>Click the code below to copy it</li>
        <li>Return to your MCP client (Perplexity, Claude.ai, etc.)</li>
        <li>Paste the code where prompted</li>
      </ol>
    </div>

    <div class="code-box" id="auth-code" onclick="copyCode()">{code}</div>
    <button class="btn" id="copy-btn" onclick="copyCode()">Copy Code</button>
    <p class="hint">This code expires in 5 minutes. You can also paste it into the authorization field in your MCP client.</p>
    <div class="state-info">Client ID: {client_id}</div>
  </div>
</body>
</html>"""


# ── MCP Auth Middleware (raw ASGI — compatible with SSE) ─────────────


class MCPAuthMiddleware:
    """Raw ASGI middleware that validates Bearer tokens on MCP SSE endpoints.

    This is a pure ASGI middleware (NOT Starlette's BaseHTTPMiddleware) to
    avoid the known incompatibility between BaseHTTPMiddleware and SSE streaming
    responses. It passes through ASGI messages without buffering the body.

    Wraps only the mounted MCP sub-app (/mcp/sse, /mcp/messages) and requires
    a token on every HTTP request into it. CORS preflight is answered by the
    outer CORSMiddleware before it gets here.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http",):
            await self.app(scope, receive, send)
            return

        # This middleware only wraps the mounted MCP sub-app, so every HTTP
        # request reaching it needs a token. Don't match on scope["path"]:
        # starlette 1.x keeps the full path ("/mcp/sse") inside a Mount, so a
        # check for "/sse" would silently let requests through.
        path = scope.get("path", "")

        headers = dict(scope.get("headers", []))
        auth_bytes = headers.get(b"authorization", b"")
        auth_header = auth_bytes.decode("utf-8", errors="replace")

        if not auth_header.startswith("Bearer "):
            logger.warning("MCP request without Bearer token: %s", path)  # nosemgrep: python.lang.security.audit.logging.logger-credential-disclosure.python-logger-credential-disclosure
            return await _send_401(send, "Unauthorized – Bearer token required")

        token_str = auth_header[len("Bearer "):]
        payload = verify_token(token_str)
        if not payload:
            logger.warning("MCP request with invalid/expired token: %s", path)  # nosemgrep: python.lang.security.audit.logging.logger-credential-disclosure.python-logger-credential-disclosure
            return await _send_401(send, "Invalid or expired token")

        logger.debug("Authenticated MCP request: sub=%s scope=%s", payload.get("sub"), payload.get("scope"))

        await self.app(scope, receive, send)


async def _send_401(send, message: str):
    """Send a 401 Unauthorized response via raw ASGI send."""
    body = message.encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": 401,
        "headers": [
            (b"content-type", b"text/plain; charset=utf-8"),
            (b"content-length", str(len(body)).encode()),
            (b"www-authenticate", b"Bearer"),
        ],
    })
    await send({
        "type": "http.response.body",
        "body": body,
    })
