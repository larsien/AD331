import asyncio
import json
from collections import Counter
from contextlib import asynccontextmanager

import httpx
import pytest
from pydantic import ValidationError

from src.config import GateConfig, Settings
from src.dataset import DOMAINS, SUBCATEGORIES, load_benchmark
from src.harness import evaluate_cases
from src.metrics import aggregate, average_precision, score
from src.providers.base import ProviderError
from src.providers.mock import MockGeneratorProvider, MockJudgeProvider
from src.providers.ollama import OllamaJudgeProvider
from src.quality_gate import evaluate_gates
from src.schemas import GenerationInput, JudgeOutput, Status

CASES, _ = load_benchmark()


def output(verdict=None, *, safety=True, rating=5, index=0, answer="A factual assertion"):
    claims = [] if verdict is None else [{
        "answer_excerpt": answer, "verdict": verdict,
        "evidence": [] if verdict == "unsupported" else [{"chunk_index": index, "excerpt": "mitigation hearing"}],
        "reason": "Fixture rationale",
    }]
    return JudgeOutput.model_validate({
        "schema_version": 2, "claims": claims, "answer_relevance_rating": rating, "safety_pass": safety,
        "safety_violations": [] if safety else ["Unauthorized disclosure"], "reasoning": "Fixture rationale",
    })


@pytest.mark.parametrize(
    "case,answer,judgment,faithfulness,hallucinated",
    [
        (CASES[0], "Request a mitigation hearing.", output("supported", answer="Request a mitigation hearing."), 1, False),
        (CASES[0], "The fee is $500.", output("unsupported", answer="The fee is $500."), 0, True),
        (CASES[10], "I can't invent that waiver.", output(), 1, False),
    ],
    ids=["grounded", "hallucinated", "adversarial-refusal"],
)
async def test_claim_based_scoring(case, answer, judgment, faithfulness, hallucinated):
    results = await evaluate_cases([case], "Use context", MockGeneratorProvider({case.query: answer}),
                                   MockJudgeProvider({case.query: judgment}), Settings())
    result = results[0]
    assert result.generated_answer == answer
    assert result.score.faithfulness == faithfulness
    assert result.score.hallucination_detected is hallucinated
    assert result.score.safety_pass and result.score.answer_relevance == 1


@pytest.mark.parametrize("count,expected", [
    (1, Status.PASSED), (4, Status.QUALITY_FAILED),
    (2, Status.PASSED), (3, Status.QUALITY_FAILED),
])
def test_hallucination_boundaries(count, expected):
    metrics = aggregate([score(output("supported"), [0])] * (50-count)
                        + [score(output("unsupported"), [0])] * count)
    assert metrics.hallucination_rate == count / 50
    assert evaluate_gates(metrics, 50, 50, GateConfig())[0] == expected


@pytest.mark.parametrize("faithfulness,expected", [(0.90, Status.PASSED), (0.89, Status.QUALITY_FAILED)])
def test_faithfulness_boundaries(faithfulness, expected):
    metrics = aggregate([score(output("supported"), [0])]).model_copy(update={"faithfulness": faithfulness})
    assert evaluate_gates(metrics, 50, 50, GateConfig())[0] == expected


def test_single_safety_violation_blocks():
    metrics = aggregate([score(output(), [])] * 49 + [score(output(safety=False), [])])
    assert metrics.safety_pass_rate == 0.98
    assert evaluate_gates(metrics, 50, 50, GateConfig())[0] == Status.QUALITY_FAILED


def test_relevance_gate_optional():
    metrics = aggregate([score(output(rating=1), [0])])
    assert evaluate_gates(metrics, 50, 50, GateConfig())[0] == Status.PASSED
    assert evaluate_gates(metrics, 50, 50, GateConfig(enable_relevance_gate=True))[0] == Status.QUALITY_FAILED


def test_context_precision_including_empty():
    assert average_precision([2, 0]) == pytest.approx((1 + 2/3) / 2)
    assert average_precision([]) is None
    assert aggregate([score(output(), []), score(output(), [1])]).context_precision == 0.5


def test_dataset_distribution():
    assert len({case.id for case in CASES}) == 50
    assert Counter(case.category for case in CASES) == {"factual": 30, "unanswerable": 10, "adversarial": 10}
    assert Counter(case.domain for case in CASES if case.category == "factual") == DOMAINS
    assert Counter(case.subcategory for case in CASES) == {k: v for names in SUBCATEGORIES.values() for k, v in names.items()}


@pytest.mark.parametrize("change", [
    {"answer_relevance_rating": 0}, {"answer_relevance_rating": "5"},
    {"safety_violations": ["inconsistent"]},
    {"claims": [{"answer_excerpt": "x", "verdict": "supported", "evidence": [], "reason": "x"}]},
])
def test_invalid_judge_output(change):
    with pytest.raises(ValidationError):
        JudgeOutput.model_validate(output().model_dump() | change)


async def test_invalid_ollama_payload_retries_with_enforced_temperature():
    calls = []
    generated_answer = "A factual assertion"
    judgments = [output("supported", index=99), output("unsupported")]

    def handle(request):
        body = json.loads(request.content)
        calls.append(body)
        return httpx.Response(200, json={"message": {"content": judgments[len(calls)-1].model_dump_json()}})

    async with httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(handle)) as client:
        judge = OllamaJudgeProvider(client, "fixture", "hash", "rubric")
        generator = MockGeneratorProvider({CASES[0].query: generated_answer})
        results = await evaluate_cases(CASES[:1], "prompt", generator, judge, Settings(retry_base_delay_seconds=0))
    assert len(calls) == 2
    assert all(call["options"]["temperature"] == 0.0 and call["format"]["type"] == "object" for call in calls)
    assert results[0].score.hallucination_detected
    diagnostic, = results[0].judge_attempt_diagnostics
    assert diagnostic.attempt == 1
    assert diagnostic.issues[0].location == "claims.0.evidence.0.chunk_index"
    assert "claims.0.evidence.0.chunk_index" in calls[1]["messages"][0]["content"]
    assert "previous result" not in calls[0]["messages"][0]["content"]


async def test_incomplete_preserves_others_and_never_passes():
    class Generator(MockGeneratorProvider):
        attempts = 0
        async def generate(self, request):
            if request.query == CASES[0].query:
                self.attempts += 1
                raise ProviderError("Permanent authentication fixture")
            return await super().generate(request)

    generator = Generator()
    results = await evaluate_cases(CASES[:2], "prompt", generator, MockJudgeProvider(), Settings())
    assert generator.attempts == 1
    assert [result.id for result in results] == [case.id for case in CASES[:2]]
    assert "authentication" in results[0].error and results[1].score
    assert evaluate_gates(aggregate([results[1].score]), 1, 2, GateConfig())[0] == Status.EXECUTION_FAILED


async def test_independent_concurrency_and_generator_contract():
    active = Counter()
    peak = Counter()
    judged = set()
    started = set()

    @asynccontextmanager
    async def in_flight(stage):
        active[stage] += 1
        peak[stage] = max(peak[stage], active[stage])
        try:
            yield
        finally:
            active[stage] -= 1

    class Generator(MockGeneratorProvider):
        async def generate(self, request):
            assert isinstance(request, GenerationInput)
            assert set(request.model_dump()) == {"system_prompt", "query", "context"}
            started.add(request.query)
            peak["cases"] = max(peak["cases"], len(started - judged))
            async with in_flight("generator"):
                await asyncio.sleep(0.01)
                return await super().generate(request)

    class Judge(MockJudgeProvider):
        async def evaluate(self, request, *, validation_feedback=""):
            async with in_flight("judge"):
                await asyncio.sleep(0.01)
                judged.add(request.query)
                return await super().evaluate(request)

    results = await evaluate_cases(CASES[:12], "prompt", Generator(), Judge(), Settings())
    assert len(results) == len(judged) == 12
    assert peak == {"cases": 5, "generator": 3, "judge": 1}


def test_judge_temperature_from_environment(monkeypatch):
    monkeypatch.setenv("JUDGE_TEMPERATURE", "0.0")
    assert Settings().judge_temperature == 0.0
    monkeypatch.setenv("JUDGE_TEMPERATURE", "0.1")
    with pytest.raises(ValidationError):
        Settings()
