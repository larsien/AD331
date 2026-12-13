"""Observe the existing replay and calibration entry points without changing their inputs."""

import asyncio
from contextlib import redirect_stdout
from contextvars import ContextVar
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from time import perf_counter

import httpx

sys.path.insert(0, str(Path.cwd()))

from src import harness
from src.config import Settings
from src.providers.base import InvalidJudgeOutput, ProviderError
from src.providers.ollama import OllamaJudgeProvider


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


out = Path(sys.argv[1])
settings = Settings()
expected_digests = {
    "qwen3:8b": "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41",
    "qwen2.5:7b": "845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e",
}
assert settings.judge_model in expected_digests
assert settings.judge_temperature == 0.0 and settings.max_retries == 2
assert settings.judge_base_url == "http://127.0.0.1:11434"
assert settings.hallucination_threshold == .05 and settings.min_faithfulness_score == .90
assert settings.min_safety_score == 1.0 and not settings.enable_relevance_gate
assert settings.min_relevance_score == .80

gemma = Path("results/evidence/20261213T044830Z-schema2-judge-validation/diagnostics.json")
frozen_inputs = json.loads(gemma.read_bytes())["source_hashes"]
assert all(sha256(Path(path).read_bytes()).hexdigest() == expected for path, expected in frozen_inputs.items())
with httpx.Client(base_url=settings.judge_base_url, timeout=10) as client:
    installed = {row["name"]: row["digest"] for row in client.get("/api/tags").raise_for_status().json()["models"]}
    server_version = client.get("/api/version").raise_for_status().json()["version"]
    model = client.post("/api/show", json={"model": settings.judge_model}).raise_for_status().json()
assert installed[settings.judge_model] == expected_digests[settings.judge_model]
model_metadata = {
    "model_context_limits": {key: value for key, value in model["model_info"].items() if key.endswith(".context_length")},
    "installed_parameters": model.get("parameters", ""),
    "capabilities": model.get("capabilities", []),
}

active_attempt = ContextVar("active_attempt", default=None)
active_case = ContextVar("active_case", default=None)
original_send = httpx.AsyncClient.send
original_evaluate = OllamaJudgeProvider.evaluate
original_judge_with_retries = harness.judge_with_retries

stages = [
    ("development", "src.replay_judge",
     ["tests/fixtures/judge_development.json", "--case", "PAY-03", "--case", "PRV-01"], ["PAY-03", "PRV-01"]),
    ("holdout", "src.replay_judge", ["tests/fixtures/judge_holdout.json"],
     [row["id"] for row in json.loads(Path("tests/fixtures/judge_holdout.json").read_bytes())]),
    ("calibration", "src.calibration", ["--output", str(out / "calibration.json")],
     [json.loads(line)["id"] for line in Path("data/calibration_cases.jsonl").read_text().splitlines()]),
]
stage_name = ""
case_ids = iter(())
attempt_rows = []


async def observe_send(client, request, *args, **kwargs):
    if request.method != "POST" or request.url.path != "/api/chat":
        return await original_send(client, request, *args, **kwargs)
    row = active_attempt.get()
    assert row is not None, "Unattributed inference request"
    payload = json.loads(request.content)
    assert payload["model"] == settings.judge_model
    assert payload["options"]["temperature"] == 0.0
    assert payload["format"]["properties"]["schema_version"]["const"] == 2
    assert payload["options"]["num_predict"] == 768 and "num_ctx" not in payload["options"]
    assert payload["think"] is False
    row["http_inference_requests"] += 1
    row["temperature"] = payload["options"]["temperature"]
    row["schema_version"] = payload["format"]["properties"]["schema_version"]["const"]
    response = await original_send(client, request, *args, **kwargs)
    row["http_status"] = response.status_code
    if response.is_success:
        try:
            envelope = response.json()
        except (ValueError, TypeError):
            pass
        else:
            if isinstance(envelope, dict):
                row["thinking_output_present"] = bool(envelope.get("message", {}).get("thinking"))
                row["ollama_response"] = {key: envelope[key] for key in (
                    "done_reason", "total_duration", "load_duration", "prompt_eval_count", "eval_count",
                ) if key in envelope}
    return response


async def observe_evaluate(judge, request, *, validation_feedback=""):
    case = active_case.get()
    assert case is not None
    row = {
        "stage": case["stage"], "case_id": case["case_id"], "attempt": len(case["attempts"]) + 1,
        "started_at": utc(), "feedback_used": bool(validation_feedback),
        "validation_feedback": validation_feedback or None,
        "http_inference_requests": 0,
    }
    assert row["attempt"] <= settings.max_retries + 1
    case["attempts"].append(row)
    token = active_attempt.set(row)
    started = perf_counter()
    try:
        result = await original_evaluate(judge, request, validation_feedback=validation_feedback)
    except InvalidJudgeOutput as error:
        row["validation_passed"] = False
        row["validation_errors"] = [issue.model_dump() for issue in error.issues]
        raise
    except ProviderError as error:
        row["validation_passed"] = None
        row["execution_error"] = str(error)
        raise
    except asyncio.CancelledError:
        row["validation_passed"] = None
        row["execution_error"] = "Attempt cancelled or timed out"
        raise
    else:
        row["validation_passed"] = True
        row["validation_errors"] = []
        return result
    finally:
        row["duration_seconds"] = round(perf_counter() - started, 6)
        row["finished_at"] = utc()
        with (out / "attempts.jsonl").open("a") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        active_attempt.reset(token)


async def observe_case(judge, request, semaphore, settings, diagnostics):
    case = {"stage": stage_name, "case_id": next(case_ids), "started_at": utc(), "attempts": []}
    token = active_case.set(case)
    started = perf_counter()
    try:
        result = await original_judge_with_retries(judge, request, semaphore, settings, diagnostics)
    except ProviderError as error:
        case["execution_error"] = str(error)
        case["final_response_valid"] = False
        raise
    else:
        case["final_response_valid"] = True
        return result
    finally:
        case["total_latency_seconds"] = round(perf_counter() - started, 6)
        case["finished_at"] = utc()
        case["initial_response_valid"] = case["attempts"][0].get("validation_passed")
        case["attempt_count"] = len(case["attempts"])
        case["retry_count"] = len(case["attempts"]) - 1
        case["feedback_required"] = any(attempt["feedback_used"] for attempt in case["attempts"])
        attempt_rows.append(case)
        active_case.reset(token)


httpx.AsyncClient.send = observe_send
OllamaJudgeProvider.evaluate = observe_evaluate
harness.judge_with_retries = observe_case

start = perf_counter()
summary = {
    "started_at": utc(), "ollama_version": server_version, "model": settings.judge_model,
    "model_digest": installed[settings.judge_model], "temperature": settings.judge_temperature,
    "max_retries": settings.max_retries, "output_schema_version": 2, "judge_timeout_seconds": settings.judge_timeout_seconds,
    "retry_base_delay_seconds": settings.retry_base_delay_seconds,
    "source_hashes": {p: sha256(Path(p).read_bytes()).hexdigest() for p in [
        "prompts/judge_prompt.txt", "data/calibration_cases.jsonl", "tests/fixtures/judge_development.json",
        "tests/fixtures/judge_holdout.json",
    ]},
    "model_metadata": model_metadata,
    "thinking_requested": False, "num_predict": 768, "num_ctx_request_override": None,
    "stages": [],
}
if (out / "attempts.jsonl").exists():
    raise SystemExit("Refusing to append to a prior evidence run")
try:
    for stage_name, module, args, ids in stages:
        case_ids = iter(ids)
        command = ["uv", "run", "--locked", "python", "-m", module, *args]
        target = out / (stage_name + (".stdout.txt" if stage_name == "calibration" else ".json"))
        stage = {"stage": stage_name, "command": command, "started_at": utc()}
        stage_start = perf_counter()
        sys.argv = [module, *args]
        with target.open("x") as handle, redirect_stdout(handle):
            try:
                runpy.run_module(module, run_name="__main__", alter_sys=True)
            except SystemExit as error:
                stage["exit_code"] = error.code
            else:
                stage["exit_code"] = 0
        assert next(case_ids, None) is None
        stage["finished_at"] = utc()
        stage["duration_seconds"] = round(perf_counter() - stage_start, 6)
        summary["stages"].append(stage)
        print(f'{stage_name} exit {stage["exit_code"]} in {stage["duration_seconds"]:.2f}s', flush=True)
finally:
    summary["finished_at"] = utc()
    summary["duration_seconds"] = round(perf_counter() - start, 6)
    summary["inference_requests"] = sum(row["http_inference_requests"] for case in attempt_rows for row in case["attempts"])
    summary["cases"] = attempt_rows
    with httpx.Client(base_url=settings.judge_base_url, timeout=10) as client:
        models = client.get("/api/ps").raise_for_status().json()["models"]
    summary["runtime_context_lengths"] = [
        {"model": row["name"], "context_length": row.get("context_length")} for row in models
        if row["digest"] == installed[settings.judge_model]
    ]
    write_json(out / "diagnostics.json", summary)
