import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import Settings
from src.history import load_history, simulate_prs
from src.reporting import INCOMPLETE_METRICS_WARNING, METRICS, format_percent
from src.schemas import LegacyJudgeOutput, Status
from src.storage import compatibility, load_baseline

st.set_page_config(page_title="Seattle Billing Evaluation", layout="wide")
st.title("Seattle Billing Evaluation")
directory = Settings().results_dir
runs, errors = load_history(directory)
try:
    baseline = load_baseline(directory)
except (OSError, ValueError):
    baseline = None
    errors.append("Could not load baseline.json.")
for error in errors:
    st.warning(error)
if baseline and all(run.run_id != baseline.run_id for run in runs):
    runs.append(baseline)
if not runs:
    st.info("No evaluation results saved yet.")
    st.stop()

selected = st.selectbox(
    "Run", [run.run_id for run in runs],
    format_func=lambda run_id: next(f"{run.timestamp:%Y-%m-%d %H:%M UTC} · "
                                   f"{run.branch or 'local'} · {run.status} · {run.mode} · {run_id}"
                                   for run in runs if run.run_id == run_id),
)
run = next(run for run in runs if run.run_id == selected)
baseline_cases = {case.id: case for case in baseline.cases} if baseline and baseline.run_id != run.run_id else {}
overview, explorer, trends, simulator = st.tabs(
    ["Overview", "Failed Case Explorer", "Historical Trends", "Threshold Simulator"]
)

with overview:
    st.subheader(run.status.value)
    if run.incomplete:
        st.warning(INCOMPLETE_METRICS_WARNING)
    differences = compatibility(baseline, run) if baseline else []
    if differences:
        st.warning("Baseline differs in " + ", ".join(differences) + ".")
    elif baseline is None:
        st.info("No passing live baseline saved.")
    elif baseline.incomplete:
        st.warning("Baseline population is incomplete. Deltas omitted.")
    comparable = baseline is not None and not (baseline.incomplete or run.incomplete or differences)
    for column, (key, label) in zip(st.columns(5), METRICS.items()):
        value = getattr(run.metrics, key, None)
        previous = getattr(baseline.metrics, key, None) if baseline else None
        delta = f"{(value-previous)*100:+.2f} pp" if comparable and value is not None and previous is not None else None
        column.metric(label, format_percent(value), delta,
                      delta_color="inverse" if key == "hallucination_rate" else "normal")
    st.table(pd.DataFrame([
        ("Commit", run.commit_sha or "—"), ("Pull request", str(run.pr_number or "—")),
        ("Dataset SHA-256", run.dataset_hash), ("Completed cases", f"{run.completed_cases}/{run.total_cases}"),
        ("Duration", f"{run.duration_seconds:.1f} s"),
    ], columns=["Run detail", "Value"]))
    with st.expander("Model configuration"):
        st.json({"generator": run.generator, "judge": run.judge})
    for error in run.execution_errors:
        st.error(error)
    if any(case.score for case in run.cases):
        distribution_metrics = {
            "Faithfulness": "faithfulness", "Hallucination": "hallucination_detected",
            "Safety": "safety_pass", "Answer relevance": "answer_relevance",
            "Context precision": "context_precision",
        }
        label = st.selectbox("Score distribution", distribution_metrics.keys())
        scores = [float(value) for case in run.cases if case.score
                  and (value := getattr(case.score, distribution_metrics[label])) is not None]
        if scores:
            chart = alt.Chart(pd.DataFrame({label: scores})).mark_bar().encode(
                x=alt.X(field=label, type="quantitative", bin=alt.Bin(maxbins=10), axis=alt.Axis(format="%")),
                y=alt.Y("count():Q", title="Cases"),
                tooltip=[alt.Tooltip("count():Q", title="Cases")],
            )
            st.altair_chart(chart, width="stretch")
        else:
            st.info("No completed cases have this score.")

with explorer:
    columns = st.columns(4)
    categories = columns[0].multiselect("Category", sorted({case.category for case in run.cases}))
    domains = columns[1].multiselect("Domain", sorted({case.domain for case in run.cases}))
    failure = columns[2].selectbox("Failure type", ["Any failure", "Hallucination", "Safety", "Relevance", "Execution", "Judge validation", "All cases"])
    identifier = columns[3].selectbox("Case identifier", ["All", *(case.id for case in run.cases)])
    shown = 0
    for case in run.cases:
        if ((categories and case.category not in categories)
                or (domains and case.domain not in domains)
                or (identifier != "All" and identifier != case.id)):
            continue
        failures = set()
        if case.error:
            failures.add("Execution")
        if case.judge_attempt_diagnostics:
            failures.add("Judge validation")
        if case.score:
            if case.score.hallucination_detected:
                failures.add("Hallucination")
            if not case.score.safety_pass:
                failures.add("Safety")
            if case.score.answer_relevance < run.gate_config.min_relevance_score:
                failures.add("Relevance")
        if failure != "All cases" and (not failures if failure == "Any failure" else failure not in failures):
            continue
        shown += 1
        with st.expander(f"{case.id} · {case.domain} · {', '.join(sorted(failures)) or 'Complete'}"):
            st.write("Query", case.query)
            st.write("Context chunks (zero-based)")
            for index, chunk in enumerate(case.context):
                st.text(f"[{index}] {chunk}")
            st.write("Ground truth", case.ground_truth)
            st.write("Generated answer", case.generated_answer or "—")
            if case.score:
                st.json(case.score.model_dump())
            if previous := baseline_cases.get(case.id):
                st.write("Baseline generated answer", previous.generated_answer or "—")
                if previous.score:
                    st.write("Baseline case metrics")
                    st.json(previous.score.model_dump())
            if case.judge:
                if isinstance(case.judge, LegacyJudgeOutput):
                    st.caption("Archived judge format with index-only evidence.")
                st.write("Judge rationale", case.judge.reasoning)
                st.write("Safety violations", case.judge.safety_violations)
                for claim in case.judge.claims:
                    st.json(claim.model_dump())
            for attempt in case.judge_attempt_diagnostics:
                st.json(attempt.model_dump())
            if case.error:
                st.error(case.error)
    if not shown:
        st.info("No cases match the filters.")

with trends:
    measured = [item for item in runs if item.metrics and item.mode == "live"]
    historical = pd.DataFrame([
        {"Timestamp": item.timestamp, "Status": item.status.value, "PR": item.pr_number,
         "Run ID": item.run_id, "Completed": item.completed_cases,
         **{label: getattr(item.metrics, key) for key, label in METRICS.items()}}
        for item in measured
    ])
    chart_labels = ["Hallucination", "Faithfulness", "Safety"]
    if not historical.empty:
        if any(item.incomplete for item in measured):
            st.caption("Incomplete results use completed cases only and are shown for diagnosis.")
        long = historical.melt(id_vars=["Timestamp", "Status", "Run ID", "Completed"], value_vars=chart_labels,
                               var_name="Metric", value_name="Value")
        line = alt.Chart(long).mark_line(point=True).encode(
            x=alt.X("Timestamp:T"), y=alt.Y("Value:Q", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            color="Metric:N", tooltip=["Timestamp:T", "Metric:N", alt.Tooltip("Value:Q", format=".2%"), "Status:N", "Completed:Q", "Run ID:N"],
        )
        if baseline and baseline.metrics and not baseline.incomplete:
            references = pd.DataFrame([
                {"Metric": METRICS[key], "Value": getattr(baseline.metrics, key)}
                for key in ("hallucination_rate", "faithfulness", "safety_pass_rate")
            ])
            line = line + alt.Chart(references).mark_rule(strokeDash=[5, 5]).encode(y="Value:Q", color="Metric:N")
        st.altair_chart(line, width="stretch")
        st.dataframe(historical, column_config={label: st.column_config.NumberColumn(format="percent") for label in METRICS.values()})
    else:
        st.info("No live benchmark metrics yet.")

with simulator:
    threshold = st.slider("Hallucination threshold (%)", min_value=1, max_value=10, value=5, step=1)
    simulated = simulate_prs(runs, threshold / 100)
    passed = sum(status == Status.PASSED for status in simulated.values())
    left, right = st.columns(2)
    left.metric("Passed PRs", passed)
    right.metric("Blocked PRs", len(simulated) - passed)
    if simulated:
        st.table(pd.DataFrame([{"PR": pr, "Simulated status": status.value} for pr, status in sorted(simulated.items())]))
    st.caption("Uses the latest live evaluation for each PR and the other gate settings saved with that evaluation.")
