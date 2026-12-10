import hashlib
import os
from contextlib import contextmanager
from importlib.resources import files
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

_pool = None


def pool():
    global _pool
    if _pool is None:
        _pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=0, max_size=6,
                               kwargs={"row_factory": dict_row}, timeout=6, open=True)
    return _pool


@contextmanager
def transaction(workspace=None):
    with pool().connection() as connection, connection.transaction():
        if workspace is not None:
            connection.execute("SELECT set_config('ledger.workspace', %s, true)", (str(workspace),))
        yield connection


def migrate():
    with transaction() as tx:
        tx.execute("SELECT pg_advisory_xact_lock(347881022)")
        tx.execute("CREATE TABLE IF NOT EXISTS ledger_schema(version text PRIMARY KEY)")
        for item in sorted(files("iceberg_ledger").joinpath("migrations").iterdir(), key=lambda item: item.name):
            if not item.name.endswith(".sql"):
                continue
            if not tx.execute("SELECT 1 FROM ledger_schema WHERE version=%s", (item.name,)).fetchone():
                tx.execute(item.read_text(encoding="utf-8"))
                tx.execute("INSERT INTO ledger_schema(version) VALUES (%s)", (item.name,))


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def add_workspace(tx, user_id, name):
    workspace = uuid4()
    tx.execute("INSERT INTO workspaces(id,name) VALUES (%s,%s)", (workspace, name))
    tx.execute("INSERT INTO memberships(workspace_id,user_id,role) VALUES (%s,%s,'owner')", (workspace, user_id))
    return workspace


if __name__ == "__main__":
    migrate()
