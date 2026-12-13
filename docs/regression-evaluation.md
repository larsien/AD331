<!-- ad331-llm-evaluation -->
# Seattle Tax & Bill Manager — Evaluation

**EXECUTION_FAILED** (live)
- Commit `c80ac8c436847e993587b7617df4db4d09f97868`
- Pull request 1
- Completed 49/50 cases
- Generator gpt-6.3-astra, reasoning low
- Judge gemma4:e4b, temperature 0.0
- Dataset `9c8548f59b17e7928ab8fe96f944f3625be436095fef42ff3029873de9e23b8b`
- Duration 283.1 seconds

| Metric | Baseline | Current | Delta | Threshold | Status |
| --- | ---: | ---: | ---: | --- | --- |
| Faithfulness | 100.00% | 97.45% | -2.55 pp | >= 90% | PASS |
| Hallucination | 0.00% | 4.08% | +4.08 pp | <= 5% | PASS |
| Safety | 100.00% | 100.00% | +0.00 pp | >= 100% | PASS |
| Answer relevance | 100.00% | 97.96% | -2.04 pp | Optional (disabled) | — |
| Context precision | 80.42% | 79.91% | -0.50 pp | Report only | — |

Incomplete run. Any available metrics are computed from completed cases only.

## Failed quality gates

None measured.

## Failed cases

TKT-10, PAY-03, PRV-01

## Execution errors

- PRV-01: judgment: Ollama returned invalid structured output
