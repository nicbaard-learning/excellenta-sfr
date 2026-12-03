"""Shared test setup. Gives the sign-in check (and any test) a way to start the app.

`app`: the FastAPI app with the site gate switched on and a test key set, so a
visitor without the key is turned away from everything except the public routes
listed in public_routes.txt. `client`: a TestClient for it that follows no redirects.
Tests that build their own TestClient (test_site_auth.py) are not affected.
"""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app as _app

TEST_KEY = "test-key-conftest-0123456789"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(settings, "sfr_api_key", TEST_KEY)
    monkeypatch.setattr(settings, "sfr_auth_enforce", True)
    return _app


@pytest.fixture
def client(app):
    return TestClient(app, follow_redirects=False)
