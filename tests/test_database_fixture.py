from typing import Any

import psycopg
import pytest


@pytest.mark.db
def test_scratch_database_is_reachable(scratch_conn: psycopg.Connection[tuple[Any, ...]]) -> None:
    row = scratch_conn.execute("SELECT current_database()").fetchone()
    assert row == ("guest_rag_test_scratch",)


@pytest.mark.db
def test_pgvector_is_available(scratch_conn: psycopg.Connection[tuple[Any, ...]]) -> None:
    row = scratch_conn.execute(
        "SELECT 1 FROM pg_available_extensions WHERE name = 'vector'"
    ).fetchone()
    assert row == (1,)
