"""Benchmark the running stack. By default restart only the Compose API for cold startup timing."""
import argparse
import json
import os
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

from smoke_test import EXACT, PARAPHRASE, request


def summarize(values):
    return {
        "n": len(values),
        **{f"p{p}": float(np.percentile(values, p)) for p in (50, 95, 99)},
    }


def ready_latency(client):
    start = time.perf_counter()
    subprocess.run(["docker", "compose", "restart", "api"], check=True, timeout=60)
    restarted = time.perf_counter()
    while time.perf_counter() - restarted < 90:
        try:
            if client.get("/ready", timeout=2).status_code == 200:
                return {
                    "restart_to_ready_ms": (time.perf_counter() - start) * 1000,
                    "startup_after_restart_command_ms": (time.perf_counter() - restarted) * 1000,
                }
        except httpx.RequestError:
            pass
        time.sleep(0.1)
    raise RuntimeError("Compose API did not become ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=50)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--no-restart", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("docs/evidence/benchmark.json"))
    args = parser.parse_args()
    if args.iterations < 1 or args.warmup < 0:
        parser.error("iterations must be positive and warmup must be nonnegative")
    samples = {"exact": [], "paraphrase": []}
    with httpx.Client(base_url=os.getenv("API_URL", "http://localhost:8080"), timeout=30) as client:
        cold = None if args.no_restart else ready_latency(client)
        readiness = client.get("/ready").raise_for_status().json()
        before = client.get("/api/metrics").raise_for_status().json()
        seeded = request(client, EXACT, True, "week10-benchmark")
        assert seeded["llm_invoked"]
        for iteration in range(args.warmup + args.iterations):
            for name, message in (("exact", EXACT), ("paraphrase", PARAPHRASE)):
                start = time.perf_counter()
                row = request(client, message, session="week10-benchmark")
                wall_ms = (time.perf_counter() - start) * 1000
                assert row["cached"] and not row["llm_invoked"], row
                if iteration >= args.warmup:
                    samples[name].append({
                        "http_latency_ms": wall_ms,
                        **{key: row[key] for key in ("latency_ms", "embedding_latency_ms",
                                                   "redis_lookup_latency_ms", "similarity")},
                    })
        after = client.get("/api/metrics").raise_for_status().json()

    stats = {
        name: {key: summarize([row[key] for row in values]) for key in values[0]}
        for name, values in samples.items()
    }
    result = {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(), "client_platform": platform.platform(),
        "provider_mode": seeded["provider_mode"], "readiness": readiness, "cold_start": cold,
        "warmup_per_query": args.warmup, "measured_per_query": args.iterations,
        "llm_invocations_warm_hits": 0, "llm_invocations_including_seed": (
            after["llm_invocations"] - before["llm_invocations"]
        ),
        "stats": stats, "samples": samples,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "samples"}, indent=2))


if __name__ == "__main__":
    main()
