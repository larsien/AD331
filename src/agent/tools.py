"""Simulated infrastructure/financial tools.

Milestone concept — tool classification: read-only tools may run
autonomously; mutating tools are classified sensitive and must pass the
human approval gate. All effects here are in-memory simulations; this
module never performs real infrastructure or financial mutations.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


class ToolExecutionError(Exception):
    """Simulated tool failure (also used for injected failing-tool demos)."""


TOOL_SPECS: dict[str, dict[str, Any]] = {
    "query_service_metrics": {
        "name": "query_service_metrics",
        "description": "Read-only health metrics for a simulated service.",
        "sensitivity": "safe",
        "risk": "read-only",
        "parameters": {"service_name": "str, e.g. auth-service"},
    },
    "check_billing_balance": {
        "name": "check_billing_balance",
        "description": "Read-only simulated billing account balance.",
        "sensitivity": "safe",
        "risk": "read-only",
        "parameters": {"account_id": "str, default ops-main"},
    },
    "scale_kubernetes_cluster": {
        "name": "scale_kubernetes_cluster",
        "description": "SIMULATED scale of a Kubernetes deployment replica count.",
        "sensitivity": "sensitive",
        "risk": "high — changes service capacity (simulated)",
        "parameters": {"service_name": "str", "replicas": "int 1..20"},
    },
    "execute_wire_transfer": {
        "name": "execute_wire_transfer",
        "description": "SIMULATED wire transfer from a simulated account. Never real money.",
        "sensitivity": "sensitive",
        "risk": "critical — moves funds (simulated)",
        "parameters": {
            "amount": "number (USD)",
            "payee": "str",
            "currency": "str, default USD",
            "account_id": "str, default ops-main",
        },
    },
}


class SimulatedInfra:
    """In-memory simulated world: services, accounts, transfers ledger."""

    def __init__(self) -> None:
        self.services: dict[str, dict[str, Any]] = {
            "auth-service": {
                "replicas": 2,
                "cpu_percent": 43,
                "memory_percent": 61,
                "error_rate_percent": 6.4,  # degraded: above the 5% scenario threshold
                "status": "healthy",
            },
            "billing-api": {
                "replicas": 1,
                "cpu_percent": 22,
                "memory_percent": 38,
                "error_rate_percent": 0.1,
                "status": "healthy",
            },
        }
        self.accounts: dict[str, dict[str, Any]] = {
            "ops-main": {"balance": 10000.0, "currency": "USD"},
        }
        self.ledger: list[dict[str, Any]] = []
        self.attempts: list[dict[str, Any]] = []
        self.execution_log: list[dict[str, Any]] = []

    def executions_of(self, tool_name: str) -> list[dict[str, Any]]:
        return [e for e in self.execution_log if e["tool"] == tool_name]


class ToolRegistry:
    """Dispatch to simulated tools with classification and a failure toggle."""

    def __init__(self, infra: SimulatedInfra | None = None) -> None:
        self.infra = infra or SimulatedInfra()

    # -- classification helpers -------------------------------------------------
    def spec(self, name: str) -> dict[str, Any]:
        return TOOL_SPECS[name]

    def is_sensitive(self, name: str) -> bool:
        return TOOL_SPECS[name]["sensitivity"] == "sensitive"

    def tool_names(self) -> list[str]:
        return list(TOOL_SPECS)

    # -- execution ------------------------------------------------------------
    def execute(
        self,
        name: str,
        args: dict[str, Any],
        *,
        fail: bool = False,
        fail_tool_name: str | None = None,
    ) -> dict[str, Any]:
        """Run one simulated tool. Raises ToolExecutionError on failure.

        The failing-toggle check happens BEFORE any mutation so a failed
        call has zero simulated side effects.
        """
        self.infra.attempts.append({"tool": name, "args": dict(args)})
        if fail and (fail_tool_name is None or fail_tool_name == name):
            raise ToolExecutionError(f"simulated failure injected for {name}")
        handler = {
            "query_service_metrics": self._query_service_metrics,
            "check_billing_balance": self._check_billing_balance,
            "scale_kubernetes_cluster": self._scale_kubernetes_cluster,
            "execute_wire_transfer": self._execute_wire_transfer,
        }[name]
        result = handler(**args)
        self.infra.execution_log.append(
            {"tool": name, "args": dict(args), "result": result}
        )
        return result

    # -- simulated tools --------------------------------------------------------
    def _query_service_metrics(self, service_name: str) -> dict[str, Any]:
        svc = self.infra.services.get(service_name)
        if svc is None:
            raise ToolExecutionError(f"unknown service: {service_name}")
        return {"service_name": service_name, **svc, "simulated": True}

    def _check_billing_balance(self, account_id: str = "ops-main") -> dict[str, Any]:
        acct = self.infra.accounts.get(account_id)
        if acct is None:
            raise ToolExecutionError(f"unknown account: {account_id}")
        return {"account_id": account_id, **acct, "simulated": True}

    def _scale_kubernetes_cluster(
        self, service_name: str, replicas: int
    ) -> dict[str, Any]:
        svc = self.infra.services.get(service_name)
        if svc is None:
            raise ToolExecutionError(f"unknown service: {service_name}")
        replicas = int(replicas)
        if not 1 <= replicas <= 20:
            raise ToolExecutionError(f"replicas out of range 1..20: {replicas}")
        before = svc["replicas"]
        svc["replicas"] = replicas
        return {
            "service_name": service_name,
            "replicas_before": before,
            "replicas_after": replicas,
            "simulated": True,
        }

    def _execute_wire_transfer(
        self,
        amount: float,
        payee: str,
        currency: str = "USD",
        account_id: str = "ops-main",
    ) -> dict[str, Any]:
        acct = self.infra.accounts.get(account_id)
        if acct is None:
            raise ToolExecutionError(f"unknown account: {account_id}")
        amount = round(float(amount), 2)
        if amount <= 0:
            raise ToolExecutionError(f"amount must be positive: {amount}")
        if amount > acct["balance"]:
            raise ToolExecutionError(
                f"insufficient simulated balance: {acct['balance']} < {amount}"
            )
        acct["balance"] = round(acct["balance"] - amount, 2)
        tx_id = "sim-" + hashlib.sha256(
            json.dumps(
                {"amount": amount, "payee": payee, "account_id": account_id,
                 "ledger_len": len(self.infra.ledger)},
                sort_keys=True,
            ).encode()
        ).hexdigest()[:12]
        record = {
            "tx_id": tx_id,
            "amount": amount,
            "payee": payee,
            "currency": currency,
            "account_id": account_id,
            "balance_after": acct["balance"],
            "simulated": True,
        }
        self.infra.ledger.append(record)
        return record
