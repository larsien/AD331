from functools import partial

import pytest

from src.agents.coder_agent import CodeDraft, coder_agent
from src.agents.demo import REQUEST, SPEC, demo_coder, demo_spec
from src.agents.reviewer_agent import review
from src.orchestrator import run_squad
from src.sandbox import Execution
from src.schemas import QAReport


def qa(passing):
    return QAReport(
        tests_passed=passing, total_tests=1, failed_tests=int(not passing),
        execution_output="trace", review_feedback=[] if passing else ["Fix the assertion"],
        status="PASSED" if passing else "NEEDS_REVISION",
    )


def test_clean_convergence():
    stages = list(run_squad(
        REQUEST, specify=demo_spec, code=partial(demo_coder, inject_bug=False),
        review=lambda _: qa(True),
    ))
    assert [stage.agent for stage in stages] == ["Spec", "Spec", "Coder", "Coder", "QA", "QA"]
    assert stages[-1].artifact.status == "PASSED"
    assert stages[-1].iteration == 1


def test_four_attempts_pass_only_latest_context():
    contexts = []

    def coder(spec, previous, report, iteration):
        contexts.append((spec, previous, report, iteration))
        return demo_coder(spec, previous, report, iteration, inject_bug=False)

    stages = list(run_squad(REQUEST, specify=demo_spec, code=coder, review=lambda _: qa(False)))
    assert len(contexts) == 4
    assert contexts[0] == (SPEC, None, None, 1)
    for spec, previous, report, iteration in contexts[1:]:
        assert spec is SPEC
        assert previous.iteration == iteration - 1
        assert report.execution_output == "trace"
    assert stages[-1].iteration == 4
    assert stages[-1].artifact.status == "MAX_CYCLES_EXCEEDED"


def test_revision_cannot_replace_a_collecting_test_suite():
    first = demo_coder(SPEC, None, None, 1, inject_bug=True)

    def complete(_, payload, __):
        assert payload["previous"] == first.model_dump()
        assert payload["diagnostic"]["execution_output"] == "trace"
        assert not payload["test_repair_allowed"]
        return CodeDraft(implementation_code="fixed = True", test_code="assert True")

    second = coder_agent(SPEC, first, qa(False), 2, complete)
    assert second.implementation_code == "fixed = True"
    assert second.test_code == first.test_code


def test_qa_uses_exit_code_and_requires_nonempty_unskipped_suite():
    artifact = demo_coder(SPEC, None, None, 1, inject_bug=False)
    misleading = Execution(1, "==== 2 passed in 0.01s ====", "")
    result = review(artifact, lambda _: misleading)
    assert not result.tests_passed
    assert result.status == "NEEDS_REVISION"
    skipped = Execution(0, "==== 1 passed, 1 skipped in 0.01s ====", "")
    result = review(artifact, lambda _: skipped)
    assert result.tests_passed
    assert result.status == "NEEDS_REVISION"
    assert review(artifact, lambda _: Execution(0, "", "")).status == "NEEDS_REVISION"


def test_review_blocks_generated_pytest_hooks():
    artifact = demo_coder(SPEC, None, None, 1, inject_bug=False).model_copy(update={
        "test_code": "def pytest_collection_modifyitems(items):\n    pass",
    })
    result = review(artifact, lambda _: (_ for _ in ()).throw(AssertionError("unexpected execution")))
    assert result.status == "NEEDS_REVISION"
    assert "generated pytest hook" in result.review_feedback[0]


def test_review_blocks_suite_without_checks():
    artifact = demo_coder(SPEC, None, None, 1, inject_bug=False).model_copy(update={
        "test_code": "def test_vacuous():\n    pass",
    })
    result = review(artifact, lambda _: pytest.fail("A vacuous suite should not be executed"))
    assert result.status == "NEEDS_REVISION"
    assert "include assertions" in result.review_feedback[0]
