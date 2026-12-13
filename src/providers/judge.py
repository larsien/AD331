from contextlib import asynccontextmanager

import httpx

from src.config import Settings
from src.providers.codex_judge import CodexJudgeProvider
from src.providers.mock import MockJudgeProvider
from src.providers.ollama import OllamaJudgeProvider


@asynccontextmanager
async def open_judge(settings: Settings):
    if settings.judge_provider == "codex":
        yield await CodexJudgeProvider.create(settings)
    elif settings.judge_provider == "mock":
        yield MockJudgeProvider()
    else:
        async with httpx.AsyncClient(base_url=settings.judge_base_url, timeout=settings.judge_timeout_seconds) as client:
            yield await OllamaJudgeProvider.create(client, settings)
