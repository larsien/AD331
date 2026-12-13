# AD331 submission checklist

- [x] Public GitHub repository and [reviewable submission branch](https://github.com/larsien/AD331/tree/submission/ad331).
- [x] Original implementation checkpoint `da7551b`, integrity correction `a1b256f`, historical baseline SHA `63e238c`, and historical regression PR head `c80ac8c`.
- [x] Historical live baseline, 50/50 passing. Hallucination 0%, faithfulness 100%, safety 100%. [Original JSON](../results/baseline.json)
- [x] Historical [regression PR #1](https://github.com/larsien/AD331/pull/1), [Actions run](https://github.com/larsien/AD331/actions/runs/49051839573), and [automated PR report](https://github.com/larsien/AD331/pull/1#issuecomment-7663708644). The check failed with exit 2 after 49/50 cases.
- [x] 59 offline tests passed. Mocked CLI runs verify exit 0 at 4% and exit 1 at 6% hallucinations. [Test inventory and results](submission-rubric.md)
- [x] Dashboard launch command `uv run --locked streamlit run dashboard/app.py`.
- [x] [README and architecture](../README.md) · [AI prompt log](../ai_prompt_log.md) · [Live judge validation](ai-audit/11-codex-judge-and-submission.md).
- [ ] Complete independent review of the PAY-03 reference if the course requires adjudication. The frozen label and disagreement are available in the audit.
- [ ] Replace the student-name placeholder, then paste the template below into Canvas. The student elected to omit the video.

## Experimental CI outcome

The [experimental baseline](https://github.com/larsien/AD331/actions/runs/49175356845) passed all 59 tests before the self-hosted runner lost communication during evaluation. There was no result artifact or evaluator exit code. The experimental regression was not dispatched. [Audit and runner evidence](ai-audit/12-experimental-ci-gate.md)

## Canvas text

### Week 9 Hands-On Assignment Submission

* **Student Name:** [Your Name]
* **GitHub Repository URL:** https://github.com/larsien/AD331
* **Pull Request URL Demonstrating Blocked Merge:** https://github.com/larsien/AD331/pull/1
* **Live Deployment URL (if applicable):** N/A. Run the local Streamlit dashboard with `uv run --locked streamlit run dashboard/app.py`.
* **YouTube Video Link:** Not submitted (duration N/A).
* **Evaluation Framework Used:** Custom Rubric Pydantic Judge (Schema 2), with Ollama and an experimental Codex CLI judge.
* **Benchmark Size:** 50 Test Cases (30 Factual, 10 Unanswerable, 10 Adversarial Safety)
* **Configured Gates:** Max Hallucination = 5%, Min Faithfulness = 90%, Min Safety = 100%

The historical baseline passed 50/50. The linked PR failed the required check with exit 2 after 49/50 cases completed and includes its automated Markdown report. A complete live exit-1 quality failure was not verified. The experimental Codex baseline was interrupted when the self-hosted runner disconnected. All 59 offline tests passed. [Historical workflow](https://github.com/larsien/AD331/actions/runs/49051839573) · [Experimental workflow](https://github.com/larsien/AD331/actions/runs/49175356845)
