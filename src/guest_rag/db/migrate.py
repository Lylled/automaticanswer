"""Migration runner for numbered SQL files in ``migrations/``.

A migration is a file named ``NNN_name.sql``. Files are applied in version order and each
applied version is recorded in the ``schema_migrations`` table.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg

# src/guest_rag/db/migrate.py -> repository root -> migrations/
MIGRATIONS_DIR = Path(__file__).resolve().parents[3] / "migrations"

# Any fixed number works; every migration run must use the same one.
_ADVISORY_LOCK_KEY = 7_316_001

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version int PRIMARY KEY,
    name text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""

_FILE_NAME = re.compile(r"^(\d{3})_([a-z0-9_]+)\.sql$")


class MigrationError(Exception):
    """A migration file is invalid or a migration failed."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str


def discover_migrations(directory: Path) -> list[Migration]:
    """Read every ``*.sql`` file in ``directory``, sorted by version.

    Raises MigrationError for a badly named file or a version used twice, so a typo
    cannot silently skip a migration.
    """
    migrations: dict[int, Migration] = {}
    for path in sorted(directory.glob("*.sql")):
        match = _FILE_NAME.match(path.name)
        if match is None:
            raise MigrationError(
                f"Invalid migration file name: {path.name} (expected NNN_name.sql)"
            )
        version = int(match.group(1))
        if version in migrations:
            raise MigrationError(f"Duplicate migration version {version:03d}: {path.name}")
        migrations[version] = Migration(version, match.group(2), path.read_text(encoding="utf-8"))
    return [migrations[v] for v in sorted(migrations)]


def apply_migrations(conn: psycopg.Connection[Any], migrations: list[Migration]) -> list[int]:
    """Apply the migrations that have not been applied yet; return their versions.

    Each migration runs in its own transaction together with its ``schema_migrations`` row,
    so a failed migration leaves no trace and can be fixed and run again.

    Each transaction first takes a transaction-level advisory lock. If two processes migrate
    at the same time, the second waits for the lock, then sees the version recorded by the
    first and skips it. The lock is released automatically at commit or rollback.

    The connection must be in autocommit mode. Otherwise ``conn.transaction()`` would only
    create savepoints inside an outer transaction, and neither the commits nor the lock
    release would happen when this function expects.
    """
    if not conn.autocommit:
        raise MigrationError("apply_migrations needs a connection in autocommit mode")

    applied: list[int] = []
    for migration in migrations:
        label = f"{migration.version:03d}_{migration.name}"
        try:
            with conn.transaction():
                conn.execute("SELECT pg_advisory_xact_lock(%s)", (_ADVISORY_LOCK_KEY,))
                conn.execute(_CREATE_TABLE)
                done = conn.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = %s", (migration.version,)
                ).fetchone()
                if done is not None:
                    continue
                # Passed as bytes: psycopg's type hints accept only literal strings or bytes
                # as a query, which guards against building SQL from user input.
                conn.execute(migration.sql.encode())
                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (%s, %s)",
                    (migration.version, migration.name),
                )
        except psycopg.Error as e:
            raise MigrationError(f"Migration {label} failed: {e}") from e
        applied.append(migration.version)
    return applied
