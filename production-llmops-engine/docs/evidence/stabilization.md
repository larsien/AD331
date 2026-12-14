# Stabilization verification

## Docker Desktop and model runtime

Docker Desktop 29.5.3 briefly returned after a normal start. The VM log recorded ext4 journal recovery and a read-write mount. Engine inspection reported Linux aarch64, 12 logical CPUs and 8,321,232,896 bytes of memory. Image inspection reported linux/arm64 and runtime UID/GID 10001. Prior healthy Compose services returned during recovery, including the Redis and Phoenix health checks. The cached API rebuild then failed on an `ImportError` in its installed Uvicorn package. The clean build stopped on an I/O error writing the containerd Bolt metadata database. After additional lost writes the VM journal aborted again. Host storage was critically low at the time, with a probe showing 171 MiB free. That is consistent with storage pressure. The logs do not establish the underlying physical disk condition.

The diagnostic steps were storage and process inspection, a normal Docker Desktop start, an API rebuild attempt, and reads of local logs. Existing Docker volumes were preserved. The API image remained native ARM64 with no explicit Compose CPU quota or amd64 override. The code sets PyTorch intra-op threads before loading MiniLM and performs a real warm-up inference before readiness. The Docker-based per-process CPU and thread probes could not complete after the storage failure. [Docker diagnostics](docker-stabilization.txt) · [Docker Desktop diagnostic documentation](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/)

## Performance and model evaluation

All timings below are stabilization measurements from native ARM64 Uvicorn and Redis Stack 7.4.0-v8. Each query had 10 warm-ups and 50 measured HTTP requests for each thread configuration. Each process checked the real Redis-backed readiness endpoint after warming MiniLM.

| Intra-op threads | Exact HTTP p95 | Paraphrase HTTP p95 |
| --- | ---: | ---: |
| 1 | 6.38 ms | 6.63 ms |
| 2 | 6.71 ms | 6.50 ms |
| 4 | 7.99 ms | 7.20 ms |

The two-thread default remains in place. The comparison had mixed results between one and two threads and provides no Docker-specific tuning evidence. Compose now reads the existing `EMBEDDING_THREADS` setting from the project environment so the same comparison can be repeated without an image rebuild when the daemon is healthy. The original Compose smoke measured individual cache-hit server timings of 49.69 ms (exact) and 48.37 ms (paraphrase). The 52.29 ms paraphrase in the Compose cockpit spent 51.14 ms in embedding and 0.60 ms in Redis. Those are individual traces. A Docker percentile distribution is unavailable.

[Native default run, all percentiles and samples](stabilization-benchmark-native.json) · [One-thread run](stabilization-benchmark-native-1-threads.json) · [Four-thread run](stabilization-benchmark-native-4-threads.json) · [Earlier Compose smoke](smoke.json)

## Tests and billing

The current suite recorded 34 passed and one skipped Compose endpoint check. The earlier 31-pass run with the Compose endpoint check remains preserved. Ollama reported an installed quantized GGUF model and showed it in the local runner. Actual usage was 288 tokens on the tested generation and 288 tokens saved on the exact hit. The API reports $0 in external charges and leaves infrastructure cost unmeasured. The provider estimation regressions also ensure external rates stay estimates and a remote endpoint cannot select the local billing mode.

[Current suite](stabilization-pytest.txt) · [Earlier full suite](pytest.txt) · [Ollama runner](stabilization-ollama-runtime.json) · [Live billing test](stabilization-live-provider.json)


## Live smoke and trace ingestion

Native Uvicorn, Redis Stack 7.4.0-v8, local Ollama and Phoenix 13.15.0 exercised the strict six-request smoke sequence. The exact score was `1.0000001192092896` due to the Redis FLOAT32 result, the paraphrase score was `0.951640188694`, and the unrelated miss returned `0.081709563732`. Force refresh invoked generation, and the dynamic query bypassed the cache and ran the clock tool. Phoenix project `UHJvamVjdDoy` received the six request traces. The model, cache policy and `0.95` threshold remain unchanged. [Complete smoke responses and Phoenix receipts](stabilization-live-smoke.json) · [Browser capture of the live paraphrase trace](stabilization-phoenix-trace.png)
