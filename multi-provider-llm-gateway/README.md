# AD331 · Multi-Provider Async LLM Gateway

A FastAPI application that streams OpenAI Chat Completions and Anthropic Messages through the same typed Python interface and sends text and telemetry to the browser over SSE. Run both providers with the same prompt and temperature to compare completed requests side by side.

## Run locally

From the repository root, enter the assignment directory. Python 3.11 and uv are required. The lockfile includes the runtime and test dependencies.

```sh
cd multi-provider-llm-gateway
uv sync --locked
cp .env.example .env
uv run --locked uvicorn gateway.app:app --host 127.0.0.1 --port 18531
```

Open [http://127.0.0.1:18531/](http://127.0.0.1:18531/) and use **Generate**, **Cancel**, or **Reset**. Pick an available port if 18531 is occupied. The app defaults to **MOCK**, where the official SDKs consume delayed synthetic wire frames without calling either API. The dashboard labels simulated usage and cost. Fixture timing reflects a local run and is not a provider benchmark.

For **LIVE**, set `GATEWAY_MODE=LIVE`, `OPENAI_API_KEY`, and `ANTHROPIC_API_KEY` in the ignored assignment-local `.env` or the server environment. Restart the server after editing configuration. Each model requires a key with account access to that provider and model. If only one key is configured, the other provider returns a typed error. The initial setup requires network access to download dependencies and the tiktoken vocabulary if those files are uncached.

```sh
uv run pytest -v
uv run --locked python evidence/smoke.py
# After launching a server in LIVE mode with authorized credentials:
uv run --locked python evidence/smoke.py --mode LIVE
```

The same smoke script accepts `--url` for a server on a different port. LIVE runs incur provider charges.

## Deploy with Docker Compose

Compose binds the container on a loopback-only host port, configured with `GATEWAY_PORT`. The image runs under a non-root user and caches the tokenizer at build time. Credentials are supplied at container startup. The build context contains only application code and dependency metadata.

```sh
GATEWAY_PORT=18532 docker compose -p ad331-llm-gateway up --build -d --wait
docker compose -p ad331-llm-gateway ps
curl -fsS http://127.0.0.1:18532/health
uv run --locked python evidence/smoke.py --url http://127.0.0.1:18532
docker compose -p ad331-llm-gateway down
```

The Compose configuration validated on the submission host. Docker Desktop logged an out-of-space error initializing its Linux VM, and Compose could not reach the engine. Local uv served the verified application on 18531. The [Docker evidence](evidence/docker.txt) records the engine failure and [local smoke evidence](evidence/local-smoke.jsonl) records the successful TCP run.

## Streaming architecture

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI and SSE
    participant G as UnifiedLLMGateway
    participant P as Pooled async SDK client
    B->>A: POST /api/stream (prompt, model, temperature)
    A->>G: Open request-local generator
    G-->>B: SSE start with initial telemetry
    G->>P: Start provider stream
    loop Usage and text arrive
        P-->>G: Provider events
        G-->>B: SSE delta or usage with telemetry
    end
    alt Complete stream and usage
        G-->>B: SSE final with token counts and cost
    else Stream or accounting failure
        G-->>B: SSE error with typed code and safe message
    else Cancel or disconnect
        B-->>A: Abort fetch
        A->>G: Cancel iteration and close generator
        G->>P: Release upstream response
    end
```

`UnifiedLLMGateway.stream(prompt, model, temperature=0.7)` yields `StreamChunk` with provider, model, mode, text, event kind, and `Telemetry`. The app opens one async SDK client and HTTP pool per configured provider in its lifespan. Per-request clocks, text, and token counts live inside the generator. The browser reads the POST response with `fetch` and a streaming body reader. `GET /api/models` exposes model IDs and mode. `GET /health` checks the application process.

```sh
curl -N http://127.0.0.1:18531/api/stream \
  -H 'Content-Type: application/json' \
  --data '{"prompt":"Explain streaming in one sentence.","model":"gpt-5.4-mini","temperature":0.7}'
```

| Provider | Streaming and accounting behavior |
| --- | --- |
| OpenAI | Requests `include_usage`, accepts null content and empty `choices`, and requires a choice finish reason plus the usage trailer. Final prompt counts include cached tokens. |
| Anthropic | Reads input counts from `message_start`, renders text deltas, replaces the output count with each cumulative `message_delta`, and requires `message_stop` with complete usage. The final dashboard input count sums base input plus cache reads and writes. |

[OpenAI Chat Completions reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) · [OpenAI streaming guide](https://developers.openai.com/api/docs/guides/streaming-responses) · [Anthropic Messages streaming guide](https://platform.claude.com/docs/en/build-with-claude/streaming)

## Telemetry and pricing

- **TTFT** is monotonic elapsed time to the first nonempty text delta. Before text arrives, the value is unavailable.
- **Generation rate** is completion tokens divided by seconds between first and latest text deltas. It is unavailable for a single text delta. Final elapsed time includes stream completion and usage delivery.
- **Interim counts and cost** are labeled estimated. The OpenAI prompt heuristic uses tiktoken `o200k_base` plus seven Chat Completions framing tokens for one user message. For Anthropic, input count and cost become available after usage arrives. Visible output is retokenized as a whole while provider output counts are pending. Anthropic's interim output proxy uses the OpenAI vocabulary, so it may differ from final counts. [OpenAI Cookbook token estimation](https://cookbook.openai.com/examples/how_to_count_tokens_with_tiktoken)
- **Final counts and cost** use complete provider usage in LIVE and fixture usage in MOCK. OpenAI cached input receives the cached rate. Anthropic cache reads and writes use their respective rates if present. Cost uses Decimal internally and is serialized to six decimal places. It is a standard-list-price calculation based on usage. Account credits, discounts and taxes can change what the provider bills.
- **Incomplete usage** produces an error event with no successful final record. Once a failed or cancelled request ends, its partial text remains visible until the next run or Reset.

Rate verification against official documentation on **2026-12-14 UTC** (2026-12-13 Pacific). Rates are USD per million tokens. These model IDs are documented on the respective provider APIs. Account access remains unverified on the submission host.

| Model | Standard input | Cached input / read | 5m / 1h cache write | Output | Official sources |
| --- | ---: | ---: | ---: | ---: | --- |
| `gpt-5.4-mini` | $0.75 | $0.075 | — | $4.50 | [Model](https://developers.openai.com/api/docs/models/gpt-5.4-mini), [Pricing](https://developers.openai.com/api/docs/pricing), [Temperature with reasoning off](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-5.4) |
| `claude-haiku-4-5-20251001` | $1.00 | $0.10 | $1.25 / $2.00 | $5.00 | [Active legacy model](https://platform.claude.com/docs/en/models/haiku-4-5/overview), [Pricing](https://platform.claude.com/docs/en/about-claude/pricing) |

The Week 1 template lists `gpt-4o`, `gpt-4o-mini`, Claude Sonnet 3.5, and Claude Haiku 3.5. This gateway implements the two IDs in the pricing matrix. The Claude 3.5 models have retired, and OpenAI lists January 14, 2027 as the shutdown date for the two GPT-4o models. [Anthropic model retirements](https://platform.claude.com/docs/en/about-claude/model-deprecations) · [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)

## Security and failure behavior

Each request is limited to a nonblank prompt of up to 8,000 characters, a fixed model allowlist, temperature 0–1, and 512 output tokens. The gateway uses fixed HTTPS origins, a 5-second connect timeout, 20-second HTTP operation timeouts, a 60-second upstream request deadline, and a 10-second SSE send timeout. SDK retries are disabled. Client disconnects and cancellation close the active upstream stream and leave the shared client available for subsequent requests.

Missing and malformed credentials, authentication and permission failures, rate limits, timeouts, connection failures, unsupported models, interruptions and missing usage have typed domain errors. SSE errors carry a fixed code and safe message. Invalid request bodies receive a sanitized HTTP 422. Raw upstream diagnostics and headers remain out of logs and responses. Browser output is appended as text, attempts are serialized, and cancelled streams cannot update the next run. The server binds to localhost in the documented launch paths. The demo does not implement user accounts or a publicly accessible quota service.

## Audit and evidence

The [original prompt](evidence/initial/prompt.md) and [unaltered initial AI draft](evidence/initial/gateway.py.txt) were committed before corrections. The [AI prompt log](ai_prompt_log.md) audits the original lines and shows working fixes. The initial draft indexed an empty OpenAI choices array and double-counted cumulative Anthropic outputs. Both defects were reproduced with SDK wire fixtures. [Initial audit output](evidence/initial-audit.txt)

- [Pytest output](evidence/pytest.txt) covers both SDK wire protocols, token estimation against deterministic expected counts, exact Decimal pricing, concurrent isolation, timeout and cancellation cleanup, typed errors, redaction, and SSE.
- [TCP smoke output](evidence/local-smoke.jsonl) shows multiple arrivals before each final response. [Browser checks](evidence/browser.txt) cover provider switching, live metric updates, cancellation, reset, mobile layout and typed error presentation.
- [Provider comparison screenshot](evidence/mock-comparison.png), [mobile screenshot](evidence/mobile.png), and [typed error screenshot](evidence/live-missing-credentials.png).
- [Submission text and rubric mapping](submission.md) and [6-minute walkthrough script](walkthrough.md).

No LIVE OpenAI or Anthropic generation was executed. Neither API key was available to the server on the submission host. The LIVE browser screenshot demonstrates missing-credential handling. A walkthrough recording remains outstanding.
