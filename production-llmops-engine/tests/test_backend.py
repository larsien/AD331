import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from openai import APIStatusError, AsyncOpenAI

from src.agent.backend import Backend
from src.app import create_app
from src.cache.embeddings import Embedder
from src.config import Settings
from tests.conftest import chat
from tests.test_cache_policy import EXACT


@pytest.mark.parametrize(("usage", "pricing", "expected_cost"), [
    ({"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}, (1, 2), 0.0002),
    ({"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}, (None, 2), None),
    (None, (1, 2), None),
])
async def test_provider_cost_from_reported_usage(usage, pricing, expected_cost):
    settings = Settings(provider_mode="live", openai_api_key="test",
                        llm_input_price_per_million=pricing[0], llm_output_price_per_million=pricing[1])
    backend = Backend(settings)
    await backend.close()

    def reply(_request):
        return httpx.Response(200, json={
            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                "role": "assistant", "content": "Use SSO.",
            }}],
            "usage": usage,
        })

    backend.client = AsyncOpenAI(
        api_key="test", http_client=httpx.AsyncClient(transport=httpx.MockTransport(reply)),
    )
    try:
        result = await backend.generate(EXACT, "kubernetes:staging:access", None)
        assert result.input_tokens == (usage["prompt_tokens"] if usage else None)
        assert result.output_tokens == (usage["completion_tokens"] if usage else None)
        assert result.cost_usd == expected_cost
    finally:
        await backend.close()


async def test_provider_error_does_not_fall_back():
    backend = Backend(Settings(provider_mode="live", openai_api_key="test"))
    await backend.close()
    backend.client = AsyncOpenAI(
        api_key="test", max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(503))),
    )
    try:
        with pytest.raises(APIStatusError):
            await backend.generate(EXACT, None, None)
    finally:
        await backend.close()


@pytest.mark.integration
async def test_live_openai_compatible_provider(settings, local_model):
    url = os.getenv("TEST_LIVE_BASE_URL")
    if not url:
        pytest.skip("Set TEST_LIVE_BASE_URL, TEST_LIVE_MODEL and TEST_LIVE_API_KEY for live generation")
    live = Settings(
        provider_mode="live", openai_base_url=url, openai_api_key=os.environ["TEST_LIVE_API_KEY"],
        llm_model=os.environ["TEST_LIVE_MODEL"], redis_url=settings.redis_url,
        cache_namespace=settings.cache_namespace, llm_input_price_per_million=None,
        llm_output_price_per_million=None, otlp_traces_endpoint="", phoenix_internal_url="",
    )
    app = create_app(live, embedder=Embedder(local_model))
    async with app.router.lifespan_context(app):
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://app") as client:
                fresh = await chat(client, EXACT, True)
                hit = await chat(client, EXACT)
            assert fresh["provider_mode"] == "live" and fresh["llm_invoked"] and fresh["total_tokens"] > 0
            assert fresh["cost_usd"] is None and hit["cached"] and hit["tokens_saved"] == fresh["total_tokens"]
            output = os.getenv("TEST_LIVE_EVIDENCE")
            if output:
                evidence = {"observed_at_utc": datetime.now(timezone.utc).isoformat(),
                            "fresh": fresh, "hit": hit}
                Path(output).write_text(json.dumps(evidence, indent=2) + "\n")
        finally:
            await app.state.redis.execute_command("FT.DROPINDEX", app.state.cache.index, "DD")
            await app.state.redis.delete(app.state.metrics.key)
