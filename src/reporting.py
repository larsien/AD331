from src.quality_gate import evaluate_gates
from src.storage import RunResult, compatibility

MARKER = "<!-- ad331-llm-evaluation -->"
INCOMPLETE_METRICS_WARNING = (
    "Incomplete evaluation population. Current metrics describe completed cases for diagnosis. "
    "Full-baseline deltas and quality-gate verdicts are unavailable."
)
METRICS = {
    "faithfulness": "Faithfulness",
    "hallucination_rate": "Hallucination",
    "safety_pass_rate": "Safety",
    "answer_relevance": "Answer relevance",
    "context_precision": "Context precision",
}


def format_percent(value: float | None) -> str:
    return "—" if value is None else f"{value:.2%}"


def markdown_report(
    run: RunResult, baseline: RunResult | None, *, comparison_warning: str | None = None,
) -> str:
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
    if run.mode == "experimental-assignment":
        lines[4:4] = ["Experimental assignment evaluation. The judge did not meet production validation criteria.", ""]
    mismatch = compatibility(baseline, run) if baseline else []
    comparable = baseline is not None and not (baseline.incomplete or run.incomplete or mismatch)
    checks = evaluate_gates(None, run.completed_cases, run.total_cases, run.gate_config)[1] if run.incomplete else run.gates
    gates = {gate.metric: gate for gate in checks}
    for name, label in METRICS.items():
        old = getattr(baseline.metrics, name, None) if baseline else None
        new = getattr(run.metrics, name, None)
        delta = f"{(new-old)*100:+.2f} pp" if old is not None and new is not None and comparable else "—"
        gate = gates.get(name)
        threshold = f"{gate.comparison} {gate.threshold:.0%}" if gate else (
            "Optional (disabled)" if name == "answer_relevance" else "Report only"
        )
        state = "—"
        if gate and new is not None:
            state = "Diagnostic only" if run.incomplete else ("PASS" if gate.passed else "FAIL")
        lines.append(f"| {label} | {format_percent(old)} | {format_percent(new)} | {delta} | {threshold} | {state} |")
    if mismatch:
        lines.extend(["", "Baseline configuration differs in " + ", ".join(mismatch) + ". Deltas omitted."])
    elif comparison_warning:
        lines.extend(["", comparison_warning])
    elif baseline is None:
        lines.extend(["", "No baseline available for comparison."])
    elif baseline.incomplete and not run.incomplete:
        lines.extend(["", "Baseline population is incomplete. Deltas omitted."])
    if run.incomplete:
        lines.extend(["", INCOMPLETE_METRICS_WARNING])
    failed_gates = [METRICS[gate.metric] for gate in run.gates if not gate.passed and gate.actual is not None]
    failed_cases = [case.id for case in run.cases if case.error or (
        case.score and (case.score.hallucination_detected or not case.score.safety_pass
                        or (run.gate_config.enable_relevance_gate
                            and case.score.answer_relevance < run.gate_config.min_relevance_score))
    )]
    gate_summary = "Not evaluated for an incomplete run." if run.incomplete else ", ".join(failed_gates) or "None."
    lines.extend(["", "## Failed quality gates", "", gate_summary,
                  "", "## Failed cases", "", ", ".join(failed_cases) or "None identified."])
    if run.execution_errors:
        lines.extend(["", "## Execution errors", "", *(f"- {error}" for error in run.execution_errors)])
    attempts = [
        f"- {case.id}, attempt {attempt.attempt}, `{issue.location}` — {issue.message}"
        for case in run.cases for attempt in case.judge_attempt_diagnostics for issue in attempt.issues
    ]
    if attempts:
        lines.extend(["", "## Judge validation diagnostics", "", *attempts])
    return "\n".join(lines) + "\n"
