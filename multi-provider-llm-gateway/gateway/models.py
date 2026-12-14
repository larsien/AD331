from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_serializer

Mode = Literal["LIVE", "MOCK"]


@dataclass(frozen=True)
class ModelSpec:
    provider: Literal["OpenAI", "Anthropic"]
    input_rate: Decimal
    output_rate: Decimal
    cache_read_rate: Decimal


MODELS = {
    "gpt-5.4-mini": ModelSpec("OpenAI", Decimal("0.75"), Decimal("4.50"), Decimal("0.075")),
    "claude-haiku-4-5-20251001": ModelSpec("Anthropic", Decimal("1"), Decimal("5"), Decimal("0.10")),
}


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    prompt: Annotated[str, StringConstraints(strip_whitespace=False, min_length=1, max_length=8000, pattern=r"\S")]
    model: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    temperature: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = 0.7


class Telemetry(BaseModel):
    ttft_ms: float | None
    tokens_per_second: float | None
    elapsed_ms: float
    prompt_tokens: int | None
    completion_tokens: int
    cost_usd: Decimal | None
    usage_status: Literal["estimated", "provider", "fixture"]

    @field_serializer("cost_usd", when_used="json")
    def serialize_cost(self, cost: Decimal | None) -> str | None:
        return f"{cost:.6f}" if cost is not None else None


class StreamChunk(BaseModel):
    kind: Literal["start", "delta", "usage", "final"]
    provider: Literal["OpenAI", "Anthropic"]
    model: str
    mode: Mode
    text: str = ""
    telemetry: Telemetry
