# AI implementation and audit log

## Initial assignment prompt

> Implement a complete, working production-oriented LLMOps application for the AD331 Week 10 assignment.
>
> Do not merely produce an implementation plan. Inspect the repository, implement the application, execute tests, build containers, verify the running system, and prepare the submission artifacts.
>
> Prioritize functional correctness, reproducibility, measurable evidence, and assignment rubric compliance over unnecessary architectural complexity.

The remainder of the assignment prescribed async FastAPI, local normalized MiniLM embeddings, Redis Stack HNSW/COSINE, a `>= 0.95` threshold, conservative public-only eligibility, a configurable OpenAI-compatible provider, nested OpenTelemetry spans with Phoenix export, a browser cockpit, Compose deployment, and measured evidence.

## Baseline

The branch started from an AD331 evaluation harness. The new app was placed in the requested subdirectory. Its initial generated architecture used FastAPI, an allowlisted knowledge catalog, MiniLM on a worker thread, Redis hashes and an HNSW index, a mock or asynchronous OpenAI-compatible provider, and OpenTelemetry context managers. The initial telemetry implementation is preserved as a [source diff](docs/evidence/initial-telemetry.diff). The [initial regression run](docs/evidence/initial-regression-tests.txt) captured both failures before remediation.

## Findings and regression tests

### 1. Raw exception text could enter traces

The initial OpenTelemetry context manager used default exception capture. A downstream exception containing private text could send its message and stack trace to Phoenix.

Before, from the [initial telemetry source](docs/evidence/initial-telemetry.diff):

```python
with self.tracer.start_as_current_span(name, attributes={"openinference.span.kind": kind}) as span:
```

After, automatic capture is disabled and the error path exports only the exception class:

```python
with self.tracer.start_as_current_span(
    name, attributes={"openinference.span.kind": kind},
    record_exception=False, set_status_on_exception=False,
) as span:
    ...
    span.add_event("exception", {"exception.type": error_type})
```

The [initial failure](docs/evidence/initial-regression-tests.txt) showed private exception text in a span. `test_parent_worker_context_and_safe_error` checks that the text is absent, ERROR status is retained, child spans share the trace and parent, and `asyncio.to_thread` inherits the active context. The integration test also injects a failed generation and inspects the root and generation error spans.

### 2. Misses were excluded from the hit-rate denominator

The generated counter name for a miss was `cache_misss`, while the metrics endpoint read `cache_misses`. A hit and a miss could display as a 100% hit rate.

Before:

```python
counts[f"cache_{status}es" if status == "bypass" else f"cache_{status}s"] = 1
```

After:

```python
counter = {"hit": "cache_hits", "miss": "cache_misses", "bypass": "cache_bypasses"}[status]
counts[counter] = 1
```

`test_miss_counts_toward_lookup_denominator` failed on the initial code and now requires a 50% lookup hit rate for a hit, a miss, and a bypass. [Initial test output](docs/evidence/initial-regression-tests.txt)

### 3. A candidate expiring during Redis search could fail a chat request

Redis returned a candidate with null fields when the backing entry expired during search. The initial parser indexed into the null field list and raised `TypeError`, interrupting the lookup.

Before, excerpt from the parser prior to the guard:

```python
for fields in result[2::2]:
    row = dict(zip(fields[::2], fields[1::2]))
```

After:

```python
for fields in result[2::2]:
    if fields is None:
        continue
    row = dict(zip(fields[::2], fields[1::2]))
```

`test_expired_search_candidate_with_null_fields_returns_miss` replays the Redis reply shape deterministically. `test_index_idempotency_and_ttl` runs against real Redis to verify that the entry becomes a miss after expiration. The null-field case was first observed during the earlier Redis integration run. The committed earlier suite records the successful rerun.

## Verified controls

| Review | Evidence |
| --- | --- |
| Cosine distance | Redis returns distance. The code uses `1.0 - distance` and enforces `>= 0.95`. Controlled FLOAT32 vectors and the real MiniLM exact/paraphrase/dissimilar cases exercise the conversion. |
| Async trace propagation | The in-memory exporter tests verify shared trace IDs, parent-child relationships, and context across async calls and a worker thread. |
| Cache pollution and isolation | Full-match public intents, read/write policy, scope and version partitions, and critical keys restrict caching. Tests cover personalized and dynamic bypasses, version/scope isolation, and staging/production and negation collisions. |
| Container privileges and secret protection | The verified Compose run used UID/GID 10001 and unpublished Redis. The runtime image still declares UID/GID 10001, and the build context allows only project source and lock files. Credentials are runtime inputs. Neither raw headers nor prompts are exported, and sanitized exception coverage protects error paths. |
| Latency and billing | The benchmark reports full HTTP, API handling, embedding and Redis separately. Local Ollama mode records an external charge of zero and leaves infrastructure cost unmeasured. External rates produce explicitly labeled estimates only when both prices and provider usage are present. |

[Earlier full suite](docs/evidence/pytest.txt) · [Stabilization suite](docs/evidence/stabilization-pytest.txt)
