"""Smoke test: exercise the pipeline end-to-end.

Default (MOCK): deterministic offline run — in-domain query should route
INTERNAL_RAG, out-of-domain should route WEB_FALLBACK with fixture results.

With --live: additionally performs one genuine configured web search and probes
the configured LLM endpoint (/models). Failures are reported explicitly;
nothing is fabricated and exit code reflects live-check failures.

Usage (from production-rag-pipeline/):
  uv run python scripts/smoke_test.py
  uv run python scripts/smoke_test.py --live
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import Settings
from src.llm_provider import probe_models
from src.pipeline import RAGPipeline
from src.schemas import ChatTurn, ExecutionMode
from src.web_fallback import LiveWebSearcher


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="also run live web + LLM probe")
    args = parser.parse_args()

    settings = Settings(execution_mode=ExecutionMode.MOCK)
    pipeline = RAGPipeline(settings)
    stats = pipeline.ensure_corpus()
    print(f"Corpus sync: {stats}")

    failures = 0
    in_domain = pipeline.answer(
        "What are the minimum CPU and memory requirements for Kubernetes worker nodes?"
    )
    print(
        f"In-domain: route={in_domain.route_taken.value} conf={in_domain.confidence_score:.3f} "
        f"citations={[c.marker for c in in_domain.citations]} error={in_domain.error_status}"
    )
    print(f"  answer: {in_domain.answer[:200]}")
    if in_domain.route_taken.value != "INTERNAL_RAG":
        print("  SMOKE FAILURE: expected INTERNAL_RAG for in-domain query (MOCK lexical reranker)")
        failures += 1

    follow_up = pipeline.answer(
        "What are its system requirements?",
        history=[ChatTurn(role="user", content="Kubernetes Worker Nodes")],
    )
    print(
        f"Follow-up: transformed={follow_up.transformed_query!r} route={follow_up.route_taken.value} "
        f"conf={follow_up.confidence_score:.3f}"
    )

    out_domain = pipeline.answer("How do you make a perfect sourdough starter?")
    print(
        f"Out-of-domain: route={out_domain.route_taken.value} conf={out_domain.confidence_score:.3f} "
        f"web={len(out_domain.web_results)} error={out_domain.error_status}"
    )
    if out_domain.route_taken.value != "WEB_FALLBACK":
        print("  SMOKE WARNING: expected WEB_FALLBACK for out-of-domain query")

    if args.live:
        print("\n--- LIVE checks ---")
        live_settings = Settings(execution_mode=ExecutionMode.LIVE)
        searcher = LiveWebSearcher(live_settings)
        results, error = searcher.search("What is the tallest mountain above sea level?")
        print(f"Live {live_settings.web_search_provider} search: {len(results)} results, error={error}")
        for r in results:
            print(f"  [{r.rank}] {r.title} — {r.url}")
        if error or not results:
            print("  LIVE WEB FAILURE (reported explicitly, not fabricated)")
            failures += 1
        models, probe_error = probe_models(
            live_settings.llm_base_url, live_settings.llm_api_key
        )
        print(f"LLM probe {live_settings.llm_base_url}/models -> error={probe_error}")
        print(f"  models ({len(models)}): {models[:10]}")
        if probe_error:
            print("  LIVE LLM PROBE FAILED (endpoint unavailable; reported explicitly)")
            failures += 1

    print(f"\nSmoke test {'FAILED' if failures else 'PASSED'} (failures={failures})")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
