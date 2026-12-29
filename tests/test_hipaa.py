"""HIPAA Security Rule builder: govinfo CFR XML (45 CFR 164 Subpart C) -> requirement JSON."""

import json
import xml.etree.ElementTree as ET  # nosec B405 - test fixtures

import pytest

from app.importers import hipaa
from app.importers.requirements import REQUIREMENTS_DIR, _validate

SAMPLE = ET.fromstring("""<CFRGRANULE><FDSYS><DATE>2024-10-01</DATE></FDSYS><PART>
<SUBPART><HD SOURCE="HED">Subpart A—General Provisions</HD>
 <SECTION><SECTNO>§ 164.102</SECTNO><SUBJECT>Statutory basis.</SUBJECT><P>Not this one.</P></SECTION></SUBPART>
<SUBPART><HD SOURCE="HED">Subpart C—Security Standards for the Protection of Electronic Protected Health Information</HD>
 <SECTION><SECTNO>§ 164.302</SECTNO><SUBJECT>Applicability.</SUBJECT>
  <P>(a) <E T="03">General.</E> Must comply
   <PRTPAGE P="675"/>
   now.</P>
  <P>$(<E T="03">1</E>) Document why.</P>
  <CITA>[78 FR 5693]</CITA></SECTION>
 <APPENDIX><HD>Appendix A</HD></APPENDIX></SUBPART></PART></CFRGRANULE>""")


def test_sample_structure_and_text():
    items = {i["ref"]: i for i in hipaa.build(SAMPLE)["requirements"]}
    assert set(items) == {"subpart-c", "164.302"}
    assert items["subpart-c"]["kind"] == "part"
    assert items["subpart-c"]["title"].startswith("Security Standards")
    s = items["164.302"]
    assert s["kind"] == "section" and s["parent_ref"] == "subpart-c" and s["number"] == "§ 164.302"
    assert s["title"] == "Applicability"
    assert s["text"].splitlines() == ["(a) General. Must comply now.", "(1) Document why."]
    assert "5693" not in s["text"]


def test_sample_validates_for_the_importer():
    _validate(hipaa.build(SAMPLE), "sample")


_SOURCE = hipaa.DEFAULT_SOURCE


@pytest.mark.skipif(not _SOURCE.exists(), reason="HIPAA govinfo XML not saved")
def test_real_source_builds_and_validates():
    data = hipaa.build(ET.parse(_SOURCE).getroot())  # nosec B314
    items = _validate(data, "hipaa")
    sections = [i for i in items if i["kind"] == "section"]
    assert [s["ref"] for s in sections] == [
        "164.302", "164.304", "164.306", "164.308", "164.310", "164.312", "164.314", "164.316", "164.318",
    ]
    by_ref = {i["ref"]: i for i in items}
    assert "Risk analysis (Required)." in by_ref["164.308"]["text"]
    assert "Encryption and decryption (Addressable)." in by_ref["164.312"]["text"]
    assert "$" not in json.dumps(items)
    assert all(s["text"] for s in sections)


_OUT = REQUIREMENTS_DIR / "hipaa-security-rule.json"


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="hipaa-security-rule.json not built yet")
def test_shipped_file_matches_source():
    shipped = json.loads(_OUT.read_text(encoding="utf-8"))
    assert shipped == hipaa.build(ET.parse(_SOURCE).getroot())  # nosec B314
