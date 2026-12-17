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

from guest_rag.db.migrate import (
    MIGRATIONS_DIR,
    apply_migrations,
    discover_migrations,
    set_app_password,
)

TEST_APP_PASSWORD = "test-app-password"
SCRATCH_DATABASE = "guest_rag_test_scratch"
MIGRATED_DATABASE = "guest_rag_test"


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


@dataclass(frozen=True)
class CompanyIds:
    a: int
    b: int


@pytest.fixture(scope="session")
def migrated_database(server_admin_url: str) -> Iterator[TestDatabase]:
    """A database with all migrations applied and two companies with one property each.

    The seed rows are inserted as the superuser, which is not subject to RLS.
    """
    db = create_database(server_admin_url, MIGRATED_DATABASE)
    with psycopg.connect(db.admin_url, autocommit=True) as conn:
        apply_migrations(conn, discover_migrations(MIGRATIONS_DIR))
        set_app_password(conn, TEST_APP_PASSWORD)
        for company, prop in [("Company A", "Property A1"), ("Company B", "Property B1")]:
            conn.execute(
                "WITH c AS (INSERT INTO companies (name) VALUES (%s) RETURNING id) "
                "INSERT INTO properties (company_id, name) SELECT id, %s FROM c",
                (company, prop),
            )
    yield db
    drop_database(server_admin_url, db.name)


@pytest.fixture(scope="session")
def company_ids(migrated_database: TestDatabase) -> CompanyIds:
    with psycopg.connect(migrated_database.admin_url) as conn:
        rows: dict[str, int] = dict(conn.execute("SELECT name, id FROM companies").fetchall())
    return CompanyIds(a=rows["Company A"], b=rows["Company B"])


@pytest.fixture
def migrated_admin_conn(
    migrated_database: TestDatabase,
) -> Iterator[psycopg.Connection[tuple[Any, ...]]]:
    """Superuser connection to the migrated database."""
    with psycopg.connect(migrated_database.admin_url, autocommit=True) as conn:
        yield conn


@pytest.fixture
def app_conn(migrated_database: TestDatabase) -> Iterator[psycopg.Connection[tuple[Any, ...]]]:
    """Connection to the migrated database as app_user, the role the application uses."""
    with psycopg.connect(migrated_database.app_url, autocommit=True) as conn:
        yield conn
