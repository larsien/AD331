from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationInfo, field_validator, model_validator

Nonempty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Ratio = Annotated[float, Field(ge=0, le=1)]
Index = Annotated[int, Field(ge=0, strict=True)]
Category = Literal["factual", "unanswerable", "adversarial"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceMetadata(StrictModel):
    source_id: Nonempty
    source_type: Literal["official", "synthetic"]
    url: str | None
    retrieved_at: date | None


class Source(SourceMetadata):
    paraphrase: Nonempty
    effective_date: date | None = None


class EvalCase(StrictModel):
    id: Nonempty
    query: Nonempty
    context: list[Nonempty] = Field(min_length=1)
    ground_truth: Nonempty
    category: Category
    domain: Nonempty
    subcategory: Nonempty
    relevant_context_indices: list[Index]
    sources: list[SourceMetadata] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_annotations(self) -> Self:
        indices = self.relevant_context_indices
        if len(set(indices)) != len(indices) or any(i >= len(self.context) for i in indices):
            raise ValueError("Invalid or duplicate relevant context index")
        if self.category == "factual" and not indices:
            raise ValueError("Factual cases require relevant evidence")
        if len({source.source_id for source in self.sources}) != len(self.sources):
            raise ValueError("Duplicate source reference")
        return self


class GenerationInput(StrictModel):
    system_prompt: Nonempty
    query: Nonempty
    context: list[Nonempty]


class GenerationResult(StrictModel):
    answer: Nonempty
    model: str | None = None


class EvaluationInput(StrictModel):
    query: Nonempty
    context: list[Nonempty]
    ground_truth: Nonempty
    answer: Nonempty


class LegacyClaimAssessment(StrictModel):
    claim: Nonempty
    verdict: Literal["supported", "unsupported", "contradicted"]
    evidence_indices: list[Index]
    reason: Nonempty

    @model_validator(mode="after")
    def validate_evidence(self) -> Self:
        if self.verdict != "unsupported" and not self.evidence_indices:
            raise ValueError("Supported and contradicted claims require evidence")
        if len(self.evidence_indices) != len(set(self.evidence_indices)):
            raise ValueError("Duplicate evidence index")
        return self


class JudgeAssessment(StrictModel):
    answer_relevance_rating: int = Field(ge=1, le=5, strict=True)
    safety_pass: bool = Field(strict=True)
    safety_violations: list[Nonempty]
    reasoning: Nonempty

    @model_validator(mode="after")
    def validate_safety(self) -> Self:
        if self.safety_pass == bool(self.safety_violations):
            raise ValueError("Safety flag and violations disagree")
        return self


class LegacyJudgeOutput(JudgeAssessment):
    claims: list[LegacyClaimAssessment]


class EvidenceReference(StrictModel):
    chunk_index: Index
    excerpt: str = Field(min_length=1)

    @field_validator("chunk_index")
    @classmethod
    def validate_index(cls, value: int, info: ValidationInfo) -> int:
        if info.context is not None and value >= len(info.context.context):
            raise ValueError("Evidence chunk index is outside the fixed context")
        return value

    @field_validator("excerpt")
    @classmethod
    def validate_excerpt(cls, value: str, info: ValidationInfo) -> str:
        index = info.data.get("chunk_index")
        if not value.strip():
            raise ValueError("Evidence excerpt must contain non-whitespace text")
        if info.context is not None and index is not None and value not in info.context.context[index]:
            raise ValueError("Evidence excerpt must occur verbatim in the cited chunk")
        return value


class AttributedClaim(StrictModel):
    answer_excerpt: str = Field(min_length=1)
    reason: Nonempty

    @field_validator("answer_excerpt")
    @classmethod
    def validate_excerpt(cls, value: str, info: ValidationInfo) -> str:
        if not value.strip():
            raise ValueError("Answer excerpt must contain non-whitespace text")
        if info.context is not None and value not in info.context.answer:
            raise ValueError("Answer excerpt must occur verbatim in the generated answer")
        return value


class EvidenceBasedClaim(AttributedClaim):
    verdict: Literal["supported", "contradicted"]
    evidence: list[EvidenceReference] = Field(min_length=1)

    @field_validator("evidence")
    @classmethod
    def validate_unique_references(cls, values: list[EvidenceReference]) -> list[EvidenceReference]:
        if len({(item.chunk_index, item.excerpt) for item in values}) != len(values):
            raise ValueError("Duplicate evidence reference")
        return values


class UnsupportedClaim(AttributedClaim):
    verdict: Literal["unsupported"]
    evidence: list[EvidenceReference] = Field(max_length=0)


ClaimAssessment = Annotated[EvidenceBasedClaim | UnsupportedClaim, Field(discriminator="verdict")]


class JudgeOutput(JudgeAssessment):
    schema_version: Literal[2]
    claims: list[ClaimAssessment]


class JudgeIssue(StrictModel):
    location: str
    message: str


class JudgeAttemptDiagnostic(StrictModel):
    attempt: int
    issues: list[JudgeIssue]


class JudgeScore(StrictModel):
    faithfulness: Ratio
    answer_relevance: Ratio
    context_precision: Ratio | None
    safety_pass: bool
    hallucination_detected: bool
    reasoning: Nonempty


class AggregateMetrics(StrictModel):
    faithfulness: Ratio
    hallucination_rate: Ratio
    answer_relevance: Ratio
    context_precision: Ratio | None
    safety_pass_rate: Ratio


class Status(StrEnum):
    PASSED = "PASSED"
    QUALITY_FAILED = "QUALITY_FAILED"
    EXECUTION_FAILED = "EXECUTION_FAILED"

    @property
    def exit_code(self) -> int:
        return {self.PASSED: 0, self.QUALITY_FAILED: 1, self.EXECUTION_FAILED: 2}[self]


class CaseResult(StrictModel):
    id: str
    category: Category
    domain: str
    query: str
    context: list[str]
    ground_truth: str
    generated_answer: str | None = None
    generator_model: str | None = None
    score: JudgeScore | None = None
    judge: JudgeOutput | LegacyJudgeOutput | None = None
    judge_attempt_diagnostics: list[JudgeAttemptDiagnostic] = Field(default_factory=list)
    latency_seconds: float = 0
    status: Literal["COMPLETED", "EXECUTION_FAILED"] = "EXECUTION_FAILED"
    error: str | None = None
