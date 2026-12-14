from collections import Counter
import csv
import json

import pytest

from src.benchmarker import export, load_evaluation, matching_spans, metrics_at_k, summarize
from src.chunking import SourceDocument, StructureAwareChunker
from src.corpus import load_documents
from src.search import CONFIGURATIONS, ROOT, chunks_for


def test_misses_multiple_relevant_chunks_and_k_boundary():
    ranking = [[], [], [], [1], [1, 2], [], [], [], [], [3]]
    assert metrics_at_k(ranking, 3, 3) == {"hit_rate": 0.0, "recall": 0.0, "mrr": 0.0}
    assert metrics_at_k(ranking, 3, 5) == {"hit_rate": 1.0, "recall": 2 / 3, "mrr": 0.25}
    assert metrics_at_k(ranking, 3, 10) == {"hit_rate": 1.0, "recall": 1.0, "mrr": 0.25}
    assert metrics_at_k([], 4, 10)["mrr"] == 0.0
    with pytest.raises(ValueError):
        metrics_at_k([], 0, 3)


def test_span_mapping_by_document_and_character_coverage():
    chunk = StructureAwareChunker().chunk(SourceDocument("doc", "abcdefghij"))[0]
    assert matching_spans(chunk, [("other", 0, 6), ("doc", 6, 14), ("doc", 7, 14)]) == [2]


def test_frozen_corpus_labels_and_no_query_leakage():
    data = ROOT / "data"
    docs = load_documents(data)
    queries, spans, _ = load_evaluation(data, docs)
    assert len(docs) == 26
    assert Counter(query.category for query in queries) == {"exact": 12, "conceptual": 12}
    for config in CONFIGURATIONS:
        for labeled_spans in spans.values():
            observed = {span for chunk in chunks_for(config) for span in matching_spans(chunk, labeled_spans)}
            assert observed == set(range(1, len(labeled_spans) + 1))


def test_latency_and_exports(tmp_path):
    rows = [
        {"latency_ms": 2, "hit_rate": 0, "recall": 0, "mrr": 0, "ranking": []},
        {"latency_ms": 8, "hit_rate": 1, "recall": 0.5, "mrr": 0.5, "ranking": [{"rank": 2}]},
    ]
    summary = summarize(rows)
    assert summary == {"queries": 2, "hit_rate": 0.5, "recall": 0.25, "mrr": 0.25,
                       "mean_ms": 5, "p50_ms": 5, "p95_ms": pytest.approx(7.7)}
    report = {"run_id": "test-run", "summary": [summary], "per_query": rows, "builds": [{"chunks": 2}]}
    export(report, tmp_path)
    assert json.loads((tmp_path / "benchmark.json").read_text())["per_query"] == rows
    with (tmp_path / "per_query.csv").open() as stream:
        assert [json.loads(row["ranking"]) for row in csv.DictReader(stream)] == [[], [{"rank": 2}]]
