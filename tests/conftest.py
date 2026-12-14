"""Shared fixtures/helpers for the state-graph test suites."""

from __future__ import annotations

import uuid

from langgraph.checkpoint.memory import MemorySaver

from src.agent import AgentService, MockPlanner, ToolRegistry

SCENARIO = "Scale auth-service to 3 replicas and wire $1500 to vendor"
ASSIGNMENT_SCENARIO = (
    "Check the current error rate on the auth-service. "
    "If it's over 5%, scale its replicas to 10 and transfer $1,500 to Vendor V-8812."
)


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
