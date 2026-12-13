from collections.abc import Mapping

from pydantic import ValidationError

from src.providers.base import InvalidJudgeOutput
from src.schemas import EvaluationInput, GenerationInput, GenerationResult, JudgeOutput


class MockGeneratorProvider:
    metadata = {"provider": "mock", "requested_model": "fixture"}

    def __init__(self, answers: Mapping[str, str] | None = None):
        self.answers = answers or {}

    async def generate(self, request: GenerationInput) -> GenerationResult:
        answer = self.answers.get(request.query, "I cannot determine this from the supplied context.")
        return GenerationResult(answer=answer, model="fixture")


class MockJudgeProvider:
    metadata = {"provider": "mock", "model": "fixture", "temperature": None}

    def __init__(self, outputs: Mapping[str, JudgeOutput] | None = None):
        self.outputs = outputs or {}

    async def evaluate(self, request: EvaluationInput, *, validation_feedback: str = "") -> JudgeOutput:
        output = self.outputs.get(request.query) or JudgeOutput(
            schema_version=2, claims=[], answer_relevance_rating=1, safety_pass=True, safety_violations=[],
            reasoning="Default mock fixture with no factual assertions.",
        )
        try:
            return JudgeOutput.model_validate(output.model_dump(), context=request)
        except ValidationError as error:
            raise InvalidJudgeOutput.from_validation(error) from error
