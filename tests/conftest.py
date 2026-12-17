"""Test database fixtures.

Tests that need PostgreSQL are marked ``@pytest.mark.db`` and get their database through
these fixtures. The server is given in TEST_ADMIN_DATABASE_URL (a superuser URL to the
db-test service). Without it the tests are skipped locally, but in CI (where the CI
variable is set) a missing URL is an error, so database tests can never be skipped silently.
"""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

TEST_APP_PASSWORD = "test-app-password"
SCRATCH_DATABASE = "guest_rag_test_scratch"


@dataclass(frozen=True)
class TestDatabase:
    __test__ = False  # not a test class, despite the name

    name: str
    admin_url: str  # this database, as the superuser
    app_url: str  # this database, as app_user


def create_database(server_admin_url: str, name: str) -> TestDatabase:
    """Drop the database if it exists and create it empty."""
    with psycopg.connect(server_admin_url, autocommit=True) as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
        )
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    admin_url = make_conninfo(server_admin_url, dbname=name)
    app_url = make_conninfo(admin_url, user="app_user", password=TEST_APP_PASSWORD)
    return TestDatabase(name=name, admin_url=admin_url, app_url=app_url)


def drop_database(server_admin_url: str, name: str) -> None:
    with psycopg.connect(server_admin_url, autocommit=True) as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
        )


@pytest.fixture(scope="session")
def server_admin_url() -> str:
    url = os.environ.get("TEST_ADMIN_DATABASE_URL", "").strip()
    if not url:
        if os.environ.get("CI"):
            pytest.fail("TEST_ADMIN_DATABASE_URL is required in CI")
        pytest.skip("set TEST_ADMIN_DATABASE_URL or run make db-up")
    return url


@pytest.fixture(scope="session")
def scratch_database(server_admin_url: str) -> Iterator[TestDatabase]:
    """An empty database for migration runner tests."""
    db = create_database(server_admin_url, SCRATCH_DATABASE)
    yield db
    drop_database(server_admin_url, db.name)


@pytest.fixture
def scratch_conn(scratch_database: TestDatabase) -> Iterator[psycopg.Connection[tuple[Any, ...]]]:
    """Superuser connection to the scratch database with an empty public schema."""
    with psycopg.connect(scratch_database.admin_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        yield conn
