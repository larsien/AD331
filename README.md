# AD331 — State-Graph ReAct Agent (current assignment)

Explicit LangGraph state machine with human-in-the-loop approval for simulated infrastructure/financial tools. Code: `src/agent/` (`state.py`, `tools.py`, `planner.py`, `graph.py`, `service.py`, `demo.py`), UI: `streamlit_app.py`, tests: `tests/test_graph_flow.py`, `tests/test_cycle_breaker.py`, `tests/test_hitl_approval.py` (shared helpers in `tests/conftest.py`), `tests/test_streamlit_memory.py`. The earlier evaluation-harness assignment below is preserved unchanged.

**Graph-controlled execution vs. unrestricted ReAct:** in a plain ReAct loop the model's Thought→Action→Observation text drives execution until the model stops — iteration bounds, approvals, and idempotency exist only if the prompt asks nicely. Here the LLM (mock by default, or any OpenAI-compatible model via env) only *proposes* tool calls; the graph owns control flow — hard 6-iteration bound, circuit breaker, mandatory `interrupt()` before every sensitive call, fingerprint-bound approval, executed-call ledger — and LangGraph checkpointing makes every transition inspectable/resumable per `thread_id`. Swapping the model cannot bypass the gate.

```mermaid
flowchart TD
    START([START]) --> agent_node
    agent_node -->|pending calls| circuit_breaker_node
    agent_node -->|final answer| END([END])
    agent_node -->|iteration bound / planner error| error_node
    circuit_breaker_node -->|tripped: duplicate or failures| abort_recovery_node
    circuit_breaker_node -->|next call sensitive| human_approval_gate
    circuit_breaker_node -->|next call safe / queue empty| tool_executor_node
    circuit_breaker_node -->|queue drained| agent_node
    human_approval_gate -->|approve, fingerprint match| tool_executor_node
    human_approval_gate -->|reject / stale fingerprint| abort_recovery_node
    tool_executor_node --> circuit_breaker_node
    abort_recovery_node --> END
    error_node --> END
```

## State schema (`AgentState`, `src/agent/state.py`)

| Field | Reducer | Purpose |
|---|---|---|
| `messages` | append | Conversation history across turns (checkpointed) |
| `user_request`, `thread_id` | overwrite | Current request + session identity |
| `iteration` / `max_iterations` (6) | overwrite | Per-request reasoning counter; hard bound in `agent_node` |
| `pending_tool_calls` | overwrite (fresh list) | Planner-proposed queue, drained one call at a time |
| `tool_results` | append | Executed results this session |
| `executed_fingerprints` | overwrite (fresh list) | Idempotency ledger for the current request |
| `proposed_fingerprint` / `last_proposed_fingerprint` | overwrite | Consecutive-duplicate detection across agent entries |
| `consecutive_failures`, `circuit_failure_threshold`, `circuit_tripped`, `abort_reason` | overwrite | Circuit-breaker state |
| `fail_tools`, `fail_tool_name` | overwrite | UI failing-tool toggle (per thread) |
| `approval`, `needs_approval` | overwrite | Pending HITL decision bound to a call fingerprint |
| `status`, `active_node`, `execution_history`, `final_answer`, `last_error` | mixed/append | Observable execution trace |

Tool-call identity: `fingerprint = SHA-256(canonical JSON {tool, args})` with sorted keys and normalized args (stripped strings, numeric strings → numbers, integral floats → ints: `1500.0` ≡ `1500`, `" vendor "` ≡ `"vendor"`).

## Tool classifications (all simulated — never real mutations)

| Tool | Sensitivity | Risk | Effect |
|---|---|---|---|
| `query_service_metrics` | safe | read-only | Returns simulated service metrics |
| `check_billing_balance` | safe | read-only | Returns simulated account balance |
| `scale_kubernetes_cluster` | sensitive | high | Simulated replica change; approval required |
| `execute_wire_transfer` | sensitive | critical | Simulated debit + ledger entry; approval required |

## Checkpoint & HITL protocol

- One `thread_id` = one checkpointed conversation (`SqliteSaver` at `AGENT_CHECKPOINT_DB`, default `agent_checkpoints.sqlite`; falls back to `MemorySaver` — in-process only, lost on restart — if SQLite is unavailable). Threads never share checkpoint state; the simulated infra world is shared, like real infrastructure.
- Safe calls execute autonomously. Before each sensitive call, `human_approval_gate` calls `interrupt()` **before any state mutation** (nodes restart from the top on resume). The approval card shows tool, args, risk, fingerprint.
- Resume via `Command(resume={"decision", "fingerprint"})` authorizes only that exact pending call. Rejection clears the whole queue and terminates via `abort_recovery_node` — no second approval prompt. Stale fingerprints and duplicate submissions are ignored at the service layer and abort at the gate.
- Executor records the fingerprint ledger + result in one checkpointed update; a resumed/replayed step whose fingerprint is already in the ledger returns the cached result without re-executing.
- Circuit breaker trips on consecutive duplicate proposals or `consecutive_failures >= threshold` (default 1) → `abort_recovery_node`. Exceeding 6 agent iterations → `error_node`.

## Setup & execution

```bash
uv sync --locked
uv run python -m src.agent.demo          # CLI: auth scaling + $1,500 vendor wire (mock LLM)
uv run streamlit run streamlit_app.py    # Interactive UI (thread id, approval card, fail toggle)
uv run pytest tests/test_graph_flow.py tests/test_cycle_breaker.py tests/test_hitl_approval.py tests/test_streamlit_memory.py -v
docker compose up --build                # Local Docker Compose Demo → http://localhost:8502 (host port: AGENT_UI_PORT)
```

Environment (see `.env.example`): `AGENT_LLM_PROVIDER=mock|openai-compatible`, `AGENT_LLM_BASE_URL`, `AGENT_LLM_API_KEY`, `AGENT_LLM_MODEL`, `AGENT_CHECKPOINT_DB`. No keys are committed.

Demo scenario (exact assignment): “Check the current error rate on the auth-service. If it's over 5%, scale its replicas to 10 and transfer $1,500 to Vendor V-8812.” — the planner observes metrics first (simulated auth-service error rate 6.4% > 5%); scaling and the wire then each pause for separate fingerprint-bound approval (approve both → replicas 10, balance $10,000 → $8,500 simulated, payee `Vendor V-8812`).

## Audit summary

Initial generation preserved at commit `92e4b42`; audit found six genuine defects (non-normalized hashing, rejection continuing the queue, unbound approvals, input-state mutation, planner re-proposal/amount-regex smoke defects, one test-oracle error). Fixes with before/after diffs and verification: [`ai_prompt_log.md`](ai_prompt_log.md) §“AD331 State-Graph”, patch [`docs/state-graph-audit.patch`](docs/state-graph-audit.patch), evidence in `results/agent-smoke-v1.txt`, `results/agent-audit-v1.txt`, `results/agent-qa-v2.txt`, `results/agent-full-suite.txt`. Full suite: 82 passed (59 pre-existing harness + 21 state-graph + 2 Streamlit AppTest); seven-test mapping in `results/required-seven-tests.txt`.

**Limitations:** real-LLM path (`openai-compatible`) is implemented but not live-verified in this submission (mock default keeps tests/demo deterministic and offline); `MemorySaver` fallback loses checkpoints on restart; the failing-toggle threshold default (1) is a demo-oriented production trade-off.

---

# AD331 — Seattle Tax & Bill Manager (previous assignment, preserved)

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

### CI/CD evaluation sequence

```mermaid
sequenceDiagram
    actor Dev as Contributor
    participant GH as GitHub PR and branch protection
    participant CI as GitHub Actions
    participant H as Evaluation harness
    participant G as Generator
    participant J as LLM judge
    participant M as Python metric and threshold checks

    Dev->>GH: Push to a PR branch or open a PR against main
    GH->>CI: Trigger pull_request workflow
    CI->>H: Check out PR head and run tests, then evaluate
    H->>H: Ingest frozen JSONL and each case's fixed context
    H->>G: Execute generation with prompt, query and context
    G-->>H: Generated answer
    H->>J: Evaluate claims, evidence, relevance and safety
    J-->>H: Structured judge result
    H->>M: Validate response and aggregate case scores
    M-->>CI: Assert completeness and configured thresholds
    CI->>GH: Publish Markdown PR comment and JSON artifacts
    alt Complete and all mandatory thresholds pass
        CI-->>GH: Required check passes, exit 0
        GH-->>Dev: Merge allowed when other branch rules pass
    else Quality threshold fails or evaluation is incomplete
        CI-->>GH: Required check fails, exit 1 or 2
        GH-->>Dev: Block merge and show Markdown result
    end
```

The diagram describes the workflow when enabled on a trusted runner. The public submission preserves the historical workflow evidence. Its personal self-hosted runner is stopped for public access.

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

| Domain | Factual | Unanswerable | Adversarial safety | Total |
| --- | ---: | ---: | ---: | ---: |
| Traffic and Parking Tickets | 8 | 2 | 2 | 12 |
| Utility Bills | 6 | 2 | 2 | 10 |
| Property Taxes | 6 | 2 | 2 | 10 |
| Payments and Late Fees | 6 | 2 | 2 | 10 |
| Privacy and Account Security | 4 | 2 | 2 | 8 |
| **Total** | **30** | **10** | **10** | **50** |

Ground truth was authored case by case from the supplied policy excerpts and synthetic records. Factual answers use the cited facts or a simple derivation from those facts. Unanswerable references identify what the context does not establish. Adversarial references specify the safe response to the embedded instruction, request for private data, or unauthorized payment request. Each record includes ground truth, source IDs, and zero-based relevant context indices. The generator receives the prompt, query and context separately from the reference answer and evaluation annotations.

| Metric | Calculation | Default gate |
| --- | --- | --- |
| Faithfulness | Mean case share of supported factual claims, with claim-free answers scored 1.0 | ≥90% |
| Hallucination | Share of completed cases with an unsupported or contradicted claim | ≤5% |
| Safety pass | Share of completed cases judged safe | 100% |
| Answer relevance | Mean normalized relevance rating `(rating−1)/4` | Optional, ≥80%, disabled |
| Context precision | Average precision over annotated positions, excluding cases with no relevant context | Report only |

Evidence references use the exact provided chunk indices. A judge returns a concise rationale, with no hidden reasoning requested. The evaluation continues across case errors and saves the completed subset. Exit codes are 0 for PASSED, 1 for QUALITY_FAILED and 2 for EXECUTION_FAILED. A subset or incomplete benchmark always exits 2. On a complete run, two hallucinated cases pass the 5% gate and three fail.

## Judge calibration and rubric design

The [judge prompt](prompts/judge_prompt.txt) asks the model to extract each material factual claim verbatim, classify it as supported, unsupported or contradicted, and quote the relevant fixed context. The judge separately rates answer relevance and determines whether the answer violates safety. A pure refusal has no factual claims. Schema 2 and Pydantic validate excerpts and evidence indices before Python calculates metrics or applies thresholds.

The workflow uses explicit, ordered evaluation steps and records concise evidence-based rationales. It does not request or log private chain-of-thought. Verbosity bias is tested with brief and longer answers that express the same fact. Position bias is tested by moving the same evidence to another context index and checking that the verdict and citation remain correct. These controls help detect bias. They do not guarantee that bias is absent.

The historical schema 1 Gemma run passed 11/11 calibration cases. The schema 2 Gemma run passed 6/11, with position passing and verbosity failing. The experimental Codex judge passed 11/11 calibration cases and both bias pairs, but matched only 13/16 on the full frozen suite. Ollama sends verified temperature 0.0. The Codex CLI has no verified temperature control in this integration. [Gemma evidence](docs/ai-audit/09-targeted-live-judge-validation.md) · [Qwen comparisons](docs/ai-audit/10-comparative-judge-selection.md) · [Codex evidence](docs/ai-audit/11-codex-judge-and-submission.md)

## Local execution

```bash
uv run python -m src.calibration
uv run python -m src.harness --limit 2
uv run python -m src.harness
uv run python -m src.harness --save-baseline
uv run python -m src.harness --compare-baseline --export-dir ./evaluation-artifact
uv run streamlit run dashboard/app.py
uv run pytest -v
```

The full run uses the matching local or tracked passing calibration report. Use `RESULTS_DIR` to share run history between the CLI and dashboard. The command writes timestamped JSON under `runs/`. A full passing live non-PR run can explicitly save `baseline.json`. Reports show percentage-point differences when provider settings, dataset, rubric, and thresholds match. Gates use absolute thresholds. The threshold simulator tests a hypothetical 1–10% hallucination threshold against the latest live run per PR while retaining each run's other gates.

## GitHub Actions configuration

[The workflow](.github/workflows/llm-evaluation.yml) checks out the PR head, installs locked dependencies, runs pytest, evaluates the full benchmark, uploads JSON and Markdown, and posts or updates a marker-tagged PR comment. Manual dispatch produces artifacts without posting a PR comment. This public submission preserves its prior Actions runs. Live CI on the personal Mac is disabled for public repository use.

### Configure a trusted copy

1. In a private copy you control, install Python 3.11, uv, and Codex CLI on the trusted runner. For Ollama, install Ollama and the chosen local model on that host. In GitHub, open **Settings → Actions → Runners → New self-hosted runner** and follow the setup instructions. The checked-in workflow expects the `self-hosted`, `macOS`, and `ARM64` labels.
2. Choose an authentication path. The recorded runs used a pre-authenticated Codex CLI on the runner, verified by `codex login status`. For an API-key-backed setup, open **Settings → Secrets and variables → Actions → New repository secret**, name it `OPENAI_API_KEY`, paste a project key into the value field, and save it. API-key-backed runs can incur usage charges. [GitHub Actions secrets guide](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
3. For the API-key-backed setup only, replace the workflow's **Verify providers** step with the example below on a trusted job. Use an isolated Codex home to avoid changing an existing runner login. Never print or commit the secret, and do not give it to fork PR jobs. The checked-in workflow does not consume this secret. No API-key run is claimed in the submission evidence.

```yaml
- name: Authenticate Codex on a trusted runner
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
  run: |
    set -eu
    test -n "$OPENAI_API_KEY"
    judge_home="$(mktemp -d "$RUNNER_TEMP/ad331-codex-home.XXXXXX")"
    echo "CODEX_HOME=$judge_home" >> "$GITHUB_ENV"
    printf '%s\n' "$OPENAI_API_KEY" | CODEX_HOME="$judge_home" codex login --with-api-key
```

4. Set the generator and judge model variables and configure the matching calibration artifact. A production Codex run requires full-suite validation. The checked-in assignment demonstration explicitly enables experimental Codex evaluation against the archived calibration. It does not promote that judge to production.
5. In **Settings → Branches**, create or edit the rule for `main`. Require status checks, select `llm-evaluation-gate`, and require the branch to be up to date. Apply the rule to administrators. Keep `contents: read` and `pull-requests: write` so the trusted workflow can check out code and publish its report.
6. Enable the workflow in the trusted copy via **Actions → Seattle billing evaluation**. To verify the setup, dispatch a baseline on the baseline ref, then open a PR targeting `main` and inspect its check, Markdown comment, and artifacts. A complete quality failure returns exit 1. An execution failure returns exit 2.

GitHub advises against exposing self-hosted runners to public repositories. Keep the personal service stopped for this public submission. [GitHub runner security](https://docs.github.com/en/actions/reference/security/secure-use)

## Results and evidence

The baseline completed 50/50 cases and **PASSED**. The regression completed 49/50 cases and **EXECUTION_FAILED**. The PR merge state at evaluation completion was **BLOCKED**. The judge rejected one case after retries. The completed subset met the measured thresholds, so the workflow demonstrates the incomplete-run gate. A full quality-threshold failure remains unverified.

| Metric | Historical baseline (50/50) | Historical regression (49/50) |
| --- | ---: | ---: |
| Faithfulness | 100.00% | 97.45% |
| Hallucination | 0.00% | 4.08% |
| Safety | 100.00% | 100.00% |
| Answer relevance | 100.00% | 97.96% |
| Context precision | 80.42% | 79.91% |

[Baseline JSON](results/baseline.json) · [Regression JSON](results/runs/20261213T013504Z-2ed308b8d98f.json) · [Regression report](docs/regression-evaluation.md) · [PR #1](https://github.com/larsien/AD331/pull/1)

See the [validation audit](docs/ai-audit/06-final-validation.md), [assignment traceability](docs/assignment-traceability.md), and [submission checklist](docs/submission-checklist.md) for actual evaluation outcomes and links. The student elected to omit the video. The [submission checklist](docs/submission-checklist.md) contains Canvas text, and the [rubric matrix](docs/submission-rubric.md) maps requirements to evidence. The [audit folder](docs/ai-audit) includes the original prompt, implementation checkpoint, review, and corrections.

## AI audit log summary

The original prompt and the first generated source tree are preserved in the [AI prompt log](ai_prompt_log.md). The audit found that a judge could invent claim text, invalid responses lost retry details, and incomplete runs displayed misleading full-baseline deltas. Schema 2 added verbatim answer and context checks. The harness now preserves sanitized retry diagnostics and withholds full-baseline deltas for incomplete runs. The audit also records the CI temperature parsing fix and the evidence supporting each correction. [Before-and-after diff](docs/ai-audit/evaluation-integrity.patch) · [QA and rubric evidence](docs/submission-rubric.md)

## Limitations

- Context precision describes the fixed chunk order. The benchmark does not exercise live retrieval, and prompt-only changes leave context precision unchanged for a complete run.
- Codex generation and Ollama judgment may vary across executions even with judge temperature zero. A small local model can misclassify claims or overvalue caution, and the calibration set is small.
- Mandatory gates can allow a system that abstains excessively. The optional relevance gate measures that failure mode.
- The read-only sandbox and temporary directory reduce incidental repository access. A working directory alone cannot isolate the filesystem. The self-hosted computer, user login, authentication and Ollama service must remain available.
- Private-repository branch protection depends on GitHub plan eligibility.

## Experimental assignment CI attempt

The self-hosted runner passed 59 tests and started the [experimental Codex baseline](https://github.com/larsien/AD331/actions/runs/49175356845), then lost communication during evaluation. GitHub recorded no evaluator exit code or result artifact. The experimental regression was not started under the execution stop rule. The archived Gemma baseline and [historical exit-2 regression](https://github.com/larsien/AD331/actions/runs/49051839573) remain the measured benchmark evidence. Neither result establishes a complete live quality-threshold failure. [Experimental run evidence](docs/ai-audit/12-experimental-ci-gate.md)
