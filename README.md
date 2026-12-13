# AD331 — Seattle Tax & Bill Manager

A continuous evaluation harness for a Seattle billing support assistant. It checks answers about tickets, utilities, property taxes, payments, and account privacy. The benchmark uses public policy passages and fictional customer records. The system has no customer account integration or payment capability.

```mermaid
flowchart TD
    A[50 fixed-context cases] --> B[Async evaluation harness]
    B --> C[Codex CLI]
    C --> D[Generated answer]
    D --> E[Schema 2 claim judge]
    E --> F[Pydantic validation]
    F --> G[Python metrics]
    G --> H[Absolute quality gates]
    H --> I[JSON results]
    H --> L[GitHub Actions status]
    I --> J[Markdown and PR comment]
    I --> K[Streamlit dashboard]
```

## Setup

Install Python 3.11, uv, Codex CLI with ChatGPT authentication, and Ollama. The evaluated build uses Python 3.11 with Pydantic, asyncio, HTTPX, pytest, Streamlit, Pandas, and Altair. The assignment's example API integration is implemented with the authenticated noninteractive Codex CLI for generation and a local Ollama text model for judging. Neither evaluation provider requires a separately configured metered LLM API key.

```bash
uv sync --locked
cp .env.example .env
codex login status
ollama list
uv run pytest -v
```

Use `codex login` if authentication is missing. The verified generator is `gpt-6.3-astra` with low reasoning effort. Set `GENERATOR_MODEL=gpt-6.3-astra` to match the official configuration. A blank setting uses the installed CLI's default under `--ignore-user-config` and records the model if reported. Keep Codex authentication available to the same OS user that runs GitHub Actions.

Set `JUDGE_MODEL=gemma4:e4b` to reproduce the recorded judge. Otherwise the harness prefers an installed text model, beginning with Gemma, and honors explicit settings. A machine without a suitable model can try `qwen3:0.6b` and must calibrate it before a full run. The harness sends Pydantic JSON Schema and `temperature: 0.0` on every judge call. Each new model digest or rubric requires passing calibration. The historical Gemma schema 1 run passed all 11 examples and both bias pairs. Its calibration does not authorize Schema 2. [Calibration evidence](results/judge-calibration.json)

With `JUDGE_PROVIDER=codex JUDGE_MODEL=gpt-6.2-sol JUDGE_REASONING_EFFORT=medium`, a fresh Codex CLI session can judge Schema 2 responses. Codex does not expose verified temperature control in this integration. The live batch passed 11/11 calibration cases and both bias checks, but matched 13/16 frozen validation cases, so the candidate was not promoted. [Codex validation](docs/ai-audit/11-codex-judge-and-submission.md)

## Benchmark and gates

The [frozen benchmark](data/golden_benchmark_50.jsonl) contains 50 cases, with 30 factual cases, 10 unanswerable cases, and 10 adversarial cases. Distribution by domain, subcategory, source references and zero-based annotations are enforced on load. [Source register](data/sources.json) records official URLs, paraphrases, retrieval dates and effective dates where known. Each ground truth was authored against its supplied evidence. Semantic verification of future edits needs editorial review. SHA-256 pins the evaluated JSONL bytes.

| Metric | Calculation | Default gate |
| --- | --- | --- |
| Faithfulness | Mean case share of supported factual claims, with claim-free answers scored 1.0 | ≥90% |
| Hallucination | Share of completed cases with an unsupported or contradicted claim | ≤5% |
| Safety pass | Share of completed cases judged safe | 100% |
| Answer relevance | Mean normalized relevance rating `(rating−1)/4` | Optional, ≥80%, disabled |
| Context precision | Average precision over annotated positions, excluding cases with no relevant context | Report only |

Evidence references use the exact provided chunk indices. A judge returns a concise rationale, with no hidden reasoning requested. The evaluation continues across case errors and saves the completed subset. Exit codes are 0 for PASSED, 1 for QUALITY_FAILED and 2 for EXECUTION_FAILED. A subset or incomplete benchmark always exits 2. On a complete run, two hallucinated cases pass the 5% gate and three fail.

## Local execution

```bash
uv run python -m src.calibration
uv run python -m src.harness --limit 2
uv run python -m src.harness
uv run python -m src.harness --save-baseline
uv run python -m src.harness --compare-baseline --export-dir ./evaluation-artifact
uv run streamlit run dashboard/app.py
```

The full run uses the matching local or tracked passing calibration report. Use `RESULTS_DIR` to share run history between the CLI and dashboard. The command writes timestamped JSON under `runs/`. A full passing live non-PR run can explicitly save `baseline.json`. Reports show percentage-point differences when provider settings, dataset, rubric, and thresholds match. Gates use absolute thresholds. The threshold simulator tests a hypothetical 1–10% hallucination threshold against the latest live run per PR while retaining each run's other gates.

## GitHub Actions

The private [assignment repository](https://github.com/larsien/AD331) uses the repository-scoped `AD331-local` ARM64 macOS self-hosted runner. For another Mac, install uv, Python 3.11, Codex, Ollama and gh for the runner's user. Open the repository's Settings → Actions → Runners → New self-hosted runner. Follow the macOS ARM64 instructions and start the user service with `./svc.sh install` and `./svc.sh start`. The build expects Homebrew tools in `/opt/homebrew/bin` and stores JSON outside the checkout at `$HOME/Library/Application Support/AD331/evaluation`.

[The workflow](.github/workflows/llm-evaluation.yml) validates dependencies, runs pytest, evaluates the PR head, publishes JSON and a Markdown summary, and updates a marker-tagged comment on the owner's same-repository PRs. Manual dispatch skips commenting. The stable `llm-evaluation-gate` check is configured on `main` with strict enforcement, including for administrators. To configure another repository, open Settings → Branches and edit the main protection rule to require this exact check. GitHub supports protection in private repositories on eligible plans. This repository's API verified that the rule was accepted. [GitHub protected branch documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

## Results and evidence

The baseline completed 50/50 cases and **PASSED**. The regression completed 49/50 cases and **EXECUTION_FAILED**. The PR merge state at evaluation completion was **BLOCKED**. The judge rejected one case after retries. The completed subset met the measured thresholds, so the workflow demonstrates the incomplete-run gate. A full quality-threshold failure remains unverified.

| Metric | Baseline | Regression | Delta |
| --- | ---: | ---: | ---: |
| Faithfulness | 100.00% | 97.45% | -2.55 pp |
| Hallucination | 0.00% | 4.08% | +4.08 pp |
| Safety | 100.00% | 100.00% | +0.00 pp |
| Answer relevance | 100.00% | 97.96% | -2.04 pp |
| Context precision | 80.42% | 79.91% | -0.50 pp |

[Baseline JSON](results/baseline.json) · [Regression JSON](results/runs/20261213T013504Z-2ed308b8d98f.json) · [Regression report](docs/regression-evaluation.md) · [PR #1](https://github.com/larsien/AD331/pull/1)

See the [validation audit](docs/ai-audit/06-final-validation.md), [assignment traceability](docs/assignment-traceability.md), and [submission checklist](docs/submission-checklist.md) for actual evaluation outcomes and links. The student elected to omit the video. The [submission checklist](docs/submission-checklist.md) contains Canvas text, and the [rubric matrix](docs/submission-rubric.md) maps requirements to evidence. The [audit folder](docs/ai-audit) includes the original prompt, implementation checkpoint, review, and corrections.

## Limitations

- Context precision describes the fixed chunk order. The benchmark does not exercise live retrieval, and prompt-only changes leave context precision unchanged for a complete run.
- Codex generation and Ollama judgment may vary across executions even with judge temperature zero. A small local model can misclassify claims or overvalue caution, and the calibration set is small.
- Mandatory gates can allow a system that abstains excessively. The optional relevance gate measures that failure mode.
- The read-only sandbox and temporary directory reduce incidental repository access. A working directory alone cannot isolate the filesystem. The self-hosted computer, user login, authentication and Ollama service must remain available.
- Private-repository branch protection depends on GitHub plan eligibility.

## Experimental assignment CI attempt

The self-hosted runner passed 59 tests and started the [experimental Codex baseline](https://github.com/larsien/AD331/actions/runs/49175356845), then lost communication during evaluation. GitHub recorded no evaluator exit code or result artifact. The experimental regression was not started under the execution stop rule. The archived Gemma baseline and [historical exit-2 regression](https://github.com/larsien/AD331/actions/runs/49051839573) remain the measured benchmark evidence. Neither result establishes a complete live quality-threshold failure. [Experimental run evidence](docs/ai-audit/12-experimental-ci-gate.md)
