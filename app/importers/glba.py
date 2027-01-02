"""Build data/requirements/us-glba.json from the govinfo XML of 16 CFR Part 314.

Source: CFR-2025-title16-vol1.xml (Code of Federal Regulations, Title 16, Volume 1, 2025 edition,
revised as of 1 January 2025) from https://www.govinfo.gov/bulkdata/CFR/2025/title-16/, saved in
``data/sources/us-glba/``. The CFR is a US Government work in the public domain.

Only Part 314 (Standards for Safeguarding Customer Information, the GLBA Safeguards Rule) is loaded:
one "part" heading and one "section" per CFR section (314.1 to 314.6), the text being the section's
paragraphs one per line.

Usage:
    python -m app.importers.glba
    python -m app.importers.glba --source path/to.xml --out data/requirements/us-glba.json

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
DEFAULT_OUT = ROOT / "data" / "requirements" / "us-glba.json"

FRAMEWORK_CODE = "US-GLBA"
SOURCE_URL = "https://www.govinfo.gov/bulkdata/CFR/2025/title-16/CFR-2025-title16-vol1.xml"
LICENCE_NAME = "US Government work (Code of Federal Regulations); public domain"
LICENCE_URL = "https://www.govinfo.gov/about/policies"
PART_NUMBER = "314"
PART_REF = "part-314"
INSTRUMENT = "Safeguards Rule"

# Paragraph-like elements inside a section; anything else (SECTNO, SUBJECT, CITA) is not body text.
_TEXT_TAGS = {"P", "FP", "EXTRACT"}


def _paragraph(p: ET.Element) -> str:
    return " ".join("".join(p.itertext()).split())


def _part(root: ET.Element) -> ET.Element:
    for part in root.iter("PART"):
        # The body Part has SECTION children; a contents-only entry would not.
        if (part.findtext("EAR") or "").strip() == f"Pt. {PART_NUMBER}" and part.find("SECTION") is not None:
            return part
    raise ValueError(f"Part {PART_NUMBER} not found in the source")


def build(root: ET.Element) -> dict:
    """Turn the Title 16 XML into the requirements JSON structure (Part 314 only)."""
    part = _part(root)
    heading = " ".join(part.find("HD").text.split())  # "PART 314—STANDARDS FOR SAFEGUARDING ..."
    title = heading.split("—", 1)[1].strip().capitalize() if "—" in heading else heading
    items: list[dict] = [{
        "ref": PART_REF, "instrument": INSTRUMENT, "kind": "part", "number": f"Part {PART_NUMBER}",
        "parent_ref": None, "title": title, "text": "",
    }]
    for section in part.findall("SECTION"):
        sectno = " ".join(section.findtext("SECTNO", "").replace("§", "").split())
        if not re.fullmatch(rf"{PART_NUMBER}\.\d+", sectno):
            raise ValueError(f"unexpected section number {sectno!r}")
        paragraphs = [_paragraph(p) for p in section if p.tag in _TEXT_TAGS]
        items.append({
            "ref": sectno, "instrument": INSTRUMENT, "kind": "section", "number": f"§ {sectno}",
            "parent_ref": PART_REF, "title": " ".join(section.findtext("SUBJECT", "").split()).rstrip("."),
            "text": "\n".join(p for p in paragraphs if p), "status": "in_force",
        })

    attribution = (
        "Source: Code of Federal Regulations, Title 16, Part 314 (Standards for Safeguarding Customer "
        "Information), 2025 edition (revised as of 1 January 2025), Federal Trade Commission; Office of "
        "the Federal Register, National Archives and Records Administration; via govinfo.gov. A US "
        "Government work in the public domain. Reformatted for display; wording unchanged. Not the "
        "official edition: the current eCFR (https://www.ecfr.gov) and the Federal Register are "
        "authoritative, and changes made after 1 January 2025 are not included."
    )
    return {
        "framework_code": FRAMEWORK_CODE,
        "licence_name": LICENCE_NAME,
        "licence_url": LICENCE_URL,
        "attribution": attribution,
        "defaults": {INSTRUMENT: {
            "source_url": SOURCE_URL,
            "version_label": "16 CFR Part 314 (2025 edition)",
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
