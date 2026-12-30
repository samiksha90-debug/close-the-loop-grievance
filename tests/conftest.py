"""Pytest fixtures for Incursion unit, API, and optional PostgreSQL integration tests."""

import os
from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.main import app
from database.database import get_db


@pytest.fixture(scope="session")
def api_client() -> Generator[TestClient, None, None]:
    """FastAPI TestClient with isolated mock DB dependency when TEST_DATABASE_URL is unset."""
    def _mock_db() -> Generator[Session, None, None]:
        yield MagicMock(spec=Session)

    app.dependency_overrides[get_db] = _mock_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def get_test_database_url() -> str | None:
    """Return TEST_DATABASE_URL only if configured and NOT pointing to incursion_dev."""
    url = os.getenv("TEST_DATABASE_URL", "").strip()
    if not url:
        return None
    if "incursion_dev" in url.lower():
        raise RuntimeError("SAFETY VIOLATION: TEST_DATABASE_URL must never point to incursion_dev!")
    return url
