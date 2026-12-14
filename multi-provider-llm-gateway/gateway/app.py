import json
import logging
import os
import re
from contextlib import AsyncExitStack, aclosing, asynccontextmanager
from pathlib import Path

import httpx
from anyio import CancelScope
from anthropic import AsyncAnthropic
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import AsyncOpenAI
from sse_starlette import EventSourceResponse

from . import errors
from .core import UnifiedLLMGateway, openai_encoder
from .mock import fixture_response
from .models import MODELS, GenerationRequest

STATIC = Path(__file__).parent / "static"
PROVIDERS = {
    "OpenAI": (AsyncOpenAI, "OPENAI_API_KEY", r"sk-[A-Za-z0-9_-]{12,}", "https://api.openai.com/v1"),
    "Anthropic": (AsyncAnthropic, "ANTHROPIC_API_KEY", r"sk-ant-[A-Za-z0-9_-]{12,}", "https://api.anthropic.com"),
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    mode = os.getenv("GATEWAY_MODE", "MOCK")
    if mode not in {"LIVE", "MOCK"}:
        raise RuntimeError("Set GATEWAY_MODE to LIVE or MOCK.")
    for name in ("openai", "anthropic", "httpx", "httpcore"):
        logger = logging.getLogger(name)
        logger.handlers[:] = [logging.NullHandler()]
        logger.propagate = False
    openai_encoder()
    clients = {}
    credential_errors = {}
    async with AsyncExitStack() as stack:
        for provider, (sdk, key_name, pattern, base_url) in PROVIDERS.items():
            key = os.getenv(key_name) if mode == "LIVE" else "fixture-key"
            if not key:
                credential_errors[provider] = errors.MissingCredentials
                continue
            if mode == "LIVE" and (
                not re.fullmatch(pattern, key) or (provider == "OpenAI" and key.startswith("sk-ant-"))
            ):
                credential_errors[provider] = errors.MalformedCredentials
                continue
            timeout = httpx.Timeout(20, connect=5)
            transport = httpx.MockTransport(fixture_response) if mode == "MOCK" else None
            http = await stack.enter_async_context(httpx.AsyncClient(
                transport=transport, timeout=timeout, trust_env=False,
            ))
            clients[provider] = await stack.enter_async_context(sdk(
                api_key=key, base_url=base_url, http_client=http, max_retries=0, timeout=timeout,
            ))
        app.state.gateway = UnifiedLLMGateway(clients, credential_errors, mode)
        yield


class ClosingSSE(EventSourceResponse):
    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            with CancelScope(shield=True):
                await self.body_iterator.aclose()


app = FastAPI(title="AD331 LLM Gateway", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, _error: RequestValidationError):
    error = errors.InvalidRequest()
    return JSONResponse({"code": error.code, "message": str(error)}, status_code=422)


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html", headers={
        "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        "X-Content-Type-Options": "nosniff",
    })


@app.get("/health")
async def health(request: Request):
    return {"status": "ok", "mode": request.app.state.gateway.mode}


@app.get("/api/models")
async def models(request: Request):
    return {
        "mode": request.app.state.gateway.mode,
        "models": [{"id": model, "provider": spec.provider} for model, spec in MODELS.items()],
    }


@app.post("/api/stream")
async def stream(body: GenerationRequest, request: Request):
    gateway = request.app.state.gateway

    async def events():
        async with aclosing(gateway.stream(body.prompt, body.model, body.temperature)) as chunks:
            try:
                async for chunk in chunks:
                    yield {"event": chunk.kind, "data": chunk.model_dump_json()}
            except errors.GatewayError as exc:
                yield {"event": "error", "data": json.dumps({"code": exc.code, "message": str(exc)})}

    return ClosingSSE(events(), send_timeout=10, headers={"Cache-Control": "no-store"})
