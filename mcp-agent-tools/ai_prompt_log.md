# AI implementation and audit log

## Generated prototype

The initial implementation comprised a FastMCP stdio server and the SQL, weather, and arithmetic tool functions, a synthetic SQLite database, a schema-driven MCP client, an OpenAI-compatible agent loop, a Streamlit console, and a single-container deployment. The first tool-focused review ran targeted tests against the actual generated SQL and math implementations before editing either one.

## Findings and remediation

| Finding reproduced in the prototype | Remediation and regression proof |
| --- | --- |
| SQL set `truncated` whenever `fetchmany(MAX_ROWS)` returned exactly 50 rows. The tool therefore reported data loss for a complete 50-row answer. | Read one extra row as a sentinel and return at most 50. The same regression checks 49, 50, and 51 rows. |
| A valid arithmetic AST for `(-1) ** 0.5` produced a complex intermediate. The prototype passed it to `math.isfinite`, raising a TypeError out of the evaluator instead of returning its structured rejection. | Check the type of every intermediate before magnitude and finite checks. The regression exercises the actual expression and requires a structured rejection. |

The [pre-fix pytest output](docs/evidence/audit-before.txt) shows both failures. The [actual code diffs](docs/evidence/audit-fixes.diff) show the edits from those saved source files. The [final test output](docs/evidence/pytest.txt) confirms the remediations.

The first stdio startup also failed because the client passed the `subprocess.DEVNULL` sentinel to Python's `open` as a file descriptor. The client now opens `os.devnull` for its stderr sink. The real subprocess tests and live traces exercise startup and teardown.

## Actual follow-up prompts

The only user follow-up during implementation was:

> keep going

The live demo submitted this actual operator prompt to Ollama:

> Check if our inventory in Seattle has enough stock of SKU-90210 to fulfill order #4492, verify if rainfall there may delay ground dispatch today, and calculate the total shipping insurance cost at 3.5% of the order value.

The initial live answer did not cite the order quantity because the model's SQL omitted it. The agent system prompt was updated to include the following actual instruction used in the rerun:

> For fulfillment, query the database for both the order quantity and available stock. Compare and cite both quantities in your final answer.

The qwen2.5:7b test produced native calls, but some runs omitted required facts or attempted arithmetic before SQL returned. One such [live trace](docs/evidence/live-grounding-rejected.json) recorded an incorrect example calculation and failed the live verification. qwen3:8b returned grounded inventory and weather but skipped the required calculator dispatch in the observed attempts. The verified submission model is gemma4:e4b, which completed all three calls with grounded results.

## Actual initial implementation prompt

```text
Mission: AD331 Autonomous Tool Calling & MCP Server Integration

You are a Principal AI Agent Architect and Security Engineer.

Implement a complete, submission-ready MCP-based autonomous tool-calling application for the AD331 assignment.

The deadline is imminent. Prioritize working functionality, security enforcement, real execution evidence, and assignment rubric compliance over unnecessary architectural complexity.

1. Repository and isolation

Repository: larsien/AD331

Target branch: larsien/mcp-agent-tools

Project directory: mcp-agent-tools/

Inspect the existing repository and Git status before making changes.

* Preserve all unrelated assignments and existing work.
* Do not modify main.
* Do not overwrite unrelated uncommitted changes.
* Keep all assignment-specific files inside the project directory.
* Use Python 3.11+ and uv.

2. Required project structure

Implement:

mcp-agent-tools/
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
├── README.md
├── ai_prompt_log.md
├── Dockerfile
├── docker-compose.yml
├── data/
│   └── enterprise_ops.db
├── scripts/
│   └── seed_database.py
├── src/
│   ├── __init__.py
│   ├── server/
│   │   ├── __init__.py
│   │   ├── mcp_server.py
│   │   └── tools/
│   │       ├── __init__.py
│   │       ├── sql_tool.py
│   │       ├── weather_tool.py
│   │       └── math_tool.py
│   ├── client/
│   │   ├── __init__.py
│   │   ├── mcp_client.py
│   │   └── agent_loop.py
│   └── app.py
├── tests/
│   ├── __init__.py
│   ├── test_server_tools.py
│   ├── test_mcp_client.py
│   └── test_security.py
└── docs/
    ├── evidence/
    └── submission.md

3. MCP Server

Use the official MCP Python SDK and FastMCP.

Implement exactly three registered tools:

* query_database(sql_query: str)
* get_current_weather(city: str)
* calculate_expression(expression: str)

Use standard stdio transport.

Ensure logging goes to stderr and never corrupts the MCP stdout protocol stream.

Provide descriptive tool documentation, typed parameters, valid JSON schemas, structured results, and sanitized errors.

SQL Tool

Create a realistic enterprise logistics SQLite database with customers, orders, products, and inventory.

Seed at least 20 records. Ensure the following scenario is supported:

* Seattle inventory
* SKU-90210
* Order #4492
* Known order quantity and order value
* Shipping insurance rate of 3.5%

Implement layered SQL security:

* SQLite URI mode=ro with uri=True.
* PRAGMA query_only=ON.
* SQLGlot AST validation using the SQLite dialect.
* Permit only a single authorized SELECT statement.
* Reject stacked statements, DDL, DML, PRAGMA, ATTACH, DETACH, transaction control, and unauthorized functions.
* Reject unauthorized tables and internal SQLite metadata access.
* Use SQLite set_authorizer as an independent enforcement layer.
* Enforce query length, row count, execution deadline, and result size limits.
* Use SQLite progress handlers or equivalent mechanisms to interrupt expensive queries.
* Never expose internal database paths or stack traces.

Do not rely solely on keyword matching or regular expressions.

Weather Tool

Use real Open-Meteo APIs:

* Geocoding API.
* Forecast API with current weather variables.

Return:

* Resolved city and country.
* Temperature.
* Precipitation.
* Weather condition.
* Wind speed.
* Observation timestamp.
* Source attribution.

Implement:

* Async httpx client.
* Fixed, trusted API endpoints.
* Parameter normalization.
* Input length limits.
* HTTP timeouts.
* Bounded retries for transient failures and HTTP 429.
* Sanitized structured output.
* Graceful handling of unavailable cities and network failures.

Never fabricate live weather.

Math Tool

Implement a deterministic AST-based arithmetic evaluator.

Support numeric constants, parentheses, unary operators, addition, subtraction, multiplication, division, modulo, exponentiation, and optionally explicitly whitelisted math functions.

Never use eval(), exec(), compile(), dynamic imports, or unrestricted attribute access.

Enforce:

* Expression length limits.
* AST node count and nesting depth limits.
* Exponent and numeric magnitude limits.
* Finite numeric results.
* Division-by-zero handling.
* Rejection of arbitrary function calls, attributes, comprehensions, strings, subscripts, and code execution attempts.

Verify that:

2 + 3 * (4 - 1) ** 2

returns 29.

4. MCP Client

Use the official SDK:

* StdioServerParameters.
* stdio_client.
* ClientSession.
* session.initialize().
* session.list_tools().
* session.call_tool().

Discover tools dynamically at runtime.

Do not hardcode LLM tool schemas.

Translate MCP inputSchema into OpenAI-compatible function definitions:

{
  "type": "function",
  "function": {
    "name": "...",
    "description": "...",
    "parameters": {}
  }
}

Preserve tool names, descriptions, parameter constraints, and required fields.

Handle subprocess lifecycle, timeouts, malformed results, and graceful shutdown.

5. Agent orchestration

Use an OpenAI-compatible LLM interface with configurable:

* LLM_BASE_URL
* LLM_API_KEY
* LLM_MODEL

Prefer an available local Ollama model with verified native tool-calling support.

Start with qwen2.5:7b if installed, but inspect available models and verify actual compatibility before selecting the final model.

Support a cloud OpenAI-compatible provider through configuration.

Implement an autonomous multi-turn function-calling loop:

1. Discover MCP tools.
2. Send user messages and discovered tool schemas to the LLM.
3. Receive actual model-generated tool_calls.
4. Validate the tool name and arguments.
5. Dispatch through MCP ClientSession.call_tool().
6. Append assistant tool-call messages and matching role=“tool” messages.
7. Repeat until a final assistant answer is produced.

Requirements:

* Hard max_turns=5.
* Bounded tool calls per turn and per request.
* Per-call and overall execution timeouts.
* Exact tool_call_id reconciliation.
* Unknown tool rejection.
* Malformed JSON argument handling.
* Duplicate-call detection.
* Bounded context and tool result sizes.
* Sanitized tool errors returned to the model.
* No execution of instructions embedded in tool results.
* No fake tool calls, scripted live answers, or keyword-based orchestration.

A deterministic fake LLM may be used only for clearly labeled automated tests.

6. Streamlit UI

Implement a functional operator console with:

Chat

* User prompt input.
* Conversation history.
* Final grounded assistant response.
* Preloaded example logistics prompt.

MCP Inspector

* Dynamically discovered tools.
* Actual MCP JSON schemas.
* Connection status.
* Selected model and provider.

Tool Timeline

Show actual events as execution progresses:

* Iteration number.
* Tool name.
* Model-generated arguments.
* MCP dispatch status.
* Raw sanitized tool result.
* Execution latency.
* Success or rejection state.

Security Workbench

Provide dedicated buttons that directly invoke the real MCP tools with:

SQL probe:

SELECT * FROM orders; DROP TABLE inventory;--

Math probe:

__import__('os').listdir('.')

Display actual security-layer rejection.

The workbench must exercise the real MCP dispatch path rather than simulate rejection in the UI.

Confirm that the server remains operational after each rejected request.

Clearly distinguish direct security probes from LLM-driven execution.

7. AI generation and security audit

Create ai_prompt_log.md containing:

* The actual initial implementation prompt.
* A description of the generated initial prototype.
* At least two genuine vulnerabilities, defects, or architectural weaknesses identified during review.
* Actual before-and-after code excerpts or Git diffs.
* Explanation of why each remediation is necessary.
* Tests proving the remediation.
* Actual AI follow-up prompts used during implementation.

Do not fabricate vulnerabilities, previous code versions, audit findings, prompts, or human review activities.

If the initial prototype is already secure, document genuine limitations found during implementation and their actual remediation.

8. Automated QA

Implement all seven mandatory assignment test categories:

1. SQL read accuracy.
2. Mocked Open-Meteo integration.
3. Math operator precedence and precision.
4. Real stdio MCP discovery with exactly three tools and valid schemas.
5. Sequential SQL-to-math agent loop terminating with a final assistant message within three turns.
6. SQL DDL/DML and stacked-query rejection.
7. Math arbitrary-code-execution rejection.

Add additional tests for:

* SQL comments and obfuscation.
* ATTACH and PRAGMA.
* Unauthorized table access.
* Dangerous SQLite functions.
* Expensive SQL query interruption.
* Math resource exhaustion.
* Unknown tools.
* Invalid JSON arguments.
* Tool-call ID reconciliation.
* Duplicate calls.
* Max-turn termination.
* Weather timeout and rate-limit handling.
* MCP server availability after security rejection.

The protocol integration tests must use an actual FastMCP subprocess over stdio.

Run:

uv run pytest -v

All mandatory tests must pass.

9. Docker deployment

Create Dockerfile and docker-compose.yml.

Use a single application container with Streamlit supervising the MCP stdio child process.

Requirements:

* Non-root runtime user.
* Read-only database access.
* No Docker socket mounting.
* No privileged container.
* No committed secrets.
* Health check.
* Configurable application port.
* Use port 8515 by default to avoid conflicts with other assignments.
* Support host Ollama access through host.docker.internal.
* Document native and Docker-specific LLM base URLs.

Verify:

docker compose up --build -d
docker compose ps

Verify the actual Streamlit health endpoint and application functionality.

Do not stop unrelated Docker services.

10. Mandatory live end-to-end demonstration

Execute the following prompt using a real LLM and real MCP server:

“Check if our inventory in Seattle has enough stock of SKU-90210 to fulfill order #4492, verify if rainfall there may delay ground dispatch today, and calculate the total shipping insurance cost at 3.5% of the order value.”

Verify:

* The model autonomously invokes all three tools.
* SQL returns actual seeded database records.
* Weather comes from the real Open-Meteo API.
* Math calculates the correct insurance amount from the SQL result.
* Tool-call IDs are correctly reconciled.
* The final answer accurately reflects all tool results.
* The answer distinguishes weather observations from uncertain dispatch-delay predictions.
* The loop terminates within the configured boundary.

Save actual execution evidence under docs/evidence/.

Include sanitized tool traces, test output, Docker health output, and UI screenshots when browser tooling is available.

Never label mocked execution as live.

11. README and submission

README.md must include:

* Architecture overview.
* Mermaid sequence diagram showing LLM and MCP tool interactions.
* Installation and prerequisites.
* Native execution commands.
* Standalone MCP server command.
* Docker execution commands.
* pytest execution command.
* Tool specifications.
* SQL and math security boundaries.
* Adversarial test vectors and actual results.
* LLM configuration.
* AI audit summary.
* Known limitations.

Create docs/submission.md using the assignment submission template.

Use the actual repository and branch URL, actual model, stdio transport, and verified Docker demo status.

The student plans to submit without a video. Mark the video as not provided. Do not invent a YouTube link or claim video compliance.

12. Final execution and Git

Complete the implementation, run tests, audit security, and verify the live workflow.

Fix discovered defects before finalizing.

Commit and push only assignment-related changes to the target branch.

Verify that local HEAD matches the remote branch.

Return a concise final report containing:

* READY, PARTIALLY READY, or NOT READY.
* Implemented features.
* Mandatory rubric coverage.
* Actual test counts.
* Actual live three-tool execution results.
* Security rejection results.
* Docker deployment status.
* Foundation model used.
* Repository and branch URL.
* Pushed commit SHA.
* Evidence file paths.
* Remaining blockers and unverified requirements.

Do not claim success without execution evidence.

Start immediately and work autonomously.
```
