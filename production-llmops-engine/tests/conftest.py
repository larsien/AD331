import os
from uuid import uuid4

import httpx
import pytest
from redis.asyncio import Redis

from src.app import create_app
from src.cache.embeddings import Embedder, load_model
from src.config import Settings


@pytest.fixture(scope="session")
def redis_url():
    value = os.environ.get("TEST_REDIS_URL")
    if not value:
        pytest.skip("Set TEST_REDIS_URL to a real isolated Redis Stack instance")
    return value


@pytest.fixture(scope="session")
def local_model(redis_url):
    return load_model(Settings())


@pytest.fixture
def settings(redis_url):
    return Settings(
        redis_url=redis_url, cache_namespace=f"test-{uuid4().hex}", provider_mode="mock",
        phoenix_internal_url="", otlp_traces_endpoint="",
    )


@pytest.fixture
async def app_client(settings, local_model):
    app = create_app(settings, embedder=Embedder(local_model))
    async with app.router.lifespan_context(app):
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://app") as client:
                yield app, client
        finally:
            await app.state.redis.execute_command("FT.DROPINDEX", app.state.cache.index, "DD")
            await app.state.redis.delete(app.state.metrics.key)


@pytest.fixture
async def redis(settings):
    async with Redis.from_url(settings.redis_url, protocol=2) as client:
        yield client


async def chat(client, message, force_refresh=False, session_id="pytest-session"):
    response = await client.post("/api/chat", json={
        "message": message, "session_id": session_id, "force_refresh": force_refresh,
    })
    assert response.status_code == 200, response.text
    return response.json()
