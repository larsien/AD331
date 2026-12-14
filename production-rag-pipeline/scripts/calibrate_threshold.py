"""Empirical threshold calibration with the REAL embedding + reranker models.

Runs data/eval_queries.jsonl (10 in-domain, 10 out-of-domain, 5 ambiguous)
through Stage-1 retrieval and Stage-2 re-ranking, then evaluates multiple
gate thresholds and writes artifacts/calibration.json + calibration.csv.

This script deliberately uses real models (sentence-transformers/all-MiniLM-L6-v2
+ cross-encoder/ms-marco-MiniLM-L-6-v2). It never fabricates results: if the
models cannot be loaded it exits nonzero without writing metrics.

Usage (from production-rag-pipeline/):
  uv run python scripts/calibrate_threshold.py
  uv run python scripts/calibrate_threshold.py --model-mode live
"""

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import PROJECT_ROOT, Settings
from src.reranker import CrossEncoderReranker, route_for_confidence
from src.retriever import VectorStore, load_documents
from src.rewriter import QueryRewriter
from src.schemas import EvalCase, ExecutionMode, RouteTaken

DEFAULT_THRESHOLDS = [0.40, 0.50, 0.55, 0.60, 0.70, 0.80]


def load_cases(path: Path) -> list[EvalCase]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            cases.append(EvalCase.model_validate_json(line))
    return cases


def evaluate_thresholds(records: list[dict], thresholds: list[float]) -> list[dict]:
    """records: {category, expected_route, confidence}"""
    rows = []
    for t in thresholds:
        tp = fp = tn = fn = 0
        # Primary accuracy is over the unambiguous in/out-of-domain cases.
        clear = [r for r in records if r["category"] in ("in_domain", "out_of_domain")]
        for r in clear:
            predicted_internal = r["confidence"] >= t
            expected_internal = r["expected_route"] == RouteTaken.INTERNAL_RAG.value
            if predicted_internal and expected_internal:
                tp += 1
            elif predicted_internal and not expected_internal:
                fp += 1
            elif not predicted_internal and expected_internal:
                fn += 1
            else:
                tn += 1
        total = tp + fp + tn + fn
        accuracy = (tp + tn) / total if total else 0.0
        in_domain = [r for r in clear if r["category"] == "in_domain"]
        out_domain = [r for r in clear if r["category"] == "out_of_domain"]
        false_internal = (
            sum(1 for r in out_domain if r["confidence"] >= t) / len(out_domain)
            if out_domain
            else 0.0
        )
        unnecessary_fallback = (
            sum(1 for r in in_domain if r["confidence"] < t) / len(in_domain)
            if in_domain
            else 0.0
        )
        ambiguous = [r for r in records if r["category"] == "ambiguous"]
        ambiguous_correct = sum(
            1
            for r in ambiguous
            if (r["confidence"] >= t)
            == (r["expected_route"] == RouteTaken.INTERNAL_RAG.value)
        )
        rows.append(
            {
                "threshold": t,
                "accuracy_clear": accuracy,
                "false_internal_acceptance_rate": false_internal,
                "unnecessary_web_fallback_rate": unnecessary_fallback,
                "ambiguous_correct": ambiguous_correct,
                "ambiguous_total": len(ambiguous),
                "confusion_matrix": {
                    "tp_internal_correct": tp,
                    "fp_false_internal": fp,
                    "fn_unnecessary_fallback": fn,
                    "tn_web_correct": tn,
                },
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model-mode",
        choices=["live", "mock"],
        default="live",
        help="live = real ST + cross-encoder models (default). mock is for plumbing checks only and is labeled in output.",
    )
    parser.add_argument(
        "--thresholds",
        default=",".join(str(t) for t in DEFAULT_THRESHOLDS),
    )
    parser.add_argument("--output", default="artifacts/calibration.json")
    parser.add_argument("--csv-output", default="artifacts/calibration.csv")
    args = parser.parse_args()

    thresholds = [float(v) for v in args.thresholds.split(",") if v.strip()]
    settings = Settings(
        execution_mode=ExecutionMode.LIVE
        if args.model_mode == "live"
        else ExecutionMode.MOCK
    )

    # Real models: LIVE forces SentenceTransformerEmbeddingFunction and the
    # real CrossEncoder. Model load failures abort with nonzero exit below.
    store = VectorStore(settings)
    chunks, fingerprint = load_documents(
        settings.resolved_docs_dir(),
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    stats = store.sync_corpus(chunks)
    reranker = CrossEncoderReranker(settings.reranker_model, top_k=settings.k2)
    if args.model_mode == "mock":
        from src.reranker import LexicalReranker

        reranker = LexicalReranker(top_k=settings.k2)  # type: ignore[assignment]
    rewriter = QueryRewriter(provider=None)

    cases = load_cases(PROJECT_ROOT / "data" / "eval_queries.jsonl")
    records: list[dict] = []
    for case in cases:
        rewritten = rewriter.rewrite(case.query, case.history)
        stage1 = store.search(rewritten.transformed_query, k=settings.k1)
        stage2, confidence = reranker.rerank(rewritten.transformed_query, stage1)
        records.append(
            {
                "query": case.query,
                "transformed_query": rewritten.transformed_query,
                "category": case.category,
                "expected_route": case.expected_route.value,
                "confidence": confidence,
                "predicted_route_at_default_0.55": route_for_confidence(
                    confidence, 0.55
                ).value,
                "top_chunk_id": stage2[0].chunk_id if stage2 else None,
                "top_normalized_score": stage2[0].normalized_score if stage2 else None,
                "top_raw_logit": stage2[0].raw_logit if stage2 else None,
            }
        )
        print(
            f"[{case.category}] conf={confidence:.4f} expected={case.expected_route.value} "
            f"q={case.query[:70]!r}"
        )

    rows = evaluate_thresholds(records, thresholds)
    report = {
        "model_mode": args.model_mode.upper(),
        "embedding_model": settings.embedding_model,
        "reranker_model": settings.reranker_model,
        "k1": settings.k1,
        "k2": settings.k2,
        "default_threshold": 0.55,
        "corpus_fingerprint": fingerprint,
        "corpus_stats": stats,
        "n_cases": len(records),
        "threshold_results": rows,
        "records": records,
        "note": (
            "Sigmoid-normalized cross-encoder relevance is a routing statistic, "
            "not a calibrated probability of factual correctness. Accuracy is "
            "computed over the 20 unambiguous in/ out-of-domain cases; the 5 "
            "ambiguous conversational cases are reported separately."
        ),
    }

    out_path = PROJECT_ROOT / args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    csv_path = PROJECT_ROOT / args.csv_output
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "threshold",
                "accuracy_clear",
                "false_internal_acceptance_rate",
                "unnecessary_web_fallback_rate",
                "ambiguous_correct",
                "ambiguous_total",
                "tp",
                "fp",
                "fn",
                "tn",
            ]
        )
        for row in rows:
            cm = row["confusion_matrix"]
            writer.writerow(
                [
                    row["threshold"],
                    f"{row['accuracy_clear']:.4f}",
                    f"{row['false_internal_acceptance_rate']:.4f}",
                    f"{row['unnecessary_web_fallback_rate']:.4f}",
                    row["ambiguous_correct"],
                    row["ambiguous_total"],
                    cm["tp_internal_correct"],
                    cm["fp_false_internal"],
                    cm["fn_unnecessary_fallback"],
                    cm["tn_web_correct"],
                ]
            )
    print(f"Wrote {out_path} and {csv_path}")
    for row in rows:
        print(
            f"threshold={row['threshold']:.2f} acc={row['accuracy_clear']:.3f} "
            f"false_internal={row['false_internal_acceptance_rate']:.3f} "
            f"unnecessary_fallback={row['unnecessary_web_fallback_rate']:.3f} "
            f"ambiguous={row['ambiguous_correct']}/{row['ambiguous_total']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
