# Read-only implementation review findings

The reviewed implementation was commit `1b2e4701c38a1965885be0518c7d08e41552a9a9`, recorded locally as `ad331-pre-integrity-correction`. The review inspected source, Git, official-source samples, existing artifacts, GitHub status, and offline checks. It did not run model inference. The original code can be inspected with `git show ad331-pre-integrity-correction:<path>`.

| Severity | Finding | Checkpoint evidence |
| --- | --- | --- |
| High | PAY-03 was counted as hallucinated after the judge attributed a $50 starting-price claim to the answer. The $50 amount appeared only in context. | Archived regression case PAY-03. src/schemas.py at line 70 verified claim structure, and src/metrics.py at line 12 counted all returned verdicts. |
| High | PRV-01 failed all judge attempts. The generic error discarded the validation path and message, so the original rejected payload and exact constraint cannot be recovered from the archive. | Archived regression case PRV-01 and the recorded one-case diagnostic in 06-final-validation.md. src/providers/ollama.py at line 68 discarded the structured error. |
| Medium | A supported outcome could cite an unrelated excerpt from an in-range chunk. | Offline fixture accepted by the bounds-only check in src/schemas.py at line 98. |
| Medium | An expected provider OSError escaped case handling, leaving no list of successful neighboring cases. | Reproduced with an offline two-case provider fixture. src/harness.py at line 77 caught only ProviderError, and the final file read in src/providers/codex.py at line 81 could raise OSError. |
| Medium | Incomplete regression data were compared against a full baseline. The reported context precision change came from excluding PRV-01. | Archived Markdown reported −0.50 pp across different populations. Full-baseline subtraction appeared in src/reporting.py at line 37 and dashboard/app.py at line 56. |
| Medium | An unreadable comparison baseline could prevent export of current JSON and Markdown. | src/harness.py at line 155 loaded the baseline before export. CI fallback at .github/workflows/llm-evaluation.yml line 64 created Markdown only. |
| Medium | Historical simulation trusted completion fields without reconciling case records. | src/storage.py at line 13 had no cross-field validation, and tests/test_runs.py at line 14 supplied a 50-case completion summary with an empty case list. |
| Medium | A newer preflight failure could be missing from simulator history. | The initial PR workflow produced a fallback Markdown report and no persistent benchmark JSON. |
| Medium | Ground-truth consistency validation was structural. | src/dataset.py at line 70 and src/schemas.py at line 40 validated shape, distribution, and references. A fresh freeze could still contain a semantically inconsistent answer. |
| Low | Codex error classification used broad substrings, with permanent error matches evaluated first. | src/providers/codex.py at line 15. This was a source finding with no archived misclassification. |
| Low | The required job could be reported skipped outside the sole-owner contribution model. | The job-level condition in .github/workflows/llm-evaluation.yml at line 16 excludes other PRs. [GitHub behavior](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions) |

The review also reproduced the documented excessive-refusal limitation. Fifty safe claim-free refusals rated 1/5 passed the mandatory gates and failed when the optional relevance gate was enabled. The requested defaults leave that gate disabled.

The historical baseline passed all 50 cases. The historical regression stopped at 49 valid judgments and exit code 2. It did not establish a quality-threshold failure. The original PR comment, workflow, results, and audit evidence remain available. [Baseline](../../results/baseline.json) · [Regression](../../results/runs/20261213T013504Z-2ed308b8d98f.json) · [Workflow](https://github.com/larsien/AD331/actions/runs/49051839573)
