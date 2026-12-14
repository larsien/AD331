# AD331 Hands-On Assignment Submission

- **Assignment** Semantic Document Search Engine & Empirical Retrieval Benchmarking
- **Student name** [Your name]
- **GitHub repository** [larsien/AD331](https://github.com/larsien/AD331)
- **Branch** [larsien/semantic-search](https://github.com/larsien/AD331/tree/larsien/semantic-search)
- **Project** [semantic-search-benchmarker/](https://github.com/larsien/AD331/tree/larsien/semantic-search/semantic-search-benchmarker)
- **Dashboard** [http://localhost:8513](http://localhost:8513) after launching locally
- **Mandatory video** Not provided. This may affect the assignment grade.

## Corpus and retrieval

Embedding Model & Vector DB: sentence-transformers/all-MiniLM-L6-v2 + ChromaDB

The corpus contains 26 official Kubernetes v1.32 documentation pages under CC BY 4.0. The frozen evaluation contains 24 queries, split evenly between exact identifiers and conceptual paraphrases. Ground truth uses labeled passages in the original source files. BM25Okapi and local MiniLM cosine retrieval were compared across 256-, 512-, and 1024-token windows and structure-aware chunks. [Corpus manifest](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/data/corpus_manifest.json) · [Frozen queries](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/data/eval_queries.json)

## Docker demo

```bash
git clone --branch larsien/semantic-search https://github.com/larsien/AD331.git
cd AD331/semantic-search-benchmarker
docker compose up --build --wait
curl -fsS http://localhost:8513/_stcore/health
```

Open [http://localhost:8513](http://localhost:8513). Search for `spec.renewTime` in **Live Search Comparator**, then select **Benchmark Dashboard** and click **Run Benchmark**. The recorded Docker test used Linux ARM64 and host port 8518.

## Docker benchmark results

Run `747aef0dbcfc4554b1abded0056797da`. Each quality cell shows Hit Rate / Recall / MRR. Latency is warm-query p95 at K=5, in milliseconds.

| Configuration | K=3 | K=5 | K=10 | p95@5 (ms) |
| --- | ---: | ---: | ---: | ---: |
| BM25-256 | 0.7083 / 0.7083 / 0.5972 | 0.8333 / 0.8333 / 0.6243 | 0.8333 / 0.8333 / 0.6243 | 1.30 |
| Dense-256 | 0.5417 / 0.5417 / 0.4653 | 0.5833 / 0.5833 / 0.4757 | 0.7917 / 0.7917 / 0.5094 | 8.44 |
| BM25-512 | 0.7500 / 0.7500 / 0.5903 | 0.7917 / 0.7917 / 0.6007 | 0.9167 / 0.9167 / 0.6205 | 0.79 |
| Dense-512 | 0.5417 / 0.5417 / 0.3750 | 0.7083 / 0.7083 / 0.4125 | 0.7917 / 0.7917 / 0.4226 | 9.10 |
| BM25-1024 | 0.8333 / 0.8333 / 0.6458 | 0.8333 / 0.8333 / 0.6458 | 0.9583 / 0.9583 / 0.6616 | 0.39 |
| Dense-1024 | 0.5833 / 0.5833 / 0.4931 | 0.6250 / 0.6250 / 0.5035 | 0.7917 / 0.7917 / 0.5265 | 7.52 |
| BM25-Structure-Aware | 0.7500 / 0.7500 / 0.6181 | 0.7917 / 0.7917 / 0.6285 | 0.8333 / 0.8333 / 0.6354 | 1.14 |
| Dense-Structure-Aware | 0.7083 / 0.7083 / 0.4653 | 0.7083 / 0.7083 / 0.4653 | 0.7917 / 0.7917 / 0.4792 | 8.11 |

BM25-1024 achieved the highest overall Recall@10 (95.83%) and MRR@5 (0.6458). Dense-512 and Dense-Structure-Aware tied for the highest dense Recall@5 (70.83%). [Docker benchmark JSON](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/evidence/docker-qa/benchmark.json) · [Native CSV exports](https://github.com/larsien/AD331/tree/larsien/semantic-search/semantic-search-benchmarker/results)

## Verification and evidence

Docker Compose built the image, started a healthy service, and returned HTTP 200 from the health endpoint. I verified exact and conceptual searches in the browser and ran all eight benchmark configurations through the dashboard. All eight displayed K=5 rows matched the measured export, and the downloaded JSON matched the exported file byte for byte. All 17 pytest tests passed.

[Docker build and health logs](https://github.com/larsien/AD331/tree/larsien/semantic-search/semantic-search-benchmarker/evidence/docker-qa) · [Dashboard screenshot](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/evidence/docker-qa/benchmark-dashboard.png) · [Browser verification](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/evidence/docker-qa/benchmark-check.log) · [pytest log](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/evidence/pytest.log) · [AI audit](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/ai_prompt_log.md) · [Rubric compliance](https://github.com/larsien/AD331/blob/larsien/semantic-search/semantic-search-benchmarker/rubric-compliance.md)
