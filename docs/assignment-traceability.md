# Assignment traceability

The workspace contained no separate assignment handout or grading rubric. Requirements below are mapped to the verbatim [implementation prompt](ai-audit/01-initial-prompt.md). Status reflects observed evidence.

| Requirement | Implementation and entry point | Test or execution evidence | Status |
| --- | --- | --- | --- |
| Python 3.11, uv, libraries, local prerequisites | pyproject.toml, uv.lock, src/config.py Settings | uv sync --locked; docs/environment.md | COMPLETE |
| Verbatim prompt and persistent progress | docs/ai-audit/01-initial-prompt.md, docs/implementation-progress.md | Saved user message payload and checkpoints | COMPLETE |
| Source-backed fixed context, synthetic records | data/sources.json, data/golden_benchmark_50.jsonl, src/dataset.py load_benchmark | Official source review; dataset distribution test | COMPLETE |
| Exact main and subcategory distributions, reference validation, hash | src/dataset.py load_benchmark, src/schemas.py EvalCase | test_dataset_distribution; SHA-256 sidecar | COMPLETE |
| Semantic consistency between ground truth and context | Benchmark evidence and expected answers | Agent editorial review; independent student review remains open | COMPLETE |
| Separate providers, no ground truth leakage | src/providers/base.py; src/harness.py evaluate_cases | test_independent_concurrency_and_generator_contract | COMPLETE |
| Real noninteractive Codex and final-answer parsing | src/providers/codex.py CodexCLIProvider | Two-case live smoke; gpt-6.3-astra, low | COMPLETE |
| Local structured Ollama judge, temperature zero, evidence bounds | src/providers/ollama.py OllamaJudgeProvider; src/schemas.py JudgeOutput | test_invalid_ollama_payload_retries_with_enforced_temperature and actual calibration | COMPLETE |
| Calibration and refusal, privacy, position and verbosity cases | src/calibration.py calibrate, data/calibration_cases.jsonl | 11/11 gemma4:e4b, both pairs consistent | COMPLETE |
| Faithfulness, hallucination, relevance, context precision, safety | src/metrics.py score, aggregate, average_precision | test_claim_based_scoring, test_context_precision_including_empty, test_single_safety_violation_blocks | COMPLETE |
| Mandatory gates, optional gate and incomplete run handling | src/quality_gate.py evaluate_gates, src/schemas.py Status | test_hallucination_boundaries, test_faithfulness_boundaries, test_relevance_gate_optional, test_incomplete_preserves_others_and_never_passes | COMPLETE |
| Concurrency, retries, timeouts | src/harness.py evaluate_cases and retry; src/providers/codex.py generate | Mock retry and peak concurrency tests; verified live providers | COMPLETE |
| JSON storage and reproducible run metadata | src/storage.py RunResult, atomic_write, store_run | test_run_roundtrip_and_prevent_invalid_baseline, live smoke | COMPLETE |
| Explicit baseline and delta compatibility | src/storage.py save_baseline and compatibility; src/reporting.py markdown_report | Baseline tests plus execution results in final validation | COMPLETE |
| Single-job CI and markers, artifacts | .github/workflows/llm-evaluation.yml | Runner executed, uploaded JSON and Markdown, and updated its existing PR comment | COMPLETE |
| Private repository and required check | GitHub main branch protection, docs/environment.md | API verified check, strict mode and administrator enforcement | COMPLETE |
| Read-only Streamlit overview, explorer, trends, threshold simulator | dashboard/app.py and src/history.py simulate_prs | test_simulator_matches_gate_for_latest_pr_and_preserves_other_failures; browser QA | COMPLETE |
| Mandatory and additional tests | tests/test_evaluation.py and tests/test_runs.py | uv run pytest -v, 24 passed | COMPLETE |
| Actual passing baseline and failed PR experiment | prompts/system_prompt.txt, workflow, results/ | Passing 50-case baseline. PR was blocked after evaluating 49 cases. A complete quality-threshold failure remains unverified. | PARTIAL |
| Audit, documentation, English demo, submission links | README.md, docs/ | Checkpoint, actual correction diff, checklist and script | COMPLETE |
| Independent student review and video | docs/ai-audit/03-code-review.md, docs/demo-script.md | Reserved for student | NOT VERIFIED |

## Integrity correction follow-up

The historical rows above refer to execution under the original judge format. This table records the status of the version 2 correction. [Correction audit](ai-audit/08-evaluation-integrity-correction.md)

| Requirement | Implementation and entry point | Test or execution evidence | Status |
| --- | --- | --- | --- |
| Attribute each scored claim to the generated answer | src/schemas.py AttributedClaim.validate_excerpt and prompts/judge_prompt.txt | test_mechanically_invalid_claims_are_rejected and archived PAY-03 fixture | COMPLETE |
| Validate verbatim context references and verdict-specific evidence requirements | src/schemas.py EvidenceReference, EvidenceBasedClaim and UnsupportedClaim | Invalid, missing, duplicate, incorrect, and unrelated-evidence fixtures. Semantic judgment requires independent review. | COMPLETE |
| Preserve per-attempt diagnostics and provide retry feedback at temperature 0.0 | src/providers/ollama.py evaluate and src/harness.py judge_with_retries | HTTP mock verifies the schema, feedback, temperature, and exhaustion. Live schema 2 acceptance is pending. | PARTIAL |
| Preserve neighboring cases on expected provider I/O failures | src/harness.py retry and src/providers/codex.py generate | Generation and judgment OSError fixtures, fake process cancellation test | COMPLETE |
| Suppress full-baseline comparison on incomplete populations | src/reporting.py markdown_report and dashboard/app.py | Re-rendering the archived regression suppresses deltas in Markdown and Streamlit AppTest | COMPLETE |
| Keep legacy baseline, regression and calibration evidence readable | src/schemas.py LegacyJudgeOutput, src/storage.py RunResult and verify_calibration | Preserved archive checksums and legacy load tests. Legacy calibration does not authorize schema 2. | COMPLETE |
| Live development and holdout replay using the corrected judge | src/replay_judge.py replay and tests/fixtures | Commands prepared and held for the next phase | NOT VERIFIED |
| Complete a matched 50-case quality-threshold regression | GitHub Actions and src/harness.py | The historical regression failed at 49/50. No new official runs were executed in this correction phase. | NOT VERIFIED |
| Independently review semantic judgments | docs/ai-audit/08-evaluation-integrity-correction.md | A student must adjudicate evidence relevance and claim coverage | NOT VERIFIED |
