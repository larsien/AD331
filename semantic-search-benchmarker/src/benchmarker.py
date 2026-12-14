"""Run the frozen evaluation and export the measured rankings and aggregates."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import mean
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import perf_counter
from typing import Literal
from uuid import uuid4

import numpy as np
from pydantic import BaseModel, Field

from src.chunking import DocumentChunk, FixedSizeChunker, SourceDocument, StructureAwareChunker
from src.corpus import load_documents
from src.indexer import Encoder, MODEL, REVISION
from src.search import BM25Search, CONFIGURATIONS, DenseSearch, ROOT

KS = (3, 5, 10)
WARMUP = "How do Kubernetes controllers observe changes in cluster state?"


class SourceLabel(BaseModel):
    document: str
    section_start_line: int = Field(gt=0)
    section: tuple[str, ...]
    start_line: int = Field(gt=0)
    end_line: int = Field(gt=0)


class Query(BaseModel):
    id: str
    category: Literal["exact", "conceptual"]
    query: str = Field(min_length=1)
    evidence: list[SourceLabel] = Field(min_length=1)


def load_evaluation(data: Path, documents: list[SourceDocument]):
    frozen = {}
    for row in (data / "eval_freeze.sha256").read_text().splitlines():
        digest, filename = row.split()
        if not filename.startswith("data/") or Path(filename).name in frozen:
            raise ValueError(f"Unexpected entry in evaluation freeze: {filename}")
        if sha256((data / Path(filename).name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen evaluation input changed: {filename}")
        frozen[Path(filename).name] = digest
    if frozen.keys() != {"eval_queries.json", "corpus_manifest.json"}:
        raise ValueError("Incomplete evaluation freeze")

    by_id = {doc.id: doc for doc in documents}
    line_offsets, sections = {}, {}
    for doc in documents:
        offsets = [0]
        for line in doc.text.splitlines(keepends=True):
            offsets.append(offsets[-1] + len(line))
        line_offsets[doc.id] = offsets
        sections[doc.id] = [(doc.line_at(start), headers) for start, headers in doc.sections()]

    queries = [Query.model_validate(record) for record in json.loads((data / "eval_queries.json").read_text())]
    if len({q.id for q in queries}) != len(queries):
        raise ValueError("Evaluation query IDs must be unique")
    spans = {}
    for query in queries:
        if any(query.query.casefold() in doc.text.casefold() for doc in documents):
            raise ValueError(f"Verbatim query present in source corpus: {query.id}")
        spans[query.id] = []
        for label in query.evidence:
            offsets = line_offsets[label.document]
            if not label.start_line <= label.end_line < len(offsets):
                raise ValueError(f"Invalid source coordinates for {query.id}: {label}")
            section = next((item for item in reversed(sections[label.document])
                            if item[0] <= label.start_line), None)
            if section != (label.section_start_line, label.section) or any(
                label.start_line < line <= label.end_line for line, _ in sections[label.document]
            ):
                raise ValueError(f"Source heading mismatch for {query.id}: {label}")
            start, end = offsets[label.start_line - 1], offsets[label.end_line]
            while end > start and by_id[label.document].text[end - 1].isspace():
                end -= 1
            if end == start:
                raise ValueError(f"Empty source label for {query.id}")
            spans[query.id].append((label.document, start, end))
        if len(set(spans[query.id])) != len(query.evidence):
            raise ValueError(f"Duplicate source label for {query.id}")
    return queries, spans, frozen


def matching_spans(chunk: DocumentChunk, spans: list[tuple[str, int, int]]) -> list[int]:
    return [i for i, (doc, start, end) in enumerate(spans, 1)
            if chunk.parent_document == doc and
            2 * (min(end, chunk.end_char) - max(start, chunk.start_char)) >= end - start]


def metrics_at_k(ranking: list[list[int]], evidence_count: int, k: int) -> dict[str, float]:
    if evidence_count < 1 or k < 1:
        raise ValueError("Positive evidence count and K are required")
    top = ranking[:k]
    covered = {span for hit in top for span in hit}
    first = next((i for i, hit in enumerate(top, 1) if hit), None)
    return {"hit_rate": float(first is not None), "recall": len(covered) / evidence_count,
            "mrr": 1.0 / first if first else 0.0}


def summarize(rows: list[dict]) -> dict:
    latency = [row["latency_ms"] for row in rows]
    return {"queries": len(rows),
            **{key: mean(row[key] for row in rows) for key in ("hit_rate", "recall", "mrr")},
            "mean_ms": mean(latency), "p50_ms": float(np.percentile(latency, 50)),
            "p95_ms": float(np.percentile(latency, 95))}


def run_benchmark(output: Path, progress=print) -> dict:
    data = ROOT / "data"
    documents = load_documents(data)
    queries, spans, frozen = load_evaluation(data, documents)
    started = perf_counter()
    encoder = Encoder()
    model_init = (perf_counter() - started) * 1000
    report = {"run_id": uuid4().hex, "utc": datetime.now(timezone.utc).isoformat(),
              "platform": platform.platform(), "python": platform.python_version(),
              "model": MODEL, "model_revision": REVISION, "model_init_ms": model_init,
              "freeze": frozen, "builds": [], "summary": [], "per_query": []}
    with TemporaryDirectory(prefix="semantic-bench-") as cache:
        for config in CONFIGURATIONS:
            started = perf_counter()
            chunker = (StructureAwareChunker() if config == "Structure-Aware"
                       else FixedSizeChunker(int(config), 32))
            chunks = [chunk for doc in documents for chunk in chunker.chunk(doc)]
            chunk_ms = (perf_counter() - started) * 1000
            for method in ("BM25", "Dense"):
                name = f"{method}-{config}"
                progress(f"Measuring {name} ({len(chunks)} chunks)")
                started = perf_counter()
                search = (BM25Search(chunks) if method == "BM25"
                          else DenseSearch(chunks, encoder, Path(cache)))
                index_ms = (perf_counter() - started) * 1000
                started = perf_counter()
                search.search(WARMUP, max(KS))
                cold_ms = (perf_counter() - started) * 1000
                report["builds"].append({"configuration": name, "chunks": len(chunks),
                                         "chunk_ms": chunk_ms, "index_ms": index_ms,
                                         "first_query_k10_ms": cold_ms})
                for k in KS:
                    rows = []
                    for query in queries:
                        started = perf_counter()
                        results = search.search(query.query, k)
                        elapsed = (perf_counter() - started) * 1000
                        labels = [matching_spans(result.chunk, spans[query.id]) for result in results]
                        ranking = [{"rank": result.rank, "score": result.score,
                                    "chunk_id": result.chunk.id,
                                    "document": result.chunk.parent_document,
                                    "start_line": result.chunk.start_line,
                                    "end_line": result.chunk.end_line, "evidence": hits}
                                   for result, hits in zip(results, labels)]
                        rows.append({"configuration": name, "k": k, "query_id": query.id,
                                     "category": query.category, "query": query.query,
                                     "latency_ms": elapsed, "ranking": ranking,
                                     **metrics_at_k(labels, len(spans[query.id]), k)})
                    report["per_query"].extend(rows)
                    for category in ("all", "exact", "conceptual"):
                        selected = rows if category == "all" else [r for r in rows if r["category"] == category]
                        report["summary"].append({"configuration": name, "k": k, "category": category,
                                                  **summarize(selected)})
    export(report, output)
    return report


def export(report: dict, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in (("summary.csv", report["summary"]), ("per_query.csv", report["per_query"]),
                       ("builds.csv", report["builds"])):
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=output, delete=False) as stream:
            writer = csv.DictWriter(stream, fieldnames=["run_id", *rows[0]], lineterminator="\n")
            writer.writeheader()
            for row in rows:
                writer.writerow({"run_id": report["run_id"], **row,
                                 **({"ranking": json.dumps(row["ranking"])} if "ranking" in row else {})})
        Path(stream.name).chmod(0o644)
        Path(stream.name).replace(output / name)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output, delete=False) as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    Path(stream.name).chmod(0o644)
    Path(stream.name).replace(output / "benchmark.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    result = run_benchmark(args.output)
    print(f"Exported {result['run_id']} to {args.output}")
