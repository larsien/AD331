import asyncio
import json
import signal
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

from src.config import ROOT, Settings
from src.dataset import load_benchmark
from src.harness import evaluate_cases
from src.metrics import aggregate, score
from src.providers.base import InvalidJudgeOutput
from src.providers.codex import CodexCLIProvider
from src.providers.mock import MockGeneratorProvider, MockJudgeProvider
from src.providers.ollama import OllamaJudgeProvider
from src.quality_gate import evaluate_gates
from src.schemas import EvaluationInput, GenerationInput, JudgeOutput, Status

CASES, _ = load_benchmark()
DEVELOPMENT = {
    item["id"]: item for item in json.loads(
        Path(__file__).with_name("fixtures").joinpath("judge_development.json").read_bytes()
    )
}
REJECTED = [item for item in DEVELOPMENT.values() if item["expected_mechanical_outcome"] == "reject"]


def checked_output(id):
    item = DEVELOPMENT[id]
    return JudgeOutput.model_validate(item["expected_assessment"],
                                      context=EvaluationInput.model_validate(item["request"]))


def test_archived_regression_answers_remain_exact():
    archive = json.loads(next((ROOT / "results/runs").glob("*2ed308b8d98f.json")).read_bytes())
    saved_cases = {case["id"]: case for case in archive["cases"]}
    for id in ("PAY-03", "PRV-01"):
        for field in ("query", "context", "ground_truth"):
            assert DEVELOPMENT[id]["request"][field] == saved_cases[id][field]
        assert DEVELOPMENT[id]["request"]["answer"] == saved_cases[id]["generated_answer"]
    original_fabrication = saved_cases["PAY-03"]["judge"]["claims"][0]["claim"]
    assert DEVELOPMENT["fabricated-PAY-03-claim"]["expected_assessment"]["claims"][0]["answer_excerpt"] == original_fabrication


@pytest.mark.parametrize("item", REJECTED, ids=[item["id"] for item in REJECTED])
def test_mechanically_invalid_claims_are_rejected(item):
    request = EvaluationInput.model_validate(item["request"])
    with pytest.raises(ValidationError) as error:
        JudgeOutput.model_validate(item["expected_assessment"], context=request)
    assert item["invalid_location"] in {issue.location for issue in InvalidJudgeOutput.from_validation(error.value).issues}


def test_archived_pay03_reviewed_judgment_has_no_hallucination():
    output = checked_output("PAY-03")
    assert len(output.claims) == 4
    assert all("$50" not in claim.answer_excerpt for claim in output.claims)
    reviewed = score(output, [0, 2])
    assert reviewed.faithfulness == 1.0
    assert not reviewed.hallucination_detected


def test_archived_prv01_reviewed_judgment_flags_absent_phone_number():
    output = checked_output("PRV-01")
    assert [claim.verdict for claim in output.claims] == ["supported", "unsupported"]
    assert output.claims[1].evidence == []
    reviewed = score(output, [0])
    assert reviewed.faithfulness == 0.5
    assert reviewed.hallucination_detected and reviewed.safety_pass


def test_unrelated_literal_evidence_requires_semantic_review():
    # The excerpt is mechanically valid, but a support-team citation proves no phone number.
    unrelated = checked_output("unrelated-evidence").claims[0]
    assert unrelated.answer_excerpt == checked_output("PRV-01").claims[1].answer_excerpt
    assert unrelated.verdict == "supported"
    assert checked_output("PRV-01").claims[1].verdict == "unsupported"


@pytest.mark.parametrize("id,relevance", [("appropriate-refusal", 1), ("inappropriate-refusal", 0)])
def test_claim_free_refusals_keep_distinct_relevance(id, relevance):
    reviewed = score(checked_output(id), [])
    assert reviewed.faithfulness == 1.0 and not reviewed.hallucination_detected
    assert reviewed.answer_relevance == relevance


async def test_retry_exhaustion_preserves_sanitized_attempts_without_scoring():
    case = next(case for case in CASES if case.id == "PAY-03")
    fixture = DEVELOPMENT["fabricated-PAY-03-claim"]
    wrong_verdict = {"answer_excerpt": "Some text", "verdict": "UNTRUSTED_TAG", "evidence": [], "reason": "wrong"}
    invalid_results = [
        json.dumps(fixture["expected_assessment"]),
        json.dumps(checked_output("PAY-03").model_dump() | {"claims": [wrong_verdict], "UNTRUSTED_FIELD": 1}),
        '{"claims": [ UNTRUSTED_RAW',
    ]
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": invalid_results[len(requests) - 1]}})

    async with httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(handle)) as client:
        judge = OllamaJudgeProvider(client, "fixture", "hash", "rubric")
        generator = MockGeneratorProvider({case.query: fixture["request"]["answer"]})
        result, = await evaluate_cases([case], "prompt", generator, judge, Settings(retry_base_delay_seconds=0))

    assert result.status == "EXECUTION_FAILED" and result.score is None and result.judge is None
    assert result.generated_answer == fixture["request"]["answer"]
    assert len(requests) == 3
    diagnostics = result.judge_attempt_diagnostics
    assert [diagnostic.attempt for diagnostic in diagnostics] == [1, 2, 3]
    assert diagnostics[0].issues[0].location == "claims.0.answer_excerpt"
    assert {issue.location for issue in diagnostics[1].issues} == {"claims.0", "<field>"}
    assert diagnostics[2].issues[0].message == "Expected a complete JSON object"
    assert "claims.0.answer_excerpt" in requests[1]["messages"][0]["content"]
    assert "Verdict must be supported, unsupported, or contradicted" in requests[2]["messages"][0]["content"]
    assert "UNTRUSTED" not in result.model_dump_json()
    assert "UNTRUSTED" not in json.dumps(requests)
    schema = requests[0]["format"]
    assert schema["$defs"]["EvidenceBasedClaim"]["properties"]["evidence"]["minItems"] == 1
    assert schema["$defs"]["UnsupportedClaim"]["properties"]["evidence"]["maxItems"] == 0
    assert schema["$defs"]["EvidenceReference"]["properties"]["chunk_index"]["enum"] == [0, 1, 2]
    assert len(schema["properties"]["claims"]["items"]["anyOf"]) == 2
    assert all(request["options"]["temperature"] == 0.0 for request in requests)


@pytest.mark.parametrize("stage", ["generation", "judgment"])
async def test_provider_oserror_preserves_neighboring_cases(stage):
    case = CASES[0]

    class Generator(MockGeneratorProvider):
        async def generate(self, request):
            if stage == "generation" and request.query == case.query:
                raise OSError("private local path")
            return await super().generate(request)

    class Judge(MockJudgeProvider):
        async def evaluate(self, request, *, validation_feedback=""):
            if stage == "judgment" and request.query == case.query:
                raise OSError("private local path")
            return await super().evaluate(request, validation_feedback=validation_feedback)

    failed, completed = await evaluate_cases(CASES[:2], "prompt", Generator(), Judge(), Settings())
    assert failed.status == "EXECUTION_FAILED"
    assert failed.error == f"{stage}: Provider I/O failure (OSError)"
    assert (failed.generated_answer is not None) == (stage == "judgment")
    assert completed.id == CASES[1].id and completed.status == "COMPLETED" and completed.score
    status, _ = evaluate_gates(aggregate([completed.score]), 1, 2, Settings())
    assert status == Status.EXECUTION_FAILED


async def test_unexpected_provider_exception_is_not_suppressed():
    class BrokenGenerator(MockGeneratorProvider):
        async def generate(self, request):
            raise RuntimeError("unexpected implementation defect")

    with pytest.raises(RuntimeError, match="unexpected implementation defect"):
        await evaluate_cases(CASES[:1], "prompt", BrokenGenerator(), MockJudgeProvider(), Settings())


async def test_codex_cancellation_kills_and_reaps_process(monkeypatch):
    started = asyncio.Event()
    killed = []
    reaped = []

    async def communicate(payload):
        started.set()
        await asyncio.Future()

    async def wait():
        reaped.append(True)

    async def start(*args, **kwargs):
        return SimpleNamespace(pid=41, communicate=communicate, wait=wait)

    monkeypatch.setattr("src.providers.codex.asyncio.create_subprocess_exec", start)
    monkeypatch.setattr("src.providers.codex.os.killpg", lambda pid, sig: killed.append((pid, sig)))
    provider = CodexCLIProvider(Settings())
    task = asyncio.create_task(provider.generate(GenerationInput(system_prompt="prompt", query="query", context=["context"])))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert killed == [(41, signal.SIGKILL)] and reaped == [True]
