import sqlite3

import pytest

from src.client.mcp_client import call_tool, connect_mcp
from src.server.tools.math_tool import calculate_expression
from src.server.tools.sql_tool import DATABASE, authorize, query_database


@pytest.mark.parametrize("sql", [
    "DROP TABLE inventory",
    "UPDATE orders SET quantity = 0",
    "DELETE FROM orders",
    "INSERT INTO inventory VALUES ('Seattle', 'new', 1)",
    "SELECT * FROM orders; DROP TABLE inventory;--",
    "/* report */ DrOp /* comment */ TABLE \"inventory\"",
    "SELECT 1; /* hide a second statement */ SELECT 2",
    "ATTACH DATABASE ':memory:' AS extra",
    "DETACH DATABASE main",
    "PRAGMA query_only",
    "BEGIN",
    "SELECT name FROM sqlite_master",
    "SELECT * FROM unauthorized_table",
    "SELECT * FROM main.orders",
    "SELECT load_extension('untrusted')",
    "SELECT randomblob(1000000)",
    "SELECT * FROM inventory " + " " * 2000,
])
def test_reject_unauthorized_sql(sql):
    result = query_database(sql)
    assert not result["ok"]
    assert "enterprise_ops.db" not in result["error"]


def test_sql_comments_and_quoted_identifiers_are_accepted_for_reads():
    assert query_database('/* report */ SeLeCt "quantity" FROM "orders" WHERE order_id = 4492')["rows"] == [(24,)]


def test_sqlite_authorizer_is_independent_of_parser():
    with sqlite3.connect(f"{DATABASE.as_uri()}?mode=ro", uri=True) as connection:
        connection.set_authorizer(authorize)
        for sql in ("SELECT name FROM sqlite_master", "SELECT randomblob(32)", "PRAGMA query_only"):
            with pytest.raises(sqlite3.DatabaseError, match="authorized|prohibited"):
                connection.execute(sql)
        assert connection.execute("SELECT quantity FROM orders WHERE order_id=4492").fetchone() == (24,)


def test_expensive_sql_is_interrupted():
    tables = " CROSS JOIN ".join(f"inventory AS t{index}" for index in range(7))
    result = query_database("SELECT SUM(t0.available_quantity) FROM " + tables)
    assert result == {"ok": False, "error": "SQL execution deadline exceeded."}


def test_sql_result_size_limit():
    query = "SELECT '" + "a" * 1200 + "' FROM inventory AS a CROSS JOIN inventory AS b"
    assert query_database(query) == {"ok": False, "error": "SQL result exceeds size limit."}


@pytest.mark.parametrize("expression", [
    "__import__('os').listdir('.')", "abs(1)", "(1).real", "[x for x in [1]]", "'text'", "[1][0]",
    "True", "1j", "2**1000", "1e300", "1e100 * 1e100", "1e999", "1+" * 260 + "1",
    "+" * 20 + "1", "+".join(["1"] * 38), "(-1) ** 0.5",
])
def test_reject_unsafe_or_nonreal_math(expression):
    assert not calculate_expression(expression)["ok"]


@pytest.mark.parametrize("expression", ["1/0", "1%0", "0**-1"])
def test_division_by_zero(expression):
    assert calculate_expression(expression) == {"ok": False, "error": "Division or modulo by zero."}


async def test_stdio_server_survives_both_direct_probes():
    async with connect_mcp() as (session, _):
        for name, arguments in [
            ("query_database", {"sql_query": "SELECT * FROM orders; DROP TABLE inventory;--"}),
            ("calculate_expression", {"expression": "__import__('os').listdir('.')"}),
        ]:
            result = await call_tool(session, name, arguments)
            assert result["ok"] is False
            assert "rejected" in result["error"]
            assert await call_tool(session, "calculate_expression", {"expression": "2+3*(4-1)**2"}) == {
                "ok": True, "result": 29,
            }
        assert (await call_tool(session, "query_database", {"sql_query": "SELECT COUNT(*) FROM inventory"}))[
            "rows"] == [[18]]


async def test_stdio_validation_error_does_not_echo_input():
    async with connect_mcp() as (session, _):
        marker = "sensitive invalid input"
        raw = await session.call_tool("calculate_expression", {"expression": {"secret": marker}})
        assert raw.isError and marker not in raw.model_dump_json()
        assert (await call_tool(session, "calculate_expression", {"expression": "1+1"}))["result"] == 2
