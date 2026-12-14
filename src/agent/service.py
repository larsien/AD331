"""Thread-scoped service layer over the graph.

Milestone concept — checkpoint protocol: one ``thread_id`` = one
checkpointed conversation. State (messages, pending queue, executed
ledger) is persisted per thread by the checkpointer, so a turn interrupted
for approval resumes at the exact gate with the exact pending call.
Different threads never share checkpoint state (no cross-session leakage);
the simulated infra world is intentionally shared, like real infrastructure.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from langgraph.types import Command

from .graph import build_graph
from .planner import planner_from_env
from .state import MAX_ITERATIONS
from .tools import ToolRegistry


@dataclass
class TurnResult:
    thread_id: str
    status: str
    final_answer: str | None = None
    pending_approval: dict | None = None
    execution_history: list[str] = field(default_factory=list)
    iteration: int = 0
    state: dict = field(default_factory=dict)
    notice: str | None = None


def _interrupt_payloads_from_result(result: Any) -> list[dict]:
    """Extract interrupt payloads from a v2 GraphOutput or classic dict."""
    interrupts = getattr(result, "interrupts", None)
    if interrupts is None and isinstance(result, dict):
        interrupts = result.get("__interrupt__") or []
    payloads = []
    for intr in interrupts or []:
        value = getattr(intr, "value", intr)
        if isinstance(value, dict):
            payloads.append(value)
    return payloads


def _pending_from_snapshot(snapshot: Any) -> dict | None:
    for task in getattr(snapshot, "tasks", []) or []:
        for intr in getattr(task, "interrupts", []) or []:
            value = getattr(intr, "value", intr)
            if isinstance(value, dict):
                return value
    return None


class AgentService:
    def __init__(
        self,
        planner: Any = None,
        registry: ToolRegistry | None = None,
        *,
        checkpointer: Any = None,
        checkpoint_db: str | None = None,
        max_iterations: int = MAX_ITERATIONS,
        circuit_failure_threshold: int = 1,
    ) -> None:
        self.registry = registry or ToolRegistry()
        self.planner = planner or planner_from_env()
        self.max_iterations = max_iterations
        self.circuit_failure_threshold = circuit_failure_threshold
        self.checkpointer_kind = "memory"
        if checkpointer is None:
            path = checkpoint_db or os.getenv("AGENT_CHECKPOINT_DB") or "agent_checkpoints.sqlite"
            checkpointer = self._sqlite_checkpointer(path)
        self.graph = build_graph(
            self.planner,
            self.registry,
            checkpointer=checkpointer,
            max_iterations=max_iterations,
            circuit_failure_threshold=circuit_failure_threshold,
        )
        self._fail_flags: dict[str, tuple[bool, str | None]] = {}

    def _sqlite_checkpointer(self, path: str):
        try:
            import sqlite3

            from langgraph.checkpoint.sqlite import SqliteSaver

            conn = sqlite3.connect(path, check_same_thread=False)
            saver = SqliteSaver(conn)
            self.checkpointer_kind = f"sqlite:{path}"
            return saver
        except Exception:
            from langgraph.checkpoint.memory import MemorySaver

            self.checkpointer_kind = "memory (sqlite unavailable)"
            return MemorySaver()

    # -- helpers ------------------------------------------------------------------
    def _config(self, thread_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id}}

    def snapshot(self, thread_id: str) -> dict:
        snap = self.graph.get_state(self._config(thread_id))
        return {
            "values": dict(snap.values),
            "next": list(snap.next),
            "pending_approval": _pending_from_snapshot(snap),
        }

    def get_state_json(self, thread_id: str) -> str:
        snap = self.snapshot(thread_id)
        return json.dumps(
            {"next_nodes": snap["next"], "pending_approval": snap["pending_approval"],
             "state": snap["values"]},
            indent=2, sort_keys=True, default=str,
        )

    def _is_awaiting(self, snap: dict) -> bool:
        return bool(
            snap["pending_approval"]
            or (snap["values"].get("needs_approval") and "human_approval_gate" in snap["next"])
        )

    def _turn(self, thread_id: str, result: Any) -> TurnResult:
        snap = self.snapshot(thread_id)
        values = snap["values"]
        payloads = _interrupt_payloads_from_result(result)
        return TurnResult(
            thread_id=thread_id,
            status=str(values.get("status", "unknown")),
            final_answer=values.get("final_answer"),
            pending_approval=payloads[0] if payloads else snap["pending_approval"],
            execution_history=list(values.get("execution_history") or []),
            iteration=int(values.get("iteration", 0)),
            state=values,
        )

    def _no_pending_turn(self, thread_id: str, status: str, notice: str) -> TurnResult:
        snap = self.snapshot(thread_id)
        values = snap["values"]
        return TurnResult(
            thread_id=thread_id,
            status=status,
            final_answer=values.get("final_answer"),
            execution_history=list(values.get("execution_history") or []),
            iteration=int(values.get("iteration", 0)),
            state=values,
            notice=notice,
        )

    # -- public API ---------------------------------------------------------------
    def send_message(self, thread_id: str, text: str) -> TurnResult:
        """Start a new user request on a thread (blocked while approval pending)."""
        snap = self.snapshot(thread_id)
        if self._is_awaiting(snap):
            turn = self._no_pending_turn(
                thread_id, "awaiting_approval",
                "A sensitive action is awaiting approval; approve or reject it before sending a new message.",
            )
            turn.pending_approval = snap["pending_approval"]
            return turn
        fail, fail_tool = self._fail_flags.get(thread_id, (False, None))
        values = snap["values"]
        result = self.graph.invoke(
            {
                "messages": [{"role": "user", "content": text}],
                "user_request": text,
                "thread_id": thread_id,
                "iteration": 0,
                "max_iterations": self.max_iterations,
                "turn_result_start": len(values.get("tool_results") or []),
                "status": "running",
                "final_answer": None,
                "pending_tool_calls": [],
                "executed_fingerprints": [],
                "proposed_fingerprint": None,
                "last_proposed_fingerprint": None,
                "consecutive_failures": 0,
                "circuit_failure_threshold": self.circuit_failure_threshold,
                "last_error": None,
                "circuit_tripped": False,
                "abort_reason": None,
                "approval": None,
                "needs_approval": False,
                "fail_tools": fail,
                "fail_tool_name": fail_tool,
            },
            self._config(thread_id),
            version="v2",
        )
        return self._turn(thread_id, result)

    def resume_approval(self, thread_id: str, decision: str, fingerprint: str) -> TurnResult:
        """Resume the pending interrupt exactly once with an exact fingerprint."""
        snap = self.snapshot(thread_id)
        pending = snap["pending_approval"]
        if not self._is_awaiting(snap) or pending is None:
            return self._no_pending_turn(
                thread_id, "no_pending_approval",
                "No pending approval for this thread — stale or duplicate submission ignored.",
            )
        if fingerprint != pending.get("fingerprint"):
            turn = self._no_pending_turn(
                thread_id, "stale_approval_rejected",
                "Stale approval: fingerprint does not match the pending call — ignored; still awaiting the correct approval.",
            )
            turn.pending_approval = pending
            return turn
        result = self.graph.invoke(
            Command(resume={"decision": decision, "fingerprint": fingerprint}),
            self._config(thread_id),
            version="v2",
        )
        return self._turn(thread_id, result)

    def set_failing_toggle(
        self, thread_id: str, enabled: bool, tool_name: str | None = None
    ) -> None:
        """Circuit-breaker demo toggle; applies to this thread's executor."""
        self._fail_flags[thread_id] = (enabled, tool_name)
        try:
            self.graph.update_state(
                self._config(thread_id),
                {"fail_tools": enabled, "fail_tool_name": tool_name},
            )
        except Exception:
            pass  # thread may not exist yet; send_message applies the flag
