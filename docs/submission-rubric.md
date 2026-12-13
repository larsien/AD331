# Submission rubric evidence

The point estimates are self-assessments. The course grader determines actual credit.

| Requirement | Maximum | Status | Supporting evidence | Remaining limitation | Estimated points |
| --- | ---: | --- | --- | --- | ---: |
| Benchmark dataset and evaluation engine | 20 | Complete | [Frozen 50-case data](../data/golden_benchmark_50.jsonl), [scoring](../src/metrics.py), [async harness](../src/harness.py), [unit tests](../tests/test_evaluation.py) | Faithfulness and safety still depend on judge validity. | 20 |
| Calibrated LLM-as-a-Judge | 20 | Partial | [Schema 2](../src/schemas.py), [Codex judge](../src/providers/codex_judge.py), [live calibration and bias checks](ai-audit/11-codex-judge-and-submission.md) | Codex has no verified temperature control. Ollama enforces 0.0. Full Codex validation matched 13/16. | 15 |
| GitHub Actions CI/CD regression gate | 25 | Partial | [Passing 50-case baseline](../results/baseline.json), [required check run](https://github.com/larsien/AD331/actions/runs/49051839573), [automated PR report](https://github.com/larsien/AD331/pull/1#issuecomment-7663708644) | Historical PR blocked on exit 2. [Experimental baseline](https://github.com/larsien/AD331/actions/runs/49175356845) lost its runner during evaluation, with no exit code or metrics. The experimental regression was not started. | 15 |
| AI prompt audit and verification | 15 | Complete | [Verbatim prompt and generated tree](../ai_prompt_log.md), [before-and-after diff](ai-audit/evaluation-integrity.patch), [audit archive](ai-audit) | Student adjudication is still pending for PAY-03. | 15 |
| QA and judge calibration tests | 10 | Complete | 59 passed, including factual answers, hallucinations, adversarial refusals, inclusive gating boundaries, and mocked CLI exits 0 and 1. [Evaluation tests](../tests/test_evaluation.py) · [CLI tests](../tests/test_runs.py) · [Codex judge tests](../tests/test_codex_judge.py) | Mocked exit-code tests do not constitute live regression evidence. | 10 |
| Dashboard, video and professionalism | 10 | Partial | [Dashboard](../dashboard/app.py) shows archived runs, distributions, per-case baseline comparisons, trends, and a threshold simulator. [Submission checklist and Canvas text](submission-checklist.md) | The student elected to omit the video. | 5 |
| Total | 100 | **Partially ready** | Submission documents and measured evidence are complete. | A validated full live quality-threshold failure is outstanding. | **80** |
