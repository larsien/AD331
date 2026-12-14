"""Read-only, bounded queries over the synthetic enterprise database."""

import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

DATABASE = Path(__file__).resolve().parents[3] / "data" / "enterprise_ops.db"
MAX_QUERY = 2_000
MAX_ROWS = 50
MAX_RESULT_BYTES = 12_000
QUERY_SECONDS = 0.20
TABLES = {"customers", "orders", "products", "inventory"}
FUNCTIONS = {"abs", "avg", "coalesce", "count", "ifnull", "length", "lower",
             "max", "min", "nullif", "round", "sum", "total", "upper"}
AST_FUNCTIONS = FUNCTIONS | {"and", "case", "cast", "if", "or"}
REJECTED = {"ok": False, "error": "SQL rejected. Use one read-only SELECT on the logistics tables."}


def authorize(action, first, second, database, source):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and first.lower() in TABLES and database in {"main", None}:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and second and second.lower() in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def query_database(sql_query: str, *, database: Path = DATABASE) -> dict:
    if not sql_query.strip() or len(sql_query) > MAX_QUERY or "\x00" in sql_query:
        return REJECTED
    try:
        statements = [statement for statement in sqlglot.parse(sql_query, read="sqlite")
                      if statement is not None]
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            return REJECTED
        for index, node in enumerate(statements[0].walk()):
            if index >= 350 or isinstance(node, (exp.CTE, exp.Command, exp.DDL, exp.DML, exp.Pragma)):
                return REJECTED
            if isinstance(node, exp.Table) and (
                not isinstance(node.this, exp.Identifier) or node.db or node.catalog
                or node.name.lower() not in TABLES
            ):
                return REJECTED
            if isinstance(node, exp.Func):
                name = node.name if isinstance(node, exp.Anonymous) else node.sql_name()
                if name.lower() not in AST_FUNCTIONS:
                    return REJECTED
    except (SqlglotError, RecursionError, ValueError):
        return REJECTED

    deadline = time.monotonic() + QUERY_SECONDS
    try:
        with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True,
                                     timeout=QUERY_SECONDS)) as connection:
            connection.execute("PRAGMA query_only=ON")
            connection.set_authorizer(authorize)
            connection.set_progress_handler(lambda: time.monotonic() >= deadline, 100)
            connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_RESULT_BYTES)
            connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, MAX_QUERY * 4)
            cursor = connection.execute(sql_query)
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchmany(MAX_ROWS + 1)
            result = {"ok": True, "columns": columns, "rows": rows[:MAX_ROWS],
                      "truncated": len(rows) > MAX_ROWS}
            if len(json.dumps(result, allow_nan=False).encode()) > MAX_RESULT_BYTES:
                return {"ok": False, "error": "SQL result exceeds size limit."}
            return result
    except sqlite3.Error as error:
        if getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_INTERRUPT:
            return {"ok": False, "error": "SQL execution deadline exceeded."}
        return {"ok": False, "error": "SQL execution rejected or database unavailable."}
    except (OSError, ValueError, TypeError):
        return {"ok": False, "error": "SQL result could not be returned safely."}
