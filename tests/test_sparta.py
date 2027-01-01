"""SPARTA builder: STIX 2.1 bundle -> requirement JSON."""

import json

import pytest

from app.importers import sparta
from app.importers.requirements import REQUIREMENTS_DIR, _validate


def _ap(ident, name, phase, desc="Text."):
    return {"type": "attack-pattern", "x_mitre_id": ident, "name": name, "description": desc,
            "kill_chain_phases": [{"kill_chain_name": "sparta", "phase_name": phase}]}


SAMPLE = {"objects": [
    {"type": "x-sparta-collection", "x_sparta_version": "v9.9", "modified": "2026-10-05T18:39:31Z"},
    _ap("REC-0001.01", "Software Design", "Reconnaissance", "Sub text."),
    _ap("REC-0001", "Gather Design Info", "Reconnaissance", "Top text."),
    _ap("EX-0002", "Replay", "Execution"),
    {"type": "attack-pattern", "x_mitre_id": "SV-AC-3", "name": "SV-AC-3", "description": "['x']"},
    {"type": "indicator", "name": "SIUU-2"},
    {"type": "course-of-action", "x_mitre_id": "CM0002", "name": "Tamper", "description": "Desc.",
     "pre_operations_gov": "G pre.", "sustain_gov": "Same.", "sustain_dev": "Same."},
    {"type": "course-of-action", "x_mitre_id": "CM0001", "name": "Protect", "description": "D1.",
     "sustain_gov": "Gov.", "sustain_dev": "Dev."},
    {"type": "course-of-action", "name": "No id"},
]}


def _items():
    return {i["ref"]: i for i in sparta.build(SAMPLE)["requirements"]}


def test_sample_structure():
    data = sparta.build(SAMPLE)
    assert [i["ref"] for i in data["requirements"]] == [
        "tactic-rec", "tactic-ex", "REC-0001", "REC-0001.01", "EX-0002",
        "countermeasures", "CM0001", "CM0002",
    ]
    items = _items()
    assert items["tactic-rec"]["kind"] == "part" and items["tactic-rec"]["title"] == "Reconnaissance"
    assert items["REC-0001"]["parent_ref"] == "tactic-rec"
    assert items["REC-0001.01"]["parent_ref"] == "REC-0001" and items["REC-0001.01"]["text"] == "Sub text."
    assert items["CM0001"]["parent_ref"] == "countermeasures"


def test_countermeasure_text_prints_repeated_sustainment_once():
    items = _items()
    assert items["CM0002"]["text"] == (
        "Desc.\n\nPre-operations (government): G pre.\n\nSustainment (government and developer): Same."
    )
    assert "Sustainment (government): Gov.\n\nSustainment (developer): Dev." in items["CM0001"]["text"]


def test_sample_attribution_and_validates():
    data = sparta.build(SAMPLE)
    assert "The Aerospace Corporation. This work is reproduced and distributed with the permission of" in data["attribution"]
    attribution = data["attribution"]
    assert "The MITRE Corporation" in attribution and "v9.9" in attribution
    assert "©2022 The MITRE Corporation." in attribution
    assert "This project makes use of the MITRE ATT&CK ®." in attribution
    assert "Apache License, Version 2.0" in attribution
    assert "royalty-free license to use SPARTA" in attribution
    assert "provided that you reproduce Aerospace's copyright designation and this license in any such copy." in attribution
    assert "https://sparta.aerospace.org/v1.1/terms-of-service" in attribution
    assert "attack-website/master/NOTICE.txt" in attribution
    assert "https://attack.mitre.org/resources/terms-of-use/" in attribution
    _validate(data, "sample")
    assert len(data["defaults"]["Techniques"]["version_label"]) <= 100


def test_unknown_prefix_is_an_error():
    bad = {"objects": SAMPLE["objects"] + [_ap("ZZ-0001", "Odd", "Odd")]}
    with pytest.raises(ValueError):
        sparta.build(bad)


_SOURCE = sparta.DEFAULT_SOURCE


@pytest.mark.skipif(not _SOURCE.exists(), reason="SPARTA STIX file not saved")
def test_real_source_builds_and_validates():
    data = sparta.build(json.loads(_SOURCE.read_text(encoding="utf-8")))
    items = _validate(data, "sparta")
    tactics = [i for i in items if i["kind"] == "part" and i["instrument"] == "Techniques"]
    techs = [i for i in items if i["instrument"] == "Techniques" and i["kind"] == "section"]
    cms = [i for i in items if i["instrument"] == "Countermeasures" and i["kind"] == "section"]
    assert len(tactics) == 9
    assert len(techs) == 226
    assert len(cms) > 80
    assert "v4.0.1" in data["attribution"]
    assert all(i["text"] for i in techs + cms)
    assert "Gather Spacecraft Design Information" in {i["title"] for i in techs}


_OUT = REQUIREMENTS_DIR / "sparta.json"


@pytest.mark.skipif(not (_OUT.exists() and _SOURCE.exists()), reason="sparta.json not built yet")
def test_shipped_file_matches_source():
    shipped = json.loads(_OUT.read_text(encoding="utf-8"))
    assert shipped == sparta.build(json.loads(_SOURCE.read_text(encoding="utf-8")))
