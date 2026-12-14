# AD331 Hands-On Assignment Submission

| Submission field | Value |
| --- | --- |
| Student name | [Enter your name in Canvas] |
| GitHub repository | [larsien/AD331](https://github.com/larsien/AD331) |
| Submission branch | [larsien/mcp-agent-tools](https://github.com/larsien/AD331/tree/larsien/mcp-agent-tools) |
| Project directory | [mcp-agent-tools](https://github.com/larsien/AD331/tree/larsien/mcp-agent-tools/mcp-agent-tools) |
| MCP transport and SDK | stdio, official MCP Python SDK with FastMCP and ClientSession |
| Demo deployment | Local Docker Compose, Streamlit on port 8515. No public deployment URL. |
| YouTube video | Not provided |

## Automated validation

The test suite passed 70 tests, including all seven mandatory categories. It uses a real FastMCP subprocess for protocol discovery, the SQL-to-math agent loop, and security probes. The model in automated loop tests is a deterministic test double. The weather unit tests use HTTP fixtures. See the [full test output](evidence/pytest.txt) and the [initial prompt and remediation audit](../ai_prompt_log.md).

## Adversarial verification

The Docker console's Security Workbench sent the SQL and arithmetic probes over actual MCP stdio. Both were rejected. The arithmetic health check returned 29 over the same session after each rejection. See the [Security Workbench](evidence/ui-security.png) and [MCP tool discovery](evidence/ui-inspector.png).

## Foundation model and live demonstration

The verified foundation model is Google's Gemma 4 `gemma4:e4b`, served by local Ollama. The live example completed in three model turns with three successful native tool calls. The SQL result showed 45 units available against 24 requested and a $6,000.00 order value. Open-Meteo reported 0.0 mm of precipitation for the 15-minute interval ending 2026-12-14 06:45 UTC. Current conditions alone cannot determine whether dispatch will be delayed. The calculator returned $210.00 at 3.5%. The [live stdio trace](evidence/live-native.json) contains the results and matched tool-call IDs. The final native console reproduced the same outcome. [Chat](evidence/ui-live-chat.png) · [Tool timeline](evidence/ui-live-timeline.png).

## Deployment verification

Docker Compose built and started the assignment service on port 8515. The service reported healthy, the Streamlit health endpoint returned `ok`, and the container reached Ollama via `host.docker.internal`. Browser QA verified discovery and both probes on that build. Docker Desktop then reported an out-of-space error and lost its engine socket. The final image rebuild and Docker-hosted LLM chat remain unverified. The [Docker evidence](evidence/docker-health.txt) records the successful checks and the later failure.
