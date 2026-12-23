"""Build data/requirements/za-cybercrimes.json from the Government Gazette PDF of the Cybercrimes Act.

Source: Government Gazette No. 44651 (1 June 2021), Act No. 19 of 2020, from
https://www.gov.za/sites/default/files/gcis_document/202106/44651gon324.pdf, saved in
``data/sources/za-cybercrimes/``. The gazette alternates English and Afrikaans pages; only the
English pages (the ones headed "GOVERNMENT GAZETTE") are read. South African law has no copyright
in official legislative text (Copyright Act 98 of 1978, s 12(8)(a)).

Structure comes from the Act's own "Arrangement of Sections": chapters (kind "chapter"), Chapter 2's
parts (kind "part") and the 60 sections. The Schedule (laws amended or repealed) is kept as one
"schedule" item with its table flattened to text.

Usage:
    python -m app.importers.za_gazette
    python -m app.importers.za_gazette --source path/to.pdf --out data/requirements/za-cybercrimes.json

Then load the JSON with ``python -m app.importers.requirements --file ...``.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE = ROOT / "data" / "sources" / "za-cybercrimes" / "44651gon324.pdf"
DEFAULT_OUT = ROOT / "data" / "requirements" / "za-cybercrimes.json"

SOURCE_URL = "https://www.gov.za/sites/default/files/gcis_document/202106/44651gon324.pdf"
FRAMEWORK_CODE = "EMEA-ZA-CYBERCRIMES"
LAST_SECTION = 60

# Commencement: Proclamation No. R. 42 of 2021 (GG 45562, 30 Nov 2021) brought most of the Act into
# force on 1 Dec 2021 under s 60; no later proclamation was found (Rick, checked to Jan 2026). Sections
# it left out: Chapter 2 Part VI (20-23), ss 41-44, Chapter 5 (46-51), Chapter 6 (52) and s 54.
PROCLAMATION = "Proclamation No. R. 42 of 2021 (Government Gazette 45562, 30 November 2021)"
NOT_IN_FORCE_SECTIONS = frozenset({*range(20, 24), *range(41, 45), *range(46, 53), 54})
# Headings whose sections are all not in force.
NOT_IN_FORCE_HEADINGS = frozenset({"ch5", "ch6", "ch2-pVI"})
NOT_IN_FORCE_NOTE = (
    f"Not yet in force: {PROCLAMATION} did not commence this section and no later proclamation "
    "was found (checked to January 2026)."
)
# Sections in force except for the provisions named here.
PARTLY_IN_FORCE = {
    38: "subsection (1)(d), (e) and (f)",
    40: "subsections (3) and (4)",
}
SCHEDULE_NOTE = (
    f"{PROCLAMATION} held back the amendments to the Criminal Law (Sexual Offences and Related Matters) "
    "Amendment Act 32 of 2007 (new sections 11B, 11C, 11D and 56A(3)(c) to (e)); they are not yet in "
    "force. The rest of the Schedule is in force."
)

_JUNK = re.compile(
    r"(No\.\s*44651|GOVERNMENT GAZETTE|STAATSKOERANT|gpwonline|This gazette is also available"
    r"|Printed by and obtainable|Contact Centre Tel|Publications: Tel)",
    re.IGNORECASE,
)
_RUNNING_HEAD = re.compile(r"^(Act No\. 19 of 2020)?\s*(Cybercrimes Act, 2020)?$")
# Page furniture on the Act's first page that the PDF text puts among the contents lines.
_FURNITURE = re.compile(r"^\((English text signed by the President|Assented to [^)]*)\)$")
_PARAGRAPH_START = re.compile(r"^(\([A-Za-z0-9]{1,4}\)|[“\"]|\d{1,2}\.\s)")


def english_pages(reader) -> list[str]:
    """Text of the English pages (those with the English running head; the cover has it in mixed case)."""
    pages = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if "GOVERNMENT GAZETTE," in text:
            pages.append(text)
    return pages


def clean_page(text: str) -> list[str]:
    """Lines of one page without running heads and page numbers; ligatures and quote marks normalised.

    The margin line numbers (5, 10, 15 ...) are not part of the PDF's text, so nothing is done about them.
    """
    lines = []
    for raw in unicodedata.normalize("NFKC", text).splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line or _JUNK.search(line) or _RUNNING_HEAD.match(line) or re.fullmatch(r"\d{1,3}", line):
            continue
        if _FURNITURE.match(line):
            continue
        line = line.replace("‘‘", "“").replace("’’", "” ")
        line = re.sub(r"\s+", " ", line)  # pypdf 7 already puts a space after ’’
        line = re.sub(r"” ([,;.:)—])", r"”\1", line).strip()
        if _is_caps(line):  # small-caps headings come out as "P ROTECT"
            line = re.sub(r"\b([B-HJ-Z]) ([A-Z]{2,})\b", r"\1\2", line)
        lines.append(line)
    return lines


def read_lines(path: Path) -> list[str]:
    from pypdf import PdfReader  # imported here so the module can be read without the PDF library

    lines: list[str] = []
    for text in english_pages(PdfReader(str(path))):
        lines.extend(clean_page(text))
    return lines


def _is_caps(line: str) -> bool:
    return any(c.isalpha() for c in line) and line == line.upper()


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _sentence_case(text: str) -> str:
    text = re.sub(r",(?=[A-Za-z])", ", ", text.strip())
    return text[:1].upper() + text[1:].lower() if text else text


def parse_toc(lines: list[str]) -> tuple[list[dict], list[dict], dict[int, dict], int]:
    """Chapters, parts and section titles from "Arrangement of Sections".

    Returns (chapters, parts, sections, body_start) where sections maps number -> {title, chapter, part}
    and body_start is the index of the first line of the Act itself.
    """
    try:
        start = next(i for i, ln in enumerate(lines) if ln.upper() == "ARRANGEMENT OF SECTIONS")
    except StopIteration:
        raise ValueError("'Arrangement of Sections' not found in the English pages") from None
    end = next((i for i in range(start, len(lines)) if lines[i] == "Schedule"), None)
    if end is None:
        raise ValueError("end of 'Arrangement of Sections' (the 'Schedule' line) not found")

    chapters: list[dict] = []
    parts: list[dict] = []
    sections: dict[int, dict] = {}
    collecting = None  # what a following caps/wrapped line extends: chapter, part, section
    chapter = part = None
    last_number = None
    for line in lines[start + 1:end]:
        if line == "Sections":
            continue
        m = re.fullmatch(r"CHAPTER (\d+)", line)
        if m:
            chapter = {"number": int(m.group(1)), "title": ""}
            chapters.append(chapter)
            part = None
            collecting = "chapter"
            continue
        m = re.match(r"PART ([IVX]+):\s*(.*)$", line)
        if m and _is_caps(line):
            if chapter is None:
                raise ValueError(f"'Arrangement of Sections': part before any chapter: {line!r}")
            part = {"roman": m.group(1), "title": m.group(2), "chapter": chapter["number"]}
            parts.append(part)
            collecting = "part"
            continue
        m = re.match(r"^(\d{1,2})\.\s+(.*)$", line)
        if m and not _is_caps(line):
            if chapter is None:
                raise ValueError(f"'Arrangement of Sections': section before any chapter: {line!r}")
            number = int(m.group(1))
            sections[number] = {
                "title": m.group(2), "chapter": chapter["number"], "part": part["roman"] if part else None,
            }
            collecting = "section"
            last_number = number
            continue
        if collecting == "chapter" and _is_caps(line):
            chapter["title"] = (chapter["title"] + " " + line).strip()
        elif collecting == "part" and _is_caps(line):
            part["title"] = (part["title"] + " " + line).strip()
        elif collecting == "section" and last_number is not None and not _is_caps(line):
            sections[last_number]["title"] += " " + line
    for s in sections.values():
        s["title"] = re.sub(r"(\w)- (\w)", r"\1\2", s["title"]).strip()
    for c in chapters:
        c["title"] = _sentence_case(c["title"])
    for p in parts:
        p["title"] = _sentence_case(p["title"])

    body_start = next((i for i in range(end, len(lines)) if lines[i] == "CHAPTER 1"), None)
    if body_start is None:
        raise ValueError("start of the Act itself (second 'CHAPTER 1') not found")
    return chapters, parts, sections, body_start


def _drop_heading_tail(block: list[str], next_title: str | None) -> list[str]:
    """Remove the headings (chapter, part, section title) that print just before the next section."""
    block = list(block)
    if next_title and block and not re.search(r"[.;:,—”)]$", block[-1]):
        # The printed heading can differ slightly from the Arrangement of Sections (s 50 drops "mutual"),
        # so take the closest match of the last 1-4 lines, not only an exact one.
        want = _norm(next_title)
        best_k, best = 0, 0.0
        for k in range(1, 5):
            if len(block) > k:
                ratio = difflib.SequenceMatcher(None, _norm("".join(block[-k:])), want).ratio()
                if ratio > best:
                    best_k, best = k, ratio
        if best >= 0.75:
            block = block[:-best_k]
    while block and (_is_caps(block[-1]) or re.fullmatch(r"CHAPTER \d+", block[-1])):
        block.pop()
    return block


def _paragraphs(lines: list[str]) -> str:
    """Reflow printed lines into paragraphs: a new paragraph starts at (a), (1), a quoted term or a number."""
    out: list[str] = []
    for line in lines:
        if out and not _PARAGRAPH_START.match(line):
            if re.search(r"[A-Za-z]-$", out[-1]) and line[:1].islower():
                out[-1] = out[-1][:-1] + line
            else:
                out[-1] += " " + line
        else:
            out.append(line)
    return "\n".join(out)


def _heading_status(ref: str) -> dict:
    if ref in NOT_IN_FORCE_HEADINGS:
        return {"status": "not_in_force", "status_note": NOT_IN_FORCE_NOTE}
    return {}


def build(lines: list[str]) -> dict:
    """Turn the cleaned English lines into the requirements JSON structure."""
    chapters, parts, toc, body_start = parse_toc(lines)
    body = lines[body_start:]

    starts: dict[int, int] = {}
    expected = 1
    for i, line in enumerate(body):
        if expected <= LAST_SECTION and re.match(rf"{expected}\.\s", line):
            starts[expected] = i
            expected += 1
    if expected != LAST_SECTION + 1:
        raise ValueError(f"found section starts for 1..{expected - 1}, expected 1..{LAST_SECTION}")
    missing = set(range(1, LAST_SECTION + 1)) - set(toc)
    if missing:
        raise ValueError(f"sections missing from the arrangement of sections: {sorted(missing)}")

    items: list[dict] = []
    part_ref = {(p["chapter"], p["roman"]): f"ch{p['chapter']}-p{p['roman']}" for p in parts}
    chapter_done: set[int] = set()
    part_done: set[str] = set()

    schedule_text = None
    for n in range(1, LAST_SECTION + 1):
        info = toc[n]
        if info["chapter"] not in chapter_done:
            chapter_done.add(info["chapter"])
            c = next(c for c in chapters if c["number"] == info["chapter"])
            items.append({
                "ref": f"ch{c['number']}", "instrument": "Act", "kind": "chapter", "number": str(c["number"]),
                "parent_ref": None, "title": c["title"], "text": "",
                **_heading_status(f"ch{c['number']}"),
            })
        parent = f"ch{info['chapter']}"
        if info["part"]:
            pref = part_ref[(info["chapter"], info["part"])]
            if pref not in part_done:
                part_done.add(pref)
                p = next(p for p in parts if p["chapter"] == info["chapter"] and p["roman"] == info["part"])
                items.append({
                    "ref": pref, "instrument": "Act", "kind": "part", "number": p["roman"],
                    "parent_ref": parent, "title": p["title"], "text": "",
                    **_heading_status(pref),
                })
            parent = pref

        lo = starts[n]
        hi = starts.get(n + 1, len(body))
        block = list(body[lo:hi])
        block[0] = re.sub(rf"^{n}\.\s+", "", block[0])
        if n == LAST_SECTION:
            cut = next((i for i, ln in enumerate(block) if re.fullmatch(r"(?i)schedule", ln)), None)
            if cut is not None:
                schedule_text = _paragraphs(block[cut + 1:])
                # The table heading loses spaces in the PDF text ("REPEALEDO RAMENDED" on pypdf 6,
                # "REPEALEDOR AMENDED" on pypdf 7).
                schedule_text = re.sub(r"LAWS REPEALED ?O ?R ?AMENDED", "LAWS REPEALED OR AMENDED", schedule_text, count=1)
                block = block[:cut]
        else:
            block = _drop_heading_tail(block, toc[n + 1]["title"])
        if n in NOT_IN_FORCE_SECTIONS:
            status, note = "not_in_force", NOT_IN_FORCE_NOTE
        elif n in PARTLY_IN_FORCE:
            status = "in_force"
            note = (f"In force from 1 December 2021 except {PARTLY_IN_FORCE[n]}, which "
                    f"{PROCLAMATION} did not commence.")
        elif n == 58:
            status, note = "in_force", "In force from 1 December 2021, except the Schedule amendments noted there."
        else:
            status, note = "in_force", None
        items.append({
            "ref": f"s{n}", "instrument": "Act", "kind": "section", "number": str(n),
            "parent_ref": parent, "title": info["title"], "text": _paragraphs(block),
            "status": status, "status_note": note,
        })

    if schedule_text:
        items.append({
            "ref": "schedule", "instrument": "Act", "kind": "schedule", "number": None,
            "parent_ref": None, "title": "Schedule: laws repealed or amended", "text": schedule_text,
            "status": "in_force", "status_note": SCHEDULE_NOTE,
        })

    attribution = (
        "Source: Cybercrimes Act 19 of 2020, Government Gazette No. 44651, 1 June 2021 (English text signed "
        f"by the President), {SOURCE_URL}. South African law has no copyright in official legislative text "
        "(Copyright Act 98 of 1978, s 12(8)(a)). Text read from the English pages of the gazette PDF; line "
        "numbers, page headers and line-break hyphens removed, and the Schedule table flattened to text. "
        f"The gazette is authoritative. Commencement flags follow {PROCLAMATION}; no later proclamation "
        "was found (checked to January 2026). The list comes from secondary sources, not from the "
        "proclamation text itself: confirm commencement before relying on it."
    )
    return {
        "framework_code": FRAMEWORK_CODE,
        "framework": {
            "name": "South Africa Cybercrimes Act 19 of 2020",
            "category": "framework",
            "description": "Act 19 of 2020: offences relating to cybercrime and malicious communications, "
                           "investigative powers, jurisdiction, mutual assistance and reporting duties.",
            "publisher": "Government of South Africa (Government Gazette No. 44651)",
            "source_url": SOURCE_URL,
        },
        "licence_name": "No copyright in official legislative text (Copyright Act 98 of 1978, s 12(8)(a))",
        "licence_url": None,
        "attribution": attribution,
        "defaults": {"Act": {
            "source_url": SOURCE_URL,
            "version_label": "Cybercrimes Act 19 of 2020 (Government Gazette 44651, 1 June 2021)",
        }},
        "requirements": items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    data = build(read_lines(Path(args.source)))
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    items = data["requirements"]
    count = lambda kind: sum(1 for r in items if r["kind"] == kind)  # noqa: E731
    print(f"{out}: {count('chapter')} chapters, {count('part')} parts, {count('section')} sections, "
          f"{count('schedule')} schedule")


if __name__ == "__main__":
    main()
