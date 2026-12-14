import json
from collections.abc import Callable
from typing import TypeVar

import httpx
from pydantic import BaseModel

Artifact = TypeVar("Artifact", bound=BaseModel)
Complete = Callable[[str, dict, type[Artifact]], Artifact]


class ModelError(RuntimeError):
    pass


def openai_completion(api_key: str, model: str) -> Complete:
    def complete(instructions: str, data: dict, schema: type[Artifact]) -> Artifact:
        try:
            response = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "store": False,
                    "max_completion_tokens": 6000,
                    "messages": [
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": json.dumps({
                            "schema": schema.model_json_schema(), "data": data,
                        })},
                    ],
                    "response_format": {"type": "json_object"},
                },
                timeout=45,
            )
            response.raise_for_status()
            choice = response.json()["choices"][0]
            if choice["finish_reason"] != "stop" or choice["message"].get("refusal"):
                raise ModelError("The model refused the request or returned incomplete output.")
            return schema.model_validate_json(choice["message"]["content"])
        except httpx.HTTPStatusError as exc:
            raise ModelError(f"OpenAI returned HTTP {exc.response.status_code}.") from exc
        except (httpx.RequestError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelError("The model request failed or returned an invalid artifact.") from exc

    return complete


def ollama_completion(base_url: str, model: str) -> Complete:
    def complete(instructions: str, data: dict, schema: type[Artifact]) -> Artifact:
        try:
            response = httpx.post(
                f"{base_url.rstrip('/')}/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "think": False,
                    "format": "json",
                    "options": {"temperature": 0, "num_predict": 5000, "num_ctx": 16384},
                    "messages": [
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": json.dumps({
                            "schema": schema.model_json_schema(), "data": data,
                        })},
                    ],
                },
                timeout=120,
            )
            response.raise_for_status()
            return schema.model_validate_json(response.json()["message"]["content"])
        except httpx.TimeoutException as exc:
            raise ModelError(f"Ollama timed out while generating an artifact using {model}.") from exc
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
            raise ModelError(f"Ollama could not produce a valid artifact using {model}.") from exc

    return complete
