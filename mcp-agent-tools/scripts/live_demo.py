"""Record a real model/MCP run and check the assignment scenario."""

import asyncio
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.client.agent_loop import EXAMPLE_PROMPT, Settings, ask


async def main():
    settings = Settings.load()
    events, schemas = [], []
    result = await ask(EXAMPLE_PROMPT, settings=settings, on_event=events.append,
                       on_discovery=lambda tools: schemas.extend(tool.model_dump() for tool in tools))
    dispatches = [event["tool_call_id"] for event in events if event["status"] == "dispatching"]
    successes = {event["tool"]: event["result"] for event in events if event["status"] == "success"}
    completed = [event["tool_message_call_id"] for event in events
                 if event["dispatched"] and event["status"] != "dispatching"]
    report = {"kind": "live LLM and MCP stdio", "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
              "model": settings.model, "provider": settings.provider, "prompt": EXAMPLE_PROMPT,
              "tools": schemas, "events": events, "response": result,
              "dispatch_and_result_ids_match": dispatches == completed}
    print(json.dumps(report, indent=2, ensure_ascii=False))
    assert dispatches == completed and len(dispatches) == len(set(dispatches))
    assert set(successes) == {"query_database", "get_current_weather", "calculate_expression"}
    assert any({24, 45}.issubset(row) and (600000 in row or 6000 in row)
               for row in successes["query_database"]["rows"])
    turns = {event["tool"]: event["iteration"] for event in events if event["status"] == "success"}
    assert turns["calculate_expression"] > turns["query_database"]
    assert successes["get_current_weather"]["source"].startswith("Open-Meteo")
    assert abs(successes["calculate_expression"]["result"] - 210) < 1e-8
    assert result["status"] == "complete" and result["turns"] <= 5
    answer = result["answer"]
    assert "$210.00" in answer and re.search(r"\b24\b", answer) and re.search(r"\b45\b", answer)
    observed_date, observed_time = successes["get_current_weather"]["observation_time_utc"].split("T")
    assert observed_date in answer and observed_time[:5] in answer


if __name__ == "__main__":
    asyncio.run(main())
