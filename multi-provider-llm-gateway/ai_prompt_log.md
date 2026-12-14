# AI prompt log and baseline audit

The [initial generation prompt](evidence/initial/prompt.md) and [first AI-generated gateway core](evidence/initial/gateway.py.txt) were frozen in commit `2644261` before the application was implemented. The first prompt scoped the draft to the core async stream. The broader assignment requirements govern the submitted application and tests. The file is kept as text so the draft is excluded from runtime and pytest imports.

## Audit of the original lines

| Draft lines | Finding | Submitted implementation and verification |
| --- | --- | --- |
| 1–8 | Async SDK imports and an async generator avoided synchronous network calls. The function returned untyped dictionaries and had no explicit timeout. | The gateway yields Pydantic chunks. SDK read/connect limits and a per-request deadline are covered by timeout tests. Tokenizer initialization runs at startup. |
| 9–13 | The clock was monotonic and all counters were request-local. Initializing usage to zero could falsely imply an exact count if the API omitted usage. | Unavailable counts start as `None`. Concurrent tests check separate text and counts across requests using the same clients. |
| 14–20 | Prefix routing could send arbitrary model IDs upstream. The OpenAI client opened and closed on every request. Streaming usage was requested correctly, but SDK retries were left at defaults. | Model allowlist and FastAPI lifespan own the client's lifetime. Per-stream cleanup is separate, and both SDKs use zero retries. |
| 21–28 | The first event set TTFT, even if it carried only a role. Null text was skipped after array lookup, but the usage-only frame has zero choices. The lookup raised before usage was stored. | Check usage and choices independently. TTFT is set only for nonempty text. A wire test covers a role-only null delta and empty-choice usage. |
| 29–35 | Fixed OpenAI rates were attached to every `gpt-` model. Every other name was routed to Anthropic, with a new client each time. | Verified per-model Decimal rates and persistent SDK clients replace both assumptions. |
| 36–43 | Anthropic `message_start` set TTFT too early. The text filter was appropriate, but summing cumulative counts inflated outputs. The draft never checked for `message_stop`. | Use text-only TTFT, assign cumulative usage, and require terminal events. A fixture with cumulative outputs 4 then 7 ends at 7. |
| 44–45 | The error interpolated the upstream exception and chained it. Authentication errors and interrupted streams shared a generic type, and an upstream response body could become visible. | Typed domain errors use fixed strings and suppress chained display. Security tests exercise 401, 403, 429 and secret-bearing upstream bodies. |
| 47–51 | Float arithmetic could introduce fractional rounding artifacts. Completion always ended with a success record on clean EOF, even without complete usage. | Decimal costs retain precision until serialization. Missing usage and incomplete termination emit errors. Tests verify six-decimal serialization and no success after a partial failure. |
| 15–20, 31–35 | Context managers close on generator exit, but the draft had no HTTP disconnect owner, no downstream send bound, and no explicit cancellation propagation test. | Closing SSE owns the generator and shields upstream cleanup from disconnect cancellation. Tests cancel direct consumers and simulate an ASGI disconnect. |

## Exact code excerpts from the initial and submitted implementations

**OpenAI usage-only trailer.** The initial run yielded text and then raised an `IndexError` when the fixture sent `choices=[]`. [Reproduction output](evidence/initial-audit.txt)

Before, from lines 22–26:

```python
ttft = ttft or time.perf_counter() - started
text = event.choices[0].delta.content
if text:
    yield {"text": text}
if event.usage:
```

After, from `openai_events` in [gateway/core.py](gateway/core.py):

```python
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
```

**Anthropic cumulative output.** The unmodified initial draft reported 11 output tokens for cumulative frames 4 then 7. The final count must be 7. [Reproduction output](evidence/initial-audit.txt)

Before, from lines 41–42:

```python
if event.type == "message_delta":
    output_tokens += event.usage.output_tokens
```

After, from `anthropic_events` in [gateway/core.py](gateway/core.py):

```python
elif event.type == "message_delta":
    update_anthropic_input(usage, event.usage)
    usage.completion = event.usage.output_tokens
    yield ""
```

The baseline reproduction and final tests use synthetic provider wire responses consumed by the actual async SDKs. They establish event parsing and accounting behavior under the tested conditions. The app's live account access was not verified.
