# Resilient Unstructured Data Extraction & Pydantic Validation Pipelines

AD331 Week 2 · Invoice extraction from PDF, HTML, and plain text. The Streamlit dashboard shows the source, validated invoice, reconciliation differences, and every provider attempt.

## Architecture

```mermaid
flowchart TD
    A["PDF, HTML, or plain text"] --> B["Normalize text and check input limits"]
    B --> C["Ollama /api/chat with Pydantic JSON Schema in format"]
    C --> D["Decode JSON and validate complete invoice"]
    D -->|Valid| E["Display invoice and Decimal reconciliation"]
    D -->|Corrective attempts remain| F["Bounded diagnostic prompt and backoff"]
    F --> C
    D -->|Exhausted; malformed JSON available| G["json_repair and compare significant tokens"]
    G -->|Comma-only change| H["Repeat complete invoice validation"]
    H -->|Valid| E
    G -->|Unsafe or unrepaired| I["Atomically persist DLQ record"]
    H -->|Invalid| I
    D -->|Exhausted; no repair candidate| I
    B -->|Unreadable or too large| J["Show ingestion error"]
```

## Schema and validation

| Model | Required fields and rules |
| --- | --- |
| `LineItem` | Nonblank description up to 240 characters, strict integer quantity from 1 through 1,000,000, positive unit price, and nonnegative line total. |
| `InvoiceExtraction` | Invoice number matching `^[A-Z0-9][A-Z0-9-]{2,31}$`, nonblank vendor up to 160 characters, calendar date, USD/EUR/GBP currency, 1–100 line items, nonnegative subtotal, tax, and grand total. Extra fields fail validation. |
| `ExtractionResult` | Execution status, recovery stage, attempt records, and either a validated invoice or a persisted DLQ ID. Attempts retain durations in milliseconds, structured errors, and the exact corrective user prompt when dispatched. |

Dates accept ISO `YYYY-MM-DD` and English ordinal forms such as `12th of Oct, 2024`. Numeric dates, timestamps, impossible dates, and ambiguous slash dates fail. Currency codes are case-insensitive. `US$`, `€`, and `£` map to USD, EUR, and GBP. A dollar-prefixed amount such as `$1,249.50` requires the invoice currency to be USD. Grouped amounts use comma thousands separators and a decimal point.

Money uses `Decimal` with at most 12 digits and two decimal places. JSON decimal numbers are decoded directly to Decimal, and the app serializes money as strings. For each check, the signed difference is **reported minus calculated**. The validator accepts differences within an inclusive `±0.02`.

- Line total versus quantity × unit price.
- Subtotal versus the sum of reported line totals.
- Grand total versus reported subtotal + tax.

## Retry and fallback behavior

`SchemaExtractor.extract_with_retry(raw_text, max_retries=3)` sends one initial provider request and up to three corrective requests. `max_retries` accepts integers from 0 to 3. Turning off reflection sends only the initial request and still permits local syntax repair. Each provider call counts as an attempt, including a timeout or connection failure. Backoff before the corrective calls is `base × 1, 2, 4`, with a 0.25-second default base. Progress, attempt count, and recovery stage are visible in the UI.

Each retry is an independent request with the same native schema. Its user prompt contains up to 8,000 characters total, including source excerpts, at most 1,800 characters of the previous response, and up to ten validation diagnostics. The first and last excerpts retain common header and totals context for long invoices. Full Pydantic error locations, messages, and types remain in the attempt trace.

After the provider budget runs out, `json_repair` can recover syntax if a malformed candidate remains. The pipeline accepts comma-separator changes only, rejects duplicate keys and non-finite numbers, and runs the entire invoice schema again. A failed check returns no invoice.

| Execution status | Recovery stage | Meaning |
| --- | --- | --- |
| `SUCCESS` | `initial` | The first provider response validated. |
| `RECOVERED` | `reflection` | A corrective provider response validated. |
| `RECOVERED` | `json_repair` | Local syntax repair produced a fully validated invoice. |
| `DLQ_FAILED` | `dlq` | Failure persisted as a private local JSON file. |

The DLQ writes a UUID, UTC timestamp, attempt metadata and errors, and the last relevant provider payload. Writes use a private temporary file, fsync, and atomic rename. Ingestion errors occur before provider attempts. A storage failure surfaces as an app error rather than a persisted result.

## Run locally

Use Python 3.11 or later, uv, and a running Ollama server. The evidence uses locally installed `qwen2.5:7b` (ID `845dbda0ea48`).

```bash
git clone --branch larsien/structured-data-extractor https://github.com/larsien/AD331.git
cd AD331/structured-data-extractor
uv sync --locked
ollama list
# Run ollama pull qwen2.5:7b if the tag is absent.
uv run --locked streamlit run app.py --server.address 127.0.0.1 --server.port 8532 --server.headless true
```

Open <http://127.0.0.1:8532>. Select **Live Ollama**, a bundled sample, or the PDF upload, HTML paste, or text paste input. Click **Extract invoice**. Use **Enable corrective retries** to change the attempt budget. The execution-mode selector also offers scripted reflection recovery and irrecoverable failure. Both simulations use the golden PDF and are labeled in the dashboard. With corrective retries enabled, reflection recovers on attempt 2 and failure persists after attempt 4.

Native defaults are `OLLAMA_URL=http://127.0.0.1:11434`, `OLLAMA_MODEL=qwen2.5:7b`, `OLLAMA_TIMEOUT=60`, `BACKOFF_SECONDS=0.25`, and `DLQ_DIR=.dlq`. Export variables before starting the native app. Compose reads `.env` when present.

## Docker Compose

On Docker Desktop the container uses `http://host.docker.internal:11434` to reach host Ollama. On Linux, set `OLLAMA_URL` to a host address the container can reach and ensure Ollama listens on that interface. Set `APP_PORT` in `.env` to change the default loopback port 8531. The named volume retains the DLQ across container replacement.

```bash
cp .env.example .env
docker compose config -q
docker compose up --build -d --wait --wait-timeout 60
docker compose ps
curl -fsS http://127.0.0.1:8531/_stcore/health
```

The built-in health check probes Streamlit. Run a live extraction at <http://127.0.0.1:8531> to verify Ollama connectivity. The submitted environment's Docker Desktop engine could not start after a disk-write failure. The Compose deployment and browser checks did not pass there. [Deployment attempt](evidence/docker.log) · [Daemon diagnostics](evidence/docker-diagnostics.log)

## Samples and verification

| Sample | Intent | Expected total |
| --- | --- | --- |
| `samples/golden.pdf` | Standard two-row invoice for the first-attempt test and simulations. | USD 351.00 |
| `samples/messy.pdf` | Offset columns, supplementary item text, ordinal date, separate due date and prior balance. | USD 1,349.46 |
| `samples/messy.html` | Table cells, inline markup, hidden draft value, and page chrome. | GBP 54.00 |

```bash
uv run --locked python samples/generate_pdfs.py
uv run pytest -v
RUN_OLLAMA_INTEGRATION=1 OLLAMA_EVIDENCE=evidence/ollama-live.json uv run pytest -v -m ollama
```

The default tests use scripted provider responses or mocked HTTP transport. The opt-in integration calls Ollama over HTTP, captures the actual native schema request and response for the synthetic messy fixture, and checks the exact amounts and reconciliation. [Default run](evidence/pytest.log) · [Integration run](evidence/pytest-ollama.log) · [Live exchange](evidence/ollama-live.json)

## Security limits and AI audit

The app sends text to the configured Ollama endpoint. Documents and previous responses are encoded as data in the user message; application instructions occupy the system message. The provider request has no tools, HTML scripts and hidden elements are dropped, and the UI displays text and JSON as inert content. Prompt injection can still influence which schema-valid facts the model picks. Review the source before relying on extracted values for payments or accounting. Schema validation checks structure and arithmetic. Source fidelity still requires review.

PDFs are capped at 5 MiB and 20 pages. HTML input is capped at 200,000 characters, normalized source text at 12,000 characters, and responses at 64 KiB. Image-only PDFs need OCR. Highly complex PDFs can require CPU and memory isolation beyond this coursework app. The UI has no authentication and is intended for a trusted local operator. Local DLQ files can contain invoice values and should be protected and retained according to local policy. Git ignores the default DLQ directories and secret env files. Checked-in evidence uses synthetic fixtures.

The initial Pydantic draft accepted a Unix timestamp encoded as a string and treated a Boolean quantity as one. Both defects were reproduced, fixed, and covered by regression tests. [AI prompt and audit log](ai_prompt_log.md) · [Submission and evidence index](submission.md)
