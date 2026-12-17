"""Tenant isolation: each company sees and changes only its own rows.

All tests connect as app_user (the application's role) unless they check the setup itself.
"""

from typing import Any

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from guest_rag.db.migrate import set_app_password
from guest_rag.db.tenant import tenant_transaction
from tests.conftest import TEST_APP_PASSWORD, CompanyIds, TestDatabase

Conn = psycopg.Connection[tuple[Any, ...]]
pytestmark = pytest.mark.db


def test_company_sees_only_own_properties(app_conn: Conn, company_ids: CompanyIds) -> None:
    with tenant_transaction(app_conn, company_ids.a) as c:
        names = [r[0] for r in c.execute("SELECT name FROM properties")]
    assert names == ["Property A1"]


def test_no_company_set_returns_no_rows(app_conn: Conn) -> None:
    assert app_conn.execute("SELECT count(*) FROM properties").fetchone() == (0,)


def test_reused_connection_does_not_leak_previous_company(
    app_conn: Conn, company_ids: CompanyIds
) -> None:
    with tenant_transaction(app_conn, company_ids.a) as c:
        c.execute("SELECT 1")
    # After the transaction the setting is '' (not NULL) on this connection.
    assert app_conn.execute("SELECT count(*) FROM properties").fetchone() == (0,)


def test_cannot_insert_for_other_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        tenant_transaction(app_conn, company_ids.a) as c,
    ):
        c.execute("INSERT INTO properties (company_id, name) VALUES (%s, 'x')", (company_ids.b,))


def test_cannot_insert_without_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app_conn.execute(
            "INSERT INTO properties (company_id, name) VALUES (%s, 'x')", (company_ids.a,)
        )


def test_cannot_update_rows_into_other_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        tenant_transaction(app_conn, company_ids.a) as c,
    ):
        c.execute("UPDATE properties SET company_id = %s", (company_ids.b,))


def test_companies_table_shows_only_own_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with tenant_transaction(app_conn, company_ids.b) as c:
        assert c.execute("SELECT id FROM companies").fetchall() == [(company_ids.b,)]


def test_app_user_cannot_bypass_rls(migrated_admin_conn: Conn) -> None:
    row = migrated_admin_conn.execute(
        "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'app_user'"
    ).fetchone()
    assert row == (False, False)
    owners = migrated_admin_conn.execute(
        "SELECT count(*) FROM pg_tables WHERE schemaname = 'public' AND tableowner = 'app_user'"
    ).fetchone()
    assert owners == (0,)


def test_every_tenant_table_has_forced_rls(migrated_admin_conn: Conn) -> None:
    # Guard test: every table in public that has a company_id column, plus companies.
    # A new tenant table without RLS makes this fail.
    rows = migrated_admin_conn.execute(
        """
        SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
          AND (c.relname = 'companies' OR EXISTS (
              SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname = 'company_id'))
        """
    ).fetchall()
    assert {r[0] for r in rows} >= {"companies", "properties"}
    assert all(r[1] and r[2] for r in rows), rows


def test_app_password_with_quotes_works(
    migrated_admin_conn: Conn, migrated_database: TestDatabase
) -> None:
    password = 'it\'s "tricky"'
    set_app_password(migrated_admin_conn, password)
    try:
        url = make_conninfo(migrated_database.app_url, password=password)
        with psycopg.connect(url) as c:
            assert c.execute("SELECT current_user").fetchone() == ("app_user",)
    finally:
        set_app_password(migrated_admin_conn, TEST_APP_PASSWORD)


def test_tenant_transaction_refuses_to_nest(app_conn: Conn, company_ids: CompanyIds) -> None:
    with app_conn.transaction(), pytest.raises(RuntimeError):  # noqa: SIM117
        with tenant_transaction(app_conn, company_ids.a):
            pass
