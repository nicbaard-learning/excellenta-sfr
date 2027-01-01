"""EUR-Lex page → framework text file (app/importers/eurlex.py).

The parsing tests use a small sample. The GDPR tests read the page saved
from EUR-Lex (data/sources/gdpr/gdpr.html, not in git) and skip without it.
"""

from __future__ import annotations

import json

import pytest

from app.importers.eurlex import (
    ACTS, SOURCES_DIR, build_file, build_recitals, build_requirements, read_amendments, read_sources,
)
from app.importers.requirements import REQUIREMENTS_DIR, _validate

SAMPLE = """
<div id="docHtml">
 <p class="arrow">▼B</p>
 <div id="cpt_II">
  <p class="title-division-1"><span class="italics">CHAPTER II</span></p>
  <p class="title-division-2"><span class="boldface"><span class="italics">Principles</span></span></p>
  <div class="eli-subdivision" id="art_5">
   <p class="title-article-norm">Article 5</p>
   <div class="eli-title" id="art_5.tit_1"><p class="stitle-article-norm">Principles relating to processing</p></div>
   <div class="norm">
    <span class="no-parag">1.&nbsp;&nbsp;</span>
    <div class="norm inline-element">
     <p class="norm inline-element">Personal data shall be:</p>
     <div class="grid-container grid-list">
      <div class="list grid-list-column-1"><span>(a)&nbsp;</span></div>
      <div class="grid-list-column-2"><p class="norm">processed lawfully;</p></div>
     </div>
     <p class="modref"><a title="32016R0679R(02)">▼C1</a><a class="anchorarrow" id="C1-1"><i class="fa"></i></a></p>
     <div class="grid-container grid-list">
      <div class="list grid-list-column-1"><span>(b)&nbsp;</span></div>
      <div class="grid-list-column-2">
       <p class="norm">collected for:</p>
       <div class="grid-container grid-list">
        <div class="list grid-list-column-1"><span>(i)&nbsp;</span></div>
        <div class="grid-list-column-2"><p class="norm">a service&nbsp;(<a id="src.E0001">
          <span class="superscript">1</span>
        </a>);</p></div>
       </div>
      </div>
     </div>
    </div>
   </div>
   <div class="norm">
    <span class="no-parag">2.&nbsp;&nbsp;</span>
    <div class="norm inline-element">The controller shall be responsible.</div>
   </div>
  </div>
  <div id="cpt_II.sct_1">
   <p class="title-division-1">Section 1</p>
   <p class="title-division-2"><span class="boldface">Transparency</span></p>
   <div class="eli-subdivision" id="art_12">
    <p class="title-article-norm">Article 12</p>
    <div class="eli-title" id="art_12.tit_1"><p class="stitle-article-norm">Transparent information</p></div>
    <p class="norm"><span><a title="32016R0679R(02): REPLACED"><span class="boldface">►C1</span></a><a class="anchorarrow"><i></i></a></span>&nbsp;Corrected words.<span class="boldface">&nbsp;◄ </span> Original words.</p>
   </div>
  </div>
 </div>
</div>
<p class="footnote">(<a id="E0001">
  <span class="superscript">1</span>
 </a>)&nbsp;Directive (EU) 2015/1535 (OJ L 241, 17.9.2015, p.&nbsp;1).</p>
"""


def test_sample_structure():
    items = build_requirements(SAMPLE, ACTS["gdpr"])
    assert [(i["ref"], i["kind"], i.get("parent_ref")) for i in items] == [
        ("ch2", "chapter", None),
        ("art5", "article", "ch2"),
        ("ch2-s1", "part", "ch2"),
        ("art12", "article", "ch2-s1"),
    ]
    assert items[0]["number"] == "II" and items[0]["title"] == "Principles"
    assert items[2]["title"] == "Section 1: Transparency"
    assert items[1]["title"] == "Principles relating to processing"
    assert items[1]["source_url"].endswith("#art_5")


def test_sample_text_layout():
    art5 = build_requirements(SAMPLE, ACTS["gdpr"])[1]
    assert art5["text"] == (
        "1. Personal data shall be:\n"
        "    (a) processed lawfully;\n"
        "    (b) collected for:\n"
        "        (i) a service (1);\n"
        "2. The controller shall be responsible.\n"
        "\n"
        "(1) Directive (EU) 2015/1535 (OJ L 241, 17.9.2015, p. 1)."
    )
    assert "▼" not in art5["text"] and "C1" not in art5["text"]


def test_sample_inline_change_markers_dropped():
    art12 = build_requirements(SAMPLE, ACTS["gdpr"])[3]
    assert art12["text"] == "Corrected words. Original words."


def test_sample_file_is_valid():
    data = build_file(SAMPLE, ACTS["gdpr"])
    assert data["framework_code"] == "EU-GDPR"
    items = _validate(data, "sample")
    assert all(i["effective_from"] == "2018-05-25" for i in items)


# ── the saved GDPR page ───────────────────────────────────────────────

OJ_SAMPLE = """
<div id="pbl_1">
 <div class="eli-subdivision" id="rct_70"><table><tbody><tr>
  <td><p class="oj-normal">(70)</p></td>
  <td><p class="oj-normal">Plain recital&nbsp;<a id="ntc4-X-E0004">(<span class="oj-super oj-note-tag">4</span>)</a>.</p></td>
 </tr></tbody></table></div>
 <div class="eli-subdivision" id="rct_71"><table><tbody><tr>
  <td><p class="oj-normal">(71)</p></td>
  <td><p class="oj-normal">First paragraph.</p>
   <p class="oj-normal">for the interests and rights of the data subject and that prevents, inter alia, effects
   or sexual orientation, or that result in measures having such an effect. End.</p></td>
 </tr></tbody></table></div>
</div>
<p class="oj-note"><a id="ntr4-X-E0004">(<span class="oj-super">4</span>)</a>&nbsp;&nbsp;<a>OJ C 229, 31.7.2012, p. 90</a>.</p>
"""


def test_sample_recitals_with_correction_and_note():
    items = build_recitals(OJ_SAMPLE, ACTS["gdpr"])
    assert [(i["ref"], i["kind"], i.get("parent_ref")) for i in items] == [
        ("recitals", "part", None), ("rec70", "recital", "recitals"), ("rec71", "recital", "recitals"),
    ]
    assert items[1]["text"] == "Plain recital (4).\n\n(4) OJ C 229, 31.7.2012, p. 90."
    assert items[1]["status_note"] is None
    assert items[2]["text"] == (
        "First paragraph.\n"
        "for the interests and rights of the data subject, and prevent, inter alia, effects "
        "or sexual orientation, or processing that results in measures having such an effect. End."
    )
    assert "23.5.2018" in items[2]["status_note"]
    assert items[2]["source_url"].endswith("32016R0679#rct_71")


def test_recital_with_nested_table_uses_its_own_text_cell():
    html = """
    <div class="eli-subdivision" id="rct_5"><table><tbody><tr>
     <td><p class="oj-normal">(5)</p></td>
     <td><p class="oj-normal">Recital text.</p>
      <table><tbody><tr><td><p>inner A</p></td><td><p>inner B</p></td></tr></tbody></table></td>
    </tr></tbody></table></div>
    """
    act = {**ACTS["gdpr"], "recital_corrections": {}}
    rec = build_recitals(html, act)[1]
    assert rec["number"] == "5"
    assert rec["text"].startswith("Recital text.")


def test_recital_correction_must_match_exactly():
    with pytest.raises(ValueError, match="recital 71"):
        build_recitals(OJ_SAMPLE.replace("and that prevents", "and which prevents"), ACTS["gdpr"])


OJ_ARTICLES = """
<div class="eli-subdivision" id="enc_1">
 <div id="cpt_II">
  <p class="oj-ti-section-1"><span class="oj-italic">CHAPTER II</span></p>
  <div class="eli-title" id="cpt_II.tit_1"><p class="oj-ti-section-2"><span class="oj-bold"><span class="oj-italic">ICT risk management</span></span></p></div>
  <div id="cpt_II.sct_I">
   <p class="oj-ti-section-1"><span class="oj-expanded">Section I</span></p>
   <div class="eli-subdivision" id="art_5">
    <p class="oj-ti-art">Article&nbsp;5</p>
    <div class="eli-title" id="art_5.tit_1"><p class="oj-sti-art">Governance</p></div>
    <div id="005.001"><p class="oj-normal">1.&nbsp;&nbsp;&nbsp;Entities shall:</p>
     <table><colgroup><col><col></colgroup><tbody><tr>
      <td><p class="oj-normal">(a)</p></td>
      <td><p class="oj-normal">cover:</p>
       <table><tbody><tr><td><p class="oj-normal">(i)</p></td>
        <td><p class="oj-normal">risk&nbsp;<a id="ntc1-X-E0001">(<span class="oj-super oj-note-tag">1</span>)</a>;</p></td></tr></tbody></table>
      </td></tr></tbody></table>
     <table><tbody><tr><td><p class="oj-normal">(b)</p></td><td><p class="oj-normal">report.</p></td></tr></tbody></table>
    </div>
    <div id="005.002"><p class="oj-normal">2.&nbsp;&nbsp;&nbsp;Second.</p></div>
   </div>
  </div>
 </div>
</div>
<p class="oj-note"><a id="ntr1-X-E0001">(<span class="oj-super">1</span>)</a>&nbsp;&nbsp;<a>OJ L 1, 1.1.2020, p. 1</a>.</p>
"""


def test_oj_articles_layout_sections_and_notes():
    items = build_requirements(OJ_ARTICLES, ACTS["dora"])
    assert [(i["ref"], i["kind"], i.get("parent_ref")) for i in items] == [
        ("ch2", "chapter", None), ("ch2-s1", "part", "ch2"), ("art5", "article", "ch2-s1"),
    ]
    assert items[0]["title"] == "ICT risk management"
    assert items[1]["title"] == "Section 1"
    assert items[2]["title"] == "Governance"
    assert items[2]["text"] == (
        "1. Entities shall:\n"
        "    (a) cover:\n"
        "        (i) risk (1);\n"
        "    (b) report.\n"
        "2. Second.\n"
        "\n"
        "(1) OJ L 1, 1.1.2020, p. 1."
    )


DORA_PAGE = SOURCES_DIR / ACTS["dora"]["html"]


@pytest.fixture(scope="module")
def dora():
    if not DORA_PAGE.exists():
        pytest.skip(f"not saved: {DORA_PAGE}")
    html, recitals = read_sources(ACTS["dora"])
    return build_file(html, ACTS["dora"], recitals)


def test_dora_has_every_recital_chapter_and_article(dora):
    reqs = dora["requirements"]
    assert [r["number"] for r in reqs if r["kind"] == "recital"] == [str(n) for n in range(1, 107)]
    assert [r["number"] for r in reqs if r["kind"] == "chapter"] == [
        "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"
    ]
    articles = [r for r in reqs if r["kind"] == "article"]
    assert [a["number"] for a in articles] == [str(n) for n in range(1, 65)]
    assert all(a["title"] and a["text"] for a in articles)
    _validate(dora, "dora")


def test_dora_text_is_clean(dora):
    by_ref = {r["ref"]: r for r in dora["requirements"]}
    assert by_ref["art1"]["text"].startswith("1. In order to achieve a high common level of digital operational")
    assert "    (a) requirements applicable to financial entities in relation to:" in by_ref["art1"]["text"]
    assert "        (i) information and communication technology (ICT) risk management;" in by_ref["art1"]["text"]
    assert not by_ref["art1"]["text"].startswith("Article")
    assert by_ref["art64"]["text"].endswith("It shall apply from 17 January 2025.")
    assert "Section 1: " in by_ref["ch5-s1"]["title"] and "ICT third-party risk" in by_ref["ch5-s1"]["title"]
    assert by_ref["art28"]["parent_ref"] == "ch5-s1"
    for r in dora["requirements"]:
        for marker in ("\xa0", "  )", "( ", "Article\xa0"):
            assert marker not in (r.get("text") or "") + (r.get("title") or ""), (r["ref"], marker)
        # no list label left on a line of its own
        for line in (r.get("text") or "").split("\n"):
            assert not (line.strip().startswith("(") and line.strip().endswith(")") and len(line.strip()) < 7
                        and r["kind"] == "article" and not line.strip()[1:-1].isdigit()), (r["ref"], line)


def test_shipped_dora_file_matches_source(dora):
    path = REQUIREMENTS_DIR / ACTS["dora"]["out"]
    if not path.exists():
        pytest.skip("data/requirements/dora.json not built yet (python -m app.importers.eurlex dora)")
    assert json.loads(path.read_text(encoding="utf-8")) == dora


GDPR_PAGES = [SOURCES_DIR / ACTS["gdpr"]["html"], SOURCES_DIR / ACTS["gdpr"]["recitals_html"]]


@pytest.fixture(scope="module")
def gdpr():
    missing = [str(p) for p in GDPR_PAGES if not p.exists()]
    if missing:
        pytest.skip(f"not saved: {missing}")
    html, recitals = read_sources(ACTS["gdpr"])
    return build_file(html, ACTS["gdpr"], recitals)


def test_gdpr_has_every_recital(gdpr):
    recitals = [r for r in gdpr["requirements"] if r["kind"] == "recital"]
    assert [r["number"] for r in recitals] == [str(n) for n in range(1, 174)]
    assert gdpr["requirements"][0]["ref"] == "recitals"
    by_ref = {r["ref"]: r for r in recitals}
    assert by_ref["rec1"]["text"].startswith("The protection of natural persons in relation to the processing")
    assert "data subject, and prevent, inter alia," in by_ref["rec71"]["text"]
    assert "or processing that results in measures having such an effect." in by_ref["rec71"]["text"]
    assert by_ref["rec71"]["status_note"]
    assert sum(1 for r in recitals if r["status_note"]) == 1


def test_gdpr_has_every_chapter_section_and_article(gdpr):
    reqs = gdpr["requirements"]
    articles = [r for r in reqs if r["kind"] == "article"]
    assert [a["number"] for a in articles] == [str(n) for n in range(1, 100)]
    assert [r["number"] for r in reqs if r["kind"] == "chapter"] == [
        "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"
    ]
    assert sum(r["kind"] == "part" for r in reqs) == 16  # 15 sections + the Recitals heading
    assert all(a["title"] and a["text"] for a in articles)
    _validate(gdpr, "gdpr")


def test_gdpr_text_is_clean(gdpr):
    by_ref = {r["ref"]: r for r in gdpr["requirements"]}
    assert by_ref["art1"]["text"].startswith("1. This Regulation lays down rules relating to the protection")
    assert by_ref["art32"]["title"] == "Security of processing"
    assert by_ref["art99"]["text"].endswith("2. It shall apply from 25 May 2018.")
    # Art 37(1)(c) sits after a ▼C1 marker: the point stays, the marker goes.
    assert "    (c) the core activities of the controller" in by_ref["art37"]["text"]
    # Art 4(25) cites footnote 1, which is added under the article.
    assert "(1) Directive (EU) 2015/1535" in by_ref["art4"]["text"]
    for r in gdpr["requirements"]:
        for marker in ("▼", "►", "◄", "  )", "( "):
            assert marker not in (r.get("text") or "") + (r.get("title") or ""), (r["ref"], marker)


def test_gdpr_article_32_layout(gdpr):
    text = next(r for r in gdpr["requirements"] if r["ref"] == "art32")["text"]
    lines = text.split("\n")
    assert lines[0].startswith("1. Taking into account the state of the art")
    assert [l.strip()[:3] for l in lines[1:5]] == ["(a)", "(b)", "(c)", "(d)"]
    assert all(l.startswith("    (") for l in lines[1:5])
    assert [l[:2] for l in lines[5:]] == ["2.", "3.", "4."]


def test_every_scf_gdpr_ref_names_an_article(gdpr):
    from app.database import SessionLocal
    from app.models.framework import Framework
    from app.models.mapping import ControlMapping
    from app.services.framework_service import provision_number

    session = SessionLocal()
    try:
        fw = session.query(Framework).filter(Framework.code == "EU-GDPR").first()
        if fw is None:
            pytest.skip("EU-GDPR not in the database")
        refs = {r for (r,) in session.query(ControlMapping.mapped_control_id).filter(
            ControlMapping.framework_id == fw.id)}
    finally:
        session.close()
    assert refs, "no SCF mappings for EU-GDPR"
    articles = {r["number"] for r in gdpr["requirements"] if r["kind"] == "article"}
    unmatched = sorted(r for r in refs if provision_number(r) not in articles)
    assert not unmatched, f"SCF refs that don't point at a GDPR article: {unmatched[:20]}"


def test_shipped_gdpr_file_matches_source(gdpr):
    path = REQUIREMENTS_DIR / ACTS["gdpr"]["out"]
    if not path.exists():
        pytest.skip("data/requirements/gdpr.json not built yet (python -m app.importers.eurlex gdpr)")
    # Fails until the file is rebuilt after a parser or source change: re-run the command above.
    assert json.loads(path.read_text(encoding="utf-8")) == gdpr


NIS2_PAGE = SOURCES_DIR / ACTS["nis2"]["html"]


@pytest.fixture(scope="module")
def nis2():
    if not NIS2_PAGE.exists():
        pytest.skip(f"not saved: {NIS2_PAGE}")
    html, recitals = read_sources(ACTS["nis2"])
    return build_file(html, ACTS["nis2"], recitals)


def test_nis2_has_every_recital_chapter_and_article(nis2):
    reqs = nis2["requirements"]
    assert [r["number"] for r in reqs if r["kind"] == "recital"] == [str(n) for n in range(1, 145)]
    assert [r["number"] for r in reqs if r["kind"] == "chapter"] == [
        "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"
    ]
    articles = [r for r in reqs if r["kind"] == "article"]
    assert [a["number"] for a in articles] == [str(n) for n in range(1, 47)]
    assert all(a["title"] and a["text"] for a in articles)
    _validate(nis2, "nis2")


def test_nis2_text_is_clean(nis2):
    by_ref = {r["ref"]: r for r in nis2["requirements"]}
    assert by_ref["art21"]["title"] == "Cybersecurity risk-management measures"
    assert "(a) policies on risk analysis and information system security;" in by_ref["art21"]["text"]
    for r in nis2["requirements"]:
        for marker in ("\xa0", "  )", "( ", "Article\xa0"):
            assert marker not in (r.get("text") or "") + (r.get("title") or ""), (r["ref"], marker)


def test_shipped_nis2_file_matches_source(nis2):
    path = REQUIREMENTS_DIR / ACTS["nis2"]["out"]
    if not path.exists():
        pytest.skip("data/requirements/nis2.json not built yet (python -m app.importers.eurlex nis2)")
    assert json.loads(path.read_text(encoding="utf-8")) == nis2


CRA_PAGE = SOURCES_DIR / ACTS["cra"]["html"]


@pytest.fixture(scope="module")
def cra():
    if not CRA_PAGE.exists():
        pytest.skip(f"not saved: {CRA_PAGE}")
    html, recitals = read_sources(ACTS["cra"])
    return build_file(html, ACTS["cra"], recitals)


def test_cra_has_every_recital_chapter_article_and_annex(cra):
    reqs = cra["requirements"]
    assert [r["number"] for r in reqs if r["kind"] == "recital"] == [str(n) for n in range(1, 131)]
    assert [r["number"] for r in reqs if r["kind"] == "chapter"] == ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
    articles = [r for r in reqs if r["kind"] == "article"]
    assert [a["number"] for a in articles] == [str(n) for n in range(1, 72)]
    assert all(a["title"] and a["text"] for a in articles)
    # Annexes I-VIII: I, III and VIII are split by Part/Class, the others are one provision each.
    annex_refs = [r["ref"] for r in reqs if r["ref"].startswith("annex")]
    assert annex_refs == [
        "annex1", "annex1-p1", "annex1-p2",
        "annex2",
        "annex3", "annex3-p1", "annex3-p2",
        "annex4", "annex5", "annex6", "annex7",
        "annex8", "annex8-p1", "annex8-p2", "annex8-p3", "annex8-p4",
    ]
    assert all(r["text"].strip() for r in reqs if r["kind"] == "schedule")
    _validate(cra, "cra")


def test_cra_annex_text_layout(cra):
    by_ref = {r["ref"]: r for r in cra["requirements"]}
    p1 = by_ref["annex1-p1"]["text"]
    assert "(1) Products with digital elements shall be designed, developed and produced" in p1
    assert "    (a) be made available on the market without known exploitable vulnerabilities;" in p1
    # Peer points all start at the same column (first one used to sit at column 0, the rest indented).
    assert "\n(2) On the basis of the cybersecurity risk assessment" in p1
    assert "\n    (2) " not in p1 and "\n    (3) " not in p1
    assert "\n2. " in by_ref["annex3-p1"]["text"] and "\n    2. " not in by_ref["annex3-p1"]["text"]
    assert by_ref["annex1-p2"]["title"].startswith("Annex I, Part II")
    a4 = by_ref["annex4"]
    assert a4["title"] == "CRITICAL PRODUCTS WITH DIGITAL ELEMENTS"
    assert "1. Hardware Devices with Security Boxes" in a4["text"]
    assert "3. Smartcards or similar devices, including secure elements" in a4["text"]
    assert "Directive (EU) 2019/944" in a4["text"].split("\n\n")[-1]  # footnote kept under the annex
    assert "1. Name and type and any additional information" in by_ref["annex5"]["text"]


def test_cra_text_is_clean(cra):
    by_ref = {r["ref"]: r for r in cra["requirements"]}
    assert by_ref["art71"]["title"] == "Entry into force and application"
    assert "This Regulation shall apply from 11 December 2027." in by_ref["art71"]["text"]
    assert cra["attribution"].startswith(
        "Source: Regulation (EU) 2024/2847, OJ L, 20.11.2024, eur-lex.europa.eu. © European Union, 1998-2026."
    )
    for r in cra["requirements"]:
        for marker in ("\xa0", "  )", "( ", "Article\xa0"):
            assert marker not in (r.get("text") or "") + (r.get("title") or ""), (r["ref"], marker)


def test_shipped_cra_file_matches_source(cra):
    path = REQUIREMENTS_DIR / ACTS["cra"]["out"]
    if not path.exists():
        pytest.skip("data/requirements/cra.json not built yet (python -m app.importers.eurlex cra)")
    assert json.loads(path.read_text(encoding="utf-8")) == cra


AI_PAGE = SOURCES_DIR / ACTS["ai-act"]["html"]
ROMANS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII"]


@pytest.fixture(scope="module")
def ai_act():
    if not AI_PAGE.exists():
        pytest.skip(f"not saved: {AI_PAGE}")
    html, recitals = read_sources(ACTS["ai-act"])
    return build_file(html, ACTS["ai-act"], recitals, read_amendments(ACTS["ai-act"]))


def test_ai_act_has_every_recital_chapter_article_and_annex(ai_act):
    reqs = ai_act["requirements"]
    assert [r["number"] for r in reqs if r["kind"] == "recital"] == [str(n) for n in range(1, 181)]
    assert [r["number"] for r in reqs if r["kind"] == "chapter"] == ROMANS
    articles = [r for r in reqs if r["kind"] == "article"]
    assert [a["number"] for a in articles] == [str(n) for n in range(1, 114)]
    assert all(a["title"] and a["text"] for a in articles)
    # Every annex I-XIII is present, either as one provision or as a heading with Parts under it.
    for n in range(1, 14):
        assert any(r["ref"] == f"annex{n}" for r in reqs), f"annex{n}"
    empty = [r["ref"] for r in reqs if r["kind"] == "schedule" and not r["text"].strip()]
    assert not empty, empty
    _validate(ai_act, "ai-act")


def test_ai_act_amendments_record(ai_act):
    reqs = ai_act["requirements"]
    am = ACTS["ai-act"]["amending"]["ref"]
    head = next(r for r in reqs if r["ref"] == am)
    assert head["kind"] == "part" and "2026/1744" in head["title"]
    points = [r for r in reqs if r.get("parent_ref") == am]
    # Article 1 has points (1)-(43); plus the entry-into-force article.
    assert [r["number"] for r in points[:-1]] == [f"({n})" for n in range(1, 44)]
    assert points[-1]["ref"] == f"{am}-art4" and "third day" in points[-1]["text"]
    assert all(r["text"].strip() and r["title"] for r in points)
    joined = " ".join(r["text"] for r in points)
    assert "Article 4a" in joined and "ANNEX XIV" in joined.upper()
    # The original provisions come first; the record is last.
    assert reqs.index(head) > max(i for i, r in enumerate(reqs) if r["ref"] == "art113")
    assert ai_act["defaults"]["Amending Regulation (EU) 2026/1744"]["effective_from"] == "2026-07-27"


def test_ai_act_fields_fit_the_database_columns(ai_act):
    from app.models.requirement import FrameworkRequirement

    limits = {
        c.name: c.type.length for c in FrameworkRequirement.__table__.columns
        if getattr(c.type, "length", None)
    }
    for r in [{**ai_act["defaults"].get(i["instrument"], {}), **i} for i in ai_act["requirements"]]:
        for key, value in r.items():
            if key in limits and isinstance(value, str):
                assert len(value) <= limits[key], (r["ref"], key, len(value), limits[key])


def test_ai_act_amended_provisions_are_flagged(ai_act):
    by_ref = {r["ref"]: r for r in ai_act["requirements"]}
    flagged = {r["ref"] for r in ai_act["requirements"] if r.get("status") == "pending_amendment"}
    # Articles the points name; inserted articles (4a, 60a, 75a-d, Annex XIV) have nothing to flag.
    assert {"art1", "art2", "art3", "art4", "art5", "art6", "art113", "art111", "art99"} <= flagged
    assert "art7" not in flagged and "art4a" not in by_ref
    assert by_ref["art2"]["status_note"].startswith(
        "Amended by Regulation (EU) 2026/1744, Article 1, points (2), (3) (in force 27 July 2026)."
    )
    # Annex I: all Parts; Annex VIII: Section B only.
    assert {"annex1-p1", "annex1-p2", "annex8-p2"} <= flagged
    assert "annex8-p1" not in flagged and "annex8-p3" not in flagged
    assert "annex3-p1" not in flagged
    # Only original provisions are flagged, and their wording is unchanged.
    assert all(not r["ref"].startswith("amendments-") for r in ai_act["requirements"] if r["ref"] in flagged)


def test_ai_act_text_is_clean(ai_act):
    by_ref = {r["ref"]: r for r in ai_act["requirements"]}
    assert by_ref["art113"]["title"] == "Entry into force and application"
    assert "shall apply from 2 August 2026" in by_ref["art113"]["text"]
    assert by_ref["annex11-p1"]["title"].startswith(
        "Annex XI, Section 1 — Information to be provided by all providers"
    )
    assert "2026/1744" in ai_act["attribution"]
    for r in ai_act["requirements"]:
        for marker in ("\xa0", "  )", "( ", "Article\xa0"):
            assert marker not in (r.get("text") or "") + (r.get("title") or ""), (r["ref"], marker)


def test_shipped_ai_act_file_matches_source(ai_act):
    path = REQUIREMENTS_DIR / ACTS["ai-act"]["out"]
    if not path.exists():
        pytest.skip("data/requirements/ai-act.json not built yet (python -m app.importers.eurlex ai-act)")
    assert json.loads(path.read_text(encoding="utf-8")) == ai_act
