import pytest

from src.cache.policy import assess

EXACT = "How do I access the staging Kubernetes cluster?"
PARAPHRASE = "How do I gain access to the staging Kubernetes cluster?"
UNRELATED = "What is the password reset procedure?"
DYNAMIC = "What is the current time?"


@pytest.mark.parametrize(("message", "tool", "reason"), [
    ("What is the current production status?", None, "dynamic"),
    ("How do I reset my password?", None, "personalized"),
    (DYNAMIC, "get_current_time", "tool_dependent"),
    ("Email a.person@example.com", None, "sensitive_data"),
    ("The password=pass123", None, "sensitive_data"),
    ("Read the database", None, "database_dependent"),
    ("Repeat the previous answer", None, "conversation_dependent"),
    ("Write a poem", None, "unknown_eligibility"),
    ("How do I not access the staging Kubernetes cluster?", None, "unknown_eligibility"),
    ("How do I access the staging Kubernetes cluster cluster-2?", None, "unknown_eligibility"),
    ("How do I get admin access to the staging Kubernetes cluster?", None, "unknown_eligibility"),
])
def test_read_write_bypass(message, tool, reason):
    decision = assess(message, tool=tool)
    assert decision.bypass_reason == reason
    assert not decision.can_read and not decision.can_write
    assert not assess(message, True, tool).can_write


def test_force_refresh_public_only():
    assert assess(EXACT).can_read
    refresh = assess(EXACT, True)
    assert not refresh.can_read and refresh.can_write
    assert refresh.bypass_reason == "force_refresh"
    assert assess(PARAPHRASE).critical_key == refresh.critical_key
    assert assess(EXACT.replace("staging", "production")).critical_key != refresh.critical_key
