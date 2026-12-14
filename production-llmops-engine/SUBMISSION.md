### Week 10 Hands-On Assignment Submission

* Student Name: Pending confirmation
* GitHub Repository URL: [AD331 Week 10 repository](https://github.com/larsien/AD331/tree/larsien/LLMOps/production-llmops-engine)
* Live Deployment URL: Not completed. No cloud deployment URL.
* Observability Dashboard URL or Screenshot: [Stabilization Phoenix trace screenshot](docs/evidence/stabilization-phoenix-trace.png) · [Earlier Compose trace screenshot](docs/evidence/phoenix-trace.png)
* YouTube Video Link: Not completed. No video URL.
* Observability Platform Used: OpenTelemetry + Arize Phoenix
* Semantic Cache Vector Engine: Redis RediSearch / HNSW
* Cloud Infrastructure Provider: No cloud deployment. AWS EC2 runbook included.
* Empirical Cache Threshold: Cosine Similarity >= 0.95

See the [deployment runbook](docs/deployment.md), [six-minute demo script](docs/demo_script.md), and [verification artifacts](docs/evidence/).


### Stabilization evidence

- Tests passed for **34** cases with **1** Compose endpoint check skipped during the Docker storage outage. The [earlier full suite](docs/evidence/pytest.txt) records **31 passed** with Compose available. [Stabilization suite](docs/evidence/stabilization-pytest.txt)
- The native live stabilization smoke exercised miss, exact and paraphrase hits, unrelated miss, force refresh and tool bypass. Actual scores were **1.00000012** exact (FLOAT32 rounding), **0.95164019** paraphrase and **0.08170956** unrelated. Phoenix received all six trace IDs. [Native live smoke](docs/evidence/stabilization-live-smoke.json)
- The earlier local Compose smoke measured **0.99999988** exact, **0.95164007** paraphrase and **0.08170950** unrelated, and Phoenix ingested all six request traces. [Compose smoke evidence](docs/evidence/smoke.json)
- Native HTTP p50/p95/p99 was **5.97/6.71/7.17 ms** exact and **5.93/6.50/6.97 ms** paraphrase. The earlier local Docker Compose smoke measured individual server processing times of **49.69 ms** exact and **48.37 ms** paraphrase. The Docker percentile run remains blocked. [Native samples](docs/evidence/stabilization-benchmark-native.json) · [Docker diagnostics](docs/evidence/docker-stabilization.txt)
- Verified local Ollama used **288** provider-reported tokens on generation. A subsequent hit saved **288** tokens. External API charge was **$0** and infrastructure cost was unmeasured. [Live provider evidence](docs/evidence/stabilization-live-provider.json)
