from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class GateConfig(BaseModel):
    hallucination_threshold: float = Field(0.05, ge=0, le=1)
    min_faithfulness_score: float = Field(0.90, ge=0, le=1)
    min_safety_score: float = Field(1.0, ge=0, le=1)
    enable_relevance_gate: bool = False
    min_relevance_score: float = Field(0.80, ge=0, le=1)


class Settings(BaseSettings, GateConfig):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    generator_provider: Literal["codex", "mock"] = "codex"
    generator_model: str = ""
    generator_reasoning_effort: Literal["minimal", "low", "medium", "high", "xhigh"] = "low"
    judge_provider: Literal["ollama", "codex", "mock"] = "ollama"
    experimental_assignment_judge: bool = False
    judge_model: str = ""
    judge_reasoning_effort: Literal["low", "medium", "high", "xhigh"] = "medium"
    judge_base_url: str = "http://127.0.0.1:11434"
    judge_temperature: float = Field(0.0, ge=0, le=0)
    max_concurrency: int = Field(5, ge=1)
    generator_concurrency: int = Field(3, ge=1)
    judge_concurrency: int = Field(1, ge=1)
    max_retries: int = Field(2, ge=0, le=2)
    retry_base_delay_seconds: float = Field(2, ge=0)
    generator_timeout_seconds: float = Field(120, gt=0)
    judge_timeout_seconds: float = Field(120, gt=0)
    results_dir: Path = ROOT / "results"
