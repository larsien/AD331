# Production LLMOps Engine

An AD331 Week 10 operations assistant with a real semantic cache and request trace inspection. FastAPI serves the API and cockpit. Redis Stack stores public operations responses and counters. Sentence Transformers embeds requests locally. The generator is either a labeled deterministic mock or an asynchronous OpenAI-compatible client.

```mermaid
flowchart LR
    C[Client] --> LB[Cloud Load Balancer or TLS reverse proxy]
    LB --> A[FastAPI]
    A --> P[Cache policy]
    P --> S[Semantic Cache: MiniLM and Redis HNSW]
    S --> H{Hit or Miss}
    H -- Hit --> R[Response]
    H -- Miss --> L[LLM Gateway]
    P -- Bypass or refresh --> L
    L --> T[Tool Dispatch when required]
    T --> G[Generation]
    G --> U[Cache Update if eligible]
    U --> R
    A -. Asynchronous OTLP batch export .-> O[Arize Phoenix]
```

## Request lifecycle and cache

1. Validate input and open the root span. A process-keyed HMAC correlates requests by session without exporting the raw identifier. Session IDs grant no authorization.
2. A full-match public catalog classifies requests. Eligible queries run local embedding inference on a worker thread and search the five nearest Redis candidates.
3. A hit requires a matching critical entity key and sufficient cosine similarity. Misses and bypasses can invoke the generator. Tool requests dispatch before generation so it can use the tool result. The clock is real. Cluster and incident fixtures are labeled mock.
4. Eligible generations update Redis atomically with a TTL. The UI renders measured spans and a Phoenix link. OpenTelemetry batches export separately from the request and flushes on shutdown.

The pinned all-MiniLM-L6-v2 model reports **384 dimensions**. Embeddings are normalized, little-endian FLOAT32. RediSearch HNSW uses COSINE with `M=16` and `EF_CONSTRUCTION=200` by default. The model is warmed before the app accepts requests. Index names incorporate the dimensionality and HNSW settings.

```text
similarity = 1.0 − cosine_distance
hit = similarity >= 0.95 AND critical_key_matches AND partition_matches
```

Partitions include provider endpoint and mode, embedding model and revision, LLM model, prompt version, knowledge version and authorization scope. API cache writes are restricted to the public operations catalog. Private, real-time, tool-dependent, conversation-dependent, database-dependent and unrecognized requests bypass reads and writes. Extra entity identifiers, access levels and negation fail the allowlist. Force refresh skips lookup and can update an independently eligible query. Rejected results retain the nearest score when available. Entries contain query, response, versions, scope, token/cost/latency metadata and creation/expiry timestamps. Default TTL is 86,400 seconds.

## Telemetry and attribution

The `agent.request` span parents policy, cache lookup, generation, tool and cache store spans for executed operations. Lookup parents embedding and Redis search. A refresh can embed under cache store. Phoenix links use the collector's project ID and the actual OTLP trace ID. Telemetry exports safe attributes, sanitized tool summaries, and error class names. Raw prompts, responses, headers, credentials and exception bodies stay out of spans.

Generation cost is `(input_tokens × input_price + output_tokens × output_price) / 1,000,000` USD. The API uses provider-reported tokens and configured prices. Missing usage or price is unknown. A hit incurs zero incremental generation API charge, and consumes infrastructure resources. Saved tokens and estimated API cost savings use historical generation metadata. Estimated latency savings are the nonnegative difference between original generation time and current server processing time.

Redis transactions count requests while Redis is reachable. Hit rate is hits divided by hits plus misses. Bypasses and failures are excluded. Totals report known samples and their counts. API latency covers server chat processing through cache or generation. The client benchmark separately measures the HTTP request including transport, metrics recording and serialization.

## Docker and local execution

The multi-stage Dockerfile installs locked dependencies with uv and preloads the model at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. The pinned slim runtime uses UID/GID 10001, dropped capabilities, read-only root, offline model loading, a readiness health check and graceful shutdown. Redis is isolated on the internal network without a published port. The two web ports bind to loopback. Redis AOF and Phoenix SQLite use separate persistent volumes.

```sh
cd production-llmops-engine
uv sync --locked
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
curl -fsS http://localhost:8080/health
curl -fsS http://localhost:8080/ready
uv run python scripts/smoke_test.py
uv run python scripts/benchmark_cache.py
```

Open `http://localhost:8080` for the cockpit and `http://localhost:6006` for Phoenix. Strict smoke testing expects a fresh namespace. Use `CACHE_NAMESPACE=smoke-2 docker compose up -d --wait api` with a new suffix, or `--allow-warm` for repeat checks. The benchmark restarts only the API for a cold-start measurement and uses 10 warm-ups and 50 measured requests per query. Use `--no-restart` for warm-only measurements. Scripts accept `API_URL`. Smoke also accepts `PHOENIX_URL` and `PHOENIX_PROJECT`.

### Environment reference

| Variable | Behavior |
| --- | --- |
| `PROVIDER_MODE` | `mock` by default or `live`. |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `LLM_MODEL` | Live credentials, endpoint (default `https://api.openai.com/v1`), model (default `gpt-4.1-mini`). |
| `LLM_INPUT_PRICE_PER_MILLION`, `LLM_OUTPUT_PRICE_PER_MILLION` | Optional USD per million tokens. |
| `REDIS_URL`, `CACHE_NAMESPACE` | Standalone defaults to localhost Redis. Compose injects the internal URL. Default namespace `ops`. |
| `SEMANTIC_CACHE_THRESHOLD`, `CACHE_TTL_SECONDS` | `0.95` and `86400`. Threshold constrained to [0.95, 1]. |
| `HNSW_M`, `HNSW_EF_CONSTRUCTION` | `16` and `200`. |
| `EMBEDDING_MODEL`, `EMBEDDING_REVISION`, `EMBEDDING_THREADS` | Pinned MiniLM and 2 CPU threads. Preload the matching snapshot to change the model in a container. |
| `PROMPT_VERSION`, `KNOWLEDGE_BASE_VERSION` | Default `1` each. Bump when contents change. |
| `OTLP_TRACES_ENDPOINT`, `PHOENIX_INTERNAL_URL`, `PHOENIX_PUBLIC_URL`, `PHOENIX_PROJECT` | Compose supplies the collector and UI URLs. Project defaults to `production-llmops-engine`. |
| `API_PORT`, `PHOENIX_PORT` | Local published ports `8080` and `6006`. |

### Tests

```sh
uv run pytest -v -m 'not integration'
docker run -d --rm --name week10-test-redis -p 127.0.0.1:16379:6379 redis/redis-stack-server:7.4.0-v8
TEST_REDIS_URL=redis://127.0.0.1:16379/0 TEST_API_URL=http://localhost:8080 uv run pytest -v
docker stop week10-test-redis
```

Set `TEST_LIVE_BASE_URL`, `TEST_LIVE_MODEL` and `TEST_LIVE_API_KEY` to exercise a real provider. The committed full run used local Ollama. Missing integration configuration causes explicit skips. Mandatory semantic tests use real Redis and real MiniLM. Accounting unit tests use mock transport, and trace assertions use an in-memory exporter.

## Benchmark results

On the native macOS arm64 stack, warm HTTP p50/p95/p99 were **5.55/6.83/7.37 ms** exact and **5.65/6.98/7.10 ms** paraphrase. Redis p95 was **0.32 ms** for both. Cold startup took **8.21 s**, and warm hits invoked the generator zero times. The earlier Compose smoke hit samples took **49.69 ms** exact and **48.37 ms** paraphrase in server processing, dominated by CPU embedding inference. A Docker Desktop disk I/O failure blocked the later Compose percentile run. [Raw samples](docs/evidence/benchmark.json) · [Verification details](docs/evidence/verification.md)

## Evidence and limitations

- [Full pytest run](docs/evidence/pytest.txt), [unit-only run](docs/evidence/unit-tests.txt), [smoke and Phoenix receipts](docs/evidence/smoke.json), and [live local provider](docs/evidence/live-local-provider.json).
- [Cockpit](docs/evidence/cockpit.png), [Phoenix trace](docs/evidence/phoenix-trace.png), and [browser checks](docs/evidence/browser-qa.json).
- [AI audit](ai_prompt_log.md), [cloud runbook](docs/deployment.md), [six-minute demo script](docs/demo_script.md), and [submission form](SUBMISSION.md).

The strict allowlist favors safety over recall. The measured paraphrase meets 0.95. Broader paraphrase coverage needs a representative evaluation set. The deployment uses a single Redis and Phoenix instance, serialized model inference per process, independent concurrent misses, and simulated cluster and incident data. Put remote app access behind authentication and keep Phoenix behind an SSH tunnel.
