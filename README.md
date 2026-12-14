# 3-Agent Collaborative Software Development Squad

A Streamlit app that turns a Python feature request into implementation and pytest files. The squad runs each candidate in an isolated Docker worker and uses QA diagnostics to guide up to four attempts, including the initial candidate.

```mermaid
flowchart LR
  U[Feature request] --> S[Product Spec Agent]
  S -->|SpecArtifact| C[Coder Agent]
  C -->|CodeArtifact| Q[Reviewer / QA Agent]
  Q --> A[Static source audit]
  A -->|Clean| D[Docker worker runs pytest]
  A -->|Findings| G{Review gate}
  D -->|Exit code and captured output| G
  G -->|Full pass| P[Return verified code and tests]
  G -->|Failure with attempts left| R[Latest QAReport and CodeArtifact]
  R --> C
  G -->|Fourth attempt failed| X[MAX_CYCLES_EXCEEDED]
```

## Setup

Use Python 3.11, uv, and a running Docker Engine or Docker Desktop. Build the worker before opening the app.

```bash
uv sync --locked
docker compose build runner
uv run --locked python -m streamlit run src/app.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501. Select **Token Bucket demo** to run without a model or key. Enable **Inject a first-pass refill bug** to see an exact-threshold failure in iteration 1 and its correction in iteration 2. The demo uses fixed generation artifacts with real pytest executions. The **Coder Terminal** shows both versions of the files and the **QA Test Runner** retains both reports for comparison.

Select **Live model** for a new request. Copy `.env.example` to `.env` if you need to set credentials or model settings. With a valid `OPENAI_API_KEY`, the app uses OpenAI Chat Completions in JSON mode and validates the response locally. Without a key, it uses a local Ollama server (default model `qwen2.5-coder:7b`, default URL `http://127.0.0.1:11434`). Start Ollama and install the model with `ollama pull qwen2.5-coder:7b`. [OpenAI JSON mode](https://developers.openai.com/api/docs/guides/structured-outputs#json-mode) · [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

### Docker Compose deployment

```bash
docker compose build runner
docker compose up --build app
```

Compose publishes the app on localhost. The trusted app service controls a local Docker daemon through its socket and creates the worker containers. Run this deployment for a trusted local operator or use a dedicated daemon. The Docker socket grants control of its daemon. The worker receives no socket, host mounts, credentials, or network access. If your Docker socket differs from `/var/run/docker.sock`, set `SQUAD_DOCKER_SOCKET` for Compose or `SQUAD_DOCKER_HOST=unix:///path/to/docker.sock` for the host app. In Compose, Ollama defaults to `host.docker.internal:11434` and must be reachable from the app service.

## Agents and contracts

| Agent | Input | Output |
| --- | --- | --- |
| Product Spec | Feature request | `SpecArtifact` with feature name, requirements, deterministic acceptance cases, and interfaces |
| Coder | Spec, latest code and QA report on a retry, and current attempt | `CodeArtifact` with `solution.py`, `test_solution.py`, and iteration 1–4 |
| Reviewer / QA | Current code artifact | `QAReport` with physical pytest pass flag, test counts, bounded execution output, findings, and status |

The custom synchronous orchestrator yields stages to Streamlit as each starts and completes. Coder and Spec calls use distinct instructions and fresh model requests. Only the latest code and diagnostic go back to the Coder. The UI can retain the four attempts without including that history in agent inputs. The orchestrator owns attempt numbering and the final ceiling. During repair, the Coder preserves the previous tests unless pytest collected none or the static audit found a defect in the test source.

The Reviewer runs an AST audit for syntax errors, restricted operations, pytest hooks, and suites without assertion or exception checks. It sets `tests_passed` from the process return code and requires a nonempty, fully passing test summary before approval. Timeout and excess output become QA findings. A Docker infrastructure failure stops the run and appears in the UI. The code and tests share a Python interpreter inside the worker, so output and test coverage still need human scrutiny before production use.

## Sandbox boundary

The runner passes fixed argv lists to Docker with shell execution disabled. The trusted entrypoint receives the two source files on stdin and writes them to a fresh directory on a size-limited temporary filesystem. Pytest executes as a non-root user in a container with a read-only root filesystem, all Linux capabilities dropped, no new privileges, no network, and PID, memory and CPU limits. Third-party pytest plugin autoload and `conftest.py` loading are disabled. The controller applies a 10-second deadline to test execution, caps combined stdout and stderr at 20,000 bytes, and forcibly removes the worker after a run. The worker also has its own wall-clock stop for a disconnected controller.

## AI Audit Log Summary

The initial baseline was generated by an AI coding assistant (Codex) from the assignment brief: Pydantic artifacts in `src/schemas.py`, separate Spec/Coder/QA functions in `src/agents/`, the four-attempt driver in `src/orchestrator.py`, a Docker sandbox controller, and the Streamlit app. A manual audit of that draft produced two genuine findings, documented with before/after diffs in [ai_prompt_log.md](ai_prompt_log.md):

1. **Zero-test count gave the Coder too much authority.** The first Coder draft unlocked test replacement whenever the QA report showed zero observed tests — but a timeout also reports zero tests, so the Coder could replace the very suite that exposed a hang. Correction: test repair is now allowed only after pytest's no-tests exit code or a static finding in the test source (`src/agents/coder_agent.py`); the original suite is preserved on ordinary failures and timeouts.
2. **Docker startup timeout was mistaken for faulty generated code.** Container creation and test execution shared one timeout exception, so an unavailable daemon looked like a test failure and triggered another model call. Correction: infrastructure failures raise a distinct `SandboxUnavailable`, stop the UI run, and surface cleanup failures separately (`src/sandbox.py`, `src/agents/reviewer_agent.py`).

Two further audit decisions were verified by tests: `tests_passed` is deterministically linked to the physical pytest exit code (never to model reflection on output), and the orchestrator passes only the spec, latest code, and latest QA report to the Coder — never the accumulated history. Full details, diffs, and verification evidence are in [ai_prompt_log.md](ai_prompt_log.md).

## Verification and submission

```bash
docker compose build runner
SQUAD_DOCKER_TESTS=1 uv run --locked pytest -v
```

Without the environment flag, pytest runs the host-side suite and skips the Docker integration cases. See the [AI prompt and audit](ai_prompt_log.md) for draft findings and corrections and the [recording and submission checklist](docs/squad-submission.md) for the demo sequence and LMS template.

The earlier course evaluation harness has its own [README](README.evaluation.md).
