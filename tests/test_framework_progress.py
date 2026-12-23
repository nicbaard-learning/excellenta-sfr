"""Frameworks page progress bar: target list and 'text loaded' status."""

from app.framework_targets import (
    HELD_FRAMEWORKS,
    HELD_STATUSES,
    TARGET_FRAMEWORKS,
    build_progress,
    build_progress_page,
)


def test_build_progress_counts_only_frameworks_with_text():
    frameworks = [
        {"id": 1, "code": "EMEA-ZA", "name": "POPIA"},
        {"id": 2, "code": "EU-GDPR", "name": "GDPR"},
    ]
    p = build_progress(frameworks, {1: 176})
    assert p["total"] == len(TARGET_FRAMEWORKS)
    assert p["done"] == 1
    assert p["percent"] == round(100 / len(TARGET_FRAMEWORKS))
    by_code = {i["code"]: i for i in p["items"]}
    assert by_code["EMEA-ZA"]["done"] and by_code["EMEA-ZA"]["provisions"] == 176
    assert not by_code["EU-GDPR"]["done"] and by_code["EU-GDPR"]["id"] == 2
    assert by_code["COBIT"]["id"] is None  # not in the given list


def test_target_codes_are_unique():
    codes = [c for c, _ in TARGET_FRAMEWORKS]
    assert len(codes) == len(set(codes))


def test_target_codes_exist_in_database():
    from app.database import SessionLocal
    from app.models.framework import Framework

    s = SessionLocal()
    try:
        found = {c for (c,) in s.query(Framework.code).filter(
            Framework.code.in_([c for c, _ in TARGET_FRAMEWORKS])).all()}
    finally:
        s.close()
    missing = [c for c, _ in TARGET_FRAMEWORKS if c not in found]
    assert not missing, f"target codes not in frameworks table: {missing}"


def test_progress_page_groups_done_and_held():
    frameworks = [
        {"id": 1, "code": "EMEA-ZA", "name": "POPIA"},
        {"id": 2, "code": "ISO27001", "name": "ISO 27001"},
        {"id": 3, "code": "COBIT", "name": "COBIT"},
        {"id": 4, "code": "EU-GDPR", "name": "GDPR"},
    ]
    page = build_progress_page(frameworks, {1: 176, 3: 5})
    assert [d["code"] for d in page["done"]] == ["COBIT", "EMEA-ZA"]
    held = {t: [h["code"] for h in g] for t, g in page["held_groups"]}
    # COBIT now has text, so it leaves the held list
    assert "COBIT" not in sum(held.values(), [])
    assert "ISO27001" in held["Needs permission or licence"]
    assert "todo" not in page


def test_held_codes_are_unique_and_known_statuses():
    codes = [h[0] for h in HELD_FRAMEWORKS]
    assert len(codes) == len(set(codes))
    assert all(h[2] in HELD_STATUSES for h in HELD_FRAMEWORKS)


def test_frameworks_page_links_to_progress_page():
    from fastapi.testclient import TestClient

    from app.main import app

    r = TestClient(app).get("/frameworks")
    assert r.status_code == 200
    assert 'href="/framework-progress"' in r.text
    assert "frameworks with text loaded" in r.text
    assert "target framework" not in r.text.lower()


def test_progress_page_renders():
    from fastapi.testclient import TestClient

    from app.main import app

    r = TestClient(app).get("/framework-progress")
    assert r.status_code == 200
    assert 'id="progress-done"' in r.text
    assert "POPIA" in r.text
    assert "target framework" not in r.text.lower()
    assert "Needs permission or licence" in r.text
