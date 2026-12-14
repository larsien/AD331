# Week 7 Hands-On Assignment Submission

- **Student Name:** [Your Name]
- **GitHub Repository URL:** https://github.com/larsien/AD331/tree/larsien/3-Agent-Collaborative-Software-Development-Squad
- **Live Deployment URL (if applicable):** Not deployed to a public URL. Local Docker demo at http://127.0.0.1:8501 (see instructions below).
- **YouTube Video Link:** **Not included — this submission is made without a video demonstration.** Execution evidence is provided in the `evidence/` directory instead (see below).
- **Orchestration Framework:** Custom synchronous Python iterator orchestrator (`src/orchestrator.py`) yielding typed `Stage` objects; agents are separate functions exchanging Pydantic artifacts only.
- **Agents Implemented:**
  - Product Spec Agent (`src/agents/spec_agent.py`) — requirements & acceptance criteria → `SpecArtifact` (`src/schemas.py:146`)
  - Coder Agent (`src/agents/coder_agent.py`) — implementation & pytest suite → `CodeArtifact` (`src/schemas.py:155`); on retry receives only the spec, latest code, and latest QA report (no cumulative history, `src/agents/coder_agent.py:31`)
  - Reviewer/QA Agent (`src/agents/reviewer_agent.py`) — AST audit + deterministic pytest runner → `QAReport` (`src/schemas.py:163`); `tests_passed` is linked to the physical pytest exit code (`src/sandbox.py:33`)
- **Sandbox Execution Security:** Generated code runs only inside a disposable Docker worker (`src/sandbox.py:63`): `shell=False` argv lists, sources passed via stdin to a fresh temporary directory (`squad/runner.py:8`), `--network=none`, read-only rootfs, all capabilities dropped, non-root user, 10-second execution timeout (`src/sandbox.py:14`), 20,000-byte output cap, worker always removed after the run.
  - *Limitations:* the trusted app service mounts the host Docker socket (localhost-only deployment, documented in `README.md`), and generated code and tests share one Python interpreter inside the worker, so human review is still required before production use.
- **Max Refinement Cycles Allowed:** 4 (`src/orchestrator.py:7`); the fourth unsuccessful attempt terminates with `MAX_CYCLES_EXCEEDED`.

## Local execution (Docker)

```bash
docker compose build runner
docker compose up --build app
# open http://127.0.0.1:8501
```

Without Docker Compose: `uv sync --locked && docker compose build runner && uv run --locked python -m streamlit run src/app.py --server.address 127.0.0.1`. Requires Python 3.11, uv, and a running Docker Engine. No API key is needed for the Token Bucket demo; Live model mode uses Ollama (`qwen2.5-coder:7b`) by default or OpenAI when `OPENAI_API_KEY` is set (`.env.example`).

## Actual test results

Command: `SQUAD_DOCKER_TESTS=1 uv run --locked pytest -v` → **41 passed, 0 failed** (includes 20 squad tests: sandbox isolation/timeout, schema validation, convergence, and the 4-attempt bound; full log in `evidence/07-full-pytest-v.txt`).

## Execution evidence (bug-injection end-to-end run)

Directory: `evidence/`

| File | Contents |
|---|---|
| `00-run-summary.json` | Iteration count, statuses, counts, injected vs corrected condition |
| `01-spec.json` | Generated `SpecArtifact` |
| `02-iteration1-implementation.py` | Initial implementation with injected `<` → `<=` refill bug |
| `03-iteration1-pytest-failed.txt` | Raw pytest output, Iteration 1 (4 failed, 4 passed of 8) |
| `04-iteration1-qa-feedback.json` | Iteration 1 `QAReport` (`NEEDS_REVISION`) |
| `05-iteration2-revised-implementation.py` | Corrected implementation (`< 1_000_000`); test file unchanged |
| `06-iteration2-pytest-passed.txt` | Raw pytest output, Iteration 2 (8 passed) |
| `07-full-pytest-v.txt` | Full project suite result (41 passed) |
| `ui-initial.png`, `ui-converged-qa-tab.png` | Streamlit UI screenshots (initial state; converged run, QA tab) |

Result: QA detected the injected first-iteration failure from the real pytest exit code (1), the Coder corrected it, and Iteration 2 passed 8/8 under the 4-cycle bound (`CONVERGED · Iteration 2 / 4` in the UI).

## Audit log

`ai_prompt_log.md` documents two genuine audit findings with before/after diffs: (1) zero-test counts previously allowed the Coder to replace the test suite, (2) Docker creation timeouts were previously indistinguishable from generated-code failures.
