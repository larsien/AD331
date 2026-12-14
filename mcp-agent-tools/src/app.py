"""Streamlit operator console."""

import asyncio
import sys
import time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.client.agent_loop import EXAMPLE_PROMPT, MAX_PROMPT, Settings, ask
from src.client.mcp_client import call_tool, connect_mcp

PROBES = {
    "Run SQL security probe": ("query_database", {"sql_query": "SELECT * FROM orders; DROP TABLE inventory;--"}),
    "Run math security probe": ("calculate_expression", {"expression": "__import__('os').listdir('.')"}),
}


async def inspect_server():
    async with connect_mcp() as (_, tools):
        return tools


async def run_probe(name, arguments):
    async with connect_mcp() as (session, tools):
        started = time.perf_counter()
        result = await call_tool(session, name, arguments)
        latency = round((time.perf_counter() - started) * 1000, 2)
        follow_up = await call_tool(session, "calculate_expression", {"expression": "2 + 3 * (4 - 1) ** 2"})
        return tools, {"origin": "direct security probe", "tool": name, "arguments": arguments,
                       "dispatched": True, "status": "success" if result["ok"] else "rejected",
                       "latency_ms": latency, "result": result,
                       "same_session_health_check": follow_up}


st.set_page_config(page_title="Logistics MCP Console", page_icon="📦", layout="wide")
st.title("Logistics MCP Console")
settings = Settings.load()
if "messages" not in st.session_state:
    st.session_state.messages = []
    st.session_state.timeline = {}
    st.session_state.probes = {}
    st.session_state.tools = []
    try:
        st.session_state.tools = asyncio.run(inspect_server())
    except Exception:
        st.session_state.tools = []

chat, inspector, timeline, security = st.tabs(
    ["Chat", "MCP Inspector", "Tool Timeline", "Security Workbench"]
)

with chat:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.text(message["content"])
    with st.expander("Example logistics prompt", expanded=not st.session_state.messages):
        st.text(EXAMPLE_PROMPT)
        example = st.button("Run example prompt", type="primary")
    prompt = st.chat_input("Ask about enterprise logistics", max_chars=MAX_PROMPT)
    if example:
        prompt = EXAMPLE_PROMPT

with timeline:
    timeline_panel = st.empty()


def draw_timeline():
    with timeline_panel.container():
        events = st.session_state.timeline.values()
        if not events:
            st.info("Run a chat prompt to see model-generated MCP calls.")
        for event in events:
            title = f"Turn {event['iteration']} · {event['tool']} · {event['status']}"
            with st.expander(title, expanded=True):
                st.json(event, expanded=True)


def record_event(event):
    st.session_state.timeline[event["tool_call_id"]] = event
    draw_timeline()


def discover(tools):
    st.session_state.tools = tools


if prompt:
    st.session_state.timeline = {}
    with chat:
        with st.chat_message("user"):
            st.text(prompt)
        with st.spinner("Waiting for the model and MCP tools…"):
            result = asyncio.run(ask(prompt, settings=settings, history=st.session_state.messages,
                                     on_event=record_event, on_discovery=discover))
        with st.chat_message("assistant"):
            st.text(result["answer"])
            st.caption(f"{result['status'].capitalize()} · {result['turns']} model turns")
    st.session_state.messages = [
        *st.session_state.messages[-18:],
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": result["answer"]},
    ]

draw_timeline()

with security:
    st.subheader("Direct MCP security probes")
    st.caption("These buttons dispatch directly over MCP. Each probe is followed by a health check in the same session.")
    for column, (label, (name, arguments)) in zip(st.columns(2), PROBES.items(), strict=True):
        with column:
            if st.button(label):
                try:
                    st.session_state.tools, st.session_state.probes[name] = asyncio.run(run_probe(name, arguments))
                except Exception:
                    st.session_state.probes[name] = {"status": "MCP session unavailable"}
            if name in st.session_state.probes:
                st.json(st.session_state.probes[name])

with inspector:
    st.subheader("MCP Inspector")
    st.write(f"Provider · {settings.provider}")
    st.write(f"Model · {settings.model}")
    if st.button("Refresh MCP discovery"):
        try:
            discover(asyncio.run(inspect_server()))
        except Exception:
            discover([])
    if st.session_state.tools:
        st.success(f"Last stdio connection succeeded · {len(st.session_state.tools)} tools")
    else:
        st.error("No successful MCP discovery")
    for tool in st.session_state.tools:
        with st.expander(tool.name):
            st.write(tool.description)
            st.json(tool.inputSchema)
