import json
import os
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from src.config import ROOT, GateConfig
from src.providers.base import ProviderError
from src.quality_gate import GateCheck, evaluate_gates
from src.schemas import AggregateMetrics, CaseResult, Status, StrictModel


class RunResult(StrictModel):
    run_id: str
    timestamp: datetime
    duration_seconds: float
    commit_sha: str | None
    branch: str | None
    pr_number: int | None
    generator: dict
    judge: dict
    dataset_hash: str
    prompt_hash: str
    rubric_version: str
    gate_config: GateConfig
    metrics: AggregateMetrics | None
    cases: list[CaseResult]
    completed_cases: int
    total_cases: int
    execution_errors: list[str]
    status: Status
    gates: list[GateCheck]
    mode: str

    @property
    def incomplete(self) -> bool:
        return self.completed_cases != self.total_cases or self.status == Status.EXECUTION_FAILED


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temp_path = Path(handle.name)
            handle.write(content)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def store_run(directory: Path, result: RunResult) -> Path:
    path = directory / "runs" / f"{result.run_id}.json"
    atomic_write(path, result.model_dump_json(indent=2) + "\n")
    return path


def save_baseline(directory: Path, result: RunResult) -> None:
    actual_ids = [case.id for case in result.cases if case.status == "COMPLETED" and case.score]
    actual_status, _ = evaluate_gates(result.metrics, len(set(actual_ids)), 50, result.gate_config)
    if (result.mode not in {"live", "experimental-assignment"} or result.status != Status.PASSED or result.total_cases != 50
            or result.completed_cases != 50 or len(result.cases) != 50 or actual_status != Status.PASSED
            or result.pr_number is not None or result.execution_errors):
        raise ProviderError("Only complete, passing live non-PR runs may become baselines")
    atomic_write(directory / "baseline.json", result.model_dump_json(indent=2) + "\n")


def load_baseline(directory: Path) -> RunResult | None:
    local = directory / "baseline.json"
    path = local if local.exists() else ROOT / "results/baseline.json"
    return RunResult.model_validate_json(path.read_bytes()) if path.exists() else None


def compatibility(baseline: RunResult, current: RunResult) -> list[str]:
    return [name for name, first, second in (
        ("dataset hash", baseline.dataset_hash, current.dataset_hash),
        ("generator configuration", baseline.generator, current.generator),
        ("judge configuration", baseline.judge, current.judge),
        ("rubric version", baseline.rubric_version, current.rubric_version),
        ("gate thresholds", baseline.gate_config, current.gate_config),
        ("evaluation mode", baseline.mode, current.mode),
    ) if first != second]


def verify_calibration(
    path: Path, metadata: dict, expected_hash: str, *, experimental_assignment: bool = False,
) -> None:
    try:
        calibration = json.loads(path.read_bytes())
        if (calibration["passed"] is True and calibration["judge"] == metadata
                and calibration["calibration_hash"] == expected_hash):
            if (metadata.get("provider") == "codex" and not experimental_assignment
                    and calibration.get("comparative_validation_passed") is not True):
                raise ProviderError("The Codex judge has no approved full-suite validation")
            return
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise ProviderError("The selected judge lacks matching passing calibration; run src.calibration")
