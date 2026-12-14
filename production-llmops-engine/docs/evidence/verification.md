# Local acceptance evidence

## Test and environment matrix

| Area | Observed result |
| --- | --- |
| Locked dependencies and Compose configuration | `uv sync --locked` and `docker compose config --quiet` succeeded. |
| Compose runtime | A built image ran with Redis Stack 7.4.0-v8, RediSearch 2.10.20, and Phoenix 13.15.0. All three services were healthy during the smoke run. The API ran as `uid=10001(app) gid=10001(app)`, and Redis host port bindings were `{}`. |
| Unit tests | 18 passed with mock transport or deterministic/in-memory test controls. |
| Integration tests | 13 passed with real Redis Stack, real MiniLM, running Compose, or the real local OpenAI-compatible backend. Full suite 31 passed, zero skipped. |
| Cache and policy | Initial miss, exact hit (0.99999988), paraphrase hit (0.95164007), unrelated miss (0.08170950), force-refresh bypass with generation, and dynamic bypass with tool execution. |
| Phoenix and browser | The installed Phoenix project `UHJvamVjdDoy` received all six smoke trace IDs. The browser opened the direct trace, checked live metric increments, and verified no horizontal overflow at 390 px. |
| Live provider | Local Ollama `qwen2.5:7b` returned actual usage through the OpenAI-compatible client. No provider price was configured. The hit reused the response without calling Ollama. |
| Cloud | The configured AWS region returned no AD331/LLMOps-tagged VM. The configured GCP project's Compute Engine API was disabled. No resources were created. |

## Performance

The benchmark used native macOS arm64 Uvicorn and the Redis Stack 7.4.0-v8 macOS binary after Docker Desktop stopped responding. The model and API code were the same as the application under test. Ten warm-ups per query preceded 50 measured HTTP requests for each query. The cold process launch to readiness poll was **8.21 s**. The client measured **zero generation invocations during warm hits** and one invocation to seed the cache.

| Operation | Exact p50 | Exact p95 | Exact p99 | Paraphrase p50 | Paraphrase p95 | Paraphrase p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HTTP end-to-end | 5.55 ms | 6.83 ms | 7.37 ms | 5.65 ms | 6.98 ms | 7.10 ms |
| Embedding | 3.79 ms | 4.65 ms | 5.13 ms | 3.93 ms | 4.76 ms | 5.13 ms |
| Redis vector search | 0.25 ms | 0.32 ms | 0.63 ms | 0.26 ms | 0.32 ms | 0.39 ms |

The native run met both latency targets. In the earlier Compose smoke run, server-side exact and paraphrase hit processing took **49.69 ms** and **48.37 ms**. In the cockpit screenshot one paraphrase hit spent **51.14 ms** of **52.29 ms** in embedding inference and **0.60 ms** in Redis search. These are individual observations. The Compose p95 remains unverified.

A later image build completed, but Docker Desktop hit a snapshotter disk I/O error when recreating the API container. Its socket was unavailable on retry, so the last cache expiration-race fix was verified with the Python/Redis integration suite. The full Compose rebuild, restart through readiness, and Compose percentile measurement remain pending. See the [actual rebuild and benchmark errors](compose-restart-error.txt). No Docker volumes were removed.

## Reproduce the native benchmark

Download the pinned Sonoma arm64 release from the [official Redis Stack release](https://github.com/redis-stack/redis-stack/releases/tag/v7.4.0-v8) and unzip to a temporary directory. With the model cached, run these commands in separate shells, replacing `REDIS_STACK_DIR` with the unpacked directory:

```sh
REDIS_STACK_DIR/bin/redis-server --bind 127.0.0.1 --port 16379 --save "" --appendonly no \
  --loadmodule REDIS_STACK_DIR/lib/redisearch.so
```

```sh
HF_HUB_OFFLINE=1 REDIS_URL=redis://127.0.0.1:16379/0 CACHE_NAMESPACE=host-bench \
  uv run uvicorn src.main:app --host 127.0.0.1 --port 18080 --no-access-log
```

```sh
curl -fsS http://127.0.0.1:18080/ready
API_URL=http://127.0.0.1:18080 uv run python scripts/benchmark_cache.py --no-restart \
  --output docs/evidence/benchmark-local-rerun.json
```

Start a fresh API process and poll `/ready` every 50 ms to reproduce the recorded host cold-start method. [Raw benchmark evidence](benchmark.json) · [Full smoke evidence](smoke.json) · [Live provider usage](live-local-provider.json)
