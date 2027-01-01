"""Turn an EUR-Lex HTML page into a framework text file (data/requirements/*.json).

EUR-Lex publishes EU regulations as HTML with stable element ids: ``cpt_III``
for a chapter, ``cpt_III.sct_2`` for a section inside it, ``art_13`` for an
article. This module reads a page saved from EUR-Lex (kept locally under
``data/sources/<name>/``, not in git) and writes the JSON file the
requirements importer loads. The wording is copied as is; only the layout
changes (one plain-text block per article, list points on their own lines,
footnotes added under the article that cites them, EUR-Lex's ▼B/▼C1 change
markers left out).

Consolidated texts have no recitals, so an act can name a second saved page,
the Official Journal text, to take them from. Corrigenda to the recitals are
listed per act and applied with an exact match.

Usage (from the repository root):
    python -m app.importers.eurlex gdpr
then load it:
    python -m app.importers.requirements --file data/requirements/gdpr.json
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from app.importers.requirements import REQUIREMENTS_DIR

SOURCES_DIR = REQUIREMENTS_DIR.parent / "sources"

INDENT = "    "

# Frameworks built from EUR-Lex. "html" is relative to data/sources/.
ACTS: dict[str, dict] = {
    "gdpr": {
        "html": "gdpr/gdpr.html",
        "out": "gdpr.json",
        "framework_code": "EU-GDPR",
        "instrument": "Regulation",
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02016R0679-20160504",
        "version_label": "Consolidated text 02016R0679-20160504 (EN 000.002, incl. corrigendum OJ L 127, 23.5.2018)",
        # Art 99(2): applies from 25 May 2018.
        "effective_from": "2018-05-25",
        # The consolidated text has no recitals; they come from the Official Journal text.
        "recitals_html": "gdpr/gdpr-oj.html",
        "recitals_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679",
        "recitals_version_label": "Official Journal text, OJ L 119, 4.5.2016, p. 1",
        # Corrigenda to the recitals (the consolidated text already has the article corrections).
        # Recital number -> [(published wording, corrected wording), ...]
        "recital_corrections": {
            "71": {
                "note": "Corrected by corrigendum OJ L 127, 23.5.2018, p. 2.",
                "replace": [
                    ("for the interests and rights of the data subject and that prevents, inter alia,",
                     "for the interests and rights of the data subject, and prevent, inter alia,"),
                    ("or sexual orientation, or that result in measures having such an effect.",
                     "or sexual orientation, or processing that results in measures having such an effect."),
                ],
            },
        },
        "licence_name": "CC BY 4.0 (EUR-Lex reuse under Commission Decision 2011/833/EU)",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": (
            "© European Union, https://eur-lex.europa.eu, 1998–2026. Regulation (EU) 2016/679: "
            "articles from the consolidated version 02016R0679-20160504 (EN); recitals from the "
            "Official Journal text (OJ L 119, 4.5.2016), with the corrigendum of OJ L 127, 23.5.2018 "
            "applied to recital 71. Reused under Commission Decision 2011/833/EU and CC BY 4.0 "
            "(https://creativecommons.org/licenses/by/4.0/). Split into recitals, chapters and "
            "articles for display; wording otherwise unchanged. Only the Official Journal text is "
            "authentic."
        ),
    },
    # DORA has no consolidated text on EUR-Lex: articles and recitals both come from the OJ page.
    "dora": {
        "html": "dora/dora-oj.html",
        "out": "dora.json",
        "framework_code": "EU-DORA",
        "instrument": "Regulation",
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022R2554",
        "version_label": "Official Journal text, OJ L 333, 27.12.2022, p. 1 (CELEX 32022R2554)",
        # Art 64: applies from 17 January 2025.
        "effective_from": "2025-01-17",
        "recitals_html": "dora/dora-oj.html",
        "recitals_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022R2554",
        "recitals_version_label": "Official Journal text, OJ L 333, 27.12.2022, p. 1 (CELEX 32022R2554)",
        "recital_corrections": {},
        "licence_name": "Commission Decision 2011/833/EU (reuse of Commission documents)",
        "licence_url": "https://eur-lex.europa.eu/eli/dec/2011/833/oj",
        "attribution": (
            "© European Union, https://eur-lex.europa.eu, 1998–2026. Regulation (EU) 2022/2554 of the "
            "European Parliament and of the Council of 14 December 2022 on digital operational resilience "
            "for the financial sector (OJ L 333, 27.12.2022, p. 1), "
            "https://eur-lex.europa.eu/eli/reg/2022/2554/oj. Reused under Commission Decision 2011/833/EU. "
            "Split into recitals, chapters and articles for display; wording unchanged. Only the "
            "Official Journal text is authentic."
        ),
    },
    # NIS2 (a directive) has no consolidated text on EUR-Lex either: articles and recitals both come
    # from the OJ page (saved from the Publications Office copy). Annexes I-III are not loaded yet.
    "nis2": {
        "html": "nis2/DOC_1.html",
        "out": "nis2.json",
        "framework_code": "EU-NIS2",
        "instrument": "Directive",
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022L2555",
        "version_label": "Official Journal text, OJ L 333, 27.12.2022, p. 80 (CELEX 32022L2555)",
        # Art 41: Member States apply the transposed measures from 18 October 2024.
        "effective_from": "2024-10-18",
        "recitals_html": "nis2/DOC_1.html",
        "recitals_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022L2555",
        "recitals_version_label": "Official Journal text, OJ L 333, 27.12.2022, p. 80 (CELEX 32022L2555)",
        "recital_corrections": {},
        "licence_name": "Commission Decision 2011/833/EU (reuse of Commission documents)",
        "licence_url": "https://eur-lex.europa.eu/eli/dec/2011/833/oj",
        "attribution": (
            "© European Union, https://eur-lex.europa.eu, 1998–2026. Directive (EU) 2022/2555 of the "
            "European Parliament and of the Council of 14 December 2022 on measures for a high common "
            "level of cybersecurity across the Union (NIS 2 Directive) (OJ L 333, 27.12.2022, p. 80), "
            "https://eur-lex.europa.eu/eli/dir/2022/2555/oj. Reused under Commission Decision "
            "2011/833/EU. Split into recitals, chapters and articles for display; Annexes I to III are "
            "not included; wording unchanged. Only the Official Journal text is authentic."
        ),
    },
    # The Cyber Resilience Act: OJ text from the Publications Office copy; recitals, articles and
    # Annexes I-VIII all come from the one page.
    "cra": {
        "html": "cra/DOC_1.html",
        "out": "cra.json",
        "framework_code": "EU-CRA",
        "annexes": True,  # load Annexes I-VIII (off for the other acts)
        "instrument": "Regulation",
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202402847",
        "version_label": "Official Journal text, OJ L, 20.11.2024 (CELEX 32024R2847)",
        # Art 71(2): applies from 11 December 2027 (Art 14 from 11 September 2026, Chapter IV from 11 June 2026).
        "effective_from": "2027-12-11",
        "recitals_html": "cra/DOC_1.html",
        "recitals_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202402847",
        "recitals_version_label": "Official Journal text, OJ L, 20.11.2024 (CELEX 32024R2847)",
        "recital_corrections": {},
        "licence_name": "Commission Decision 2011/833/EU (reuse of Commission documents)",
        "licence_url": "https://eur-lex.europa.eu/eli/dec/2011/833/oj",
        "attribution": (
            "Source: Regulation (EU) 2024/2847, OJ L, 20.11.2024, eur-lex.europa.eu. "
            "© European Union, 1998-2026. Reused under Commission Decision 2011/833/EU. "
            "Split into recitals, chapters, articles and annexes for display; wording unchanged. "
            "Only the Official Journal text is authentic."
        ),
    },
    # The AI Act: original OJ text from the Publications Office copy (recitals, articles and
    # Annexes I-XIII on one page). Amended by Regulation (EU) 2026/1744; that is not applied here.
    "ai-act": {
        "html": "ai-act/DOC_1.html",
        "out": "ai-act.json",
        "framework_code": "EU-AI-Act",
        "annexes": True,
        "instrument": "Regulation",
        "source_url": "https://eur-lex.europa.eu/eli/reg/2024/1689/oj",
        "version_label": "Official Journal text, OJ L, 12.7.2024 (CELEX 32024R1689)",  # column is 100 chars
        # Art 113: applies from 2 August 2026 (Chapters I-II from 2 February 2025, some others later).
        "effective_from": "2026-08-02",
        "recitals_html": "ai-act/DOC_1.html",
        "recitals_url": "https://eur-lex.europa.eu/eli/reg/2024/1689/oj",
        "recitals_version_label": "Official Journal text, OJ L, 12.7.2024 (CELEX 32024R1689)",
        "recital_corrections": {},
        "licence_name": "Commission Decision 2011/833/EU (reuse of Commission documents)",
        "licence_url": "https://eur-lex.europa.eu/eli/dec/2011/833/oj",
        "amending": {
            "html": "ai-act-omnibus/DOC_1.html",
            "ref": "amendments-2026-1744",
            "instrument": "Amending Regulation (EU) 2026/1744",
            "source_url": "https://eur-lex.europa.eu/eli/reg/2026/1744/oj",
            "version_label": "Official Journal text, OJ L, 24.7.2026 (CELEX 32026R1744)",
            # Art 4: in force on the third day after publication (24.7.2026).
            "effective_from": "2026-07-27",
            "title": (
                "Amendments made to this Regulation by Regulation (EU) 2026/1744 (Digital Omnibus on AI), "
                "in force 27 July 2026. The articles, annexes and recitals above are the original text "
                "and are not changed here."
            ),
        },
        "attribution": (
            "Source: Regulation (EU) 2024/1689, OJ L, 12.7.2024, eur-lex.europa.eu. "
            "© European Union, 1998-2026. Reused under Commission Decision 2011/833/EU. "
            "The recitals, chapters, articles and annexes are the original Official Journal text; they do "
            "not include the amendments made by Regulation (EU) 2026/1744 (OJ L, 24.7.2026), whose "
            "Article 1 points (1) to (43) and Article 4 are reproduced in the last section. "
            "Split into recitals, chapters, sections, articles and annexes for display; wording "
            "unchanged. Only the Official Journal text is authentic."
        ),
    },
}

_VOID ={"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_BLOCK = {"p", "div", "table", "tbody", "tr", "td", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
_SKIP_TAGS = {"script", "style", "template", "i"}
# EUR-Lex furniture that isn't part of the legal text.
_SKIP_CLASSES = {"modref", "arrow", "anchorarrow", "eli-title", "title-article-norm", "oj-ti-art"}
# Inline change markers: ►B, ►C1, ►M2, ◄
_CHANGE_MARKER = re.compile(r"[►▼◄](?:\s*[A-Z]\d*)?")


@dataclass
class Node:
    tag: str
    attrs: dict[str, str]
    children: list = field(default_factory=list)

    @property
    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def iter(self):
        yield self
        for ch in self.children:
            if isinstance(ch, Node):
                yield from ch.iter()

    def child_with_class(self, cls: str) -> Node | None:
        return next((c for c in self.children if isinstance(c, Node) and cls in c.classes), None)


class _TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: v or "" for k, v in attrs})
        self.stack[-1].children.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, {k: v or "" for k, v in attrs}))

    def handle_endtag(self, tag):
        # Close the nearest open element with this tag; ignore strays.
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse_html(html: str) -> Node:
    builder = _TreeBuilder()
    builder.feed(html)
    builder.close()
    return builder.root


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def _skipped(node: Node) -> bool:
    return node.tag in _SKIP_TAGS or bool(node.classes & _SKIP_CLASSES)


def inline_text(node: Node) -> str:
    """Text of a node with whitespace kept (cleaned by the caller)."""
    parts = []
    for ch in node.children:
        if isinstance(ch, str):
            parts.append(ch)
        elif not _skipped(ch):
            parts.append(_inline_child(ch))
    return "".join(parts)


def _inline_child(node: Node) -> str:
    if node.tag == "a" and re.fullmatch(r"(src\.)?E\d+", node.attrs.get("id", "")):
        return _clean(inline_text(node))  # footnote number: "(1)", not "( 1 )"
    text = inline_text(node)
    if _CHANGE_MARKER.fullmatch(_clean(text)):
        return " "  # EUR-Lex's ►C1 … ◄ around corrected wording
    return text


def _attach(label: str, lines: list[str], indent: str) -> list[str]:
    if not lines:
        return [indent + label]
    return [f"{indent}{label} {lines[0].lstrip()}", *lines[1:]]


def _render_table(table: Node, indent: str) -> list[str]:
    """An Official Journal list: each row is "(a)" | text, joined into "(a) text"."""
    lines: list[str] = []
    rows = []
    for ch in table.children:
        if isinstance(ch, Node) and ch.tag == "tr":
            rows.append(ch)
        elif isinstance(ch, Node) and ch.tag in ("tbody", "thead"):
            rows.extend(c for c in ch.children if isinstance(c, Node) and c.tag == "tr")
    for tr in rows:
        cells = [c for c in tr.children if isinstance(c, Node) and c.tag == "td"]
        if len(cells) == 2:
            label = _clean(inline_text(cells[0]))
            body = render(cells[1], indent + INDENT, tables="cell")
            lines.extend(_attach(label, body, indent) if label else body)
        else:
            for cell in cells:
                lines.extend(render(cell, indent, tables="cell"))
    return lines


def render(node: Node, indent: str = "", tables: bool | str = False) -> list[str]:
    """Plain-text lines for a block of EUR-Lex legal text.

    tables=True reads two-column tables as list points (Official Journal layout).
    """
    lines: list[str] = []
    buf: list[str] = []
    label: str | None = None

    def flush():
        text = _clean("".join(buf))
        buf.clear()
        if text:
            lines.append(indent + text)

    table_indent: str | None = None  # indent chosen for a run of consecutive tables (peer points)

    for ch in node.children:
        if isinstance(ch, str):
            buf.append(ch)
            continue
        if _skipped(ch):
            continue
        if not (tables and ch.tag == "table" and "grid-container" not in ch.classes):
            table_indent = None
        if "grid-container" in ch.classes:
            # A list point: "(a)" in column 1, its text (maybe with sub-points) in column 2.
            flush()
            col1, col2 = ch.child_with_class("grid-list-column-1"), ch.child_with_class("grid-list-column-2")
            point = _clean(inline_text(col1)) if col1 else ""
            body = render(col2, indent + INDENT) if col2 else []
            lines.extend(_attach(point, body, indent) if point else body)
        elif "oj-enumeration-spacing" in ch.classes:
            # An annex point: "1." and its text in two inline paragraphs.
            flush()
            ps = [c for c in ch.children if isinstance(c, Node) and c.tag == "p"]
            if len(ps) != 2:
                raise ValueError("unexpected annex point layout")
            lines.append(indent + _clean(inline_text(ps[0])) + " " + _clean(inline_text(ps[1])))
        elif ch.tag == "span" and "no-parag" in ch.classes:
            # Paragraph number ("1.") followed by the paragraph's block.
            flush()
            label = _clean(inline_text(ch))
        elif tables and ch.tag == "table":
            flush()
            # OJ lists sit beside their lead-in line, not inside it: indent them under it.
            # (Inside a list point, tables="cell": its text is already indented.)
            # Every table in a run of peers (annex points) takes the first one's indent.
            if table_indent is None:
                table_indent = indent + INDENT if lines and tables is True else indent
            lines.extend(_render_table(ch, table_indent))
        elif ch.tag in _BLOCK:
            flush()
            if label:
                lines.extend(_attach(label, render(ch, indent + INDENT, tables), indent))
                label = None
            else:
                lines.extend(render(ch, indent, tables))
        else:
            buf.append(_inline_child(ch))
    flush()
    if label:
        lines.append(indent + label)
    return lines


def _roman_to_int(roman: str) -> int:
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    total = 0
    for i, c in enumerate(roman):
        v = values[c]
        total += -v if i + 1 < len(roman) and values[roman[i + 1]] > v else v
    return total


def _heading(div: Node, cls: str) -> str:
    p = div.child_with_class(cls)
    return _clean(inline_text(p)) if p else ""


def _division_title(div: Node, cls: str) -> str:
    """Title of a chapter or section: EUR-Lex consolidated class, else the OJ "<id>.tit_1" block."""
    title = _heading(div, cls)
    if title:
        return title
    tit = next((c for c in div.children if isinstance(c, Node) and c.attrs.get("id", "").endswith(".tit_1")), None)
    return _clean(inline_text(tit)) if tit else ""


def _footnotes(root: Node) -> dict[str, str]:
    """Footnote id ("E0001") -> "(1) text"."""
    notes = {}
    for p in root.iter():
        if p.tag == "p" and "footnote" in p.classes:
            a = next((c for c in p.children if isinstance(c, Node) and c.tag == "a"), None)
            if a is not None and a.attrs.get("id"):
                notes[a.attrs["id"]] = _clean(inline_text(p))
    return notes


def build_requirements(html: str, act: dict) -> list[dict]:
    """Chapters, sections and articles in document order, as importer items."""
    root = parse_html(html)
    notes = _footnotes(root)
    oj_notes = _oj_notes(root)
    instrument = act["instrument"]
    items: list[dict] = []

    def walk(node: Node, parent_ref: str | None):
        for ch in node.children:
            if not isinstance(ch, Node):
                continue
            el_id = ch.attrs.get("id", "")
            m_cpt = re.fullmatch(r"cpt_([IVXLC]+)", el_id)
            m_sct = re.fullmatch(r"cpt_([IVXLC]+)\.sct_(\d+|[IVXLC]+)", el_id)
            m_art = re.fullmatch(r"art_(\d+)", el_id)
            m_anx = re.fullmatch(r"anx_([IVXLC]+)", el_id)
            if m_cpt:
                ref = f"ch{_roman_to_int(m_cpt.group(1))}"
                items.append({
                    "ref": ref, "instrument": instrument, "kind": "chapter",
                    "number": m_cpt.group(1), "title": _division_title(ch, "title-division-2"),
                })
                walk(ch, ref)
            elif m_sct:
                sct = m_sct.group(2)
                sct_no = str(_roman_to_int(sct)) if sct.isalpha() else sct  # OJ numbers sections "I", "II"
                ref = f"ch{_roman_to_int(m_sct.group(1))}-s{sct_no}"
                title = _division_title(ch, "title-division-2")
                items.append({
                    "ref": ref, "instrument": instrument, "kind": "part", "number": None,
                    "title": f"Section {sct_no}: {title}" if title else f"Section {sct_no}",
                    "parent_ref": parent_ref,
                })
                walk(ch, ref)
            elif m_anx and act.get("annexes"):
                items.extend(_annex_items(ch, m_anx.group(1), act, oj_notes))
            elif m_art:
                number = m_art.group(1)
                title_div = next(
                    (c for c in ch.children if isinstance(c, Node) and c.attrs.get("id") == f"art_{number}.tit_1"),
                    None,
                )
                text = "\n".join(render(ch, tables=True))
                cited = [
                    a.attrs["id"][len("src."):] for a in ch.iter()
                    if a.tag == "a" and a.attrs.get("id", "").startswith("src.")
                ]
                if cited:
                    text += "\n\n" + "\n".join(notes[c] for c in cited if c in notes)
                # Official Journal footnotes ("ntc4-…" in the text, "ntr4-…" at the foot of the page).
                oj_cited = [
                    a.attrs["id"] for a in ch.iter()
                    if a.tag == "a" and a.attrs.get("id", "").startswith("ntc") and a.attrs["id"] in oj_notes
                ]
                if oj_cited:
                    text += "\n\n" + "\n".join(oj_notes[c] for c in oj_cited)
                items.append({
                    "ref": f"art{number}", "instrument": instrument, "kind": "article",
                    "number": number, "parent_ref": parent_ref,
                    "title": _clean(inline_text(title_div)) if title_div else None,
                    "text": text,
                    "source_url": f"{act['source_url']}#art_{number}",
                })
            else:
                walk(ch, parent_ref)

    body = next((n for n in root.iter() if n.attrs.get("id") == "docHtml"), root)
    walk(body, None)
    return items


def _annex_text(nodes: list, oj_notes: dict[str, str]) -> str:
    """Plain text of a run of annex blocks, with the footnotes they cite added below."""
    holder = Node("div", {}, list(nodes))
    # Annex points are three-column rows: an empty indent cell, "(1)", the text. Drop the empty
    # cell so they read like the two-column lists in the articles. (Only here: articles unchanged.)
    for tr in holder.iter():
        if tr.tag == "tr":
            tds = [c for c in tr.children if isinstance(c, Node) and c.tag == "td"]
            if len(tds) == 3 and not _clean(inline_text(tds[0])):
                tr.children.remove(tds[0])
    text = "\n".join(render(holder, tables=True))
    cited = [
        a.attrs["id"] for a in holder.iter()
        if a.tag == "a" and a.attrs.get("id", "").startswith("ntc") and a.attrs["id"] in oj_notes
    ]
    if cited:
        text += "\n\n" + "\n".join(oj_notes[c] for c in cited)
    return text


def _annex_items(div: Node, roman: str, act: dict, oj_notes: dict[str, str]) -> list[dict]:
    """One annex of an Official Journal act.

    An annex without "Part"/"Class" headings is one provision (kind "schedule"). One with them
    becomes a heading (kind "part") with one provision per Part or Class under it.
    """
    instrument = act["instrument"]
    n = _roman_to_int(roman)
    ref = f"annex{n}"
    titles = [c for c in div.children if isinstance(c, Node) and "oj-doc-ti" in c.classes]
    title = _clean(inline_text(titles[1])) if len(titles) > 1 else ""
    # Footnote paragraphs and rules sit inside the annex div; they are added back per citing block.
    body = [
        c for c in div.children
        if isinstance(c, Node) and "oj-doc-ti" not in c.classes and "oj-note" not in c.classes and c.tag != "hr"
    ]
    url = f"{act['source_url']}#anx_{roman}"
    groups: list[tuple[str, list]] = []
    for c in body:
        if "oj-ti-grseq-1" in c.classes:
            if groups and groups[-1][0] and not groups[-1][1]:
                # A heading straight after a heading ("Section 1" / its title): one heading.
                groups[-1] = (f"{groups[-1][0]} — {_clean(inline_text(c))}", [])
            else:
                groups.append((_clean(inline_text(c)), []))
        elif groups:
            groups[-1][1].append(c)
        elif _clean(inline_text(c)) or c.tag != "p":
            groups.append(("", [c]))  # text before any Part heading (or none at all)
    if not groups or all(not g[0] for g in groups):
        return [{
            "ref": ref, "instrument": instrument, "kind": "schedule", "number": f"Annex {roman}",
            "title": title, "text": _annex_text(body, oj_notes), "source_url": url,
        }]
    if groups[0][0] == "":
        raise ValueError(f"Annex {roman}: text before the first Part heading is not handled")
    items = [{
        "ref": ref, "instrument": instrument, "kind": "part", "number": None,
        "title": f"Annex {roman}: {title}",
    }]
    for i, (heading, nodes) in enumerate(groups, 1):
        items.append({
            "ref": f"{ref}-p{i}", "instrument": instrument, "kind": "schedule", "number": None,
            "parent_ref": ref, "title": f"Annex {roman}, {heading}",
            "text": _annex_text(nodes, oj_notes), "source_url": url,
        })
    return items


def _oj_notes(root: Node) -> dict[str, str]:
    """Official Journal footnotes: citing anchor id ("ntc4-…") -> "(4) text"."""
    notes = {}
    for p in root.iter():
        if p.tag == "p" and "oj-note" in p.classes:
            a = next((c for c in p.children if isinstance(c, Node) and c.tag == "a"), None)
            if a is not None and a.attrs.get("id", "").startswith("ntr"):
                notes["ntc" + a.attrs["id"][3:]] = _clean(inline_text(p))
    return notes


def build_recitals(html: str, act: dict) -> list[dict]:
    """The recitals from an Official Journal page, under a "Recitals" heading.

    Applies act["recital_corrections"]; raises if a correction's published
    wording isn't found exactly once (the source isn't the text we expect).
    """
    root = parse_html(html)
    notes = _oj_notes(root)
    corrections = act.get("recital_corrections", {})
    instrument = act["instrument"]
    items = [{"ref": "recitals", "instrument": instrument, "kind": "part", "number": None, "title": "Recitals"}]
    for div in root.iter():
        m = re.fullmatch(r"rct_(\d+)", div.attrs.get("id", ""))
        if not m:
            continue
        number = m.group(1)
        # Cells of the recital's own first row (not of any table nested inside the text).
        row = next((n for n in div.iter() if n.tag == "tr"), None)
        cells = [c for c in row.children if isinstance(c, Node) and c.tag == "td"] if row else []
        if len(cells) < 2:
            raise ValueError(f"recital {number}: unexpected layout")
        text = "\n".join(line.strip() for line in render(cells[1]))
        status_note = None
        fix = corrections.get(number)
        if fix:
            for old, new in fix["replace"]:
                if text.count(old) != 1:
                    raise ValueError(f"recital {number}: published wording not found once: {old!r}")
                text = text.replace(old, new)
            status_note = fix["note"]
        cited = [a.attrs["id"] for a in div.iter() if a.tag == "a" and a.attrs.get("id", "").startswith("ntc")]
        if cited:
            text += "\n\n" + "\n".join(notes[c] for c in cited if c in notes)
        items.append({
            "ref": f"rec{number}", "instrument": instrument, "kind": "recital", "number": number,
            "parent_ref": "recitals", "title": None, "text": text, "status_note": status_note,
            "version_label": act["recitals_version_label"],
            "source_url": f"{act['recitals_url']}#rct_{number}",
        })
    missing = set(corrections) - {i["number"] for i in items}
    if missing:
        raise ValueError(f"corrected recitals not in the page: {sorted(missing)}")
    return items


def build_amendments(html: str, act: dict) -> list[dict]:
    """A record of the changes an amending act makes to this act, from the amending act's OJ page.

    One heading, then one provision per numbered point of the amending act's Article 1 (the points
    that amend this act) and one for its entry-into-force article. The original provisions are not
    touched. Articles that amend other regulations are not included.
    """
    am = act["amending"]
    instrument = am["instrument"]
    root = parse_html(html)
    oj_notes = _oj_notes(root)
    art1 = next((n for n in root.iter() if n.attrs.get("id") == "art_1"), None)
    if art1 is None:
        raise ValueError("amending act: Article 1 not found")
    items = [{
        "ref": am["ref"], "instrument": instrument, "kind": "part", "number": None, "title": am["title"],
    }]

    def cited_notes(node: Node) -> str:
        cited = [a.attrs["id"] for a in node.iter()
                 if a.tag == "a" and a.attrs.get("id", "").startswith("ntc") and a.attrs["id"] in oj_notes]
        return "\n\n" + "\n".join(oj_notes[c] for c in cited) if cited else ""

    for table in art1.children:
        if not isinstance(table, Node) or table.tag != "table":
            continue
        row = next((n for n in table.iter() if n.tag == "tr"), None)
        cells = [c for c in row.children if isinstance(c, Node) and c.tag == "td"] if row else []
        m = re.fullmatch(r"\((\d+)\)", _clean(inline_text(cells[0]))) if len(cells) >= 2 else None
        if not m:
            continue
        n = m.group(1)
        text = "\n".join(render(cells[1], tables=True)) + cited_notes(cells[1])
        first = text.split("\n", 1)[0].strip().rstrip(":;").strip()
        items.append({
            "ref": f"{am['ref']}-p{n}", "instrument": instrument, "kind": "schedule", "number": f"({n})",
            "parent_ref": am["ref"], "title": f"Point ({n}): {first[:1].upper()}{first[1:]}"[:250],
            "text": text, "source_url": f"{am['source_url']}#art_1",
        })
    numbers = [int(i["number"].strip("()")) for i in items[1:]]
    if numbers != list(range(1, len(numbers) + 1)) or not numbers:
        raise ValueError(f"amending act: points of Article 1 not consecutive: {numbers}")
    art4 = next((n for n in root.iter() if n.attrs.get("id") == "art_4"), None)
    if art4 is not None:
        title_div = next((c for c in art4.children if isinstance(c, Node) and c.attrs.get("id") == "art_4.tit_1"), None)
        items.append({
            "ref": f"{am['ref']}-art4", "instrument": instrument, "kind": "schedule", "number": "Article 4",
            "parent_ref": am["ref"], "title": _clean(inline_text(title_div)) if title_div else "Entry into force",
            "text": "\n".join(render(art4, tables=True)), "source_url": f"{am['source_url']}#art_4",
        })
    return items


def mark_amended(requirements: list[dict], act: dict, amendment_items: list[dict]) -> None:
    """Flag the original provisions that the amending act changes (status "pending_amendment").

    The provision keeps its original wording; the note says it was amended and where the change is.
    Points that only insert new articles or annexes have nothing to flag. The target is read from
    the start of each point ("Article 25 is amended", "In Article 6, ...", "In Annex VIII, section B").
    """
    am = act["amending"]
    by_ref = {r["ref"]: r for r in requirements}
    hits: dict[str, list[str]] = {}
    for item in amendment_items:
        if item.get("parent_ref") != am["ref"] or not item["ref"].split("-p")[-1].isdigit():
            continue  # the heading and the entry-into-force article
        n = item["number"]
        head = item["title"].split(": ", 1)[1]
        m = re.match(r"(?:In )?Article (\d+)\b", head, re.I)
        if m:
            refs = [f"art{m.group(1)}"]
        else:
            m = re.match(r"(?:In )?Annex ([IVXLC]+)\b(?:, section ([A-C])\b)?", head, re.I)
            if not m:
                continue
            base = f"annex{_roman_to_int(m.group(1).upper())}"
            letter = m.group(2)
            if letter:
                refs = [f"{base}-p{'ABC'.index(letter.upper()) + 1}"]
            else:
                refs = [r["ref"] for r in requirements if r["ref"] == base or r["ref"].startswith(base + "-p")]
                refs = [r for r in refs if by_ref[r]["kind"] == "schedule"]
        for ref in refs:
            if ref not in by_ref:
                raise ValueError(f"amending act: point {n} names {ref}, which is not in the act")
            hits.setdefault(ref, []).append(n)
    for ref, points in hits.items():
        item = by_ref[ref]
        item["status"] = "pending_amendment"
        item["status_note"] = (
            f"Amended by Regulation (EU) 2026/1744, Article 1, point{'s' if len(points) > 1 else ''} "
            f"{', '.join(points)} (in force 27 July 2026). This is the original wording; "
            f"the changes are in the last section, \"Amendments made to this Regulation\"."
        )


def build_file(html: str, act: dict, recitals_html: str | None = None, amendments_html: str | None = None) -> dict:
    requirements = build_requirements(html, act)
    if recitals_html is not None:
        requirements = build_recitals(recitals_html, act) + requirements
    defaults = {
        act["instrument"]: {
            "source_url": act["source_url"],
            "version_label": act["version_label"],
            "effective_from": act["effective_from"],
        }
    }
    if amendments_html is not None:
        amendment_items = build_amendments(amendments_html, act)
        mark_amended(requirements, act, amendment_items)
        requirements = requirements + amendment_items
        am = act["amending"]
        defaults[am["instrument"]] = {
            "source_url": am["source_url"], "version_label": am["version_label"],
            "effective_from": am["effective_from"],
        }
    return {
        "framework_code": act["framework_code"],
        "licence_name": act["licence_name"],
        "licence_url": act["licence_url"],
        "attribution": act["attribution"],
        "defaults": defaults,
        "requirements": requirements,
    }


def read_sources(act: dict) -> tuple[str, str | None]:
    """The saved page(s) for an act: (main page, recitals page or None)."""
    html = (SOURCES_DIR / act["html"]).read_text(encoding="utf-8")
    recitals = None
    if act.get("recitals_html"):
        recitals = (SOURCES_DIR / act["recitals_html"]).read_text(encoding="utf-8")
    return html, recitals


def read_amendments(act: dict) -> str | None:
    """The saved page of the act that amends this one, or None if the act has none."""
    am = act.get("amending")
    return (SOURCES_DIR / am["html"]).read_text(encoding="utf-8") if am else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a framework text file from a saved EUR-Lex page.")
    parser.add_argument("act", choices=sorted(ACTS))
    args = parser.parse_args()

    act = ACTS[args.act]
    html, recitals_html = read_sources(act)
    data = build_file(html, act, recitals_html, read_amendments(act))
    out = REQUIREMENTS_DIR / act["out"]
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    kinds: dict[str, int] = {}
    for item in data["requirements"]:
        kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
    print(f"Wrote {out} ({', '.join(f'{n} {k}s' for k, n in kinds.items())})")


if __name__ == "__main__":
    main()
