# Implementation review

This was agent self-review. Independent student review remains open.

| Area | Observation |
| --- | --- |
| Judge request | Verified temperature 0.0 in the HTTP payload with a mock transport. The first live response cited an out-of-range index. |
| Metrics and boundaries | Verified direct claim ratios, normalized relevance, deterministic context average precision, 4%/6% hallucination and 90%/89% faithfulness. |
| Dataset | The loader rejects mislabeled distributions, invalid indices and source mismatches. Case-by-case semantic consistency is editorial. |
| Leakage | Generation input contains only prompt, query and context. Ground truth is given to the judge after the generation call. |
| Concurrency and retries | Mock instrumentation verified case, generator and judge peaks of 5, 3 and 1. Invalid responses retry. Permanent failures preserve neighboring results. |
| Partial evaluation | The gate requires all 50 cases. An intentional two-case live smoke produced exit 2, with both case results stored. |
| Baseline comparison | Prompt hash intentionally can differ; mismatches in data, provider configuration, rubric or gates suppress deltas. |
| Actions reporting | Report and artifact steps run after a captured quality exit code. An absent report produces an execution-failure summary, and the final step sets the check state. |
| Dashboard | Simulation uses the gate module, filters to live PR results, and chooses the latest run per PR. |
| Calibration | Initial local models confused absent evidence with contradiction or extracted refusal text as claims. Gemma followed the clarified examples and passed all 11 selected calibration cases. |

 Student review: independently inspect the benchmark source paraphrases and a sample of judge assessments, then record agreement or disagreements here.

The first pull request workflow revealed a configuration defect that the default local test invocation missed. Pydantic treated the exported temperature as a string and rejected it against the numeric literal. The workflow correctly published its fallback report and stopped with exit 2. Commit `f18e985` validates a zero-only float after normal environment coercion. An environment-specific test now covers zero acceptance and nonzero rejection.

The original baseline obtained the Git SHA at completion. A tests-only commit landed while that evaluation ran, so the stored SHA represents end-of-run HEAD. The prompts, dataset and evaluator were unchanged across those two commits. Future runs resolve their Git provenance before generation.
