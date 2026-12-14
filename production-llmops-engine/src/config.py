from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    provider_mode: str = Field("mock", pattern="^(mock|live)$")
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4.1-mini"
    llm_billing_mode: Literal["external_api", "local_ollama"] = "external_api"
    llm_input_price_per_million: float | None = Field(None, ge=0, allow_inf_nan=False)
    llm_output_price_per_million: float | None = Field(None, ge=0, allow_inf_nan=False)
    redis_url: str = "redis://localhost:6379/0"
    cache_namespace: str = Field("ops", pattern=r"^[a-zA-Z0-9_-]+$", max_length=48)
    semantic_cache_threshold: float = Field(0.95, ge=0.95, le=1)
    cache_ttl_seconds: int = Field(86400, gt=0)
    hnsw_m: int = Field(16, ge=2, le=128)
    hnsw_ef_construction: int = Field(200, ge=2, le=4096)
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    embedding_threads: int = Field(2, ge=1, le=32)
    prompt_version: str = "1"
    knowledge_base_version: str = "1"
    otlp_traces_endpoint: str = ""
    phoenix_internal_url: str = ""
    phoenix_public_url: str = ""
    phoenix_project: str = "production-llmops-engine"

    @model_validator(mode="after")
    def validate_provider(self):
        if self.provider_mode == "live" and (
            self.openai_api_key is None or not self.openai_api_key.get_secret_value()
        ):
            raise ValueError("OPENAI_API_KEY is required in live mode")
        if self.llm_billing_mode == "local_ollama":
            endpoint = urlsplit(self.openai_base_url)
            if self.provider_mode != "live" or endpoint.scheme not in {"http", "https"} or endpoint.hostname not in {
                "localhost", "127.0.0.1", "::1", "host.docker.internal",
            }:
                raise ValueError("Local Ollama billing requires a local live OpenAI-compatible endpoint")
        return self
