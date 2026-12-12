"""The update banner compares GitHub's latest tag with the SCF release loaded in the database."""

from app.services.github_service import is_newer_release


def test_same_release_is_not_news():
    assert is_newer_release("2026.4", "2026.4") is False
    assert is_newer_release("v2026.4", "2026.4") is False


def test_patch_tag_is_same_release():
    assert is_newer_release("2026.4.1", "2026.4") is False


def test_later_release_is_news():
    assert is_newer_release("2026.5", "2026.4") is True
    assert is_newer_release("2027.1", "2026.4") is True


def test_older_tag_is_not_news():
    assert is_newer_release("2026.3", "2026.4") is False


def test_nothing_loaded_or_no_tag():
    assert is_newer_release("2026.4", None) is True
    assert is_newer_release(None, "2026.4") is False


def test_unparseable_tag_falls_back_to_differs():
    assert is_newer_release("latest", "2026.4") is True
    assert is_newer_release("2026.4", "2026.4") is False
