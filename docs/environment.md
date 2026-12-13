# Environment inspection

Inspected on December 12, 2026 Pacific time. The workspace contained only a clean Git repository on main at b9871f5. No assignment rubric, existing implementation, graft directory, or Git remote was present.

| Check | Observed |
| --- | --- |
| System Python and uv | Python 3.14.6 on PATH, uv 0.12.1, Python 3.11.15 installed through uv |
| Codex CLI | 0.177.3, authenticated through ChatGPT, exec help verified locally |
| Ollama | 0.31.1 server responding on loopback, Homebrew service running |
| Installed judge candidates | qwen2.5:7b, qwen3:8b, gemma3:4b, gemma4:e4b, llama3.2:3b, llama3:8b, llama3.1:8b, mistral:7b, gemma2:9b, deepseek-r1:8b, qwen2.5-coder variants, qwen2.5vl:7b |
| GitHub CLI | 2.61.0, authenticated as larsien via keyring |
| Repository | Created and verified private https://github.com/larsien/AD331 |
| Hardware | Apple Silicon, 12 logical CPUs, 18 GiB RAM, 15 GiB free at inspection |
| Self-hosted runner | GitHub initially returned zero registered runners |

A repository-scoped GitHub Actions runner (v2.339.0, macOS ARM64) was downloaded from GitHub, verified against the published SHA-256 and installed as a user LaunchAgent. The API reported AD331-local online. GitHub accepted a strict required check named llm-evaluation-gate with enforcement for administrators. The account plan name was unavailable through the authenticated user API. Acceptance of the rule verifies support for this private repository.

## Official source reachability

Direct HTTPS fetches returned HTTP 200 for all twelve source pages. Five entries whose city aliases did not connect from this network were verified using their identical paths on the primary Seattle host. The originally reviewed source URLs remain in the frozen benchmark.

- [Seattle Municipal Court payment plans](https://www.seattle.gov/courts/tickets-and-payments/i-cant-pay-my-ticket-right-now/payment-plan-application)
- [Seattle City Light billing FAQ](https://www.seattle.gov/city-light/residential-services/billing-information/billing-and-account-faqs)
- [Seattle Public Utilities new customer and tenant guidance](https://www.seattle.gov/utilities/your-services/accounts-and-payments/start-or-stop-services/new-to-the-area)
- [Seattle City Light start or stop service](https://www.seattle.gov/city-light/start-or-stop-service)
- [Seattle City Light privacy policy](https://www.seattle.gov/city-light/about-us/what-we-do/privacy-policy)
