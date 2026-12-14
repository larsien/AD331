# AD331 hands-on assignment submission

- **Assignment** Semantic Document Search Engine & Empirical Retrieval Benchmarking
- **Student name** [Your name]
- **GitHub repository** [larsien/AD331](https://github.com/larsien/AD331)
- **Branch** [larsien/semantic-search](https://github.com/larsien/AD331/tree/larsien/semantic-search/semantic-search-benchmarker)
- **Project directory** `semantic-search-benchmarker/`
- **Dashboard** [http://localhost:8513](http://localhost:8513) after launching locally
- **Mandatory video** Not provided. The missing video may reduce the assignment grade.

## Docker demo

```bash
git clone --branch larsien/semantic-search https://github.com/larsien/AD331.git
cd AD331/semantic-search-benchmarker
docker compose up --build --wait
```

Open the dashboard. Search for `spec.renewTime` in **Live Search Comparator** and compare the ranked sources. Select **Benchmark Dashboard**, click **Run Benchmark**, and inspect K=3, 5 and 10, the corpus-wide results, and the exact and conceptual breakdowns. Native instructions and recorded verification are in the [README](README.md).

## Corpus and retrieval

26 Kubernetes v1.32 technical documentation pages, attributed to the Kubernetes Authors under CC BY 4.0. The evaluation contains 24 frozen queries, twelve exact and twelve conceptual, with independently labeled source spans. Dense retrieval runs pinned all-MiniLM-L6-v2 embeddings on the CPU and uses ChromaDB cosine search. BM25Okapi provides lexical retrieval for the same four chunking configurations. [Corpus manifest](data/corpus_manifest.json) · [Evaluation dataset](data/eval_queries.json)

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

[Full benchmark JSON](results/benchmark.json) · [Summary CSV](results/summary.csv) · [Per-query rankings CSV](results/per_query.csv) · [Build CSV](results/builds.csv)

**Verification** All 17 pytest tests passed. Native Streamlit and Docker Compose were tested. On an isolated Linux ARM64 Docker engine, the image built, the service reached `healthy`, and the health endpoint returned HTTP 200. Browser QA exercised identifier and conceptual searches and ran all eight benchmark configurations. All eight displayed K=5 rows matched the export, and the browser download matched the exported JSON byte for byte. The Docker benchmark run was `747aef0dbcfc4554b1abded0056797da`. The mandatory video is not provided and may affect grading. [Docker evidence](evidence/docker-qa/) · [Native evidence](evidence/)
