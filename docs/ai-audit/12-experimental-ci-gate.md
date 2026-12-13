# Experimental assignment CI gate

The student authorized these runs for assignment demonstration. The Codex judge requested gpt-6.2-sol at medium reasoning effort. It passed 16/16 structural checks, 11/11 calibration cases and both bias checks, but matched only 13/16 frozen semantic expectations. It has no verified temperature control and does not meet production acceptance criteria.

The workflow explicitly enables experimental assignment evaluation. It still requires the matching eleven-case calibration artifact, including the model, CLI configuration, rubric hash and calibration dataset hash. The override leaves the normal approval check intact. Both runs use the same generator, judge, dataset, rubric, metrics and thresholds. The experimental results directory is separate from historical and validated evidence. Only the generator prompt differs between the two run commits.

The student requested a 25-minute execution budget. A completed regression with exit 1 is required to demonstrate the quality gate. An incomplete run or exit 2 remains an execution failure.

## Measured execution outcome

- [Baseline preflight](https://github.com/larsien/AD331/actions/runs/49175195951) failed before inference. A cold Streamlit import exceeded the dashboard test's three-second timeout. The first job published fallback Markdown and reached exit 2. The correction allowed a 30-second import without changing any assertion.
- [Experimental baseline](https://github.com/larsien/AD331/actions/runs/49175356845) passed all 59 tests and started evaluation at 22:55:08 UTC on December 13. The runner's boot timestamp is 23:04:59 UTC, during the evaluation. At 23:12:40 UTC, GitHub marked the job failed and annotated that the self-hosted runner lost communication. It recorded no completed evaluation step, exit code, result metrics or artifact. The persistent experimental directory contained only the calibration input.
- The experimental regression was not dispatched. The baseline was interrupted and the student instructed us to stop initiating experiments on provider or runtime blockers. No official threshold result is inferred from the failure.
- The existing [regression PR](https://github.com/larsien/AD331/pull/1) remains open and unmerged. GitHub reports BEHIND and the historical required check FAILURE. [Earlier exit-2 regression](https://github.com/larsien/AD331/actions/runs/49051839573) and its automated PR report are still historical execution-failure evidence.
- The historical 50/50 passing Gemma baseline and original regression JSON remain unchanged. No new passing baseline or exit-1 live quality failure was obtained.

[Original baseline preflight fallback](../../results/evidence/20261213-experimental-codex-ci/baseline-preflight/report.md) · [Interrupted run step metadata](../../results/evidence/20261213-experimental-codex-ci/baseline/workflow.json) · [GitHub runner annotation](../../results/evidence/20261213-experimental-codex-ci/baseline/annotations.json) · [Runner boot timestamp](../../results/evidence/20261213-experimental-codex-ci/baseline/runner-boot.txt)
