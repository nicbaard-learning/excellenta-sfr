"""COPPA Rule builder: govinfo CFR XML (16 CFR Part 312) -> requirement JSON."""

import json
import xml.etree.ElementTree as ET  # nosec B405 - test fixtures

import pytest

from app.importers import coppa
from app.importers.requirements import REQUIREMENTS_DIR, _validate

SAMPLE = ET.fromstring("""<CFRDOC><PART><EAR>Pt. 311</EAR><HD>PART 311—OTHER</HD>
 <SECTION><SECTNO>§ 311.1</SECTNO><SUBJECT>Not this one.</SUBJECT><P>No.</P></SECTION></PART>
<PART><EAR>Pt. 312</EAR><HD SOURCE="HED">PART 312—CHILDREN'S ONLINE PRIVACY PROTECTION RULE</HD>
 <CONTENTS><SECTNO>312.1</SECTNO><SUBJECT>Scope of regulations in this part.</SUBJECT></CONTENTS>
 <SECTION><SECTNO>§ 312.1</SECTNO><SUBJECT>Scope of regulations in this part.</SUBJECT>
  <P>This part implements the Act (15 U.S.C. 6501,
   <E T="03">et seq.,</E>
   ) which
   <PRTPAGE P="466"/>
   protects children.</P>
  <P>(b) Scope.</P>
  <CITA>[64 FR 59911]</CITA></SECTION></PART></CFRDOC>""")


def test_sample_structure_and_text():
    items = {i["ref"]: i for i in coppa.build(SAMPLE)["requirements"]}
    assert set(items) == {"part-312", "312.1"}
    assert items["part-312"]["kind"] == "part"
    assert items["part-312"]["title"] == "Children's online privacy protection rule"
    s = items["312.1"]
    assert s["kind"] == "section" and s["parent_ref"] == "part-312" and s["number"] == "§ 312.1"
    assert s["title"] == "Scope of regulations in this part"
    assert s["text"].splitlines() == [
        "This part implements the Act (15 U.S.C. 6501, et seq.,) which protects children.", "(b) Scope."]
    assert "59911" not in s["text"]


def test_unknown_tag_in_a_section_is_refused():
    root = ET.fromstring(
        "<CFRDOC><PART><EAR>Pt. 312</EAR><HD>PART 312—X</HD><SECTION><SECTNO>§ 312.1</SECTNO>"
        "<SUBJECT>S.</SUBJECT><P>a</P><FTNT>note</FTNT></SECTION></PART></CFRDOC>")
    with pytest.raises(ValueError, match="FTNT"):
        coppa.build(root)


def test_sample_validates_for_the_importer():
    _validate(coppa.build(SAMPLE), "sample")


_SOURCE = coppa.DEFAULT_SOURCE


@pytest.mark.skipif(not _SOURCE.exists(), reason="govinfo Title 16 XML not saved")
def test_real_source_builds_and_validates():
    data = coppa.build(ET.parse(_SOURCE).getroot())  # nosec B314
    items = _validate(data, "coppa")
    sections = [i for i in items if i["kind"] == "section"]
    assert [s["ref"] for s in sections] == [f"312.{n}" for n in range(1, 14)]
    by_ref = {i["ref"]: i for i in items}
    assert "under the age of 13" in by_ref["312.2"]["text"]
    assert "verifiable parental consent" in by_ref["312.5"]["text"].lower()
    assert all(s["text"] for s in sections)


_OUT = REQUIREMENTS_DIR / "us-coppa.json"


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="us-coppa.json not built yet")
def test_shipped_file_matches_source():
    shipped = json.loads(_OUT.read_text(encoding="utf-8"))
    assert shipped == coppa.build(ET.parse(_SOURCE).getroot())  # nosec B314
