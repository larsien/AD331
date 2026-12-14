"""Exercise the actual stack. Use a fresh cache namespace for the strict sequence."""
import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx

EXACT = "How do I access the staging Kubernetes cluster?"
PARAPHRASE = "How do I gain access to the staging Kubernetes cluster?"
UNRELATED = "What is the password reset procedure?"
DYNAMIC = "What is the current time?"


def request(client, message, refresh=False, session="week10-smoke"):
    response = client.post("/api/chat", json={
        "message": message, "session_id": session, "force_refresh": refresh,
    })
    response.raise_for_status()
    return response.json()


def wait_for_project(client):
    for _ in range(40):
        response = client.get("/health")
        response.raise_for_status()
        if response.json()["observability"]:
            return
        time.sleep(0.25)
    raise RuntimeError("Phoenix project is unavailable")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-warm", action="store_true", help="Permit pre-existing cache entries")
    parser.add_argument("--output", type=Path, default=Path("docs/evidence/smoke.json"))
    args = parser.parse_args()
    api = os.getenv("API_URL", "http://localhost:8080")
    phoenix = os.getenv("PHOENIX_URL", "http://localhost:6006")
    project = os.getenv("PHOENIX_PROJECT", "production-llmops-engine")
    with httpx.Client(base_url=api, timeout=30) as client:
        wait_for_project(client)
        ready = client.get("/ready").raise_for_status().json()
        before = client.get("/api/metrics").raise_for_status().json()
        rows = {
            "initial": request(client, EXACT),
            "exact_repeat": request(client, EXACT),
            "paraphrase": request(client, PARAPHRASE),
            "unrelated": request(client, UNRELATED),
            "force_refresh": request(client, EXACT, True),
            "dynamic": request(client, DYNAMIC),
        }
        after = client.get("/api/metrics").raise_for_status().json()
    for name in ("initial", "unrelated"):
        allowed = {"hit", "miss"} if args.allow_warm else {"miss"}
        assert rows[name]["cache_status"] in allowed, f"{name} requires a fresh namespace"
    assert rows["exact_repeat"]["cached"] and rows["exact_repeat"]["similarity"] > 0.99
    assert rows["paraphrase"]["cached"] and rows["paraphrase"]["similarity"] >= 0.95
    if not args.allow_warm:
        assert rows["unrelated"]["similarity"] < 0.8
    assert all(not rows[name]["llm_invoked"] for name in ("exact_repeat", "paraphrase"))
    assert rows["force_refresh"]["cache_status"] == "bypass" and rows["force_refresh"]["llm_invoked"]
    assert rows["dynamic"]["cache_status"] == "bypass"
    assert any(s["name"] == "tool.execute" for s in rows["dynamic"]["spans"])
    assert after["total_queries"] - before["total_queries"] == len(rows)

    with httpx.Client(base_url=phoenix, timeout=10) as collector:
        project_id = collector.get("/v1/projects/" + quote(project, safe="")).raise_for_status().json()["data"]["id"]
        expected = {row["trace_id"] for row in rows.values()}
        received = {}
        for _ in range(40):
            endpoint = f"/v1/projects/{project_id}/traces"
            traces = collector.get(endpoint, params={"limit": 100}).raise_for_status().json()["data"]
            received = {row["trace_id"]: row for row in traces if row["trace_id"] in expected}
            if set(received) == expected:
                break
            time.sleep(0.25)
        assert set(received) == expected, f"Phoenix missing traces: {expected - received.keys()}"
        for row in rows.values():
            path = f"/projects/{project_id}/traces/{row['trace_id']}"
            assert row["trace_url"].endswith(path)
            collector.get(path).raise_for_status()

    evidence = {"observed_at_utc": datetime.now(timezone.utc).isoformat(), "readiness": ready,
                "phoenix_project_id": project_id, "phoenix_trace_ids": sorted(received),
                "metrics_before": before, "metrics_after": after, "requests": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, indent=2) + "\n")
    for name, row in rows.items():
        print(name, row["cache_status"], row["similarity"], f"{row['latency_ms']:.2f} ms", row["trace_id"])
    print("Verified Phoenix receipts and direct trace routes:", project_id)
    print(args.output)


if __name__ == "__main__":
    main()
