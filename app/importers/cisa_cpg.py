"""Build data/requirements/cisa-cpg.json from the CISA Cross-Sector Cybersecurity Performance Goals 2.0 PDF.

Source: "Cross-Sector Cybersecurity Performance Goals, Version 2.0, December 2025" (CISA),
https://www.cisa.gov/sites/default/files/2025-12/CPG_Report_2.0_508c.pdf, saved in
``data/sources/us-cisa-cpg/``. The PDF is marked TLP:CLEAR ("Subject to standard copyright rules,
TLP:CLEAR information may be distributed without restriction"). It states no licence.

Each goal (1.A, 1.B ... 6.x) is one "section" under its function ("part": Govern, Identify, Protect,
Detect, Respond, Recover). The PDF lays every goal out as a card, so the fields are read by their
position on the page: outcome, recommended action, risk addressed, scope, NIST CSF 2.0 references,
additional NIST references, cost / impact / ease of implementation, support resources. The background
chapters, the glossary and the acknowledgments are not loaded.

Usage:
    python -m app.importers.cisa_cpg
    python -m app.importers.cisa_cpg --source path/to.pdf --out data/requirements/cisa-cpg.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "us-cisa-cpg" / "CPG_Report_2.0_508c.pdf"
DEFAULT_OUT = ROOT / "data" / "requirements" / "cisa-cpg.json"

FRAMEWORK_CODE = "US-CISA-CPG"
INSTRUMENT = "CPG 2.0"
SOURCE_URL = "https://www.cisa.gov/sites/default/files/2025-12/CPG_Report_2.0_508c.pdf"
LICENCE_NAME = "CISA publication marked TLP:CLEAR (no licence stated)"
LICENCE_URL = "https://www.cisa.gov/resources-tools/resources/cpg-report"
ATTRIBUTION = (
    "Source: CISA, Cross-Sector Cybersecurity Performance Goals, Version 2.0, December 2025, "
    "https://www.cisa.gov/cpg. The document is marked TLP:CLEAR: \"Subject to standard copyright "
    "rules, TLP:CLEAR information may be distributed without restriction.\" CISA states no licence. "
    "The background chapters, glossary and acknowledgments are not reproduced. Reformatted for "
    "display; wording unchanged. CISA's own publication is authoritative."
)

FUNCTIONS = {
    "1": "Govern", "2": "Identify", "3": "Protect", "4": "Detect", "5": "Respond", "6": "Recover",
}
FIRST_PAGE, LAST_PAGE = 13, 31  # 1-based PDF pages holding the goals (printed pages 12 to 30)

LABELS = {
    "RECOMMENDED ACTION", "RISK ADDRESSED", "SCOPE", "NIST CSF 2.0 REFERENCE(S)", "COST", "IMPACT",
    "EASE OF IMPLEMENTATION", "ADDITIONAL NIST REFERENCES", "OUTCOME", "SUPPORT RESOURCES",
}
RIGHT, SCOPE_X = 290, 185  # x where the right-hand column / the scope column start (points)
EASE_PIECES = {"EASE", "OF", "EASE OF", "I", "MPLEMENTATION", "IMPLEMENTATION"}
REQUIRED_LABELS = LABELS - {"EASE OF IMPLEMENTATION"}
RATINGS = {"Low", "Moderate", "High", "Simple", "Complex"}
_ID = re.compile(r"^\d\.[A-Z]$")
_GOAL_REF = re.compile(r"^[1-6]\.[A-Z]$")


def _fragments(page) -> list[tuple[float, float, str]]:
    found: list[tuple[float, float, str]] = []

    def visit(text, cm, tm, font_dict, font_size):
        if text.strip():
            found.append((round(tm[4]), round(tm[5]), " ".join(text.split())))

    page.extract_text(visitor_text=visit)
    return found


def _lines(frags: list[tuple[float, float, str]]) -> list[tuple[float, str]]:
    """Join fragments sharing a baseline (within 1.5 points) into lines, top to bottom."""
    lines: list[tuple[float, list[tuple[float, str]]]] = []
    for x, y, text in sorted(frags, key=lambda f: (-f[1], f[0])):
        if lines and abs(lines[-1][0] - y) <= 1.5:
            lines[-1][1].append((x, text))
        else:
            lines.append((y, [(x, text)]))
    joined = []
    for y, parts in lines:
        text = ""
        for _, t in sorted(parts):
            if t == "-":  # a lone hyphen fragment: "internet" "-" "facing" -> "internet-facing"
                text = text.rstrip() + "-"
            else:
                text += t if text.endswith("-") and not text.endswith(" -") else (" " + t if text else t)
        joined.append((y, text))
    return joined


def _paragraphs(lines: list[tuple[float, str]]) -> str:
    """Lines to text: a bigger vertical gap starts a new paragraph; a trailing hyphen joins lines."""
    out: list[str] = []
    prev_y = None
    for y, text in lines:
        if not out or (prev_y is not None and prev_y - y > 12):
            out.append(text)
        elif out[-1].endswith("-"):
            out[-1] += text
        else:
            out[-1] += " " + text
        prev_y = y
    # The PDF splits a few words across two text runs ("Safe h" + "arbor"): put them back together.
    return "\n".join(out).replace("Safe h arbor", "Safe harbor")


def _flat(lines: list[tuple[float, str]]) -> str:
    return _paragraphs(lines).replace("\n", " ")


def _nist_refs(lines: list[tuple[float, str]]) -> str:
    """'SP 800 - 53 Rev 5: AC-1, ...' lines; a line without the prefix continues the previous one."""
    out: list[str] = []
    for _, text in lines:
        text = re.sub(r"SP 800\s*-\s*(\d+) Rev (\d)\s*:", r"SP 800-\1 Rev \2:", text)
        if text.startswith("SP 800") or not out:
            out.append(text)
        elif out[-1].endswith("-"):
            out[-1] += text
        else:
            out[-1] += " " + text
    return "\n".join(out)


def _goals_on_page(page, page_no: int) -> list[dict]:
    frags = [f for f in _fragments(page) if f[1] >= 40]  # drops page numbers at the foot
    ids = [f for f in frags if f[0] < 60 and _ID.match(f[2])]
    goals: list[dict] = []
    if not ids:
        return goals
    titles = []
    for _, iy, ref in ids:
        cands = [f for f in frags if 70 <= f[0] <= 120 and abs(f[1] - iy) <= 7 and f[2].isupper()]
        if len(cands) != 1:
            raise ValueError(f"page {page_no}: goal {ref} has {len(cands)} title lines")
        titles.append(cands[0])
    order = sorted(range(len(ids)), key=lambda i: -titles[i][1])
    tops = [titles[i][1] for i in order]
    for pos, i in enumerate(order):
        top = tops[pos]
        bottom = tops[pos + 1] if pos + 1 < len(tops) else 0
        block = [f for f in frags if (bottom < f[1] <= top + 1) and f[2] not in ("–",) and f not in ids]
        labels = {f[2]: f[1] for f in block if f[2] in LABELS}
        missing = REQUIRED_LABELS - labels.keys()
        if missing:
            raise ValueError(f"page {page_no}: goal {ids[i][2]} lacks labels {sorted(missing)}")
        # "EASE OF IMPLEMENTATION" is printed in pieces on the same row as COST / IMPACT.
        block = [f for f in block if f[2] not in EASE_PIECES]
        risk_y, csf_y = labels["RISK ADDRESSED"], labels["NIST CSF 2.0 REFERENCE(S)"]
        add_y, out_y = labels["ADDITIONAL NIST REFERENCES"], labels["OUTCOME"]
        act_y, sup_y = labels["RECOMMENDED ACTION"], labels["SUPPORT RESOURCES"]
        cost_y = labels["COST"]  # on a few cards the COST row sits lower than the CSF label
        body = [f for f in block if f[2] not in LABELS and f != titles[i]]

        title_extra = [f for f in body if f[0] < 120 and f[1] > out_y and f[2].isupper()]
        title = " ".join([titles[i][2]] + [f[2] for f in sorted(title_extra, key=lambda f: -f[1])])
        body = [f for f in body if f not in title_extra]

        def pick(pred):
            return _lines([f for f in body if pred(f)])

        off = titles[i][0] - 79  # some pages are shifted sideways by a few points
        right, scope_x = RIGHT + off, SCOPE_X + off
        outcome = pick(lambda f: f[0] < right and risk_y < f[1] < out_y)
        action = pick(lambda f: f[0] >= right and cost_y < f[1] < act_y)
        risk = pick(lambda f: f[0] < scope_x and csf_y < f[1] < risk_y)
        scope = pick(lambda f: scope_x <= f[0] < right and csf_y < f[1] < risk_y)
        csf = pick(lambda f: f[0] < right and add_y < f[1] < csf_y)
        add = pick(lambda f: f[0] < right and f[1] < add_y)
        support = pick(lambda f: f[0] >= right and f[1] < sup_y)
        ratings = sorted((f for f in body if f[0] >= right and f[2] in RATINGS and sup_y < f[1] < cost_y),
                         key=lambda f: f[0])
        goals.append({
            "page": page_no, "ref": ids[i][2], "title": title,
            "outcome": _flat(outcome), "action": _paragraphs(action), "risk": _flat(risk),
            "scope": _flat(scope), "csf": _flat(csf), "nist": _nist_refs(add),
            "ratings": [f[2] for f in ratings], "support": "\n".join(t for _, t in support),
        })
    return goals


def read_goals(source: Path) -> list[dict]:
    reader = PdfReader(str(source))
    goals: list[dict] = []
    for page_no in range(FIRST_PAGE, LAST_PAGE + 1):
        goals.extend(_goals_on_page(reader.pages[page_no - 1], page_no))
    return sorted(goals, key=lambda g: g["ref"])


def _text(goal: dict) -> str:
    cost, impact, ease = goal["ratings"]
    parts = [
        f"Outcome: {goal['outcome']}",
        "Recommended action:\n" + goal["action"],
        f"Risk addressed: {goal['risk']}",
        f"Scope: {goal['scope']}",
        f"NIST CSF 2.0 reference(s): {goal['csf']}",
    ]
    if goal["nist"]:
        parts.append("Additional NIST references:\n" + goal["nist"])
    parts.append(f"Cost: {cost}. Impact: {impact}. Ease of implementation: {ease}.")
    if goal["support"]:
        parts.append("Support resources:\n" + goal["support"])
    return "\n".join(parts)


def build(goals: list[dict]) -> dict:
    items: list[dict] = []
    for digit, name in FUNCTIONS.items():
        items.append({
            "ref": f"f{digit}", "instrument": INSTRUMENT, "kind": "part", "number": digit,
            "parent_ref": None, "title": name, "text": "",
        })
    for g in goals:
        if not _GOAL_REF.match(g["ref"]) or len(g["ratings"]) != 3:
            raise ValueError(f"goal {g['ref']} is incomplete: {g}")
        items.append({
            "ref": g["ref"].lower(), "instrument": INSTRUMENT, "kind": "section", "number": g["ref"],
            "parent_ref": f"f{g['ref'][0]}", "title": g["title"],
            "text": _text(g), "status": "in_force",
        })
    return {
        "framework_code": FRAMEWORK_CODE,
        "licence_name": LICENCE_NAME,
        "licence_url": LICENCE_URL,
        "attribution": ATTRIBUTION,
        "defaults": {INSTRUMENT: {
            "source_url": SOURCE_URL,
            "version_label": "CPG 2.0 (December 2025)",
        }},
        "requirements": items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    data = build(read_goals(Path(args.source)))
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{out}: {len(data['requirements']) - len(FUNCTIONS)} goals")


if __name__ == "__main__":
    main()
