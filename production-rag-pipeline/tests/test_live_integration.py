"""REAL-MODEL integration tests and live smoke tests.

These are deliberately separate from the deterministic mocked unit tests.
They run ONLY when RUN_LIVE=1 is set in the environment (they download the
real MiniLM embedding + cross-encoder models and/or hit the live network):

    RUN_LIVE=1 uv run pytest tests/test_live_integration.py -v

Evidence produced here / by scripts/calibrate_threshold.py is the real-model
integration evidence referenced in the README.
"""

import os
import re

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_LIVE") != "1",
    reason="Live integration tests require RUN_LIVE=1 (real models + network)",
)


def test_real_cross_encoder_scores_in_domain_above_out_of_domain() -> None:
    from src.reranker import CrossEncoderReranker
    from src.schemas import Stage1Candidate

    reranker = CrossEncoderReranker("cross-encoder/ms-marco-MiniLM-L-6-v2", top_k=5)
    candidates = [
        Stage1Candidate(
            rank=1,
            chunk_id="fake-c000",
            source="fake.md",
            content=(
                "Kubernetes worker nodes require at least 4 vCPU and 16 GiB RAM; "
                "kubelet is invoked with --max-pods=110."
            ),
            distance=0.2,
            similarity=0.8,
        ),
        Stage1Candidate(
            rank=2,
            chunk_id="fake-c001",
            source="fake.md",
            content="Sourdough starter feeding schedule flour water temperature",
            distance=0.8,
            similarity=0.2,
        ),
    ]
    stage2, confidence = reranker.rerank(
        "What are the minimum CPU and memory requirements for Kubernetes worker nodes?",
        candidates,
    )
    assert stage2[0].chunk_id == "fake-c000"
    assert confidence >= 0.55
    assert 0.0 <= stage2[0].normalized_score <= 1.0
    assert stage2[0].raw_logit != stage2[0].normalized_score  # raw preserved


def test_live_web_search_returns_validated_urls() -> None:
    from src.config import Settings
    from src.schemas import ExecutionMode
    from src.web_fallback import LiveWebSearcher, validate_url

    settings = Settings(execution_mode=ExecutionMode.LIVE)
    results, error = LiveWebSearcher(settings).search("What is the tallest mountain above sea level?")
    assert error is None, f"live search failed: {error}"
    assert results, "live search returned no usable results"
    assert all(validate_url(r.url) for r in results)
    assert len(results) <= 3


def test_live_llm_endpoint_probe() -> None:
    from src.config import get_settings
    from src.llm_provider import probe_models

    settings = get_settings()
    models, error = probe_models(settings.llm_base_url, settings.llm_api_key)
    if error:
        pytest.skip(f"LLM endpoint unavailable at {settings.llm_base_url}: {error}")
    assert models, "endpoint reachable but reports no models"


def test_live_web_fallback_generates_cited_answer(tmp_path) -> None:
    from src.config import Settings
    from src.pipeline import RAGPipeline
    from src.schemas import ExecutionMode, RouteTaken

    settings = Settings(execution_mode=ExecutionMode.LIVE, chroma_dir=tmp_path / "chroma")
    response = RAGPipeline(settings).answer(
        "Name the highest mountain above sea level. No elevation or other details.",
        threshold=0.55,
    )

    assert response.execution_mode is ExecutionMode.LIVE
    assert response.confidence_score < 0.55
    assert response.route_taken is RouteTaken.WEB_FALLBACK
    assert response.error_status is None, response.error_status
    assert "mount everest" in response.answer.lower()
    assert not re.search(r"\d", re.sub(r"\[\d+\]", "", response.answer))
    urls = {result.url for result in response.web_results}
    assert urls and response.citations
    assert all(
        citation.url in urls and citation.marker in response.answer
        for citation in response.citations
    )
