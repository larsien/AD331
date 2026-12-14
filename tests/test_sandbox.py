import os
import subprocess
import sys
from time import monotonic

import pytest

from src.agents.demo import REQUEST, demo_coder, demo_spec
from src.agents.reviewer_agent import review
from src.orchestrator import run_squad
from src.sandbox import SandboxError, _capture, run_tests
from src.schemas import CodeArtifact, QAReport

docker = pytest.mark.skipif(
    os.getenv("SQUAD_DOCKER_TESTS") != "1", reason="Build the worker and set SQUAD_DOCKER_TESTS=1",
)


def artifact(test_code, implementation_code="value = 1"):
    return CodeArtifact(
        implementation_code=implementation_code, test_code=test_code, iteration=1,
    )


def test_capture_keeps_streams_and_physical_exit_code():
    command = [sys.executable, "-c", "import sys; print('stdout'); sys.stderr.write('stderr'); sys.exit(7)"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        result = _capture(process, 2)
    assert (result.exit_code, result.stdout, result.stderr) == (7, "stdout\n", "stderr")
    assert not result.tests_passed


def test_capture_limits_worker_output():
    command = [sys.executable, "-c", "print('x' * 21000)"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        with pytest.raises(SandboxError, match="output exceeded"):
            _capture(process, 2)


@docker
def test_passing_execution_and_worker_isolation(monkeypatch):
    monkeypatch.setenv("SQUAD_HOST_ONLY_TEST", "private")
    result = run_tests(artifact("""
import os
from pathlib import Path
import pytest
from solution import value

def test_isolation():
    assert value == 1
    assert "SQUAD_HOST_ONLY_TEST" not in os.environ
    assert os.getuid() != 0
    assert Path.cwd().parent == Path("/tmp")
    assert not Path("/var/run/docker.sock").exists()
    routes = Path("/proc/net/route").read_text().splitlines()[1:]
    assert all(route.split()[1] != "00000000" for route in routes)
    with pytest.raises(OSError):
        Path("/opt/squad/probe").write_text("x")
"""))
    assert result.exit_code == 0, result.stderr + result.stdout
    assert result.tests_passed
    assert "1 passed" in result.stdout


@docker
def test_failing_assertion_capture():
    result = review(artifact("def test_failure():\n    assert 1 == 2\n"))
    assert not result.tests_passed
    assert result.failed_tests == 1
    assert "Exit code: 1" in result.execution_output
    assert "assert 1 == 2" in result.execution_output


@docker
def test_infinite_loop_times_out_and_removes_the_actual_worker(monkeypatch):
    import src.sandbox as sandbox

    names = []
    real_run = subprocess.run

    def track_creation(args, **kwargs):
        if "create" in args:
            names.append(args[args.index("--name") + 1])
        return real_run(args, **kwargs)

    monkeypatch.setattr(sandbox.subprocess, "run", track_creation)
    started = monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        run_tests(artifact("def test_loop():\n    while True: pass\n"), timeout=2)
    assert monotonic() - started < 10
    assert len(names) == 1
    found = real_run(
        ["docker", "--host", os.getenv("SQUAD_DOCKER_HOST", "unix:///var/run/docker.sock"),
         "container", "inspect", names[0]],
        capture_output=True, timeout=5,
    )
    assert found.returncode != 0
    assert b"No such" in found.stderr


@docker
def test_demo_corrects_boundary_bug_after_real_pytest_feedback():
    def code(*args):
        return demo_coder(*args, inject_bug=True)

    reports = [
        stage.artifact for stage in run_squad(REQUEST, specify=demo_spec, code=code, review=review)
        if isinstance(stage.artifact, QAReport)
    ]
    assert [report.status for report in reports] == ["NEEDS_REVISION", "PASSED"]
    assert "test_refill_boundary" in reports[0].execution_output
    assert reports[1].total_tests == 8


def test_engine_creation_deadline_is_infrastructure_failure(monkeypatch):
    from src.sandbox import SandboxUnavailable

    calls = []

    def unavailable(args, **kwargs):
        calls.append(args)
        if "create" in args:
            raise subprocess.TimeoutExpired(args, kwargs["timeout"])
        return subprocess.CompletedProcess(args, 1, b"", b"No such container")

    monkeypatch.setattr("src.sandbox.subprocess.run", unavailable)
    with pytest.raises(SandboxUnavailable, match="creating the worker"):
        review(artifact("def test_pass():\n    assert True"))
    assert "rm" in calls[-1]
