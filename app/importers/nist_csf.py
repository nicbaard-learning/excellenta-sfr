"""Build data/requirements/nist-csf.json from NIST's CSF 2.0 Implementation Examples export.

NIST publishes the CSF 2.0 Core (Functions, Categories, Subcategories) with
Implementation Examples as a spreadsheet. Save the sheet as CSV (semicolon
separated, as Excel does here) in ``data/sources/nist-csf/``. Each row is one of:

* a Function row (column 1 set; the Category usually sits on the same row),
* a Category row (column 2 set),
* a Subcategory row (column 3 set, with its first example in column 4),
* a continuation row (only column 4: the next example of the same subcategory).

Usage:
    python -m app.importers.nist_csf
    python -m app.importers.nist_csf --source path/to.csv --out data/requirements/nist-csf.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
The informative references (other frameworks' identifiers) are not copied:
the SCF mappings already carry the links.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "nist-csf" / "CSF 2.0-Implementation_Examples.csv"
DEFAULT_OUT = ROOT / "data" / "requirements" / "nist-csf.json"

SOURCE_URL = "https://doi.org/10.6028/NIST.CSWP.29"
VERSION = "NIST Cybersecurity Framework (CSF) 2.0, NIST CSWP 29"

_HEADING = re.compile(r"^(?P<name>.+?)\s*\((?P<id>[A-Z]{2}(?:\.[A-Z]{2})?)\):\s*(?P<text>.+)$", re.S)
_SUBCATEGORY = re.compile(r"^(?P<id>[A-Z]{2}\.[A-Z]{2}-\d{2}):\s*(?P<text>.+)$", re.S)
_EXAMPLE = re.compile(r"^Ex(?P<n>\d+):\s*(?P<text>.+)$", re.S)

ATTRIBUTION = (
    "Source: NIST Cybersecurity Framework (CSF) 2.0, NIST CSWP 29, "
    "https://doi.org/10.6028/NIST.CSWP.29, with the CSF 2.0 Implementation Examples published by NIST "
    "(https://www.nist.gov/cyberframework). NIST content may be copied and distributed; NIST asks for credit. "
    "Reproduced for reference without changes to the wording. Not endorsed by NIST. "
    "The version published by NIST is authoritative."
)


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").replace(" ", " ")).strip()


def build(rows: list[list[str]]) -> dict:
    """Turn CSV rows into the requirements JSON structure."""
    items: list[dict] = []
    function_ref = category_ref = None
    current: dict | None = None  # the subcategory collecting examples

    def base(ref, kind, title, text, parent):
        item = {
            "ref": ref, "instrument": "Core", "kind": kind, "number": None,
            "parent_ref": parent, "title": title, "text": text,
        }
        items.append(item)
        return item

    for raw in rows:
        cells = [(raw[i] if i < len(raw) else "") for i in range(4)]
        function, category, subcategory, example = (c.strip() for c in cells)
        if function.lower() == "function":
            continue  # header row
        if function:
            m = _HEADING.match(_clean(function))
            if not m:
                raise ValueError(f"unreadable function cell: {function[:60]!r}")
            function_ref = m["id"].lower()
            base(function_ref, "part", f"{m['name']} ({m['id']})", m["text"], None)["number"] = m["id"]
            current = None
        if category:
            m = _HEADING.match(_clean(category))
            if not m:
                raise ValueError(f"unreadable category cell: {category[:60]!r}")
            category_ref = m["id"].lower()
            base(category_ref, "chapter", f"{m['name']} ({m['id']})", m["text"], function_ref)["number"] = m["id"]
            current = None
        if subcategory:
            m = _SUBCATEGORY.match(_clean(subcategory))
            if not m:
                raise ValueError(f"unreadable subcategory cell: {subcategory[:60]!r}")
            current = base(m["id"].lower(), "section", m["id"], m["text"], category_ref)
            # SCF names CSF subcategories by this id; it is what links them to SCF controls.
            current["number"] = m["id"]
            current["_examples"] = []
        if example:
            if current is None:
                raise ValueError(f"example without a subcategory: {example[:60]!r}")
            m = _EXAMPLE.match(_clean(example))
            if not m:
                raise ValueError(f"unreadable example: {example[:60]!r}")
            current["_examples"].append(f"Ex{m['n']}: {m['text']}")

    for item in items:
        examples = item.pop("_examples", None)
        if examples:
            item["text"] = item["text"] + "\n\nImplementation examples:\n" + "\n".join(f"- {e}" for e in examples)

    defaults = {"Core": {"source_url": SOURCE_URL, "version_label": VERSION}}
    return {
        "framework_code": "NIST-CSF",
        "licence_name": "NIST content, reproduction permitted with credit (US Government work)",
        "licence_url": "https://www.nist.gov/oism/copyrights",
        "attribution": ATTRIBUTION,
        "defaults": defaults,
        "requirements": items,
    }


def read_rows(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.reader(fh, delimiter=";"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    data = build(read_rows(Path(args.source)))
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    kinds = [r["kind"] for r in data["requirements"]]
    print(f"{out}: {kinds.count('part')} functions, {kinds.count('chapter')} categories, "
          f"{kinds.count('section')} subcategories")


if __name__ == "__main__":
    main()
