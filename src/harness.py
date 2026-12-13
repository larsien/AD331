import argparse
import asyncio
import os
import subprocess
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

import httpx

from src.config import ROOT, GateConfig, Settings
from src.dataset import CALIBRATION, digest, load_benchmark
from src.metrics import aggregate, score
from src.providers.base import GeneratorProvider, InvalidJudgeOutput, JudgeProvider, ProviderError, TransientProviderError
from src.providers.codex import CodexCLIProvider
from src.providers.mock import MockGeneratorProvider, MockJudgeProvider
from src.providers.ollama import OllamaJudgeProvider
from src.quality_gate import evaluate_gates
from src.schemas import CaseResult, EvalCase, EvaluationInput, GenerationInput, JudgeAttemptDiagnostic, JudgeOutput, Status

T = TypeVar("T")
SYSTEM_PROMPT = ROOT / "prompts/system_prompt.txt"


async def retry(
    operation: Callable[[], Awaitable[T]], semaphore: asyncio.Semaphore, timeout: float, settings: Settings
) -> T:
    for attempt in range(settings.max_retries + 1):
        try:
            async with semaphore:
                return await asyncio.wait_for(operation(), timeout)
        except (TransientProviderError, TimeoutError) as error:
            if attempt == settings.max_retries:
                if isinstance(error, TimeoutError):
                    raise TransientProviderError("Provider call timed out") from error
                raise
        except OSError as error:
            raise ProviderError(f"Provider I/O failure ({type(error).__name__})") from error
        await asyncio.sleep(settings.retry_base_delay_seconds * 2**attempt)
    raise AssertionError("retry loop did not execute")


async def judge_with_retries(
    judge: JudgeProvider, request: EvaluationInput, semaphore: asyncio.Semaphore,
    settings: Settings, diagnostics: list[JudgeAttemptDiagnostic],
) -> JudgeOutput:
    attempt = 0
    feedback = ""

    async def judge_once() -> JudgeOutput:
        nonlocal attempt, feedback
        attempt += 1
        try:
            return await judge.evaluate(request, validation_feedback=feedback)
        except InvalidJudgeOutput as error:
            diagnostics.append(JudgeAttemptDiagnostic(attempt=attempt, issues=error.issues))
            feedback = "; ".join(f"{issue.location}: {issue.message}" for issue in error.issues[:3])
            raise

    return await retry(judge_once, semaphore, settings.judge_timeout_seconds, settings)


async def evaluate_cases(
    cases: list[EvalCase], prompt: str, generator: GeneratorProvider, judge: JudgeProvider, settings: Settings
) -> list[CaseResult]:
    case_slots = asyncio.Semaphore(settings.max_concurrency)
    generator_slots = asyncio.Semaphore(settings.generator_concurrency)
    judge_slots = asyncio.Semaphore(settings.judge_concurrency)

    async def evaluate(case: EvalCase) -> CaseResult:
        async with case_slots:
            started = time.monotonic()
            result = CaseResult(**case.model_dump(include={"id", "category", "domain", "query", "context", "ground_truth"}))
            stage = "generation"
            try:
                request = GenerationInput(system_prompt=prompt, query=case.query, context=case.context)
                generated = await retry(lambda: generator.generate(request), generator_slots,
                                        settings.generator_timeout_seconds, settings)
                result.generated_answer = generated.answer
                result.generator_model = generated.model
                stage = "judgment"
                evaluation = EvaluationInput(query=case.query, context=case.context, ground_truth=case.ground_truth,
                                             answer=generated.answer)

                judgment = await judge_with_retries(judge, evaluation, judge_slots, settings,
                                                    result.judge_attempt_diagnostics)
                result.judge = judgment
                result.score = score(judgment, case.relevant_context_indices)
                result.status = "COMPLETED"
            except ProviderError as error:
                result.error = f"{stage}: {error}"
            finally:
                result.latency_seconds = time.monotonic() - started
            return result

    return list(await asyncio.gather(*(evaluate(case) for case in cases)))


def git_value(*args: str) -> str | None:
    result = subprocess.run(["git", *args], cwd=ROOT, check=False, capture_output=True, text=True)
    return result.stdout.strip() or None


async def run(settings: Settings, limit: int | None):
    from src.storage import RunResult

    started = time.monotonic()
    timestamp = datetime.now(timezone.utc)
    commit_sha = os.getenv("EVALUATION_COMMIT_SHA") or git_value("rev-parse", "HEAD")
    branch = os.getenv("EVALUATION_BRANCH") or git_value("branch", "--show-current")
    raw_prompt = SYSTEM_PROMPT.read_bytes()
    cases, dataset_hash = load_benchmark()
    generator = CodexCLIProvider(settings) if settings.generator_provider == "codex" else MockGeneratorProvider()
    errors = []
    results = []
    judge_metadata: dict = {"provider": settings.judge_provider, "model": settings.judge_model or None}
    async with httpx.AsyncClient(base_url=settings.judge_base_url, timeout=settings.judge_timeout_seconds) as client:
        try:
            judge = (await OllamaJudgeProvider.create(client, settings)
                     if settings.judge_provider == "ollama" else MockJudgeProvider())
            judge_metadata = judge.metadata
            if isinstance(judge, OllamaJudgeProvider) and limit is None:
                calibration_file = settings.results_dir / "calibration.json"
                if not calibration_file.exists():
                    calibration_file = ROOT / "results/judge-calibration.json"
                from src.storage import verify_calibration
                verify_calibration(calibration_file, judge.metadata, digest(CALIBRATION.read_bytes()))
            results = await evaluate_cases(cases[:limit], raw_prompt.decode(), generator, judge, settings)
        except ProviderError as error:
            errors.append(str(error))
    errors.extend(f"{result.id}: {result.error}" for result in results if result.error)
    settings_gate = GateConfig.model_validate(settings.model_dump(include=set(GateConfig.model_fields)))
    metrics = aggregate([result.score for result in results if result.score])
    completed = sum(result.status == "COMPLETED" for result in results)
    status, checks = evaluate_gates(metrics, completed, len(cases), settings_gate)
    pr_number = os.getenv("EVALUATION_PR_NUMBER")
    return RunResult(
        run_id=f"{timestamp:%Y%m%dT%H%M%SZ}-{uuid4().hex[:12]}", timestamp=timestamp,
        duration_seconds=time.monotonic() - started, commit_sha=commit_sha, branch=branch,
        pr_number=int(pr_number) if pr_number else None,
        generator={**generator.metadata, "observed_models": sorted({result.generator_model for result in results if result.generator_model}),
                   "timeout_seconds": settings.generator_timeout_seconds},
        judge={**judge_metadata, "timeout_seconds": settings.judge_timeout_seconds},
        dataset_hash=dataset_hash, prompt_hash=digest(raw_prompt), rubric_version=judge_metadata.get("rubric_version", "mock/v1"),
        gate_config=settings_gate, metrics=metrics, cases=results, completed_cases=completed,
        total_cases=len(cases), execution_errors=errors, status=status,
        gates=[] if status == Status.EXECUTION_FAILED else checks,
        mode="mock" if "mock" in (settings.generator_provider, settings.judge_provider) else ("smoke" if limit else "live"),
    )


async def main() -> int:
    from src.reporting import markdown_report
    from src.storage import atomic_write, load_baseline, save_baseline, store_run

    parser = argparse.ArgumentParser(description="Evaluate the Seattle billing assistant")
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--save-baseline", action="store_true")
    baseline.add_argument("--compare-baseline", action="store_true")
    parser.add_argument("--limit", type=int, choices=range(1, 50), metavar="1..49",
                        help="Run a smoke subset. It is intentionally incomplete and exits 2.")
    parser.add_argument("--export-dir", type=Path, help="Copy this run and its Markdown report here")
    args = parser.parse_args()
    settings = Settings()
    try:
        result = await run(settings, args.limit)
        path = store_run(settings.results_dir, result)
        if args.export_dir:
            atomic_write(args.export_dir / "result.json", path.read_text())
        try:
            previous = load_baseline(settings.results_dir) if args.compare_baseline or args.export_dir else None
        except (OSError, ValueError):
            previous = None
            comparison_warning = "Baseline unavailable because its JSON could not be read or validated."
        else:
            comparison_warning = None
        report = markdown_report(result, previous, comparison_warning=comparison_warning)
        if args.export_dir:
            atomic_write(args.export_dir / "report.md", report)
        print(report)
        print(f"Stored {path}")
        if args.save_baseline:
            if result.status == Status.PASSED:
                save_baseline(settings.results_dir, result)
                print("Saved baseline.")
            else:
                print("Baseline kept because evaluation did not pass.")
        return result.status.exit_code
    except (ProviderError, ValueError, OSError) as error:
        print(f"Execution failed: {error}")
        return Status.EXECUTION_FAILED.exit_code


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
