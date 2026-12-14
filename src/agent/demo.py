"""Offline CLI demo: `uv run python -m src.agent.demo`

Runs the auth-service scaling + $1,500 vendor transfer scenario against the
deterministic mock planner, approving each sensitive action exactly once.
All effects are simulated.
"""

from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver

from .service import AgentService


def main() -> None:
    service = AgentService(checkpointer=MemorySaver())
    thread_id = "cli-demo-1"
    result = service.send_message(
        thread_id,
        "Check the current error rate on the auth-service. "
        "If it's over 5%, scale its replicas to 10 and transfer $1,500 to Vendor V-8812.",
    )
    print(f"after send: status={result.status} iteration={result.iteration}")
    print(f"history: {result.execution_history}")
    while result.pending_approval:
        pending = result.pending_approval
        print(f"APPROVAL REQUEST: {pending['tool']} {pending['args']} risk={pending['risk']}")
        result = service.resume_approval(thread_id, "approve", pending["fingerprint"])
        print(f"after resume: status={result.status} iteration={result.iteration}")
    print(f"final: {result.final_answer}")
    infra = service.registry.infra
    print(f"auth-service replicas: {infra.services['auth-service']['replicas']}")
    print(f"ops-main balance: {infra.accounts['ops-main']['balance']}")
    print(f"simulated ledger: {infra.ledger}")


if __name__ == "__main__":
    main()
