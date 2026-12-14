"""FastMCP stdio server. stdout is reserved for protocol messages."""

import logging
import sys
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .tools import math_tool, sql_tool, weather_tool


class LogisticsMCP(FastMCP):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        try:
            return await super().call_tool(name, arguments)
        except Exception:
            # The SDK's validation and ToolError text can contain caller input.
            from mcp.types import CallToolResult

            return CallToolResult(
                isError=True, content=[],
                structuredContent={"ok": False, "error": "MCP tool arguments or execution rejected."},
            )


mcp = LogisticsMCP("AD331 Logistics")


@mcp.tool()
def query_database(
    sql_query: Annotated[str, Field(min_length=1, max_length=sql_tool.MAX_QUERY)],
) -> dict[str, Any]:
    """Run one read-only SQLite SELECT. Outputs columns and rows as positional arrays.
    Schema: orders(order_id, customer_id, sku, quantity, order_value_cents, currency,
    shipping_insurance_rate, dispatch_city); inventory(warehouse_city, sku, available_quantity);
    customers(customer_id, company_name, city); products(sku, product_name, unit_price_cents).
    Values ending in _cents must be divided by 100 for USD. Insurance rate is a decimal.
    Join orders to inventory by sku and dispatch_city = warehouse_city for fulfillment checks.
    """
    return sql_tool.query_database(sql_query)


@mcp.tool()
async def get_current_weather(
    city: Annotated[str, Field(min_length=1, max_length=weather_tool.MAX_CITY)],
) -> dict[str, Any]:
    """Fetch Open-Meteo current conditions for a city (optional ISO country code, e.g. Seattle, US).
    Returns temperature in Celsius, precipitation in mm for the reported interval, condition,
    winds in km/h, and a UTC timestamp. Current conditions cannot establish a dispatch delay.
    """
    return await weather_tool.get_current_weather(city)


@mcp.tool()
def calculate_expression(
    expression: Annotated[str, Field(min_length=1, max_length=math_tool.MAX_EXPRESSION)],
) -> dict[str, Any]:
    """Evaluate arithmetic with numeric literals, parentheses, unary signs, +, -, *, /, %, and **.
    Use for calculating currency conversions, percentages, and shipping insurance.
    """
    return math_tool.calculate_expression(expression)


if __name__ == "__main__":
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    mcp.run(transport="stdio")
