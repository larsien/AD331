# Final verification report

**PARTIALLY READY.** The real retrieval models, local LLM generation, deterministic tests, and local UI passed. Live DuckDuckGo returned a challenge. Docker Desktop failed to start the built image.

- Repository branch: [larsien/two-stage-RAG-pipeline](https://github.com/larsien/AD331/tree/larsien/two-stage-RAG-pipeline).
- Audit trail: baseline `dd425ac`, initial corrections `aa1abaf`, final runtime corrections `d6b248b`. See the [technical audit](ai-audit.md).
- Models: `sentence-transformers/all-MiniLM-L6-v2`, `cross-encoder/ms-marco-MiniLM-L-6-v2`, and local Ollama `qwen2.5:7b`.
- Calibration: at **0.55**, clear cases **20/20**, conversational cases **5/5**, false internal acceptance **0/10**, unnecessary web fallback **0/10**. The six measured thresholds tied. [JSON](../artifacts/calibration.json) · [CSV](../artifacts/calibration.csv)
- Tests: **28 passed, 3 opt-in skips** by default. The opt-in suite had **2 passed, 1 failed**. The real cross-encoder and LLM endpoint passed. DDGS returned no usable results. [Default tests](../artifacts/validation/pytest.log) · [Live tests](../artifacts/validation/pytest-live.log)
- Generation: the LIVE Kubernetes question scored **0.9992** and returned the fictional corpus figures with two validated citations. [Generation log](../artifacts/validation/live-generation.log)
- DuckDuckGo: three bounded search attempts ended with `web_unavailable: DDGSException`. A separate endpoint diagnostic observed **HTTP 202**, a challenge, and zero result links. [Smoke log](../artifacts/validation/smoke-live.log) · [Endpoint diagnostic](../artifacts/validation/live-endpoints.log)
- UI: [local verification URL](http://127.0.0.1:18501/). The health endpoint returned `ok`. The browser exercised internal retrieval, rankings, citation display, conversation reset, and the MOCK web route. [Browser log](../artifacts/validation/ui.log)
- Docker: the Linux ARM64 image built and exported with `torch==2.15.0+cpu`. Container creation failed with an I/O error in Docker Desktop's overlay metadata store. The host reported about 111 MiB free after the failed creation and the retry could not read the image manifest. Container health and inference remain unverified. [Build and startup log](../artifacts/validation/docker-build-health.log)
- Scope: all nine rows in the [rubric matrix](../README.md#assignment-rubric) have implementation and evidence. Successful live web retrieval and container runtime are pending. The 25 labels measure routing on the supplied synthetic set.

## LMS submission text

> I implemented a two-stage RAG pipeline with persistent ChromaDB retrieval, MiniLM cross-encoder reranking, confidence-based routing, grounded citation validation, and a Streamlit dashboard. The assignment is in the `production-rag-pipeline/` directory on the `larsien/two-stage-RAG-pipeline` branch of https://github.com/larsien/AD331.
>
> Real-model calibration at 0.55 matched 20/20 clear queries and 5/5 conversational queries. All 28 offline tests passed. Real retrieval and local Ollama generation produced a grounded answer with validated citations. Local Streamlit passed its health and browser checks. Live DuckDuckGo returned a challenge, and Docker Desktop reported a storage I/O error when starting the built image. The README, audit, and raw evidence are in the same branch.
