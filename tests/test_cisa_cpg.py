"""CISA CPG 2.0 importer: reads the saved PDF and checks the shipped JSON matches it."""

import json

import pytest

from app.importers import cisa_cpg

pytestmark = pytest.mark.skipif(not cisa_cpg.DEFAULT_SOURCE.exists(), reason="CPG PDF not saved")

EXPECTED = (
    [f"1.{c}" for c in "ABCDE"] + [f"2.{c}" for c in "ABCDE"] + [f"3.{c}" for c in "ABCDEFGHIJKLMNOPQRS"]
    + ["4.A", "4.B", "5.A", "5.B", "6.A"]
)


@pytest.fixture(scope="module")
def data():
    return cisa_cpg.build(cisa_cpg.read_goals(cisa_cpg.DEFAULT_SOURCE))


def _sections(data):
    return [r for r in data["requirements"] if r["kind"] == "section"]


def test_all_goals_found_in_order(data):
    assert [r["number"] for r in _sections(data)] == EXPECTED


def test_six_functions_as_parts(data):
    parts = [r for r in data["requirements"] if r["kind"] == "part"]
    assert [p["title"] for p in parts] == ["Govern", "Identify", "Protect", "Detect", "Respond", "Recover"]
    for goal in _sections(data):
        assert goal["parent_ref"] == f"f{goal['number'][0]}"


def test_every_goal_has_all_fields(data):
    for goal in _sections(data):
        text = goal["text"]
        for label in ("Outcome: ", "Recommended action:\n", "Risk addressed: ", "Scope: ",
                      "NIST CSF 2.0 reference(s): ", "Additional NIST references:\n", "Cost: ", "Support resources:\n"):
            assert label in text, (goal["number"], label)
        assert goal["title"] and goal["title"] == goal["title"].upper()
        body = {line.split(": ", 1)[0]: line.split(": ", 1)[1] for line in text.splitlines() if ": " in line}
        assert body["Outcome"].endswith((".", ")")), goal["number"]
        assert "SP 800-53 Rev 5:" in text


def test_known_goals_read_correctly(data):
    by = {g["number"]: g["text"] for g in _sections(data)}
    assert "GV.RR-02" in by["1.A"] and "Cost: Low. Impact: High. Ease of implementation: Moderate." in by["1.A"]
    # 3.F is the tallest card: the last action lines and wrapped reference line must be there
    assert "prioritize credential management." in by["3.F"]
    assert "IA-9, IA-10, IA-11" in by["3.F"]
    assert "Safe harbor" in by["2.D"] and "Safe h arbor" not in by["2.D"]
    assert "Minimize internet-facing assets" in by["3.S"]
    assert "Cost: High. Impact: High. Ease of implementation: Complex." in by["2.B"]


def test_attribution_and_licence(data):
    assert data["framework_code"] == "US-CISA-CPG"
    assert "TLP:CLEAR" in data["attribution"] and "Version 2.0, December 2025" in data["attribution"]
    assert "no licence" in data["licence_name"]
    assert len(data["defaults"]["CPG 2.0"]["version_label"]) <= 100


def test_shipped_file_matches_source(data):
    path = cisa_cpg.DEFAULT_OUT
    if not path.exists():
        pytest.skip("cisa-cpg.json not built yet")
    assert json.loads(path.read_text(encoding="utf-8")) == data
