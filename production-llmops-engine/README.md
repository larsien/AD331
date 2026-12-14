# Production LLMOps Engine

An AD331 Week 10 operations assistant with a real semantic cache and request trace inspection. FastAPI serves the API and cockpit. Redis Stack stores public operations responses and counters. Sentence Transformers embeds requests locally. The generator is either a labeled deterministic mock or an asynchronous OpenAI-compatible client.

```mermaid
flowchart LR
    C[Client User] --> LB[Cloud Load Balancer or TLS reverse proxy]
    LB --> A[FastAPI Application Container]
    A --> P[Cache policy]
    P --> S["Semantic Cache Check (Redis Vector Search / HNSW)"]
    S --> H{Hit or Miss}
    H -- Hit --> R[Immediate Response]
    H -- Miss --> L[LLM Gateway]
    P -- Bypass or refresh --> L
    L --> T[Tool Dispatch when required]
    T --> G[Generation]
    G --> U[Cache Update if eligible]
    U --> F[Generated Response]
    A -. OTLP .-> E[Asynchronous Telemetry Exporter]
    E -. OTLP batches .-> O[Arize Phoenix Observability Platform]
```

Arize Phoenix is the accepted observability platform for this submission. The cloud ingress node shows the deployment architecture described in the runbook. Validation ran locally.

## Request lifecycle and cache

1. Validate input and open the root span. A process-keyed HMAC correlates requests by session without exporting the raw identifier. Session IDs grant no authorization.
2. A full-match public catalog classifies requests. Eligible queries run local embedding inference on a worker thread and search the five nearest Redis candidates.
3. A hit requires a matching critical entity key and sufficient cosine similarity. Misses and bypasses can invoke the generator. Tool requests dispatch before generation so it can use the tool result. The clock is real. Cluster and incident fixtures are labeled mock.
4. Eligible generations update Redis atomically with a TTL. The UI renders measured spans and a Phoenix link. OpenTelemetry batches export separately from the request and flushes on shutdown.

The pinned all-MiniLM-L6-v2 model reports **384 dimensions**. Embeddings are normalized, little-endian FLOAT32. RediSearch HNSW uses COSINE with `M=16` (maximum graph connections per node) and `EF_CONSTRUCTION=200` (candidate list size during graph construction) by default. The model is warmed before the app accepts requests. Index names incorporate the dimensionality and HNSW settings.

```text
similarity = 1.0 − cosine_distance
similarity >= 0.95 ⇔ cosine_distance <= 0.05
hit = similarity >= 0.95 AND critical_key_matches AND partition_matches
```

Partitions include provider endpoint and mode, embedding model and revision, LLM model, prompt version, knowledge version and authorization scope. API cache writes are restricted to the public operations catalog. Private, real-time, tool-dependent, conversation-dependent, database-dependent and unrecognized requests bypass reads and writes. Extra entity identifiers, access levels and negation fail the allowlist. Force refresh skips lookup and can update an independently eligible query. Rejected results retain the nearest score when available. Entries contain query, response, versions, scope, token/cost/latency metadata and creation/expiry timestamps. Default TTL is 86,400 seconds.

## Telemetry and attribution

The `agent.request` span parents policy, cache lookup, generation, tool and cache store spans for executed operations. Lookup parents embedding and Redis search. A refresh can embed under cache store. Phoenix links use the collector's project ID and the actual OTLP trace ID. Telemetry exports safe attributes, sanitized tool summaries, and error class names. Raw prompts, responses, headers, credentials and exception bodies stay out of spans.

For verified on-device Ollama, set `LLM_BILLING_MODE=local_ollama` with a local endpoint and a locally installed model. This reports `cost_usd=0.0` in external API charges and `infrastructure_cost_usd=null` because power and hardware usage are unmeasured. Ollama can serve cloud models through a local endpoint, so confirm the model runs on the device before selecting this setting. The stabilization run verified the locally installed `qwen2.5:7b` model. [Ollama endpoint documentation](https://docs.ollama.com/api/openai-compatibility) · [Live provider evidence](docs/evidence/stabilization-live-provider.json)

External API estimates use `(input_tokens × input_price + output_tokens × output_price) / 1,000,000` USD, with provider-reported tokens and both configured prices. `cost_basis=configured_pricing_estimate` identifies these estimates. Unknown usage or pricing yields an unknown charge estimate. A hit has zero additional generation API charge. Token savings are separate from charges and infrastructure cost. Estimated API savings use historical generation metadata. Estimated latency savings use the nonnegative difference between original generation time and current server processing time.

Redis transactions count requests while Redis is reachable. Hit rate is hits divided by hits plus misses. Bypasses and failures are excluded. Totals report known samples and their counts. API latency covers server chat processing through cache or generation. The client benchmark separately measures the HTTP request including transport, metrics recording and serialization.

## Containerization and deployment architecture

- **Build stage.** The pinned uv image supplies the package manager. The pinned Python slim build stage installs runtime dependencies from `uv.lock` and preloads the MiniLM snapshot at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
- **Runtime stage.** The pinned Python slim image receives the virtual environment, model files and application source. Uvicorn runs as UID/GID 10001 with offline model loading. Compose uses a read-only root filesystem, a writable temporary mount, dropped capabilities and a 45-second shutdown grace period.
- **Compose startup.** The API waits for both Redis and Phoenix to report healthy. Redis checks connectivity and RediSearch. Phoenix checks `/healthz`. The API's `/ready` health check covers Redis and the cache index after model warm-up.
- **Networking and storage.** Redis uses the internal data network without a published port. The API and Phoenix share that network and join an egress network. Both web ports bind to loopback on the host. Redis AOF and Phoenix SQLite persist in separate named volumes.

[Dockerfile](Dockerfile) · [Compose configuration](docker-compose.yml)

## Local execution

From the repository root, set up the environment file if one does not already exist. The defaults run the mock provider without a key.

```sh
cd production-llmops-engine
umask 077
test -f .env || cp .env.example .env
chmod 600 .env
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

## Environment and secrets

For live generation, edit `.env` and set `PROVIDER_MODE=live`, the model and endpoint, and a provider key. Use `LLM_BILLING_MODE=local_ollama` only for verified local Ollama. Leave provider pricing unset when unknown. Keep keys in the local `.env` file or the deployment environment. The repository ignores `.env`, the Docker build context excludes it, and live keys are runtime inputs.

[Environment template](.env.example)

### Environment reference

| Variable | Behavior |
| --- | --- |
| `PROVIDER_MODE` | `mock` by default or `live`. |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `LLM_MODEL` | Live credentials, endpoint (default `https://api.openai.com/v1`), model (default `gpt-4.1-mini`). |
| `LLM_BILLING_MODE` | `external_api` by default. Use `local_ollama` only for verified on-device inference. |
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

Set `TEST_LIVE_BASE_URL`, `TEST_LIVE_MODEL` and `TEST_LIVE_API_KEY` to exercise a real provider. Set `TEST_LIVE_BILLING_MODE=local_ollama` for a verified on-device model. The stabilization suite recorded 34 passed and one Compose endpoint test skipped because of Docker storage errors. The earlier full suite recorded 31 passed with Compose available. Missing integration configuration causes explicit skips. Mandatory semantic tests use real Redis and real MiniLM. Accounting unit tests use mock transport, and trace assertions use an in-memory exporter.

## Cloud execution

On an authorized Ubuntu VM with Docker Engine and the Compose plugin installed, clone the branch and start the services. Configure the DNS name, authenticated TLS proxy and firewall using the runbook before allowing remote access.

```sh
git clone --branch larsien/LLMOps https://github.com/larsien/AD331.git
cd AD331/production-llmops-engine
umask 077
test -f .env || cp .env.example .env
chmod 600 .env
${EDITOR:-nano} .env
sudo docker compose config --quiet
sudo docker compose up --build -d --wait
sudo docker compose ps
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/ready
```

The local `pytest -v` commands above also apply on the VM once uv and the test dependencies are installed. Keep Phoenix loopback-only and use an SSH tunnel for access. Cloud deployment remains pending. [VM prerequisites, TLS, access control and rollback](docs/deployment.md)

## AI audit summary

The AI-generated baseline implemented the cache, telemetry and metrics paths. Review and testing found three operational flaws:

| Finding | Correction and verification |
| --- | --- |
| Raw exception text could enter exported spans. | Disable automatic exception capture and export the error class with ERROR status. A regression test covers sanitized errors and async trace propagation. |
| Cache misses were written under the wrong counter name, inflating the hit rate. | Use an explicit counter map. A hit and a miss now produce a 50% lookup hit rate in the regression test. |
| Redis could return null fields for a result that expired during lookup, failing the request. | Skip expired candidates and continue evaluating the remaining results. A deterministic regression replays the null result, and a real Redis test verifies TTL behavior. |

[Prompt, before-and-after code, and audit evidence](ai_prompt_log.md)

## Benchmark results

The stabilization run used native macOS arm64 Uvicorn and Redis Stack 7.4.0-v8, with 10 warm-ups and 50 measured HTTP hits per query. It recorded zero generator calls on hits. Cold process launch to readiness took **4.21 s**. End-to-end measurements include HTTP and server overhead.

| Stabilization measurement | Exact p50 / p95 / p99 | Paraphrase p50 / p95 / p99 |
| --- | --- | --- |
| HTTP end-to-end | 5.97 / 6.71 / 7.17 ms | 5.93 / 6.50 / 6.97 ms |
| Embedding | 4.11 / 4.68 / 5.06 ms | 4.07 / 4.67 / 4.92 ms |
| Redis vector search | 0.25 / 0.30 / 0.32 ms | 0.25 / 0.29 / 0.30 ms |

The earlier Docker Compose smoke run measured individual **server processing** times of **49.69 ms** for an exact hit and **48.37 ms** for a paraphrase hit. The earlier cockpit screenshot recorded a 52.29 ms hit with 51.14 ms spent in embedding and 0.60 ms in Redis. Docker Desktop recovered its VM disk journal during stabilization, then reported further storage I/O errors while rebuilding the API. A Compose percentile distribution remains unmeasured. The API image and host are both ARM64. PyTorch uses two intra-op threads by default, and readiness follows model warm-up. A native comparison of one, two and four threads did not show a consistent benefit over the two-thread default. [Native samples](docs/evidence/stabilization-benchmark-native.json) · [Docker diagnostics](docs/evidence/docker-stabilization.txt) · [Earlier benchmark](docs/evidence/benchmark.json)

The earlier Compose smoke test measured exact **0.99999988**, paraphrase **0.95164007**, and an unrelated miss at **0.08170950**. Phoenix received all six traces for that sequence. The stabilization smoke used native FastAPI, Redis, Phoenix 13.15.0 and live Ollama. It measured an exact score of **1.00000012** (Redis FLOAT32 rounding), **0.95164019** for the paraphrase and **0.08170956** for the unrelated miss. Phoenix ingested all six new trace IDs. [Compose smoke](docs/evidence/smoke.json) · [Live stabilization smoke](docs/evidence/stabilization-live-smoke.json)

## Evidence and limitations

- [Stabilization pytest run](docs/evidence/stabilization-pytest.txt), [earlier full pytest run](docs/evidence/pytest.txt), [unit-only run](docs/evidence/unit-tests.txt), [smoke and Phoenix receipts](docs/evidence/smoke.json), and [live local provider](docs/evidence/live-local-provider.json).
- [Cockpit](docs/evidence/cockpit.png), [Stabilization Phoenix trace](docs/evidence/stabilization-phoenix-trace.png), [earlier Compose trace](docs/evidence/phoenix-trace.png), and [browser checks](docs/evidence/browser-qa.json).
- [AI audit](ai_prompt_log.md), [cloud runbook](docs/deployment.md), [six-minute demo script](docs/demo_script.md), and [submission form](SUBMISSION.md).

The strict allowlist favors safety over recall. The measured paraphrase meets 0.95. Broader paraphrase coverage needs a representative evaluation set. The deployment uses a single Redis and Phoenix instance, serialized model inference per process, independent concurrent misses, and simulated cluster and incident data. Put remote app access behind authentication and keep Phoenix behind an SSH tunnel.
