from types import SimpleNamespace
from unittest.mock import AsyncMock

from opentelemetry.sdk.trace import TracerProvider

from src.cache.semantic_cache import SemanticCache
from src.config import Settings
from src.telemetry.tracing import RequestTrace


async def test_expired_search_candidate_with_null_fields_returns_miss():
    redis = SimpleNamespace(execute_command=AsyncMock(return_value=[1, b"expired-key", None]))
    embedder = SimpleNamespace(dimension=384, generate=AsyncMock(return_value=(bytes(384 * 4), 1.0)))
    provider = TracerProvider()
    try:
        cache = SemanticCache(redis, embedder, Settings())
        result = await cache.lookup("staging access", "staging", RequestTrace(provider.get_tracer(__name__)))
        assert result.entry is None and result.similarity is None
    finally:
        provider.shutdown()
