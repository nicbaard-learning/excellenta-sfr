"""Frameworks we plan to load full provision text for.

TARGET_FRAMEWORKS is the original list of nine; they are all loaded or held,
and the pages no longer show it (build_progress is kept for tests/reference).
The /framework-progress page lists every framework with text loaded (rows in
framework_requirements) and HELD_FRAMEWORKS, the ones we cannot add yet.
Codes must match frameworks.code.
"""

from __future__ import annotations

# (code, short label shown on the progress card)
TARGET_FRAMEWORKS: list[tuple[str, str]] = [
    ("EMEA-ZA", "POPIA"),
    ("EU-GDPR", "GDPR"),
    ("ISO27001", "ISO 27001"),
    ("NIST-CSF", "NIST CSF"),
    # From SCF 2026.3 this framework is the UK DPA 2018 (FDI emea-gbr-dpa-2018).
    ("EMEA-UK-DPA", "UK DPA (2018)"),
    ("COBIT", "COBIT"),
    ("EU-DORA", "DORA"),
    ("EMEA-UK-CYBER-ESSENTIALS", "Cyber Essentials"),
    ("OWASP-Top10", "OWASP Top 10"),
]


def build_progress(frameworks: list[dict], requirement_counts: dict[int, int]) -> dict:
    """Progress of the target list.

    `frameworks` are dicts with at least id, code and name. Returns
    {"items": [...], "done": n, "total": n, "percent": int}; each item has
    code, label, id (None if the code isn't in the database), name,
    provisions and done.
    """
    by_code = {fw["code"]: fw for fw in frameworks}
    items = []
    for code, label in TARGET_FRAMEWORKS:
        fw = by_code.get(code)
        provisions = requirement_counts.get(fw["id"], 0) if fw else 0
        items.append({
            "code": code,
            "label": label,
            "id": fw["id"] if fw else None,
            "name": fw["name"] if fw else None,
            "provisions": provisions,
            "done": provisions > 0,
        })
    done = sum(1 for i in items if i["done"])
    total = len(items)
    return {
        "items": items,
        "done": done,
        "total": total,
        "percent": round(100 * done / total) if total else 0,
    }


# Frameworks we looked into but cannot add text for yet. Once a framework's
# text is loaded it shows under Done by itself; delete it from this list then.
HELD_STATUSES: dict[str, str] = {
    "permission": "Needs permission or licence",
    "paid": "Paid licence",
    "parked": "Parked",
}

# (code, label, status, reason, who to ask)
HELD_FRAMEWORKS: list[tuple[str, str, str, str, str]] = [
    ("ISO27001", "ISO 27001 / 27002", "permission",
     "Excellenta's ISO licence does not cover showing the text on SFR; a separate written licence is needed.",
     "ISO (copyright@iso.org) or SABS"),
    ("COBIT", "COBIT 2019", "paid", "Paid ISACA licence.", "ISACA"),
    ("PCI-DSS", "PCI DSS", "permission",
     "PCI SSC owns the copyright; a material licence agreement is needed.", "PCI SSC"),
    ("CIS-CSC", "CIS Controls v8.1", "permission",
     "CC BY-NC-ND 4.0: non-commercial only; CIS approval needed for commercial use.", "CIS"),
    ("TOGAF-10", "TOGAF 10", "permission",
     "Framework row only; licence not yet checked.", "The Open Group"),
    ("SABSA", "SABSA", "permission",
     "Framework row only; licence not yet checked.", "SABSA Institute"),
    ("CR-CMM", "Cyber Resilience Capability Maturity Model", "permission",
     "Owned by High Value Target; no licence found.", "contact@cr-cmm.org"),
    ("ITIL", "ITIL", "parked",
     "Not an SCF framework; PeopleCert/Axelos copyright.", "PeopleCert"),
]


def build_progress_page(frameworks: list[dict], requirement_counts: dict[int, int]) -> dict:
    """Everything the framework text progress page shows.

    done: every framework with text loaded.
    held_groups: HELD_FRAMEWORKS without text yet, grouped by status.
    """
    by_code = {fw["code"]: fw for fw in frameworks}
    done = [
        {"id": fw["id"], "code": fw["code"], "name": fw["name"],
         "provisions": requirement_counts[fw["id"]]}
        for fw in frameworks if requirement_counts.get(fw["id"], 0) > 0
    ]
    done.sort(key=lambda d: d["name"].lower())
    done_codes = {d["code"] for d in done}
    groups: dict[str, list[dict]] = {k: [] for k in HELD_STATUSES}
    for code, label, status, reason, who in HELD_FRAMEWORKS:
        if code in done_codes:
            continue
        fw = by_code.get(code)
        groups[status].append({
            "code": code, "label": label, "reason": reason, "who": who,
            "id": fw["id"] if fw else None,
        })
    return {
        "done": done,
        "held_groups": [(HELD_STATUSES[k], groups[k]) for k in HELD_STATUSES if groups[k]],
    }
