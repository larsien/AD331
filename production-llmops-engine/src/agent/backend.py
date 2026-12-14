import json
from dataclasses import dataclass
from time import perf_counter

import httpx
from openai import AsyncOpenAI

from src.cache.policy import CATALOG


@dataclass
class Generation:
    response: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    latency_ms: float = 0.0
    cost_usd: float | None = None
    cost_basis: str = "unavailable"


class Backend:
    def __init__(self, settings):
        self.settings = settings
        self.client = None
        if settings.provider_mode == "live":
            self.client = AsyncOpenAI(
                api_key=settings.openai_api_key.get_secret_value(), base_url=settings.openai_base_url,
                timeout=20, max_retries=0,
                http_client=httpx.AsyncClient(trust_env=False, timeout=20)
                if settings.llm_billing_mode == "local_ollama" else None,
            )

    async def close(self):
        if self.client is not None:
            await self.client.close()

    async def generate(self, message, critical_key, tool_result):
        started = perf_counter()
        if self.client is None:
            if tool_result:
                answer = json.dumps(tool_result)
            elif critical_key:
                answer = CATALOG[critical_key][1]
            else:
                answer = "I can help with the published operations catalog. Try an example query."
            return Generation(answer, latency_ms=(perf_counter() - started) * 1000)

        facts = CATALOG[critical_key][1] if critical_key else "\n".join(
            f"{key}: {answer}" for key, (_, answer) in CATALOG.items()
        )
        result = await self.client.chat.completions.create(
            model=self.settings.llm_model, temperature=0,
            messages=[
                {"role": "system", "content": (
                    "You are an operations assistant. Answer only using the supplied fictional "
                    "operations policy and tool data. Mark simulated tool data as mock. "
                    "Decline unsupported requests and never invent status or grant access.\n" + facts
                    + ("\nTool result: " + json.dumps(tool_result) if tool_result else "")
                )},
                {"role": "user", "content": message},
            ],
        )
        latency = (perf_counter() - started) * 1000
        answer = result.choices[0].message.content
        if not answer or result.choices[0].finish_reason != "stop":
            raise ValueError("Provider returned no complete response")
        usage = result.usage
        if self.settings.llm_billing_mode == "local_ollama":
            return Generation(
                answer, usage.prompt_tokens if usage else None,
                usage.completion_tokens if usage else None, usage.total_tokens if usage else None,
                latency, 0.0, "local_ollama",
            )
        if usage is None:
            return Generation(answer, latency_ms=latency)
        input_price = self.settings.llm_input_price_per_million
        output_price = self.settings.llm_output_price_per_million
        cost = None
        if input_price is not None and output_price is not None:
            cost = (usage.prompt_tokens * input_price + usage.completion_tokens * output_price) / 1e6
        return Generation(
            answer, usage.prompt_tokens, usage.completion_tokens, usage.total_tokens, latency, cost,
            "configured_pricing_estimate" if cost is not None else "unavailable",
        )
