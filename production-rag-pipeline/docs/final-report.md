# Final verification report

**PARTIALLY READY.** The real retrieval models, LLM generation, deterministic tests, Docker health, and container UI passed. Live DuckDuckGo result retrieval remains unverified because the provider returned a challenge.

- Repository branch: [larsien/two-stage-RAG-pipeline](https://github.com/larsien/AD331/tree/larsien/two-stage-RAG-pipeline).
- Audit trail: baseline `dd425ac`, initial corrections `aa1abaf`, final runtime corrections `d6b248b`. See the [technical audit](ai-audit.md).
- Models: `sentence-transformers/all-MiniLM-L6-v2`, `cross-encoder/ms-marco-MiniLM-L-6-v2`, and local Ollama `qwen2.5:7b`.
- Calibration: at **0.55**, clear cases **20/20**, conversational cases **5/5**, false internal acceptance **0/10**, unnecessary web fallback **0/10**. The six measured thresholds tied. [JSON](../artifacts/calibration.json) · [CSV](../artifacts/calibration.csv)
- Tests: **28 passed, 3 opt-in skips** by default. The opt-in suite had **2 passed, 1 failed**. The real cross-encoder and LLM endpoint passed. DDGS returned no usable results. [Default tests](../artifacts/validation/pytest.log) · [Live tests](../artifacts/validation/pytest-live.log)
- Generation: the LIVE Kubernetes question scored **0.9992** and returned the fictional corpus figures with two validated citations. [Generation log](../artifacts/validation/live-generation.log)
- DuckDuckGo: three bounded search attempts ended with `web_unavailable: DDGSException`. The endpoint returned **HTTP 202** with a challenge and zero result links. The follow-up test sent a sourdough query through the full LIVE pipeline and confirmed the web route displayed an insufficient-evidence answer with zero results and zero citations. [Smoke log](../artifacts/validation/smoke-live.log) · [LIVE recheck](../artifacts/validation/live-web-recheck.log)
- UI: [Docker verification URL](http://127.0.0.1:8501/). The health endpoint returned `ok`. The browser exercised internal retrieval, rankings, citation display, conversation reset, and the MOCK web route. [Docker browser evidence](../artifacts/validation/docker-runtime-recheck.log)
- Docker: the first attempt encountered a Docker Desktop storage I/O error and the cached image later had a zero-byte dependency file. A clean rebuild restored the Linux ARM64 image with `torch==2.15.0+cpu`. Compose reported `healthy` before and after restart. Both MOCK smokes passed, and the restarted container reused all 47 chunks. A separate LIVE container used cached MiniLM model files and host Ollama to return the expected answer with two validated chunk citations. [Initial failure](../artifacts/validation/docker-build-health.log) · [Successful recheck](../artifacts/validation/docker-runtime-recheck.log)
- Scope: all nine rows in the [rubric matrix](../README.md#assignment-rubric) have implementation and evidence. Successful live web retrieval remains pending. The 25 labels measure routing on the supplied synthetic set.

## LMS submission text

> I implemented a two-stage RAG pipeline with persistent ChromaDB retrieval, MiniLM cross-encoder reranking, confidence-based routing, grounded citation validation, and a Streamlit dashboard. The assignment is in the `production-rag-pipeline/` directory on the `larsien/two-stage-RAG-pipeline` branch of https://github.com/larsien/AD331.
>
> Real-model calibration at 0.55 matched 20/20 clear queries and 5/5 conversational queries. All 28 offline tests passed. The Docker service passed its health and browser checks and reused its vector index after restart. LIVE retrieval and Ollama generation also passed inside the container. DuckDuckGo returned a challenge, and the application reported insufficient evidence with no web results or citations. The README, audit, and raw evidence are in the same branch.
