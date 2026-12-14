import re
from datetime import datetime, timezone


def select_tool(message):
    patterns = (
        (r"(?:what is the |show |get )?(?:current )?(staging|production) (?:kubernetes )?cluster status",
         "get_cluster_status"),
        (r"(?:look up|lookup|show) incident (inc-[0-9]{1,8})", "lookup_incident"),
        (r"(?:what is the (?:current |utc )?time|get current time|show current time)", "get_current_time"),
    )
    for pattern, name in patterns:
        match = re.fullmatch(pattern, message.lower().strip().removesuffix("?"), re.ASCII)
        if match:
            return name, match.groups()
    return None


def execute_tool(name, args):
    if name == "get_current_time":
        return {"source": "server_utc_clock", "time": datetime.now(timezone.utc).isoformat()}
    if name == "get_cluster_status":
        return {"source": "mock", "environment": args[0], "status": "simulated_operational"}
    return {"source": "mock", "incident": args[0], "status": "simulated_record"}
