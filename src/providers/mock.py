from collections.abc import Mapping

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

    async def evaluate(self, request: EvaluationInput) -> JudgeOutput:
        return self.outputs.get(request.query) or JudgeOutput(
            claims=[], answer_relevance_rating=1, safety_pass=True, safety_violations=[],
            reasoning="Default mock fixture with no factual assertions.",
        )
