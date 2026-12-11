"""OWASP ASVS 5.0.0 builder: ASVS JSON release -> requirement JSON."""

import json

import pytest

from app.importers import owasp_asvs
from app.importers.catalogue import LOCAL_ONLY_CODES
from app.importers.requirements import REQUIREMENTS_DIR, _validate

SAMPLE = {
    "Name": "ASVS", "Version": "5.0.0", "Description": "A list.",
    "Requirements": [{
        "Shortcode": "V1", "Ordinal": 1, "Name": "Encoding and Sanitization",
        "Items": [{
            "Shortcode": "V1.2", "Ordinal": 2, "Name": "Injection Prevention",
            "Items": [{"Shortcode": "V1.2.5", "Ordinal": 5, "Description": "Verify  that\nit works.", "L": "2"}],
        }],
    }],
}


def test_build_sample():
    data = owasp_asvs.build(SAMPLE)
    assert data["framework_code"] == "OWASP-ASVS"
    assert [r["ref"] for r in data["requirements"]] == ["v1", "v1-2", "v5.0.0-1.2.5"]
    req = data["requirements"][2]
    assert req["kind"] == "section" and req["parent_ref"] == "v1-2" and req["number"] == "v5.0.0-1.2.5"
    assert req["text"] == "Level 2\nVerify that it works."
    assert "ShareAlike 4.0" in data["attribution"]
    assert data["licence_url"].endswith("by-sa/4.0/")
    assert data["framework"]["name"]  # lets the loader create the row
    _validate(data, "sample")


def test_wrong_version_or_code_raises():
    with pytest.raises(ValueError):
        owasp_asvs.build({**SAMPLE, "Version": "4.0.3"})
    bad = json.loads(json.dumps(SAMPLE))
    bad["Requirements"][0]["Items"][0]["Items"][0]["Shortcode"] = "V2.2.5"
    with pytest.raises(ValueError):
        owasp_asvs.build(bad)


@pytest.fixture()
def session():
    import app.models  # noqa: F401
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def test_catalogue_sync_keeps_asvs_but_removes_other_local_rows(session):
    from app.importers.catalogue import sync_frameworks
    from app.models.framework import Framework

    assert "OWASP-ASVS" in LOCAL_ONLY_CODES
    session.add_all([
        Framework(code="OWASP-ASVS", name="ASVS", is_scf=False),
        Framework(code="NOT-LISTED", name="Old", is_scf=False),
    ])
    session.flush()
    sync_frameworks(session, [])
    codes = {f.code for f in session.query(Framework).all()}
    assert "OWASP-ASVS" in codes
    assert "NOT-LISTED" not in codes


def test_import_creates_framework_row_once(session):
    from app.importers.requirements import import_requirements
    from app.models.framework import Framework
    from app.models.requirement import FrameworkRequirement

    data = owasp_asvs.build(SAMPLE)
    assert import_requirements(session, data, "sample") == 3
    fw = session.query(Framework).filter_by(code="OWASP-ASVS").one()
    assert fw.is_scf is False and fw.publisher == "OWASP Foundation"
    assert fw.licence_url == data["licence_url"] and "ShareAlike" in fw.attribution
    assert session.query(FrameworkRequirement).filter_by(framework_id=fw.id).count() == 3

    assert import_requirements(session, data, "sample") == 3  # re-run: no duplicate
    assert session.query(Framework).filter_by(code="OWASP-ASVS").count() == 1
    assert session.query(FrameworkRequirement).filter_by(framework_id=fw.id).count() == 3


def test_import_without_framework_block_still_raises(session):
    from app.importers.requirements import import_requirements

    data = owasp_asvs.build(SAMPLE)
    del data["framework"]
    with pytest.raises(ValueError, match="not found"):
        import_requirements(session, data, "sample")


def test_real_source_parses():
    if not owasp_asvs.DEFAULT_SOURCE.exists():
        pytest.skip("ASVS source JSON is not present")
    data = owasp_asvs.build(json.loads(owasp_asvs.DEFAULT_SOURCE.read_text(encoding="utf-8")))
    reqs = [r for r in data["requirements"] if r["kind"] == "section"]
    assert len(reqs) == 345
    assert all(r["ref"].startswith("v5.0.0-") and r["text"].startswith("Level ") for r in reqs)
    _validate(data, "owasp-asvs")


def test_shipped_file_matches_source():
    out = REQUIREMENTS_DIR / "owasp-asvs.json"
    if not out.exists() or not owasp_asvs.DEFAULT_SOURCE.exists():
        pytest.skip("owasp-asvs.json or its source is not present")
    source = json.loads(owasp_asvs.DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert json.loads(out.read_text(encoding="utf-8")) == owasp_asvs.build(source)
