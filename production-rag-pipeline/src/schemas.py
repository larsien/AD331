"""Pydantic schemas shared across the two-stage RAG pipeline."""

from enum import StrEnum

from pydantic import BaseModel, Field


class ExecutionMode(StrEnum):
    LIVE = "LIVE"
    MOCK = "MOCK"


class RouteTaken(StrEnum):
    INTERNAL_RAG = "INTERNAL_RAG"
    WEB_FALLBACK = "WEB_FALLBACK"


class ChatTurn(BaseModel):
    role: str
    content: str


class Stage1Candidate(BaseModel):
    rank: int
    chunk_id: str
    source: str
    content: str
    distance: float
    similarity: float | None = None


class Stage2Candidate(BaseModel):
    original_rank: int
    new_rank: int
    rank_shift: int
    chunk_id: str
    source: str
    content: str
    distance: float | None = None
    raw_logit: float
    normalized_score: float


class WebResult(BaseModel):
    title: str
    url: str
    snippet: str
    rank: int = 0


class Citation(BaseModel):
    marker: str
    chunk_id: str | None = None
    url: str | None = None
    source: str = ""


class TimingMetrics(BaseModel):
    rewrite_ms: float = 0.0
    stage1_ms: float = 0.0
    stage2_ms: float = 0.0
    web_ms: float = 0.0
    generation_ms: float = 0.0
    total_ms: float = 0.0


class RewriteResult(BaseModel):
    original_query: str
    transformed_query: str
    status: str = "unchanged"
    latency_ms: float = 0.0
    error: str | None = None


class DocumentChunk(BaseModel):
    chunk_id: str
    source: str
    title: str
    content: str
    chunk_index: int
    metadata: dict[str, str] = Field(default_factory=dict)


class RAGResponse(BaseModel):
    answer: str
    citations: list[Citation]
    route_taken: RouteTaken
    confidence_score: float
    transformed_query: str
    original_query: str
    stage1_candidates: list[Stage1Candidate]
    stage2_candidates: list[Stage2Candidate]
    web_results: list[WebResult]
    timing_metrics: TimingMetrics
    execution_mode: ExecutionMode
    error_status: str | None = None
    rewrite_status: str = "unchanged"


class EvalCase(BaseModel):
    query: str
    expected_route: RouteTaken
    category: str
    history: list[ChatTurn] = Field(default_factory=list)
    notes: str = ""
