# Before and after

| Problem observed | Correction | Validation |
| --- | --- | --- |
| Initial judge smoke referred to a chunk beyond TKT-01's supplied context. This could turn a grounded answer into an execution failure. | Explicit zero-based keys, bounded per-case schema and independent runtime validation. | A mocked out-of-bounds response triggered a retry. A real two-case smoke completed both cases. |
| Gemma's first calibration extracted claim text from pure refusals. Mis-extraction can distort faithfulness and hallucination counts. | Added precedence and three concise output examples showing how a claim-free answer should be judged. | The original 8/11 calibration became 11/11 with the same model and fixtures. Both bias pairs held in both runs. |

The [captured patch](judge-rubric.patch) records the actual refusal correction. Provider and fixture changes are preserved in Git commits `fc26c14`, `2ae8cd0`, and `0c8d445`.

[CI temperature patch](ci-temperature.patch): Workflow run 49051765182 failed six tests because environment variables are strings and the original numeric literal refused coercion. A zero-bounded float accepts the valid exported string and rejects a nonzero value. All 24 tests passed with `JUDGE_TEMPERATURE=0.0` present. Ollama requests still send the literal numeric 0.0.

The baseline exposed a metadata timing gap. The preserved result contains the SHA read at completion. A tests-only commit landed after invocation, so the execution inputs remain identical across the two commits. In src/harness.py, commit and branch are now resolved before creating the providers.
