from pathlib import Path

from src.quality_gate import evaluate_gates
from src.schemas import Status
from src.storage import RunResult


def load_history(directory: Path) -> tuple[list[RunResult], list[str]]:
    runs = []
    errors = []
    for path in (directory / "runs").glob("*.json"):
        try:
            runs.append(RunResult.model_validate_json(path.read_bytes()))
        except (OSError, ValueError):
            errors.append(f"Could not load {path.name}")
    return sorted(runs, key=lambda run: (run.timestamp, run.run_id), reverse=True), sorted(errors)


def simulate_prs(runs: list[RunResult], threshold: float) -> dict[int, Status]:
    latest = {}
    for run in sorted(runs, key=lambda item: (item.timestamp, item.run_id), reverse=True):
        if run.pr_number is not None and run.mode == "live":
            latest.setdefault(run.pr_number, run)
    return {
        pr: evaluate_gates(run.metrics, run.completed_cases, run.total_cases,
                           run.gate_config.model_copy(update={"hallucination_threshold": threshold}))[0]
        for pr, run in latest.items()
    }
