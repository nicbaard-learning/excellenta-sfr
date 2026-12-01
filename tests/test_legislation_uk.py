"""The legislation.gov.uk importer: small samples plus the real Data Protection Act 2018 file."""

import json

import pytest

from app.importers import legislation_uk as lu
from app.importers.requirements import REQUIREMENTS_DIR, _validate

NS = 'xmlns="http://www.legislation.gov.uk/namespaces/legislation"'
SAMPLE = f"""<Legislation {NS}><Primary><Body><Part id="part-1"><Number><Strong>PART 1</Strong></Number>
<Title>Preliminary</Title>
<P1group><Title>Overview</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/ukpga/2018/12/section/1" id="section-1"><Pnumber>1</Pnumber>
<P1para>
<P2 id="a"><Pnumber>1</Pnumber><P2para><Text>First <Substitution>UK GDPR</Substitution> rule&#8212;</Text>
<P3 id="b"><Pnumber>a</Pnumber><P3para><Text>point a,</Text></P3para></P3></P2para></P2>
<P2 id="c"><Pnumber><CommentaryRef Ref="x"/>2</Pnumber><P2para><Text>. . . . . . . .</Text></P2para></P2>
</P1para></P1></P1group>
<P1group><Title>Repealed one</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/ukpga/2018/12/section/9" id="section-9"><Pnumber>9</Pnumber>
<P1para><Text>. . . . . . . .</Text></P1para></P1></P1group>
</Part></Body>
<Schedules><Schedule id="schedule-1"><Number>SCHEDULE 1</Number><TitleBlock><Title>Special things</Title></TitleBlock>
<ScheduleBody><Part><Number>PART 1</Number><Title>Conditions</Title>
<P1group><Title>Employment</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/ukpga/2018/12/schedule/1/paragraph/1" id="x"><Pnumber>1</Pnumber>
<P1para><Text>This condition is met if...</Text></P1para></P1></P1group>
<P1group><Title>Later</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/ukpga/2018/12/schedule/1/paragraph/2" Status="Prospective" Match="false" id="y"><Pnumber>2</Pnumber>
<P1para><Text>Not yet.</Text></P1para></P1></P1group>
</Part></ScheduleBody></Schedule></Schedules></Primary></Legislation>"""

ACT = dict(lu.ACTS["dpa"])


def _items():
    return {i["ref"]: i for i in lu.build_file(SAMPLE, ACT)["requirements"]}


def test_sample_structure_and_text():
    items = _items()
    assert items["part1"]["kind"] == "part" and items["part1"]["title"] == "Preliminary"
    s1 = items["s1"]
    assert s1["parent_ref"] == "part1" and s1["title"] == "Overview" and s1["status"] == "in_force"
    assert s1["text"].splitlines()[0] == "(1) First UK GDPR rule—"
    assert "    (a) point a," in s1["text"].splitlines()


def test_sample_repealed_and_prospective():
    items = _items()
    assert items["s9"]["status"] == "repealed" and items["s9"]["text"] is None
    assert items["sch1-p2"]["status"] == "not_in_force"
    assert items["sch1-p1"]["status"] == "in_force"


def test_sample_schedule_tree():
    items = _items()
    assert items["sch1"]["title"] == "Schedule 1: Special things"
    assert items["sch1-part1"]["parent_ref"] == "sch1"
    assert items["sch1-p1"]["parent_ref"] == "sch1-part1"
    assert items["sch1-p1"]["kind"] == "schedule" and items["sch1-p1"]["number"] is None
    assert items["sch1-p1"]["title"] == "Paragraph 1: Employment"


def test_sample_validates_for_the_importer():
    _validate(lu.build_file(SAMPLE, ACT), "sample")


def test_not_an_act_is_rejected():
    with pytest.raises(ValueError):
        lu.build_file(f"<Legislation {NS}/>", ACT)


_SOURCE = lu.SOURCES_DIR / ACT["xml"]


@pytest.mark.skipif(not _SOURCE.exists(), reason="data/sources/uk-dpa/dpa-2018.xml not saved")
def test_real_act_builds_and_validates():
    data = lu.build_file(_SOURCE.read_text(encoding="utf-8"), ACT)
    items = _validate(data, "dpa")
    sections = [i for i in items if i["kind"] == "section"]
    assert len(sections) > 200
    by_ref = {i["ref"]: i for i in items}
    assert "personal data" in by_ref["s3"]["text"].lower()
    assert by_ref["s9"]["status"] == "repealed"
    assert any(i["kind"] == "schedule" for i in items)
    assert any(i.get("status") == "not_in_force" for i in items)


_OUT = REQUIREMENTS_DIR / ACT["out"]


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="uk-dpa.json not built yet")
def test_shipped_file_matches_source():
    shipped = json.loads(_OUT.read_text(encoding="utf-8"))
    fresh = lu.build_file(_SOURCE.read_text(encoding="utf-8"), ACT)
    assert shipped == fresh
