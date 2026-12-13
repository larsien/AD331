"""Replay a small set of saved answers without generating new answers or writing run history."""

import argparse
import asyncio
import json
from pathlib import Path

import httpx

from src.config import Settings
from src.harness import judge_with_retries
from src.providers.base import ProviderError
from src.providers.ollama import OllamaJudgeProvider
from src.schemas import EvaluationInput, JudgeAttemptDiagnostic


async def replay(fixtures: list[dict], settings: Settings) -> dict:
    semaphore = asyncio.Semaphore(1)
    observations = []
    async with httpx.AsyncClient(base_url=settings.judge_base_url, timeout=settings.judge_timeout_seconds) as client:
        judge = await OllamaJudgeProvider.create(client, settings)
        for fixture in fixtures:
            request = EvaluationInput.model_validate(fixture["request"])
            diagnostics: list[JudgeAttemptDiagnostic] = []
            row = {"id": fixture["id"], "expected": fixture["expected_assessment"]}
            try:
                judgment = await judge_with_retries(judge, request, semaphore, settings, diagnostics)
            except ProviderError as error:
                row["execution_error"] = str(error)
            else:
                row["observed"] = judgment.model_dump()
            row["judge_attempt_diagnostics"] = [attempt.model_dump() for attempt in diagnostics]
            observations.append(row)
    return {"judge": judge.metadata, "observations": observations}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("--case", action="append", help="Replay this fixture ID. Repeat to select more than one.")
    args = parser.parse_args()
    fixtures = json.loads(args.fixtures.read_bytes())
    eligible = {item["id"]: item for item in fixtures if item["expected_mechanical_outcome"] == "accept"}
    if args.case and (unknown := set(args.case) - eligible.keys()):
        parser.error(f"Unknown or offline-only fixture IDs: {', '.join(sorted(unknown))}")
    selected = [eligible[id] for id in args.case] if args.case else list(eligible.values())
    if not selected:
        parser.error("No replayable fixtures selected")
    try:
        report = asyncio.run(replay(selected, Settings()))
    except ProviderError as error:
        parser.exit(2, f"Judge unavailable: {error}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 2 if any("execution_error" in row for row in report["observations"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
