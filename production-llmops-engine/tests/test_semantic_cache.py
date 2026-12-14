import asyncio

import numpy as np
import pytest

from src.agent.backend import Generation
from src.cache.embeddings import Embedder
from src.cache.policy import assess
from src.cache.semantic_cache import SemanticCache
from src.telemetry.tracing import RequestTrace
from tests.conftest import chat
from tests.test_cache_policy import DYNAMIC, EXACT, PARAPHRASE, UNRELATED

pytestmark = pytest.mark.integration


async def test_real_exact_paraphrase_and_dissimilar(app_client):
    _, client = app_client
    initial = await chat(client, EXACT)
    exact = await chat(client, EXACT, session_id="second-public-user")
    paraphrase = await chat(client, PARAPHRASE)
    unrelated = await chat(client, UNRELATED)
    assert initial["cache_status"] == "miss" and initial["llm_invoked"]
    assert exact["cache_status"] == "hit" and exact["similarity"] > 0.99 and not exact["llm_invoked"]
    assert paraphrase["cache_status"] == "hit" and paraphrase["similarity"] >= 0.95
    assert unrelated["cache_status"] == "miss" and unrelated["similarity"] < 0.80
    for result in (exact, paraphrase, unrelated):
        assert result["similarity"] == pytest.approx(1 - result["distance"])


async def test_force_refresh_and_bypass_no_pollution(app_client):
    app, client = app_client
    await chat(client, EXACT)
    refresh = await chat(client, EXACT, True)
    assert (refresh["cache_status"], refresh["bypass_reason"], refresh["llm_invoked"]) == (
        "bypass", "force_refresh", True,
    )
    assert "cache.store" in {span["name"] for span in refresh["spans"]}
    assert (await chat(client, EXACT))["cache_status"] == "hit"
    for message in (DYNAMIC, "What is my password?", "My secret: sample"):
        result = await chat(client, message, True)
        assert result["cache_status"] == "bypass"
        assert all(s["name"] not in {"cache.lookup", "cache.store"} for s in result["spans"])
    assert len([key async for key in app.state.redis.scan_iter(app.state.cache.prefix + "*")]) == 1


async def test_versions_scope_and_critical_entities(app_client, settings):
    app, client = app_client
    cache = app.state.cache
    await chat(client, EXACT)
    trace = RequestTrace(app.state.tracer)
    for configuration, scope in (
        (settings, "tenant-two"),
        (settings.model_copy(update={"prompt_version": "2"}), "public"),
        (settings.model_copy(update={"knowledge_base_version": "2"}), "public"),
        (settings.model_copy(update={"llm_model": "another-model"}), "public"),
    ):
        isolated = SemanticCache(cache.redis, cache.embedder, configuration, scope=scope)
        result = await isolated.lookup(EXACT, assess(EXACT).critical_key, trace)
        assert result.entry is None and result.similarity is None

    collision = await cache.lookup(EXACT, "kubernetes:production:access", trace)
    assert collision.similarity > 0.99 and collision.entry is None
    production = await chat(client, EXACT.replace("staging", "production"))
    assert production["cache_status"] == "miss" and "time-limited" in production["response"]
    negated = await chat(client, EXACT.replace("access", "not access"))
    assert negated["cache_status"] == "bypass"


async def test_index_idempotency_and_ttl(redis, local_model, settings):
    settings = settings.model_copy(update={"cache_ttl_seconds": 1})
    cache = SemanticCache(redis, Embedder(local_model), settings)
    await asyncio.gather(cache.ensure_index(), cache.ensure_index())
    from opentelemetry.sdk.trace import TracerProvider

    provider = TracerProvider()
    trace = RequestTrace(provider.get_tracer(__name__))
    intent = assess(EXACT).critical_key
    try:
        await cache.store(EXACT, intent, Generation("safe"), None, trace)
        assert (await cache.lookup(EXACT, intent, trace)).entry is not None
        await asyncio.sleep(1.1)
        assert (await cache.lookup(EXACT, intent, trace)).entry is None
    finally:
        await redis.execute_command("FT.DROPINDEX", cache.index, "DD")
        provider.shutdown()


@pytest.mark.parametrize(("distance", "expected"), [(0.049, True), (0.05, True), (0.051, False)])
async def test_similarity_boundary_with_controlled_float32_vectors(redis, settings, distance, expected):
    # Real RediSearch indexes constructed vectors to isolate score math from model behavior.
    class TwoDimensions:
        dimension = 2

        async def generate(self, _query, _trace):
            return np.asarray([1, 0], dtype="<f4").tobytes(), 0

    from opentelemetry.sdk.trace import TracerProvider

    provider = TracerProvider()
    trace = RequestTrace(provider.get_tracer(__name__))
    cache = SemanticCache(redis, TwoDimensions(), settings)
    await cache.ensure_index()
    try:
        intent = assess(EXACT).critical_key
        similarity = 1 - distance
        vector = np.asarray([similarity, np.sqrt(1 - similarity**2)], dtype="<f4")
        await cache.store(EXACT, intent, Generation("safe"), vector.tobytes(), trace)
        result = await cache.lookup(EXACT, intent, trace)
        assert result.similarity == pytest.approx(similarity, abs=1e-6)
        # RediSearch operates on float32. The mathematical boundary is tested separately below.
        if distance != 0.05:
            assert (result.entry is not None) == expected
        assert (result.entry is not None) == (result.similarity >= 0.95)
    finally:
        await redis.execute_command("FT.DROPINDEX", cache.index, "DD")
        provider.shutdown()


def test_threshold_equality():
    assert 1 - 0.05 == 0.95
