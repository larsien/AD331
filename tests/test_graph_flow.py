"""Mandatory Tests 1–2: safe traversal, multi-turn memory; flow extras."""

from __future__ import annotations

import pytest
from langgraph.checkpoint.memory import MemorySaver

from tests.conftest import make_service, tid


def test_autonomous_safe_tool_traversal():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, "Show me the metrics for auth-service")
    assert result.status == "complete"
    assert result.pending_approval is None
    assert len(registry.infra.executions_of("query_service_metrics")) == 1
    assert "auth-service" in (result.final_answer or "")
    # Ordered traversal: agent proposes, executor runs, agent finalizes, END.
    flow = [n for n in result.execution_history
            if n in ("agent_node", "tool_executor_node")]
    assert flow == ["agent_node", "tool_executor_node", "agent_node"]
    assert "human_approval_gate" not in result.execution_history
    assert service.snapshot(thread)["next"] == []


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


def test_multi_turn_name_recall():
    service, _registry = make_service()
    thread = tid()
    service.send_message(thread, "My name is Alice")
    result = service.send_message(thread, "What is my name?")
    assert result.final_answer == "Your name is Alice."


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


@pytest.mark.parametrize("text", ["Show me the metrics for auth-service",
                                  "What is the balance of ops-main?"])
def test_safe_tools_never_interrupt(text):
    service, _registry = make_service()
    result = service.send_message(tid(), text)
    assert result.status == "complete"
    assert result.pending_approval is None


def test_session_isolation():
    from tests.conftest import SCENARIO, approve_all

    service, _registry = make_service()
    t1, t2 = tid(), tid()
    r1 = service.send_message(t1, SCENARIO)
    assert r1.pending_approval is not None
    r2 = service.send_message(t2, "Show me the metrics for billing-api")
    assert r2.status == "complete"
    snap1 = service.snapshot(t1)
    assert snap1["pending_approval"]["fingerprint"] == r1.pending_approval["fingerprint"]
    snap2_before = service.snapshot(t2)
    final1, _ = approve_all(service, t1, service.resume_approval(
        t1, "approve", r1.pending_approval["fingerprint"]))
    assert final1.status == "complete"
    snap2_after = service.snapshot(t2)
    assert snap2_after["values"]["tool_results"] == snap2_before["values"]["tool_results"]
    assert snap2_after["values"]["messages"] == snap2_before["values"]["messages"]


def test_sqlite_checkpoint_survives_process_restart(tmp_path):
    from src.agent import AgentService, MockPlanner, ToolRegistry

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
