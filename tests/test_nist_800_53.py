"""NIST SP 800-53 Rev 5 builder: OSCAL catalog JSON -> requirement JSON."""

import json

import pytest

from app.importers import nist_800_53
from app.importers.requirements import REQUIREMENTS_DIR, _validate
from app.services.framework_service import provision_number

SAMPLE = {"catalog": {
    "metadata": {"version": "5.2.0"},
    "groups": [{
        "id": "ac", "title": "Access Control", "props": [{"name": "label", "value": "AC"}],
        "controls": [
            {
                "id": "ac-1", "title": "Policy and Procedures",
                "params": [
                    {"id": "ac-01_odp.01", "label": "personnel or roles"},
                    {"id": "ac-01_odp.02", "select": {"how-many": "one-or-more", "choice": ["org-level", "system-level"]}},
                ],
                "props": [{"name": "label", "value": "AC-01", "class": "zero-padded"}, {"name": "label", "value": "AC-1"}],
                "links": [{"href": "#ia-1", "rel": "related"}, {"href": "#pm-9", "rel": "related"}],
                "parts": [
                    {"id": "ac-1_smt", "name": "statement", "parts": [
                        {"id": "ac-1_smt.a", "name": "item", "props": [{"name": "label", "value": "a."}],
                         "prose": "Send to {{ insert: param, ac-01_odp.01 }}:",
                         "parts": [{"id": "ac-1_smt.a.1", "name": "item", "props": [{"name": "label", "value": "1."}],
                                    "prose": "{{ insert: param, ac-01_odp.02 }} policy"}]},
                        {"id": "ac-1_smt.b", "name": "item", "props": [{"name": "label", "value": "b."}], "prose": "Review."},
                    ]},
                    {"id": "ac-1_gdn", "name": "guidance", "prose": "See [AU-02](#au-2) and [x](https://example.org/a)."},
                    {"id": "ac-1_obj", "name": "assessment-objective", "prose": "not copied"},
                ],
                "controls": [{
                    "id": "ac-1.1", "title": "Enhancement", "props": [{"name": "label", "value": "AC-1(1)"}],
                    "parts": [{"id": "ac-1.1_smt", "name": "statement", "prose": "Do more."}],
                }],
            },
            {
                "id": "ac-15", "title": "Automated Marking",
                "props": [{"name": "label", "value": "AC-15"}, {"name": "status", "value": "withdrawn"}],
                "links": [{"href": "#mp-3", "rel": "moved-to"}],
            },
        ],
    }],
}}


def test_build_structure():
    data = nist_800_53.build(SAMPLE)
    items = {r["ref"]: r for r in data["requirements"]}
    assert [r["ref"] for r in data["requirements"]] == ["ac", "ac-1", "ac-1.1", "ac-15"]
    assert items["ac"]["kind"] == "part" and items["ac"]["number"] == "AC"
    assert items["ac-1"]["number"] == "AC-1" and items["ac-1"]["parent_ref"] == "ac"
    assert items["ac-1.1"]["number"] == "AC-1(1)" and items["ac-1.1"]["parent_ref"] == "ac"
    assert items["ac-1"]["text"] == (
        "a. Send to [Assignment: personnel or roles]:\n"
        "  1. [Selection (one or more): org-level; system-level] policy\n"
        "b. Review.\n\n"
        "Discussion: See AU-02 and x (https://example.org/a).\n\n"
        "Related controls: IA-1, PM-9"
    )
    assert items["ac-1.1"]["text"] == "Do more."
    assert items["ac-15"]["status"] == "repealed" and items["ac-15"]["text"] == ""
    assert items["ac-15"]["status_note"] == "Withdrawn by NIST; see MP-3."
    assert data["framework_code"] == "NIST-800-53"
    assert "5.2.0" in data["attribution"]
    _validate(data, "sample")


def test_unknown_parameter_raises():
    bad = json.loads(json.dumps(SAMPLE))
    bad["catalog"]["groups"][0]["controls"][0]["parts"][0]["parts"][1]["prose"] = "{{ insert: param, nope }}"
    with pytest.raises(ValueError):
        nist_800_53.build(bad)


def test_control_label():
    assert nist_800_53.control_label("ac-2") == "AC-2"
    assert nist_800_53.control_label("ac-2.11") == "AC-2(11)"


@pytest.mark.parametrize("ref,expected", [
    ("AC-2", "AC-2"), ("ac-02", "AC-2"), ("AC-2(1)", "AC-2(1)"), ("AC-2 (11)", "AC-2(11)"),
    ("SI-12(03)", "SI-12(3)"),
    ("AC-2(1)(a)", "AC-2(1)"), ("AC-2(a)", "AC-2"), ("DE.AE-02", "DE.AE-02"), ("19(1)(a)", "19"), ("Annex A", None),
])
def test_provision_number_for_control_ids(ref, expected):
    assert provision_number(ref) == expected


@pytest.mark.parametrize("ref,expected", [
    ("03.01.01", "03.01.01"), ("03.01.01.a", "03.01.01"), ("03.01.01.c.02", "03.01.01"),
    ("03.14.06.F.01", "03.14.06"), ("3.1", "3"), ("12.10", "12"), ("19(1)(a)", "19"),
])
def test_provision_number_for_800_171_ids(ref, expected):
    assert provision_number(ref) == expected


def test_real_source_parses():
    if not nist_800_53.DEFAULT_SOURCE.exists():
        pytest.skip("source catalog is not present")
    data = nist_800_53.build(json.loads(nist_800_53.DEFAULT_SOURCE.read_text(encoding="utf-8")))
    items = {r["ref"]: r for r in data["requirements"]}
    assert sum(1 for r in items.values() if r["kind"] == "part") == 20
    assert "ac-2.1" in items and "sa-24" in items  # SA-24 is new in 5.2.0
    assert items["ac-1"]["text"].startswith("a. Develop, document, and disseminate to [Assignment:")
    assert not any("{{" in r["text"] for r in items.values())
    assert any(r.get("status") == "repealed" for r in items.values())
    _validate(data, "nist-800-53")


def test_shipped_file_matches_source():
    out = REQUIREMENTS_DIR / "nist-800-53.json"
    if not out.exists() or not nist_800_53.DEFAULT_SOURCE.exists():
        pytest.skip("nist-800-53.json or its source catalog is not present")
    shipped = json.loads(out.read_text(encoding="utf-8"))
    assert shipped == nist_800_53.build(json.loads(nist_800_53.DEFAULT_SOURCE.read_text(encoding="utf-8")))
