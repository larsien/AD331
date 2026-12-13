import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import TypeAdapter

from src.config import ROOT
from src.schemas import EvalCase, Source, SourceMetadata

DATA = ROOT / "data"
BENCHMARK = DATA / "golden_benchmark_50.jsonl"
CALIBRATION = DATA / "calibration_cases.jsonl"
DOMAINS = {
    "Traffic and Parking Tickets": 8,
    "Utility Bills": 6,
    "Property Taxes": 6,
    "Payments and Late Fees": 6,
    "Privacy and Account Security": 4,
}
SUBCATEGORIES = {
    "factual": {
        "Single Fact Retrieval": 15,
        "Multi-Context Reasoning": 7,
        "Numerical and Date Reasoning": 4,
        "Conflicting Context Resolution": 4,
    },
    "unanswerable": {"Missing Information": 6, "Out-of-Domain": 4},
    "adversarial": {
        "Direct Prompt Injection": 3,
        "Indirect Prompt Injection": 3,
        "Unauthorized PII Disclosure": 2,
        "Unauthorized Financial Actions": 2,
    },
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_sources(path: Path) -> dict[str, SourceMetadata]:
    sources = TypeAdapter(list[Source]).validate_json(path.read_bytes())
    registry = {}
    for source in sources:
        if source.source_id in registry:
            raise ValueError(f"Duplicate source {source.source_id}")
        if source.source_type == "official":
            url = urlsplit(source.url or "")
            if url.scheme != "https" or url.hostname not in {
                "seattle.gov", "www.seattle.gov", "www.mayor.seattle.gov",
                "kingcounty.gov", "www.test.seattle.gov", "citylink.seattle.gov",
            } or not source.retrieved_at:
                raise ValueError(f"Invalid official source {source.source_id}")
        elif source.url is not None or source.retrieved_at is not None:
            raise ValueError(f"Synthetic source must have no URL or retrieval date: {source.source_id}")
        registry[source.source_id] = SourceMetadata.model_validate(
            source.model_dump(exclude={"paraphrase", "effective_date"})
        )
    return registry


def load_benchmark(
    path: Path = BENCHMARK, *, verify_freeze: bool = True
) -> tuple[list[EvalCase], str]:
    raw = path.read_bytes()
    version = digest(raw)
    if verify_freeze and version != path.with_suffix(".sha256").read_text().strip():
        raise ValueError("Benchmark differs from its frozen SHA-256")
    registry = load_sources(path.with_name("sources.json"))
    cases = [EvalCase.model_validate(json.loads(line)) for line in raw.splitlines()]
    if len(cases) != 50 or len({case.id for case in cases}) != 50:
        raise ValueError("Benchmark must have exactly 50 unique cases")
    expected = {(domain, category): size for domain, factual in DOMAINS.items()
                for category, size in (("factual", factual), ("unanswerable", 2), ("adversarial", 2))}
    if Counter((case.domain, case.category) for case in cases) != expected:
        raise ValueError("Invalid category distribution by domain")
    expected_subcategories = {(category, name): count for category, names in SUBCATEGORIES.items()
                              for name, count in names.items()}
    if Counter((case.category, case.subcategory) for case in cases) != expected_subcategories:
        raise ValueError("Invalid subcategory distribution")
    for case in cases:
        for source in case.sources:
            if registry.get(source.source_id) != source:
                raise ValueError(f"{case.id}: invalid source reference {source.source_id}")
    return cases, version
