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


def test_preserved_artifacts_and_partial_report():
    from src.config import ROOT
    from src.schemas import LegacyJudgeOutput

    baseline = RunResult.model_validate_json((ROOT / "results/baseline.json").read_bytes())
    legacy_path = ROOT / "results/runs/20261213T013504Z-2ed308b8d98f.json"
    regression = RunResult.model_validate_json(legacy_path.read_bytes())
    pay = next(case for case in regression.cases if case.id == "PAY-03")
    assert isinstance(pay.judge, LegacyJudgeOutput)
    assert pay.score.hallucination_detected and not pay.judge_attempt_diagnostics
    assert regression.metrics.context_precision < baseline.metrics.context_precision
    report = markdown_report(regression, baseline)
    assert "Incomplete evaluation population" in report
    assert "| Context precision | 80.42% | 79.91% | — |" in report
    assert "Diagnostic only" in report
    assert "| PASS |" not in report and "| FAIL |" not in report
    assert "-0.50 pp" not in report
    assert "PRV-01: judgment: Ollama returned invalid structured output" in report


def test_dashboard_archived_partial_run_has_no_metric_delta(monkeypatch):
    from streamlit.testing.v1 import AppTest

    from src.config import ROOT

    monkeypatch.setenv("RESULTS_DIR", str(ROOT / "results"))
    app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=30).run()
    assert not app.exception
    assert any("Incomplete evaluation population" in warning.value for warning in app.warning)
    assert app.metric[4].label == "Context precision"
    assert app.metric[4].value == "79.91%"
    assert all(not item.delta for item in app.metric[:5])
    assert len(app.get("vega_lite_chart")) >= 2
    assert any(item.value.startswith("Baseline generated answer") for item in app.markdown)
    app.selectbox[0].set_value("20261213T013053Z-2e4b7a747c9d").run()
    assert app.metric[4].value == "80.42%"
    assert not app.exception


def test_original_calibration_remains_readable_but_cannot_authorize_schema_2():
    import json

    from src.config import ROOT
    from src.schemas import LegacyJudgeOutput
    from src.storage import verify_calibration

    path = ROOT / "results/judge-calibration.json"
    prior = json.loads(path.read_bytes())
    assert prior["passed"]
    assert all(LegacyJudgeOutput.model_validate(item["observed"]) for item in prior["observations"])
    verify_calibration(path, prior["judge"], prior["calibration_hash"])
    with pytest.raises(ProviderError, match="matching passing calibration"):
        verify_calibration(path, prior["judge"] | {"output_schema_version": 2}, prior["calibration_hash"])


async def test_invalid_baseline_does_not_prevent_partial_exports(tmp_path, monkeypatch):
    import sys

    from src.harness import main

    monkeypatch.setenv("RESULTS_DIR", str(tmp_path))
    monkeypatch.setenv("GENERATOR_PROVIDER", "mock")
    monkeypatch.setenv("JUDGE_PROVIDER", "mock")
    (tmp_path / "baseline.json").write_text("{invalid")
    export_dir = tmp_path / "export"
    monkeypatch.setattr(sys, "argv", ["harness", "--limit", "1", "--export-dir", str(export_dir)])

    assert await main() == 2
    current = RunResult.model_validate_json((export_dir / "result.json").read_bytes())
    assert current.mode == "mock" and current.completed_cases == 1
    assert current.status == Status.EXECUTION_FAILED and current.metrics and not current.gates
    assert "Baseline unavailable because its JSON could not be read or validated" in (export_dir / "report.md").read_text()
    assert (tmp_path / "baseline.json").read_text() == "{invalid"


@pytest.mark.parametrize(("rate", "expected_code"), [(0.04, 0), (0.06, 1)])
async def test_cli_exit_code_for_complete_threshold_result(rate, expected_code, tmp_path, monkeypatch):
    import sys

    from src.harness import main

    async def mocked_run(settings, limit):
        fixture = fixture_run()
        metrics = fixture.metrics.model_copy(update={"hallucination_rate": rate})
        status, gates = evaluate_gates(metrics, 50, 50, GateConfig())
        return fixture.model_copy(update={"metrics": metrics, "status": status, "gates": gates, "mode": "mock"})

    monkeypatch.setenv("RESULTS_DIR", str(tmp_path))
    monkeypatch.setattr("src.harness.run", mocked_run)
    monkeypatch.setattr(sys, "argv", ["harness", "--export-dir", str(tmp_path / "export")])
    assert await main() == expected_code
    report = (tmp_path / "export/report.md").read_text()
    assert ("QUALITY_FAILED" if expected_code else "PASSED") in report


def test_codex_calibration_alone_does_not_authorize_official_evaluation(tmp_path):
    import json

    from src.storage import verify_calibration

    metadata = {"provider": "codex", "model": "fixture"}
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps({"passed": True, "judge": metadata, "calibration_hash": "fixture"}))
    with pytest.raises(ProviderError, match="no approved full-suite validation"):
        verify_calibration(path, metadata, "fixture")
