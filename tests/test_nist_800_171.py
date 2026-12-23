"""NIST SP 800-171 Rev 3 builder: OSCAL catalog JSON -> requirement JSON."""

import json

import pytest

from app.importers import nist_800_171 as n171
from app.importers.requirements import REQUIREMENTS_DIR, _validate

SAMPLE = {"catalog": {
    "metadata": {"version": "1.1.0"},
    "groups": [{
        "id": "SP_800_171_03.01", "title": "Access Control", "props": [{"name": "sort-id", "value": "03.01"}],
        "controls": [
            {
                "id": "SP_800_171_03.01.01", "title": "Account Management",
                "props": [{"name": "sort-id", "value": "03.01.01"}],
                "params": [
                    {"id": "A.03.01.01.ODP.01", "label": "time period", "usage": "organization-defined time period"},
                    {"id": "A.03.01.01.ODP.02", "label": "SELECTED PARAMETER VALUES",
                     "select": {"how-many": "one-or-more", "choice": ["lock the account", "notify an admin"]}},
                ],
                "parts": [
                    {"id": "statement_03.01.01", "name": "statement", "parts": [
                        {"id": "SR-03.01.01.a", "name": "item", "props": [{"name": "label", "value": "SR-03.01.01.a"}],
                         "prose": "Disable accounts inactive for {{ insert: param, A.03.01.01.ODP.01 }}:",
                         "parts": [{"id": "SR-03.01.01.a.01", "name": "item",
                                    "props": [{"name": "label", "value": "SR-03.01.01.a.01"}],
                                    "prose": "then {{ insert: param, A.03.01.01.ODP.02 }}."}]},
                        {"id": "SR-03.01.01.b", "name": "item", "props": [{"name": "label", "value": "SR-03.01.01.b"}],
                         "prose": "Monitor."},
                    ]},
                    {"id": "guidance_D-03.01.01", "name": "guidance",
                     "prose": "Addressed in [](#/cprt/x?element=03.01.02)03.01.02."},
                    {"id": "assessment-objective_x", "name": "assessment-objective", "prose": "not copied"},
                ],
            },
            {
                "id": "SP_800_171_03.01.13", "title": "03.01.13",
                "props": [{"name": "sort-id", "value": "03.01.13"}, {"name": "status", "value": "withdrawn"}],
                "links": [{"href": "03.13.08", "rel": "addressed_by"}],
            },
        ],
    }],
}}


def _items():
    return {i["ref"]: i for i in n171.build(SAMPLE)["requirements"]}


def test_sample_structure_and_text():
    items = _items()
    assert items["03.01"]["kind"] == "part" and items["03.01"]["title"] == "Access Control"
    r = items["03.01.01"]
    assert r["kind"] == "section" and r["parent_ref"] == "03.01" and r["number"] == "03.01.01"
    lines = r["text"].split("\n\n")[0].splitlines()
    assert lines[0] == "a. Disable accounts inactive for [Assignment: organization-defined time period]:"
    assert lines[1] == "  1. then [Selection (one or more): lock the account; notify an admin]."
    assert lines[2] == "b. Monitor."
    assert "Discussion: Addressed in 03.01.02." in r["text"]
    assert "not copied" not in r["text"]


def test_sample_withdrawn():
    w = _items()["03.01.13"]
    assert w["status"] == "repealed" and w["text"] == ""
    assert w["status_note"] == "Withdrawn by NIST; see 03.13.08."


def test_sample_validates_for_the_importer():
    _validate(n171.build(SAMPLE), "sample")


_SOURCE = n171.DEFAULT_SOURCE


@pytest.mark.skipif(not _SOURCE.exists(), reason="NIST 800-171 OSCAL file not saved")
def test_real_source_builds_and_validates():
    data = n171.build(json.loads(_SOURCE.read_text(encoding="utf-8")))
    items = _validate(data, "nist-800-171")
    families = [i for i in items if i["kind"] == "part"]
    reqs = [i for i in items if i["kind"] == "section"]
    assert len(families) == 17
    assert len(reqs) > 90
    by_ref = {i["ref"]: i for i in items}
    assert "system accounts" in by_ref["03.01.01"]["text"]
    assert "{{" not in json.dumps(items)
    assert all(i["text"] for i in reqs if i["status"] == "in_force")


_OUT = REQUIREMENTS_DIR / "nist-800-171.json"


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="nist-800-171.json not built yet")
def test_shipped_file_matches_source():
    shipped = json.loads(_OUT.read_text(encoding="utf-8"))
    assert shipped == n171.build(json.loads(_SOURCE.read_text(encoding="utf-8")))
