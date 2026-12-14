import asyncio
import json
from contextlib import asynccontextmanager, aclosing
from decimal import Decimal

import httpx
import pytest
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

from gateway import core
from gateway.app import app
from gateway.errors import InterruptedStream, MissingUsage
from gateway.mock import anthropic_frames, openai_frames

GPT = "gpt-5.4-mini"
CLAUDE = "claude-haiku-4-5-20251001"


class Wire(httpx.AsyncByteStream):
    def __init__(self, frames, failure=None, pause=False):
        self.frames = frames
        self.failure = failure
        self.pause = pause
        self.closed = asyncio.Event()
        self.waiting = asyncio.Event()

    async def __aiter__(self):
        for frame in self.frames:
            await asyncio.sleep(0)
            yield frame.encode()
        if self.failure:
            raise self.failure
        if self.pause:
            self.waiting.set()
            await asyncio.Future()

    async def aclose(self):
        self.closed.set()


def response_for(wire):
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=wire)


@asynccontextmanager
async def gateway_for(handler, timeout=10):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        clients = {
            "OpenAI": AsyncOpenAI(api_key="fixture", http_client=http, max_retries=0),
            "Anthropic": AsyncAnthropic(api_key="fixture", http_client=http, max_retries=0),
        }
        yield core.UnifiedLLMGateway(clients, {}, "LIVE", timeout)


def collect_frames(model, prompt, parts):
    build = openai_frames if model == GPT else anthropic_frames
    return build(model, prompt, parts)


@pytest.mark.parametrize("model", [GPT, CLAUDE])
async def test_unified_protocol_and_positive_final_telemetry(model):
    prompt = "Explain asynchronous streaming."
    wire = Wire(collect_frames(model, prompt, ["First ", "second."]))
    async with gateway_for(lambda _: response_for(wire)) as gateway:
        chunks = [chunk async for chunk in gateway.stream(prompt, model)]
    assert chunks[0].kind == "start"
    assert "".join(chunk.text for chunk in chunks) == "First second."
    final = chunks[-1]
    assert final.kind == "final"
    t = final.telemetry
    assert t.usage_status == "provider"
    assert 0 < t.ttft_ms < t.elapsed_ms
    assert t.tokens_per_second > 0 and t.cost_usd > 0
    assert t.prompt_tokens > 0 and t.completion_tokens > 0
    assert wire.closed.is_set()


@pytest.mark.parametrize(("prompt", "expected"), [
    ("hello", 8), ("hello world" * 16, 39), ("The quick brown fox jumps over the lazy dog.", 17),
])
def test_openai_prompt_estimate_within_ten_percent(prompt, expected):
    assert abs(core.estimate_openai_prompt(prompt) - expected) / expected <= 0.10


async def test_openai_null_content_empty_choices_and_exact_decimal(monkeypatch):
    moments = iter(range(10, 100))
    monkeypatch.setattr(core, "perf_counter", lambda: next(moments))
    frames = openai_frames(GPT, "hello", ["hello ", "world"])
    payload = json.loads(frames[-2].removeprefix("data: "))
    payload["usage"] = {
        "prompt_tokens": 101, "completion_tokens": 7, "total_tokens": 108,
        "prompt_tokens_details": {"cached_tokens": 11},
    }
    frames[-2] = "data: " + json.dumps(payload) + "\n\n"
    async with gateway_for(lambda _: response_for(Wire(frames))) as gateway:
        chunks = [chunk async for chunk in gateway.stream("hello", GPT)]
    assert [c.kind for c in chunks] == ["start", "delta", "delta", "usage", "final"]
    assert chunks[1].telemetry.ttft_ms == 2000
    assert chunks[-1].telemetry.prompt_tokens == 101
    assert chunks[-1].telemetry.completion_tokens == 7
    assert chunks[-1].telemetry.cost_usd == Decimal("0.000099825")
    assert chunks[-1].telemetry.model_dump(mode="json")["cost_usd"] == "0.000100"


async def test_anthropic_cumulative_usage_and_ttft(monkeypatch):
    moments = iter(range(10, 100))
    monkeypatch.setattr(core, "perf_counter", lambda: next(moments))
    frames = anthropic_frames(CLAUDE, "hello", ["one", " two"])
    frames[0] = frames[0].replace('"input_tokens": 6', '"input_tokens": 23')
    last_delta = frames[-2]
    frames[-2:-1] = [
        last_delta.replace('"output_tokens": 2', '"output_tokens": 4'),
        last_delta.replace('"output_tokens": 2', '"output_tokens": 7'),
    ]
    async with gateway_for(lambda _: response_for(Wire(frames))) as gateway:
        chunks = [chunk async for chunk in gateway.stream("hello", CLAUDE)]
    assert chunks[1].kind == "usage" and chunks[1].telemetry.ttft_ms is None
    assert chunks[2].telemetry.ttft_ms == 3000
    assert [c.telemetry.completion_tokens for c in chunks[-3:]] == [4, 7, 7]
    assert chunks[-1].telemetry.cost_usd == Decimal("0.000058")


@pytest.mark.parametrize("model", [GPT, CLAUDE])
async def test_concurrent_request_isolation_and_persistent_client_reuse(model):
    calls = []

    async def handler(request):
        prompt = json.loads(request.content)["messages"][0]["content"]
        calls.append(prompt)
        return response_for(Wire(collect_frames(model, prompt, [prompt, " done"])))

    async with gateway_for(handler) as gateway:
        client = gateway.clients["OpenAI" if model == GPT else "Anthropic"]

        async def run(prompt):
            return [chunk async for chunk in gateway.stream(prompt, model)]

        a, b = await asyncio.gather(run("first"), run("another much longer prompt"))
        assert gateway.clients[a[-1].provider] is client and not client.is_closed()
    assert len(calls) == 2
    assert "".join(c.text for c in a) == "first done"
    assert "".join(c.text for c in b) == "another much longer prompt done"
    assert a[-1].telemetry.prompt_tokens < b[-1].telemetry.prompt_tokens


@pytest.mark.parametrize("model", [GPT, CLAUDE])
async def test_cancellation_closes_upstream(model):
    wire = Wire(collect_frames(model, "hello", ["partial"])[:3], pause=True)
    async with gateway_for(lambda _: response_for(wire)) as gateway:
        async def consume():
            async with aclosing(gateway.stream("hello", model)) as chunks:
                async for _ in chunks:
                    pass

        task = asyncio.create_task(consume())
        await asyncio.wait_for(wire.waiting.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert wire.closed.is_set()


@pytest.mark.parametrize("model", [GPT, CLAUDE])
async def test_missing_usage_never_emits_final(model):
    frames = collect_frames(model, "hello", ["partial"])
    del frames[-2]
    async with gateway_for(lambda _: response_for(Wire(frames))) as gateway:
        chunks = []
        with pytest.raises(MissingUsage):
            async for chunk in gateway.stream("hello", model):
                chunks.append(chunk)
    assert "delta" in {c.kind for c in chunks}
    assert "final" not in {c.kind for c in chunks}


@pytest.mark.parametrize("model", [GPT, CLAUDE])
async def test_partial_failure_never_retries_or_finalizes(model):
    wire = Wire(collect_frames(model, "hello", ["partial"])[:3], httpx.ReadError("fixture failure"))
    calls = []

    async def handler(request):
        calls.append(request)
        return response_for(wire)

    async with gateway_for(handler) as gateway:
        chunks = []
        with pytest.raises(InterruptedStream):
            async for chunk in gateway.stream("hello", model):
                chunks.append(chunk)
    assert any(c.text == "partial" for c in chunks)
    assert all(c.kind != "final" for c in chunks)
    assert wire.closed.is_set() and len(calls) == 1


async def test_incomplete_anthropic_stream_with_usage():
    frames = anthropic_frames(CLAUDE, "hello", ["partial"])[:-1]
    async with gateway_for(lambda _: response_for(Wire(frames))) as gateway:
        with pytest.raises(InterruptedStream):
            _ = [chunk async for chunk in gateway.stream("hello", CLAUDE)]


@pytest.mark.parametrize("model", [GPT, CLAUDE])
async def test_sse_contract(model, monkeypatch):
    monkeypatch.setenv("GATEWAY_MODE", "MOCK")
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as http:
            res = await http.post("/api/stream", json={"prompt": "hello", "model": model})
    assert res.headers["content-type"].startswith("text/event-stream")
    assert res.headers["cache-control"] == "no-store"
    frames = [line for line in res.text.splitlines() if line.startswith("event: ")]
    assert frames[0] == "event: start" and frames[-1] == "event: final"
    assert frames.count("event: delta") > 1
    assert '"usage_status":"fixture"' in res.text


async def test_sse_disconnect_releases_upstream(monkeypatch):
    monkeypatch.setenv("GATEWAY_MODE", "MOCK")
    wire = Wire(openai_frames(GPT, "hello", ["partial"])[:2], pause=True)
    request_body = json.dumps({"prompt": "hello", "model": GPT}).encode()
    messages = []

    async def receive():
        if not messages:
            messages.append("request")
            return {"type": "http.request", "body": request_body}
        await wire.waiting.wait()
        return {"type": "http.disconnect"}

    response = []

    async def send(message):
        response.append(message)

    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "method": "POST", "path": "/api/stream", "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
    }
    async with app.router.lifespan_context(app), gateway_for(lambda _: response_for(wire)) as gateway:
        app.state.gateway = gateway
        await asyncio.wait_for(app(scope, receive, send), 2)
    assert wire.closed.is_set()
    assert any(b"event: delta" in item.get("body", b"") for item in response)
    assert not any(b"event: final" in item.get("body", b"") for item in response)
