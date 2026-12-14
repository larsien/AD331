import os

import httpx
import pytest
from redis.asyncio import Redis

pytestmark = pytest.mark.integration


async def test_real_redis_health_and_readiness(app_client):
    app, client = app_client
    health = await client.get("/health")
    ready = await client.get("/ready")
    assert health.status_code == ready.status_code == 200
    assert health.json()["redis"] and ready.json()["index"] and ready.json()["dimension"] == 384
    await app.state.redis.execute_command("FT.DROPINDEX", app.state.cache.index)
    assert (await client.get("/ready")).json()["index"]


async def test_redis_failure(app_client):
    app, client = app_client
    # Connect to a deliberately unavailable real network endpoint.
    async with Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2) as dead:
        original = app.state.redis
        app.state.redis = app.state.cache.redis = dead
        try:
            health = await client.get("/health")
            ready = await client.get("/ready")
        finally:
            app.state.redis = app.state.cache.redis = original
        assert health.status_code == ready.status_code == 503
        assert not health.json()["redis"]
        assert not ready.json()["index"]


async def test_running_compose_endpoints():
    url = os.environ.get("TEST_API_URL")
    if not url:
        pytest.skip("Set TEST_API_URL to the running Compose API")
    async with httpx.AsyncClient(base_url=url) as client:
        for path in ("/", "/health", "/ready", "/api/metrics"):
            assert (await client.get(path)).status_code == 200
        assert (await client.get("/health")).json()["redis"]
        assert (await client.get("/ready")).json()["dimension"] == 384
