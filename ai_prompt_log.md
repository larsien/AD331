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
