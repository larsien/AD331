"""Deterministic QA for the AD331 state-graph agent (no network, mock LLM).

Required coverage: (1) autonomous safe-tool traversal, (2) multi-turn memory
checkpointing, (3) six-iteration hard bound, (4) normalized duplicate-call
detection, (5) sensitive-action interruption, (6) approval + exact-state
resumption, (7) rejection without execution or repeated approval.
Extras: session isolation, multiple sensitive calls, duplicate/stale
approval handling, input-state immutability, circuit breaker.
"""

from __future__ import annotations

import copy
import uuid

import pytest
from langgraph.checkpoint.memory import MemorySaver

from src.agent import (
    AgentService,
    MockPlanner,
    ToolRegistry,
    build_nodes,
    canonical_fingerprint,
)
from src.agent.state import make_tool_call

SCENARIO = "Scale auth-service to 3 replicas and wire $1500 to vendor"


def tid() -> str:
    return f"test-{uuid.uuid4().hex[:8]}"


def make_service(planner=None, checkpointer=None, **kwargs):
    registry = ToolRegistry()
    service = AgentService(
        planner=planner or MockPlanner(),
        registry=registry,
        checkpointer=checkpointer or MemorySaver(),
        **kwargs,
    )
    return service, registry


def approve_all(service: AgentService, thread_id: str, result, limit: int = 10):
    seen = []
    for _ in range(limit):
        if not result.pending_approval:
            return result, seen
        seen.append(result.pending_approval["tool"])
        result = service.resume_approval(
            thread_id, "approve", result.pending_approval["fingerprint"]
        )
    raise AssertionError("approval loop did not terminate")


class SequencePlanner:
    """Returns queued plans per agent_node entry, then a final answer."""

    def __init__(self, plans):
        self.plans = list(plans)
        self.calls = 0

    def __call__(self, state):
        self.calls += 1
        if self.plans:
            return self.plans.pop(0)
        return {"final_answer": "stub done"}


# ---------------------------------------------------------------------------
# (1) Autonomous safe-tool traversal
# ---------------------------------------------------------------------------
def test_autonomous_safe_tool_traversal():
    service, registry = make_service()
    result = service.send_message(tid(), "Show me the metrics for auth-service")
    assert result.status == "complete"
    assert result.pending_approval is None
    assert len(registry.infra.executions_of("query_service_metrics")) == 1
    assert "auth-service" in (result.final_answer or "")


# ---------------------------------------------------------------------------
# (2) Multi-turn memory checkpointing
# ---------------------------------------------------------------------------
def test_multi_turn_memory_checkpointing():
    saver = MemorySaver()
    service, registry = make_service(checkpointer=saver)
    thread = tid()
    first = service.send_message(thread, "Show me the metrics for auth-service")
    assert first.status == "complete"

    # A fresh service over the SAME checkpointer must see the same thread.
    service2, _ = make_service(checkpointer=saver)
    service2.registry = registry
    second = service2.send_message(thread, "What did you just check?")
    assert second.status == "complete"
    assert "query_service_metrics" in (second.final_answer or "")
    snap = service2.snapshot(thread)
    assert len(snap["values"]["messages"]) >= 2
    assert len(snap["values"]["tool_results"]) >= 1


# ---------------------------------------------------------------------------
# (3) Six-iteration hard bound
# ---------------------------------------------------------------------------
class AlwaysNewCallPlanner:
    """Proposes a fresh safe call every entry (alternating services)."""

    def __init__(self):
        self.calls = 0

    def __call__(self, state):
        self.calls += 1
        svc = "auth-service" if state.get("iteration", 0) % 2 == 0 else "billing-api"
        return {"tool_calls": [{"name": "query_service_metrics",
                                 "args": {"service_name": svc}}]}


def test_six_iteration_hard_bound():
    planner = AlwaysNewCallPlanner()
    service, registry = make_service(planner=planner)
    result = service.send_message(tid(), "loop forever please")
    assert result.status == "error"
    assert "6 reasoning iterations" in (result.final_answer or "")
    assert result.iteration == 6
    assert planner.calls == 6
    # Bound holds regardless of how many calls the idempotency ledger
    # cache-skips (alternating proposals repeat fingerprints within a turn).
    assert len(registry.infra.executions_of("query_service_metrics")) <= 6


# ---------------------------------------------------------------------------
# (4) Normalized duplicate-call detection
# ---------------------------------------------------------------------------
def test_fingerprint_normalization_unit():
    a = canonical_fingerprint(
        "execute_wire_transfer", {"amount": 1500.0, "payee": " vendor "}
    )
    b = canonical_fingerprint(
        "execute_wire_transfer", {"payee": "vendor", "amount": 1500}
    )
    c = canonical_fingerprint(
        "execute_wire_transfer", {"payee": "vendor", "amount": 1501}
    )
    assert a == b
    assert a != c


def test_normalized_duplicate_detection():
    planner = SequencePlanner([
        {"tool_calls": [{"name": "execute_wire_transfer",
                         "args": {"amount": 1500.0, "payee": " vendor ",
                                  "currency": "USD", "account_id": "ops-main"}}]},
        {"tool_calls": [{"name": "execute_wire_transfer",
                         "args": {"payee": "vendor", "amount": 1500,
                                  "currency": "USD", "account_id": "ops-main"}}]},
    ])
    service, registry = make_service(planner=planner)
    thread = tid()
    result = service.send_message(thread, "wire the vendor")
    assert result.pending_approval is not None
    result = service.resume_approval(
        thread, "approve", result.pending_approval["fingerprint"]
    )
    # The re-proposed (normalized-identical) call must be stopped by the
    # circuit breaker BEFORE a second approval/execution.
    assert result.pending_approval is None
    assert result.status == "aborted_duplicate"
    assert len(registry.infra.executions_of("execute_wire_transfer")) == 1
    assert registry.infra.accounts["ops-main"]["balance"] == 8500.0


# ---------------------------------------------------------------------------
# (5) Sensitive-action interruption
# ---------------------------------------------------------------------------
def test_sensitive_action_interruption():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, "Scale auth-service to 3 replicas")
    assert result.pending_approval is not None
    assert result.pending_approval["tool"] == "scale_kubernetes_cluster"
    assert result.pending_approval["args"] == {
        "service_name": "auth-service", "replicas": 3}
    assert result.pending_approval["fingerprint"]
    # Interrupted BEFORE execution: simulated world unchanged.
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 0
    # The preceding safe metrics call already ran autonomously.
    assert len(registry.infra.executions_of("query_service_metrics")) == 1


# ---------------------------------------------------------------------------
# (6) Approval + exact-state resumption
# ---------------------------------------------------------------------------
def test_approval_and_exact_state_resumption():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, "Scale auth-service to 3 replicas")
    fingerprint = result.pending_approval["fingerprint"]
    resumed = service.resume_approval(thread, "approve", fingerprint)
    assert resumed.status == "complete"
    assert registry.infra.services["auth-service"]["replicas"] == 3
    scale_results = [r for r in resumed.state["tool_results"]
                     if r["tool"] == "scale_kubernetes_cluster"]
    assert len(scale_results) == 1
    assert scale_results[0]["fingerprint"] == fingerprint
    assert scale_results[0]["result"]["replicas_after"] == 3


# ---------------------------------------------------------------------------
# (7) Rejection without execution or repeated approval
# ---------------------------------------------------------------------------
def test_rejection_without_execution_or_repeated_approval():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, SCENARIO)
    assert result.pending_approval["tool"] == "scale_kubernetes_cluster"
    rejected = service.resume_approval(
        thread, "reject", result.pending_approval["fingerprint"]
    )
    assert rejected.status == "rejected"
    assert rejected.pending_approval is None
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 0
    assert len(registry.infra.executions_of("execute_wire_transfer")) == 0
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert registry.infra.accounts["ops-main"]["balance"] == 10000.0
    assert registry.infra.ledger == []


# ---------------------------------------------------------------------------
# Extras
# ---------------------------------------------------------------------------
def test_session_isolation():
    service, registry = make_service()
    t1, t2 = tid(), tid()
    r1 = service.send_message(t1, SCENARIO)
    assert r1.pending_approval is not None
    r2 = service.send_message(t2, "Show me the metrics for billing-api")
    assert r2.status == "complete"
    # t2 activity must not disturb t1's pending approval.
    snap1 = service.snapshot(t1)
    assert snap1["pending_approval"]["fingerprint"] == r1.pending_approval["fingerprint"]
    snap2_before = service.snapshot(t2)
    final1, _ = approve_all(service, t1, service.resume_approval(
        t1, "approve", r1.pending_approval["fingerprint"]))
    assert final1.status == "complete"
    snap2_after = service.snapshot(t2)
    assert snap2_after["values"]["tool_results"] == snap2_before["values"]["tool_results"]
    assert snap2_after["values"]["messages"] == snap2_before["values"]["messages"]


def test_multiple_sensitive_calls_individually():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, SCENARIO)
    final, seen = approve_all(service, thread, result)
    assert seen == ["scale_kubernetes_cluster", "execute_wire_transfer"]
    assert final.status == "complete"
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 1
    assert len(registry.infra.executions_of("execute_wire_transfer")) == 1
    assert registry.infra.accounts["ops-main"]["balance"] == 8500.0
    assert registry.infra.services["auth-service"]["replicas"] == 3


def test_duplicate_approval_handling():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, "Scale auth-service to 3 replicas")
    fp = result.pending_approval["fingerprint"]
    done = service.resume_approval(thread, "approve", fp)
    assert done.status == "complete"
    again = service.resume_approval(thread, "approve", fp)
    assert again.notice is not None
    assert again.status == "no_pending_approval"
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 1


def test_stale_approval_fingerprint_rejected():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, "Scale auth-service to 3 replicas")
    real_fp = result.pending_approval["fingerprint"]
    stale = service.resume_approval(thread, "approve", "0" * 64)
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 0
    # Still pending the REAL call; a correct approval afterwards works.
    assert service.snapshot(thread)["pending_approval"]["fingerprint"] == real_fp
    done = service.resume_approval(thread, "approve", real_fp)
    assert done.status == "complete"
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 1


def test_nodes_do_not_mutate_input_state():
    registry = ToolRegistry()
    nodes = build_nodes(MockPlanner(), registry)
    call = make_tool_call(
        "query_service_metrics", {"service_name": "auth-service"},
        sensitive=False, risk="read-only", call_id="call-audit-0",
    )
    state = {
        "pending_tool_calls": [call],
        "executed_fingerprints": [],
        "consecutive_failures": 0,
        "tool_results": [],
        "execution_history": [],
        "fail_tools": False,
        "fail_tool_name": None,
    }
    before = copy.deepcopy(state)
    nodes["tool_executor_node"](state)
    assert state == before


def test_circuit_breaker_failing_tool():
    service, registry = make_service()
    thread = tid()
    service.set_failing_toggle(thread, True, "query_service_metrics")
    result = service.send_message(thread, "Show me the metrics for auth-service")
    assert result.status == "aborted_circuit"
    assert result.pending_approval is None
    attempts = [a for a in registry.infra.attempts
                if a["tool"] == "query_service_metrics"]
    assert len(attempts) == 1
    assert len(registry.infra.executions_of("query_service_metrics")) == 0


@pytest.mark.parametrize("text", ["Show me the metrics for auth-service",
                                  "What is the balance of ops-main?"])
def test_safe_tools_never_interrupt(text):
    service, registry = make_service()
    result = service.send_message(tid(), text)
    assert result.status == "complete"
    assert result.pending_approval is None


# ---------------------------------------------------------------------------
# Final audit: exact assignment scenario
# ---------------------------------------------------------------------------
ASSIGNMENT_SCENARIO = (
    "Check the current error rate on the auth-service. "
    "If it's over 5%, scale its replicas to 10 and transfer $1,500 to Vendor V-8812."
)


def test_exact_assignment_scenario_conditional():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, ASSIGNMENT_SCENARIO)
    # Metrics ran autonomously and observed error_rate 6.4% > 5% threshold.
    assert len(registry.infra.executions_of("query_service_metrics")) == 1
    metrics = registry.infra.executions_of("query_service_metrics")[0]["result"]
    assert metrics["error_rate_percent"] > 5.0
    # First sensitive action pauses BEFORE execution, separately approved.
    assert result.pending_approval["tool"] == "scale_kubernetes_cluster"
    assert result.pending_approval["args"] == {
        "service_name": "auth-service", "replicas": 10}
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert registry.infra.accounts["ops-main"]["balance"] == 10000.0

    result = service.resume_approval(
        thread, "approve", result.pending_approval["fingerprint"])
    assert registry.infra.services["auth-service"]["replicas"] == 10
    # Second sensitive action pauses separately; money not yet moved.
    assert result.pending_approval["tool"] == "execute_wire_transfer"
    assert result.pending_approval["args"]["amount"] == 1500.0
    assert result.pending_approval["args"]["payee"] == "Vendor V-8812"
    assert registry.infra.accounts["ops-main"]["balance"] == 10000.0

    result = service.resume_approval(
        thread, "approve", result.pending_approval["fingerprint"])
    assert result.status == "complete"
    assert registry.infra.services["auth-service"]["replicas"] == 10
    assert registry.infra.accounts["ops-main"]["balance"] == 8500.0
    assert len(registry.infra.ledger) == 1
    assert registry.infra.ledger[0]["amount"] == 1500.0
    assert registry.infra.ledger[0]["payee"] == "Vendor V-8812"


def test_exact_assignment_scenario_rejection_blocks_reproposal():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, ASSIGNMENT_SCENARIO)
    assert result.pending_approval["tool"] == "scale_kubernetes_cluster"
    rejected = service.resume_approval(
        thread, "reject", result.pending_approval["fingerprint"])
    # Rejected action cannot be re-proposed within this request: no wire
    # approval appears, nothing sensitive executed.
    assert rejected.status == "rejected"
    assert rejected.pending_approval is None
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert registry.infra.accounts["ops-main"]["balance"] == 10000.0
    assert registry.infra.ledger == []


def test_sqlite_checkpoint_survives_process_restart(tmp_path):
    db = str(tmp_path / "checkpoints.sqlite")
    registry1 = ToolRegistry()
    service1 = AgentService(planner=MockPlanner(), registry=registry1,
                            checkpoint_db=db)
    thread = tid()
    result = service1.send_message(thread, "Scale auth-service to 3 replicas")
    fingerprint = result.pending_approval["fingerprint"]
    conn = getattr(service1.graph.checkpointer, "conn", None)
    if conn is not None:
        conn.close()
    del service1  # simulate process restart: fresh service + connection

    registry2 = ToolRegistry()
    service2 = AgentService(planner=MockPlanner(), registry=registry2,
                            checkpoint_db=db)
    snap = service2.snapshot(thread)
    assert snap["pending_approval"]["fingerprint"] == fingerprint
    done = service2.resume_approval(thread, "approve", fingerprint)
    assert done.status == "complete"
    assert registry2.infra.services["auth-service"]["replicas"] == 3
    assert len(registry2.infra.executions_of("scale_kubernetes_cluster")) == 1


# ---------------------------------------------------------------------------
# Regression: manual Docker UI test found personal-fact turns shadowed by
# the stale last tool result. The older memory test passed because its
# second turn ("What did you just check?") is a referential question whose
# expected answer coincides with the buggy stale-result fallback; it never
# sent a statement turn or a fact-recall question. This test uses the
# default application planner (MockPlanner via planner_from_env).
# ---------------------------------------------------------------------------
def test_name_memory_three_turn_regression():
    service, registry = make_service()
    thread = tid()
    r1 = service.send_message(
        thread, "What is the current error rate of auth-service?")
    assert r1.status == "complete"
    assert "query_service_metrics" in (r1.final_answer or "")

    r2 = service.send_message(thread, "My name is Alice.")
    assert r2.status == "complete"
    assert "Alice" in (r2.final_answer or "")
    assert "error_rate_percent" not in (r2.final_answer or "")

    r3 = service.send_message(thread, "what is my name")
    assert r3.final_answer == "Your name is Alice."

    r4 = service.send_message(thread, "What's my name?!")
    assert r4.final_answer == "Your name is Alice."

    assert len(registry.infra.executions_of("query_service_metrics")) == 1
