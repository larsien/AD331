import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from time import perf_counter

from redis.exceptions import ResponseError


def digest(*values):
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


@dataclass
class Lookup:
    vector: bytes
    entry: dict | None
    similarity: float | None
    distance: float | None
    embedding_ms: float
    redis_ms: float
    lookup_ms: float


class SemanticCache:
    def __init__(self, redis, embedder, settings, *, scope="public"):
        self.redis = redis
        self.embedder = embedder
        self.settings = settings
        self.scope = scope
        schema = digest(embedder.dimension, settings.hnsw_m, settings.hnsw_ef_construction)[:16]
        self.prefix = f"{settings.cache_namespace}:{schema}:entry:"
        self.index = f"{settings.cache_namespace}:{schema}:hnsw"
        self.partition = digest(
            settings.embedding_model, settings.embedding_revision, settings.llm_model,
            settings.provider_mode, settings.openai_base_url, settings.prompt_version,
            settings.knowledge_base_version, scope,
            *([settings.llm_billing_mode] if settings.llm_billing_mode == "local_ollama" else []),
        )

    async def ensure_index(self):
        try:
            await self.redis.execute_command(
                "FT.CREATE", self.index, "ON", "HASH", "PREFIX", 1, self.prefix,
                "SCHEMA", "partition", "TAG", "vector", "VECTOR", "HNSW", 10,
                "TYPE", "FLOAT32", "DIM", self.embedder.dimension, "DISTANCE_METRIC", "COSINE",
                "M", self.settings.hnsw_m, "EF_CONSTRUCTION", self.settings.hnsw_ef_construction,
            )
        except ResponseError as exc:
            if "Index already exists" not in str(exc):
                raise
        await self.ready()

    async def ready(self):
        await self.redis.execute_command("FT.INFO", self.index)

    async def lookup(self, query, critical_key, trace):
        with trace.span("cache.lookup"):
            lookup_started = perf_counter()
            vector, embedding_ms = await self.embedder.generate(query, trace)
            with trace.span("redis.vector_search") as span:
                started = perf_counter()
                # RESP2 shape is fixed by the Redis client. Search only this public partition.
                result = await self.redis.execute_command(
                    "FT.SEARCH", self.index, f"@partition:{{{self.partition}}}=>[KNN 5 @vector $q AS distance]",
                    "PARAMS", 2, "q", vector, "SORTBY", "distance", "RETURN", 2,
                    "distance", "payload", "DIALECT", 2,
                )
                redis_ms = (perf_counter() - started) * 1000
                span.set_attribute("redis.lookup_latency_ms", redis_ms)
            nearest = None
            for fields in result[2::2]:
                # Redis can return a null field list for a document expiring during search.
                if fields is None:
                    continue
                row = dict(zip(fields[::2], fields[1::2]))
                if b"payload" not in row:
                    continue
                distance = float(row[b"distance"])
                similarity = 1.0 - distance
                nearest = nearest or (similarity, distance)
                entry = json.loads(row[b"payload"])
                if similarity >= self.settings.semantic_cache_threshold and entry["critical_key"] == critical_key:
                    return Lookup(vector, entry, similarity, distance, embedding_ms, redis_ms,
                                  (perf_counter() - lookup_started) * 1000)
            return Lookup(vector, None, *(nearest or (None, None)), embedding_ms, redis_ms,
                          (perf_counter() - lookup_started) * 1000)

    async def store(self, query, critical_key, generation, vector, trace):
        with trace.span("cache.store"):
            if vector is None:
                vector, latency = await self.embedder.generate(query, trace)
            else:
                latency = 0.0
            now = datetime.now(timezone.utc)
            ttl = self.settings.cache_ttl_seconds
            payload = {
                "query": query, "response": generation.response, "critical_key": critical_key,
                "embedding_model": self.settings.embedding_model,
                "embedding_revision": self.settings.embedding_revision, "llm_model": self.settings.llm_model,
                "prompt_version": self.settings.prompt_version,
                "knowledge_base_version": self.settings.knowledge_base_version, "cache_scope": self.scope,
                "input_tokens": generation.input_tokens, "output_tokens": generation.output_tokens,
                "total_tokens": generation.total_tokens, "generation_latency_ms": generation.latency_ms,
                "generation_cost_usd": generation.cost_usd, "created_at": now.isoformat(),
                "expires_at": (now + timedelta(seconds=ttl)).isoformat(),
            }
            key = self.prefix + digest(self.partition, query)
            async with self.redis.pipeline(transaction=True) as pipeline:
                await pipeline.hset(key, mapping={
                    "partition": self.partition, "vector": vector, "payload": json.dumps(payload),
                }).expire(key, ttl).execute()
            return latency
