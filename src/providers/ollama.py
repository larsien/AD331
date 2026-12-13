import json
from copy import deepcopy

import httpx
from pydantic import ValidationError

from src.config import ROOT, Settings
from src.dataset import digest
from src.providers.base import InvalidJudgeOutput, ProviderError, TransientProviderError
from src.schemas import EvaluationInput, JudgeIssue, JudgeOutput

RUBRIC = ROOT / "prompts/judge_prompt.txt"
JUDGE_PREFERENCE = ("gemma4:e4b", "qwen3:8b", "qwen2.5:7b", "gemma3:4b", "llama3.2:3b", "qwen3:0.6b")


class OllamaJudgeProvider:
    def __init__(self, client: httpx.AsyncClient, model: str, model_digest: str, rubric: str):
        self.client = client
        self.model = model
        self.rubric = rubric
        self.schema = JudgeOutput.model_json_schema()
        self.metadata = {
            "provider": "ollama", "model": model, "digest": model_digest, "temperature": 0.0,
            "structured_output": "json_schema", "output_schema_version": 2, "think": False, "num_predict": 768,
            "rubric_version": digest(rubric.encode()),
        }

    @classmethod
    async def create(cls, client: httpx.AsyncClient, settings: Settings):
        try:
            response = await client.get("/api/tags")
            response.raise_for_status()
            installed = {model["name"]: model["digest"] for model in response.json()["models"]}
        except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError) as error:
            raise ProviderError("Cannot read installed models from Ollama") from error
        model = settings.judge_model or next((m for m in JUDGE_PREFERENCE if m in installed), "")
        if not model:
            raise ProviderError("No suitable local judge. Install qwen3:0.6b or configure JUDGE_MODEL")
        if model not in installed:
            raise ProviderError(f"Ollama judge model is not installed: {model}")
        try:
            rubric = RUBRIC.read_text()
        except (OSError, UnicodeError) as error:
            raise ProviderError("Cannot read the judge rubric") from error
        return cls(client, model, installed[model], rubric)

    async def evaluate(self, request: EvaluationInput, *, validation_feedback: str = "") -> JudgeOutput:
        payload = request.model_dump()
        payload["context"] = {str(i): chunk for i, chunk in enumerate(request.context)}
        schema = deepcopy(self.schema)
        items = schema["properties"]["claims"]["items"]
        # Verdict literals keep these alternatives exclusive without OpenAPI's discriminator.
        items.pop("discriminator")
        items["anyOf"] = items.pop("oneOf")
        if request.context:
            schema["$defs"]["EvidenceReference"]["properties"]["chunk_index"]["enum"] = list(
                range(len(request.context))
            )
        else:
            schema["properties"]["claims"]["items"] = {"$ref": "#/$defs/UnsupportedClaim"}
        rubric = self.rubric
        if validation_feedback:
            rubric += "\n\nThe previous result failed validation. Return a complete replacement. Correct: " + validation_feedback
        try:
            response = await self.client.post("/api/chat", json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": rubric},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ],
                "stream": False, "think": False,
                "format": schema, "options": {"temperature": 0.0, "num_predict": 768},
            })
        except (httpx.TransportError, OSError) as error:
            raise TransientProviderError("Ollama connection failed or timed out") from error
        if response.status_code in (408, 429) or response.status_code >= 500:
            raise TransientProviderError(f"Ollama transient HTTP {response.status_code}")
        if not response.is_success:
            raise ProviderError(f"Ollama permanent HTTP {response.status_code}")
        try:
            content = response.json()["message"]["content"]
        except (ValueError, KeyError, TypeError) as error:
            raise InvalidJudgeOutput([
                JudgeIssue(location="message.content", message="Ollama response has no valid message envelope"),
            ]) from error
        if not isinstance(content, str):
            raise InvalidJudgeOutput([
                JudgeIssue(location="message.content", message="Expected a JSON string"),
            ])
        try:
            return JudgeOutput.model_validate_json(content, context=request)
        except ValidationError as error:
            raise InvalidJudgeOutput.from_validation(error) from error
