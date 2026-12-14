# Six-minute demo

| Time | Presenter actions |
| --- | --- |
| 0:00–0:45 | Open the cockpit and show API, Redis, Phoenix and provider status. Show the Mermaid architecture and Compose services. Run `docker compose ps` and `docker compose exec -T api id`. Point out the loopback bindings, internal Redis network and pinned offline model snapshot. |
| 0:45–1:35 | Open the AI audit and initial failing tests. Explain raw exception export and the miss-counter typo. Show the remediated code and the passing regressions. |
| 1:35–2:45 | In a fresh cache namespace, click **Staging access**, **Staging access** again, then **Paraphrase**. Show miss, exact hit, paraphrase hit and observed cosine score. Click **Unrelated policy** to show a below-threshold miss. |
| 2:45–3:35 | Click **Force refresh** and show the bypass reason and generation/store spans. Click **Current time** and show tool execution with a cache bypass and no store. |
| 3:35–4:45 | Inspect the actual waterfall of the paraphrase hit, then follow its Phoenix link. Compare the active hierarchy with a generation trace. Explain hashed session correlation and sanitized error events. |
| 4:45–5:30 | Show provider mode and the live local provider evidence. Explain provider-reported input/output usage and why unconfigured prices display as unknown. Show zero incremental provider generation cost on a hit and the estimated token savings. |
| 5:30–6:00 | Point to the complete pytest, smoke and benchmark evidence. Compare HTTP p95 with the 25 ms target and Redis p95 with the 20 ms target. State the deployment and video submission status. |

For a fresh demonstration namespace, run `CACHE_NAMESPACE=demo-recording-1 docker compose up -d --wait api` before recording. The namespace is preserved in Redis and needs a different suffix for another cold demo. Restore the default with `docker compose up -d --wait api`.
