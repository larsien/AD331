"""Settings for the two-stage RAG pipeline (env-driven, Pydantic)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.schemas import ExecutionMode

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", populate_by_name=True
    )

    execution_mode: ExecutionMode = ExecutionMode.MOCK
    confidence_threshold: float = Field(0.55, ge=0.0, le=1.0)
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    chroma_dir: Path = Path("data/chroma")
    docs_dir: Path = Path("data/documents")
    k1: int = 20
    k2: int = 5
    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "qwen2.5:7b"
    llm_timeout_seconds: float = 60.0
    rewrite_timeout_seconds: float = 10.0
    web_search_provider: Literal["wikipedia", "duckduckgo"] = "wikipedia"
    web_timeout_seconds: float = 15.0
    web_max_retries: int = 2
    web_max_results: int = 3
    snippet_max_chars: int = 500
    chunk_size: int = 800
    chunk_overlap: int = 120

    def resolved_chroma_dir(self) -> Path:
        return (
            self.chroma_dir
            if self.chroma_dir.is_absolute()
            else PROJECT_ROOT / self.chroma_dir
        )

    def resolved_docs_dir(self) -> Path:
        return (
            self.docs_dir
            if self.docs_dir.is_absolute()
            else PROJECT_ROOT / self.docs_dir
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
