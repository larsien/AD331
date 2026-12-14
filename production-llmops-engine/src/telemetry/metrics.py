class Metrics:
    def __init__(self, redis, namespace):
        self.redis = redis
        self.key = f"{namespace}:metrics"

    async def record(self, response, *, failed=False, llm_invoked=False):
        status = response.get("cache_status")
        counts = {"total_queries": 1, "failed_requests": int(failed), "llm_invocations": int(llm_invoked)}
        if status:
            counter = {"hit": "cache_hits", "miss": "cache_misses", "bypass": "cache_bypasses"}[status]
            counts[counter] = 1
        measures = {
            "input_tokens": response.get("input_tokens"),
            "output_tokens": response.get("output_tokens"),
            "tokens_saved": response.get("tokens_saved"),
            "generation_cost_usd": response.get("cost_usd"),
            "estimated_cost_saved_usd": response.get("estimated_cost_saved_usd"),
            "estimated_latency_saved_ms": response.get("estimated_latency_saved_ms"),
            "cache_lookup_latency_ms": response.get("cache_lookup_latency_ms"),
            "request_latency_ms": response.get("latency_ms"),
        }
        async with self.redis.pipeline(transaction=True) as pipeline:
            for key, value in counts.items():
                pipeline.hincrby(self.key, key, value)
            for key, value in measures.items():
                if value is not None:
                    pipeline.hincrbyfloat(self.key, key + "_sum", value)
                    pipeline.hincrby(self.key, key + "_samples", 1)
            await pipeline.execute()

    async def read(self):
        raw = await self.redis.hgetall(self.key)
        values = {key.decode(): float(value) for key, value in raw.items()}
        for key in ("total_queries", "failed_requests", "llm_invocations", "cache_hits", "cache_misses",
                    "cache_bypasses"):
            values[key] = int(values.get(key, 0))
        attempts = values["cache_hits"] + values["cache_misses"]
        values["cache_hit_rate"] = values["cache_hits"] / attempts if attempts else None
        for key in ("cache_lookup_latency_ms", "request_latency_ms"):
            samples = values.get(key + "_samples", 0)
            values[key + "_mean"] = values[key + "_sum"] / samples if samples else None
        return values
