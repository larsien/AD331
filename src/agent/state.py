"""Typed agent state and tool-call fingerprinting.

Milestone concept — explicit typed state: every node reads/writes the same
``AgentState`` schema, so execution is inspectable from any checkpoint
snapshot instead of being hidden inside a model's context window.
"""

from __future__ import annotations

import hashlib
import json
import operator
from typing import Annotated, Any, TypedDict

MAX_ITERATIONS = 6


class ToolCall(TypedDict):
    name: str
    args: dict[str, Any]
    call_id: str
    fingerprint: str
    sensitive: bool
    risk: str


class AgentState(TypedDict, total=False):
    # Append-only conversation memory (accumulates across turns).
    messages: Annotated[list[dict], operator.add]
    thread_id: str
    user_request: str
    # Per-user-request reasoning counter; hard bound enforced by agent_node.
    iteration: int
    max_iterations: int
    # Index (into tool_results) where the current turn's results begin.
    turn_result_start: int
    # Work queue produced by agent_node, drained one call at a time.
    # Overwrite reducer: nodes always return a fresh list.
    pending_tool_calls: list[ToolCall]
    tool_results: Annotated[list[dict], operator.add]
    # Fingerprints already executed in THIS user request (idempotency ledger).
    executed_fingerprints: list[str]
    # Consecutive-proposal duplicate detection across agent_node entries.
    proposed_fingerprint: str | None
    last_proposed_fingerprint: str | None
    consecutive_failures: int
    circuit_failure_threshold: int
    last_error: str | None
    fail_tools: bool
    fail_tool_name: str | None
    circuit_tripped: bool
    abort_reason: str | None
    approval: dict | None
    needs_approval: bool
    status: str
    active_node: str
    execution_history: Annotated[list[str], operator.add]
    final_answer: str | None


def normalize_args(value: Any) -> Any:
    """Canonicalize tool args so semantically identical calls hash equally.

    Dict key order is handled by json sort_keys; here we normalize values:
    strings are stripped, numeric strings become numbers, and integral
    floats become ints (1500.0 == 1500). Booleans pass through untouched.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, dict):
        return {str(k): normalize_args(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize_args(v) for v in value]
    if isinstance(value, float):
        return int(value) if value.is_integer() else value
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            pass
        try:
            number = float(text)
        except ValueError:
            return text
        return int(number) if number.is_integer() else number
    return value


def canonical_fingerprint(tool_name: str, args: dict[str, Any]) -> str:
    """SHA-256 over canonical JSON of {tool, normalized args}, sorted keys."""
    payload = json.dumps(
        {"tool": tool_name, "args": normalize_args(args)},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def make_tool_call(
    name: str,
    args: dict[str, Any],
    *,
    sensitive: bool,
    risk: str,
    call_id: str,
) -> ToolCall:
    return {
        "name": name,
        "args": dict(args),
        "call_id": call_id,
        "fingerprint": canonical_fingerprint(name, args),
        "sensitive": sensitive,
        "risk": risk,
    }
