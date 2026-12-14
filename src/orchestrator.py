from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Literal

from src.schemas import CodeArtifact, QAReport, SpecArtifact

MAX_REFINEMENT_CYCLES = 4
Specify = Callable[[str], SpecArtifact]
Code = Callable[[SpecArtifact, CodeArtifact | None, QAReport | None, int], CodeArtifact]
Review = Callable[[CodeArtifact], QAReport]


@dataclass(frozen=True)
class Stage:
    agent: Literal["Spec", "Coder", "QA"]
    iteration: int = 0
    artifact: SpecArtifact | CodeArtifact | QAReport | None = None


def run_squad(
    request: str, *, specify: Specify, code: Code, review: Review,
) -> Iterator[Stage]:
    request = request.strip()
    if not 1 <= len(request) <= 4000:
        raise ValueError("Enter a feature request between 1 and 4,000 characters.")
    yield Stage("Spec")
    spec = specify(request)
    yield Stage("Spec", artifact=spec)

    previous = report = None
    for iteration in range(1, MAX_REFINEMENT_CYCLES + 1):
        yield Stage("Coder", iteration)
        previous = code(spec, previous, report, iteration)
        if previous.iteration != iteration:
            raise ValueError("Coder artifact iteration disagrees with the orchestrator.")
        yield Stage("Coder", iteration, previous)
        yield Stage("QA", iteration)
        report = review(previous)
        if iteration == MAX_REFINEMENT_CYCLES and report.status != "PASSED":
            report = QAReport.model_validate({
                **report.model_dump(), "status": "MAX_CYCLES_EXCEEDED",
            })
        yield Stage("QA", iteration, report)
        if report.status == "PASSED":
            return
