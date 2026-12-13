import asyncio
import json
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path.cwd()))
from src import calibration, replay_judge
from src.config import Settings
from src.harness import judge_with_retries
from src.providers.base import InvalidJudgeOutput, ProviderError
from src.providers.codex_judge import CodexJudgeProvider
from src.providers.judge import open_judge

out = Path(sys.argv[1])
settings = Settings()
assert settings.judge_provider == "codex" and settings.judge_model == "gpt-6.2-sol"
assert settings.judge_reasoning_effort == "medium" and settings.judge_concurrency == 1
assert settings.max_retries == 2 and settings.judge_timeout_seconds == 120
original_hashes = json.loads(Path(
    "results/evidence/20261213T044830Z-schema2-judge-validation/diagnostics.json"
).read_text())["source_hashes"]
assert all(sha256(Path(p).read_bytes()).hexdigest() == want for p, want in original_hashes.items())
original_evaluate = CodexJudgeProvider.evaluate
records = []
current = None


def now():
    return datetime.now(timezone.utc).isoformat()


async def observe_attempt(self, request, *, validation_feedback=""):
    row = {"case": current["id"], "stage": current["stage"], "attempt": len(current["attempts"]) + 1,
           "started_at": now(), "feedback": validation_feedback or None}
    current["attempts"].append(row)
    started = perf_counter()
    try:
        result = await original_evaluate(self, request, validation_feedback=validation_feedback)
    except InvalidJudgeOutput as e:
        row["valid"] = False
        row["issues"] = [issue.model_dump() for issue in e.issues]
        raise
    except (ProviderError, asyncio.CancelledError) as e:
        row.update(valid=False, error=str(e) or type(e).__name__)
        raise
    else:
        row["valid"] = True
        return result
    finally:
        row.update(self.last_attempt)
        row.update(duration_seconds=perf_counter() - started, finished_at=now())
        with (out/"attempts.jsonl").open("a") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(row["stage"], row["case"], row["attempt"], row.get("valid"), row.get("error", row.get("issues", "")), flush=True)


async def main():
    global current
    batches = [
        ("development", [r for r in json.loads(Path("tests/fixtures/judge_development.json").read_text())
                         if r["id"] in {"PAY-03", "PRV-01"}]),
        ("comparative", json.loads(Path("tests/fixtures/judge_holdout.json").read_text())),
        ("calibration", [json.loads(row) for row in Path("data/calibration_cases.jsonl").read_text().splitlines()]),
    ]
    started = perf_counter()
    report = {"started_at": now(), "source_hashes": original_hashes, "stages": [], "cases": records}
    CodexJudgeProvider.evaluate = observe_attempt

    async def observe_case(judge, request, semaphore, config, diagnostics):
        global current
        current = {"id": next(ids), "stage": stage, "started_at": now(), "attempts": []}
        records.append(current)
        begin = perf_counter()
        try:
            result = await judge_with_retries(judge, request, semaphore, config, diagnostics)
        except ProviderError:
            current["valid_final"] = False
            raise
        else:
            current["valid_final"] = True
            return result
        finally:
            current["duration_seconds"] = perf_counter() - begin
            current["finished_at"] = now()

    replay_judge.judge_with_retries = calibration.judge_with_retries = observe_case
    try:
        for stage, fixtures in batches:
            ids = iter([r["id"] for r in fixtures])
            stage_start = perf_counter()
            if stage == "calibration":
                async with open_judge(settings) as judge:
                    output = await calibration.calibrate(judge, settings)
                    output["judge"] = judge.metadata
            else:
                output = await replay_judge.replay(fixtures, settings)
            report["judge"] = output["judge"]
            (out/f"{stage}.json").write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")
            report["stages"].append({"stage":stage,"duration_seconds":perf_counter()-stage_start})
    finally:
        report.update(finished_at=now(), duration_seconds=perf_counter()-started)
        (out/"diagnostics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")

asyncio.run(main())
