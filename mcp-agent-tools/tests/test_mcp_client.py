"""Protocol tests use real FastMCP stdio and an explicitly fake LLM."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest
from jsonschema import Draft202012Validator

from src.client.agent_loop import MAX_TURNS, run_agent
from src.client.mcp_client import call_tool, connect_mcp, function_definitions


def tool_call(id_, name, args):
    return NS(id=id_, type="function", function=NS(name=name, arguments=args))


class FakeLLM:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []
        self.chat = NS(completions=NS(create=self.create))

    async def create(self, **kwargs):
        self.requests.append(deepcopy(kwargs))
        response = next(self.responses)
        message = NS(content=response if isinstance(response, str) else None,
                     tool_calls=None if isinstance(response, str) else response)
        return NS(choices=[NS(message=message)])


async def test_stdio_discovery_and_schemas():
    async with connect_mcp() as (session, tools):
        assert {tool.name for tool in tools} == {"query_database", "get_current_weather", "calculate_expression"}
        assert len(tools) == 3
        for tool, function in zip(tools, function_definitions(tools), strict=True):
            schema = tool.inputSchema
            Draft202012Validator.check_schema(schema)
            assert schema["type"] == "object"
            parameter, = schema["required"]
            assert schema["properties"][parameter]["type"] == "string"
            assert schema["properties"][parameter]["maxLength"] > 0
            assert function == {"type": "function", "function": {
                "name": tool.name, "description": tool.description, "parameters": schema,
            }}
        assert (await call_tool(session, "calculate_expression", {"expression": "2+3"}))["result"] == 5


async def test_fake_llm_sql_then_math_terminates_in_three_turns():
    fake = FakeLLM([
        [tool_call("sql-result", "query_database",
                   '{"sql_query":"SELECT order_value_cents FROM orders WHERE order_id = 4492"}')],
        [tool_call("math-result", "calculate_expression", '{"expression":"600000 / 100 * 3.5 / 100"}')],
        "Insurance is $210.00.",
    ])
    events = []
    async with connect_mcp() as (session, tools):
        result = await run_agent("Calculate the insurance", fake, "test-only-fake", session, tools,
                                 on_event=events.append)
    assert result == {"answer": "Insurance is $210.00.", "turns": 3, "status": "complete"}
    assert [event["result"] for event in events if event["status"] == "success"] == [
        {"ok": True, "columns": ["order_value_cents"], "rows": [[600000]], "truncated": False},
        {"ok": True, "result": 210.0},
    ]
    transcript = fake.requests[-1]["messages"]
    for index in (2, 4):
        assert transcript[index]["tool_calls"][0]["id"] == transcript[index + 1]["tool_call_id"]
        assert transcript[index + 1]["role"] == "tool"


@pytest.mark.parametrize(("name", "arguments", "error"), [
    ("missing_tool", "{}", "Unknown MCP tool."),
    ("calculate_expression", "{", "Invalid tool arguments JSON object."),
    ("calculate_expression", '{"expression":"1","expression":"2"}', "Invalid tool arguments JSON object."),
    ("calculate_expression", '{"expression":NaN}', "Invalid tool arguments JSON object."),
    ("calculate_expression", '{"expression":1}', "Arguments violate the MCP tool schema."),
    ("calculate_expression", '{"expression":"1","unknown":1}', "Arguments violate the MCP tool schema."),
])
async def test_invalid_model_call_not_dispatched(name, arguments, error):
    fake = FakeLLM([[tool_call("denied", name, arguments)], "Could not execute the tool."])
    events = []
    async with connect_mcp() as (session, tools):
        await run_agent("test", fake, "test-only-fake", session, tools, on_event=events.append)
    assert len(events) == 1 and events[0]["dispatched"] is False
    assert events[0]["result"] == {"ok": False, "error": error}
    assert fake.requests[-1]["messages"][-1]["tool_call_id"] == "denied"


async def test_duplicate_arguments_and_id_reuse():
    fake = FakeLLM([
        [tool_call("first", "calculate_expression", '{"expression":"1+2"}')],
        [tool_call("second", "calculate_expression", '{ "expression" : "1+2" }')],
        [tool_call("first", "calculate_expression", '{"expression":"2+3"}')],
    ])
    events = []
    async with connect_mcp() as (session, tools):
        result = await run_agent("test", fake, "test-only-fake", session, tools, on_event=events.append)
    assert [event["status"] for event in events] == ["dispatching", "success", "rejected"]
    assert events[-1]["result"]["error"] == "Duplicate tool call."
    assert result["status"] == "rejected" and "reused" in result["answer"]


async def test_max_turns():
    fake = FakeLLM([[tool_call(f"call-{i}", "calculate_expression", f'{{"expression":"{i}+2"}}')]
                    for i in range(MAX_TURNS)])
    async with connect_mcp() as (session, tools):
        result = await run_agent("test", fake, "test-only-fake", session, tools)
    assert result["turns"] == len(fake.requests) == 5
    assert result["status"] == "limit"


@pytest.mark.parametrize("batch_sizes", [[4], [3, 3, 3]])
async def test_tool_call_budgets(batch_sizes):
    responses = [[tool_call(f"{turn}-{index}", "calculate_expression",
                            f'{{"expression":"{turn}+{index}"}}')
                  for index in range(count)] for turn, count in enumerate(batch_sizes)]
    fake = FakeLLM(responses)
    events = []
    async with connect_mcp() as (session, tools):
        result = await run_agent("test", fake, "test-only-fake", session, tools, on_event=events.append)
    assert result["status"] == "limit"
    assert sum(event["status"] == "dispatching" for event in events) == sum(batch_sizes[:-1])


async def test_malformed_mcp_payload_is_sanitized():
    class MalformedSession:
        async def call_tool(self, *_):
            return NS(isError=False, structuredContent={"ok": True, "data": "x" * 15000})

    assert await call_tool(MalformedSession(), "example", {}) == {
        "ok": False, "error": "MCP returned a malformed or oversized result.",
    }
