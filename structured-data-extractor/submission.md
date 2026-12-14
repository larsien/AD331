### Week 2 Hands-On Assignment Submission

* **Student Name:** [Your Name]
* **GitHub Repository URL:** https://github.com/larsien/AD331 · [Week 2 assignment branch](https://github.com/larsien/AD331/tree/larsien/structured-data-extractor/structured-data-extractor)
* **Live Deployment URL (if applicable):** Docker demo note — Compose configuration validated. Docker Desktop ran out of space while writing its Linux VM log, so container health and browser access remain unverified. Streamlit ran locally and the browser demo passed. [Live demo screenshot](evidence/native-live.png) · [Docker diagnostics](evidence/docker-diagnostics.log)
* **YouTube Video Link:** Pending (Duration: pending). [Six-minute walkthrough script](walkthrough.md)
* **Extraction Domain Implemented:** Commercial invoices in PDF, HTML, and plain text.
* **Validation Strategy:** Pydantic v2 + Ollama native JSON Schema constrained decoding + reflection self-correction. Decimal reconciliation checks line totals, subtotal, and grand total. Syntax repair runs the full schema again, and irrecoverable responses are persisted to the DLQ.

## Actual verification

| Verification | Observed result | Evidence |
| --- | --- | --- |
| `uv run pytest -v` | 48 passed and one opt-in integration test skipped. | [Test output](evidence/pytest.log) |
| Real Ollama integration | 1 passed, 48 deselected. Model `qwen2.5:7b` returned invoice `HLS-1042` on attempt 1 with zero errors. It extracted two line items and a date of 2024-10-12. USD subtotal 1,249.50, tax 99.96, and total 1,349.46 all matched the source. Every reconciliation difference was USD 0.00. | [Integration test output](evidence/pytest-ollama.log) · [Actual request, raw model response, and result](evidence/ollama-live.json) |
| Native Streamlit browser | Live extraction succeeded from the bundled sample, an uploaded PDF, pasted HTML, and pasted text. The native Streamlit health endpoint returned `ok`. | [Live screenshot](evidence/native-live.png) · [Browser log](evidence/browser.log) · [Health response](evidence/native-health.log) |
| Reflection simulation | A zero quantity failed on attempt 1. The second scripted response validated. The UI reported `RECOVERED`, showed stage `reflection`, and displayed the corrective prompt in the attempt trace. | [Reflection screenshot](evidence/native-reflection.png) |
| Failure simulation | Four scripted attempts failed. The UI showed `DLQ_FAILED`, three corrective prompts, and a DLQ record. The persisted file matched the displayed ID, contained all four attempts, and had permission mode `0600`. | [DLQ screenshot](evidence/native-dlq.png) · [Sanitized persisted-record summary](evidence/dlq-simulation-summary.json) |
| Docker Compose | `docker compose up --build -d --wait --wait-timeout 60` timed out after 100 seconds and `docker compose ps` also timed out. The VM log reported `no space left` while writing `Data/log/vm/init.log`. The Docker socket ping timed out and Chromium recorded `ERR_CONNECTION_REFUSED` on port 8531. | [Compose output](evidence/docker.log) · [Daemon diagnostics](evidence/docker-diagnostics.log) · [Browser log](evidence/browser.log) |

## Rubric review

| Area | Submission reference |
| --- | --- |
| Schema, normalization, and reconciliation | [Models](models.py) · [Schema tests](tests/test_extraction.py) |
| Ingestion, fixtures, and real constrained generation | [Ingestion](ingest.py) · [Sample files](samples/) · [Ollama test](tests/test_ollama_integration.py) |
| Reflection, JSON repair, and local DLQ | [Extractor](extractor.py) · [Fallback tests](tests/test_fallbacks.py) |
| Interactive dashboard | [Streamlit application](app.py) · [Browser evidence](evidence/browser.log) |
| AI audit and security | [Prompt and audit log](ai_prompt_log.md) · [Security and limitations](README.md#ai-audit-log-summary) |
| Deployment and reproducibility | [Dockerfile](Dockerfile) · [Compose](docker-compose.yml) · [uv lock](uv.lock) · [Setup](README.md#installation-and-setup) |
| Walkthrough | [6-minute recording script](walkthrough.md) |

The evidence uses synthetic invoices. The submitted DLQ summary includes failure metadata without the original provider payload. Human sign-off and a recorded video are pending.
