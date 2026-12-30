"""Build data/requirements/owasp-top10.json from the OWASP Top 10:2025 web pages.

Save the ten risk pages (A01..A10) as HTML in ``data/sources/owasp-top10/``
(file names ``A01_2025-....html``, as saved from https://top10.owasp.org/2025/).
Each page's article becomes one provision: ref ``a01``..``a10``, number ``A01``..``A10``.
The text keeps the page's sections (Background, Score table, Description, How to
prevent, Example attack scenarios, References, List of Mapped CWEs) in order;
links are kept as "text (url)" so the reference lists stay useful.

Usage:
    python -m app.importers.owasp_top10
    python -m app.importers.owasp_top10 --source data/sources/owasp-top10 --out data/requirements/owasp-top10.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "owasp-top10"
DEFAULT_OUT = ROOT / "data" / "requirements" / "owasp-top10.json"

SOURCE_URL = "https://top10.owasp.org/2025"
VERSION = "OWASP Top 10:2025"
LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

ATTRIBUTION = (
    "OWASP Top 10:2025, © 2021-2025 OWASP Top 10 Team, https://top10.owasp.org/2025/. "
    "Licensed under CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/); "
    "the project site states CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/). "
    "Source: https://github.com/OWASP/Top10. Reformatted for display; text unchanged. This copy is shared under the same licence."
)

_FILE = re.compile(r"^A(\d{2})_2025-.+\.html$")
_TITLE = re.compile(r"^A(\d{2}):2025\s+(.+)$")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").replace(" ", " ")).strip()


class _Article(HTMLParser):
    """Collects the <article> content as a list of text blocks."""

    BLOCK_END = {"p", "li", "h1", "h2", "h3", "tr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_article = False
        self.skip = 0
        self.blocks: list[tuple[str, str]] = []  # (kind, text)
        self._buf: list[str] = []
        self._kind = "p"
        self._cells: list[str] = []
        self._rows: list[list[str]] = []
        self._in_table = False
        self._li = False
        self._href: str | None = None
        self._link_text: list[str] = []

    def _flush(self) -> None:
        text = _clean("".join(self._buf))
        self._buf = []
        if text:
            self.blocks.append((self._kind, text))
        self._kind = "p"

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.in_article = True
            return
        if not self.in_article:
            return
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in ("h1", "h2", "h3"):
            self._flush()
            self._kind = tag
        elif tag == "li":
            if not self._in_table:
                self._flush()
                self._kind = "li"
                self._li = True
        elif tag == "p":
            if not self._in_table and not self._li:  # <li><p>..</p></li> stays one list item
                self._flush()
                self._kind = "p"
        elif tag == "table":
            self._flush()
            self._in_table, self._rows = True, []
        elif tag == "tr":
            self._cells = []
        elif tag in ("td", "th"):
            self._buf = []
        elif tag == "a":
            self._href = dict(attrs).get("href")
            self._link_text = []
        elif tag == "br":
            self._buf.append(" ")

    def handle_endtag(self, tag):
        if tag == "article":
            self._flush()
            self.in_article = False
            return
        if not self.in_article:
            return
        if tag in ("script", "style"):
            self.skip -= 1
        elif tag == "a":
            if self._href and self._href.startswith("http"):
                label = _clean("".join(self._link_text))
                if label and self._href not in label:
                    self._buf.append(f" ({self._href})")
            self._href = None
        elif tag in ("td", "th"):
            self._cells.append(_clean("".join(self._buf)))
            self._buf = []
        elif tag == "tr":
            if self._in_table:
                self._rows.append(self._cells)
        elif tag == "table":
            self._in_table = False
            self._table_to_blocks()
        elif tag in self.BLOCK_END and not self._in_table:
            if tag == "p" and self._li:
                return  # the enclosing </li> ends the item
            if tag == "li":
                self._li = False
            self._flush()

    def handle_data(self, data):
        if not self.in_article or self.skip:
            return
        if self._href is not None:
            self._link_text.append(data)
        self._buf.append(data)

    def _table_to_blocks(self) -> None:
        # The score table is a header row followed by a value row: "Header: value" lines.
        rows = [r for r in self._rows if any(r)]
        if len(rows) == 2 and len(rows[0]) == len(rows[1]):
            for head, value in zip(*rows):
                self.blocks.append(("tr", f"{head}: {value}"))
        else:
            for row in rows:
                self.blocks.append(("tr", " | ".join(row)))
        self._rows = []


def parse_page(html: str) -> dict:
    """One risk page -> {"number", "title", "text"}."""
    parser = _Article()
    parser.feed(html)
    blocks = parser.blocks
    if not blocks or blocks[0][0] != "h1":
        raise ValueError("page has no h1 heading in its article")
    m = _TITLE.match(blocks[0][1])
    if not m:
        raise ValueError(f"unexpected heading: {blocks[0][1]!r}")
    number = f"A{m[1]}"
    lines: list[str] = []
    for kind, text in blocks[1:]:
        if kind in ("h2", "h3"):
            lines.append("")
            lines.append(text)
        elif kind == "li":
            lines.append(f"- {text}")
        else:
            lines.append(text)
    body = "\n".join(lines).strip()
    return {"number": number, "title": f"{number}:2025 {m[2]}", "text": body}


def build(pages: list[str]) -> dict:
    items = []
    for html in pages:
        page = parse_page(html)
        items.append({
            "ref": page["number"].lower(), "instrument": "Top 10", "kind": "section",
            "number": page["number"], "parent_ref": None,
            "title": page["title"], "text": page["text"],
        })
    items.sort(key=lambda i: i["number"])
    return {
        "framework_code": "OWASP-Top10",
        "licence_name": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "licence_url": LICENCE_URL,
        "attribution": ATTRIBUTION,
        "defaults": {"Top 10": {"source_url": SOURCE_URL, "version_label": VERSION}},
        "requirements": items,
    }


def read_pages(folder: Path) -> list[str]:
    files = sorted(p for p in folder.glob("A*.html") if _FILE.match(p.name))
    return [p.read_text(encoding="utf-8") for p in files]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    data = build(read_pages(Path(args.source)))
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{out}: {len(data['requirements'])} risks")


if __name__ == "__main__":
    main()
