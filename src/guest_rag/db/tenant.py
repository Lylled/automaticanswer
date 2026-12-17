"""Tenant-scoped transactions.

Row-level security policies only show rows of the company stored in the ``app.company_id``
setting. ``tenant_transaction`` sets it for exactly one transaction.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.pq import TransactionStatus


@contextmanager
def tenant_transaction(
    conn: psycopg.Connection[Any], company_id: int
) -> Iterator[psycopg.Connection[Any]]:
    """Run the block in a new transaction where only ``company_id``'s rows are visible.

    The setting is local to the transaction (``set_config(..., true)``, the same as
    ``SET LOCAL``), so it ends with the commit or rollback and cannot leak to the next
    user of the connection.

    Raises RuntimeError if the connection is already in a transaction: a nested
    ``conn.transaction()`` is only a savepoint, and the setting would then stay in force
    until the outer transaction ends.
    """
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("tenant_transaction must not be opened inside another transaction")
    with conn.transaction():
        conn.execute("SELECT set_config('app.company_id', %s, true)", (str(company_id),))
        yield conn
