"""NIST CSF 2.0 builder: parses the Implementation Examples CSV into requirement JSON."""

import json

import pytest

from app.importers import nist_csf
from app.importers.requirements import REQUIREMENTS_DIR, _validate

SAMPLE = [
    ["Function", "Category", "Subcategory", "Implementation Examples"],
    ["GOVERN (GV): The strategy is established", "Organizational Context (GV.OC): Context is understood", "", ""],
    ["", "", "GV.OC-01: The mission is understood", "Ex1:  Share the mission"],
    ["", "", "", "Ex2:  Review the mission"],
    ["", "", "GV.OC-02: Stakeholders are understood", ""],
    ["", "Risk Management Strategy (GV.RM): Priorities are set", "", ""],
    ["", "", "GV.RM-01: Objectives are agreed", "Ex1:  Update objectives"],
    ["IDENTIFY (ID): Risks are understood", "Asset Management (ID.AM): Assets are managed", "", ""],
    ["", "", "ID.AM-01: Hardware is inventoried", "Ex1:  Maintain an inventory"],
]


def test_build_structure():
    data = nist_csf.build(SAMPLE)
    items = {r["ref"]: r for r in data["requirements"]}
    assert [r["ref"] for r in data["requirements"]] == [
        "gv", "gv.oc", "gv.oc-01", "gv.oc-02", "gv.rm", "gv.rm-01", "id", "id.am", "id.am-01",
    ]
    assert items["gv"]["kind"] == "part" and items["gv"]["parent_ref"] is None
    assert items["gv.rm"]["parent_ref"] == "gv" and items["id.am"]["parent_ref"] == "id"
    assert items["gv.oc-01"]["parent_ref"] == "gv.oc"
    assert items["gv.oc-01"]["text"] == (
        "The mission is understood\n\nImplementation examples:\n- Ex1: Share the mission\n- Ex2: Review the mission"
    )
    assert items["gv.oc-02"]["text"] == "Stakeholders are understood"
    assert "_examples" not in items["gv.oc-01"]
    _validate(data, "sample")


def test_example_without_subcategory_raises():
    with pytest.raises(ValueError):
        nist_csf.build([["GOVERN (GV): x", "", "", ""], ["", "", "", "Ex1: orphan"]])


def test_real_source_parses():
    if not nist_csf.DEFAULT_SOURCE.exists():
        pytest.skip("source CSV is not present")
    data = nist_csf.build(nist_csf.read_rows(nist_csf.DEFAULT_SOURCE))
    kinds = [r["kind"] for r in data["requirements"]]
    assert (kinds.count("part"), kinds.count("chapter"), kinds.count("section")) == (6, 22, 106)
    _validate(data, "nist-csf")


def test_shipped_file_matches_source():
    out = REQUIREMENTS_DIR / "nist-csf.json"
    if not out.exists() or not nist_csf.DEFAULT_SOURCE.exists():
        pytest.skip("nist-csf.json or its source CSV is not present")
    shipped = json.loads(out.read_text(encoding="utf-8"))
    assert shipped == nist_csf.build(nist_csf.read_rows(nist_csf.DEFAULT_SOURCE))
    kinds = [r["kind"] for r in shipped["requirements"]]
    assert (kinds.count("part"), kinds.count("chapter"), kinds.count("section")) == (6, 22, 106)
