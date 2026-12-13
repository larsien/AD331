import json
from copy import deepcopy

import httpx
from pydantic import ValidationError

from src.config import ROOT, Settings
from src.dataset import digest
from src.providers.base import ProviderError, TransientProviderError
from src.schemas import EvaluationInput, JudgeOutput

RUBRIC = ROOT / "prompts/judge_prompt.txt"
JUDGE_PREFERENCE = ("qwen2.5:7b", "qwen3:8b", "gemma4:e4b", "gemma3:4b", "llama3.2:3b", "qwen3:0.6b")


class OllamaJudgeProvider:
    def __init__(self, client: httpx.AsyncClient, model: str, model_digest: str, rubric: str):
        self.client = client
        self.model = model
        self.rubric = rubric
        self.schema = JudgeOutput.model_json_schema()
        self.metadata = {
            "provider": "ollama", "model": model, "digest": model_digest, "temperature": 0.0,
            "structured_output": "json_schema", "think": False, "num_predict": 768,
            "rubric_version": digest(rubric.encode()),
        }

    @classmethod
    async def create(cls, client: httpx.AsyncClient, settings: Settings):
        try:
            response = await client.get("/api/tags")
            response.raise_for_status()
            installed = {model["name"]: model["digest"] for model in response.json()["models"]}
        except (httpx.HTTPError, ValueError, KeyError) as error:
            raise ProviderError("Cannot read installed models from Ollama") from error
        model = settings.judge_model or next((m for m in JUDGE_PREFERENCE if m in installed), "")
        if not model:
            raise ProviderError("No suitable local judge. Install qwen3:0.6b or configure JUDGE_MODEL")
        if model not in installed:
            raise ProviderError(f"Ollama judge model is not installed: {model}")
        return cls(client, model, installed[model], RUBRIC.read_text())

    async def evaluate(self, request: EvaluationInput) -> JudgeOutput:
        payload = request.model_dump()
        payload["context"] = {str(i): chunk for i, chunk in enumerate(request.context)}
        schema = deepcopy(self.schema)
        indices = schema["$defs"]["ClaimAssessment"]["properties"]["evidence_indices"]
        if request.context:
            indices["items"]["enum"] = list(range(len(request.context)))
        else:
            indices["maxItems"] = 0
        try:
            response = await self.client.post("/api/chat", json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": self.rubric},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ],
                "stream": False, "think": False,
                "format": schema, "options": {"temperature": 0.0, "num_predict": 768},
            })
        except httpx.TransportError as error:
            raise TransientProviderError("Ollama connection failed or timed out") from error
        if response.status_code in (408, 429) or response.status_code >= 500:
            raise TransientProviderError(f"Ollama transient HTTP {response.status_code}")
        if not response.is_success:
            raise ProviderError(f"Ollama permanent HTTP {response.status_code}")
        try:
            output = JudgeOutput.model_validate_json(response.json()["message"]["content"])
            output.check_indices(request.context)
        except (ValidationError, ValueError, KeyError, TypeError) as error:
            raise TransientProviderError("Ollama returned invalid structured output") from error
        return output
