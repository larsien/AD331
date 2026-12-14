# AI prompt and verification log

## Preserved inputs and generated output

The [verbatim Master Implementation Prompt](docs/ai-audit/01-initial-prompt.md) is the initial user input. The actual generated implementation is preserved in Git at [initial checkpoint `da7551b`](https://github.com/larsien/AD331/tree/da7551b). This is the source tree from the initial generation. The [checkpoint log](docs/ai-audit/02-initial-implementation.md) records 20 passing mock tests at that point. No synthetic chat transcript or recreated first response was used.

The following commands expose the exact saved input and generated files from that checkpoint.

```bash
git show da7551b:docs/ai-audit/01-initial-prompt.md
git ls-tree -r --name-only da7551b
git show da7551b:src/metrics.py
git show da7551b:src/harness.py
```

## Four verified corrections

| Finding and evidence | Before | After and verification |
| --- | --- | --- |
| **PAY-03 false hallucination attribution.** The historical judge introduced a $50 starting-price claim from context. The answer did not state it. | `claim: Nonempty` accepted free-form wording and `evidence_indices: list[Index]` checked location without checking the quote. | Schema 2 requires an exact answer excerpt and exact context excerpts before Python scores. The archived false attribution is rejected in a regression test. Literal overlap still leaves semantic relevance and completeness to review. [Observed run](results/runs/20261213T013504Z-2ed308b8d98f.json) |
| **PRV-01 retry diagnostics.** The historical run ended after three invalid judgments and saved only a generic error. | `raise TransientProviderError("Ollama returned invalid structured output")` discarded the validation paths. | `InvalidJudgeOutput.from_validation(error)` preserves sanitized paths and messages. `judge_with_retries` records each attempt and gives concise feedback without changing the retry cap. An HTTP fixture proves all failed attempts survive and no invalid result receives a score. |
| **Incomplete populations.** Historical Markdown showed a −0.50 pp context-precision delta despite a 50-case baseline and 49-case regression. | The report calculated `(new-old)*100` whenever provider metadata matched. | The report and dashboard require complete comparable populations before computing deltas. A stored-archive test verifies no delta appears and the original JSON hash is preserved. |
| **CI temperature coercion.** The first Actions attempt rejected the exported string `"0.0"` during configuration loading. | `judge_temperature: Literal[0.0] = 0.0` rejected the environment string. | `judge_temperature: float = Field(0.0, ge=0, le=0)` accepts the numeric string and rejects nonzero values. A mock transport verifies numeric `temperature: 0.0` in the Ollama request. The corrected CI run reached the evaluator, uploaded artifacts and posted its report. [First run](https://github.com/larsien/AD331/actions/runs/49051765182) · [Corrected run](https://github.com/larsien/AD331/actions/runs/49051839573) |

[Actual Schema 2 and partial-result diff](docs/ai-audit/evaluation-integrity.patch) · [Actual CI temperature diff](docs/ai-audit/ci-temperature.patch) · [Correction prompts](docs/ai-audit/04-correction-prompts.md)

## Structural and semantic verification

Schema validation proves the returned excerpts and evidence references have the required shape and match the supplied strings. The claim list is produced in one model call. Python validates the structured judgment and then calculates the five metrics. It does not assign a score to an invalid judgment.

The live Gemma and Qwen comparisons exposed omissions, merged claims, irrelevant evidence, refusal misclassification, and conflation of safety with factual grounding. Those are observed semantic errors. Verbatim matching alone cannot prevent them. [Gemma findings](docs/ai-audit/09-targeted-live-judge-validation.md) · [Qwen findings](docs/ai-audit/10-comparative-judge-selection.md) · [Codex findings](docs/ai-audit/11-codex-judge-and-submission.md)

---

# AD331 State-Graph ReAct Agent — session audit (2026-12-13)

## Initial prompt and generation

The initial user input for this assignment was the full “AD331 — State-Graph ReAct Agent” mission statement (30-minute timebox; typed `AgentState` + six named nodes + `END`; four simulated tools; mock + env-configured LLM; 6-iteration bound; SHA-256 canonical-JSON fingerprints; `interrupt()`/`Command(resume=…)` HITL; thread checkpointing; Streamlit UI; seven required tests; Docker Compose demo; this audit log). No synthetic transcript was created. The actual first implementation is preserved in Git at commit `92e4b42` (`agent: initial state-graph generation v1 (pre-audit)`) — inspect with `git show 92e4b42:src/agent/graph.py` etc. LangGraph API usage (`interrupt()`, `Command(resume=…)`, conditional edges, `version="v2"` interrupts) was checked against current Context7 documentation before coding; the key operational fact is that a node restarts from the top on resume, so no mutation may precede `interrupt()`.

Milestone concepts applied, briefly: explicit typed state makes execution inspectable from checkpoints (production: debuggable, replayable runs); tool classification decides autonomy vs. approval (production: least-privilege automation); fingerprint-as-identity binds approval and idempotency to an exact call (production: exactly-once side effects); graph-owned control flow vs. prompt-owned flow (production: safety invariants hold regardless of model); per-thread checkpointing isolates sessions (production: no cross-session leakage, resumable long operations).

## Defects found in the actual initial generation — and fixes

Evidence: first smoke run `results/agent-smoke-v1.txt`; first test run `results/agent-audit-v1.txt` (10 passed / 6 failed); fixed runs `results/agent-qa-v2.txt` (16 passed) and `results/agent-full-suite.txt` (75 passed). Before/after diff: [`docs/state-graph-audit.patch`](docs/state-graph-audit.patch) (`git diff 92e4b42 6b62a92 -- src/agent`).

| # | Defect (genuine, reproduced) | Before (v1) | After (fix, commit `6b62a92`) | Verification |
|---|---|---|---|---|
| D1 | Non-normalized hashing defeats duplicate detection: `1500.0`/`" vendor "` vs `1500`/`"vendor"` hash differently → wire executes twice | `canonical_fingerprint` hashed raw args (sorted keys only) | `normalize_args`: strip strings, numeric strings→numbers, integral floats→ints, recursive | `test_fingerprint_normalization_unit`, `test_normalized_duplicate_detection` pass |
| D2 | Rejection loop: rejecting scale dropped only that call; remaining queue triggered further approvals and safe executions | gate returned `pending[1:]`, routed to circuit breaker | reject clears the whole queue, sets `abort_reason=rejected`, routes to `abort_recovery_node` | `test_rejection_without_execution_or_repeated_approval` passes (zero executions, no second prompt) |
| D3 | Unbound approval: any resume payload approved the pending call; stale fingerprint executed it | gate never compared fingerprints; service never pre-checked | service rejects stale submissions without invoking; gate validates fingerprint, mismatch → `stale_approval` abort | `test_stale_approval_fingerprint_rejected` passes (no execution, correct approval still works) |
| D4 | Input-state mutation: executor `pending.pop(0)` mutated the caller's state list in place, corrupting snapshot comparisons | in-place `pop(0)` on shared list (3 sites) | fresh `remaining = list(pending[1:])` copies returned | `test_nodes_do_not_mutate_input_state` (deepcopy equality) passes |
| D5 | Smoke defects in mock planner: (a) amount regex matched “3 replicas” → $3 wire; (b) planner re-proposed the same actions on same-turn re-entry → false duplicate abort, scenario never completed | first-number regex; propose-before-finalize ordering | `$`-anchored amount regex; same-turn results finalize before re-proposing | CLI demo completes: replicas 3, $1,500 wire, balance $8,500 (`results/agent-smoke-v1.txt` vs fixed run) |
| D6 | Test-oracle error (implementation correct): iteration-bound test expected 6 executions, but alternating proposals are cache-skipped by the idempotency ledger (2 executions, 6 planner calls) | `assert executions == 6` | oracle corrected to bound properties (status/iteration/planner calls, executions ≤ 6) with rationale comment | `test_six_iteration_hard_bound` passes |

Audit dimensions covered by tests: state mutation (D4 unit test), rejection loops (D2), normalized hashing (D1 unit + integration), checkpoint resumption (exact-state approval test + cross-service same-checkpointer memory test), session isolation (interleaved threads), duplicate execution (duplicate/stale approval tests, ledger cache-skip, breaker trip before re-execution).

## Verification results (actual)

- `results/agent-audit-v1.txt`: 10 passed, 6 failed (D1×2, D2, D3, D4, D6) — first run against v1.
- `results/agent-qa-v2.txt`: agent tests 16 passed after fixes.
- `results/agent-full-suite.txt`: 75 passed (59 pre-existing harness tests unaffected + 16 agent tests).
- Docker verification output preserved under `results/` (see `submission.md`).

## Limitations honestly stated

Real-LLM (`openai-compatible`) planner is implemented and env-configured but was **not** live-verified in this session (no endpoint exercised); all verified behavior uses the deterministic mock. `MemorySaver` fallback loses state on restart (SQLite is the default). No AI mistakes, prompts, or test results in this log were fabricated: D1–D6 each trace to preserved terminal output and Git history (`92e4b42` → `6b62a92`).
