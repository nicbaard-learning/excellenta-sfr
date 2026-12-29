"""Build data/requirements/hipaa-security-rule.json from the govinfo XML of 45 CFR Part 164.

Source: CFR-2024-title45-vol2-part164.xml (Code of Federal Regulations, Title 45, Volume 2, 2024
edition, as at 1 October 2024) from https://www.govinfo.gov/content/pkg/CFR-2024-title45-vol2/xml/,
saved in ``data/sources/hipaa/``. The CFR is a US Government work in the public domain.

Only Subpart C (Security Standards for the Protection of Electronic Protected Health Information,
sections 164.302 to 164.318) is loaded: one "part" heading and one "section" per CFR section, the
text being the section's paragraphs one per line. Appendix A (the standards matrix, a table) is not
loaded.

Usage:
    python -m app.importers.hipaa
    python -m app.importers.hipaa --source path/to.xml --out data/requirements/hipaa-security-rule.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET  # nosec B405 - our own saved government file, not user input
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "hipaa" / "CFR-2024-title45-vol2-part164.xml"
DEFAULT_OUT = ROOT / "data" / "requirements" / "hipaa-security-rule.json"

FRAMEWORK_CODE = "US-HIPAA-SECURITY-RULE-NIST-SP-800-66-R2"
SOURCE_URL = "https://www.govinfo.gov/content/pkg/CFR-2024-title45-vol2/xml/CFR-2024-title45-vol2-part164.xml"
LICENCE_NAME = "US Government work (Code of Federal Regulations); public domain"
LICENCE_URL = "https://www.govinfo.gov/about/policies"
PART_REF = "subpart-c"

# The Federal Register prints "(1)" in italics after a "$" in a few paragraphs: "$(1)" -> "(1)".
_DOLLAR_PAREN = re.compile(r"\$\(\s*(\S+?)\s*\)")


def _paragraph(p: ET.Element) -> str:
    text = " ".join("".join(p.itertext()).split())
    return _DOLLAR_PAREN.sub(r"(\1)", text)


def _subpart_c(root: ET.Element) -> ET.Element:
    for sub in root.iter("SUBPART"):
        head = sub.find("HD")
        # The table of contents has a Subpart C entry too, but only the body one has SECTION children.
        if head is not None and (head.text or "").startswith("Subpart C") and sub.find("SECTION") is not None:
            return sub
    raise ValueError("Subpart C not found in the source")


def build(root: ET.Element) -> dict:
    """Turn the Part 164 XML into the requirements JSON structure (Subpart C only)."""
    sub = _subpart_c(root)
    heading = " ".join(sub.find("HD").text.split())  # "Subpart C—Security Standards for ..."
    title = heading.split("—", 1)[1].strip() if "—" in heading else heading
    items: list[dict] = [{
        "ref": PART_REF, "instrument": "Security Rule", "kind": "part", "number": "Subpart C",
        "parent_ref": None, "title": title, "text": "",
    }]
    for section in sub.findall("SECTION"):
        sectno = " ".join(section.findtext("SECTNO", "").replace("§", "").split())
        if not re.fullmatch(r"164\.\d{3}", sectno):
            raise ValueError(f"unexpected section number {sectno!r}")
        paragraphs = [_paragraph(p) for p in section.findall("P")]
        items.append({
            "ref": sectno, "instrument": "Security Rule", "kind": "section", "number": f"§ {sectno}",
            "parent_ref": PART_REF, "title": " ".join(section.findtext("SUBJECT", "").split()).rstrip("."),
            "text": "\n".join(p for p in paragraphs if p), "status": "in_force",
        })

    date = root.findtext("./FDSYS/DATE", "").strip()
    attribution = (
        "Source: Code of Federal Regulations, Title 45, Part 164, Subpart C (Security Standards for "
        "the Protection of Electronic Protected Health Information), 2024 edition (revised as at "
        f"{date or '1 October 2024'}), U.S. Government Publishing Office, govinfo.gov. A US Government "
        "work in the public domain. Appendix A (standards matrix) is not reproduced. Reformatted for "
        "display; wording unchanged. Not the official edition: the current eCFR "
        "(https://www.ecfr.gov) and the Federal Register are authoritative."
    )
    return {
        "framework_code": FRAMEWORK_CODE,
        "licence_name": LICENCE_NAME,
        "licence_url": LICENCE_URL,
        "attribution": attribution,
        "defaults": {"Security Rule": {
            "source_url": SOURCE_URL,
            "version_label": "45 CFR Part 164 Subpart C (2024 edition)",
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
