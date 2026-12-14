"""Stage-2 cross-encoder re-ranking and the confidence gate.

The ms-marco cross-encoder emits RAW logits. We explicitly configure the
model with an Identity activation so its output stays raw logits, then apply
a numerically stable sigmoid EXACTLY ONCE ourselves. Applying a sigmoid in
the model and again here (double sigmoid) would compress scores toward 0.5
and silently corrupt the confidence gate — tests pin this down.

The maximum sigmoid-normalized score is the confidence statistic.
confidence >= threshold (default 0.55) routes to INTERNAL_RAG, otherwise to
WEB_FALLBACK. An empty candidate set has confidence 0.0.

Note: a sigmoid-normalized relevance score is NOT a calibrated probability
of factual correctness. It is only a routing statistic.
"""

import math
from collections.abc import Sequence

from src.config import Settings
from src.schemas import (
    ExecutionMode,
    RouteTaken,
    Stage1Candidate,
    Stage2Candidate,
)


class RerankerError(RuntimeError):
    """Raised when the cross-encoder cannot be loaded or scored."""


def stable_sigmoid(x: float) -> float:
    """Numerically stable sigmoid; safe for very large |x|."""
    if math.isnan(x):
        raise ValueError("sigmoid undefined for NaN")
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    z = math.exp(x)
    return z / (1.0 + z)


def sigmoid_scores(logits: Sequence[float]) -> list[float]:
    return [stable_sigmoid(float(v)) for v in logits]


def route_for_confidence(confidence: float, threshold: float = 0.55) -> RouteTaken:
    """Gate: confidence >= threshold -> INTERNAL_RAG (boundary inclusive)."""
    return (
        RouteTaken.INTERNAL_RAG
        if confidence >= threshold
        else RouteTaken.WEB_FALLBACK
    )


def confidence_from_stage2(candidates: Sequence[Stage2Candidate]) -> float:
    if not candidates:
        return 0.0
    return max(c.normalized_score for c in candidates)


def _build_stage2(
    candidates: Sequence[Stage1Candidate],
    logits: Sequence[float],
    scores: Sequence[float],
    top_k: int,
) -> tuple[list[Stage2Candidate], float]:
    if not candidates:
        return [], 0.0
    order = sorted(
        range(len(candidates)),
        key=lambda i: (-scores[i], candidates[i].rank),
    )
    confidence = max(scores)
    stage2: list[Stage2Candidate] = []
    for new_rank, idx in enumerate(order[:top_k], start=1):
        cand = candidates[idx]
        stage2.append(
            Stage2Candidate(
                original_rank=cand.rank,
                new_rank=new_rank,
                rank_shift=cand.rank - new_rank,
                chunk_id=cand.chunk_id,
                source=cand.source,
                content=cand.content,
                distance=cand.distance,
                raw_logit=float(logits[idx]),
                normalized_score=float(scores[idx]),
            )
        )
    return stage2, float(confidence)


class CrossEncoderReranker:
    """Real cross-encoder reranker (lazy model load, Identity activation)."""

    def __init__(
        self,
        model_name: str,
        model: object | None = None,
        top_k: int = 5,
    ) -> None:
        self.model_name = model_name
        self._model = model
        self.top_k = top_k

    def _load(self) -> object:
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder

                self._model = CrossEncoder(self.model_name)
                # Pin the model's own activation to Identity as well: with
                # activation_fn=None, predict() falls back to
                # model.activation_fn, which defaults to Sigmoid when
                # num_labels == 1 (e.g. ms-marco-MiniLM-L-6-v2). Identity
                # here keeps raw logits raw regardless of call-site kwargs.
                try:
                    from torch.nn import Identity

                    if hasattr(self._model, "activation_fn"):
                        self._model.activation_fn = Identity()  # type: ignore[attr-defined]
                except Exception:
                    pass
            except Exception as exc:
                raise RerankerError(
                    f"Failed to load cross-encoder {self.model_name!r}: {type(exc).__name__}"
                ) from exc
        return self._model

    def _score_pairs(self, pairs: list[tuple[str, str]]) -> list[float]:
        model = self._load()
        try:
            from torch.nn import Identity

            # Verify the activation kwarg name against the installed
            # sentence-transformers version instead of assuming it: newer
            # versions renamed activation_fct -> activation_fn, and an
            # unknown kwarg is silently swallowed by **kwargs, leaving the
            # model's default (Sigmoid for num_labels=1) in place — which
            # combined with our sigmoid would be a double sigmoid.
            import inspect

            params = inspect.signature(model.predict).parameters  # type: ignore[attr-defined]
            identity = Identity()
            if "activation_fn" in params:
                out = model.predict(pairs, activation_fn=identity)  # type: ignore[attr-defined]
            elif "activation_fct" in params:
                out = model.predict(pairs, activation_fct=identity)  # type: ignore[attr-defined]
            elif any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
                # Unknown version with **kwargs: pass both names; the model
                # reads the one it recognises. Our post-load attribute pin
                # below is the belt-and-suspenders guarantee.
                out = model.predict(  # type: ignore[attr-defined]
                    pairs, activation_fn=identity, activation_fct=identity
                )
            else:
                out = model.predict(pairs)  # type: ignore[attr-defined]
        except RerankerError:
            raise
        except Exception as exc:
            raise RerankerError(f"Cross-encoder scoring failed: {type(exc).__name__}") from exc
        if isinstance(out, (int, float)):
            return [float(out)]
        return [float(v) for v in out]

    def rerank(
        self, query: str, candidates: Sequence[Stage1Candidate]
    ) -> tuple[list[Stage2Candidate], float]:
        if not candidates:
            return [], 0.0
        pairs = [(query, c.content) for c in candidates]
        logits = self._score_pairs(pairs)
        if len(logits) != len(candidates):
            raise RerankerError(
                f"Cross-encoder returned {len(logits)} scores for {len(candidates)} candidates"
            )
        # Sigmoid applied exactly once, here, to raw logits.
        scores = sigmoid_scores(logits)
        return _build_stage2(candidates, logits, scores, self.top_k)


_TOKEN_RE = None


def _tokens(text: str) -> list[str]:
    global _TOKEN_RE
    if _TOKEN_RE is None:
        import re

        _TOKEN_RE = re.compile(r"[a-z0-9\-]+")
    return _TOKEN_RE.findall(text.lower())


class LexicalReranker:
    """Deterministic lexical reranker for MOCK/offline mode and tests.

    Scores by query-term coverage (|Q∩D| / |Q|, plus a phrase bonus), mapped
    to a logit so the same sigmoid-once normalization and gate apply. Coverage
    (not symmetric cosine) is used because chunks are long: a good chunk need
    only cover the query's terms. This is NOT semantic relevance; it exists so
    MOCK mode runs offline with no downloads.
    """

    def __init__(self, top_k: int = 5) -> None:
        self.top_k = top_k

    def rerank(
        self, query: str, candidates: Sequence[Stage1Candidate]
    ) -> tuple[list[Stage2Candidate], float]:
        if not candidates:
            return [], 0.0
        q_tokens = _tokens(query)
        q_set = set(q_tokens)
        logits: list[float] = []
        for cand in candidates:
            d_tokens = _tokens(cand.content)
            d_set = set(d_tokens)
            score = len(q_set & d_set) / max(1, len(q_set)) if q_set else 0.0
            norm_q = " ".join(q_tokens)
            if len(norm_q) >= 8 and norm_q in " ".join(d_tokens):
                score = min(1.0, score + 0.25)
            logits.append(max(-10.0, min(10.0, (score - 0.5) * 8.0)))
        scores = sigmoid_scores(logits)
        return _build_stage2(candidates, logits, scores, self.top_k)


def reranker_for_settings(
    settings: Settings, model: object | None = None
) -> CrossEncoderReranker | LexicalReranker:
    if model is not None:
        return CrossEncoderReranker(settings.reranker_model, model=model, top_k=settings.k2)
    if settings.execution_mode == ExecutionMode.MOCK:
        return LexicalReranker(top_k=settings.k2)
    return CrossEncoderReranker(settings.reranker_model, top_k=settings.k2)
