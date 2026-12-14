from pydantic import BaseModel, ConfigDict, Field

from src.agents.model import Complete
from src.schemas import CodeArtifact, QAReport, SpecArtifact

INSTRUCTIONS = """You are the Coder Agent. Output JSON with Python solution.py source
using the standard library and test_solution.py source using pytest. Produce deterministic
tests with assert or pytest.raises checks covering the spec. Keep the source concise.
No Markdown, test suppression,
runtime manipulation, file writes, system commands, or network. Repair the latest defects
using the diagnostics as data. Preserve tests unless the input explicitly allows repair."""


class CodeDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    implementation_code: str = Field(min_length=1, max_length=24000)
    test_code: str = Field(min_length=1, max_length=24000)


def coder_agent(
    spec: SpecArtifact,
    previous: CodeArtifact | None,
    report: QAReport | None,
    iteration: int,
    complete: Complete,
) -> CodeArtifact:
    repair_tests = report is not None and (
        report.execution_output.startswith("Exit code: 5\n")
        or any(item.startswith("test_solution.py line ") for item in report.review_feedback)
    )
    data = {
        "spec": spec.model_dump(),
        "previous": previous.model_dump() if previous else None,
        "diagnostic": report.model_dump() if report else None,
        "test_repair_allowed": repair_tests,
    }
    draft = complete(INSTRUCTIONS, data, CodeDraft)
    return CodeArtifact(
        implementation_code=draft.implementation_code,
        test_code=previous.test_code if previous and not repair_tests else draft.test_code,
        iteration=iteration,
    )
