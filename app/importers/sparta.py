"""Build data/requirements/sparta.json from the SPARTA STIX 2.1 bundle (The Aerospace Corporation).

Source: the STIX 2.1 JSON from https://sparta.aerospace.org/download/STIX?f=latest, saved in
``data/sources/sparta/sparta-stix.json`` (the downloader cannot verify that host's certificate, so
it is saved from a browser).

Structure: each tactic becomes a "part" heading; each technique and sub-technique (attack-pattern
with an id like REC-0001 / REC-0001.01) becomes a "section" under its tactic / technique, in
SPARTA's order; the countermeasures (course-of-action, id CM0001) sit under a "Countermeasures"
heading. Not copied: the SV-* threat records (attack-patterns that only carry a list of threat
ids), indicators (detection patterns), relationships, references and risk scores, and the 178
course-of-action records without a CMnnnn id: 177 are MITRE D3FEND techniques (they carry
x_d3fend_tactics and a D3FEND external reference, e.g. D3-HD) that SPARTA's export includes, not
SPARTA's own countermeasures; the other one is the placeholder "CM-NA" ("Countermeasure Not
Identified", "No Applicable Countermeasures").

Usage:
    python -m app.importers.sparta
    python -m app.importers.sparta --source path/to.json --out data/requirements/sparta.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "sparta" / "sparta-stix.json"
DEFAULT_OUT = ROOT / "data" / "requirements" / "sparta.json"

SOURCE_URL = "https://sparta.aerospace.org/"
LICENCE_NAME = "SPARTA Terms of Service v1.1 (royalty-free licence incl. commercial use; credit and notice required)"
LICENCE_URL = "https://sparta.aerospace.org/v1.1/terms-of-service"

# SPARTA tactic order, by technique id prefix.
TACTIC_PREFIXES = ["REC", "RD", "IA", "EX", "PER", "DE", "LM", "EXF", "IMP"]

_TECHNIQUE_ID = re.compile(r"^([A-Z]+)-(\d{4})(?:\.(\d{2}))?$")
_COUNTERMEASURE_ID = re.compile(r"^CM\d{4}$")

COUNTERMEASURES_REF = "countermeasures"

_PHASES = (
    ("pre_operations_gov", "Pre-operations (government)"),
    ("pre_operations_dev", "Pre-operations (developer)"),
    ("sustain_gov", "Sustainment (government)"),
    ("sustain_dev", "Sustainment (developer)"),
)


def _slug(prefix: str) -> str:
    return f"tactic-{prefix.lower()}"


def _technique_text(obj: dict) -> str:
    return (obj.get("description") or "").strip()


def _countermeasure_text(obj: dict) -> str:
    blocks = [(obj.get("description") or "").strip()]
    values = {key: (obj.get(key) or "").strip() for key, _ in _PHASES}
    if values["sustain_gov"] and values["sustain_gov"] == values["sustain_dev"]:
        # SPARTA repeats one paragraph for both sustainment roles: print it once.
        labels = {key: label for key, label in _PHASES if key != "sustain_dev"}
        labels["sustain_gov"] = "Sustainment (government and developer)"
    else:
        labels = dict(_PHASES)
    for key, label in labels.items():
        if values[key]:
            blocks.append(f"{label}: {values[key]}")
    return "\n\n".join(b for b in blocks if b)


def build(bundle: dict) -> dict:
    """Turn the STIX bundle into the requirements JSON structure."""
    objects = bundle["objects"]
    collection = next(o for o in objects if o["type"] == "x-sparta-collection")
    version = collection["x_sparta_version"]
    exported = collection["modified"][:10]

    tactic_names: dict[str, str] = {}
    techniques: list[tuple[tuple[str, int, int], str, dict]] = []
    for obj in objects:
        if obj["type"] != "attack-pattern":
            continue
        m = _TECHNIQUE_ID.match(obj.get("x_mitre_id", ""))
        if not m:
            continue  # SV-* threat records
        prefix, number, sub = m.group(1), int(m.group(2)), int(m.group(3) or 0)
        if prefix not in TACTIC_PREFIXES:
            raise ValueError(f"technique {obj['x_mitre_id']} has an unknown tactic prefix")
        phases = obj.get("kill_chain_phases") or []
        if len(phases) != 1:
            raise ValueError(f"technique {obj['x_mitre_id']} has {len(phases)} tactics, expected 1")
        name = phases[0]["phase_name"]
        if tactic_names.setdefault(prefix, name) != name:
            raise ValueError(f"tactic prefix {prefix} maps to both {tactic_names[prefix]!r} and {name!r}")
        techniques.append(((TACTIC_PREFIXES.index(prefix), number, sub), prefix, obj))
    techniques.sort(key=lambda t: t[0])

    items: list[dict] = []
    for prefix in TACTIC_PREFIXES:
        if prefix not in tactic_names:
            continue
        items.append({
            "ref": _slug(prefix), "instrument": "Techniques", "kind": "part", "number": prefix,
            "parent_ref": None, "title": tactic_names[prefix], "text": "",
        })
    for _, prefix, obj in techniques:
        ident = obj["x_mitre_id"]
        parent = ident.split(".")[0] if "." in ident else _slug(prefix)
        items.append({
            "ref": ident, "instrument": "Techniques", "kind": "section", "number": ident,
            "parent_ref": parent, "title": obj["name"], "text": _technique_text(obj),
            "status": "in_force", "status_note": None,
        })

    counters = sorted(
        (o for o in objects if o["type"] == "course-of-action" and _COUNTERMEASURE_ID.match(o.get("x_mitre_id", ""))),
        key=lambda o: o["x_mitre_id"],
    )
    if counters:
        items.append({
            "ref": COUNTERMEASURES_REF, "instrument": "Countermeasures", "kind": "part", "number": None,
            "parent_ref": None, "title": "Countermeasures", "text": "",
        })
    for obj in counters:
        ident = obj["x_mitre_id"]
        items.append({
            "ref": ident, "instrument": "Countermeasures", "kind": "section", "number": ident,
            "parent_ref": COUNTERMEASURES_REF, "title": obj["name"], "text": _countermeasure_text(obj),
            "status": "in_force", "status_note": None,
        })

    attribution = (
        f"SPARTA (Space Attack Research & Tactic Analysis) {version}, https://sparta.aerospace.org/. "
        "The Aerospace Corporation. This work is reproduced and distributed with the permission of "
        "The Aerospace Corporation. Licence, quoted in extracts from the SPARTA Terms of Service "
        f"({LICENCE_URL}): \"The Aerospace Corporation hereby grants you a non-exclusive, royalty-free "
        "license to use SPARTA\" ... \"for research, development, and commercial purposes.\" ... "
        "\"Any copy you make for such purposes is authorized\" ... \"provided that you reproduce "
        "Aerospace's copyright designation and this license in any such copy.\" The ATT&CK-derived "
        "portion carries this notice (from the same page): \"This project makes use of the MITRE "
        "ATT&CK ®.\" \"©2022 The MITRE Corporation.\" \"This work is reproduced and distributed with "
        "the permission of The MITRE Corporation.\" That portion is licensed under the Apache License, "
        "Version 2.0 (the terms page points to "
        "https://raw.githubusercontent.com/mitre-attack/attack-website/master/NOTICE.txt; "
        "ATT&CK Terms of Use: https://attack.mitre.org/resources/terms-of-use/). "
        f"Data from SPARTA's STIX 2.1 export of {exported}; the SPARTA text is reformatted for display "
        "and its wording is unchanged. "
        "Not endorsed by The Aerospace Corporation or MITRE. The version published by Aerospace is authoritative."
    )
    return {
        "framework_code": "SPARTA",
        "licence_name": LICENCE_NAME,
        "licence_url": LICENCE_URL,
        "attribution": attribution,
        "defaults": {
            "Techniques": {"source_url": SOURCE_URL, "version_label": f"SPARTA {version}"},
            "Countermeasures": {"source_url": SOURCE_URL, "version_label": f"SPARTA {version}"},
        },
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
    tactics = sum(1 for r in items if r["kind"] == "part" and r["instrument"] == "Techniques")
    techs = sum(1 for r in items if r["instrument"] == "Techniques" and r["kind"] == "section")
    cms = sum(1 for r in items if r["instrument"] == "Countermeasures" and r["kind"] == "section")
    print(f"{out}: {tactics} tactics, {techs} techniques and sub-techniques, {cms} countermeasures")


if __name__ == "__main__":
    main()
