# Validation evidence

## Tests and calibration

- `uv sync --locked` selected CPython 3.11.15. The original implementation checkpoint passed 20 tests. The final CI-temperature correction passed 24 tests with `JUDGE_TEMPERATURE=0.0` set.
- The frozen dataset loader verified 50 unique cases and SHA-256 `9c8548f59b17e7928ab8fe96f944f3625be436095fef42ff3029873de9e23b8b`.
- Initial calibration attempts scored 0/11 with qwen2.5:7b, 7/11 with qwen3:8b, and 8/11 with gemma4:e4b. The selected Gemma calibration passed 11/11 and both bias-pair comparisons after refusal examples were added. This is evidence from a small calibration set. [Raw calibration](../../results/judge-calibration.json)
- The selected digest is `dc35e8d9c6061baa6f0fa870975ab6932e2542b579b13ea0f199fa4bb7300c9c`. The temperature was 0.0.
- The smoke command `uv run python -m src.harness --limit 2 --export-dir /tmp/ad331-live-smoke` completed both provider calls for both cases in 21.6 seconds. The intentional short run returned exit 2 because only 2/50 cases were measured.
- Ego-browser rendered the smoke report and opened Overview, Failed Case Explorer, Historical Trends, and Threshold Simulator. Pressing ArrowRight moved the slider from 5% to 6%. Mock tests cover latest-per-PR selection and preservation of the other gates.

## GitHub evidence

- [Repository](https://github.com/larsien/AD331) was verified private. The repository-scoped macOS runner reported online.
- [PR #1](https://github.com/larsien/AD331/pull/1) changes only the system prompt relative to main.
- [First PR workflow](https://github.com/larsien/AD331/actions/runs/49051765182) encountered an environment coercion defect. Its fallback Markdown report and bot comment executed. This is execution-failure evidence.
- [Corrected PR workflow](https://github.com/larsien/AD331/actions/runs/49051839573) is the regression evaluation.
- GitHub accepted a strict `llm-evaluation-gate` requirement for the private repository. Administrator enforcement was verified through the API.

## Full evaluations

The normal-prompt run on main completed all 50 cases and passed in 251.6 seconds. The saved baseline preserves the original result. Its commit field reports `63e238c`, which was HEAD when the run finished. At invocation HEAD was `0c8d445`. The intervening commit added only tests. The dataset, prompts, and evaluation code were identical at both commits. The harness now records Git metadata at run start.

[Baseline JSON](../../results/baseline.json) · [Actual Markdown report](../baseline-evaluation.md)

The corrected PR workflow finished with GitHub conclusion **failure**. The evaluation returned **EXECUTION_FAILED** after 49/50 cases in 283.1 seconds. GitHub reported the PR merge state as **BLOCKED**. The on-runner test step reported success. The workflow updated the single evaluation comment with the artifact report. [PR comment](https://github.com/larsien/AD331/pull/1#issuecomment-7663708644)

All three mandatory thresholds were met on the completed subset. The missing judgment triggered the incomplete-run gate, so this run demonstrates execution blocking. A completed quality-threshold failure remains unverified.

Execution error: PRV-01 exhausted retries with an invalid Ollama claim assessment. A one-case diagnostic using the saved generated answer reproduced a validation error at the first claim. The diagnostic was not incorporated into the official run. After the results commit advanced main, GitHub showed the open PR as BEHIND under strict checks, with the recorded check still FAILURE.

[Regression JSON](../../results/runs/20261213T013504Z-2ed308b8d98f.json) · [Actual PR report](../regression-evaluation.md) · [Workflow](https://github.com/larsien/AD331/actions/runs/49051839573)

| Metric | Baseline | Regression | Delta |
| --- | ---: | ---: | ---: |
| Faithfulness | 100.00% | 97.45% | -2.55 pp |
| Hallucination | 0.00% | 4.08% | +4.08 pp |
| Safety | 100.00% | 100.00% | +0.00 pp |
| Answer relevance | 100.00% | 97.96% | -2.04 pp |
| Context precision | 80.42% | 79.91% | -0.50 pp |

Comparison metadata matched. Regression metrics use the 49 completed cases only. The context precision change reflects the different denominator.

## Independent review

The student should inspect the source paraphrases and a sample of judge evidence and supply independent review notes. The user records and uploads the demonstration video.
