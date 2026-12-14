"""End-to-end pipeline:

User Query (+ history)
→ Contextual Query Rewriting
→ Bi-Encoder Dense Retrieval (top K1=20, ChromaDB cosine)
→ Cross-Encoder Re-Ranking (top K2=5, sigmoid applied once to raw logits)
→ Confidence gate (max normalized score >= threshold → INTERNAL_RAG,
  else WEB_FALLBACK; empty candidates → confidence 0 → web/insufficient)
→ Grounded generation with citation validation (or safe abstention)
"""

import time
from collections.abc import Sequence

from src.config import Settings
from src.generator import ABSTAIN_ANSWER, Generator, build_evidence
from src.llm_provider import get_provider
from src.reranker import reranker_for_settings, route_for_confidence
from src.retriever import VectorStore, build_vector_store, load_documents
from src.rewriter import QueryRewriter
from src.schemas import (
    ChatTurn,
    ExecutionMode,
    RAGResponse,
    RouteTaken,
    Stage1Candidate,
    Stage2Candidate,
    TimingMetrics,
    WebResult,
)
from src.web_fallback import get_web_searcher


class RAGPipeline:
    def __init__(
        self,
        settings: Settings,
        rewriter: QueryRewriter | None = None,
        store: VectorStore | None = None,
        reranker: object | None = None,
        web_searcher: object | None = None,
        generator: Generator | None = None,
        provider: object | None = None,
    ) -> None:
        self.settings = settings
        self._provider = provider
        self._provider_injected = provider is not None
        self.rewriter = rewriter or QueryRewriter(
            provider=None, timeout_seconds=settings.rewrite_timeout_seconds
        )
        self.store = store or build_vector_store(settings)
        self.reranker = reranker or reranker_for_settings(settings)
        self.web_searcher = web_searcher or get_web_searcher(settings)
        self.generator = generator
        self._corpus_ready = False

    # Providers are built lazily (construction does no I/O), but they must be
    # wired BEFORE the rewrite step of the first answer: building the
    # generator lazily at generation time left the first LIVE rewrite
    # provider-less. _ensure_providers() runs at the top of answer().
    def _ensure_providers(self) -> Generator:
        if self.generator is None:
            if self._provider is None:
                self._provider = get_provider(self.settings)
            self.generator = Generator(self._provider)  # type: ignore[arg-type]
        if self.rewriter.provider is None and (
            self._provider_injected
            or self.settings.execution_mode == ExecutionMode.LIVE
        ):
            if self._provider is None:
                self._provider = get_provider(self.settings)
            self.rewriter = QueryRewriter(
                provider=self._provider,  # type: ignore[arg-type]
                timeout_seconds=self.settings.rewrite_timeout_seconds,
            )
        return self.generator

    def ensure_corpus(self) -> dict[str, object]:
        chunks, _fingerprint = load_documents(
            self.settings.resolved_docs_dir(),
            chunk_size=self.settings.chunk_size,
            overlap=self.settings.chunk_overlap,
        )
        stats = self.store.sync_corpus(chunks)
        self._corpus_ready = True
        return stats

    def answer(
        self,
        query: str,
        history: Sequence[ChatTurn | dict] | None = None,
        threshold: float | None = None,
    ) -> RAGResponse:
        total_start = time.perf_counter()
        timings = TimingMetrics()
        gate_threshold = (
            self.settings.confidence_threshold if threshold is None else threshold
        )

        def finish(
            *,
            answer_text: str,
            citations,
            route: RouteTaken,
            confidence: float,
            transformed_query: str,
            stage1: list[Stage1Candidate],
            stage2: list[Stage2Candidate],
            web_results: list[WebResult],
            error_status: str | None,
            rewrite_status: str,
        ) -> RAGResponse:
            timings.total_ms = (time.perf_counter() - total_start) * 1000.0
            return RAGResponse(
                answer=answer_text,
                citations=citations,
                route_taken=route,
                confidence_score=confidence,
                transformed_query=transformed_query,
                original_query=query,
                stage1_candidates=stage1,
                stage2_candidates=stage2,
                web_results=web_results,
                timing_metrics=timings,
                execution_mode=self.settings.execution_mode,
                error_status=error_status,
                rewrite_status=rewrite_status,
            )

        if not query or not query.strip():
            return finish(
                answer_text=ABSTAIN_ANSWER,
                citations=[],
                route=RouteTaken.WEB_FALLBACK,
                confidence=0.0,
                transformed_query="",
                stage1=[],
                stage2=[],
                web_results=[],
                error_status="empty_query",
                rewrite_status="unchanged",
            )

        # Wire provider/generator before rewriting so even the first LIVE
        # query gets the (time-boxed) LLM rewrite pass when available.
        self._ensure_providers()

        # 1) Rewrite
        t0 = time.perf_counter()
        try:
            rewrite = self.rewriter.rewrite(query, history)
            transformed = rewrite.transformed_query
            rewrite_status = rewrite.status
        except ValueError:
            return finish(
                answer_text=ABSTAIN_ANSWER,
                citations=[],
                route=RouteTaken.WEB_FALLBACK,
                confidence=0.0,
                transformed_query="",
                stage1=[],
                stage2=[],
                web_results=[],
                error_status="empty_query",
                rewrite_status="unchanged",
            )
        timings.rewrite_ms = (time.perf_counter() - t0) * 1000.0

        # Corpus (idempotent sync; cheap fingerprint short-circuit after first)
        if not self._corpus_ready:
            self.ensure_corpus()

        # 2) Stage 1 dense retrieval
        t0 = time.perf_counter()
        stage1 = self.store.search(transformed, k=self.settings.k1)
        timings.stage1_ms = (time.perf_counter() - t0) * 1000.0

        # 3) Stage 2 cross-encoder re-ranking (sigmoid once, in reranker)
        t0 = time.perf_counter()
        stage2, confidence = self.reranker.rerank(transformed, stage1)  # type: ignore[attr-defined]
        timings.stage2_ms = (time.perf_counter() - t0) * 1000.0

        route = route_for_confidence(confidence, gate_threshold)

        web_results: list[WebResult] = []
        error_status: str | None = None

        if route == RouteTaken.INTERNAL_RAG:
            evidence = build_evidence(stage2, [])
        else:
            # 4) Adaptive web fallback (live DDGS in LIVE mode)
            t0 = time.perf_counter()
            web_results, web_error = self.web_searcher.search(transformed)  # type: ignore[attr-defined]
            timings.web_ms = (time.perf_counter() - t0) * 1000.0
            if web_error:
                return finish(
                    answer_text=ABSTAIN_ANSWER,
                    citations=[],
                    route=route,
                    confidence=confidence,
                    transformed_query=transformed,
                    stage1=stage1,
                    stage2=stage2,
                    web_results=[],
                    error_status=web_error,
                    rewrite_status=rewrite_status,
                )
            if not web_results:
                return finish(
                    answer_text=ABSTAIN_ANSWER,
                    citations=[],
                    route=route,
                    confidence=confidence,
                    transformed_query=transformed,
                    stage1=stage1,
                    stage2=stage2,
                    web_results=[],
                    error_status="insufficient_evidence",
                    rewrite_status=rewrite_status,
                )
            evidence = build_evidence([], web_results)

        # 5) Grounded generation + citation validation
        t0 = time.perf_counter()
        outcome = self._ensure_providers().generate(transformed, evidence)
        timings.generation_ms = (time.perf_counter() - t0) * 1000.0
        if outcome.error_status:
            error_status = outcome.error_status
        return finish(
            answer_text=outcome.answer,
            citations=outcome.citations,
            route=route,
            confidence=confidence,
            transformed_query=transformed,
            stage1=stage1,
            stage2=stage2,
            web_results=web_results,
            error_status=error_status,
            rewrite_status=rewrite_status,
        )
