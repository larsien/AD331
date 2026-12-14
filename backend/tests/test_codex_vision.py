import asyncio
import sys

import pytest

from src.codex_vision import stream_codex


@pytest.mark.parametrize("status", ["completed", "failed"])
async def test_stream_codex_forwards_deltas_and_checks_terminal_status(monkeypatch, status):
    app_server = r"""
import json
import sys

def read():
    return json.loads(input())

def send(value):
    print(json.dumps(value), flush=True)

assert read()["method"] == "initialize"
send({"id": 1, "result": {}})
assert read()["method"] == "initialized"
thread = read()
assert thread["method"] == "thread/start"
assert thread["params"]["approvalPolicy"] == "never"
assert thread["params"]["sandbox"] == "read-only"
assert thread["params"]["ephemeral"] is True
send({"id": 2, "result": {"thread": {"id": "test-thread"}, "model": "test-model"}})
turn = read()
assert turn["method"] == "turn/start"
assert turn["params"]["threadId"] == "test-thread"
assert turn["params"]["input"][1]["url"] == "data:image/jpeg;base64,test"
send({"id": 3, "result": {}})
send({"method": "item/agentMessage/delta", "params": {"delta": "first "}})
assert input() == "consumed"
send({"method": "item/agentMessage/delta", "params": {"delta": "second"}})
send({"method": "turn/completed", "params": {"turn": {"status": sys.argv[1]}}})
"""
    spawn = asyncio.create_subprocess_exec
    process = None

    async def start(*args, **kwargs):
        nonlocal process
        assert "shell_tool" in args
        process = await spawn(sys.executable, "-c", app_server, status, **kwargs)
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", start)
    stream = stream_codex("data:image/jpeg;base64,test", "Inspect", "")
    try:
        assert await anext(stream) == "first "
        process.stdin.write(b"consumed\n")
        assert await anext(stream) == "second"
        expected_end = StopAsyncIteration if status == "completed" else RuntimeError
        with pytest.raises(expected_end):
            await anext(stream)
    finally:
        await stream.aclose()
    assert process.returncode is not None
