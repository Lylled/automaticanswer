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

# The error for a row rejected by a policy. A missing GRANT raises the same SQLSTATE (42501)
# with "permission denied", so the tests match the message to know which one happened.
RLS_VIOLATION = "violates row-level security policy"

# Tenant tables: ordinary or partitioned tables in any non-system schema that have a
# company_id column, plus companies itself.
TENANT_TABLES_SQL = """
    SELECT c.oid, n.nspname || '.' || c.relname
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r', 'p')
      AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_%'
      AND (c.relname = 'companies' OR EXISTS (
          SELECT 1 FROM pg_attribute a
          WHERE a.attrelid = c.oid AND a.attname = 'company_id' AND NOT a.attisdropped))
"""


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
    assert app_conn.execute("SELECT current_setting('app.company_id', true)").fetchone() == ("",)
    assert app_conn.execute("SELECT count(*) FROM properties").fetchone() == (0,)


def test_same_connection_switches_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with tenant_transaction(app_conn, company_ids.a) as c:
        c.execute("SELECT 1")
    with tenant_transaction(app_conn, company_ids.b) as c:
        names = [r[0] for r in c.execute("SELECT name FROM properties")]
    assert names == ["Property B1"]


def test_company_can_insert_and_update_own_rows(app_conn: Conn, company_ids: CompanyIds) -> None:
    # Proves the grants work, so the rejection tests below fail because of RLS.
    with tenant_transaction(app_conn, company_ids.a) as c:
        row = c.execute(
            "INSERT INTO properties (company_id, name) VALUES (%s, 'tmp') RETURNING id",
            (company_ids.a,),
        ).fetchone()
        assert row is not None
        updated = c.execute("UPDATE properties SET name = 'tmp2' WHERE id = %s", (row[0],))
        assert updated.rowcount == 1
        deleted = c.execute("DELETE FROM properties WHERE id = %s", (row[0],))
        assert deleted.rowcount == 1


def test_cannot_change_or_delete_other_company_rows(
    app_conn: Conn, company_ids: CompanyIds, migrated_admin_conn: Conn
) -> None:
    with tenant_transaction(app_conn, company_ids.a) as c:
        updated = c.execute(
            "UPDATE properties SET name = 'hacked' WHERE company_id = %s", (company_ids.b,)
        )
        deleted = c.execute("DELETE FROM properties WHERE company_id = %s", (company_ids.b,))
    assert (updated.rowcount, deleted.rowcount) == (0, 0)
    names = migrated_admin_conn.execute(
        "SELECT name FROM properties WHERE company_id = %s", (company_ids.b,)
    ).fetchall()
    assert names == [("Property B1",)]


def test_cannot_insert_for_other_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege, match=RLS_VIOLATION),
        tenant_transaction(app_conn, company_ids.a) as c,
    ):
        c.execute("INSERT INTO properties (company_id, name) VALUES (%s, 'x')", (company_ids.b,))


def test_cannot_insert_without_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match=RLS_VIOLATION):
        app_conn.execute(
            "INSERT INTO properties (company_id, name) VALUES (%s, 'x')", (company_ids.a,)
        )


def test_cannot_update_rows_into_other_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege, match=RLS_VIOLATION),
        tenant_transaction(app_conn, company_ids.a) as c,
    ):
        c.execute("UPDATE properties SET company_id = %s", (company_ids.b,))


def test_companies_table_shows_only_own_company(app_conn: Conn, company_ids: CompanyIds) -> None:
    with tenant_transaction(app_conn, company_ids.b) as c:
        assert c.execute("SELECT id FROM companies").fetchall() == [(company_ids.b,)]


def test_app_user_cannot_bypass_rls(migrated_admin_conn: Conn) -> None:
    rows = migrated_admin_conn.execute(
        "SELECT rolname, rolsuper, rolbypassrls FROM pg_roles "
        "WHERE rolname IN ('app_user', 'guest_rag_owner') ORDER BY rolname"
    ).fetchall()
    assert rows == [("app_user", False, False), ("guest_rag_owner", False, False)]
    owners = migrated_admin_conn.execute(
        "SELECT count(*) FROM pg_class c JOIN pg_roles r ON r.oid = c.relowner "
        "WHERE r.rolname = 'app_user'"
    ).fetchone()
    assert owners == (0,)


def test_every_tenant_table_has_forced_rls_and_a_tenant_policy(migrated_admin_conn: Conn) -> None:
    # Guard test: a new tenant table without RLS, or with a policy that does not compare
    # with app.company_id (such as USING (true)), makes this fail.
    tables = migrated_admin_conn.execute(TENANT_TABLES_SQL).fetchall()
    assert {name for _, name in tables} >= {"public.companies", "public.properties"}
    problems = []
    for oid, name in tables:
        enabled, forced = migrated_admin_conn.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = %s", (oid,)
        ).fetchone() or (False, False)
        if not (enabled and forced):
            problems.append(f"{name}: RLS not enabled and forced")
        policies = migrated_admin_conn.execute(
            "SELECT polname, polpermissive, pg_get_expr(polqual, polrelid), "
            "pg_get_expr(polwithcheck, polrelid) FROM pg_policy WHERE polrelid = %s",
            (oid,),
        ).fetchall()
        if not policies:
            problems.append(f"{name}: no policy")
        for polname, permissive, using, check in policies:
            exprs = [using, check] if permissive else [e for e in (using, check) if e]
            if not all(e and "app.company_id" in e for e in exprs):
                problems.append(f"{name}.{polname}: does not compare with app.company_id")
    assert problems == []


def test_no_object_runs_with_rls_bypassing_rights(migrated_admin_conn: Conn) -> None:
    # Superusers and BYPASSRLS roles skip RLS. A view runs with its owner's rights and a
    # SECURITY DEFINER function with its creator's, so if such a role owned one of them,
    # app_user could read every company's rows through it. Tenant tables must not be
    # owned by such a role either, or FORCE ROW LEVEL SECURITY would have no effect.
    rows = migrated_admin_conn.execute(
        f"""
        SELECT 'table ' || t.name FROM ({TENANT_TABLES_SQL}) AS t(oid, name)
        JOIN pg_class c ON c.oid = t.oid JOIN pg_roles r ON r.oid = c.relowner
        WHERE r.rolsuper OR r.rolbypassrls
        UNION ALL
        SELECT 'view ' || n.nspname || '.' || c.relname
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_roles r ON r.oid = c.relowner
        WHERE c.relkind IN ('v', 'm') AND (r.rolsuper OR r.rolbypassrls)
          AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_%'
        UNION ALL
        SELECT 'security definer function ' || n.nspname || '.' || p.proname
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        JOIN pg_roles r ON r.oid = p.proowner
        WHERE p.prosecdef AND (r.rolsuper OR r.rolbypassrls)
          AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_%'
        """.encode()
    ).fetchall()
    assert rows == []


def test_view_created_by_owner_role_respects_rls(migrated_database: TestDatabase) -> None:
    # The reviewer's attack: a view over a tenant table, read by app_user with no company
    # set. Owned by guest_rag_owner it must return no rows. Everything is rolled back.
    with psycopg.connect(migrated_database.admin_url) as conn:
        conn.execute("SET LOCAL ROLE guest_rag_owner")
        conn.execute("CREATE VIEW all_properties AS SELECT * FROM properties")
        conn.execute("GRANT SELECT ON all_properties TO app_user")
        conn.execute("SET LOCAL ROLE app_user")
        assert conn.execute("SELECT count(*) FROM all_properties").fetchone() == (0,)
        conn.rollback()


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


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE companies SET name = name",
        "DELETE FROM companies",
        "INSERT INTO companies (name) VALUES ('New')",
    ],
)
def test_app_user_can_only_read_companies(
    app_conn: Conn, company_ids: CompanyIds, statement: str
) -> None:
    # Least privilege: nothing in the application changes the companies table yet.
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege, match="permission denied"),
        tenant_transaction(app_conn, company_ids.a) as c,
    ):
        c.execute(statement.encode())


def test_public_cannot_connect_or_create_temp_tables(migrated_admin_conn: Conn) -> None:
    # PostgreSQL grants CONNECT and TEMPORARY on every database to PUBLIC (every role) by
    # default. acldefault() supplies those defaults when no privileges were changed.
    public_privileges = migrated_admin_conn.execute(
        """
        SELECT a.privilege_type FROM pg_database d,
            aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) a
        WHERE d.datname = current_database() AND a.grantee = 0
        """
    ).fetchall()
    assert public_privileges == []
    temp = migrated_admin_conn.execute(
        "SELECT has_database_privilege('app_user', current_database(), 'TEMPORARY')"
    ).fetchone()
    assert temp == (False,)
