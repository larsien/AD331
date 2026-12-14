### Week 1 Hands-On Assignment Submission

* **Student Name:** [Your Name]
* **GitHub Repository URL:** https://github.com/larsien/AD331 ([assignment directory on the submission branch](https://github.com/larsien/AD331/tree/larsien/llm-gateway/multi-provider-llm-gateway))
* **Live Deployment URL (if applicable):** No hosted URL. Local FastAPI demo verified with uv at `http://127.0.0.1:18531/`. Docker Compose configuration validated. Container verification was blocked by a Docker Desktop disk-space error.
* **YouTube Video Link:** Pending recording (Duration: N/A). [Walkthrough script (6:00 planned)](https://github.com/larsien/AD331/blob/larsien/llm-gateway/multi-provider-llm-gateway/walkthrough.md)
* **Supported Models:** OpenAI (`gpt-5.4-mini`), Anthropic (`claude-haiku-4-5-20251001`). Both were verified with SDK wire fixtures in MOCK mode. LIVE generation remains pending because API credentials were unavailable.

The template lists earlier model IDs. Anthropic retired Claude Sonnet 3.5 on October 28, 2025 and Claude Haiku 3.5 on February 19, 2026. OpenAI lists January 14, 2027 as the shutdown date for `gpt-4o` and `gpt-4o-mini`. [Anthropic model retirements](https://platform.claude.com/docs/en/about-claude/model-deprecations) · [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations)

---

## Verification and grading evidence

**42 tests passed** using `uv run pytest -v`. The local FastAPI run verified incremental SSE over TCP, provider switching, live metric updates, cancellation, reset, and same-prompt comparison in MOCK mode. The original AI draft's OpenAI empty-choice crash and Anthropic cumulative output overcount were both reproduced and corrected. [Pytest output](evidence/pytest.txt) · [Browser evidence](evidence/browser.txt) · [TCP smoke evidence](evidence/local-smoke.jsonl) · [Docker evidence](evidence/docker.txt) · [AI audit](ai_prompt_log.md)

The tables map the supplied requirements and mandatory test categories to the available evidence. The official 100-point weighting was unavailable.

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
