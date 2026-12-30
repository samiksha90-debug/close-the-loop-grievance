"""PostgreSQL integration tests against dedicated incursion_test database.

Skipped automatically unless TEST_DATABASE_URL is configured (never points to incursion_dev).
"""

import pytest
from sqlalchemy import text

from database.database import create_db_engine
from tests.conftest import get_test_database_url

_TEST_DB_URL = get_test_database_url()

pytestmark = pytest.mark.skipif(
    _TEST_DB_URL is None,
    reason="TEST_DATABASE_URL not configured; skipping live PostgreSQL incursion_test suite.",
)


def test_incursion_test_database_reachable_and_migrated() -> None:
    assert _TEST_DB_URL is not None
    engine = create_db_engine(_TEST_DB_URL)
    with engine.connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert version == "0006_notifications"
