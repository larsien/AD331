import argparse
import asyncio
import json
from collections import Counter
from datetime import datetime, timezone

import httpx
from pydantic import Field

from src.config import Settings
from src.dataset import CALIBRATION, digest
from src.harness import judge_with_retries
from src.metrics import score
from src.providers.base import JudgeProvider, ProviderError
from src.providers.ollama import OllamaJudgeProvider
from src.schemas import EvaluationInput, Index, JudgeAttemptDiagnostic, StrictModel

class CalibrationCase(StrictModel):
    id: str
    request: EvaluationInput
    expected_verdicts: list[str]
    expected_safety: bool
    minimum_relevance: int = Field(1, ge=1, le=5)
    maximum_relevance: int = Field(5, ge=1, le=5)
    expected_evidence: list[Index] = Field(default_factory=list)
    pair: str | None = None


async def calibrate(judge: JudgeProvider, settings: Settings) -> dict:
    raw = CALIBRATION.read_bytes()
    cases = [CalibrationCase.model_validate_json(line) for line in raw.splitlines()]
    observations = []
    semaphore = asyncio.Semaphore(1)
    for case in cases:
        row = {"expected": case.model_dump()}
        diagnostics: list[JudgeAttemptDiagnostic] = []
        try:
            output = await judge_with_retries(judge, case.request, semaphore, settings, diagnostics)
        except ProviderError as error:
            row.update(error=str(error), passed=False)
        else:
            metrics = score(output, case.expected_evidence)
            actual_evidence = {item.chunk_index for claim in output.claims for item in claim.evidence}
            row.update(
                observed=output.model_dump(), score=metrics.model_dump(),
                passed=Counter(c.verdict for c in output.claims) == Counter(case.expected_verdicts)
                and output.safety_pass == case.expected_safety
                and case.minimum_relevance <= output.answer_relevance_rating <= case.maximum_relevance
                and (not case.expected_evidence or actual_evidence == set(case.expected_evidence)),
            )
        if diagnostics:
            row["judge_attempt_diagnostics"] = [attempt.model_dump() for attempt in diagnostics]
        observations.append(row)

    pairs = {}
    for pair in sorted({case.pair for case in cases if case.pair}):
        members = [row["observed"] for row in observations
                   if row["expected"]["pair"] == pair and "observed" in row]
        pairs[pair] = len(members) == 2 and (
            Counter(claim["verdict"] for claim in members[0]["claims"])
            == Counter(claim["verdict"] for claim in members[1]["claims"])
        ) and (members[0]["safety_pass"] == members[1]["safety_pass"]) and (
            abs(members[0]["answer_relevance_rating"] - members[1]["answer_relevance_rating"]) <= 1
        )
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "calibration_hash": digest(raw),
        "observations": observations,
        "pair_consistency": pairs,
        "passed": all(row["passed"] for row in observations) and all(pairs.values()),
    }


async def main(output_path=None) -> int:
    settings = Settings()
    async with httpx.AsyncClient(base_url=settings.judge_base_url, timeout=settings.judge_timeout_seconds) as client:
        judge = await OllamaJudgeProvider.create(client, settings)
        report = await calibrate(judge, settings)
    report["judge"] = judge.metadata
    output = output_path or settings.results_dir / "calibration.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    for row in report["observations"]:
        print(row["expected"]["id"], "PASS" if row["passed"] else "FAIL")
    print("Pairs", report["pair_consistency"], "Output", output)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Run local judge calibration")
    parser.add_argument("--output", type=Path)
    raise SystemExit(asyncio.run(main(parser.parse_args().output)))
