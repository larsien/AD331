"""Planners: deterministic mock model + configurable real LLM (env-driven).

Milestone concept — planner/graph separation: the LLM only *proposes* tool
calls. The graph (circuit breaker, HITL gate, executor, iteration bound)
decides what actually runs. A model swap therefore cannot bypass safety
controls — the core difference from an unrestricted ReAct loop, where the
model's raw output drives execution directly.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from .tools import TOOL_SPECS

KNOWN_SERVICES = ("auth-service", "billing-api")
_MEMORY_WORDS = ("what did you", "previous", "just check", "just do", "recap", "summarize")


def _mentioned_service(text: str) -> str | None:
    for svc in KNOWN_SERVICES:
        if svc in text or svc.split("-")[0] in text:
            return svc
    return None


def _summarize(results: list[dict]) -> str:
    parts = []
    for r in results:
        if "result" in r:
            parts.append(f"{r['tool']} -> {json.dumps(r['result'], sort_keys=True, default=str)}")
        else:
            parts.append(f"{r.get('tool')} -> {r.get('result')}")
    return "Completed: " + "; ".join(parts)


class MockPlanner:
    """Deterministic rule-based planner for tests and offline demos.

    Returns {"tool_calls": [{"name":..., "args": {...}}, ...]} to propose
    actions, or {"final_answer": str} when no (further) action is needed.
    """

    def __call__(self, state: dict) -> dict:
        # The latest user message (from checkpointed conversation history)
        # is authoritative; fall back to user_request for stateless calls.
        latest = self._latest_user_text(state)
        raw_text = latest or (state.get("user_request") or "")
        text = raw_text.lower()
        results: list[dict] = state.get("tool_results") or []
        turn_results = results[state.get("turn_result_start", 0):]

        # Personal facts are answered from conversation history BEFORE any
        # tool-result fallback, so stale results can never shadow them.
        name_answer = self._name_fact_answer(state, text)
        if name_answer is not None:
            return {"final_answer": name_answer}

        # Observation-based conditional: an "if error rate over X%" request
        # first observes metrics; only a breaching observation may propose
        # the conditional scale/transfer actions (next agent turn).
        followup = self._conditional_followup(raw_text, text, turn_results)
        if followup:
            return {"tool_calls": followup}

        # Same-turn finalize: this request already produced results, so
        # summarize them instead of re-proposing the same actions.
        if turn_results:
            return {"final_answer": _summarize(turn_results)}

        # Memory question about earlier turns -> answer from checkpointed results.
        if results and any(w in text for w in _MEMORY_WORDS):
            last = results[-1]
            return {"final_answer": "From earlier in this session: " + _summarize([last])}

        calls = self._propose(text)
        if calls:
            return {"tool_calls": calls}
        if state.get("last_error"):
            return {"final_answer": f"Tool execution failed: {state['last_error']}"}
        if results and self._refers_to_previous(text):
            return {"final_answer": "From earlier in this session: " + _summarize([results[-1]])}
        return {
            "final_answer": (
                "I don't have a simulated tool for that request. "
                "Try asking for service metrics, a balance check, "
                "scaling auth-service, or a vendor wire transfer."
            )
        }

    @staticmethod
    def _message_role_content(message: Any) -> tuple[str, str]:
        if isinstance(message, dict):
            return str(message.get("role", "")), str(message.get("content", ""))
        return str(getattr(message, "type", "")), str(getattr(message, "content", ""))

    def _latest_user_text(self, state: dict) -> str:
        for message in reversed(state.get("messages") or []):
            role, content = self._message_role_content(message)
            if role in ("user", "human"):
                return content
        return ""

    @staticmethod
    def _normalize(text: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", text.lower())).strip()

    _NAME_SET_RE = re.compile(r"\bmy name is ([a-z][a-z'-]*)")
    _NAME_QUERY_RE = re.compile(
        r"what(?:'s| is) my name|what was my name|who am i"
        r"|do you (?:know|remember) my name|remember my name"
    )

    def _known_name(self, state: dict) -> str | None:
        for message in reversed(state.get("messages") or []):
            role, content = self._message_role_content(message)
            if role not in ("user", "human"):
                continue
            m = self._NAME_SET_RE.search(self._normalize(content))
            if m:
                return m.group(1).capitalize()
        return None

    def _name_fact_answer(self, state: dict, text: str) -> str | None:
        normalized = self._normalize(text)
        if self._NAME_QUERY_RE.search(normalized):
            name = self._known_name(state)
            return f"Your name is {name}." if name else "You haven't told me your name yet in this conversation."
        m = self._NAME_SET_RE.search(normalized)
        if m:
            return f"Nice to meet you, {m.group(1).capitalize()}. I'll remember your name."
        return None

    @staticmethod
    def _refers_to_previous(text: str) -> bool:
        return bool(re.search(
            r"\b(earlier|previously|before|just now)\b"
            r"|\bjust (?:check|show|do)\b|\bthat (?:result|check|metric)",
            text,
        ))

    @staticmethod
    def _payee(raw_text: str, text: str) -> str:
        m = re.search(r"(Vendor\s*V-\d+)", raw_text, re.IGNORECASE)
        if m:
            return m.group(1)
        return "vendor" if "vendor" in text else "payee"

    @staticmethod
    def _replicas(text: str, default: int = 3) -> int:
        m = re.search(r"replicas?\s+to\s+(\d+)", text) or re.search(r"(\d+)\s*replica", text)
        return int(m.group(1)) if m else default

    def _conditional_followup(
        self, raw_text: str, text: str, turn_results: list[dict]
    ) -> list[dict[str, Any]] | None:
        if "error rate" not in text or not turn_results:
            return None
        metrics = next(
            (r for r in turn_results if r.get("tool") == "query_service_metrics"), None
        )
        if metrics is None:
            return None
        if any(r.get("tool") in ("scale_kubernetes_cluster", "execute_wire_transfer")
               for r in turn_results):
            return None  # conditional actions already taken this request
        result = metrics.get("result") or {}
        error_rate = result.get("error_rate_percent")
        m = re.search(r"over\s+([\d.]+)\s*%", text)
        threshold = float(m.group(1)) if m else 5.0
        if error_rate is None or float(error_rate) <= threshold:
            return None  # condition not met on observed metrics: do not act
        svc = result.get("service_name") or _mentioned_service(text) or "auth-service"
        calls: list[dict[str, Any]] = []
        if "scale" in text:
            calls.append({
                "name": "scale_kubernetes_cluster",
                "args": {"service_name": svc, "replicas": self._replicas(text, default=10)},
            })
        if "transfer" in text or "wire" in text:
            calls.append({"name": "check_billing_balance",
                          "args": {"account_id": "ops-main"}})
            am = re.search(r"\$\s*([\d,]+(?:\.\d+)?)", text)
            amount = float(am.group(1).replace(",", "")) if am else 1500.0
            calls.append({
                "name": "execute_wire_transfer",
                "args": {"amount": amount, "payee": self._payee(raw_text, text),
                         "currency": "USD", "account_id": "ops-main"},
            })
        return calls or None

    def _propose(self, text: str) -> list[dict[str, Any]]:
        calls: list[dict[str, Any]] = []
        wants_wire = "wire" in text or "transfer" in text
        wants_scale = "scale" in text

        # Conditional requests observe first; _conditional_followup decides
        # on the observed metrics whether scale/transfer may be proposed.
        if "error rate" in text and wants_scale and "if" in text:
            svc = _mentioned_service(text) or "auth-service"
            return [{"name": "query_service_metrics", "args": {"service_name": svc}}]

        if wants_scale:
            svc = _mentioned_service(text) or "auth-service"
            replicas = self._replicas(text)
            calls.append({"name": "query_service_metrics", "args": {"service_name": svc}})
            calls.append({
                "name": "scale_kubernetes_cluster",
                "args": {"service_name": svc, "replicas": replicas},
            })
        elif any(w in text for w in ("metrics", "health", "error rate")):
            svc = _mentioned_service(text)
            if svc:
                calls.append({"name": "query_service_metrics", "args": {"service_name": svc}})

        if wants_wire:
            calls.append({"name": "check_billing_balance", "args": {"account_id": "ops-main"}})
            m = re.search(r"\$\s*([\d,]+(?:\.\d+)?)", text) or re.search(
                r"(?:wire|transfer)[^0-9$]*\$?\s*([\d,]+(?:\.\d+)?)", text
            )
            amount = float(m.group(1).replace(",", "")) if m else 1500.0
            vm = re.search(r"vendor\s*(v-\d+)", text)
            payee = f"Vendor {vm.group(1).upper()}" if vm else ("vendor" if "vendor" in text else "payee")
            calls.append({
                "name": "execute_wire_transfer",
                "args": {"amount": amount, "payee": payee, "currency": "USD",
                         "account_id": "ops-main"},
            })
        elif "balance" in text:
            calls.append({"name": "check_billing_balance", "args": {"account_id": "ops-main"}})

        return calls


class OpenAICompatiblePlanner:
    """Real-LLM planner over any OpenAI-compatible chat API (env-configured).

    Only proposes tool calls; the graph enforces all safety controls.
    """

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 60.0) -> None:
        import httpx  # local import: mock mode must work without network/deps issues

        self._client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self._api_key = api_key
        self.model = model

    def __call__(self, state: dict) -> dict:
        tools = [
            {
                "type": "function",
                "function": {
                    "name": spec["name"],
                    "description": spec["description"],
                    "parameters": {
                        "type": "object",
                        "properties": {
                            k: {"type": "string" if "str" in v else "number"}
                            for k, v in spec["parameters"].items()
                        },
                    },
                },
            }
            for spec in TOOL_SPECS.values()
        ]
        messages = [
            {"role": "system", "content": "You plan simulated tool calls. Propose calls or answer. Never claim to have executed anything."}
        ] + [
            {"role": m.get("role", "user"), "content": str(m.get("content", ""))}
            for m in state.get("messages", [])
        ]
        resp = self._client.post(
            "/chat/completions",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": self.model, "messages": messages, "tools": tools,
                  "tool_choice": "auto", "temperature": 0.0},
        )
        resp.raise_for_status()
        message = resp.json()["choices"][0]["message"]
        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            return {"tool_calls": [
                {"name": tc["function"]["name"],
                 "args": json.loads(tc["function"].get("arguments") or "{}")}
                for tc in tool_calls
            ]}
        return {"final_answer": message.get("content") or ""}


def planner_from_env():
    """AGENT_LLM_PROVIDER=mock (default) | openai-compatible."""
    provider = os.getenv("AGENT_LLM_PROVIDER", "mock").strip().lower()
    if provider in ("openai", "openai-compatible", "http"):
        return OpenAICompatiblePlanner(
            base_url=os.getenv("AGENT_LLM_BASE_URL", "https://api.openai.com/v1"),
            api_key=os.getenv("AGENT_LLM_API_KEY") or os.getenv("OPENAI_API_KEY", ""),
            model=os.getenv("AGENT_LLM_MODEL", "gpt-4o-mini"),
        )
    return MockPlanner()
