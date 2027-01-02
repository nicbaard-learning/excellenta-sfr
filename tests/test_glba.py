"""GLBA Safeguards Rule builder: govinfo CFR XML (16 CFR Part 314) -> requirement JSON."""

import json
import xml.etree.ElementTree as ET  # nosec B405 - test fixtures

import pytest

from app.importers import glba
from app.importers.requirements import REQUIREMENTS_DIR, _validate

SAMPLE = ET.fromstring("""<CFRDOC><PART><EAR>Pt. 313</EAR><HD>PART 313—OTHER</HD>
 <SECTION><SECTNO>§ 313.1</SECTNO><SUBJECT>Not this one.</SUBJECT><P>No.</P></SECTION></PART>
<PART><EAR>Pt. 314</EAR><HD SOURCE="HED">PART 314—STANDARDS FOR SAFEGUARDING CUSTOMER INFORMATION</HD>
 <CONTENTS><SECTNO>314.1</SECTNO><SUBJECT>Purpose and scope.</SUBJECT></CONTENTS>
 <SECTION><SECTNO>§ 314.1</SECTNO><SUBJECT>Purpose and scope.</SUBJECT>
  <P>(a) <E T="03">Purpose.</E> Protect
   <PRTPAGE P="466"/>
   customer information.</P>
  <P>(b) Scope.</P>
  <CITA>[67 FR 36493]</CITA></SECTION></PART></CFRDOC>""")


def test_sample_structure_and_text():
    items = {i["ref"]: i for i in glba.build(SAMPLE)["requirements"]}
    assert set(items) == {"part-314", "314.1"}
    assert items["part-314"]["kind"] == "part"
    assert items["part-314"]["title"] == "Standards for safeguarding customer information"
    s = items["314.1"]
    assert s["kind"] == "section" and s["parent_ref"] == "part-314" and s["number"] == "§ 314.1"
    assert s["title"] == "Purpose and scope"
    assert s["text"].splitlines() == ["(a) Purpose. Protect customer information.", "(b) Scope."]
    assert "36493" not in s["text"]


def test_sample_validates_for_the_importer():
    _validate(glba.build(SAMPLE), "sample")


_SOURCE = glba.DEFAULT_SOURCE


@pytest.mark.skipif(not _SOURCE.exists(), reason="GLBA govinfo XML not saved")
def test_real_source_builds_and_validates():
    data = glba.build(ET.parse(_SOURCE).getroot())  # nosec B314
    items = _validate(data, "glba")
    sections = [i for i in items if i["kind"] == "section"]
    assert [s["ref"] for s in sections] == ["314.1", "314.2", "314.3", "314.4", "314.5", "314.6"]
    by_ref = {i["ref"]: i for i in items}
    assert "Authorized user" in by_ref["314.2"]["text"]
    assert "qualified individual" in by_ref["314.4"]["text"].lower()
    assert "May 13, 2024" in by_ref["314.5"]["text"]
    assert all(s["text"] for s in sections)


_OUT = REQUIREMENTS_DIR / "us-glba.json"


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="us-glba.json not built yet")
def test_shipped_file_matches_source():
    shipped = json.loads(_OUT.read_text(encoding="utf-8"))
    assert shipped == glba.build(ET.parse(_SOURCE).getroot())  # nosec B314
