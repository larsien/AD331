from typing import Protocol

from pydantic import ValidationError

from src.schemas import EvaluationInput, GenerationInput, GenerationResult, JudgeIssue, JudgeOutput


class ProviderError(RuntimeError):
    """A permanent provider or configuration failure."""


class TransientProviderError(ProviderError):
    """A retryable provider failure."""


class InvalidJudgeOutput(TransientProviderError):
    def __init__(self, issues: list[JudgeIssue]):
        self.issues = issues
        super().__init__(f"Invalid judge output at {issues[0].location}")

    @classmethod
    def from_validation(cls, error: ValidationError):
        fields = {
            "schema_version", "claims", "answer_excerpt", "reason", "verdict", "evidence",
            "chunk_index", "excerpt", "answer_relevance_rating", "safety_pass",
            "safety_violations", "reasoning",
        }
        issues = []
        for item in error.errors(include_input=False, include_context=False, include_url=False):
            path = ".".join(
                str(part) if isinstance(part, int) or part in fields else "<field>"
                for part in item["loc"] if part not in {"supported", "unsupported", "contradicted"}
            )
            message = {
                "json_invalid": "Expected a complete JSON object",
                "union_tag_invalid": "Verdict must be supported, unsupported, or contradicted",
                "union_tag_not_found": "A verdict is required",
            }.get(item["type"], item["msg"])
            issues.append(JudgeIssue(location=path or "response", message=message))
        return cls(issues)


class GeneratorProvider(Protocol):
    async def generate(self, request: GenerationInput) -> GenerationResult: ...


class JudgeProvider(Protocol):
    async def evaluate(self, request: EvaluationInput, *, validation_feedback: str = "") -> JudgeOutput: ...
