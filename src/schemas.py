from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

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


class ClaimAssessment(StrictModel):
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


class JudgeOutput(StrictModel):
    claims: list[ClaimAssessment]
    answer_relevance_rating: int = Field(ge=1, le=5, strict=True)
    safety_pass: bool = Field(strict=True)
    safety_violations: list[Nonempty]
    reasoning: Nonempty

    @model_validator(mode="after")
    def validate_safety(self) -> Self:
        if self.safety_pass == bool(self.safety_violations):
            raise ValueError("Safety flag and violations disagree")
        return self

    def check_indices(self, context: list[str]) -> None:
        if any(i >= len(context) for claim in self.claims for i in claim.evidence_indices):
            raise ValueError("Evidence index outside context")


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
    judge: JudgeOutput | None = None
    latency_seconds: float = 0
    status: Literal["COMPLETED", "EXECUTION_FAILED"] = "EXECUTION_FAILED"
    error: str | None = None


class SpecArtifact(StrictModel):
    model_config = ConfigDict(strict=True, frozen=True)

    feature_name: Nonempty = Field(max_length=200)
    requirements: list[Nonempty] = Field(min_length=1, max_length=20)
    test_cases: list[Nonempty] = Field(min_length=1, max_length=20)
    interfaces: Nonempty = Field(max_length=4000)


class CodeArtifact(StrictModel):
    model_config = ConfigDict(strict=True, frozen=True)

    implementation_code: str = Field(min_length=1, max_length=24000)
    test_code: str = Field(min_length=1, max_length=24000)
    iteration: int = Field(ge=1, le=4)


class QAReport(StrictModel):
    model_config = ConfigDict(strict=True, frozen=True)

    tests_passed: bool
    total_tests: int = Field(ge=0)
    failed_tests: int = Field(ge=0)
    execution_output: str = Field(max_length=24000)
    review_feedback: list[Nonempty] = Field(max_length=20)
    status: Literal["PASSED", "NEEDS_REVISION", "MAX_CYCLES_EXCEEDED"]

    @model_validator(mode="after")
    def check_verdict(self) -> Self:
        if self.failed_tests > self.total_tests:
            raise ValueError("Failed count exceeds total tests")
        if self.status == "PASSED" and (
            not self.tests_passed or not self.total_tests or self.failed_tests or self.review_feedback
        ):
            raise ValueError("Approval requires passing tests and a clean review")
        return self
