from src.telemetry.metrics import Metrics


async def test_miss_counts_toward_lookup_denominator():
    class RedisPipeline:
        def __init__(self):
            self.values = {}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        def pipeline(self, *, transaction):
            assert transaction
            return self

        def hincrby(self, _, key, number):
            key = key.encode()
            self.values[key] = self.values.get(key, 0) + number

        async def execute(self):
            pass

        async def hgetall(self, _):
            return self.values

    metrics = Metrics(RedisPipeline(), "test")
    await metrics.record({"cache_status": "miss"})
    await metrics.record({"cache_status": "hit"})
    await metrics.record({"cache_status": "bypass"})
    result = await metrics.read()
    assert result["cache_misses"] == 1
    assert result["cache_hit_rate"] == 0.5
