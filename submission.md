# AD331 — State-Graph ReAct Agent: submission

## Canvas text (paste-ready)

* **Student Name:** [Your Name]
* **GitHub Repository URL:** https://github.com/larsien/AD331
* **Commit:** see “Repository” below (initial generation `92e4b42`, audit fixes `6b62a92`)
* **Live Deployment URL:** N/A — Local Docker Compose Demo: `docker compose up --build` → http://localhost:8502 (host port configurable via `AGENT_UI_PORT`)
* **YouTube Video Link:** Not recorded/uploaded. A six-minute walkthrough script is included below; no recording is claimed.
* **Stack:** Python 3.11, uv, LangGraph (StateGraph, conditional edges, `interrupt()`/`Command(resume=…)`), SQLite checkpointing, Streamlit, pytest, Docker Compose.
* **Run locally:** `uv sync --locked && uv run streamlit run streamlit_app.py`
* **Tests:** `uv run pytest tests/test_graph_flow.py tests/test_cycle_breaker.py tests/test_hitl_approval.py tests/test_streamlit_memory.py -v` → 23 passed (21 state-graph + 2 Streamlit AppTest); full suite `uv run pytest -v` → 82 passed (59 pre-existing + 23 agent). Mapping + actual output: `results/required-seven-tests.txt`, `results/agent-full-suite.txt`.
* **Exact assignment scenario verified:** “Check the current error rate on the auth-service. If it's over 5%, scale its replicas to 10 and transfer $1,500 to Vendor V-8812.” — metrics observed autonomously (6.4% > 5%), scale and wire each paused for separate fingerprint-bound approval, final replicas 10, exactly $1,500 deducted (balance $8,500), nothing sensitive executed before approval. Evidence: `results/agent-scenario-verify.txt`, `test_exact_assignment_scenario_conditional`.
* **Real-LLM verification:** NOT performed — no credentials available in the execution environment (`OPENAI_API_KEY`/`AGENT_LLM_API_KEY` unset, no `.env`); documented without fabrication. Real-LLM path remains env-configured (`AGENT_LLM_PROVIDER=openai-compatible`) but unverified live.

## What was built

Explicit typed `AgentState` and deterministic graph (`agent_node → circuit_breaker_node → human_approval_gate → tool_executor_node`, plus `abort_recovery_node`, `error_node`, `END`). Four simulated tools (`query_service_metrics`, `check_billing_balance` safe/read-only; `scale_kubernetes_cluster`, `execute_wire_transfer` sensitive). Deterministic mock planner by default; real LLM via `AGENT_LLM_PROVIDER=openai-compatible` + env keys. SHA-256 fingerprinting over canonical, normalized JSON; hard 6-iteration bound per request; fingerprint-bound HITL approval per sensitive call; rejection terminates the operation; thread-isolated SQLite checkpointing (`MemorySaver` fallback documented).

## Rubric self-assessment (grader determines actual credit)

| Category | Status | Evidence |
|---|---|---|
| State graph & nodes/edges | PASS | `src/agent/graph.py`; Mermaid in README |
| Tools & simulated infra | PASS | `src/agent/tools.py`; no real mutations |
| Memory & checkpointing | PASS | `src/agent/service.py`; multi-turn + cross-service checkpoint test |
| Loop protection & hashing | PASS | iteration-bound + normalized-duplicate tests |
| HITL interrupt/resume/reject | PASS | interruption, exact-resumption, rejection, stale/duplicate tests |
| Streamlit UI | PASS | `streamlit_app.py` (chat, thread id, node/history, iteration, state JSON, approval card, fail toggle) |
| Seven required automated tests | PASS | `tests/test_graph_flow.py` (Tests 1–2), `tests/test_cycle_breaker.py` (Tests 3–4), `tests/test_hitl_approval.py` (Tests 5–7); assertion mapping in `results/required-seven-tests.txt`; deterministic, no network |
| AI audit log | PASS | `ai_prompt_log.md` §AD331 State-Graph (+ final audit §); patch `docs/state-graph-audit.patch` |
| Docker packaging | PASS | Canonical `docker compose build` succeeds; container health 200 + in-container scenario demo complete (`results/docker-verify.txt`, final addendum). Earlier sandbox registry outage documented in same file |
| Real-LLM live path | PARTIAL | Implemented via env; NOT live-verified — no credentials in execution environment (documented, not fabricated) |

## Repository

- URL: https://github.com/larsien/AD331 (branch `larsien/state-graph`)
- Initial agent generation: `92e4b42`; audit fixes: `6b62a92`; UI/Docker/docs: `b46cf7d`; final audit commit: latest on branch (see `git log -1`)

## Six-minute video walkthrough script (not recorded)

1. **(0:00–0:45) Problem:** unrestricted ReAct loops can iterate forever, repeat side effects, and self-approve sensitive actions. Graph-controlled execution moves bounds/approvals/idempotency into deterministic nodes + checkpointed state; the LLM only proposes.
2. **(0:45–1:45) Graph & state:** walk the Mermaid diagram — agent, circuit breaker, HITL gate, executor, abort/error. Show `AgentState` fields and the fingerprint definition.
3. **(1:45–2:45) Safe traversal:** run “Show me the metrics for auth-service” in the UI — no interruption; point out iteration counter, active node, execution history, checkpoint JSON.
4. **(2:45–4:00) HITL scenario:** run “Scale auth-service to 3 replicas and wire $1500 to vendor”. Metrics/balance auto-run; scaling pauses — inspect the approval card (tool/args/risk/fingerprint). Approve. Wire pauses again — approve. Show replicas 3, simulated balance $8,500.
5. **(4:00–5:00) Failure paths:** reject a sensitive call on a fresh thread (operation terminates, no execution, no second prompt); enable the failing-tool toggle (circuit breaker trips to abort recovery); show the 6-iteration stop via tests.
6. **(5:00–6:00) Evidence:** `uv run pytest tests/test_graph_flow.py tests/test_cycle_breaker.py tests/test_hitl_approval.py -v`, Docker Compose health check, audit log defects D1–D10 with diffs. Close with limitations: mock default, simulated tools only.

## Remaining limitations / unverified behavior

- Real-LLM (`openai-compatible`) planner implemented but not exercised against a live endpoint in this submission; all verified runs use the deterministic mock.
- `MemorySaver` fallback (only if SQLite unavailable) loses checkpoints on process restart; default path is SQLite.
- Simulated infra is in-process/shared across threads by design (like real infra); conversation/checkpoint state is per-thread isolated.
- No video was recorded or uploaded; script above is provided instead.
