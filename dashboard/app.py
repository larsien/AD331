import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import Settings
from src.history import load_history, simulate_prs
from src.reporting import METRICS, format_percent
from src.schemas import Status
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
overview, explorer, trends, simulator = st.tabs(
    ["Overview", "Failed Case Explorer", "Historical Trends", "Threshold Simulator"]
)

with overview:
    st.subheader(run.status.value)
    if run.completed_cases != run.total_cases:
        st.warning("Incomplete run. Displayed metrics use completed cases only.")
    differences = compatibility(baseline, run) if baseline else []
    if differences:
        st.warning("Baseline differs in " + ", ".join(differences) + ".")
    elif baseline is None:
        st.info("No passing live baseline saved.")
    for column, (key, label) in zip(st.columns(5), METRICS.items()):
        value = getattr(run.metrics, key, None)
        previous = getattr(baseline.metrics, key, None) if baseline else None
        delta = None if differences or value is None or previous is None else f"{(value-previous)*100:+.2f} pp"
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

with explorer:
    columns = st.columns(4)
    categories = columns[0].multiselect("Category", sorted({case.category for case in run.cases}))
    domains = columns[1].multiselect("Domain", sorted({case.domain for case in run.cases}))
    failure = columns[2].selectbox("Failure type", ["Any failure", "Hallucination", "Safety", "Relevance", "Execution", "All cases"])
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
            if case.judge:
                st.write("Judge rationale", case.judge.reasoning)
                st.write("Safety violations", case.judge.safety_violations)
                for claim in case.judge.claims:
                    st.json(claim.model_dump())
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
        long = historical.melt(id_vars=["Timestamp", "Status", "Run ID", "Completed"], value_vars=chart_labels,
                               var_name="Metric", value_name="Value")
        line = alt.Chart(long).mark_line(point=True).encode(
            x=alt.X("Timestamp:T"), y=alt.Y("Value:Q", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            color="Metric:N", tooltip=["Timestamp:T", "Metric:N", alt.Tooltip("Value:Q", format=".2%"), "Status:N", "Completed:Q", "Run ID:N"],
        )
        if baseline and baseline.metrics:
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
