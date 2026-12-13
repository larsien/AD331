# AD331 submission checklist

- [x] Private GitHub repository and [reviewable submission branch](https://github.com/larsien/AD331/tree/submission/ad331).
- [x] Original implementation checkpoint `da7551b`, integrity correction `a1b256f`, historical baseline SHA `63e238c`, and historical regression PR head `c80ac8c`.
- [x] Historical live baseline, 50/50 passing. Hallucination 0%, faithfulness 100%, safety 100%. [Original JSON](../results/baseline.json)
- [x] Historical [regression PR #1](https://github.com/larsien/AD331/pull/1), [Actions run](https://github.com/larsien/AD331/actions/runs/49051839573), and [automated PR report](https://github.com/larsien/AD331/pull/1#issuecomment-7663708644). The check failed with exit 2 after 49/50 cases.
- [x] 59 offline tests passed. Mocked CLI runs verify exit 0 at 4% and exit 1 at 6% hallucinations. [Test inventory and results](submission-rubric.md)
- [x] Dashboard launch command `uv run --locked streamlit run dashboard/app.py`.
- [x] [README and architecture](../README.md) · [AI prompt log](../ai_prompt_log.md) · [Live judge validation](ai-audit/11-codex-judge-and-submission.md).
- [ ] Complete independent review of the PAY-03 reference if the course requires adjudication. The frozen label and disagreement are available in the audit.
- [ ] Make the private submission branch accessible to the grader under the course instructions, then paste the prepared text below into Canvas. The student elected to omit the video.

## Experimental CI outcome

The [experimental baseline](https://github.com/larsien/AD331/actions/runs/49175356845) passed all 59 tests before the self-hosted runner lost communication during evaluation. There was no result artifact or evaluator exit code. The experimental regression was not dispatched. [Audit and runner evidence](ai-audit/12-experimental-ci-gate.md)

## Canvas text

AD331 Automated CI/CD Evaluation Harness and Hallucination Regression Gate

Submission source — https://github.com/larsien/AD331/tree/submission/ad331

Regression PR — https://github.com/larsien/AD331/pull/1

Historical regression Actions run — https://github.com/larsien/AD331/actions/runs/49051839573

Experimental baseline Actions run — https://github.com/larsien/AD331/actions/runs/49175356845

The historical baseline passed 50/50 with 0% hallucinations and 100% faithfulness and safety. The historical regression completed 49/50, posted an automated PR report and failed the required check with exit code 2. The experimental Codex baseline passed all 59 offline tests, then lost the self-hosted runner during evaluation and produced no metrics or evaluator exit code. The experimental regression was not started. Mocked CLI tests verify quality exit code 1. A complete live quality-threshold failure remains unverified. The evidence and AI audit are in the submission branch. No video is included.
