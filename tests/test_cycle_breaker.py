"""Mandatory Tests 3–4: iteration hard bound, SHA-256 duplicate tripping."""

from __future__ import annotations

import copy

from src.agent import MockPlanner, ToolRegistry, build_nodes, canonical_fingerprint
from src.agent.state import make_tool_call
from tests.conftest import SequencePlanner, make_service, tid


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
    # High failure threshold isolates the iteration bound: the continuously
    # failing tool must not let the circuit breaker (or duplicate detector,
    # via alternating non-consecutive fingerprints) preempt the count.
    service, registry = make_service(planner=planner, circuit_failure_threshold=99)
    thread = tid()
    service.set_failing_toggle(thread, True, "query_service_metrics")
    result = service.send_message(thread, "loop forever please")
    assert result.status == "error"
    assert "6 reasoning iterations" in (result.final_answer or "")
    assert result.iteration == 6
    assert planner.calls == 6  # no seventh reasoning iteration
    attempts = [a for a in registry.infra.attempts
                if a["tool"] == "query_service_metrics"]
    assert len(attempts) == 6
    assert len(registry.infra.executions_of("query_service_metrics")) == 0
    snap = service.snapshot(thread)
    assert snap["values"].get("abort_reason") is None
    assert snap["next"] == []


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
    assert a == b  # key order, float/int, and whitespace normalized away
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
    # Normalized-identical re-proposal trips the breaker into error_node
    # BEFORE any second approval or execution.
    assert result.pending_approval is None
    assert result.status == "error"
    assert result.execution_history[-1] == "error_node"
    assert "duplicate" in (result.final_answer or "")
    assert service.snapshot(thread)["values"].get("abort_reason") == "duplicate_call"
    assert len(registry.infra.executions_of("execute_wire_transfer")) == 1
    assert registry.infra.accounts["ops-main"]["balance"] == 8500.0


def test_circuit_breaker_failing_tool():
    # Failing-tool toggle: first attempt fails, agent re-proposes the
    # identical call, and the breaker's repeat detector (not a generic
    # failure counter) terminates the request via error_node.
    service, registry = make_service()
    thread = tid()
    service.set_failing_toggle(thread, True, "query_service_metrics")
    result = service.send_message(thread, "Show me the metrics for auth-service")
    assert result.status == "error"
    assert result.execution_history[-1] == "error_node"
    assert "duplicate" in (result.final_answer or "")
    assert result.pending_approval is None
    attempts = [a for a in registry.infra.attempts
                if a["tool"] == "query_service_metrics"]
    assert len(attempts) == 1  # second identical proposal never executes
    assert len(registry.infra.executions_of("query_service_metrics")) == 0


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
