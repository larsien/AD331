"""Streamlit AppTest regressions for D9 (memory) and D10 (New Session crash).

Drives the real app (default planner from env = deterministic mock) through
chat_input and actual button clicks — no scripted LLM responses.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).parent.parent / "streamlit_app.py")


def _load_app():
    at = AppTest.from_file(APP_PATH, default_timeout=120).run()
    assert not at.exception, at.exception
    thread = f"apptest-{uuid.uuid4().hex[:8]}"
    at.text_input[0].set_value(thread).run()
    assert not at.exception, at.exception
    return at, thread


def _send(at, text):
    at.chat_input[0].set_value(text).run()
    assert not at.exception, at.exception
    return at.session_state["last_result"]


def test_app_name_memory_three_turns():
    at, _thread = _load_app()
    r1 = _send(at, "What is the current error rate of auth-service?")
    assert "query_service_metrics" in (r1.final_answer or "")
    r2 = _send(at, "My name is Alice.")
    assert "Alice" in (r2.final_answer or "")
    assert "error_rate_percent" not in (r2.final_answer or "")
    r3 = _send(at, "what is my name")
    assert r3.final_answer == "Your name is Alice."
    service = at.session_state["service"]
    assert len(service.registry.infra.executions_of("query_service_metrics")) == 1


def test_app_new_session_click_and_thread_restore():
    at, thread_a = _load_app()
    _send(at, "My name is Alice.")
    assert _send(at, "what is my name").final_answer == "Your name is Alice."

    new_button = [b for b in at.button if b.label == "New session"][0]
    at = new_button.click().run()
    assert not at.exception, at.exception
    thread_b = at.session_state["thread_id_input"]
    assert thread_b != thread_a
    assert at.session_state["chat"] == []

    # Fresh thread: no cross-session leakage.
    assert "haven't told me" in (_send(at, "what is my name").final_answer or "")

    # Switching back restores thread A's checkpointed conversation.
    at.text_input[0].set_value(thread_a).run()
    assert not at.exception, at.exception
    result = _send(at, "what is my name")
    assert result.final_answer == "Your name is Alice."
