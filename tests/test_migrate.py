import threading
from pathlib import Path
from typing import Any

import psycopg
import pytest

from guest_rag.db.migrate import (
    MIGRATIONS_DIR,
    Migration,
    MigrationError,
    apply_migrations,
    discover_migrations,
    main,
    set_app_password,
)
from tests.conftest import TEST_APP_PASSWORD, TestDatabase, create_database, drop_database

Conn = psycopg.Connection[tuple[Any, ...]]


def test_discover_sorts_by_version(tmp_path: Path) -> None:
    (tmp_path / "002_b.sql").write_text("SELECT 2;")
    (tmp_path / "001_a.sql").write_text("SELECT 1;")
    assert [m.version for m in discover_migrations(tmp_path)] == [1, 2]
    assert discover_migrations(tmp_path)[0].name == "a"


def test_discover_rejects_bad_file_name(tmp_path: Path) -> None:
    (tmp_path / "1-initial.sql").write_text("SELECT 1;")
    with pytest.raises(MigrationError, match=r"1-initial\.sql"):
        discover_migrations(tmp_path)


def test_discover_rejects_duplicate_version(tmp_path: Path) -> None:
    (tmp_path / "001_a.sql").write_text("SELECT 1;")
    (tmp_path / "001_b.sql").write_text("SELECT 1;")
    with pytest.raises(MigrationError, match="001"):
        discover_migrations(tmp_path)


def test_discover_ignores_non_sql_files(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("x")
    assert discover_migrations(tmp_path) == []


@pytest.mark.db
def test_apply_runs_pending_and_records_them(scratch_conn: Conn) -> None:
    ms = [Migration(1, "t", "CREATE TABLE t1 (id int);")]
    assert apply_migrations(scratch_conn, ms) == [1]
    rows = scratch_conn.execute("SELECT version, name FROM schema_migrations").fetchall()
    assert rows == [(1, "t")]


@pytest.mark.db
def test_apply_twice_is_noop(scratch_conn: Conn) -> None:
    ms = [Migration(1, "t", "CREATE TABLE t1 (id int);")]
    apply_migrations(scratch_conn, ms)
    assert apply_migrations(scratch_conn, ms) == []


@pytest.mark.db
def test_failed_migration_is_rolled_back_and_not_recorded(scratch_conn: Conn) -> None:
    bad = [
        Migration(1, "ok", "CREATE TABLE t1 (id int);"),
        Migration(2, "bad", "CREATE TABLE t2 (id int); SELECT * FROM missing_table;"),
    ]
    with pytest.raises(MigrationError, match="002_bad"):
        apply_migrations(scratch_conn, bad)
    assert scratch_conn.execute("SELECT version FROM schema_migrations").fetchall() == [(1,)]
    assert scratch_conn.execute("SELECT to_regclass('t2')").fetchone() == (None,)
    fixed = [bad[0], Migration(2, "bad", "CREATE TABLE t2 (id int);")]
    assert apply_migrations(scratch_conn, fixed) == [2]


@pytest.mark.db
def test_concurrent_runs_apply_each_migration_once(
    scratch_database: TestDatabase, scratch_conn: Conn
) -> None:
    # The sleep keeps the first run inside its transaction long enough for the second run
    # to reach the same migration. Without the lock both would run CREATE TABLE t1 and
    # the second would fail with "relation already exists".
    ms = [Migration(1, "slow", "SELECT pg_sleep(0.3); CREATE TABLE t1 (id int);")]
    start = threading.Barrier(2)
    results: list[list[int]] = []
    errors: list[BaseException] = []

    def run() -> None:
        try:
            with psycopg.connect(scratch_database.admin_url, autocommit=True) as conn:
                start.wait()
                results.append(apply_migrations(conn, ms))
        except BaseException as e:
            errors.append(e)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()

    assert errors == []
    assert sorted(v for r in results for v in r) == [1]
    assert scratch_conn.execute("SELECT count(*) FROM schema_migrations").fetchone() == (1,)


@pytest.mark.db
def test_apply_refuses_connection_without_autocommit(scratch_database: TestDatabase) -> None:
    with (
        psycopg.connect(scratch_database.admin_url) as conn,
        pytest.raises(MigrationError, match="autocommit"),
    ):
        apply_migrations(conn, [Migration(1, "t", "CREATE TABLE t1 (id int);")])


def test_cli_reports_missing_settings_without_traceback(capsys: pytest.CaptureFixture[str]) -> None:
    assert main({}) == 1
    err = capsys.readouterr().err
    assert "ADMIN_DATABASE_URL" in err and "Traceback" not in err


@pytest.mark.db
def test_cli_reports_unreachable_database(capsys: pytest.CaptureFixture[str]) -> None:
    env = {
        "ADMIN_DATABASE_URL": "postgresql://postgres:s3cret@127.0.0.1:1/x",
        "APP_DB_PASSWORD": "pw",
    }
    assert main(env) == 1
    err = capsys.readouterr().err
    assert "Cannot connect" in err and "s3cret" not in err


@pytest.mark.db
def test_cli_applies_then_reports_up_to_date(
    server_admin_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    db = create_database(server_admin_url, "guest_rag_test_cli")
    try:
        env = {"ADMIN_DATABASE_URL": db.admin_url, "APP_DB_PASSWORD": "cli-password"}
        assert main(env) == 0
        expected = ", ".join(
            f"{m.version:03d}_{m.name}" for m in discover_migrations(MIGRATIONS_DIR)
        )
        assert expected.startswith("001_extensions_and_roles, 002_tenancy")
        assert capsys.readouterr().out.strip() == f"Applied: {expected}"
        assert main(env) == 0
        assert capsys.readouterr().out.strip() == "Up to date"
    finally:
        drop_database(server_admin_url, db.name)
        # app_user is shared by the whole server: restore the password other tests use.
        with psycopg.connect(server_admin_url, autocommit=True) as conn:
            set_app_password(conn, TEST_APP_PASSWORD)


@pytest.mark.db
def test_cli_reports_password_failure_without_traceback(
    server_admin_url: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail(conn: Conn, password: str) -> None:
        raise psycopg.errors.InsufficientPrivilege("permission denied to alter role")

    monkeypatch.setattr("guest_rag.db.migrate.set_app_password", fail)
    db = create_database(server_admin_url, "guest_rag_test_cli")
    try:
        env = {"ADMIN_DATABASE_URL": db.admin_url, "APP_DB_PASSWORD": "pw"}
        assert main(env) == 1
        err = capsys.readouterr().err
        assert "app_user password" in err and "Traceback" not in err
    finally:
        drop_database(server_admin_url, db.name)
