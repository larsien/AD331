"""Opt-in real-network integration against the bundled synthetic messy PDF."""
import json
import os
from decimal import Decimal
from pathlib import Path

import pytest

import extractor
from conftest import SAMPLES
from extractor import OllamaProvider, SchemaExtractor
from ingest import ingest_pdf
from models import InvoiceExtraction


@pytest.mark.ollama
@pytest.mark.skipif(os.getenv("RUN_OLLAMA_INTEGRATION") != "1", reason="Set RUN_OLLAMA_INTEGRATION=1")
def test_real_ollama_constrained_messy_pdf(tmp_path, monkeypatch):
    real_urlopen = extractor.urlopen
    requests = []
    outputs = []

    def capture_request(request, *args, **kwargs):
        requests.append(json.loads(request.data))
        return real_urlopen(request, *args, **kwargs)

    class RecordingProvider(OllamaProvider):
        def generate(self, prompt, schema):
            output = super().generate(prompt, schema)
            outputs.append(output)
            return output

    monkeypatch.setattr(extractor, "urlopen", capture_request)
    provider = RecordingProvider()
    document = ingest_pdf((SAMPLES / "messy.pdf").read_bytes())
    result = SchemaExtractor(provider, dlq_dir=tmp_path, backoff_seconds=0).extract_with_retry(document)
    if evidence := os.getenv("OLLAMA_EVIDENCE"):
        Path(evidence).write_text(json.dumps({
            "sample": "samples/messy.pdf",
            "model": provider.model,
            "requests": requests,
            "raw_model_outputs_in_order": outputs,
            "result": result.model_dump(mode="json"),
        }, indent=2, ensure_ascii=False) + "\n")
    assert requests and outputs
    assert all(request["format"] == InvoiceExtraction.model_json_schema() for request in requests)
    assert result.status in {"SUCCESS", "RECOVERED"}, result.model_dump_json()
    invoice = result.invoice
    assert invoice.invoice_number == "HLS-1042"
    assert invoice.vendor_name.casefold() == "harborlight studio supply"
    assert invoice.invoice_date.isoformat() == "2024-10-12"
    assert invoice.currency == "USD"
    assert [(item.quantity, item.unit_price, item.line_total) for item in invoice.line_items] == [
        (2, Decimal("499.75"), Decimal("999.50")),
        (1, Decimal("250.00"), Decimal("250.00")),
    ]
    assert (invoice.subtotal, invoice.tax, invoice.grand_total) == (
        Decimal("1249.50"), Decimal("99.96"), Decimal("1349.46"),
    )
    assert all(delta == 0 for delta in invoice.differences().values())
    assert all(item.difference() == 0 for item in invoice.line_items)
