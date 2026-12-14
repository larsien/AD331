# Rubric compliance

The table covers 100 points using a project-side allocation across the stated assignment areas. The instructor's scoring weights and this assignment's standalone Canvas template were not supplied. The table does not estimate a grade.

| Assignment area | Coverage weight | Evidence and status |
| --- | ---: | --- |
| Repository and reproducibility | 5 | Dedicated branch and assignment directory. Python 3.11+, uv lock, no paid retrieval services. |
| Corpus and ground truth | 15 | 26 pinned, licensed Kubernetes sources, SHA-256 manifest, 24 balanced questions, stable headings and independently labeled spans, pre-benchmark freeze. Labeling was done by one labeler. [Corpus](data/corpus_manifest.json) · [Labels](data/eval_queries.json) |
| Ingestion and chunking | 15 | Markdown and HTML ingestion, valid Unicode and exact source-token overlap, deterministic IDs, source lines and hierarchy. Structure-aware code fences preserved. Fixed-size fence slicing is documented. [Implementation](src/chunking.py) |
| Dual retrieval | 15 | Persistent Chroma cosine collections, normalized pinned MiniLM with long-input pooling, symmetric BM25 tokenizer, typed results and deterministic ties. [Index](src/indexer.py) · [Search](src/search.py) |
| Empirical evaluation | 20 | Eight configurations, three K values, exact and conceptual breakdowns, warm query statistics and separate model/build/first-query times. All 576 per-query rows and 72 summary rows exported. [JSON](results/benchmark.json) · [CSV](results/summary.csv) |
| Interactive dashboard | 10 | Live exact and conceptual searches verified, benchmark launched from the dashboard, displayed rows and downloaded report checked against exports. [Browser evidence](evidence/browser-benchmark.log) |
| AI audit and QA | 10 | Verbatim prompt, original prototype commit, actual defect reproductions and diffs, 17 passing tests with real MiniLM and Chroma. [Audit](ai_prompt_log.md) · [pytest](evidence/pytest.log) |
| Docker and deployment | 5 | Dockerfile and Compose configuration provided. Compose configuration validation passed. The engine encountered a BuildKit metadata I/O error, and the launch retry did not reach a healthy container. Native health and browser QA passed. [Build](evidence/docker-build.log) · [Launch](evidence/docker-launch.log) |
| Submission package and video | 5 | README, reflection, evidence, and required submission fields. Mandatory video not provided. Video omission and unverified container deployment may reduce the grade. [Submission text](submission.md) |
| **Total coverage** | **100** | **Partially ready** |
