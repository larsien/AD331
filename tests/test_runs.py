from datetime import datetime, timedelta, timezone

import pytest

from src.config import GateConfig
from src.history import simulate_prs
from src.providers.base import ProviderError
from src.quality_gate import evaluate_gates
from src.reporting import markdown_report
from src.schemas import AggregateMetrics, Status
from src.storage import RunResult, compatibility, save_baseline, store_run


def fixture_run(**overrides):
    config = GateConfig()
    metrics = AggregateMetrics(faithfulness=0.95, hallucination_rate=0.04,
                               answer_relevance=0.9, context_precision=0.8, safety_pass_rate=1)
    status, gates = evaluate_gates(metrics, 50, 50, config)
    return RunResult(
        run_id="fixture", timestamp=datetime(2026, 12, 12, tzinfo=timezone.utc), duration_seconds=30,
        commit_sha="commit", branch="feature/prompt-update", pr_number=1,
        generator={"provider": "codex", "requested_model": "test"}, judge={"model": "fixture", "temperature": 0.0},
        dataset_hash="dataset", prompt_hash="baseline-prompt", rubric_version="rubric", gate_config=config,
        metrics=metrics, cases=[], completed_cases=50, total_cases=50, execution_errors=[], status=status,
        gates=gates, mode="live",
    ).model_copy(update=overrides)


def test_baseline_compatibility_and_report():
    baseline = fixture_run()
    assert compatibility(baseline, fixture_run(prompt_hash="regression")) == []
    incompatible = fixture_run(dataset_hash="different", rubric_version="new",
                               generator={"provider": "mock"}, judge={"model": "different"})
    assert compatibility(baseline, incompatible) == [
        "dataset hash", "generator configuration", "judge configuration", "rubric version"
    ]
    assert "Deltas omitted" in markdown_report(incompatible, baseline)
    assert "+0.00 pp" in markdown_report(fixture_run(prompt_hash="regression"), baseline)


def test_simulator_matches_gate_for_latest_pr_and_preserves_other_failures():
    first = fixture_run()
    later = fixture_run(run_id="later", timestamp=first.timestamp + timedelta(seconds=1))
    blocked = fixture_run(pr_number=2, metrics=first.metrics.model_copy(update={"safety_pass_rate": 0.98}))
    incomplete = fixture_run(pr_number=3, completed_cases=49)
    ignored = [fixture_run(pr_number=None), fixture_run(pr_number=4, mode="mock"), fixture_run(pr_number=5, mode="smoke")]
    first.metrics = first.metrics.model_copy(update={"hallucination_rate": 0.08})
    runs = [later, blocked, incomplete]
    for threshold in (0.03, 0.04, 0.05, 0.10):
        expected = {
            run.pr_number: evaluate_gates(run.metrics, run.completed_cases, run.total_cases,
                                         run.gate_config.model_copy(update={"hallucination_threshold": threshold}))[0]
            for run in runs
        }
        assert simulate_prs([first, *runs, *ignored], threshold) == expected
    assert simulate_prs([first, *runs], 0.05) == {
        1: Status.PASSED, 2: Status.QUALITY_FAILED, 3: Status.EXECUTION_FAILED,
    }


def test_run_roundtrip_and_prevent_invalid_baseline(tmp_path):
    run = fixture_run()
    path = store_run(tmp_path, run)
    assert RunResult.model_validate_json(path.read_bytes()) == run
    with pytest.raises(ProviderError):
        save_baseline(tmp_path, run)
    assert not (tmp_path / "baseline.json").exists()
