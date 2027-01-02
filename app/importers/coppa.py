"""Build data/requirements/us-coppa.json from the govinfo XML of 16 CFR Part 312.

Source: CFR-2025-title16-vol1.xml (Code of Federal Regulations, Title 16, Volume 1, 2025 edition,
revised as of 1 January 2025) from https://www.govinfo.gov/bulkdata/CFR/2025/title-16/, saved in
``data/sources/us-glba/`` (the same volume holds Part 314). The CFR is a US Government work in the
public domain.

Only Part 312 (Children's Online Privacy Protection Rule, the COPPA Rule) is loaded: one "part"
heading and one "section" per CFR section (312.1 to 312.13), the text being the section's
paragraphs one per line.

Usage:
    python -m app.importers.coppa
    python -m app.importers.coppa --source path/to.xml --out data/requirements/us-coppa.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET  # nosec B405 - our own saved government file, not user input
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "us-glba" / "CFR-2025-title16-vol1.xml"
DEFAULT_OUT = ROOT / "data" / "requirements" / "us-coppa.json"

FRAMEWORK_CODE = "US-COPPA"
SOURCE_URL = "https://www.govinfo.gov/bulkdata/CFR/2025/title-16/CFR-2025-title16-vol1.xml"
LICENCE_NAME = "US Government work (Code of Federal Regulations); public domain"
LICENCE_URL = "https://www.govinfo.gov/about/policies"
PART_NUMBER = "312"
PART_REF = "part-312"
INSTRUMENT = "COPPA Rule"

# Paragraph-like elements inside a section; anything else (SECTNO, SUBJECT, CITA) is not body text.
_TEXT_TAGS = {"P", "FP", "EXTRACT"}


# Everything else a section may contain. Any other tag (a footnote, table, note) would be dropped
# silently, so build() refuses it instead.
_IGNORED_TAGS = {"SECTNO", "SUBJECT", "CITA", "PRTPAGE"}


def _paragraph(p: ET.Element) -> str:
    text = " ".join("".join(p.itertext()).split())
    # The XML is pretty-printed, so a line break around an <E> tag can leave a space inside brackets.
    return re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", text))


def _part(root: ET.Element) -> ET.Element:
    for part in root.iter("PART"):
        # The body Part has SECTION children; a contents-only entry would not.
        if (part.findtext("EAR") or "").strip() == f"Pt. {PART_NUMBER}" and part.find("SECTION") is not None:
            return part
    raise ValueError(f"Part {PART_NUMBER} not found in the source")


def build(root: ET.Element) -> dict:
    """Turn the Title 16 XML into the requirements JSON structure (Part 312 only)."""
    part = _part(root)
    heading = " ".join(part.find("HD").text.split())  # "PART 312—CHILDREN'S ONLINE PRIVACY ..."
    title = heading.split("—", 1)[1].strip().capitalize() if "—" in heading else heading
    items: list[dict] = [{
        "ref": PART_REF, "instrument": INSTRUMENT, "kind": "part", "number": f"Part {PART_NUMBER}",
        "parent_ref": None, "title": title, "text": "",
    }]
    for section in part.findall("SECTION"):
        sectno = " ".join(section.findtext("SECTNO", "").replace("§", "").split())
        if not re.fullmatch(rf"{PART_NUMBER}\.\d+", sectno):
            raise ValueError(f"unexpected section number {sectno!r}")
        unknown = {c.tag for c in section} - _TEXT_TAGS - _IGNORED_TAGS
        if unknown:
            raise ValueError(f"§ {sectno}: unhandled tags {sorted(unknown)}; text would be lost")
        paragraphs = [_paragraph(p) for p in section if p.tag in _TEXT_TAGS]
        items.append({
            "ref": sectno, "instrument": INSTRUMENT, "kind": "section", "number": f"§ {sectno}",
            "parent_ref": PART_REF, "title": " ".join(section.findtext("SUBJECT", "").split()).rstrip("."),
            "text": "\n".join(p for p in paragraphs if p), "status": "in_force",
        })

    attribution = (
        "Source: Code of Federal Regulations, Title 16, Part 312 (Children's Online Privacy Protection "
        "Rule), 2025 edition (revised as of 1 January 2025), Federal Trade Commission; Office of "
        "the Federal Register, National Archives and Records Administration; via govinfo.gov. A US "
        "Government work in the public domain. Reformatted for display; wording unchanged. Not the "
        "official edition: the current eCFR (https://www.ecfr.gov) and the Federal Register are "
        "authoritative, and changes made after 1 January 2025 are not included. The statute itself "
        "(15 U.S.C. 6501-6508) is not loaded."
    )
    return {
        "framework_code": FRAMEWORK_CODE,
        "licence_name": LICENCE_NAME,
        "licence_url": LICENCE_URL,
        "attribution": attribution,
        "defaults": {INSTRUMENT: {
            "source_url": SOURCE_URL,
            "version_label": "16 CFR Part 312 (2025 edition)",
        }},
        "requirements": items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    data = build(ET.parse(args.source).getroot())  # nosec B314 - our own saved government file
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{out}: {len(data['requirements']) - 1} sections")


if __name__ == "__main__":
    main()
