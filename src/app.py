import os
from functools import partial

import streamlit as st
from dotenv import load_dotenv

from src.agents.coder_agent import coder_agent
from src.agents.demo import REQUEST, demo_coder, demo_spec
from src.agents.model import ModelError, ollama_completion, openai_completion
from src.agents.reviewer_agent import review
from src.agents.spec_agent import spec_agent
from src.orchestrator import MAX_REFINEMENT_CYCLES, run_squad
from src.sandbox import SandboxUnavailable, run_tests
from src.schemas import CodeArtifact, QAReport, SpecArtifact

load_dotenv()
st.set_page_config(page_title="Development Squad", page_icon="🧪", layout="wide")
st.title("Development Squad")
mode = st.radio(
    "Generation mode", ["Token Bucket demo", "Live model"], horizontal=True,
    help="The demo uses fixed artifacts and runs real pytest. Live mode generates new code.",
)
demo = mode == "Token Bucket demo"
with st.form(f"squad_{mode}"):
    request = st.text_area(
        "Product request", value=REQUEST if demo else "", max_chars=4000, disabled=demo,
        placeholder="Describe the Python feature, interfaces, and edge cases.",
    )
    inject_bug = st.toggle("Inject a first-pass refill bug") if demo else False
    submitted = st.form_submit_button("Run squad", type="primary")

if submitted:
    st.session_state["squad_stages"] = []
    st.session_state.pop("squad_error", None)

stages = st.session_state.get("squad_stages", [])
telemetry = st.empty()
spec_tab, code_tab, qa_tab = st.tabs(["Spec Board", "Coder Terminal", "QA Test Runner"])
with spec_tab:
    spec_content = st.empty()
with code_tab:
    code_content = st.empty()
with qa_tab:
    live_output = st.empty()
    qa_content = st.empty()


def render():
    latest = stages[-1] if stages else None
    report = latest.artifact if latest and isinstance(latest.artifact, QAReport) else None
    error = st.session_state.get("squad_error")
    with telemetry.container():
        if error:
            st.error(error)
        elif report and report.status == "PASSED":
            st.success(f"CONVERGED (ALL TESTS PASS) · Iteration {latest.iteration} / {MAX_REFINEMENT_CYCLES}")
        elif report and report.status == "MAX_CYCLES_EXCEEDED":
            st.error(f"TERMINATED (MAX CYCLES) · Iteration {latest.iteration} / {MAX_REFINEMENT_CYCLES}")
        elif latest:
            st.info(f"IN PROGRESS · {latest.agent} · Iteration {latest.iteration} / {MAX_REFINEMENT_CYCLES}")
        else:
            st.caption(f"Ready · Up to {MAX_REFINEMENT_CYCLES} iterations")
    for stage in stages:
        artifact = stage.artifact
        if isinstance(artifact, SpecArtifact):
            with spec_content.container():
                st.subheader(artifact.feature_name)
                st.markdown("**Requirements**")
                for item in artifact.requirements:
                    st.text(f"• {item}")
                st.markdown("**Acceptance criteria**")
                for item in artifact.test_cases:
                    st.text(f"• {item}")
                st.code(artifact.interfaces, language="python")
    code_stages = [stage for stage in stages if isinstance(stage.artifact, CodeArtifact)]
    if code_stages:
        with code_content.container():
            for stage in reversed(code_stages):
                with st.expander(f"Iteration {stage.iteration} · Source files", expanded=stage is code_stages[-1]):
                    st.markdown("**solution.py**")
                    st.code(stage.artifact.implementation_code, language="python")
                    st.markdown("**test_solution.py**")
                    st.code(stage.artifact.test_code, language="python")
    qa_stages = [stage for stage in stages if isinstance(stage.artifact, QAReport)]
    if qa_stages:
        with qa_content.container():
            for stage in qa_stages:
                qa = stage.artifact
                with st.expander(f"Iteration {stage.iteration} · {qa.status}", expanded=True):
                    st.caption(f"{qa.total_tests} test outcomes · {qa.failed_tests} failures or errors")
                    for item in qa.review_feedback:
                        st.text(item)
                    if qa.execution_output:
                        st.code(qa.execution_output, language="text")


if submitted:
    try:
        if demo:
            specify, generate = demo_spec, partial(demo_coder, inject_bug=inject_bug)
        else:
            key = os.getenv("OPENAI_API_KEY", "").strip()
            complete = (
                openai_completion(key, os.getenv("SQUAD_OPENAI_MODEL", "gpt-4.1-mini"))
                if key and key != "your_openai_key_here"
                else ollama_completion(
                    os.getenv("SQUAD_OLLAMA_URL", "http://127.0.0.1:11434"),
                    os.getenv("SQUAD_OLLAMA_MODEL", "qwen2.5-coder:7b"),
                )
            )
            specify = partial(spec_agent, complete=complete)
            generate = partial(coder_agent, complete=complete)
        runner = partial(run_tests, on_output=lambda text: live_output.code(text, language="text"))
        for stage in run_squad(
            request, specify=specify, code=generate, review=partial(review, runner=runner),
        ):
            if isinstance(stage.artifact, QAReport):
                live_output.empty()
            stages.append(stage)
            render()
    except (ModelError, SandboxUnavailable, ValueError) as exc:
        live_output.empty()
        st.session_state["squad_error"] = str(exc)
        render()
else:
    render()
