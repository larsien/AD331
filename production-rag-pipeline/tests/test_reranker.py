"""Deterministic reranker tests with an injected fake cross-encoder.

The fake model returns FIXED raw logits, so every normalized score is known
exactly. In particular logit 0.0 must normalize to 0.5 (sigmoid applied
once); double sigmoid would give sigmoid(0.5) ~= 0.6225.
"""

import math

import pytest

from src.reranker import (
    CrossEncoderReranker,
    LexicalReranker,
    route_for_confidence,
    sigmoid_scores,
    stable_sigmoid,
)
from src.schemas import RouteTaken, Stage1Candidate


class FakeCrossEncoder:
    """predict() returns fixed logits; records the activation it was given."""

    def __init__(self, logits: list[float]) -> None:
        self.logits = logits
        self.activation_seen: object | None = None
        self.calls = 0

    def predict(self, pairs, activation_fct=None):  # noqa: ANN001 - fake model
        self.calls += 1
        self.activation_seen = activation_fct
        return list(self.logits)


def _cand(rank: int, content: str) -> Stage1Candidate:
    return Stage1Candidate(
        rank=rank,
        chunk_id=f"doc-c{rank:03d}",
        source="doc.md",
        content=content,
        distance=0.1 * rank,
        similarity=1.0 - 0.1 * rank,
    )


def test_sigmoid_positive_and_negative_logits() -> None:
    assert stable_sigmoid(0.0) == pytest.approx(0.5)
    assert stable_sigmoid(2.0) == pytest.approx(1.0 / (1.0 + math.exp(-2.0)))
    assert stable_sigmoid(-2.0) == pytest.approx(1.0 / (1.0 + math.exp(2.0)))
    assert sigmoid_scores([2.0, -2.0, 0.0])[0] == pytest.approx(0.8807970779778823)


def test_sigmoid_numerical_stability() -> None:
    assert stable_sigmoid(1000.0) == 1.0
    assert stable_sigmoid(-1000.0) == 0.0
    for value in (-100.0, -10.0, 10.0, 100.0):
        score = stable_sigmoid(value)
        assert 0.0 <= score <= 1.0
    with pytest.raises(ValueError):
        stable_sigmoid(float("nan"))


def test_threshold_behavior_and_exact_boundary() -> None:
    assert route_for_confidence(0.42) is RouteTaken.WEB_FALLBACK
    assert route_for_confidence(0.81) is RouteTaken.INTERNAL_RAG
    assert route_for_confidence(0.55) is RouteTaken.INTERNAL_RAG  # boundary inclusive
    assert route_for_confidence(0.5499) is RouteTaken.WEB_FALLBACK
    assert route_for_confidence(0.0) is RouteTaken.WEB_FALLBACK
    assert route_for_confidence(1.0) is RouteTaken.INTERNAL_RAG


def test_empty_candidates_never_loads_model() -> None:
    fake = FakeCrossEncoder([])
    reranker = CrossEncoderReranker("fake-model", model=fake)
    stage2, confidence = reranker.rerank("anything", [])
    assert stage2 == []
    assert confidence == 0.0
    assert fake.calls == 0
    assert route_for_confidence(confidence) is RouteTaken.WEB_FALLBACK

    lexical = LexicalReranker()
    stage2b, confidence_b = lexical.rerank("anything", [])
    assert stage2b == [] and confidence_b == 0.0


def test_descending_order_and_rank_shift() -> None:
    candidates = [
        _cand(1, "alpha content"),
        _cand(2, "bravo content"),
        _cand(3, "charlie content"),
    ]
    fake = FakeCrossEncoder([0.1, 2.0, -1.0])
    reranker = CrossEncoderReranker("fake-model", model=fake, top_k=5)
    stage2, confidence = reranker.rerank("query", candidates)
    assert [c.chunk_id for c in stage2] == ["doc-c002", "doc-c001", "doc-c003"]
    assert [c.new_rank for c in stage2] == [1, 2, 3]
    by_chunk = {c.chunk_id: c for c in stage2}
    assert by_chunk["doc-c002"].original_rank == 2
    assert by_chunk["doc-c002"].rank_shift == 1  # 2 -> 1
    assert by_chunk["doc-c001"].rank_shift == -1  # 1 -> 2
    assert by_chunk["doc-c003"].rank_shift == 0
    assert confidence == pytest.approx(stable_sigmoid(2.0))
    assert stage2[0].raw_logit == pytest.approx(2.0)


def test_no_double_sigmoid_and_identity_activation() -> None:
    candidates = [_cand(1, "only content")]
    fake = FakeCrossEncoder([0.0])
    reranker = CrossEncoderReranker("fake-model", model=fake)
    stage2, confidence = reranker.rerank("query", candidates)
    # sigmoid(0) == 0.5 exactly once; double sigmoid would be ~0.6225.
    assert stage2[0].normalized_score == pytest.approx(0.5)
    assert confidence == pytest.approx(0.5)
    assert abs(stage2[0].normalized_score - stable_sigmoid(0.5)) > 0.05
    # Identity activation was explicitly configured on the model call.
    assert fake.activation_seen is not None
    assert type(fake.activation_seen).__name__ == "Identity"


def test_lexical_reranker_ranks_matching_content_first() -> None:
    candidates = [
        _cand(1, "how to bake bread flour water yeast"),
        _cand(2, "kubernetes worker node cpu memory requirements"),
    ]
    reranker = LexicalReranker(top_k=5)
    stage2, confidence = reranker.rerank(
        "kubernetes worker node cpu memory requirements", candidates
    )
    assert stage2[0].chunk_id == "doc-c002"
    assert confidence > 0.5
    assert stage2[0].normalized_score == pytest.approx(confidence)


class FakeCrossEncoderV6:
    """sentence-transformers >=6 style: activation_fn kwarg (not _fct)."""

    def __init__(self, logits: list[float]) -> None:
        self.logits = logits
        self.activation_seen: object | None = None

    def predict(self, pairs, activation_fn=None, **kwargs):  # noqa: ANN001 - fake
        self.activation_seen = activation_fn
        return list(self.logits)


def test_activation_fn_kwarg_name_verified_against_signature() -> None:
    # Audit regression: passing activation_fct= to ST>=6 is silently
    # swallowed by **kwargs, leaving the model's default Sigmoid active and
    # causing double sigmoid normalization. The reranker must detect the
    # activation_fn parameter and pass Identity through it.
    fake = FakeCrossEncoderV6([0.0])
    reranker = CrossEncoderReranker("fake-model-v6", model=fake)
    stage2, confidence = reranker.rerank("query", [_cand(1, "content")])
    assert fake.activation_seen is not None
    assert type(fake.activation_seen).__name__ == "Identity"
    assert stage2[0].normalized_score == pytest.approx(0.5)
    assert confidence == pytest.approx(0.5)
