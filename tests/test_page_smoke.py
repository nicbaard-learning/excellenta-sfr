"""Smoke test: every HTML page renders and the MCP mount answers.

Guards the starlette 1.x upgrade (TemplateResponse(request, name, ctx),
Mount/CORSMiddleware/BaseHTTPMiddleware, mcp.sse_app()). Uses the
database from .env, like the other page tests.
"""

import pytest
from fastapi.testclient import TestClient

from app.auth import _make_token
from app.database import SessionLocal
from app.main import app
from app.models.framework import Framework

client = TestClient(app)


@pytest.fixture(scope="module")
def popia():
    s = SessionLocal()
    try:
        fw = s.query(Framework).filter(Framework.code == "EMEA-ZA").first()
        assert fw is not None, "EMEA-ZA framework missing"
        return fw.id, fw.name
    finally:
        s.close()


@pytest.mark.parametrize("path", [
    "/", "/evidence", "/translate", "/maturity", "/roadmap",
    "/risk-intelligence", "/about", "/frameworks", "/framework-progress","/recommend",
    "/compare", "/controls/GOV-01", "/health", "/static/css/sfr.css",
])
def test_page_renders(path):
    r = client.get(path)
    assert r.status_code == 200, (path, r.status_code, r.text[:300])


def test_framework_and_compare_and_print_pages(popia):
    fw_id, fw_name = popia
    for path, params in [
        (f"/frameworks/{fw_id}", None),
        ("/compare", {"fw1": fw_id, "fw2": fw_id}),
        ("/recommend", {"jurisdiction": "ZA"}),
        ("/api/roadmap/print", {"framework_name": fw_name}),
    ]:
        r = client.get(path, params=params)
        assert r.status_code == 200, (path, r.status_code, r.text[:300])
        assert "<html" in r.text.lower()


def _section_tree(html: str):
    """(balanced, [(depth, heading text)]) for the fw-section <details> blocks."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.stack, self.found, self.bad = [], [], False
            self._sum = None

        def handle_starttag(self, tag, attrs):
            if tag == "details":
                sec = "fw-section" in (dict(attrs).get("class") or "")
                self.stack.append(sec)
                if sec:
                    self.found.append([sum(self.stack[:-1]), ""])
            if tag == "summary" and self.stack and self.stack[-1]:
                self._sum = self.found[-1]

        def handle_endtag(self, tag):
            if tag == "summary":
                self._sum = None
            if tag == "details":
                if not self.stack:
                    self.bad = True
                else:
                    self.stack.pop()

        def handle_data(self, data):
            if self._sum is not None:
                self._sum[1] += data

    p = P()
    p.feed(html)
    return (not p.bad and not p.stack), [(d, " ".join(t.split())) for d, t in p.found]


def _framework_page(code):
    s = SessionLocal()
    try:
        fw = s.query(Framework).filter(Framework.code == code).first()
        assert fw is not None, f"{code} framework missing"
        fw_id = fw.id
    finally:
        s.close()
    r = client.get(f"/frameworks/{fw_id}")
    assert r.status_code == 200
    return r.text


def test_dora_sections_nest_inside_their_chapter():
    ok, tree = _section_tree(_framework_page("EU-DORA"))
    assert ok, "unbalanced <details>"
    texts = [t for _, t in tree]
    i = next(i for i, (d, t) in enumerate(tree) if t.startswith("Chapter II:"))
    j = next(j for j in range(i + 1, len(tree)) if tree[j][1].startswith("Section 1"))
    assert tree[i][0] == 0 and tree[j][0] == 1, texts[i:j + 1]


def test_popia_conditions_nest_inside_parts_inside_chapters():
    ok, tree = _section_tree(_framework_page("EMEA-ZA"))
    assert ok, "unbalanced <details>"
    assert max(d for d, _ in tree) >= 2, "conditions should sit two levels below their chapter"


def _fw_rows(html):
    # visible rows only: rows that don't match ?q= are rendered hidden
    return html.count('<tr class="fw-row">')


def test_frameworks_search_filters_by_code_and_name():
    all_html = client.get("/frameworks").text
    r = client.get("/frameworks", params={"q": "gdpr"})
    assert r.status_code == 200
    assert 'id="fw-filter"' in r.text and 'value="gdpr"' in r.text
    assert 0 < _fw_rows(r.text) < _fw_rows(all_html)
    assert "EU-GDPR" in r.text
    # rows are all GDPR ones; the empty-state row stays hidden
    assert 'id="fw-none" style="display:none"' in r.text


def test_frameworks_search_matches_all_words_case_insensitively():
    r = client.get("/frameworks", params={"q": "UK  gdpr"})
    assert "EMEA-UK-GDPR" in r.text
    # EU-GDPR is still in the page (so clearing the box can restore it) but hidden
    assert '<tr class="fw-row" style="display:none">\n          <td><code>EU-GDPR</code>' in r.text


def test_frameworks_search_unknown_term_shows_empty_state():
    r = client.get("/frameworks", params={"q": "zzz-no-such-framework"})
    assert r.status_code == 200
    assert _fw_rows(r.text) == 0
    assert "No frameworks match your search." in r.text
    assert 'id="fw-none" style="display:none"' not in r.text
    assert "0 of" in r.text
    # all rows are still in the page, hidden, so the box can be cleared
    assert r.text.count('<tr class="fw-row" style="display:none">') == _fw_rows(client.get("/frameworks").text)


def test_frameworks_search_box_present_and_text_count_unchanged():
    plain = client.get("/frameworks")
    assert 'id="fw-filter"' in plain.text and "total</span>" in plain.text
    marker = "frameworks with text loaded"
    filtered = client.get("/frameworks", params={"q": "zzz-no-such-framework"})
    assert marker in plain.text and marker in filtered.text
    assert (plain.text.split(marker)[0].rsplit(": ", 1)[1]
            == filtered.text.split(marker)[0].rsplit(": ", 1)[1])


def test_static_rejects_path_traversal():
    r = client.get("/static/..%2f..%2fmain.py")
    assert r.status_code == 404


# mcp's DNS-rebinding check only allows the hosts in settings (not "testserver").
HOST = {"Host": "localhost"}


@pytest.mark.parametrize("path", ["/mcp/sse", "/mcp/sse/", "/mcp/messages/",
                                  "/mcp/messages/?session_id=x", "/mcp/anything"])
@pytest.mark.parametrize("auth", [None, "Bearer not-a-token", "Basic abc"])
def test_mcp_requires_valid_token(path, auth):
    headers = dict(HOST)
    if auth:
        headers["Authorization"] = auth
    method = client.post if "messages" in path else client.get
    r = method(path, headers=headers)
    assert r.status_code == 401, (path, auth, r.status_code, r.text[:200])


def test_mcp_cors_preflight_needs_no_token():
    # CORSMiddleware must stay outside MCPAuthMiddleware so browsers can preflight.
    r = client.options("/mcp/sse", headers={
        **HOST,
        "Origin": "http://localhost:3000",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    })
    assert r.status_code == 200, (r.status_code, r.text[:200])
    assert "access-control-allow-origin" in r.headers


def test_mcp_messages_reach_mcp_app_with_token():
    # A valid token passes auth; mcp then rejects the missing session id
    # (400), which shows the Starlette Mount + sse_app() still route.
    token = _make_token(sub="smoke-test")
    r = client.post("/mcp/messages/", json={},
                    headers={**HOST, "Authorization": f"Bearer {token}"})
    assert r.status_code == 400, (r.status_code, r.text[:300])
