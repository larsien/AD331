"""Deterministic LangGraph: agent -> circuit breaker -> HITL gate -> executor.

Milestone concept — graph-controlled execution: control flow (iteration
bound, duplicate detection, approval, circuit breaking) lives in graph
nodes/edges and checkpointed state, NOT in the model's prompt. The LLM
proposes; the graph disposes. Compare an unrestricted ReAct loop, where
Thought/Action/Observation cycles continue until the model decides to
stop — no hard iteration bound, no mandatory approval point, and no
idempotency ledger enforced outside the prompt.
"""

from __future__ import annotations

from typing import Any, Callable

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .state import MAX_ITERATIONS, AgentState, make_tool_call
from .tools import ToolExecutionError, ToolRegistry


def build_nodes(
    planner: Callable[[dict], dict],
    registry: ToolRegistry,
    *,
    max_iterations: int = MAX_ITERATIONS,
    circuit_failure_threshold: int = 3,
) -> dict[str, Callable[[AgentState], dict]]:
    """Node callables, exposed for unit auditing (no input-state mutation)."""

    def agent_node(state: AgentState) -> dict:
        history = ["agent_node"]
        if state.get("iteration", 0) >= max_iterations:
            return {
                "status": "error_max_iterations",
                "active_node": "agent_node",
                "execution_history": history,
            }
        try:
            plan = planner(dict(state))
        except Exception as exc:  # planner/network failure -> error_node
            return {
                "status": "planner_error",
                "last_error": str(exc),
                "active_node": "agent_node",
                "execution_history": history,
            }
        iteration = state.get("iteration", 0) + 1
        raw_calls = plan.get("tool_calls") or []
        if not raw_calls:
            return {
                "iteration": iteration,
                "status": "complete",
                "final_answer": plan.get("final_answer") or "",
                "pending_tool_calls": [],
                "needs_approval": False,
                "active_node": "agent_node",
                "execution_history": history,
            }
        tool_calls = [
            make_tool_call(
                c["name"],
                dict(c["args"]),
                sensitive=registry.is_sensitive(c["name"]),
                risk=registry.spec(c["name"])["risk"],
                call_id=f"call-{iteration}-{i}",
            )
            for i, c in enumerate(raw_calls)
        ]
        return {
            "iteration": iteration,
            "status": "running",
            "final_answer": None,
            "pending_tool_calls": tool_calls,
            "proposed_fingerprint": tool_calls[0]["fingerprint"],
            "last_proposed_fingerprint": state.get("proposed_fingerprint"),
            "needs_approval": False,
            "active_node": "agent_node",
            "execution_history": history,
        }

    def circuit_breaker_node(state: AgentState) -> dict:
        history = ["circuit_breaker_node"]
        pending = state.get("pending_tool_calls") or []
        trip_reason: str | None = None
        proposed = state.get("proposed_fingerprint")
        if pending and proposed and proposed == state.get("last_proposed_fingerprint"):
            trip_reason = "duplicate_call"
        elif state.get("consecutive_failures", 0) >= circuit_failure_threshold:
            trip_reason = "circuit_failure"
        update: dict[str, Any] = {
            "active_node": "circuit_breaker_node",
            "execution_history": history,
        }
        if trip_reason:
            update.update({"circuit_tripped": True, "abort_reason": trip_reason})
        else:
            # Flag the upcoming gate pause so snapshots show needs_approval
            # while the graph is interrupted (interrupt updates are not
            # persisted until the node resumes).
            update["needs_approval"] = bool(pending and pending[0]["sensitive"])
        return update

    def human_approval_gate(state: AgentState) -> dict:
        pending = state.get("pending_tool_calls") or []
        if not pending:
            return {"active_node": "human_approval_gate",
                    "execution_history": ["human_approval_gate"]}
        current = pending[0]
        # IMPORTANT: no state mutation before interrupt() — on resume this
        # node restarts from the top, so anything above would double-apply.
        decision = interrupt({
            "type": "approval_request",
            "tool": current["name"],
            "args": current["args"],
            "risk": current["risk"],
            "fingerprint": current["fingerprint"],
            "call_id": current["call_id"],
            "queue_remaining": len(pending) - 1,
        })
        action = decision.get("decision", "reject") if isinstance(decision, dict) else "reject"
        submitted_fp = decision.get("fingerprint") if isinstance(decision, dict) else None
        if action == "approve" and submitted_fp != current["fingerprint"]:
            # Stale/mismatched approval authorizes nothing: abort the turn.
            return {
                "approval": {"decision": "stale", "fingerprint": submitted_fp},
                "abort_reason": "stale_approval",
                "pending_tool_calls": [],
                "needs_approval": False,
                "status": "running",
                "active_node": "human_approval_gate",
                "execution_history": ["human_approval_gate"],
            }
        if action == "approve":
            return {
                "approval": {"decision": "approve", "fingerprint": current["fingerprint"]},
                "status": "approved",
                "needs_approval": True,
                "active_node": "human_approval_gate",
                "execution_history": ["human_approval_gate"],
            }
        # Reject terminates the whole operation: clear the queue so no
        # further sensitive call can trigger another approval prompt.
        return {
            "approval": {"decision": "reject", "fingerprint": current["fingerprint"]},
            "abort_reason": "rejected",
            "pending_tool_calls": [],
            "status": "running",
            "needs_approval": False,
            "active_node": "human_approval_gate",
            "execution_history": ["human_approval_gate"],
        }

    def tool_executor_node(state: AgentState) -> dict:
        history = ["tool_executor_node"]
        pending = state.get("pending_tool_calls") or []
        if not pending:
            return {"active_node": "tool_executor_node", "execution_history": history}
        current = pending[0]
        fingerprint = current["fingerprint"]
        remaining = list(pending[1:])  # fresh list; never mutate input state
        if fingerprint in (state.get("executed_fingerprints") or []):
            return {
                "pending_tool_calls": remaining,
                "tool_results": [{
                    "tool": current["name"], "args": current["args"],
                    "fingerprint": fingerprint,
                    "result": "duplicate_skipped_cached", "cached": True,
                }],
                "status": "running",
                "needs_approval": False,
                "active_node": "tool_executor_node",
                "execution_history": history,
            }
        try:
            result = registry.execute(
                current["name"],
                dict(current["args"]),
                fail=bool(state.get("fail_tools")),
                fail_tool_name=state.get("fail_tool_name"),
            )
        except ToolExecutionError as exc:
            return {
                "pending_tool_calls": remaining,
                "consecutive_failures": state.get("consecutive_failures", 0) + 1,
                "last_error": str(exc),
                "status": "running",
                "needs_approval": False,
                "active_node": "tool_executor_node",
                "execution_history": history,
            }
        return {
            "pending_tool_calls": remaining,
            "tool_results": [{
                "tool": current["name"], "args": current["args"],
                "fingerprint": fingerprint, "result": result,
            }],
            "executed_fingerprints": list(state.get("executed_fingerprints") or []) + [fingerprint],
            "consecutive_failures": 0,
            "last_error": None,
            "status": "running",
            "needs_approval": False,
            "active_node": "tool_executor_node",
            "execution_history": history,
        }

    def abort_recovery_node(state: AgentState) -> dict:
        reason = state.get("abort_reason") or "aborted"
        status = {
            "duplicate_call": "aborted_duplicate",
            "circuit_failure": "aborted_circuit",
            "stale_approval": "aborted_stale_approval",
            "rejected": "rejected",
        }.get(reason, "aborted")
        return {
            "status": status,
            "final_answer": (
                f"Operation terminated safely ({reason}). "
                "No further tool execution was performed for this request."
            ),
            "pending_tool_calls": [],
            "needs_approval": False,
            "active_node": "abort_recovery_node",
            "execution_history": ["abort_recovery_node"],
        }

    def error_node(state: AgentState) -> dict:
        status = state.get("status", "error")
        if state.get("abort_reason") == "duplicate_call":
            message = (
                "Stopped: duplicate tool call detected — identical SHA-256 "
                "fingerprint proposed consecutively. Terminated safely "
                "without re-execution."
            )
        elif status == "error_max_iterations":
            message = (
                f"Stopped: hard maximum of {max_iterations} reasoning iterations "
                "per user request reached. No further tool calls were executed."
            )
        else:
            message = f"Stopped with error ({status}): {state.get('last_error') or 'unknown error'}"
        return {
            "status": "error",
            "final_answer": message,
            "pending_tool_calls": [],
            "needs_approval": False,
            "active_node": "error_node",
            "execution_history": ["error_node"],
        }

    return {
        "agent_node": agent_node,
        "circuit_breaker_node": circuit_breaker_node,
        "human_approval_gate": human_approval_gate,
        "tool_executor_node": tool_executor_node,
        "abort_recovery_node": abort_recovery_node,
        "error_node": error_node,
    }


def _route_after_agent(state: AgentState):
    if state.get("status") in ("error_max_iterations", "planner_error"):
        return "error_node"
    if not (state.get("pending_tool_calls") or []) and state.get("final_answer") is not None:
        return END
    if state.get("pending_tool_calls"):
        return "circuit_breaker_node"
    return "error_node"


def _route_after_breaker(state: AgentState):
    if state.get("circuit_tripped"):
        if state.get("abort_reason") == "duplicate_call":
            return "error_node"
        return "abort_recovery_node"
    pending = state.get("pending_tool_calls") or []
    if not pending:
        return "agent_node"
    return "human_approval_gate" if pending[0]["sensitive"] else "tool_executor_node"


def _route_after_gate(state: AgentState):
    if (state.get("approval") or {}).get("decision") == "approve":
        return "tool_executor_node"
    return "abort_recovery_node"


def _route_after_executor(state: AgentState):
    return "circuit_breaker_node"


def build_graph(
    planner: Callable[[dict], dict],
    registry: ToolRegistry,
    *,
    checkpointer: Any = None,
    max_iterations: int = MAX_ITERATIONS,
    circuit_failure_threshold: int = 3,
):
    nodes = build_nodes(
        planner, registry,
        max_iterations=max_iterations,
        circuit_failure_threshold=circuit_failure_threshold,
    )
    builder = StateGraph(AgentState)
    for node_name, node_fn in nodes.items():
        builder.add_node(node_name, node_fn)
    builder.add_edge(START, "agent_node")
    builder.add_conditional_edges("agent_node", _route_after_agent)
    builder.add_conditional_edges("circuit_breaker_node", _route_after_breaker)
    builder.add_conditional_edges("human_approval_gate", _route_after_gate)
    builder.add_conditional_edges("tool_executor_node", _route_after_executor)
    builder.add_edge("abort_recovery_node", END)
    builder.add_edge("error_node", END)
    return builder.compile(checkpointer=checkpointer)
