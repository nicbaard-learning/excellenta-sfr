"""SCF 2026.4 workbook: same layout as 2026.3, plus the changes in its ERRATA.

Reads the two shipped workbooks only (no database). 2026.4 adds 16 controls
and merges CHG-04.3 into CHG-04.4, so the loader can refresh 2026.3 in place.
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT / "secure-controls-framework-scf-2026-3.xlsx"
NEW = ROOT / "secure-controls-framework-scf-2026-4.xlsx"

pytestmark = pytest.mark.skipif(not (OLD.exists() and NEW.exists()), reason="SCF workbooks not present")

ADDED = {
    "AAT-44", "AAT-45", "IAC-03.4", "NET-05.3", "NET-41.6", "SEA-04.1", "TDA-20.5", "VPM-06.4",
    "VPM-18.1", "VPM-22", "VPM-22.1", "VPM-22.2", "VPM-23", "VPM-24", "VPM-25", "WEB-14",
}


@pytest.fixture(scope="module")
def wbs():
    old = openpyxl.load_workbook(OLD, read_only=True, data_only=True)
    new = openpyxl.load_workbook(NEW, read_only=True, data_only=True)
    yield old, new
    old.close()
    new.close()


def test_version_and_sheets(wbs):
    from app.importers.workbook import scf_sheet_name, scf_version, sources_sheet_name, versioned_sheet_name

    _, new = wbs
    assert scf_version(new) == "2026.4"
    assert scf_sheet_name(new) == "SCF 2026.4"
    assert sources_sheet_name(new)  # found
    assert versioned_sheet_name(new, "Evidence Request List") == "Evidence Request List 2026.4"
    assert versioned_sheet_name(new, "Assessment Objectives") == "Assessment Objectives 2026.4"


def test_sheet_set_unchanged_apart_from_version(wbs):
    old, new = wbs
    strip = lambda names, v: sorted(n.replace(v, "<v>") for n in names)  # noqa: E731
    assert strip(old.sheetnames, "2026.3") == strip(new.sheetnames, "2026.4")


def test_controls_match_errata(wbs):
    from app.importers.controls import read_control_rows

    old, new = wbs
    old_rows = read_control_rows(old)
    new_rows = read_control_rows(new)
    old_ids = {r["scf_id"] for r in old_rows}
    new_ids = {r["scf_id"] for r in new_rows}
    assert len(new_ids) == len(new_rows)  # no duplicate SCF #
    assert new_ids - old_ids == ADDED
    assert old_ids - new_ids == {"CHG-04.4"}  # ERRATA: 04.3 merged with 04.4; 04.3 is the survivor
    assert set(old_rows[0]) == set(new_rows[0])  # same columns read


def test_catalogue_codes_kept(wbs):
    from app.importers.catalogue import load_catalogue

    old, new = wbs
    from app.importers.framework_codes import pinned_code

    # The loader keeps a framework's code by its FDI (or the FDI it replaces),
    # so every 2026.3 framework must still resolve to its 2026.3 code.
    known = {e.fdi: e.code for e in load_catalogue(old)}
    kept = {pinned_code(e.fdi, known) for e in load_catalogue(new)}
    lost = sorted(set(known.values()) - kept)
    assert not lost, f"frameworks that would be dropped or recoded in 2026.4: {lost}"
