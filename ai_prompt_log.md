# AI generation and audit log

## Initial input

The initial Codex request was the Week 7 assignment, followed by “빠르게 핵심 개념 체크하면서 진행해보자.” The implementation brief was to add three specialized roles, pass typed artifacts, execute generated Python and pytest in an isolated runtime, and converge or halt within four attempts. It called for a Streamlit stage view, an injectable first-pass bug, automated verification, Docker packaging, and a submission walkthrough.

## Initial generated output

The baseline added the Pydantic artifacts in `src/schemas.py`, separate Spec, Coder and QA functions in `src/agents/`, the four-attempt driver in `src/orchestrator.py`, and a Docker controller and Streamlit app. The design used physical pytest exit status and sent fresh model requests containing at most the spec, previous code and latest report. The generated code never needed a shell command containing user input.

## Finding 1 — A zero-test count gave the Coder too much authority

The first Coder draft unlocked test replacement whenever the QA report had zero observed tests. A process timeout produces that count even for a valid suite. The Coder could therefore replace the test that exposed a hang. The revised code grants test repair only after the no-tests exit or a static finding tied to the test source, and preserves the original suite on an ordinary failure or timeout.

```diff
-    repair_tests = report is not None and report.total_tests == 0
+    repair_tests = report is not None and (
+        report.execution_output.startswith("Exit code: 5\n")
+        or any(item.startswith("test_solution.py line ") for item in report.review_feedback)
+    )
```

`test_revision_cannot_replace_a_collecting_test_suite` checks that Coder output cannot replace a suite after an assertion failure.

## Finding 2 — Docker startup timeout could be mistaken for faulty generated code

The initial controller used the same timeout exception for Docker container creation and running pytest. QA could interpret an unavailable daemon as a test failure and request another model call. The controller distinguishes infrastructure errors, and the UI stops the run on those errors. Cleanup failures also surface independently.

```diff
-            created = subprocess.run(create, capture_output=True, timeout=5, shell=False)
+            try:
+                created = subprocess.run(create, capture_output=True, timeout=5, shell=False)
+            except subprocess.TimeoutExpired as exc:
+                raise SandboxUnavailable("Docker did not respond while creating the worker.") from exc
             if created.returncode:
-                raise SandboxError("Could not create the isolated worker. Check Docker and the runner image.")
+                raise SandboxUnavailable("Could not create the isolated worker. Check Docker and the runner image.")
```

## Verification decisions

- A real process exit code controls `tests_passed`. A passing-looking line with a failing exit code does not approve the build. A successful exit also needs a nonempty, unskipped suite and a clean source review.
- The orchestrator uses a bounded loop and supplies only the immediately prior code and report. Stage history is for the UI.
- The controller sends source as data to a non-root, network-disabled Docker worker rather than running generated Python on the host. Host timeouts remove the container, and worker limits bound resources.
- The demo bug changes the comparison at one full token from `<` to `<=`. The deterministic repair uses the failed boundary test from QA and keeps the same test file.

## Final verification

- `docker compose build runner app` built both images and `docker compose up -d --no-build app` started the local app.
- `SQUAD_DOCKER_TESTS=1 uv run --locked pytest -v` passed all 41 tests, including worker isolation, timeout cleanup, and live pytest on both demo candidates.
- Browser QA at a 390px viewport found the run button with no horizontal overflow. The Compose app showed attempt 1 rejected with exit code 1 and `test_refill_boundary` failing. Attempt 2 exited 0 with all eight tests passing.
- The local Ollama service rejected grammar compilation for the full Pydantic schema on the tested models. The adapter now uses JSON mode, includes the schema in the prompt, and checks the returned JSON with Pydantic before any artifact reaches the next stage.
- A live LRU cache request produced a SpecArtifact and CodeArtifact with Ollama’s `qwen2.5-coder:7b`. The generated suite passed on its first Docker attempt. The Gemma trial produced a spec and reached the local generation timeout during coding.
