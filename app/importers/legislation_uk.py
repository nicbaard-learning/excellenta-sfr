"""Turn a legislation.gov.uk XML file into a framework text file (data/requirements/*.json).

legislation.gov.uk publishes UK Acts as XML ("<act url>/data.xml"). Save the
whole Act under ``data/sources/<name>/`` (not in git) and run this module to
write the JSON file the requirements importer loads. The text is the revised
version the site shows: amendments already applied, repealed provisions kept
as "repealed" entries with no text, provisions not yet in force marked
"not_in_force". The wording is copied as is; only the layout changes
(one plain-text block per section or schedule paragraph, sub-paragraphs on
their own lines).

Usage (from the repository root):
    python -m app.importers.legislation_uk dpa     (or: nis, gdpr)
then load it:
    python -m app.importers.requirements --file data/requirements/uk-dpa.json
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET  # nosec B405 - offline importer, parses a file Nic saved from legislation.gov.uk

from app.importers.requirements import REQUIREMENTS_DIR

SOURCES_DIR = REQUIREMENTS_DIR.parent / "sources"
INDENT = "    "

ACTS: dict[str, dict] = {
    "dpa": {
        "xml": "uk-dpa/dpa-2018.xml",
        "out": "uk-dpa.json",
        "framework_code": "EMEA-UK-DPA",
        "instrument": "Act",
        "source_url": "https://www.legislation.gov.uk/ukpga/2018/12",
        "downloaded": "2026-12-01",
        "title": "Data Protection Act 2018 (c. 12)",
        "licence_name": "Open Government Licence v3.0",
        "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
    },
    # Not an SCF column (SCF only has EU NIS2): the requirements importer creates the row.
    "nis": {
        "xml": "uk-nis/uksi-2018-506.xml",
        "out": "uk-nis.json",
        "framework_code": "EMEA-UK-NIS",
        "instrument": "Regulations",
        "source_url": "https://www.legislation.gov.uk/uksi/2018/506",
        "downloaded": "2026-12-23",
        "title": "The Network and Information Systems Regulations 2018 (SI 2018/506)",
        "licence_name": "Open Government Licence v3.0",
        "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
        "framework": {
            "name": "UK Network and Information Systems Regulations 2018 (NIS Regulations)",
            "category": "framework",
            "description": "SI 2018/506: security of network and information systems for operators of essential services and digital service providers in the UK.",
            "publisher": "UK Government (legislation.gov.uk)",
            "source_url": "https://www.legislation.gov.uk/uksi/2018/506",
        },
    },
    # Not an SCF column (SCF maps the EU GDPR only): the requirements importer creates the row.
    # Articles and annexes only; the recitals in the preamble are not loaded.
    "gdpr": {
        "xml": "uk-gdpr/eur-2016-679.xml",
        "out": "uk-gdpr.json",
        "framework_code": "EMEA-UK-GDPR",
        "instrument": "Regulation",
        "source_url": "https://www.legislation.gov.uk/eur/2016/679",
        "downloaded": "2026-12-28",
        "title": "UK General Data Protection Regulation (retained Regulation (EU) 2016/679, as amended)",
        "licence_name": "Open Government Licence v3.0",
        "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
        "extra_credit": (
            " The original EU text is reusable under Commission Decision 2011/833/EU "
            "(https://eur-lex.europa.eu/eli/dec/2011/833/oj)."
        ),
        "framework": {
            "name": "UK GDPR (United Kingdom General Data Protection Regulation)",
            "category": "framework",
            "description": "Regulation (EU) 2016/679 as retained in UK law and amended (including by the Data (Use and Access) Act 2025): UK personal data protection rules.",
            "publisher": "UK Government (legislation.gov.uk)",
            "source_url": "https://www.legislation.gov.uk/eur/2016/679",
        },
    },
}

# Elements that carry no legal text of their own.
_SKIP = {"CommentaryRef", "FootnoteRef", "Pnumber", "Number", "Title", "TitleBlock", "Reference", "Footnotes"}
_DOTS = re.compile(r"^[\s.…]*$")  # ". . . . ." marks a repealed provision


def _tag(el: ET.Element) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def inline_text(el: ET.Element) -> str:
    """All the text inside an element, change markup (Addition, Substitution...) flattened."""
    parts: list[str] = []

    def walk(node: ET.Element) -> None:
        if node.text:
            parts.append(node.text)
        for child in node:
            if _tag(child) not in ("CommentaryRef", "FootnoteRef"):
                walk(child)
            if child.tail:
                parts.append(child.tail)

    walk(el)
    return _clean("".join(parts))


def _number_label(el: ET.Element) -> str:
    pn = next((c for c in el if _tag(c) == "Pnumber"), None)
    return inline_text(pn) if pn is not None else ""


def _render_table(table: ET.Element, indent: str) -> list[str]:
    lines = []
    for row in table.iter():
        if _tag(row) == "tr":
            cells = [inline_text(c) for c in row if _tag(c) in ("td", "th")]
            if any(cells):
                lines.append(indent + " | ".join(cells))
    return lines


def render(el: ET.Element, indent: str = "") -> list[str]:
    """Plain-text lines for the content of a paragraph-like element."""
    lines: list[str] = []
    for child in el:
        tag = _tag(child)
        if tag in _SKIP:
            continue
        if tag in ("P2", "P3", "P4", "P5", "P6", "P7"):
            label = _number_label(child)
            body = render(child, indent + INDENT)
            prefix = f"{indent}({label}) " if label else indent
            if body and not body[0].startswith(indent + INDENT + "("):
                first = body[0][len(indent + INDENT):]
                lines.append(prefix + first)
                lines.extend(body[1:])
            else:
                lines.append(prefix.rstrip())
                lines.extend(body)
        elif tag == "Text":
            text = inline_text(child)
            if text:
                lines.append(indent + text)
        elif tag in ("UnorderedList", "OrderedList"):
            for item in child:
                if _tag(item) == "ListItem":
                    text = _clean(" ".join(inline_text(p) for p in item.iter() if _tag(p) == "Text"))
                    if text:
                        lines.append(f"{indent}- {text}")
        elif tag == "Tabular":
            lines.extend(_render_table(child, indent))
        elif tag in ("BlockAmendment", "BlockText", "Quotation"):
            lines.extend(render(child, indent + INDENT))
        elif tag in ("P1", "P1group", "Pblock", "PsubBlock"):
            lines.extend(render(child, indent))
        else:
            # Para, P1para, P2para ... and anything else: look inside.
            inner = render(child, indent)
            if inner:
                lines.extend(inner)
            else:
                text = inline_text(child)
                if text:
                    lines.append(indent + text)
    return lines


def _is_repealed(lines: list[str]) -> bool:
    return all(_DOTS.match(re.sub(r"^\s*\([^)]*\)\s*", "", line)) for line in lines)


def _status(el: ET.Element, lines: list[str]) -> tuple[str, str | None]:
    if el.attrib.get("Status") == "Prospective" or el.attrib.get("Match") == "false":
        return "not_in_force", "Not yet in force (prospective) in this version of the text."
    if not lines or _is_repealed(lines):
        return "repealed", "Repealed or omitted; the Act keeps the number."
    return "in_force", None


def _first(el: ET.Element, tag: str) -> ET.Element | None:
    return next((c for c in el if _tag(c) == tag), None)


def _heading_title(el: ET.Element) -> str:
    t = _first(el, "Title")
    if t is None:
        tb = _first(el, "TitleBlock")
        t = _first(tb, "Title") if tb is not None else None
    return inline_text(t) if t is not None else ""


def _num(el: ET.Element, fallback: int) -> str:
    n = _first(el, "Number")
    # "SCHEDULE 1", "SCHEDULE A1" (added later), "PART 4A", "CHAPTER 2"
    m = re.search(r"(?:schedule|annex|part|chapter|section)\s+([0-9A-Za-z]+)", inline_text(n) if n is not None else "", re.I)
    return m.group(1) if m else str(fallback)


def build_requirements(root: ET.Element, act: dict) -> list[dict]:
    """Parts, chapters, schedules, sections and schedule paragraphs in document order."""
    instrument = act["instrument"]
    items: list[dict] = []

    def provision(p1: ET.Element, group_title: str, parent: str | None) -> None:
        uri = p1.attrib.get("DocumentURI", "")
        m_sec = re.search(r"/section/(\w+)$", uri)
        m_reg = re.search(r"/regulation/(\w+)$", uri)  # statutory instruments
        m_par = re.search(r"/schedule/(\w+)/paragraph/(\w+)$", uri)
        m_art = re.search(r"/article/(\w+)\.?$", uri)  # retained EU law (UK GDPR); one address ends in "12A."
        m_ann = re.search(r"/annex/(\w+)/(\w+)$", uri)
        if m_sec:
            number, ref, kind = m_sec.group(1), f"s{m_sec.group(1)}", "section"
        elif m_reg:
            number, ref, kind = m_reg.group(1), f"r{m_reg.group(1)}", "regulation"
        elif m_art:
            number, ref, kind = m_art.group(1), f"art{m_art.group(1)}", "article"
        elif m_par:
            number, ref, kind = None, f"sch{m_par.group(1)}-p{m_par.group(2)}", "schedule"
            label = m_par.group(2)
        elif m_ann:
            number, ref, kind = None, f"annex{m_ann.group(1)}-p{m_ann.group(2)}", "schedule"
            label = m_ann.group(2)
        else:
            raise ValueError(f"unexpected provision address: {uri!r}")
        lines = render(_first(p1, "P1para") if _first(p1, "P1para") is not None else p1)
        status, note = _status(p1, lines)
        title = group_title or None
        if kind == "schedule":
            title = f"Paragraph {label}" + (f": {group_title}" if group_title else "")
        items.append({
            "ref": ref, "instrument": instrument, "kind": kind, "number": number,
            "parent_ref": parent, "title": title,
            "text": "\n".join(lines) if status != "repealed" else None,
            "status": status, "status_note": note,
            "source_url": uri.replace("http://", "https://"),
        })

    def walk(node: ET.Element, parent: str | None, prefix: str, group_title: str = "") -> None:
        counters = {"part": 0, "chapter": 0, "sec": 0}
        for ch in node:
            tag = _tag(ch)
            if tag in ("Part", "Chapter", "EUChapter", "EUSection"):
                # UK GDPR: chapters hold sections (shown as "part" rows) which hold articles.
                key = {"EUChapter": "chapter", "EUSection": "sec"}.get(tag, tag.lower())
                kind = "part" if key == "sec" else key
                counters[key] += 1
                number = _num(ch, counters[key])
                ref = f"{prefix}{key}{number}"
                items.append({
                    "ref": ref, "instrument": instrument, "kind": kind, "number": number,
                    "title": _heading_title(ch), "parent_ref": parent,
                })
                walk(ch, ref, ref + "-" if prefix == "" else prefix, "")
            elif tag == "Schedule":
                number = _num(ch, len(items))
                is_annex = "/annex/" in ch.attrib.get("DocumentURI", "")
                word, stem = ("Annex", "annex") if is_annex else ("Schedule", "sch")
                ref = f"{stem}{number}"
                title = _heading_title(ch)
                items.append({
                    "ref": ref, "instrument": instrument, "kind": "part", "number": None,
                    "title": f"{word} {number}" + (f": {title}" if title else ""),
                })
                walk(ch, ref, f"{stem}{number}-")
            elif tag == "P1group":
                walk(ch, parent, prefix, _heading_title(ch))
            elif tag == "P1":
                provision(ch, group_title, parent)
            elif tag in ("Body", "Schedules", "ScheduleBody", "Pblock", "PsubBlock", "Primary", "Secondary", "EUBody"):
                walk(ch, parent, prefix, group_title)

    primary = next((e for e in root if _tag(e) in ("Primary", "Secondary", "EURetained")), None)
    if primary is None:
        raise ValueError("no <Primary>, <Secondary> or <EURetained> element: not a legislation.gov.uk Act or SI file")
    walk(primary, None, "")
    return items


def _modified(xml_text: str) -> str:
    m = re.search(r"<dc:modified>([^<]+)</dc:modified>", xml_text)
    return m.group(1) if m else "unknown date"


def build_file(xml_text: str, act: dict) -> dict:
    root = ET.fromstring(xml_text)  # nosec B314 - trusted local source file, never request input
    requirements = build_requirements(root, act)
    modified = _modified(xml_text)
    downloaded = act["downloaded"]
    extra = {"framework": act["framework"]} if act.get("framework") else {}
    return {
        "framework_code": act["framework_code"],
        **extra,
        "licence_name": act["licence_name"],
        "licence_url": act["licence_url"],
        "attribution": (
            f"{act['title']}, © Crown copyright. Source: legislation.gov.uk, {act['source_url']}, "
            f"revised text last modified {modified}, downloaded {downloaded}. Contains public sector "
            f"information licensed under the Open Government Licence v3.0 ({act['licence_url']}). "
            "Reformatted for display; the legal text is unchanged. The revised text on "
            "legislation.gov.uk is not the authoritative version."
            + act.get("extra_credit", "")
        ),
        "defaults": {
            act["instrument"]: {
                "source_url": act["source_url"],
                "version_label": f"legislation.gov.uk revised text, last modified {modified}",
            }
        },
        "requirements": requirements,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a framework text file from a legislation.gov.uk XML file.")
    parser.add_argument("act", choices=sorted(ACTS))
    args = parser.parse_args()

    act = ACTS[args.act]
    xml_text = (SOURCES_DIR / act["xml"]).read_text(encoding="utf-8")
    data = build_file(xml_text, act)
    out = REQUIREMENTS_DIR / act["out"]
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    kinds: dict[str, int] = {}
    statuses: dict[str, int] = {}
    for item in data["requirements"]:
        kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
        s = item.get("status", "in_force")
        statuses[s] = statuses.get(s, 0) + 1
    print(f"Wrote {out} ({', '.join(f'{n} {k}' for k, n in kinds.items())}; {statuses})")


if __name__ == "__main__":
    main()
