"""TOGAF 10 and SABSA are framework rows without text or SCF links."""
import json
from pathlib import Path

import pytest

from app.importers.framework_codes import LOCAL_ONLY_CODES
from app.importers.requirements import _validate

DIR = Path(__file__).resolve().parents[1] / "data" / "requirements"


@pytest.mark.parametrize("code,name", [("TOGAF-10", "togaf-10"), ("SABSA", "sabsa")])
def test_row_only_file(code, name):
    data = json.loads((DIR / f"{name}.json").read_text(encoding="utf-8"))
    assert data["framework_code"] == code
    assert data["framework"]["name"].strip()
    assert _validate(data, name) == []
    assert code in LOCAL_ONLY_CODES
