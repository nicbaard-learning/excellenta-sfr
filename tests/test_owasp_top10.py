"""OWASP Top 10:2025 builder: parses the saved risk pages into requirement JSON."""

import json

import pytest

from app.importers import owasp_top10
from app.importers.requirements import REQUIREMENTS_DIR, _validate

PAGE = """<html><body><nav><h2>Navigation</h2></nav><article>
<h1 id="x">A10:2025 Mishandling of Exceptional Conditions <img src="i.png"/></h1>
<h2 id="background">Background.</h2>
<p>A new <em>category</em> for 2025.</p>
<h2>Score table.</h2>
<table><tr><td>CWEs Mapped
</td><td>Total CVEs
</td></tr><tr><td>24
</td><td>3,416
</td></tr></table>
<h2>References.</h2>
<ul><li><p><a href="https://example.org/a">Cheat Sheet</a></p></li><li><a href="../A09/">A09</a></li></ul>
</article><footer><p>footer text</p></footer></body></html>"""


def test_parse_page():
    page = owasp_top10.parse_page(PAGE)
    assert page["number"] == "A10"
    assert page["title"] == "A10:2025 Mishandling of Exceptional Conditions"
    assert page["text"] == (
        "Background.\nA new category for 2025.\n\nScore table.\nCWEs Mapped: 24\nTotal CVEs: 3,416\n\n"
        "References.\n- Cheat Sheet (https://example.org/a)\n- A09"
    )
    assert "footer" not in page["text"] and "Navigation" not in page["text"]


def test_build_sorted_and_valid():
    other = PAGE.replace("A10:2025", "A02:2025")
    data = owasp_top10.build([PAGE, other])
    assert [r["ref"] for r in data["requirements"]] == ["a02", "a10"]
    assert data["framework_code"] == "OWASP-Top10"
    _validate(data, "sample")


def test_page_without_heading_raises():
    with pytest.raises(ValueError):
        owasp_top10.parse_page("<article><p>nothing</p></article>")


def test_real_source_parses():
    pages = owasp_top10.read_pages(owasp_top10.DEFAULT_SOURCE) if owasp_top10.DEFAULT_SOURCE.exists() else []
    if len(pages) < 10:
        pytest.skip("OWASP source pages are not all present")
    data = owasp_top10.build(pages)
    assert [r["number"] for r in data["requirements"]] == [f"A{n:02d}" for n in range(1, 11)]
    for r in data["requirements"]:
        for heading in ("Description.", "How to prevent.", "List of Mapped CWEs"):
            assert heading in r["text"], (r["number"], heading)
        assert "Skip to content" not in r["text"] and "Copyright" not in r["text"]
    _validate(data, "owasp-top10")


def test_shipped_file_matches_source():
    out = REQUIREMENTS_DIR / "owasp-top10.json"
    pages = owasp_top10.read_pages(owasp_top10.DEFAULT_SOURCE) if owasp_top10.DEFAULT_SOURCE.exists() else []
    if not out.exists() or len(pages) < 10:
        pytest.skip("owasp-top10.json or its source pages are not present")
    assert json.loads(out.read_text(encoding="utf-8")) == owasp_top10.build(pages)
