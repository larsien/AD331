# Final verification report

**READY.** The default LIVE web path passed with English Wikipedia through its public MediaWiki REST API. The assignment branch is [larsien/two-stage-RAG-pipeline](https://github.com/larsien/AD331/tree/larsien/two-stage-RAG-pipeline).

| Check | Observed result |
| --- | --- |
| Calibration | 20/20 clear and 5/5 conversational queries at 0.55 using real MiniLM models. [Results](../artifacts/calibration.json) |
| Deterministic tests | 29 passed, 4 opt-in skips. [pytest log](../artifacts/validation/wikipedia-pytest.log) |
| Opt-in LIVE tests | 4 passed, including the complete fallback and citation path. [LIVE pytest log](../artifacts/validation/wikipedia-pytest-live.log) |
| End-to-end LIVE fallback | Confidence 0.0000133924, below 0.55. `WEB_FALLBACK` returned three Wikipedia articles. Ollama `qwen2.5:7b` answered that Mount Everest is the highest mountain above sea level. The retrieved excerpt supports that claim and citation `[1]` links to the article. [LIVE execution](../artifacts/validation/wikipedia-live.log) |
| Docker and Streamlit | The updated Linux ARM64 image passed Compose health and the in-container live smoke. The browser showed all three result links and verified the citation URL matched a retrieved result in the Docker-hosted LIVE UI. [Docker and browser evidence](../artifacts/validation/wikipedia-docker-ui.log) |

**Provider selection.** Set `WEB_SEARCH_PROVIDER=wikipedia` for the verified default. This searches English Wikipedia. DuckDuckGo remains selectable with `WEB_SEARCH_PROVIDER=duckduckgo`, and it returned HTTP 202 with a challenge in this environment. [MediaWiki Search pages API](https://www.mediawiki.org/wiki/API:REST_API/Reference/en#Search_pages) · [DuckDuckGo recheck](../artifacts/validation/live-web-recheck.log)

**Remaining limitations.** There are no outstanding verification blockers for the default path. Coverage is limited to English Wikipedia. Citation validation checks that cited URLs belong to retrieved results. An exploratory answer to a broader mountain question added numeric details unsupported by its snippets. The recorded acceptance query asks for the name alone and its cited excerpt supports the answer.

The implementation and security audit are documented in the [technical audit](ai-audit.md). See the [README rubric matrix](../README.md#assignment-rubric) for the complete assignment evidence.

## LMS submission text

> The production RAG pipeline is in `production-rag-pipeline/` on the `larsien/two-stage-RAG-pipeline` branch of https://github.com/larsien/AD331. It implements persistent ChromaDB retrieval, MiniLM cross-encoder reranking, confidence-based routing, citation validation, and a Streamlit dashboard.
>
> At the default threshold of 0.55, real-model calibration matched 20/20 clear queries and 5/5 conversational queries. All 29 deterministic tests and all four opt-in LIVE tests passed. A LIVE out-of-domain query retrieved three Wikipedia articles and Ollama generated a cited answer. Docker health, the live smoke, and Streamlit’s rendering of the external results and citation links were verified. The README and linked logs contain the evidence.
