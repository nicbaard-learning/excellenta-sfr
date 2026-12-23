"""Build data/requirements/nist-800-171.json from NIST's OSCAL JSON catalog of SP 800-171 Rev 3.

Source: NIST_SP800-171_rev3_catalog.json from https://github.com/usnistgov/oscal-content
(``nist.gov/SP800-171/rev3/json``), saved in ``data/sources/nist-800-171/``. NIST publication
text is a US Government work; the repository is CC0.

Each requirement family becomes a "part" heading (number "03.01"); each security requirement
becomes a "section" (number "03.01.01"), in NIST's order. The text is the requirement statement
(organization-defined parameters shown as NIST prints them: [Assignment: ...] / [Selection: ...])
followed by NIST's discussion. The assessment objectives (SP 800-171A) in the same file are not
copied. Withdrawn requirements are kept with status "repealed" and a note on where they went.

Usage:
    python -m app.importers.nist_800_171
    python -m app.importers.nist_800_171 --source path/to.json --out data/requirements/nist-800-171.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "nist-800-171" / "NIST_SP800-171_rev3_catalog.json"
DEFAULT_OUT = ROOT / "data" / "requirements" / "nist-800-171.json"

SOURCE_URL = "https://csrc.nist.gov/pubs/sp/800/171/r3/final"
DOI_URL = "https://doi.org/10.6028/NIST.SP.800-171r3"
LICENCE_NAME = "US Government work (NIST publication); CC0 1.0 (NIST OSCAL content)"
LICENCE_URL = "https://github.com/usnistgov/oscal-content/blob/main/LICENSE.md"

_INSERT = re.compile(r"\{\{\s*insert:\s*param,\s*([^\s}]+)\s*\}\}")
_EMPTY_LINK = re.compile(r"\[\]\([^)]*\)\s*")  # NIST's cross-reference markup: "[](#/cprt/...)03.01.02"
_URL_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")


def _prop(node: dict, name: str) -> str | None:
    for prop in node.get("props", []):
        if prop.get("name") == name:
            return prop.get("value")
    return None


def _collect_params(catalog: dict) -> dict[str, dict]:
    params: dict[str, dict] = {}

    def walk(node: dict) -> None:
        for p in node.get("params", []):
            params[p["id"]] = p
        for child in node.get("controls", []):
            walk(child)

    for group in catalog.get("groups", []):
        walk(group)
    return params


def _render_param(param: dict, params: dict[str, dict], depth: int) -> str:
    select = param.get("select")
    if select:
        how = "one or more" if select.get("how-many") == "one-or-more" else "one"
        choices = "; ".join(_substitute(c, params, depth + 1) for c in select.get("choice", []))
        return f"[Selection ({how}): {choices}]"
    return f"[Assignment: {param.get('usage') or param.get('label') or 'organization-defined value'}]"


def _substitute(prose: str, params: dict[str, dict], depth: int = 0) -> str:
    """Replace {{ insert: param, id }} with NIST's printed form and drop link markup."""

    def repl(m: re.Match) -> str:
        param = params.get(m.group(1))
        if param is None:
            raise ValueError(f"unknown parameter {m.group(1)!r}")
        if depth > 5:
            raise ValueError(f"parameter {m.group(1)!r} is nested too deeply")
        return _render_param(param, params, depth)

    text = _INSERT.sub(repl, prose)
    text = _EMPTY_LINK.sub("", text)
    return _URL_LINK.sub(r"\1 (\2)", text).strip()


def _item_label(item: dict) -> str:
    """"SR-03.01.01.c.02" -> "2."; "SR-03.01.01.c" -> "c." (as NIST prints list items)."""
    last = (_prop(item, "label") or item.get("id", "")).rsplit(".", 1)[-1]
    return f"{int(last)}." if last.isdigit() else f"{last}."


def _statement_lines(part: dict, params: dict[str, dict], depth: int = 0) -> list[str]:
    lines = []
    for child in part.get("parts", []):
        if child.get("name") != "item":
            continue
        prose = _substitute(child.get("prose", ""), params)
        lines.append(("  " * depth + f"{_item_label(child)} {prose}").rstrip())
        lines.extend(_statement_lines(child, params, depth + 1))
    return lines


def _requirement_text(control: dict, params: dict[str, dict]) -> str:
    blocks: list[str] = []
    for part in control.get("parts", []):
        if part.get("name") == "statement":
            lines = []
            if part.get("prose"):
                lines.append(_substitute(part["prose"], params))
            lines.extend(_statement_lines(part, params))
            if lines:
                blocks.append("\n".join(lines))
        elif part.get("name") == "guidance" and part.get("prose"):
            blocks.append("Discussion: " + _substitute(part["prose"], params))
    return "\n\n".join(blocks)


def _withdrawn_note(control: dict) -> str:
    targets = [
        link["href"] for link in control.get("links", [])
        if link.get("rel") in ("incorporated_into", "addressed_by", "moved_to")
    ]
    return "Withdrawn by NIST" + (f"; see {', '.join(targets)}." if targets else ".")


def build(catalog_doc: dict) -> dict:
    """Turn the OSCAL catalog document into the requirements JSON structure."""
    catalog = catalog_doc["catalog"]
    version = catalog["metadata"]["version"]
    params = _collect_params(catalog)
    items: list[dict] = []

    for group in catalog["groups"]:
        family_number = _prop(group, "sort-id")
        items.append({
            "ref": family_number, "instrument": "Requirements", "kind": "part", "number": family_number,
            "parent_ref": None, "title": group["title"], "text": "",
        })
        for control in group.get("controls", []):
            number = _prop(control, "sort-id")
            if not number:
                raise ValueError(f"requirement {control['id']} has no sort-id")
            withdrawn = _prop(control, "status") == "withdrawn"
            items.append({
                "ref": number, "instrument": "Requirements", "kind": "section", "number": number,
                "parent_ref": family_number, "title": control["title"],
                "text": "" if withdrawn else _requirement_text(control, params),
                "status": "repealed" if withdrawn else "in_force",
                "status_note": _withdrawn_note(control) if withdrawn else None,
            })

    attribution = (
        "Source: NIST Special Publication 800-171 Revision 3, Protecting Controlled Unclassified "
        "Information in Nonfederal Systems and Organizations, National Institute of Standards and "
        f"Technology, May 2024, {DOI_URL}. Machine-readable text from the NIST OSCAL content "
        f"repository (https://github.com/usnistgov/oscal-content, catalog version {version}). "
        "Reformatted for display; wording unchanged. Not endorsed by NIST. The version published "
        "by NIST is authoritative."
    )
    return {
        "framework_code": "NIST-800-171",
        "licence_name": LICENCE_NAME,
        "licence_url": LICENCE_URL,
        "attribution": attribution,
        "defaults": {"Requirements": {
            "source_url": SOURCE_URL,
            "version_label": f"NIST SP 800-171 Rev. 3 (OSCAL catalog {version})",
        }},
        "requirements": items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    data = build(json.loads(Path(args.source).read_text(encoding="utf-8")))
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    items = data["requirements"]
    parts = sum(1 for r in items if r["kind"] == "part")
    withdrawn = sum(1 for r in items if r.get("status") == "repealed")
    print(f"{out}: {parts} families, {len(items) - parts} requirements ({withdrawn} withdrawn)")


if __name__ == "__main__":
    main()
