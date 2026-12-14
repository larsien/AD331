import pytest
from pydantic import ValidationError

from src.agents.demo import SPEC
from src.schemas import CodeArtifact, QAReport, SpecArtifact


@pytest.mark.parametrize("artifact", [
    SPEC,
    CodeArtifact(implementation_code="x = 1", test_code="assert True", iteration=1),
    QAReport(tests_passed=True, total_tests=1, failed_tests=0, execution_output="",
             review_feedback=[], status="PASSED"),
])
def test_artifacts_round_trip_and_reject_extras(artifact):
    assert type(artifact).model_validate_json(artifact.model_dump_json()) == artifact
    with pytest.raises(ValidationError):
        type(artifact).model_validate({**artifact.model_dump(), "history": []})


def test_rejects_invalid_fields_and_inconsistent_signoff():
    with pytest.raises(ValidationError):
        SpecArtifact.model_validate({**SPEC.model_dump(), "test_cases": []})
    with pytest.raises(ValidationError):
        CodeArtifact(implementation_code="x = 1", test_code="assert True", iteration="1")
    with pytest.raises(ValidationError):
        QAReport(tests_passed=False, total_tests=0, failed_tests=0, execution_output="",
                 review_feedback=[], status="PASSED")
