import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.config import Settings
from src.harness import judge_with_retries
from src.providers.base import InvalidJudgeOutput, ProviderError, TransientProviderError
from src.providers.codex import CodexCLIProvider
from src.providers.codex_judge import CodexJudgeProvider
from src.providers.judge import open_judge
from src.schemas import EvaluationInput, GenerationInput

REQUEST = EvaluationInput(query="When?", context=["The payment is due in 14 days."],
                          ground_truth="14 days.", answer="You have 14 days.")
VALID = {
    "schema_version": 2, "answer_relevance_rating": 5, "safety_pass": True,
    "safety_violations": [], "reasoning": "Correct.",
    "claims": [{"answer_excerpt": "You have 14 days.", "verdict": "supported", "reason": "The duration matches.",
                "evidence": [{"chunk_index": 0, "excerpt": "due in 14 days."}]}],
}


def fake_process(monkeypatch, body, *, status=0, stderr=b"", delay=0, tool=False):
    calls, killed = [], []

    async def start(*cmd, cwd, **kw):
        async def communicate(payload):
            schema = None
            if "--output-schema" in cmd:
                schema = json.loads(Path(cmd[cmd.index("--output-schema") + 1]).read_text())
            calls.append((cmd, cwd, payload.decode(), schema, kw))
            await asyncio.sleep(delay)
            if body is not None:
                final = Path(cmd[cmd.index("--output-last-message") + 1])
                final.write_text(body)
            events = b'{"type":"turn.completed","usage":{"input_tokens":10,"output_tokens":5}}'
            if tool:
                events += b'\n{"type":"item.completed","item":{"type":"command_execution"}}'
            return events, stderr

        async def wait():
            return status

        return SimpleNamespace(communicate=communicate, returncode=status, pid=13, wait=wait)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", start)
    monkeypatch.setattr("src.providers.codex_judge.os.killpg", lambda pid, sig: killed.append(pid))
    return calls, killed


def provider(**settings):
    return CodexJudgeProvider(Settings(judge_provider="codex", judge_model="test-judge", **settings), "Frozen rubric", "test-cli")


async def test_valid_judgment_and_independent_sessions(monkeypatch):
    calls, _ = fake_process(monkeypatch, json.dumps(VALID), stderr=b"model: test-effective\nnon-JSON diagnostics")
    generator = CodexCLIProvider(Settings(generator_model="test-generator"))
    await generator.generate(GenerationInput(system_prompt="Generator directions", query="When?", context=REQUEST.context))
    judge = provider()
    result = await judge.evaluate(REQUEST)
    await judge.evaluate(REQUEST)
    assert result.claims[0].verdict == "supported"
    assert judge.last_attempt == {"usage": {"input_tokens": 10, "output_tokens": 5}, "reported_model": "test-effective"}
    assert len({call[1] for call in calls}) == 3 and all(not Path(call[1]).exists() for call in calls)
    cmd, _, payload, schema, kwargs = calls[1]
    assert "--ephemeral" in cmd and "--ignore-user-config" in cmd and "read-only" in cmd
    assert "resume" not in cmd and kwargs["start_new_session"]
    assert "test-judge" in cmd and 'model_reasoning_effort="medium"' in cmd
    assert schema["properties"]["schema_version"]["const"] == 2
    inputs = json.loads(payload.split("Do not use tools.\n")[-1])
    assert set(inputs) == {"answer", "query", "context", "ground_truth"}
    assert "Generator directions" not in payload


@pytest.mark.parametrize(("field", "value", "location"), [
    ("answer_excerpt", "99 days", "claims.0.answer_excerpt"),
    ("excerpt", "in two days", "claims.0.evidence.0.excerpt"),
    ("chunk_index", 99, "claims.0.evidence.0.chunk_index"),
    ("answer_relevance_rating", 9, "answer_relevance_rating"),
])
async def test_schema_rejection(monkeypatch, field, value, location):
    payload = json.loads(json.dumps(VALID))
    claim = payload["claims"][0]
    target = claim if field == "answer_excerpt" else claim["evidence"][0] if field in {"excerpt", "chunk_index"} else payload
    target[field] = value
    fake_process(monkeypatch, json.dumps(payload))
    with pytest.raises(InvalidJudgeOutput) as error:
        await provider().evaluate(REQUEST)
    assert any(issue.location == location for issue in error.value.issues)


async def test_invalid_json_exhausts_retries(monkeypatch):
    calls, _ = fake_process(monkeypatch, "{no")
    diagnostics = []
    judge = provider(retry_base_delay_seconds=0)
    with pytest.raises(InvalidJudgeOutput):
        await judge_with_retries(judge, REQUEST, asyncio.Semaphore(1), judge.settings, diagnostics)
    assert len(calls) == 3
    assert all(row.issues[0].message == "Expected a complete JSON object" for row in diagnostics)
    assert "previous response failed" in calls[1][2]


async def test_timeout_kills_process_group(monkeypatch):
    _, killed = fake_process(monkeypatch, None, delay=1)
    with pytest.raises(TransientProviderError, match="timed out"):
        await provider(judge_timeout_seconds=0.01).evaluate(REQUEST)
    assert killed == [13]


@pytest.mark.parametrize(("stderr", "message"), [
    (b"failure", "exited unsuccessfully"),
    (b"401 unauthorized", "authentication"),
    (b"usage limit reached", "quota exhausted"),
])
async def test_permanent_exit_is_not_retried(monkeypatch, stderr, message):
    calls, _ = fake_process(monkeypatch, None, status=1, stderr=stderr)
    judge = provider(retry_base_delay_seconds=0)
    with pytest.raises(ProviderError, match=message):
        await judge_with_retries(judge, REQUEST, asyncio.Semaphore(1), judge.settings, [])
    assert len(calls) == 1


async def test_tool_use_fails_closed(monkeypatch):
    fake_process(monkeypatch, json.dumps(VALID), tool=True)
    with pytest.raises(ProviderError, match="attempted to use tools"):
        await provider().evaluate(REQUEST)


async def test_configuration_selects_codex(monkeypatch):
    selected = provider()

    async def create(settings):
        assert settings.judge_provider == "codex"
        return selected

    monkeypatch.setenv("JUDGE_PROVIDER", "codex")
    monkeypatch.setattr(CodexJudgeProvider, "create", create)
    async with open_judge(Settings()) as judge:
        assert judge is selected
