"""Run against an already started gateway over TCP."""
import argparse
import json
from time import monotonic

import httpx

PROMPT = "Explain streaming in one sentence."


def compare(base_url, expected_mode):
    with httpx.Client(base_url=base_url, timeout=65, trust_env=False) as client:
        health = client.get("/health")
        health.raise_for_status()
        assert health.json() == {"status": "ok", "mode": expected_mode}
        print(json.dumps({"health": health.json(), "transport": "TCP", "prompt": PROMPT}))
        catalog = client.get("/api/models").json()
        assert {model["provider"] for model in catalog["models"]} == {"OpenAI", "Anthropic"}
        for item in catalog["models"]:
            started = monotonic()
            arrivals = []
            final = None
            with client.stream("POST", "/api/stream", json={
                "model": item["id"], "prompt": PROMPT, "temperature": 0.7,
            }) as response:
                response.raise_for_status()
                assert response.headers["content-type"].startswith("text/event-stream")
                event = ""
                for line in response.iter_lines():
                    if line.startswith("event: "):
                        event = line[7:]
                    if not line.startswith("data: "):
                        continue
                    data = json.loads(line[6:])
                    arrival = round((monotonic() - started) * 1000, 1)
                    if event == "error":
                        raise SystemExit(json.dumps(data))
                    assert data["mode"] == expected_mode
                    if event == "delta":
                        arrivals.append({"ms": arrival, "completion_tokens": data["telemetry"]["completion_tokens"]})
                    elif event == "final":
                        final = data["telemetry"]
                        final_at = arrival
            assert final is not None and arrivals
            assert final["usage_status"] == ("provider" if expected_mode == "LIVE" else "fixture")
            if expected_mode == "MOCK":
                assert len(arrivals) > 1 and arrivals[0]["ms"] + 100 < arrivals[-1]["ms"] < final_at
            print(json.dumps({"provider": item["provider"], "model": item["id"], "mode": expected_mode,
                              "text_delta_arrivals": arrivals, "final_arrival_ms": final_at, "final": final}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:18531")
    parser.add_argument("--mode", choices=["MOCK", "LIVE"], default="MOCK")
    args = parser.parse_args()
    compare(args.url, args.mode)
