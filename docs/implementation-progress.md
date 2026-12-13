# Implementation progress

Each checkpoint records commands and observed results. Commit references identify code checkpoints in the Git history.

| Phase | Status | Files and validation | Issues and next action |
| --- | --- | --- | --- |
| 0 Environment | COMPLETE | See environment.md. Verified client versions, Python 3.11 installation, authentication and Ollama health. Saved original prompt from the user message. | Registered runner absent initially. Configure in phase 8. |
| 1 Foundation | COMPLETE | Added pyproject, uv lock, validated settings, schemas and provider protocols. Ran uv sync --locked and imported Settings under Python 3.11. | Proceed to dataset authoring. |
| 2 Dataset | COMPLETE | Authored data/sources.json and the 50-case JSONL. load_benchmark validated all distribution and provenance rules. Froze SHA-256 9c8548f59b17e7928ab8fe96f944f3625be436095fef42ff3029873de9e23b8b. | Ground truth is editorially reviewed against the chunks. Automated validation checks structural consistency and provenance. |
| 3 Providers | COMPLETE | Live smoke generated TKT-01 using gpt-6.3-astra. Ollama structured JSON parsed but the first answer used an out-of-range index. Added explicit indexed chunks and bounded index schema. | Judge calibration underway in phase 4. |
| 4 Metrics and calibration | PARTIAL | Implemented all five metrics and 11 calibration fixtures. Initial qwen2.5:7b scored 0/11 and qwen3:8b 7/11, with both bias pairs consistent for qwen3. | Refined rubric for unsupported claims, refusals, and unsafe disclosure. Testing gemma4:e4b. |
| 5 Harness | COMPLETE | Implemented asyncio.gather, independent semaphores, bounded backoff, timeouts, deterministic ordering, partial results and exit codes. Compiled modules with Python 3.11. | End-to-end tests and results wiring follow. |
| 6 Unit tests | INITIAL CHECKPOINT | Checkpoint da7551b. Ran uv run pytest -v, 20 passed. | Reporting, baseline compatibility and threshold simulator tests follow. |
| 7 Storage and reports | COMPLETE | Checkpoint 0c6add3. Added atomic JSON writes, live-only baseline saving, compatibility warnings, Markdown and exports. Ran 20 tests successfully. | Verify through an end-to-end smoke and Actions. |
| 8 CI/CD | PARTIAL | Added single-job workflow. Registered AD331-local and verified its online status. Verified strict required status check in GitHub API. | Run workflow on regression PR. |
| 4 follow-up | COMPLETE | gemma4:e4b initially scored 8/11. Refusal examples clarified claim extraction. Final gemma4:e4b calibration passed 11/11 and both bias pairs. Raw selected evidence is in results/judge-calibration.json. | Use the same digest and rubric for both official runs. |
| 6 follow-up | COMPLETE | Initial 20 passed and extended suite 24 passed, including exported zero temperature, latest-PR simulation, and baseline compatibility. | First CI attempt exposed the string-to-float defect, corrected in f18e985. |
| 9 Dashboard | COMPLETE | Added four Streamlit tabs in ef2576e. Ego-browser opened each tab and moved the threshold slider from 5% to 6%. | Verify final regression history after artifact publication. |
| 10 Baseline | COMPLETE | Live smoke 2/2, then main baseline completed 50/50, PASSED, in 251.6 seconds. Saved original JSON and Markdown. | Poll regression workflow and verify artifact and merge state. |
| 10 Regression | PARTIAL | PR #1 workflow 49051839573 executed the benchmark and ended EXECUTION_FAILED after 49/50 cases. Downloaded original JSON and Markdown artifacts. GitHub PR merge state BLOCKED. | An out-of-schema claim remained after retries. The 49 completed cases stayed within thresholds. A full quality-threshold regression remains unverified. |
| 11 Submission | COMPLETE | README, architecture, environment, validation, correction diffs, traceability, speaking script, and submission checklist committed. | Student review, recording and submission remain. |

The implementation checkpoints are 3f6fdb3 (environment), c0f4867 (foundation), 0c912e9 (frozen dataset), fc26c14 (providers), 2ae8cd0 (metrics, calibration tooling and asynchronous harness), da7551b (initial tests), 0c6add3 (storage and reporting), fb7cf45 (CI), ef2576e (dashboard), 0c8d445 (passing calibration), 63e238c (storage and simulator tests), f18e985 (CI configuration correction), and 02040db (documentation and passing baseline).

## Evaluation integrity correction

The pre-correction checkpoint is 1b2e470 and the implementation checkpoint is a1b256f. The correction added version 2 exact answer and context excerpts, preserved retry diagnostics, handled expected per-case provider failures, and prevented full-baseline deltas for incomplete runs. `uv run --locked pytest -v` passed all 44 tests offline. Existing result and report bytes were preserved. Targeted development and holdout replay, live calibration, and a complete quality-threshold regression remain pending. [Correction audit](ai-audit/08-evaluation-integrity-correction.md)
