from contextlib import contextmanager
from time import perf_counter

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


def make_provider(settings):
    provider = TracerProvider(resource=Resource.create({
        "service.name": "production-llmops-engine", "openinference.project.name": settings.phoenix_project,
    }))
    if settings.otlp_traces_endpoint:
        provider.add_span_processor(BatchSpanProcessor(
            OTLPSpanExporter(endpoint=settings.otlp_traces_endpoint, timeout=3),
        ))
    return provider


class RequestTrace:
    def __init__(self, tracer):
        self.tracer = tracer
        self.started = perf_counter()
        self.spans = []

    @contextmanager
    def span(self, name, kind="CHAIN"):
        parent = trace.get_current_span().get_span_context()
        started = perf_counter()
        with self.tracer.start_as_current_span(
            name, attributes={"openinference.span.kind": kind},
            record_exception=False, set_status_on_exception=False,
        ) as span:
            row = {
                "name": name, "span_id": f"{span.get_span_context().span_id:016x}",
                "parent_span_id": f"{parent.span_id:016x}" if parent.is_valid else None,
                "start_ms": (started - self.started) * 1000,
            }
            self.spans.append(row)
            try:
                yield span
            except Exception as exc:
                error_type = type(exc).__name__
                span.set_status(trace.Status(trace.StatusCode.ERROR, error_type))
                span.add_event("exception", {"exception.type": error_type})
                raise
            finally:
                row["duration_ms"] = (perf_counter() - started) * 1000


def attributes(span, **values):
    for key, value in values.items():
        if value is not None:
            span.set_attribute(key.replace("__", "."), value)


class Phoenix:
    def __init__(self, settings):
        self.internal = settings.phoenix_internal_url.rstrip("/")
        self.public = settings.phoenix_public_url.rstrip("/")
        self.project = settings.phoenix_project
        self.project_id = None

    async def poll(self):
        import asyncio
        from urllib.parse import quote

        import httpx

        async with httpx.AsyncClient(base_url=self.internal, timeout=2, trust_env=False) as client:
            while True:
                try:
                    response = await client.get("/v1/projects/" + quote(self.project, safe=""))
                    if response.status_code == 404:
                        response = await client.post("/v1/projects", json={"name": self.project})
                    response.raise_for_status()
                    self.project_id = response.json()["data"]["id"]
                except (httpx.HTTPError, ValueError, KeyError):
                    self.project_id = None
                await asyncio.sleep(5)

    def url(self, trace_id):
        if self.public and self.project_id:
            return f"{self.public}/projects/{self.project_id}/traces/{trace_id}"
        return None
