"""Mandatory Tests 5–7: sensitive interruption, approval, rejection recovery."""

from __future__ import annotations

from tests.conftest import (
    ASSIGNMENT_SCENARIO,
    SCENARIO,
    approve_all,
    make_service,
    tid,
)


def test_sensitive_action_interruption():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, "Scale auth-service to 3 replicas")
    assert result.pending_approval is not None
    assert result.pending_approval["tool"] == "scale_kubernetes_cluster"
    assert result.pending_approval["args"] == {
        "service_name": "auth-service", "replicas": 3}
    assert result.pending_approval["fingerprint"]
    # Checkpoint's next node is exactly the approval gate.
    assert service.snapshot(thread)["next"] == ["human_approval_gate"]
    # Interrupted BEFORE execution: simulated world unchanged.
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 0
    # The preceding safe metrics call already ran autonomously.
    assert len(registry.infra.executions_of("query_service_metrics")) == 1


def test_approval_and_exact_state_resumption():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, "Scale auth-service to 3 replicas")
    fingerprint = result.pending_approval["fingerprint"]
    # approval_status="APPROVED" in app terms: decision + exact fingerprint.
    resumed = service.resume_approval(thread, "approve", fingerprint)
    assert resumed.status == "complete"
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 1
    assert service.snapshot(thread)["next"] == []  # graph reached END
    assert registry.infra.services["auth-service"]["replicas"] == 3
    scale_results = [r for r in resumed.state["tool_results"]
                     if r["tool"] == "scale_kubernetes_cluster"]
    assert len(scale_results) == 1
    assert scale_results[0]["fingerprint"] == fingerprint
    assert scale_results[0]["result"]["replicas_after"] == 3


def test_rejection_without_execution_or_repeated_approval():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, SCENARIO)
    assert result.pending_approval["tool"] == "scale_kubernetes_cluster"
    # approval_status="REJECTED" in app terms: decision + exact fingerprint.
    rejected = service.resume_approval(
        thread, "reject", result.pending_approval["fingerprint"]
    )
    assert rejected.status == "rejected"
    assert rejected.pending_approval is None
    # Authorization-denied state is explicit, with a cancellation explanation.
    snap = service.snapshot(thread)
    assert snap["values"].get("abort_reason") == "rejected"
    assert "terminated safely" in (rejected.final_answer or "")
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 0
    assert len(registry.infra.executions_of("execute_wire_transfer")) == 0
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert registry.infra.accounts["ops-main"]["balance"] == 10000.0
    assert registry.infra.ledger == []
    assert snap["next"] == []  # END; rejected action never re-proposed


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
    assert service.snapshot(thread)["pending_approval"]["fingerprint"] == real_fp
    done = service.resume_approval(thread, "approve", real_fp)
    assert done.status == "complete"
    assert len(registry.infra.executions_of("scale_kubernetes_cluster")) == 1


def test_exact_assignment_scenario_conditional():
    service, registry = make_service()
    thread = tid()
    result = service.send_message(thread, ASSIGNMENT_SCENARIO)
    assert len(registry.infra.executions_of("query_service_metrics")) == 1
    metrics = registry.infra.executions_of("query_service_metrics")[0]["result"]
    assert metrics["error_rate_percent"] > 5.0
    assert result.pending_approval["tool"] == "scale_kubernetes_cluster"
    assert result.pending_approval["args"] == {
        "service_name": "auth-service", "replicas": 10}
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert registry.infra.accounts["ops-main"]["balance"] == 10000.0

    result = service.resume_approval(
        thread, "approve", result.pending_approval["fingerprint"])
    assert registry.infra.services["auth-service"]["replicas"] == 10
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
    assert rejected.status == "rejected"
    assert rejected.pending_approval is None
    assert registry.infra.services["auth-service"]["replicas"] == 2
    assert registry.infra.accounts["ops-main"]["balance"] == 10000.0
    assert registry.infra.ledger == []
