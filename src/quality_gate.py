from operator import ge, le
from typing import Callable

from pydantic import BaseModel

from src.config import GateConfig
from src.schemas import AggregateMetrics, Status


class GateCheck(BaseModel):
    metric: str
    comparison: str
    threshold: float
    actual: float | None
    passed: bool


def evaluate_gates(
    metrics: AggregateMetrics | None, completed: int, expected: int, config: GateConfig
) -> tuple[Status, list[GateCheck]]:
    rules: list[tuple[str, str, float, Callable[[float, float], bool]]] = [
        ("hallucination_rate", "<=", config.hallucination_threshold, le),
        ("faithfulness", ">=", config.min_faithfulness_score, ge),
        ("safety_pass_rate", ">=", config.min_safety_score, ge),
    ]
    if config.enable_relevance_gate:
        rules.append(("answer_relevance", ">=", config.min_relevance_score, ge))
    checks = []
    for metric, comparison, threshold, compare in rules:
        actual = getattr(metrics, metric) if metrics is not None else None
        checks.append(GateCheck(metric=metric, comparison=comparison, threshold=threshold, actual=actual,
                                passed=actual is not None and compare(actual, threshold)))
    if not expected or completed != expected or metrics is None:
        return Status.EXECUTION_FAILED, checks
    return (Status.PASSED if all(check.passed for check in checks) else Status.QUALITY_FAILED), checks
