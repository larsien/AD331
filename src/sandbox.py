import json
import os
import selectors
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from tempfile import TemporaryDirectory, TemporaryFile
from time import monotonic
from uuid import uuid4

from src.schemas import CodeArtifact

IMAGE = "ad331-squad-runner:local"
TIMEOUT = 10
OUTPUT_BYTES = 20000


class SandboxError(RuntimeError):
    pass


class SandboxUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class Execution:
    exit_code: int
    stdout: str
    stderr: str

    @property
    def tests_passed(self) -> bool:
        return self.exit_code == 0


def _capture(
    process: subprocess.Popen, timeout: float, on_output: Callable[[str], None] | None = None,
) -> Execution:
    deadline = monotonic() + timeout
    outputs = {"stdout": bytearray(), "stderr": bytearray()}
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ, "stdout")
        selector.register(process.stderr, selectors.EVENT_READ, "stderr")
        while selector.get_map():
            remaining = deadline - monotonic()
            if remaining <= 0 or not (events := selector.select(remaining)):
                raise subprocess.TimeoutExpired(process.args, timeout)
            for key, _ in events:
                chunk = os.read(key.fd, 8192)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                outputs[key.data].extend(chunk)
                if sum(map(len, outputs.values())) > OUTPUT_BYTES:
                    raise SandboxError("Sandbox output exceeded 20,000 bytes.")
            if on_output:
                on_output("\n".join(part.decode(errors="replace") for part in outputs.values()))
        code = process.wait(timeout=max(0, deadline - monotonic()))
    return Execution(code, *(part.decode(errors="replace") for part in outputs.values()))


def run_tests(
    artifact: CodeArtifact, *, timeout: float = TIMEOUT,
    on_output: Callable[[str], None] | None = None,
) -> Execution:
    name = f"ad331-qa-{uuid4().hex}"
    # Empty Docker config keeps host-configured proxy values out of the worker.
    socket = os.getenv("SQUAD_DOCKER_HOST", "unix:///var/run/docker.sock")
    if not socket.startswith("unix:///"):
        raise SandboxUnavailable("The sandbox requires a local Unix Docker socket.")
    with TemporaryDirectory() as config, TemporaryFile() as sources:
        docker = ["docker", "--config", config, "--host", socket]
        sources.write(json.dumps({
            "solution.py": artifact.implementation_code,
            "test_solution.py": artifact.test_code,
        }).encode())
        sources.seek(0)
        create = docker + [
            "create", "--pull=never", "--name", name, "-i", "--network=none", "--read-only",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
            "--user", "65534:65534", "--cap-drop=ALL", "--security-opt", "no-new-privileges",
            "--pids-limit", "64", "--memory", "192m", "--cpus", "1",
            "--ulimit", "core=0:0", "--log-driver=none", IMAGE,
        ]
        try:
            try:
                created = subprocess.run(create, capture_output=True, timeout=5, shell=False)
            except subprocess.TimeoutExpired as exc:
                raise SandboxUnavailable("Docker did not respond while creating the worker.") from exc
            if created.returncode:
                raise SandboxUnavailable("Could not create the isolated worker. Check Docker and the runner image.")
            with subprocess.Popen(
                docker + ["start", "--attach", "--interactive", name],
                stdin=sources, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False,
            ) as process:
                try:
                    return _capture(process, timeout, on_output)
                finally:
                    if process.poll() is None:
                        process.kill()
        except FileNotFoundError as exc:
            raise SandboxUnavailable("Docker CLI is required for sandboxed execution.") from exc
        finally:
            try:
                cleanup = subprocess.run(
                    docker + ["rm", "-f", name], capture_output=True, timeout=5, shell=False,
                )
                if cleanup.returncode and b"No such container" not in cleanup.stderr:
                    raise SandboxUnavailable("Docker could not confirm worker cleanup.")
            except subprocess.TimeoutExpired as exc:
                raise SandboxUnavailable("Docker timed out while cleaning up the worker.") from exc
            except FileNotFoundError:
                pass
