"""Execute bounded SELECT queries against one shipped sample database."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import time

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError

DB_PATH = Path(__file__).resolve().parents[3] / "data" / "enterprise_ops.db"
TABLES = {"customers", "orders", "inventory"}
FUNCTIONS = {"abs", "avg", "coalesce", "count", "lower", "max", "min", "round", "sum", "upper"}

def authorize(action: int, first: str | None, second: str | None, database: str | None,
              source: str | None) -> int:
    """SQLite calls this during preparation of the parsed statement."""
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and database == "main" and first in TABLES:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and second in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY

def read_query(sql_query: str, database: Path = DB_PATH) -> dict:
    """Enforce a single allowlisted SELECT and return at most 50 rows."""
    if len(sql_query) > 3000 or ";" in sql_query or not re.match(r"\s*SELECT\b", sql_query, re.I):
        return {"error": "Only one SELECT statement without a semicolon is allowed."}
    try:
        statements = parse(sql_query, dialect="sqlite")
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            return {"error": "The SQL parser accepts one SELECT statement only."}
        if any(statement.key in {"insert", "update", "delete", "drop", "create", "alter",
                                 "attach", "detach", "pragma", "command", "into"}
               for statement in statements[0].walk()):
            return {"error": "The SQL parser rejected an unsupported operation."}
        with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.5)) as db:
            db.execute("PRAGMA query_only = ON")
            db.execute("PRAGMA trusted_schema = OFF")
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 32_768)
            db.set_authorizer(authorize)
            deadline = time.monotonic() + 0.5
            db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            cursor = db.execute(sql_query)
            columns = [item[0] for item in cursor.description]
            rows = cursor.fetchmany(51)
        return {"columns": columns, "rows": [list(row) for row in rows[:50]], "truncated": len(rows) > 50}
    except (sqlite3.Error, SqlglotError, ValueError, OSError, OverflowError, RecursionError):
        return {"error": "Query rejected, exceeded its limits, or sample data is unavailable."}
