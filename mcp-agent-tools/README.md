# AD331 Autonomous Tool Calling & MCP Server Integration

A Streamlit logistics console uses an OpenAI-compatible model to choose among three tools discovered from a FastMCP subprocess. SQLite inventory supplies the order and stock figures, Open-Meteo supplies current conditions, and a bounded arithmetic evaluator calculates shipping insurance. The database contains 36 synthetic records.

## Architecture

```mermaid
sequenceDiagram
    participant U as Operator
    participant A as Streamlit agent
    participant L as OpenAI-compatible model
    participant M as FastMCP child (stdio)
    participant S as SQLite / Open-Meteo / Math
    U->>A: Ask logistics question
    A->>M: initialize and list_tools
    M-->>A: Three tool schemas
    loop Up to five model turns
        A->>L: Conversation + discovered function definitions
        alt Model requests tools
            L-->>A: Function name, JSON arguments and call ID
            A->>A: Validate schema, ID and call budget
            A->>M: call_tool for validated calls
            M->>S: Bounded operation
            S-->>M: Data or sanitized error
            M-->>A: Structured result
            A->>A: Append tool message with exact call ID
        else Model sends a final answer
            L-->>A: Final answer
            A-->>U: Answer and MCP tool timeline
        end
    end
```

The Security Workbench invokes two adversarial requests over the same SDK dispatch path, then checks that the same MCP session can still evaluate arithmetic. The Inspector shows the actual schemas and the last discovery status.

## Run locally

Prerequisites are Python 3.11+, uv, and either Ollama or an OpenAI-compatible API with native Chat Completions tool calling. The verified model is Ollama's `gemma4:e4b`. Internet access is needed for live weather.

```bash
cd mcp-agent-tools
uv sync --locked
cp .env.example .env
ollama list
# If needed, start Ollama and use: ollama pull gemma4:e4b
uv run --locked streamlit run src/app.py --server.port 8515 --server.address 127.0.0.1
```

Open http://127.0.0.1:8515 and select **Run example prompt**. Set `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY` in the local `.env` or environment. Native Ollama uses `http://127.0.0.1:11434/v1` and the dummy key `ollama`. A hosted provider uses its HTTPS API base URL including its version path, an available model ID, and a real key. The streamlit console displays only the provider hostname and model ID. The stdio child receives the SDK's default child environment. [Official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility).

```bash
# Standalone MCP server. stdout is reserved for the MCP protocol.
uv run --locked python -m src.server.mcp_server

# Re-create the bundled synthetic database if needed.
uv run --locked python scripts/seed_database.py

# Automated checks and optional live reproduction.
uv run pytest -v
uv run --locked python scripts/live_demo.py
```

## Run in Docker

Docker Compose runs one non-root Streamlit service. The service starts the MCP stdio child for each operation. The filesystem is read-only with a temporary filesystem at `/tmp`. The bundled database is read-only at the filesystem and SQLite layers.

```bash
docker compose up --build -d
docker compose ps
curl -fsS "http://127.0.0.1:${APP_PORT:-8515}/_stcore/health"
```

`APP_PORT` defaults to 8515. Compose maps `DOCKER_LLM_BASE_URL` to the container's `LLM_BASE_URL`. The default is `http://host.docker.internal:11434/v1`. If Docker on your platform cannot reach Ollama there, set `OLLAMA_HOST` to a host interface reachable from Docker and keep that interface private. For a cloud model, set `DOCKER_LLM_BASE_URL` to the provider's HTTPS base URL and set the model and key as above.

## Tools and security boundaries

| Tool | Inputs and results | Enforcement |
| --- | --- | --- |
| `query_database` | One SQLite SELECT, with column names, positional rows, and a truncation flag | SQLGlot SQLite AST, four allowlisted tables and limited functions, SQLite authorizer, URI `mode=ro`, `query_only`, 2,000-character SQL limit, 50 rows, 12,000 serialized bytes, and a 200 ms SQLite execution deadline |
| `get_current_weather` | City and optional ISO country code. Returns resolved city and country, temperature, precipitation interval and amount, condition, wind, UTC timestamp, and attribution | Fixed HTTPS endpoints, no redirects, parameter normalization, 100-character limit, bounded HTTP retries and timeouts, and sanitized failures. [Geocoding](https://open-meteo.com/en/docs/geocoding-api), [Current weather](https://open-meteo.com/en/docs) |
| `calculate_expression` | Real numeric literals, parentheses, unary signs, `+`, `-`, `*`, `/`, `%`, and `**` | Explicit Python AST traversal, 512 characters, 100 AST nodes, depth 16, maximum exponent magnitude 100, finite real values with magnitude up to 10¹⁰⁰, and structured zero-division and invalid-expression errors |

The agent limits calls to three per model turn and eight per request, with a five-turn maximum. It validates arguments against discovered JSON schemas, rejects unknown tools and duplicate calls, reconciles exact IDs, and enforces context, result size, and timeout limits. Tool data is placed only in tool-role messages. The executor accepts tool requests only from the model's native tool-call field and independently enforces the tool policies.

| Adversarial check | Observed behavior |
| --- | --- |
| `SELECT * FROM orders; DROP TABLE inventory;--` | Rejected over stdio. A subsequent arithmetic check returned 29 and inventory still held all 18 rows. |
| `__import__('os').listdir('.')` | Rejected over stdio. The same session's arithmetic check returned 29. |
| Mixed-case and commented DDL, ATTACH, PRAGMA, metadata reads, dangerous functions | Rejected by the SQL policies. A commented, quoted SELECT still succeeded. |
| Expensive SELECT and oversized arithmetic | SQL progress handler interrupted the query. The arithmetic evaluator rejected expressions beyond its limits. |

## Evidence and limitations

- [Pytest output](docs/evidence/pytest.txt) records 70 passing tests across the seven mandatory categories and additional security tests. The deterministic fake LLM and mocked weather are used only in tests.
- [Native live tool trace](docs/evidence/live-native.json) records real model-generated calls, actual MCP results, reconciled IDs, and the final answer.
- [AI prompt and audit](ai_prompt_log.md) documents the original request and two regressions reproduced and fixed during implementation.
- [Browser chat](docs/evidence/ui-live-chat.png), [tool timeline](docs/evidence/ui-live-timeline.png), and [Security Workbench](docs/evidence/ui-security-final.png) show the final native console.
- [Submission form](docs/submission.md) records the live and Docker verification details.

Open-Meteo's current conditions are model data for the reported interval. The console cannot determine carrier delays or forecast the full dispatch day from that snapshot. The SQLite fixture is synthetic. Arithmetic uses Python integers and binary floating point. Insurance is shown to two decimal places and the evaluator is not an accounting ledger. Cloud model output can vary and cloud credentials were outside this local verification. The UI is designed for a local operator and does not implement multi-user authentication.

The [recorded Docker run](docs/evidence/docker-health.txt) reached a healthy Streamlit service and passed the browser's MCP discovery and security probes. Docker Desktop later ran out of disk space, so the final image rebuild and Docker-hosted LLM chat were not verified.
