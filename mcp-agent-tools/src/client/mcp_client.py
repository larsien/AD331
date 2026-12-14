"""Manage an official MCP stdio session and bound tool outputs."""

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
RESULT_BYTES = 13_000
CALL_SECONDS = 18


@asynccontextmanager
async def connect_mcp():
    # Pass only the SDK's default child environment. Provider credentials stay in the client.
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "src.server.mcp_server"], cwd=ROOT,
    )
    with open(os.devnull, "w") as stderr:
        async with stdio_client(parameters, errlog=stderr) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=CALL_SECONDS)) as session:
                async with asyncio.timeout(12):
                    await session.initialize()
                    discovery = await session.list_tools()
                    if discovery.nextCursor:
                        raise RuntimeError("Unexpected paginated MCP discovery.")
                yield session, discovery.tools


def function_definitions(tools) -> list[dict]:
    return [
        {"type": "function", "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.inputSchema,
        }}
        for tool in tools
    ]


async def call_tool(session: ClientSession, name: str, arguments: dict) -> dict:
    try:
        async with asyncio.timeout(CALL_SECONDS):
            response = await session.call_tool(name, arguments)
        data = response.structuredContent
        if response.isError:
            return {"ok": False, "error": "MCP rejected the call or could not complete it."}
        if (not isinstance(data, dict) or type(data.get("ok")) is not bool
                or len(json.dumps(data, allow_nan=False).encode()) > RESULT_BYTES):
            return {"ok": False, "error": "MCP returned a malformed or oversized result."}
        return data
    except Exception:
        return {"ok": False, "error": "MCP call failed or timed out."}
