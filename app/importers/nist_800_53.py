"""Build data/requirements/nist-800-53.json from NIST's OSCAL JSON catalog of SP 800-53 Rev 5.

Source: NIST_SP-800-53_rev5_catalog.json from https://github.com/usnistgov/oscal-content
(``nist.gov/SP800-53/rev5/json``), saved in ``data/sources/nist-800-53/``. The repository is
CC0 / US Government work.

Each control family becomes a "part" heading; each control and control enhancement becomes a
"section" (number "AC-2", "AC-2(1)"), in the order NIST lists them. The text is the control
statement (parameters shown as NIST prints them: [Assignment: ...] / [Selection: ...]), the
discussion and the related controls. The SP 800-53A assessment procedures in the same file are
not copied. Withdrawn controls are kept with status "repealed" and a note on where they went.

Usage:
    python -m app.importers.nist_800_53
    python -m app.importers.nist_800_53 --source path/to.json --out data/requirements/nist-800-53.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "nist-800-53" / "NIST_SP-800-53_rev5_catalog.json"
DEFAULT_OUT = ROOT / "data" / "requirements" / "nist-800-53.json"

SOURCE_URL = "https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final"
LICENCE_NAME = "CC0 1.0 / US Government work (NIST OSCAL content)"
LICENCE_URL = "https://github.com/usnistgov/oscal-content/blob/main/LICENSE.md"

_INSERT = re.compile(r"\{\{\s*insert:\s*param,\s*([^\s}]+)\s*\}\}")
_FRAGMENT_LINK = re.compile(r"\[([^\]]+)\]\(#[^)]*\)")
_URL_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")


def control_label(oscal_id: str) -> str:
    """OSCAL id -> NIST label: "ac-2" -> "AC-2", "ac-2.11" -> "AC-2(11)"."""
    base, _, enh = oscal_id.partition(".")
    return f"{base.upper()}({enh})" if enh else base.upper()


def _label(node: dict) -> str | None:
    """The plain (unclassed) label property, as NIST prints it."""
    for prop in node.get("props", []):
        if prop.get("name") == "label" and not prop.get("class"):
            return prop["value"]
    return None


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
    label = param.get("label") or "organization-defined value"
    return f"[Assignment: {label}]"


def _substitute(prose: str, params: dict[str, dict], depth: int = 0) -> str:
    """Replace {{ insert: param, id }} with NIST's printed form and markdown links with their text."""

    def repl(m: re.Match) -> str:
        param = params.get(m.group(1))
        if param is None:
            raise ValueError(f"unknown parameter {m.group(1)!r}")
        if depth > 5:
            raise ValueError(f"parameter {m.group(1)!r} is nested too deeply")
        return _render_param(param, params, depth)

    text = _INSERT.sub(repl, prose)
    text = _FRAGMENT_LINK.sub(r"\1", text)
    return _URL_LINK.sub(r"\1 (\2)", text).strip()


def _statement_lines(part: dict, params: dict[str, dict], depth: int = 0) -> list[str]:
    lines = []
    for child in part.get("parts", []):
        if child.get("name") != "item":
            continue
        label = _label(child) or ""
        prose = _substitute(child.get("prose", ""), params)
        lines.append(("  " * depth + f"{label} {prose}").rstrip())
        lines.extend(_statement_lines(child, params, depth + 1))
    return lines


def _link_labels(node: dict, rel: str) -> list[str]:
    out = []
    for link in node.get("links", []):
        if link.get("rel") == rel and link["href"].startswith("#"):
            label = control_label(link["href"][1:].split("_", 1)[0])
            if label not in out:
                out.append(label)
    return out


def _control_text(control: dict, params: dict[str, dict]) -> str:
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
    related = _link_labels(control, "related")
    if related:
        blocks.append("Related controls: " + ", ".join(related))
    return "\n\n".join(blocks)


def build(catalog_doc: dict) -> dict:
    """Turn the OSCAL catalog document into the requirements JSON structure."""
    catalog = catalog_doc["catalog"]
    version = catalog["metadata"]["version"]
    params = _collect_params(catalog)
    version_label = f"NIST SP 800-53 Rev. 5 (Release {version})"
    items: list[dict] = []

    def add_control(control: dict, family_ref: str) -> None:
        withdrawn = _prop(control, "status") == "withdrawn"
        number = _label(control)
        if not number:
            raise ValueError(f"control {control['id']} has no label")
        note = None
        text = ""
        if withdrawn:
            targets = _link_labels(control, "incorporated-into") or _link_labels(control, "moved-to")
            note = "Withdrawn by NIST" + (f"; see {', '.join(targets)}." if targets else ".")
        else:
            text = _control_text(control, params)
        items.append({
            "ref": control["id"], "instrument": "Controls", "kind": "section", "number": number,
            "parent_ref": family_ref, "title": control["title"], "text": text,
            "status": "repealed" if withdrawn else "in_force", "status_note": note,
        })
        for enhancement in control.get("controls", []):
            add_control(enhancement, family_ref)

    for group in catalog["groups"]:
        items.append({
            "ref": group["id"], "instrument": "Controls", "kind": "part", "number": _label(group),
            "parent_ref": None, "title": group["title"], "text": "",
        })
        for control in group.get("controls", []):
            add_control(control, group["id"])

    attribution = (
        f"Source: NIST SP 800-53 Rev. 5 (Release {version}), Security and Privacy Controls for Information "
        "Systems and Organizations, National Institute of Standards and Technology, U.S. Department of Commerce. "
        f"{SOURCE_URL}. Machine-readable text from the NIST OSCAL content repository "
        "(https://github.com/usnistgov/oscal-content). Reformatted for display; wording unchanged. "
        "Not endorsed by NIST. The version published by NIST is authoritative."
    )
    return {
        "framework_code": "NIST-800-53",
        "licence_name": LICENCE_NAME,
        "licence_url": LICENCE_URL,
        "attribution": attribution,
        "defaults": {"Controls": {"source_url": SOURCE_URL, "version_label": version_label}},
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
    print(f"{out}: {parts} families, {len(items) - parts} controls and enhancements ({withdrawn} withdrawn)")


if __name__ == "__main__":
    main()
