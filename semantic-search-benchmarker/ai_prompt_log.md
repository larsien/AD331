# AI prompt log and implementation audit

## Initial prompt (verbatim)

```text
1. Mission & Repository

Implement the AD331 assignment “Semantic Document Search Engine & Empirical Retrieval Benchmarking” as a complete, submission-ready application. Use repository larsien/AD331, create branch larsien/semantic-search, and isolate all implementation inside semantic-search-benchmarker/. Do not modify other assignments or merge into main. Prioritize working functionality, rubric compliance, reproducibility, and rapid completion. Use Python 3.11+, uv, Pydantic, ChromaDB, rank-bm25, tiktoken, sentence-transformers, Streamlit, and pytest. Use local embeddings (all-MiniLM-L6-v2) without paid API dependencies.

2. Corpus & Evaluation Dataset

Collect at least 20–30 pages of authentic Kubernetes technical documentation from official open-source sources. Preserve source URLs, licensing information, document hierarchy, and source line numbers. Create data/eval_queries.json containing at least 20 technical queries, balanced between exact-identifier and conceptual/paraphrased queries. Define ground truth using stable source sections and independently labeled text spans, never configuration-dependent chunk IDs. Freeze the evaluation dataset before running benchmarks. Prevent query or answer leakage into indexed documents.

3. Ingestion & Chunking

Implement src/chunking.py with typed Pydantic DocumentChunk models, configurable FixedSizeChunker supporting 256, 512, and 1024 tokens with overlap, and StructureAwareChunker preserving Markdown header hierarchy and complete fenced code blocks. Support Markdown and HTML ingestion. Include deterministic chunk IDs, parent document, source spans, token counts, and header metadata. Validate token overlap and Unicode integrity. Explicitly document fixed-size code-fence slicing limitations rather than silently altering benchmark configurations.

4. Dual Indexing & Retrieval

Implement src/indexer.py and src/search.py with ChromaDB cosine search, normalized document/query embeddings, and BM25Okapi using identical tokenization for documents and queries. Preserve technical identifiers appropriately. Return standardized SearchResult models with ranks, scores, content, and metadata. Correctly convert cosine distance into similarity. Cache embeddings and indexes to avoid unnecessary recomputation. Account for the embedding model’s maximum input length and prevent silent truncation of large chunks using a documented, consistent embedding aggregation strategy.

5. Empirical Benchmarking

Implement src/benchmarker.py to calculate Hit Rate@K, Recall@K, MRR@K, mean latency, p50, and p95 latency for K=3,5,10. Evaluate at least BM25 baseline, Dense-256, Dense-512, Dense-1024, and Dense-Structure-Aware. Additionally run BM25 across equivalent chunking configurations to isolate chunking effects from retrieval-method effects. Use consistent ground-truth mapping, deterministic tie-breaking, identical queries, and comparable timing boundaries. Separate indexing time, cold-start latency, and warm query latency. Export actual benchmark results to JSON and CSV, including per-query rankings and exact-versus-conceptual breakdowns. Never fabricate or selectively manipulate results.

6. Interactive Dashboard

Implement src/app.py using Streamlit with two modes: Live Search Comparator and Benchmark Dashboard. Provide query input, configurable K, chunking selection, side-by-side BM25 and dense results, score readouts, highlighted terms, source links, and relevance metadata. Add a functional Run Benchmark button, comparison tables, bar charts, latency metrics, and failure analysis identifying queries where each retrieval method performed better. Clearly distinguish observed findings from explanatory hypotheses.

7. AI Audit & Automated QA

Create ai_prompt_log.md containing the actual initial prompt, prototype decisions, and subsequent audit findings. Preserve an initial implementation checkpoint before refactoring. Audit ground-truth leakage, cosine distance inversion, embedding normalization, tokenization asymmetry, code-fence preservation, model truncation, and metric mathematics. Document at least two genuine bugs or edge-case oversights with actual before-and-after diffs. Do not invent defects. Implement mandatory tests/test_chunking.py, tests/test_retrieval.py, and tests/test_benchmarks.py. Test exact token overlap, code fences, rare identifier rank-1 retrieval, real semantic paraphrase retrieval using the actual embedding model, normalization, ranking direction, missed results, multiple relevant chunks, ties, and top-K metric boundaries. Execute pytest -v.

8. Deployment & End-to-End Verification

Provide a complete Dockerfile, docker-compose.yml, .env.example, dependency lockfile, and .gitignore. Use a configurable host port with default 8513 to avoid collisions with other assignments. Build and launch Docker Compose, verify application health, execute real searches, and run the benchmark through the actual dashboard. Capture screenshots and terminal logs under evidence/. Verify that displayed metrics match exported benchmark results. Do not claim successful deployment or testing unless actually executed.

9. Documentation & Submission Package

Create a comprehensive README.md with Mermaid architecture diagram, installation instructions, corpus provenance, evaluation methodology, actual benchmark tables, two-paragraph engineering reflection, execution commands, deployment instructions, and AI audit summary. Generate submission.md following the instructor’s submission template, including repository URL, branch, Docker demo instructions, corpus, embedding model, vector database, and measured benchmark results. Generate a concise rubric compliance report covering all 100 points. Do not fabricate a YouTube URL or claim a video was recorded. Mark the mandatory video as not provided and disclose the potential grading impact.

10. Final Execution & Delivery

Proceed autonomously without unnecessary clarification. Implement, audit, test, benchmark, launch, and verify the complete application. Prioritize mandatory rubric requirements over optional enhancements. Avoid excessive architectural complexity and repeated debugging loops. Commit and push the completed assignment branch to GitHub. Verify that local HEAD matches the remote branch. Return a concise final report containing READY/PARTIALLY READY status, repository URL, branch, commit SHA, actual benchmark metrics, test results, Docker status, dashboard URL, evidence paths, submission text, and all remaining blockers or unverified requirements.
```

## Prototype and freeze

Checkpoint `5c6f736` implemented Pydantic chunk records, source coordinates, CommonMark heading extraction, fixed tiktoken windows, and a direct MiniLM embedding call. Commit `b9d0b25` froze the source manifest and 24 queries before retrieval measurements. A single labeler selected the original answer lines independently of the chunk boundaries and rankings.

## Findings and corrections

1. **Fixed-window Unicode budget.** The checkpoint decoded incomplete UTF-8 prefixes with replacement. A two-token window on `a 🧪 b` emitted `a 🧪` at four tokens. The fix maps token byte boundaries to character offsets, moves the boundary to preserve Unicode and overlap, and rejects an impossible budget.
2. **Silent MiniLM truncation.** After correcting the checkpoint's model revision to its verified 40-character value, two long inputs with the same prefix and different suffixes produced identical vectors through the prototype. MiniLM's sequence limit was 256. The implementation feeds at most 254 payload WordPieces per window, adds the two special tokens, then length-weights and L2-normalizes the window-vector aggregate.

[Actual prototype probes](evidence/prototype-probes.log) · [Before-and-after Git diff](evidence/prototype-corrections.diff)

| Audit area | Verification |
| --- | --- |
| Ground-truth leakage | Only hash-checked manifest entries inside the corpus are loaded. The evaluation verifies both input digests, source section identities and verbatim query absence. Original answer passages are the retrieval targets. |
| Cosine direction | The search layer converts Chroma distance with `1 - distance`. Tests match returned scores to direct unit-vector dot products and require descending similarity. |
| Normalization | Tests verify persisted document vectors, query vectors, pooled vectors and short-input agreement with Sentence Transformers. |
| BM25 symmetry | One tokenizer handles both index terms and queries, preserves qualified identifiers and case-folds both sides. |
| Code fences | CommonMark heading tokens exclude apparent headings inside backtick and tilde fences. Tests cover both markers and HTML preformatted code. Fixed windows can slice code. |
| Metric mathematics | Tests cover no results, below-cutoff hits, repeated and distinct evidence labels, 50% span coverage and all three K values. |
| Ties | Both methods sort descending by score and ascending by deterministic chunk ID. Identical-content ties at the cutoff are tested. |

The first paraphrase fixture shared the stopword “to,” violating the fixture's zero lexical overlap assertion. The corrected fixture uses disjoint vocabulary and verifies the actual model and Chroma. [Final test transcript](evidence/pytest.log)
