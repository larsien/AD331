import asyncio
import hashlib
import hmac
import logging
import secrets
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAIError
from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from redis.asyncio import Redis
from redis.exceptions import RedisError

from src.agent.backend import Backend, Generation
from src.agent.tools import execute_tool, select_tool
from src.cache.embeddings import Embedder, load_model
from src.cache.policy import assess
from src.cache.semantic_cache import SemanticCache
from src.config import Settings
from src.telemetry.metrics import Metrics
from src.telemetry.tracing import Phoenix, RequestTrace, attributes, make_provider

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    session_id: str = Field(min_length=1, max_length=128)
    force_refresh: bool = False


class SpanResult(BaseModel):
    name: str
    span_id: str
    parent_span_id: str | None
    start_ms: float
    duration_ms: float


class ChatResponse(BaseModel):
    response: str
    cache_status: Literal["hit", "miss", "bypass"]
    cached: bool
    bypass_reason: str | None = None
    similarity: float | None = None
    distance: float | None = None
    latency_ms: float
    embedding_latency_ms: float | None = None
    redis_lookup_latency_ms: float | None = None
    cache_lookup_latency_ms: float | None = None
    generation_latency_ms: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    tokens_saved: int | None = None
    cost_usd: float | None = None
    cost_basis: Literal["local_ollama", "configured_pricing_estimate", "unavailable", "no_generation"]
    infrastructure_cost_usd: float | None = None
    estimated_cost_saved_usd: float | None = None
    estimated_latency_saved_ms: float | None = None
    trace_id: str
    trace_url: str | None = None
    provider_mode: str
    model: str
    llm_invoked: bool
    spans: list[SpanResult]


def create_app(settings=None, *, embedder=None, backend=None, tracer_provider=None):
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        redis = Redis.from_url(settings.redis_url, protocol=2, socket_timeout=2, socket_connect_timeout=2)
        provider = tracer_provider or make_provider(settings)
        generator = backend or Backend(settings)
        phoenix = Phoenix(settings)
        task = None
        try:
            app.state.redis = redis
            app.state.cache = SemanticCache(
                redis, embedder or Embedder(await asyncio.to_thread(load_model, settings)), settings,
            )
            try:
                await app.state.cache.ensure_index()
            except RedisError as exc:
                log.warning("Redis index initialization delayed (%s)", type(exc).__name__)
            app.state.metrics = Metrics(redis, settings.cache_namespace)
            app.state.tracer = provider.get_tracer(__name__)
            app.state.generator = generator
            app.state.phoenix = phoenix
            if phoenix.internal:
                task = asyncio.create_task(phoenix.poll())
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            await generator.close()
            await redis.aclose()
            await asyncio.to_thread(provider.shutdown)

    app = FastAPI(title="Production LLMOps Engine", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    session_key = secrets.token_bytes(32)

    @app.middleware("http")
    async def response_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    async def health():
        try:
            available = bool(await app.state.redis.ping())
        except RedisError:
            available = False
        return JSONResponse({
            "status": "ok" if available else "degraded", "redis": available,
            "observability": bool(app.state.phoenix.project_id),
            "provider_mode": settings.provider_mode,
        }, status_code=200 if available else 503)

    @app.get("/ready")
    async def ready():
        cache = app.state.cache
        try:
            await cache.ensure_index()
            available = True
        except RedisError:
            available = False
        return JSONResponse({
            "ready": available, "embedding": True, "dimension": cache.embedder.dimension,
            "index": available, "embedding_model": settings.embedding_model,
        }, status_code=200 if available else 503)

    @app.get("/api/metrics")
    async def metrics():
        try:
            return await app.state.metrics.read()
        except RedisError:
            return JSONResponse({"error": "Metrics unavailable"}, status_code=503)

    async def record(result, *, failed=False, invoked=False):
        try:
            await app.state.metrics.record(result, failed=failed, llm_invoked=invoked)
        except RedisError:
            log.warning("Operations metrics unavailable")

    async def error_response(timeline, code, message, invoked=False):
        trace_id = timeline.trace_id
        elapsed = (perf_counter() - timeline.started) * 1000
        await record({"latency_ms": elapsed}, failed=True, invoked=invoked)
        return JSONResponse({
            "response": message, "cache_status": "error", "trace_id": trace_id,
            "trace_url": app.state.phoenix.url(trace_id), "spans": timeline.spans,
            "latency_ms": elapsed, "provider_mode": settings.provider_mode, "llm_invoked": invoked,
        }, status_code=code)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, _error):
        if request.url.path != "/api/chat":
            return JSONResponse({"error": "Invalid request"}, status_code=422)
        timeline = RequestTrace(app.state.tracer)
        with timeline.span("agent.request", "AGENT") as root:
            timeline.trace_id = f"{root.get_span_context().trace_id:032x}"
            root.set_status(Status(StatusCode.ERROR, "Invalid chat input"))
            attributes(root, provider__mode=settings.provider_mode, error__type="validation")
        return await error_response(timeline, 422, "Enter a message and valid session identifier.")

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat(body: ChatRequest):
        timeline = RequestTrace(app.state.tracer)
        cache = app.state.cache
        invoked = False
        failure = None
        with timeline.span("agent.request", "AGENT") as root:
            trace_id = f"{root.get_span_context().trace_id:032x}"
            timeline.trace_id = trace_id
            attributes(root, session__id=hmac.new(session_key, body.session_id.encode(), hashlib.sha256).hexdigest(),
                       provider__mode=settings.provider_mode, llm__model_name=settings.llm_model)
            try:
                with timeline.span("cache.policy") as span:
                    tool = select_tool(body.message)
                    decision = assess(body.message, body.force_refresh, tool[0] if tool else None)
                    attributes(span, cache__read=decision.can_read, cache__write=decision.can_write,
                               cache__bypass_reason=decision.bypass_reason)
                lookup = None
                if decision.can_read:
                    lookup = await cache.lookup(body.message, decision.critical_key, timeline)
                result = {
                    "cache_status": "miss" if decision.can_read else "bypass", "cached": False,
                    "bypass_reason": decision.bypass_reason, "trace_id": trace_id,
                    "trace_url": app.state.phoenix.url(trace_id), "provider_mode": settings.provider_mode,
                    "model": settings.llm_model, "llm_invoked": False,
                    "embedding_latency_ms": lookup.embedding_ms if lookup else None,
                    "redis_lookup_latency_ms": lookup.redis_ms if lookup else None,
                    "cache_lookup_latency_ms": lookup.lookup_ms if lookup else None,
                    "similarity": lookup.similarity if lookup else None,
                    "distance": lookup.distance if lookup else None,
                }
                if lookup and lookup.entry:
                    entry = lookup.entry
                    result.update(
                        cache_status="hit", cached=True, response=entry["response"], input_tokens=0,
                        output_tokens=0, total_tokens=0, cost_usd=0.0, cost_basis="no_generation",
                        tokens_saved=entry["total_tokens"],
                        estimated_cost_saved_usd=entry["generation_cost_usd"],
                    )
                else:
                    tool_result = None
                    if tool and decision.bypass_reason == "tool_dependent":
                        name, args = tool
                        with timeline.span("tool.execute", "TOOL") as span:
                            tool_result = execute_tool(name, args)
                            attributes(span, tool__name=name, tool__environment=tool_result.get("environment"),
                                       tool__source=tool_result["source"], tool__status=tool_result.get("status"))
                    if decision.bypass_reason == "sensitive_data":
                        generated = Generation("Remove personal data or credentials before asking.")
                    else:
                        with timeline.span("llm.generate", "LLM") as span:
                            invoked = True
                            generated = await app.state.generator.generate(body.message, decision.critical_key, tool_result)
                            attributes(span, llm__model_name=settings.llm_model, provider__mode=settings.provider_mode,
                                       llm__token_count__prompt=generated.input_tokens,
                                       llm__token_count__completion=generated.output_tokens,
                                       llm__token_count__total=generated.total_tokens,
                                       llm__generation_latency_ms=generated.latency_ms,
                                       llm__cost_usd=generated.cost_usd, llm__cost_basis=generated.cost_basis)
                    result.update(
                        response=generated.response, input_tokens=generated.input_tokens,
                        output_tokens=generated.output_tokens, total_tokens=generated.total_tokens,
                        cost_usd=generated.cost_usd, cost_basis=generated.cost_basis, llm_invoked=invoked,
                        generation_latency_ms=generated.latency_ms if invoked else None,
                    )
                    if decision.can_write:
                        embedding = await cache.store(
                            body.message, decision.critical_key, generated, lookup.vector if lookup else None, timeline,
                        )
                        if lookup is None:
                            result["embedding_latency_ms"] = embedding
                result["latency_ms"] = (perf_counter() - timeline.started) * 1000
                if result["cached"]:
                    result["estimated_latency_saved_ms"] = max(
                        0.0, entry["generation_latency_ms"] - result["latency_ms"],
                    )
                attributes(root, cache__status=result["cache_status"], cache__bypass_reason=decision.bypass_reason,
                           cache__similarity=result["similarity"], cache__distance=result["distance"],
                           request__latency_ms=result["latency_ms"], embedding__latency_ms=result["embedding_latency_ms"],
                           redis__lookup_latency_ms=result["redis_lookup_latency_ms"],
                           llm__token_count__prompt=result["input_tokens"],
                           llm__token_count__completion=result["output_tokens"],
                           llm__token_count__total=result["total_tokens"], llm__cost_usd=result["cost_usd"],
                           llm__cost_basis=result["cost_basis"])
            except Exception as exc:
                if isinstance(exc, RedisError):
                    failure = (503, "Cache unavailable.")
                elif isinstance(exc, (OpenAIError, ValueError)) and invoked:
                    failure = (502, "Generation provider failed.")
                else:
                    failure = (500, "Request failed.")
                log.warning("Chat failed (%s)", type(exc).__name__)
                root.set_status(Status(StatusCode.ERROR, failure[1]))
                attributes(root, error__type=type(exc).__name__,
                           request__latency_ms=(perf_counter() - timeline.started) * 1000)
        if failure:
            return await error_response(timeline, *failure, invoked=invoked)
        await record(result, invoked=invoked)
        return ChatResponse(**result, spans=timeline.spans)

    return app
