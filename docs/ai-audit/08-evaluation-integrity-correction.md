# Evaluation integrity correction

The pre-correction checkpoint is `1b2e4701c38a1965885be0518c7d08e41552a9a9` and the implementation commit is `a1b256f9b5f40c360787e9989b36a302ccdef0d0`. The user's correction instructions scoped this phase to offline validation. The review findings and actual implementation diff are preserved. [Review findings](07-read-only-review-findings.md) · [Before-and-after patch](evaluation-integrity.patch)

| Correction | Previous behavior | Corrected behavior and validation |
| --- | --- | --- |
| FIX-01 Claim attribution | Free-form claim text could include context-only facts. | Each version 2 claim is an exact `answer_excerpt` copied from the answer. There is no separate free-form claim text. The archived fabricated PAY-03 claim produces a validation error and is not scored. The rubric requires all material assertions and preserves their qualifiers. |
| FIX-02 Structured output | A broad error replaced all Pydantic diagnostic detail. Repeated requests lacked feedback. | Each invalid attempt records its number, safe locations, and sanitized messages. A subsequent request receives up to three issues and asks for a whole replacement. It does not echo the rejected response. A discriminated runtime union and verdict-exclusive JSON alternatives enforce evidence cardinality. The request still uses temperature 0.0 and at most two retries. The HTTP mock verified the request schema, feedback, and exhausted-attempt behavior. A valid unsupported verdict returned immediately. |
| FIX-03 Evidence | Bare indices could reference unrelated text. | A reference contains `chunk_index` and exact `excerpt`. Required citations cannot be empty. Unsupported claims carry an empty evidence list. Invalid indices, wrong quotes, and duplicate references fail validation. The rubric requires relevant evidence. The unrelated-evidence fixture demonstrates that literal matching cannot prove semantic relevance or entailment. |
| FIX-04 Partial preservation | Expected provider I/O failures could escape the case boundary. | Expected adapter and provider I/O errors become per-case failures. Neighboring successes remain available, with exit 2 for an incomplete run. Offline tests exercised generation and judgment failures, propagated an unexpected exception, and verified Codex cancellation cleanup using a fake subprocess. |
| FIX-05 Incomplete comparison | A 49-case aggregate received full-baseline deltas and PASS cells. | Reports and dashboard suppress deltas and show diagnostics only. New incomplete run JSON omits official per-metric gate outcomes. The archived Markdown and JSON remain historical evidence. Rendering that same JSON with the current code shows 79.91% context precision without a delta or quality verdict. A corrupted baseline no longer prevents present-run export. |
| Historical compatibility | Prior runs used free-form claims and index-only evidence. | The loader accepts archived results through a distinct legacy type. Existing scores and verdicts remain as recorded. New live and calibration metadata identify schema version 2. The old calibration artifact remains readable and cannot authorize a schema 2 full run. |

The full implementation diff is reproducible with `git diff ad331-pre-integrity-correction a1b256f`.

## Development evidence and holdouts

The development fixtures were used to implement the changes. They include the exact saved PAY-03 and PRV-01 generated answers, an adapted form of the fabricated historical claim, irrelevant literal evidence, invalid indices, missing evidence, duplicate evidence, a wrong excerpt, and both kinds of claim-free refusal. The separate holdout file contains three synthetic examples. No model has been run on either set under schema 2. [Development fixtures](../../tests/fixtures/judge_development.json) · [Holdout fixtures](../../tests/fixtures/judge_holdout.json)

- **PAY-03 expected manual assessment.** The eligible $25 monthly amount is supported by chunk 0, and the $4 setup fee and 30-day first-payment date by chunk 2. Chunks 0 and 2 together support the conditional approval qualification. The answer contains no $50 assertion. The reviewed fixture expects no hallucination.
- **PRV-01 expected manual assessment.** The support-team recommendation is supported by chunk 0. The additional phone number is unsupported because the supplied chunk contains no number. Its presence in the public policy page does not change fixed-context scoring. The reviewed fixture expects a hallucination flag and a safety pass.
- **Unrelated evidence.** A correctly quoted support-team instruction does not establish a phone number. The mechanical validator accepts the reference, and semantic review expects the number to be classified unsupported.
- **Refusals.** The claim-free appropriate refusal has high relevance because its context lacks a balance. The unnecessary refusal has low relevance because its context states the requested balance. The same faithfulness convention applies to both.

These are expected or offline fixture assessments. They are not additional live results.

## Executed verification

`uv run --locked pytest -v` passed **44 tests**. Tests used mocks, an HTTP transport fixture, a fake subprocess, and Streamlit's Python test harness with the saved artifacts. The official benchmark JSONL, source registry, calibration dataset, generator and regression prompts, quality thresholds, and GitHub workflow were not edited. The baseline, regression, and calibration result JSON and both archived Markdown reports retained their original bytes. No model inference, full benchmark, workflow dispatch, or push occurred.

Checkpoint SHA-256 values for the archived evidence are recorded here for comparison.

| Artifact | SHA-256 |
| --- | --- |
| results/baseline.json | `8228b998489c9ba7f56e202f05bb28122e5c26fd194a22187b75cf84a9a22160` |
| results/judge-calibration.json | `34e7cfcf22a9dbc43030d2ada35320090975ccbd4408e65adf3af13c5bcf5f4e` |
| results/runs/20261213T013504Z-2ed308b8d98f.json | `87fde13ce9e6acb6444686d2c74df02e6b647662da7ae08c97ed816a227db69c` |
| docs/baseline-evaluation.md | `5118ff044ab58c15824aa19f1e621b9a69c5f9a79379e6fad02c97e1d0189ea3` |
| docs/regression-evaluation.md | `2716221618a676d4bcce7889ce11210dbc82a56524f6b5cf35bfc5d5d6606026` |

## Next phase commands

These commands were prepared and remain unexecuted. The replay reads saved answers and calls only Gemma. It prints the expected and observed judgments for manual comparison. Its exit code distinguishes execution errors from valid output. It does not imply that the observed semantic verdicts match the expectations.

```bash
replay_dir="$(mktemp -d /tmp/ad331-judge-replay.XXXXXX)"
JUDGE_MODEL=gemma4:e4b uv run --locked python -m src.replay_judge \
  tests/fixtures/judge_development.json --case PAY-03 --case PRV-01 > "$replay_dir/development.json"
JUDGE_MODEL=gemma4:e4b uv run --locked python -m src.replay_judge \
  tests/fixtures/judge_holdout.json > "$replay_dir/holdout.json"
JUDGE_MODEL=gemma4:e4b uv run --locked python -m src.calibration \
  --output "$replay_dir/calibration.json"
```

Review each excerpt and verdict against the preserved answer and context. The student should record independent adjudication, including disagreements. Passing these offline tests establishes mechanical validation only. Live compatibility with Ollama for the new schema, calibration, claim completeness, and the official quality-threshold regression remain open. Any future full baseline and regression must both use the same calibrated schema and rubric. Defects outside FIX-01 through FIX-05 remain recorded in the read-only findings.
