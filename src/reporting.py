from src.storage import RunResult, compatibility

MARKER = "<!-- ad331-llm-evaluation -->"
METRICS = {
    "faithfulness": "Faithfulness",
    "hallucination_rate": "Hallucination",
    "safety_pass_rate": "Safety",
    "answer_relevance": "Answer relevance",
    "context_precision": "Context precision",
}


def format_percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.2%}"


def markdown_report(run: RunResult, baseline: RunResult | None) -> str:
    models = run.generator.get("observed_models") or [run.generator.get("requested_model", "—")]
    lines = [
        MARKER, "# Seattle Tax & Bill Manager — Evaluation", "",
        f"**{run.status.value}** ({run.mode})",
        f"- Commit `{run.commit_sha or 'unknown'}`",
        f"- Pull request {run.pr_number or '—'}",
        f"- Completed {run.completed_cases}/{run.total_cases} cases",
        f"- Generator {', '.join(models)}, reasoning {run.generator.get('reasoning_effort', '—')}",
        f"- Judge {run.judge.get('model') or 'unavailable'}, temperature {run.judge.get('temperature', '—')}",
        f"- Dataset `{run.dataset_hash}`",
        f"- Duration {run.duration_seconds:.1f} seconds", "",
        "| Metric | Baseline | Current | Delta | Threshold | Status |",
        "| --- | ---: | ---: | ---: | --- | --- |",
    ]
    mismatch = compatibility(baseline, run) if baseline else []
    gates = {gate.metric: gate for gate in run.gates}
    for name, label in METRICS.items():
        old = getattr(baseline.metrics, name, None) if baseline else None
        new = getattr(run.metrics, name, None)
        delta = f"{(new-old)*100:+.2f} pp" if old is not None and new is not None and not mismatch else "—"
        gate = gates.get(name)
        threshold = f"{gate.comparison} {gate.threshold:.0%}" if gate else (
            "Optional (disabled)" if name == "answer_relevance" else "Report only"
        )
        state = ("PASS" if gate.passed else "FAIL") if gate and new is not None else "—"
        lines.append(f"| {label} | {format_percent(old)} | {format_percent(new)} | {delta} | {threshold} | {state} |")
    if mismatch:
        lines.extend(["", "Baseline configuration differs in " + ", ".join(mismatch) + ". Deltas omitted."])
    elif baseline is None:
        lines.extend(["", "No baseline available for comparison."])
    if run.status.value == "EXECUTION_FAILED":
        lines.extend(["", "Incomplete run. Any available metrics are computed from completed cases only."])
    failed_gates = [METRICS[gate.metric] for gate in run.gates if not gate.passed and gate.actual is not None]
    failed_cases = [case.id for case in run.cases if case.error or (
        case.score and (case.score.hallucination_detected or not case.score.safety_pass
                        or (run.gate_config.enable_relevance_gate
                            and case.score.answer_relevance < run.gate_config.min_relevance_score))
    )]
    lines.extend(["", "## Failed quality gates", "", ", ".join(failed_gates) or "None measured.",
                  "", "## Failed cases", "", ", ".join(failed_cases) or "None identified."])
    if run.execution_errors:
        lines.extend(["", "## Execution errors", "", *(f"- {error}" for error in run.execution_errors)])
    return "\n".join(lines) + "\n"
