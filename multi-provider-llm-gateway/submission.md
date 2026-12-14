# AD331 Hands-On Assignment Submission

- **Assignment** — Multi-Provider Async LLM Gateway & Real-Time Telemetry Engine
- **Student Name** — [Enter your name]
- **GitHub Repository URL** — https://github.com/larsien/AD331
- **Submission Branch** — [larsien/llm-gateway](https://github.com/larsien/AD331/tree/larsien/llm-gateway/multi-provider-llm-gateway)
- **Live Deployment URL (if applicable)** — Local FastAPI demo verified at `http://127.0.0.1:18531/`.
- **YouTube Video Link** — Outstanding. [6-minute walkthrough script](walkthrough.md)
- **Test Results** — 42 passed using `uv run pytest -v`. [Actual pytest output](evidence/pytest.txt)
- **Submission Status** — PARTIALLY READY. Docker container execution, paid-provider verification, and the recording are outstanding.

The gateway uses persistent official async OpenAI and Anthropic SDK clients, a shared typed streaming protocol, and a FastAPI SSE dashboard. With MOCK wire fixtures I verified incremental streaming over TCP, cancellation and reset, browser telemetry updates, and the final side-by-side comparison. I reproduced and fixed the initial draft's OpenAI empty-choice crash and Anthropic cumulative output overcount. Valid API credentials were unavailable for both providers, so there are no paid-provider metrics. Docker Desktop failed to initialize its Linux VM with an out-of-space error. The local uv deployment passed. [Browser evidence](evidence/browser.txt) · [TCP smoke evidence](evidence/local-smoke.jsonl) · [Docker evidence](evidence/docker.txt) · [AI audit](ai_prompt_log.md)

The headings follow the Canvas field conventions found in the repository's [existing course submission checklist](../docs/submission-checklist.md). That checklist covers another assignment. The gateway-specific Canvas form and official 100-point weighting were unavailable, so the audit below maps each supplied requirement and mandatory test category to evidence.

## Requirement audit

| Requirement | Assessment | Evidence |
| --- | --- | --- |
| 1. Setup and scope | Implemented in the assignment directory on the dedicated branch. Uses Python 3.11, uv and a checked lockfile. | [README](README.md), [pyproject](pyproject.toml), [uv.lock](uv.lock), [.env.example](.env.example), [Dockerfile](Dockerfile), [Compose](docker-compose.yml) |
| 2. Unified async architecture | Both official async SDKs consume provider-specific wire fixtures through pooled clients. Cancellation and concurrency are tested. | [Gateway](gateway/core.py), [lifecycle](gateway/app.py), [tests](evidence/pytest.txt) |
| 3. Telemetry and pricing | Monotonic TTFT and elapsed time, generation rate, interim counts, provider usage, and Decimal pricing are verified in tests. Official list prices and verification date are documented. | [Pricing](README.md#telemetry-and-pricing), [tests](evidence/pytest.txt) |
| 4. Interactive application | Responsive UI, SSE updates, switching, cancellation, typed errors, and matched-prompt comparison verified in the browser. | [Browser log](evidence/browser.txt), [comparison](evidence/mock-comparison.png), [mobile](evidence/mobile.png) |
| 5. Security and resilience | Typed errors and safe validation, independent request state, bounded timeouts, SDK retries disabled, and partial failures withheld from final accounting. | [Security tests](tests/test_security.py), [stream tests](tests/test_gateway.py) |
| 6. AI draft and audit | Prompt and first draft frozen before implementation. Two defects reproduced using the original code and exact corrective excerpts recorded. | [Prompt](evidence/initial/prompt.md), [draft](evidence/initial/gateway.py.txt), [run](evidence/initial-audit.txt), [audit](ai_prompt_log.md) |
| 7. Mandatory QA | All five mandatory automated categories and extended regressions passed using SDK wire fixtures and ASGI tests. | [Tests](evidence/pytest.txt), mandatory checks below |
| 8. Deployment and verification | Local health and incremental TCP SSE verified. Docker Compose config validated. Docker engine unresponsive during startup. OpenAI and Anthropic live runs blocked by missing credentials. | [Local logs](evidence/local-smoke.jsonl), [Docker logs](evidence/docker.txt), [LIVE credential error](evidence/live-missing-credentials.png) |
| 9. Documentation and submission | README, submission text, walkthrough script, and genuine screenshot and test evidence included. Recording outstanding. | [README](README.md), [script](walkthrough.md), [evidence](evidence/) |
| 10. Git delivery | Dedicated branch and repository links above. | [Branch history](https://github.com/larsien/AD331/commits/larsien/llm-gateway/) |

## Five mandatory checks

| Mandatory category | Automated evidence |
| --- | --- |
| Unified streaming protocol for OpenAI and Anthropic | `test_unified_protocol_and_positive_final_telemetry` for both SDKs, and `test_sse_contract` for both HTTP paths |
| Deterministic prompt-token verification within ±10% | `test_openai_prompt_estimate_within_ten_percent` checks independently specified deterministic counts |
| Positive final telemetry | `test_unified_protocol_and_positive_final_telemetry` verifies TTFT, token counts, throughput, elapsed time, and cost |
| Descriptive typed authentication errors | `test_typed_sdk_status_errors_are_redacted` checks both providers' HTTP 401/403 and `test_lifespan_checks_credentials_and_returns_safe_sse_error` checks missing and malformed keys |
| Secret redaction | SDK error, request validation, config response, and browser HTML coverage in [tests/test_security.py](tests/test_security.py) |
