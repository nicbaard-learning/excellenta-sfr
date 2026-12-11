"""Build data/requirements/owasp-asvs.json from the OWASP ASVS 5.0.0 JSON release.

Source: https://github.com/OWASP/ASVS/tree/v5.0.0/5.0/docs_en, file
``OWASP_Application_Security_Verification_Standard_5.0.0_en.json``, saved in
``data/sources/owasp-asvs/``. Chapters (V1) become chapter headings, sections
(V1.1) become part headings, and each requirement (V1.1.1) becomes one
provision. Requirement ids are stored in OWASP's citation form, ``v5.0.0-1.1.1``
(lowercase v, version included), as the ASVS site asks. The verification level
(L1/L2/L3) is the first line of each requirement's text.

ASVS is not an SCF column, so the loader creates the framework row (code
``OWASP-ASVS``) from the ``framework`` block and it carries no SCF mappings.

Usage:
    python -m app.importers.owasp_asvs
    python -m app.importers.owasp_asvs --source <json> --out data/requirements/owasp-asvs.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = (
    ROOT / "data" / "sources" / "owasp-asvs"
    / "OWASP_Application_Security_Verification_Standard_5.0.0_en.json"
)
DEFAULT_OUT = ROOT / "data" / "requirements" / "owasp-asvs.json"

VERSION = "5.0.0"
SOURCE_URL = "https://github.com/OWASP/ASVS/tree/v5.0.0"
LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
INSTRUMENT = "ASVS"

ATTRIBUTION = (
    "OWASP Application Security Verification Standard (ASVS) 5.0.0, © OWASP Foundation and the "
    "ASVS project contributors, used under the Creative Commons Attribution-ShareAlike 4.0 "
    "International License (https://creativecommons.org/licenses/by-sa/4.0/). "
    "Requirements appear as published, reformatted for display; wording unchanged. "
    "Source: https://github.com/OWASP/ASVS/tree/v5.0.0. "
    "This copy is shared under the same licence; any reworded or merged requirement "
    "is adapted material and falls under the same licence."
)

_CHAPTER = re.compile(r"^V(\d+)$")
_SECTION = re.compile(r"^V(\d+)\.(\d+)$")
_REQUIREMENT = re.compile(r"^V(\d+)\.(\d+)\.(\d+)$")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "")).strip()


def req_id(number: str) -> str:
    """'1.2.5' -> 'v5.0.0-1.2.5'."""
    return f"v{VERSION}-{number}"


def build(source: dict) -> dict:
    if str(source.get("Version")) != VERSION:
        raise ValueError(f"expected ASVS {VERSION}, got {source.get('Version')!r}")
    items: list[dict] = []
    seen_levels: set[str] = set()
    for chapter in source.get("Requirements") or []:
        m = _CHAPTER.match(str(chapter.get("Shortcode")))
        if not m:
            raise ValueError(f"unexpected chapter code {chapter.get('Shortcode')!r}")
        ch_ref = f"v{m[1]}"
        items.append({
            "ref": ch_ref, "instrument": INSTRUMENT, "kind": "chapter", "number": m[1],
            "parent_ref": None, "title": f"V{m[1]} {_clean(chapter.get('Name'))}",
        })
        for section in chapter.get("Items") or []:
            sm = _SECTION.match(str(section.get("Shortcode")))
            if not sm or sm[1] != m[1]:
                raise ValueError(f"unexpected section code {section.get('Shortcode')!r}")
            sec_ref = f"v{sm[1]}-{sm[2]}"
            items.append({
                "ref": sec_ref, "instrument": INSTRUMENT, "kind": "part", "number": f"{sm[1]}.{sm[2]}",
                "parent_ref": ch_ref, "title": f"V{sm[1]}.{sm[2]} {_clean(section.get('Name'))}",
            })
            for req in section.get("Items") or []:
                rm = _REQUIREMENT.match(str(req.get("Shortcode")))
                if not rm or (rm[1], rm[2]) != (sm[1], sm[2]):
                    raise ValueError(f"unexpected requirement code {req.get('Shortcode')!r}")
                number = f"{rm[1]}.{rm[2]}.{rm[3]}"
                level = str(req.get("L") or "").strip()
                seen_levels.add(level)
                text = _clean(req.get("Description"))
                if not text:
                    raise ValueError(f"requirement {number} has no description")
                items.append({
                    "ref": req_id(number), "instrument": INSTRUMENT, "kind": "section",
                    "number": req_id(number), "parent_ref": sec_ref,
                    "title": f"{req_id(number)} (Level {level})" if level else req_id(number),
                    "text": (f"Level {level}\n" if level else "") + text,
                })
    return {
        "framework_code": "OWASP-ASVS",
        "framework": {
            "name": "OWASP Application Security Verification Standard (ASVS) 5.0",
            "category": "framework",
            "description": _clean(source.get("Description")),
            "publisher": "OWASP Foundation",
            "source_url": SOURCE_URL,
        },
        "licence_name": "Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)",
        "licence_url": LICENCE_URL,
        "attribution": ATTRIBUTION,
        "defaults": {INSTRUMENT: {"source_url": SOURCE_URL, "version_label": f"ASVS {VERSION}"}},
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
    reqs = sum(1 for i in data["requirements"] if i["kind"] == "section")
    print(f"{out}: {reqs} requirements")


if __name__ == "__main__":
    main()
