import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from decimal import Decimal
from time import perf_counter

import anthropic
import httpx
import openai
import tiktoken
from anyio import CancelScope
from pydantic import ValidationError

from . import errors
from .models import MODELS, GenerationRequest, Mode, ModelSpec, StreamChunk, Telemetry


def openai_encoder() -> tiktoken.Encoding:
    return tiktoken.get_encoding("o200k_base")


def estimate_openai_prompt(prompt: str) -> int:
    # One user message: 3 framing, 1 role, 3 assistant priming tokens.
    return len(openai_encoder().encode_ordinary(prompt)) + 7


@dataclass
class Usage:
    prompt: int | None = None
    completion: int | None = None
    cache_read: int = 0
    cache_write: int = 0
    cache_write_5m: int = 0
    cache_write_1h: int = 0

    def cost(self, spec: ModelSpec) -> Decimal | None:
        if self.prompt is None or self.completion is None:
            return None
        if self.cache_write != self.cache_write_5m + self.cache_write_1h:
            return None
        return (
            self.prompt * spec.input_rate
            + self.completion * spec.output_rate
            + self.cache_read * spec.cache_read_rate
            + self.cache_write_5m * spec.input_rate * Decimal("1.25")
            + self.cache_write_1h * spec.input_rate * Decimal("2")
        ) / 1_000_000


@asynccontextmanager
async def managed_stream(manager):
    stream = await manager.__aenter__()
    try:
        yield stream
    finally:
        with CancelScope(shield=True):
            await manager.__aexit__(None, None, None)


async def openai_events(client, request, usage: Usage):
    stream = await client.chat.completions.create(
        model=request.model, messages=[{"role": "user", "content": request.prompt}],
        temperature=request.temperature, reasoning_effort="none", max_completion_tokens=512,
        service_tier="default", stream=True, stream_options={"include_usage": True},
    )
    finished = False
    async with managed_stream(stream) as events:
        async for event in events:
            if event.usage is not None:
                details = event.usage.prompt_tokens_details
                usage.cache_read = (details.cached_tokens or 0) if details else 0
                usage.prompt = event.usage.prompt_tokens - usage.cache_read
                usage.completion = event.usage.completion_tokens
                yield ""
            if event.choices:
                choice = event.choices[0]
                finished = finished or choice.finish_reason is not None
                if choice.delta.content:
                    yield choice.delta.content
    if not finished:
        raise errors.InterruptedStream("OpenAI")


def update_anthropic_input(usage: Usage, counts):
    if counts.input_tokens is not None:
        usage.prompt = counts.input_tokens
    if counts.cache_read_input_tokens is not None:
        usage.cache_read = counts.cache_read_input_tokens
    if counts.cache_creation_input_tokens is not None:
        usage.cache_write = counts.cache_creation_input_tokens
    detail = getattr(counts, "cache_creation", None)
    if detail:
        usage.cache_write_5m = detail.ephemeral_5m_input_tokens
        usage.cache_write_1h = detail.ephemeral_1h_input_tokens


async def anthropic_events(client, request, usage: Usage):
    manager = client.messages.stream(
        model=request.model, messages=[{"role": "user", "content": request.prompt}],
        temperature=request.temperature, max_tokens=512, service_tier="standard_only",
    )
    stopped = False
    async with managed_stream(manager) as events:
        async for event in events:
            if event.type == "message_start":
                update_anthropic_input(usage, event.message.usage)
                yield ""
            elif event.type == "content_block_delta" and event.delta.type == "text_delta":
                if event.delta.text:
                    yield event.delta.text
            elif event.type == "message_delta":
                update_anthropic_input(usage, event.usage)
                usage.completion = event.usage.output_tokens
                yield ""
            elif event.type == "message_stop":
                stopped = True
    if not stopped:
        raise errors.InterruptedStream("Anthropic")


def classify_error(exc: Exception, provider: str, emitted: bool) -> errors.GatewayError:
    status = getattr(exc, "status_code", None) if isinstance(
        exc, (openai.APIStatusError, anthropic.APIStatusError),
    ) else None
    if status in (401, 403):
        return errors.AuthenticationFailed(provider)
    if status == 429:
        return errors.RateLimited(provider)
    if status == 404:
        return errors.UnsupportedModel(provider)
    if status in (408, 504) or isinstance(
        exc, (TimeoutError, httpx.TimeoutException, openai.APITimeoutError, anthropic.APITimeoutError),
    ):
        return errors.ProviderTimeout(provider)
    if not emitted and isinstance(
        exc, (httpx.TransportError, openai.APIConnectionError, anthropic.APIConnectionError),
    ):
        return errors.ConnectionFailed(provider)
    return errors.InterruptedStream(provider)


class UnifiedLLMGateway:
    def __init__(
        self, clients: dict[str, openai.AsyncOpenAI | anthropic.AsyncAnthropic],
        credential_errors: dict[str, type[errors.GatewayError]], mode: Mode, timeout: float = 60,
    ):
        self.clients = clients
        self.credential_errors = credential_errors
        self.mode = mode
        self.timeout = timeout

    async def stream(self, prompt: str, model: str, temperature: float = 0.7) -> AsyncGenerator[StreamChunk, None]:
        try:
            request = GenerationRequest(prompt=prompt, model=model, temperature=temperature)
        except ValidationError:
            raise errors.InvalidRequest() from None
        spec = MODELS.get(model)
        if spec is None:
            raise errors.UnsupportedModel()
        provider = spec.provider
        if credential_error := self.credential_errors.get(provider):
            raise credential_error(provider)

        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.timeout
        started = perf_counter()
        first = last = None
        usage = Usage()
        estimate = estimate_openai_prompt(prompt) if provider == "OpenAI" else None
        text_parts: list[str] = []
        encoder = openai_encoder()

        def chunk(kind, text=""):
            completion = usage.completion
            if completion is None:
                completion = len(encoder.encode_ordinary("".join(text_parts)))
            counts = Usage(
                prompt=usage.prompt if usage.prompt is not None else estimate,
                completion=completion, cache_read=usage.cache_read,
                cache_write=usage.cache_write, cache_write_5m=usage.cache_write_5m,
                cache_write_1h=usage.cache_write_1h,
            )
            cost = counts.cost(spec)
            generation_seconds = last - first if first is not None and last is not None else 0
            return StreamChunk(
                kind=kind, text=text, provider=provider, model=model, mode=self.mode,
                telemetry=Telemetry(
                    ttft_ms=(first - started) * 1000 if first is not None else None,
                    tokens_per_second=completion / generation_seconds if generation_seconds > 0 else None,
                    elapsed_ms=(perf_counter() - started) * 1000,
                    prompt_tokens=None if counts.prompt is None else counts.prompt + counts.cache_read + counts.cache_write,
                    completion_tokens=completion, cost_usd=cost,
                    usage_status=("provider" if self.mode == "LIVE" else "fixture") if kind == "final" else "estimated",
                ),
            )

        adapter = openai_events if provider == "OpenAI" else anthropic_events
        events = adapter(self.clients[provider], request, usage)
        try:
            yield chunk("start")
            while True:
                async with asyncio.timeout_at(deadline):
                    text = await anext(events, None)
                if text is None:
                    break
                if text:
                    last = perf_counter()
                    if first is None:
                        first = last
                    text_parts.append(text)
                yield chunk("delta" if text else "usage", text)
            if usage.cost(spec) is None:
                raise errors.MissingUsage(provider)
        except errors.GatewayError:
            raise
        except (openai.APIError, anthropic.APIError, httpx.HTTPError, TimeoutError,
                ValueError, AttributeError, TypeError, IndexError, KeyError) as exc:
            raise classify_error(exc, provider, bool(text_parts)) from None
        finally:
            await events.aclose()
        yield chunk("final")
