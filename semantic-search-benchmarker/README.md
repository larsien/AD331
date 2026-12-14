# Kubernetes Retrieval Lab

AD331 Semantic Document Search Engine & Empirical Retrieval Benchmarking. The application compares BM25Okapi and local MiniLM cosine retrieval over 26 Kubernetes documentation pages and a frozen set of 24 technical queries.

## Run locally

```bash
git clone --branch larsien/semantic-search https://github.com/larsien/AD331.git
cd AD331/semantic-search-benchmarker
uv sync --locked
uv run --locked pytest -v
uv run --locked python -m src.benchmarker --output results
uv run --locked python -m streamlit run src/app.py --server.port 8513 --server.address 127.0.0.1
```

Open [http://localhost:8513](http://localhost:8513). In **Live Search Comparator**, try `spec.renewTime` or paste any question from the [frozen query set](data/eval_queries.json) to see its labeled evidence. Use **Benchmark Dashboard → Run Benchmark** to regenerate the report, filter by K or query type, and review which method retrieved more evidence. The first run needs internet access to fetch the pinned MiniLM weights and the tiktoken vocabulary. Query inference is local CPU inference and requires no account or paid API.

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build --wait
curl -fsS http://localhost:8513/_stcore/health
docker compose logs search
```

The container listens on port 8501. Set `HOST_PORT` in `.env` for a different host port. A named volume holds Chroma and the downloaded model and tokenizer files. The `results/` mount makes dashboard exports available on the host. The dashboard URL above is local to the host.

## Architecture

```mermaid
flowchart LR
    A[Pinned Kubernetes source files] --> B[Manifest validation and ingestion]
    B --> C[Fixed or structure-aware chunking]
    C --> D[BM25Okapi index]
    C --> E[WordPiece windows and MiniLM pooling]
    E --> F[Persistent Chroma cosine collections]
    Q[Live query] --> D
    Q --> F
    D --> R[Ranked results]
    F --> R
    R --> U[Streamlit comparator]
    D --> M[Frozen benchmark runner]
    F --> M
    L[Source headings and independently labeled spans] --> M
    M --> X[JSON and CSV exports]
    X --> V[Streamlit benchmark dashboard]
```

## Corpus and ingestion

The corpus contains 26 original English Markdown pages from Kubernetes v1.32 documentation across architecture, containers, configuration, scheduling, workloads, networking and storage. [The source manifest](data/corpus_manifest.json) has the upstream commit, canonical site and GitHub source links, per-file SHA-256 hashes and page paths. The documents are attributed to the Kubernetes Authors under CC BY 4.0. The checked-in source files are unmodified. [Pinned upstream source](https://github.com/kubernetes/website/tree/a6b9d383dfe5cba5d846d3f05475c6cc25f3d2d7/content/en/docs) · [License](data/KUBERNETES-LICENSE.txt)

Markdown front matter is skipped during retrieval while its line offsets remain part of the source file. Heading hierarchy comes from the CommonMark parser. Hugo shortcodes and source-linked YAML includes are retained as written in the Markdown files. Included external code samples are outside this snapshot. The HTML ingestion API converts headings, text and preformatted blocks to Markdown-shaped text with their original HTML line mapping. Markdown character offsets reference the original decoded file. HTML character offsets reference the converted text. Line ranges are one-based and inclusive. Character ranges are zero-based and end-exclusive.

All fixed configurations use `cl100k_base`, a maximum of 256, 512 or 1024 tokens and 32 tokens of overlap measured on the source token stream. Windows can shrink when a boundary would split a UTF-8 code point or an independently tokenized window would exceed the budget. Re-tokenizing a substring can change its boundary tokens. Fixed windows can cut code fences and other Markdown constructs. Structure-aware chunking emits one chunk per heading section including nested heading context, and keeps fenced blocks intact. The biggest structure-aware section in this corpus is 1,840 tiktoken tokens.

## Retrieval and evaluation

BM25 and dense retrieval use the same chunks at each configuration. BM25 preserves technical terms such as `spec.renewTime` and `endpointslice.kubernetes.io/managed-by` with one tokenizer for queries and documents. Scores are method-specific. Dense retrieval uses `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. Every query and chunk is tokenized without truncation. Consecutive blocks of at most 254 WordPieces leave room for two special tokens within the model's 256-token limit. Window vectors are normalized, averaged with payload-token weights and normalized again. The same procedure works for short and long inputs. [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

Chroma stores the normalized vectors in cosine collections. Scores equal one minus Chroma's cosine distance. This small corpus lets Chroma return all candidates before sorting descending by score and breaking ties by deterministic chunk ID. BM25 uses the same tie rule and returns only chunks with at least one query token. Live indexes are cached in-process and dense vectors persist in Chroma under a hash of the pinned model, encoding strategy and chunk set. Benchmark runs use fresh indexes to measure build time consistently.

The 12 identifier and 12 conceptual queries were labeled against source sections and inclusive line spans by one labeler, before measuring retrieval. [Freeze digest](data/eval_freeze.sha256) · [Freeze commit](https://github.com/larsien/AD331/commit/b9d0b25)

The loader uses the source manifest exclusively. Evaluation checks for verbatim query leakage and verifies that each label still lies in its recorded source section. A retrieved chunk is relevant to a label when it contains at least half of that labeled passage, measured in source characters. Recall counts distinct retrieved evidence spans divided by the number of labeled spans. Hit Rate is the fraction of queries with any relevant result. MRR averages the reciprocal rank of the first hit and assigns zero to misses. These denominators stay comparable across chunk configurations. Unlabeled alternative answers may be valid.

Build time is reported separately for chunking and index construction. Model initialization has its own timer. The first query after constructing each index uses the same held-out prompt at K=10. This captures first-query latency after initialization without including startup downloads or indexing in warm retrieval. Warm timings include query tokenization, encoding where applicable, retrieval, ranking and result construction. They exclude label scoring, rendering and exports. Each query is timed once per method, configuration and K. Reported percentiles are across those queries. Native and container performance can differ by CPU, libraries and other activity.

## Measured results

Measured in native Streamlit using run `09dc3cb122a94cd8840849e1d0e16b3b` on `macOS-26.6-arm64-arm-64bit`. Each quality cell shows Hit Rate / Recall / MRR.

| Configuration | K=3 | K=5 | K=10 |
| --- | ---: | ---: | ---: |
| BM25-256 | 0.7083 / 0.7083 / 0.5972 | 0.8333 / 0.8333 / 0.6243 | 0.8333 / 0.8333 / 0.6243 |
| Dense-256 | 0.5417 / 0.5417 / 0.4653 | 0.5833 / 0.5833 / 0.4757 | 0.7917 / 0.7917 / 0.5094 |
| BM25-512 | 0.7500 / 0.7500 / 0.5903 | 0.7917 / 0.7917 / 0.6007 | 0.9167 / 0.9167 / 0.6205 |
| Dense-512 | 0.5417 / 0.5417 / 0.3750 | 0.7083 / 0.7083 / 0.4125 | 0.7917 / 0.7917 / 0.4226 |
| BM25-1024 | 0.8333 / 0.8333 / 0.6458 | 0.8333 / 0.8333 / 0.6458 | 0.9583 / 0.9583 / 0.6616 |
| Dense-1024 | 0.5833 / 0.5833 / 0.4931 | 0.6250 / 0.6250 / 0.5035 | 0.7917 / 0.7917 / 0.5265 |
| BM25-Structure-Aware | 0.7500 / 0.7500 / 0.6181 | 0.7917 / 0.7917 / 0.6285 | 0.8333 / 0.8333 / 0.6354 |
| Dense-Structure-Aware | 0.7083 / 0.7083 / 0.4653 | 0.7083 / 0.7083 / 0.4653 | 0.7917 / 0.7917 / 0.4792 |

### Latency and indexing

Model initialization took **49.44 ms** in this run. All timings in the table are milliseconds.

| Configuration | Chunks | Chunking | Indexing | First query (K=10) | Warm mean@5 | Warm p50@5 | Warm p95@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25-256 | 712 | 337.93 | 32.36 | 1.08 | 1.121 | 1.069 | 1.557 |
| Dense-256 | 712 | 337.93 | 20088.16 | 5.34 | 5.150 | 5.138 | 5.451 |
| BM25-512 | 340 | 342.41 | 33.78 | 1.06 | 0.733 | 0.706 | 0.920 |
| Dense-512 | 340 | 342.41 | 14531.96 | 4.94 | 4.239 | 4.203 | 4.543 |
| BM25-1024 | 170 | 337.21 | 29.31 | 0.44 | 0.314 | 0.327 | 0.400 |
| Dense-1024 | 170 | 337.21 | 12339.85 | 4.42 | 4.510 | 4.374 | 5.084 |
| BM25-Structure-Aware | 584 | 182.76 | 30.44 | 1.22 | 0.930 | 0.935 | 1.197 |
| Dense-Structure-Aware | 584 | 182.76 | 15177.15 | 5.07 | 4.912 | 4.833 | 5.342 |

### Query categories at K=5

Each cell shows Recall / MRR.

| Configuration | Exact identifiers | Conceptual |
| --- | ---: | ---: |
| BM25-256 | 1.0000 / 0.7528 | 0.6667 / 0.4958 |
| Dense-256 | 0.8333 / 0.7361 | 0.3333 / 0.2153 |
| BM25-512 | 1.0000 / 0.7292 | 0.5833 / 0.4722 |
| Dense-512 | 0.9167 / 0.5514 | 0.5000 / 0.2736 |
| BM25-1024 | 0.9167 / 0.8194 | 0.7500 / 0.4722 |
| Dense-1024 | 0.9167 / 0.7361 | 0.3333 / 0.2708 |
| BM25-Structure-Aware | 1.0000 / 0.9167 | 0.5833 / 0.3403 |
| Dense-Structure-Aware | 0.9167 / 0.6250 | 0.5000 / 0.3056 |

BM25-1024 had the highest overall MRR@5 at 0.6458. Dense-512 and Dense-Structure-Aware tied for the best dense Recall@5 at 0.7083. On conceptual queries, BM25-1024 reached 75.0% Recall@5, compared with 50.0% for both Dense-512 and Dense-Structure-Aware. Review per-query rows or use the dashboard outcome filter to see retrieval wins and misses. Both CLI and dashboard runs produced the same quality values across all 72 summary rows.

[Full benchmark JSON](results/benchmark.json) · [Summary CSV](results/summary.csv) · [Per-query rankings CSV](results/per_query.csv) · [Build CSV](results/builds.csv)

## Engineering reflection

The source-span labels made a comparison across chunk sizes possible. A system that returns two overlapping fragments of the same paragraph only gets credit for that evidence once. Single-labeler coverage and the intentionally small sample constrain the conclusions. A missed span can reflect an incomplete relevance judgment as well as a genuine ranking mistake. The exact and conceptual breakdown helps expose aggregate effects, but each category contains only twelve queries.

The search implementation trades throughput for a simple, reproducible comparison. Requesting the full Chroma candidate set makes the deterministic tie-break inspectable at this corpus size. Fixed windows also preserve the requested token budget when they split code. MiniLM window pooling keeps long-chunk tails available to the encoder, though a single pooled vector may give a short answer less influence inside a broad section. These tradeoffs help explain where to inspect individual rankings, while the measurements alone do not identify the cause of a miss.

## Audit and hand-in

The Git history preserves the initial prototype and the freeze. The audit documents measured Unicode window and embedding truncation defects, with before-and-after diffs and regression tests. [AI audit](ai_prompt_log.md) · [Tests and evidence](evidence/) · [Submission text](submission.md) · [Rubric compliance](rubric-compliance.md)

**Verification** All 17 pytest tests passed. Native Streamlit and Docker Compose were tested. On an isolated Linux ARM64 Docker engine, the image built, the service reached `healthy`, and the health endpoint returned HTTP 200. Browser QA exercised identifier and conceptual searches and ran all eight benchmark configurations. All eight displayed K=5 rows matched the export, and the browser download matched the exported JSON byte for byte. The Docker benchmark run was `747aef0dbcfc4554b1abded0056797da`. The mandatory video is not provided and may affect grading. [Docker evidence](evidence/docker-qa/) · [Native evidence](evidence/)
