from typing import Protocol

from src.schemas import EvaluationInput, GenerationInput, GenerationResult, JudgeOutput


class ProviderError(RuntimeError):
    """A permanent provider or configuration failure."""


class TransientProviderError(ProviderError):
    """A retryable provider failure."""


class GeneratorProvider(Protocol):
    async def generate(self, request: GenerationInput) -> GenerationResult: ...


class JudgeProvider(Protocol):
    async def evaluate(self, request: EvaluationInput) -> JudgeOutput: ...
