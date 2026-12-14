# Production RAG Pipeline

This project answers questions about eight synthetic Northwind Cloud Platform documents. It retrieves 20 chunks from persistent ChromaDB, reranks them to five, and uses the highest normalized relevance score to decide whether to answer from the internal corpus or search an external source. The Streamlit dashboard exposes both retrieval stages, the routing decision, the evidence, and per-stage latency.

```mermaid
flowchart TD
    Q[Query and conversation history] --> R[Contextual query rewrite]
    R --> D[MiniLM dense retrieval in ChromaDB · K1 = 20]
    D --> C[MiniLM cross-encoder reranking · K2 = 5]
    C --> G{Max sigmoid score ≥ threshold?}
    G -->|Yes| I[Internal document chunks]
    G -->|No| W[Live web search snippets]
    I --> A[Grounded answer generation]
    W --> A
    A --> V[Citation validation or abstention]
    V --> UI[Streamlit dashboard]
```

## Local setup

From the repository root, run:

```sh
cd production-rag-pipeline
uv sync --locked
cp -n .env.example .env
uv run --locked python -m streamlit run src/app.py
```

Open [the local UI](http://localhost:8501). The default is **MOCK**, which uses deterministic hashed embeddings, a lexical reranker, extractive answers, and labeled web fixtures. It requires no model downloads or provider credentials after dependencies are installed.

**LIVE** uses `sentence-transformers/all-MiniLM-L6-v2`, `cross-encoder/ms-marco-MiniLM-L-6-v2`, an external search provider, and a configurable OpenAI-compatible chat endpoint. The tested endpoint was local Ollama with `qwen2.5:7b`. If you use Ollama, start the service and install the model with `ollama pull qwen2.5:7b`. Select LIVE in the sidebar or set `EXECUTION_MODE=LIVE` before startup. The first LIVE run needs Hugging Face access unless both models are cached.

`WEB_SEARCH_PROVIDER=wikipedia` is the default locally and in Compose. It searches English Wikipedia via the public MediaWiki REST API and needs no API key. Set `WEB_SEARCH_PROVIDER=duckduckgo` to select the existing DDGS backend. Search scope follows the provider, so the Wikipedia option retrieves encyclopedia articles. [MediaWiki Search pages API](https://www.mediawiki.org/wiki/API:REST_API/Reference/en#Search_pages)

Set `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY` in your local environment or `.env`. `CONFIDENCE_THRESHOLD` defaults to 0.55. Retrieval sizes, document and cache paths, web limits, and timeouts are listed in [the environment template](.env.example).

## Docker Compose

```sh
docker compose up --build --wait
curl --fail http://localhost:8501/_stcore/health
docker compose exec rag .venv/bin/python scripts/smoke_test.py
docker compose down
```

Compose exposes Streamlit on port 8501 and uses named volumes for ChromaDB and the Hugging Face cache. Linux resolves CPU PyTorch from the explicit PyTorch CPU index. For LIVE generation in Docker Desktop, set `LLM_BASE_URL=http://host.docker.internal:11434/v1` for a host Ollama endpoint, including when using a copied `.env`. On other hosts, set `LLM_BASE_URL` to an endpoint reachable from the container. Keep real API keys in your local environment or ignored `.env`. The build context includes the lockfile, application, scripts, and synthetic corpus.

## Routing calibration

Reranking preserves each raw logit and applies sigmoid once. The maximum normalized relevance score has a routing role. It does not estimate the probability that a generated answer is correct.

The LIVE run used both cached MiniLM models on 47 chunks and 25 labeled queries. The 20 clear queries include 10 in-domain and 10 out-of-domain examples. The five conversational queries use history and are counted separately. Calibration uses the deterministic rewrite path to isolate retrieval and routing from LLM variability.

| Thresholds | Clear accuracy | False internal acceptance | Unnecessary web fallback | Conversational | TP / FP / FN / TN |
| --- | ---: | ---: | ---: | ---: | --- |
| 0.40, 0.50, 0.55, 0.60, 0.70, 0.80 | 20/20 | 0/10 | 0/10 | 5/5 | 10 / 0 / 0 / 10 |

All six thresholds tied on these cases, so the configured default remains **0.55**. The dataset is small and synthetic. A larger held-out set with near-domain negatives would be needed to distinguish thresholds and estimate generalization. The earlier in-progress result was superseded after isolating MOCK and LIVE Chroma indexes and rerunning with a fresh LIVE index. [Evaluation set](data/eval_queries.jsonl) · [Calibration JSON](artifacts/calibration.json) · [Calibration CSV](artifacts/calibration.csv) · [Run log](artifacts/validation/calibration.log)

```sh
uv run --locked python scripts/calibrate_threshold.py --model-mode live
```

## Demonstrations and checks

- **Internal retrieval.** In LIVE, “What are the minimum CPU and memory requirements for Kubernetes worker nodes?” routed to `INTERNAL_RAG` at 0.9992. Ollama returned 4 vCPU and 16 GiB RAM with two validated corpus citations. The figures describe the fictional corpus. [LIVE generation](artifacts/validation/live-generation.log)
- **Conversation.** In MOCK, “What are its system requirements?” after “Kubernetes Worker Nodes” rewrote to “What are the system requirements for Kubernetes Worker Nodes?” and routed internally. [Smoke evidence](artifacts/validation/smoke-live.log)
- **Web fallback.** A LIVE question asking for the highest mountain above sea level routed to `WEB_FALLBACK`. Wikipedia returned three URLs and Ollama identified Mount Everest with an inline citation mapped to the retrieved article. The Docker-hosted Streamlit dashboard displayed the results and citation links. [LIVE execution](artifacts/validation/wikipedia-live.log) · [Docker and browser evidence](artifacts/validation/wikipedia-docker-ui.log)
- **Tests.** `pytest -v` produced 29 passes and four opt-in skips. The opt-in suite passed all four checks, including real retrieval, live Wikipedia search, Ollama availability, and the complete cited web answer. [Default pytest](artifacts/validation/wikipedia-pytest.log) · [Live pytest](artifacts/validation/wikipedia-pytest-live.log)

```sh
uv run --locked pytest -v
RUN_LIVE=1 uv run --locked pytest -v tests/test_live_integration.py
uv run --locked python scripts/smoke_test.py
uv run --locked python scripts/smoke_test.py --live
```

## Audit and safety

The baseline is `dd425acdbe22be582bcdcbfb3aacb5260a2db7a4`. The subsequent review fixed double sigmoid normalization with the installed CrossEncoder API, provider wiring on the first LIVE rewrite, and model reloads on threshold changes. The final verification also caught cross-mode Chroma index reuse and DDGS silently selecting multiple backends. Chroma indexes now have separate paths per mode and LIVE embedding model. Existing indexes at the old path can stay on disk. The new paths populate on first use. [Original prompt and snapshot](ai_prompt_log.md) · [Seven-area audit and follow-up](docs/ai-audit.md)

The generator sends retrieved text as untrusted evidence and has no tool execution interface. Citation checks require known identifiers and map them to actual chunk IDs or validated HTTP(S) URLs. Invalid output gets one correction attempt and then abstains. These checks enforce citation integrity. They do not establish entailment or eliminate prompt injection. Web snippets are length-limited, URL-filtered and deduplicated. Provider failures become explicit response states.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| LIVE model load fails | Verify Hugging Face access or populate the model cache first. |
| Ollama unavailable or model missing | Check the configured endpoint's `/models` response and confirm `LLM_MODEL` is listed. Use the host address from Docker. |
| `web_unavailable` | Check network access to the configured provider and rerun the live smoke test. DuckDuckGo previously returned HTTP 202 with a challenge. |
| First run rebuilds 47 chunks | The selected mode or embedding model has a new index. Later startups reuse it while the corpus fingerprint and chunk IDs match. |
| Port 8501 is in use | Set a different Streamlit port for local runs or adjust the published Compose port. |

## Assignment rubric

| Requirement | Evidence | Status |
| --- | --- | --- |
| Query rewrite, dense K1=20, cross-encoder K2=5, confidence gate | [Pipeline](src/pipeline.py), [live generation](artifacts/validation/live-generation.log) | Verified |
| Eight synthetic documents and persistent, repeatable indexing | [Corpus](data/documents), [persistence regression tests](tests/test_pipeline_qa.py) | Verified |
| 25 labeled queries, real-model threshold comparison and confusion matrix | [JSON](artifacts/calibration.json), [CSV](artifacts/calibration.csv) | Verified |
| Adaptive web search, URL filtering, failure handling | [Adapter](src/web_fallback.py), [live execution](artifacts/validation/wikipedia-live.log) | Verified with Wikipedia |
| Grounded answer and bounded citation validation | [Generator](src/generator.py), [tests](tests/test_pipeline_qa.py), [live generation](artifacts/validation/live-generation.log) | Verified |
| Streamlit controls, routes, rankings, sources and timing | [Dashboard](src/app.py), [browser evidence](artifacts/validation/ui.log) | Verified in MOCK |
| Automated tests and distinct live checks | [Default pytest](artifacts/validation/pytest.log), [live pytest](artifacts/validation/pytest-live.log) | Default suite passed. Live search failed |
| Baseline snapshot, technical audit and separate corrections | [Prompt log](ai_prompt_log.md), [audit](docs/ai-audit.md) | Verified |
| Docker Compose, CPU runtime, health and persistent volumes | [Compose](docker-compose.yml), [runtime recheck](artifacts/validation/docker-runtime-recheck.log), [web recheck](artifacts/validation/wikipedia-docker-ui.log) | Verified on Linux ARM64, including LIVE web search and citations |

The [final report](docs/final-report.md) includes the remaining verification gaps and copy-ready LMS submission text.
