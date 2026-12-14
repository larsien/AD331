"""AD331 State-Graph ReAct Agent — Streamlit demo UI.

Chat + configurable thread_id, active node / execution history / iteration,
inspectable checkpoint JSON, fingerprint-bound approval card, and a
failing-tool toggle for the circuit-breaker demo. Backend: src/agent.
"""

from __future__ import annotations

import os
import sys
import uuid

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.agent.service import AgentService  # noqa: E402

SCENARIO = (
    "Check the current error rate on the auth-service. "
    "If it's over 5%, scale its replicas to 10 and transfer $1,500 to Vendor V-8812."
)
METRICS_ONLY = "Show me the metrics for auth-service"

st.set_page_config(page_title="AD331 State-Graph Agent", layout="wide")
st.title("AD331 — State-Graph ReAct Agent")
st.caption("Simulated tools only — no real infrastructure or money movement.")

service: AgentService = st.session_state.setdefault("service", AgentService())
chat: list[dict] = st.session_state.setdefault("chat", [])
submitted: set[str] = st.session_state.setdefault("submitted_fingerprints", set())

# --- sidebar: session, execution observability, toggles ----------------------
st.sidebar.header("Session")
# Initialize before the widget exists; mutate only via on_click callbacks
# (callbacks run before widget instantiation, direct assignment after it
# raises StreamlitWidgetAlreadyInstantiatedError).
st.session_state.setdefault("thread_id_input", "demo-thread-1")


def _new_session() -> None:
    st.session_state["thread_id_input"] = f"demo-{uuid.uuid4().hex[:8]}"
    st.session_state["chat"] = []
    st.session_state["submitted_fingerprints"] = set()
    st.session_state.pop("last_result", None)
    st.session_state.pop("_fail_applied", None)


thread_id = st.sidebar.text_input("Thread / session ID", key="thread_id_input")
st.sidebar.button("New session", on_click=_new_session)

fail_enabled = st.sidebar.checkbox(
    "Simulate failing tool (circuit-breaker demo)", value=False, key="fail_toggle"
)
if st.session_state.get("_fail_applied") != (thread_id, fail_enabled):
    service.set_failing_toggle(thread_id, fail_enabled)
    st.session_state["_fail_applied"] = (thread_id, fail_enabled)

last = st.session_state.get("last_result")
state_values = getattr(last, "state", {}) or {}
st.sidebar.header("Execution")
st.sidebar.metric("Iteration", f"{state_values.get('iteration', 0)} / 6")
st.sidebar.write(f"**Active node:** `{state_values.get('active_node', '—')}`")
st.sidebar.write(f"**Status:** `{getattr(last, 'status', '—')}`")
st.sidebar.subheader("Execution history")
for i, node in enumerate(getattr(last, "execution_history", []) or []):
    st.sidebar.text(f"{i + 1}. {node}")
with st.sidebar.expander("Checkpoint state JSON"):
    try:
        st.code(service.get_state_json(thread_id), language="json")
    except Exception as exc:  # thread may not exist before the first message
        st.write(f"No checkpoint yet ({exc})")


# --- result handling ----------------------------------------------------------
def apply_result(result, notice_prefix: str = "") -> None:
    st.session_state["last_result"] = result
    if result.notice:
        st.info(result.notice)
    if result.pending_approval:
        p = result.pending_approval
        chat.append({
            "role": "assistant",
            "content": (
                f"Awaiting approval for **{p['tool']}** {p['args']} "
                f"(risk: {p['risk']}). Approve or reject below — approval is "
                f"bound to fingerprint `{p['fingerprint'][:12]}…`."
            ),
        })
    elif result.final_answer:
        chat.append({"role": "assistant", "content": result.final_answer})
    if notice_prefix:
        st.caption(notice_prefix)


def send_text(text: str) -> None:
    chat.append({"role": "user", "content": text})
    apply_result(service.send_message(thread_id, text))


# --- chat ---------------------------------------------------------------------
for msg in chat:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

col1, col2 = st.columns(2)
if col1.button("Run assignment scenario (error rate → scale to 10 + $1,500 wire)"):
    send_text(SCENARIO)
    st.rerun()
if col2.button("Check auth-service metrics only"):
    send_text(METRICS_ONLY)
    st.rerun()

if prompt := st.chat_input("Ask for metrics, a balance check, scaling, or a wire transfer…"):
    send_text(prompt)
    st.rerun()

# --- approval card --------------------------------------------------------------
pending = getattr(last, "pending_approval", None) if last else None
if pending:
    fingerprint = pending["fingerprint"]
    with st.container(border=True):
        st.subheader(f"Approval required: `{pending['tool']}`")
        st.write(f"**Risk:** {pending['risk']}")
        st.write("**Parameters:**")
        st.json(pending["args"])
        st.write(f"**Fingerprint:** `{fingerprint[:16]}…` (call `{pending.get('call_id', '?')}`)")
        st.caption("Approving authorizes only this exact call with these exact arguments.")
        already = fingerprint in submitted
        b1, b2 = st.columns(2)
        if b1.button("Approve", key=f"approve-{fingerprint}", disabled=already):
            submitted.add(fingerprint)
            apply_result(service.resume_approval(thread_id, "approve", fingerprint))
            st.rerun()
        if b2.button("Reject", key=f"reject-{fingerprint}", disabled=already):
            submitted.add(fingerprint)
            apply_result(service.resume_approval(thread_id, "reject", fingerprint))
            st.rerun()
        if already:
            st.info("This approval was already submitted for this session.")
