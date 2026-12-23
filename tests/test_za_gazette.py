"""Cybercrimes Act builder: Government Gazette PDF text -> requirement JSON."""

import json
import re

import pytest

from app.importers import za_gazette as zg
from app.importers.requirements import REQUIREMENTS_DIR, _validate


def test_clean_page_drops_heads_and_normalises():
    text = "\n".join([
        "This gazette is also available free online at www.gpwonline.co.za",
        "6  No. 44651 GOVERNMENT GAZETTE, 1 JuNE 2021",
        "Act No. 19 of 2020 Cybercrimes Act, 2020",
        "32. Search for, access to, or seizure of article",
        "‘‘article’’means any—",
        "‘‘data’’, ‘‘computer’’; Deﬁnitions",
        "ORDERS TO P ROTECT COMPLAINANTS OF A KIND",
    ])
    assert zg.clean_page(text) == [
        "32. Search for, access to, or seizure of article",
        "“article” means any—",
        "“data”, “computer”; Definitions",
        "ORDERS TO PROTECT COMPLAINANTS OF A KIND",
    ]


def test_paragraphs_reflow_and_hyphens():
    lines = ["1. (1) In this Act, unless", "the context indicates otherwise—", "“article” means any—",
             "(a) data;", "(b) computer pro-", "gram;"]
    assert zg._paragraphs(lines) == (
        "1. (1) In this Act, unless the context indicates otherwise—\n“article” means any—\n(a) data;\n"
        "(b) computer program;"
    )


def test_clean_page_drops_first_page_furniture():
    text = "5. Unlawful interference with data\n(English text signed by the President)\n(Assented to 26 May 2021)"
    assert zg.clean_page(text) == ["5. Unlawful interference with data"]


def test_heading_tail_matches_a_slightly_different_printed_heading():
    # s 50 prints "...requesting assistance..." where the contents list says "...requesting mutual assistance..."
    block = ["Any person who may be so ordered.", "Issuing of direction requesting assistance from foreign State"]
    title = "Issuing of direction requesting mutual assistance from foreign State"
    assert zg._drop_heading_tail(block, title) == ["Any person who may be so ordered."]
    # A last line that ends like a sentence is text, even if it resembles the title.
    kept = ["Issuing of direction requesting assistance from foreign State."]
    assert zg._drop_heading_tail(kept, title) == kept


def _sample_lines() -> list[str]:
    toc = ["ARRANGEMENT OF SECTIONS", "Sections", "CHAPTER 1", "DEFINITIONS AND INTERPRETATION",
           "1. Definitions and interpretation", "CHAPTER 2", "CYBERCRIMES AND", "OTHER MATTERS",
           "PART I: CYBERCRIMES", "2. Unlawful access", "3. Unlawful interception of", "data"]
    toc += [f"{n}. Section {n} title" for n in range(4, 61)]
    toc += ["Schedule"]
    body = ["CHAPTER 1", "DEFINITIONS AND INTERPRETATION", "Definitions and interpretation",
            "1. (1) In this Act—", "“data” means information;", "CHAPTER 2", "CYBERCRIMES AND", "OTHER MATTERS",
            "PART I: CYBERCRIMES", "Unlawful access", "2. Any person who unlaw-", "fully accesses data commits an offence.",
            "Unlawful interception of", "data", "3. Any person who intercepts."]
    for n in range(4, 61):
        body += [f"Section {n} title", f"{n}. Text of section {n}."]
    body += ["Schedule", "Laws repealed", "Item 1"]
    return toc + body


def test_sample_structure():
    data = zg.build(_sample_lines())
    items = {i["ref"]: i for i in data["requirements"]}
    assert items["ch1"]["title"] == "Definitions and interpretation"
    assert items["ch2"]["title"] == "Cybercrimes and other matters"
    assert items["ch2-pI"]["kind"] == "part" and items["ch2-pI"]["parent_ref"] == "ch2"
    assert items["s1"]["parent_ref"] == "ch1" and items["s1"]["text"].startswith("(1) In this Act")
    assert items["s1"]["text"].endswith("“data” means information;")
    assert items["s2"]["parent_ref"] == "ch2-pI"
    assert items["s2"]["text"] == "Any person who unlawfully accesses data commits an offence."
    assert items["s3"]["title"] == "Unlawful interception of data"
    assert items["s3"]["text"] == "Any person who intercepts."
    assert items["s60"]["text"] == "Text of section 60."
    assert items["schedule"]["kind"] == "schedule" and "Item 1" in items["schedule"]["text"]
    assert len([i for i in data["requirements"] if i["kind"] == "section"]) == 60


def test_sample_commencement_status():
    items = {i["ref"]: i for i in zg.build(_sample_lines())["requirements"]}
    not_in_force = {n for n in range(1, 61) if items[f"s{n}"]["status"] == "not_in_force"}
    assert not_in_force == {20, 21, 22, 23, 41, 42, 43, 44, 46, 47, 48, 49, 50, 51, 52, 54}
    assert "R. 42 of 2021" in items["s54"]["status_note"]
    assert items["s38"]["status"] == "in_force" and "(1)(d), (e) and (f)" in items["s38"]["status_note"]
    assert "(3) and (4)" in items["s40"]["status_note"]
    assert items["s2"]["status"] == "in_force" and items["s2"]["status_note"] is None
    assert items["s55"]["status"] == "in_force"
    assert "11B" in items["schedule"]["status_note"]


def test_sample_validates_for_the_importer():
    _validate(zg.build(_sample_lines()), "sample")


def test_toc_without_chapter_raises_value_error():
    with pytest.raises(ValueError):
        zg.parse_toc(["ARRANGEMENT OF SECTIONS", "1. Definitions", "Schedule", "CHAPTER 1"])


def test_missing_section_raises():
    lines = [ln for ln in _sample_lines() if not ln.startswith("30. Text")]
    with pytest.raises(ValueError):
        zg.build(lines)


_SOURCE = zg.DEFAULT_SOURCE


@pytest.fixture(scope="module")
def real():
    return zg.build(zg.read_lines(_SOURCE))


@pytest.mark.skipif(not _SOURCE.exists(), reason="Cybercrimes Act gazette PDF not saved")
def test_real_source_builds_and_validates(real):
    items = _validate(real, "za-cybercrimes")
    by_ref = {i["ref"]: i for i in items}
    sections = [i for i in items if i["kind"] == "section"]
    assert len(sections) == 60
    assert len([i for i in items if i["kind"] == "chapter"]) == 9
    assert len([i for i in items if i["kind"] == "part"]) == 6
    assert by_ref["s2"]["title"] == "Unlawful access"
    assert "unlawfully and intentionally" in by_ref["s2"]["text"]
    assert by_ref["s1"]["text"].count("“") > 30
    for s in sections:
        assert len(s["text"]) > 40, f"s{s['number']} text is too short: {s['text']!r}"
        assert "GAZETTE" not in s["text"] and "STAATSKOERANT" not in s["text"]
        assert not s["text"].rstrip().split("\n")[-1].isupper(), f"s{s['number']} ends with a heading"
    assert "schedule" in by_ref
    assert "LAWS REPEALED OR AMENDED" in by_ref["schedule"]["text"]
    assert by_ref["ch4"]["title"] == "Powers to investigate, search, access or seize"
    assert by_ref["s1"]["text"].endswith("must be dealt with in terms of Chapter 10 of that Act.")
    assert by_ref["s60"]["text"].startswith("(1) This Act is called the Cybercrimes Act, 2020")
    assert by_ref["s16"]["parent_ref"] == "ch2-pII"
    for s in sections:
        assert "Assented" not in s["title"] and "English text" not in s["title"], s["title"]
        assert re.search(r"[.;:—”)]$", s["text"]), f"s{s['number']} ends without punctuation: {s['text'][-80:]!r}"
        nxt = by_ref.get(f"s{int(s['number']) + 1}")
        if nxt:
            assert not s["text"].endswith(nxt["title"]), f"s{s['number']} ends with the next heading"
    assert by_ref["s5"]["title"] == "Unlawful interference with data or computer program"
    assert by_ref["s4"]["text"].endswith("section 7(3).")
    assert by_ref["s50"]["text"].endswith("imprisonment.")
    not_in_force = {s["number"] for s in sections if s["status"] == "not_in_force"}
    assert not_in_force == {str(n) for n in (20, 21, 22, 23, 41, 42, 43, 44, 46, 47, 48, 49, 50, 51, 52, 54)}
    assert {r for r in ("ch5", "ch6", "ch2-pVI") if by_ref[r].get("status") == "not_in_force"} == {"ch5", "ch6", "ch2-pVI"}
    assert by_ref["s38"]["status"] == "in_force" and by_ref["s38"]["status_note"]
    # Each not-in-force section sits under the chapter or part the proclamation names.
    assert {by_ref[f"s{n}"]["parent_ref"] for n in (20, 23)} == {"ch2-pVI"}
    assert {by_ref[f"s{n}"]["parent_ref"] for n in range(46, 52)} == {"ch5"}
    assert by_ref["s52"]["parent_ref"] == "ch6" and by_ref["s54"]["parent_ref"] == "ch8"


_OUT = REQUIREMENTS_DIR / "za-cybercrimes.json"


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="za-cybercrimes.json not built yet")
def test_shipped_file_matches_source(real):
    assert json.loads(_OUT.read_text(encoding="utf-8")) == real
