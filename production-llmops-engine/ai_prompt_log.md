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

## Findings and verified controls

| Review | Baseline finding | Remediation or verification |
| --- | --- | --- |
| Distance and similarity | Verified control. RediSearch returns cosine distance. The initial code compared `1.0 - distance` with the threshold. | Real Redis controlled-vector boundary tests and separate real-embedding exact, paraphrase and dissimilar tests. |
| Async context and sensitive exception data | The worker thread correctly inherited the active context. Default OpenTelemetry exception capture attached the raw exception message and stack trace to child spans and could export provider payload fragments. | Disable automatic capture and emit only the exception type and ERROR status. Test actual span parentage across an await and worker thread, plus sanitized provider errors. |
| Dynamic and personalized cache pollution | Verified control. Write eligibility comes from the same allowlist as read eligibility. Force refresh clears the read bit only. | Policy tests and Redis integration assert sensitive, dynamic and personalized bypasses have neither lookup nor store spans. |
| Docker root and secret leakage | Verified control. The runtime stage switches to UID/GID 10001 and copies only locked dependencies, the pinned model, and source. | Inspect running UID, Compose port bindings, and build context allowlist. Provider credentials are runtime inputs and absent from span attributes. |
| Cross-user collisions | Verified control. Only strictly matched public catalog entries are stored. Cache partitions include provider/model, model revision, prompt and knowledge versions, and scope. Critical keys block hits across environments even with an identical vector. | Redis tests exercise explicit scope, version/model isolation, staging vs production and negation. No caller-supplied session ID grants access to private data. |
| Metric attribution | The baseline generated `cache_misss` on misses while reading `cache_misses`. Hit rate could display 100% after a hit and a miss. | Map all three cache states to explicit Redis counters. A hit, miss and bypass now produce a 50% lookup hit rate. |
| Latency and cost | Verified controls. The HTTP benchmark times each full request. Mock and unpriced live generation are unknown, and cache hits incur zero provider generation cost. | Provider transport tests cover priced usage, incomplete pricing, absent usage and upstream failure. Benchmark separately records HTTP, server processing, embedding and Redis time. |

Initial code:

```python
with self.tracer.start_as_current_span(name, attributes={"openinference.span.kind": kind}) as span:
    ...
counts[f"cache_{status}es" if status == "bypass" else f"cache_{status}s"] = 1
```

After review:

```python
with self.tracer.start_as_current_span(
    name, attributes={"openinference.span.kind": kind},
    record_exception=False, set_status_on_exception=False,
) as span:
    ...
    span.add_event("exception", {"exception.type": error_type})
counter = {"hit": "cache_hits", "miss": "cache_misses", "bypass": "cache_bypasses"}[status]
```

Later Redis integration also reproduced a TTL race: a search candidate can expire before its fields are returned. The lookup now skips Redis's null field list and proceeds to a miss or the next candidate. The TTL integration test passed on the rerun.

The final [pytest evidence](docs/evidence/pytest.txt) contains the rerun. Mock transport and in-memory exporter tests exercise accounting and span shape. The Redis and Compose suites exercise actual storage, embeddings and HTTP. Live local provider evidence is recorded separately.
