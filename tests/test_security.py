from contextlib import closing
import sqlite3

import pytest

from src.server.tools.math_tool import calculate
from src.server.tools.sql_tool import DB_PATH, authorize, read_query

@pytest.mark.parametrize("statement", [
    "SELECT 1; SELECT 2", "PRAGMA table_info(orders)", "SELECT name FROM sqlite_master",
    "SELECT randomblob(100)",
])
def test_sql_rejects_stacking_and_access_outside_allowlist(statement):
    result = read_query(statement)
    assert "error" in result and str(DB_PATH) not in result["error"]

@pytest.mark.parametrize("action", [sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_INSERT,
                                    sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE])
def test_sql_authorizer_denies_mutation_categories(action):
    assert authorize(action, "orders", None, "main", None) == sqlite3.SQLITE_DENY

def test_sqlite_connection_really_is_read_only():
    with closing(sqlite3.connect(DB_PATH.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("CREATE TABLE readonly_check (n INTEGER)")

@pytest.mark.parametrize("expression", ["max(2, 3)", "(1).real", "True + 1", "2 ** 5000", "2 / 0"])
def test_math_rejects_unsupported_node_types_and_unbounded_operations(expression):
    assert "error" in calculate(expression)
