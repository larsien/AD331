import asyncio

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from src.telemetry.tracing import RequestTrace


def memory_provider():
    provider = TracerProvider()
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


async def test_parent_worker_context_and_safe_error():
    provider, exporter = memory_provider()
    timeline = RequestTrace(provider.get_tracer(__name__))
    with timeline.span("agent.request") as root:
        with pytest.raises(RuntimeError), timeline.span("cache.lookup") as child:
            assert await asyncio.to_thread(
                lambda: trace.get_current_span().get_span_context()
            ) == child.get_span_context()
            raise RuntimeError("private message ABC-123")
    lookup, request = exporter.get_finished_spans()
    assert lookup.parent.span_id == request.context.span_id == root.get_span_context().span_id
    assert lookup.context.trace_id == request.context.trace_id
    assert lookup.status.status_code is StatusCode.ERROR
    assert "ABC-123" not in repr((lookup.events, lookup.status.description))
    assert all(span["duration_ms"] > 0 for span in timeline.spans)
    provider.shutdown()


@pytest.mark.integration
async def test_request_traces_cache_and_tools(app_client, monkeypatch):
    from src.agent.backend import Generation
    from tests.conftest import chat
    from tests.test_cache_policy import DYNAMIC, EXACT

    app, client = app_client
    provider, exporter = memory_provider()
    app.state.tracer = provider.get_tracer("test")

    async def instrumented_generation(*_):
        return Generation("test completion", 10, 5, 15, 0.5, 0.001)

    monkeypatch.setattr(app.state.generator, "generate", instrumented_generation)
    miss = await chat(client, EXACT)
    hit = await chat(client, EXACT)
    tool = await chat(client, DYNAMIC)
    assert hit["tokens_saved"] == 15 and hit["estimated_cost_saved_usd"] == 0.001
    spans = exporter.get_finished_spans()
    for result in (miss, hit, tool):
        per_request = {s.name: s for s in spans if f"{s.context.trace_id:032x}" == result["trace_id"]}
        root = per_request["agent.request"]
        assert root.parent is None
        assert all(s.end_time > s.start_time for s in per_request.values())
        assert all(
            s.parent.span_id == (per_request["cache.lookup"] if name in
                                 {"embedding.generate", "redis.vector_search"} else root).context.span_id
            for name, s in per_request.items() if name != "agent.request"
        )
        if result == hit:
            assert "llm.generate" not in per_request
        else:
            gen = per_request["llm.generate"]
            assert gen.attributes["llm.token_count.prompt"] == 10
            assert gen.attributes["llm.token_count.completion"] == 5
        if result == tool:
            assert per_request["tool.execute"].attributes["tool.name"] == "get_current_time"

    async def failing_generation(*_):
        raise RuntimeError("private exception details ABC-123")

    monkeypatch.setattr(app.state.generator, "generate", failing_generation)
    response = await client.post("/api/chat", json={"message": EXACT, "session_id": "invalid", "force_refresh": True})
    assert response.status_code == 500
    traced = [span for span in exporter.get_finished_spans()
              if f"{span.context.trace_id:032x}" == response.json()["trace_id"]]
    assert len([span for span in traced if span.status.status_code is StatusCode.ERROR]) == 2
    assert all("ABC-123" not in repr((s.attributes, s.events, s.status.description)) for s in traced)
    provider.shutdown()
