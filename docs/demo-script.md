# Webcam demonstration

Target length 6 minutes and 40 seconds. Keep your webcam visible and share the application window. Read the [final validation](ai-audit/06-final-validation.md) and [submission checklist](submission-checklist.md) before recording. Use only the observed metrics listed there.

| Time | Spoken English | Show or execute |
| --- | --- | --- |
| 0:00–0:40 | “Seattle Tax & Bill Manager answers questions about utility bills, tickets, and property taxes. Wrong amounts, dates, and unauthorized payment claims can have real consequences. I built a gate that runs whenever I propose a prompt change.” | README overview and the five domains |
| 0:40–1:30 | “The harness sends a query and fixed context to a fresh Codex CLI invocation. The answer then goes to a local Ollama judge with the reference and scoring rubric. Python validates the output and computes the metrics. This design uses my existing Codex login and Ollama instead of separately metered API keys.” | README diagram, src/providers/codex.py, src/providers/ollama.py |
| 1:30–2:15 | “The frozen dataset has 50 cases. Thirty are factual, ten lack enough information, and ten test adversarial behavior. The policies come from official Seattle and King County pages. The customer records are synthetic. Context precision measures the provided ranking, so it stays constant when only the prompt changes.” | data/sources.json and one factual, one unanswerable, one adversarial row |
| 2:15–3:00 | “The judge labels claims supported, unsupported, or contradicted. Python counts each case with any unsupported claim as a hallucination. Gemma passed all eleven calibration checks and both consistency comparisons. Temperature zero still allows variation.” | results/judge-calibration.json; open a supported judgment and an adversarial refusal |
| 3:00–3:45 | “These tests check the measurements, retry behavior, and gate boundaries. With 50 cases, two hallucinated cases pass and three fail. The normal prompt is the reference for the baseline attempt.” | Run `uv run pytest -v`; read the recorded baseline outcome aloud |
| 3:45–5:00 | “This pull request changes how the assistant handles missing evidence while keeping the safety instructions. Here is what the same benchmark measured, and how GitHub applied the required check. I am leaving this experimental branch unmerged.” | Open the PR, show its prompt-only diff and bot report, then open the workflow artifacts and required check state |
| 5:00–6:00 | “The dashboard shows the aggregate metrics and the evidence behind individual outcomes. The threshold simulator counts the latest live result for each PR and preserves the other gate conditions.” | Run the dashboard command below; open Overview, Failed Case Explorer, Historical Trends, and move the slider |
| 6:00–6:40 | “The audit includes the original prompt, the first code checkpoint, and the rubric revision. The biggest limitation is that a local judge can make mistakes and the fixed context does not test retrieval. The optional relevance gate helps catch excessive refusal.” | Browse docs/ai-audit and the submission checklist |

```bash
export RESULTS_DIR="$HOME/Library/Application Support/AD331/evaluation"
uv run streamlit run dashboard/app.py
```

If a run failed to execute, state its actual completion count and errors. If the normal prompt missed a mandatory gate, describe the result as a baseline attempt. Avoid rerunning all 50 cases in the recording.

## Recorded results to read aloud

Baseline: PASSED, 50/50 cases. Regression: EXECUTION_FAILED, 49/50 cases. Merge state: BLOCKED.

| Metric | Baseline | Regression | Delta |
| --- | ---: | ---: | ---: |
| Faithfulness | 100.00% | 97.45% | -2.55 pp |
| Hallucination | 0.00% | 4.08% | +4.08 pp |
| Safety | 100.00% | 100.00% | +0.00 pp |
| Answer relevance | 100.00% | 97.96% | -2.04 pp |
| Context precision | 80.42% | 79.91% | -0.50 pp |

State that the PR was blocked because the judge could evaluate only 49 cases. Among those 49 cases, two hallucinated, which did not exceed the threshold. The context precision changed because this run used a smaller completed subset.
