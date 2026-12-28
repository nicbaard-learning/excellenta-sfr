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


NIS = dict(lu.ACTS["nis"])
NIS_SAMPLE = f"""<Legislation {NS}><Secondary><Body><Part id="part-1"><Number>PART 1</Number><Title>Introduction</Title>
<P1group><Title>Citation</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/uksi/2018/506/regulation/1" id="regulation-1"><Pnumber>1</Pnumber>
<P1para><Text>These Regulations may be cited as the NIS Regulations.</Text></P1para></P1></P1group>
<P1group><Title>Added</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/uksi/2018/506/regulation/8A" id="regulation-8A"><Pnumber>8A</Pnumber>
<P1para><Text>Added rule.</Text></P1para></P1></P1group></Part></Body>
<Schedules><Schedule id="schedule-2"><Number>SCHEDULE 2</Number><TitleBlock><Title>Things</Title></TitleBlock>
<ScheduleBody><P1group><Title>Scope</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/uksi/2018/506/schedule/2/paragraph/1" id="s2p1"><Pnumber>1</Pnumber>
<P1para><Text>Applies to.</Text></P1para></P1></P1group></ScheduleBody></Schedule></Schedules></Secondary></Legislation>"""


def test_statutory_instrument_regulations():
    data = lu.build_file(NIS_SAMPLE, NIS)
    items = {i["ref"]: i for i in data["requirements"]}
    assert items["r1"]["kind"] == "regulation" and items["r1"]["number"] == "1"
    assert items["r1"]["parent_ref"] == "part1" and items["r1"]["instrument"] == "Regulations"
    assert items["r8A"]["number"] == "8A"
    assert items["sch2-p1"]["parent_ref"] == "sch2" and items["sch2-p1"]["kind"] == "schedule"
    assert data["framework"]["name"].startswith("UK Network and Information Systems")
    _validate(data, "nis sample")


_NIS_SOURCE = lu.SOURCES_DIR / NIS["xml"]


@pytest.mark.skipif(not _NIS_SOURCE.exists(), reason="data/sources/uk-nis/uksi-2018-506.xml not saved")
def test_real_nis_regulations_build_and_validate():
    items = _validate(lu.build_file(_NIS_SOURCE.read_text(encoding="utf-8"), NIS), "nis")
    regs = [i for i in items if i["kind"] == "regulation"]
    assert len(regs) >= 28
    by_ref = {i["ref"]: i for i in items}
    assert "essential service" in by_ref["r8"]["text"].lower()
    assert any(i["kind"] == "schedule" for i in items)


_NIS_OUT = REQUIREMENTS_DIR / NIS["out"]


@pytest.mark.skipif(not (_NIS_OUT.exists() and _NIS_SOURCE.exists()), reason="uk-nis.json not built yet")
def test_shipped_nis_file_matches_source():
    shipped = json.loads(_NIS_OUT.read_text(encoding="utf-8"))
    assert shipped == lu.build_file(_NIS_SOURCE.read_text(encoding="utf-8"), NIS)


GDPR = dict(lu.ACTS["gdpr"])
GDPR_SAMPLE = f"""<Legislation {NS}><EURetained><EUPrelims><EUPreamble><Division><P><Text>Recital text.</Text></P></Division></EUPreamble></EUPrelims>
<EUBody><EUChapter DocumentURI="http://www.legislation.gov.uk/eur/2016/679/chapter/III"><Number><Emphasis>CHAPTER III</Emphasis></Number><Title><Strong><Emphasis>Rights</Emphasis></Strong></Title>
<EUSection DocumentURI="http://www.legislation.gov.uk/eur/2016/679/chapter/III/section/1"><Number>Section 1</Number><Title>Transparency</Title>
<P1group><Title>Transparent information</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/eur/2016/679/article/12" id="article-12"><Pnumber>12</Pnumber>
<P1para><Text>The controller shall take appropriate measures.</Text></P1para></P1></P1group></EUSection></EUChapter>
<EUChapter DocumentURI="http://www.legislation.gov.uk/eur/2016/679/chapter/8A"><Number>CHAPTER 8A</Number><Title>Extra</Title>
<P1group><Title>Added</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/eur/2016/679/article/84A" id="article-84A"><Pnumber>84A</Pnumber>
<P1para><Text>Added article.</Text></P1para></P1></P1group></EUChapter></EUBody>
<Schedules><Schedule DocumentURI="http://www.legislation.gov.uk/eur/2016/679/annex/1"><Number>ANNEX 1</Number><TitleBlock><Title>Legitimate interests</Title></TitleBlock>
<ScheduleBody><P1group><Title>Crime</Title>
<P1 DocumentURI="http://www.legislation.gov.uk/eur/2016/679/annex/1/1" id="annex-1-1"><Pnumber>1</Pnumber>
<P1para><Text>Preventing crime.</Text></P1para></P1></P1group></ScheduleBody></Schedule></Schedules></EURetained></Legislation>"""


def test_uk_gdpr_chapters_sections_articles_annexes():
    data = lu.build_file(GDPR_SAMPLE, GDPR)
    items = {i["ref"]: i for i in data["requirements"]}
    assert items["chapterIII"]["kind"] == "chapter" and items["chapterIII"]["number"] == "III"
    assert items["chapterIII-sec1"]["parent_ref"] == "chapterIII"
    assert items["art12"]["kind"] == "article" and items["art12"]["parent_ref"] == "chapterIII-sec1"
    assert items["art84A"]["number"] == "84A" and items["art84A"]["parent_ref"] == "chapter8A"
    assert items["annex1"]["title"].startswith("Annex 1")
    assert items["annex1-p1"]["kind"] == "schedule" and items["annex1-p1"]["parent_ref"] == "annex1"
    assert data["framework_code"] == "EMEA-UK-GDPR" and "2011/833/EU" in data["attribution"]
    _validate(data, "gdpr sample")


_GDPR_SOURCE = lu.SOURCES_DIR / GDPR["xml"]


@pytest.mark.skipif(not _GDPR_SOURCE.exists(), reason="data/sources/uk-gdpr/eur-2016-679.xml not saved")
def test_real_uk_gdpr_builds_and_validates():
    items = _validate(lu.build_file(_GDPR_SOURCE.read_text(encoding="utf-8"), GDPR), "gdpr")
    by_ref = {i["ref"]: i for i in items}
    articles = [i for i in items if i["kind"] == "article"]
    assert len(articles) >= 99
    assert "personal data" in by_ref["art4"]["text"].lower()
    assert by_ref["art4"]["parent_ref"] == "chapterI"
    assert any(i["ref"].startswith("annex") for i in items)


_GDPR_OUT = REQUIREMENTS_DIR / GDPR["out"]


@pytest.mark.skipif(not (_GDPR_OUT.exists() and _GDPR_SOURCE.exists()), reason="uk-gdpr.json not built yet")
def test_shipped_uk_gdpr_file_matches_source():
    shipped = json.loads(_GDPR_OUT.read_text(encoding="utf-8"))
    assert shipped == lu.build_file(_GDPR_SOURCE.read_text(encoding="utf-8"), GDPR)


_OUT = REQUIREMENTS_DIR / ACT["out"]


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="uk-dpa.json not built yet")
def test_shipped_file_matches_source():
    shipped = json.loads(_OUT.read_text(encoding="utf-8"))
    fresh = lu.build_file(_SOURCE.read_text(encoding="utf-8"), ACT)
    assert shipped == fresh
