import json
from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from pydantic import ValidationError
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from conftest import SAMPLES, ScriptedProvider
from extractor import SchemaExtractor
from ingest import MAX_PDF_BYTES, MAX_TEXT_CHARS, IngestionError, ingest_html, ingest_pdf, normalize_text
from models import InvoiceExtraction


def test_golden_pdf_attempt_one(golden, tmp_path):
    source = ingest_pdf((SAMPLES / "golden.pdf").read_bytes())
    provider = ScriptedProvider(golden)
    result = SchemaExtractor(provider, dlq_dir=tmp_path).extract_with_retry(source)
    assert result.status == "SUCCESS"
    assert result.recovery_stage == "initial"
    assert len(result.attempts) == 1 and result.attempts[0].errors == []
    assert result.invoice.model_dump(mode="json") == golden
    prompt, schema = provider.requests[0]
    assert json.loads(prompt)["document"] == source
    assert "Archival folders 2 125.00 250.00" in source
    assert schema == InvoiceExtraction.model_json_schema()
    assert not list(tmp_path.iterdir())


def test_invalid_quantity_and_negative_amount_rejected(golden):
    golden["line_items"][0]["quantity"] = 0
    golden["line_items"][1]["unit_price"] = "-0.01"
    golden["tax"] = "-0.01"
    with pytest.raises(ValidationError) as failure:
        InvoiceExtraction.model_validate(golden)
    assert {error["loc"] for error in failure.value.errors()} == {
        ("line_items", 0, "quantity"), ("line_items", 1, "unit_price"), ("tax",),
    }


@pytest.mark.parametrize("value", [True, "2", 2.0, 1.25])
def test_quantity_never_coerces_boolean_string_or_float(golden, value):
    golden["line_items"][0]["quantity"] = value
    with pytest.raises(ValidationError, match="int_type"):
        InvoiceExtraction.model_validate(golden)


@pytest.mark.parametrize(("field", "value", "location"), [
    ("line_total", "250.03", ("line_items", 0, "line_total")),
    ("subtotal", "325.03", ("subtotal",)),
    ("grand_total", "351.03", ("grand_total",)),
])
def test_cross_field_reconciliation_rejected(golden, field, value, location):
    target = golden["line_items"][0] if field == "line_total" else golden
    target[field] = value
    with pytest.raises(ValidationError) as failure:
        InvoiceExtraction.model_validate(golden)
    assert any(error["loc"] == location and error["type"] == "reconciliation" for error in failure.value.errors())


@pytest.mark.parametrize("delta", [Decimal("-0.02"), Decimal("0.02")])
def test_tolerance_inclusive_for_every_reconciliation(golden, delta):
    golden["line_items"][0]["line_total"] = str(Decimal("250") + delta)
    golden["subtotal"] = str(Decimal("325") + delta * 2)
    golden["grand_total"] = str(Decimal("351") + delta * 3)
    invoice = InvoiceExtraction.model_validate(golden)
    assert invoice.line_items[0].difference() == delta
    assert invoice.differences() == {"subtotal": delta, "grand_total": delta}


@pytest.mark.parametrize(("currency", "symbol", "expected"), [("usd", "$", "USD"), ("€", "€", "EUR"), ("GBP", "£", "GBP")])
def test_date_currency_and_grouped_amount_normalization(golden, currency, symbol, expected):
    golden.update(currency=currency, invoice_date="12th of Oct, 2024", subtotal=f"{symbol}1,249.50",
                  tax="0", grand_total="1249.50")
    golden["line_items"] = [{"description": "Desk lamp", "quantity": 1, "unit_price": "1249.50", "line_total": "1249.50"}]
    invoice = InvoiceExtraction.model_validate(golden)
    assert invoice.invoice_date == date(2024, 10, 12)
    assert invoice.currency == expected
    assert invoice.subtotal == Decimal("1249.50")


@pytest.mark.parametrize("value", ["1728691200", 1728691200, "10/12/2024", "2024-10-12T00:00:00", "12nd of Oct, 2024", "2024-02-30"])
def test_date_rejects_epoch_ambiguous_invalid_and_datetime(golden, value):
    golden["invoice_date"] = value
    with pytest.raises(ValidationError) as failure:
        InvoiceExtraction.model_validate(golden)
    assert failure.value.errors()[0]["loc"] == ("invoice_date",)


@pytest.mark.parametrize(("currency", "subtotal"), [("$", "$325.00"), ("EUR", "$325.00"), ("USD", "325,00"), ("CAD", "325.00")])
def test_ambiguous_or_conflicting_money_is_rejected(golden, currency, subtotal):
    golden.update(currency=currency, subtotal=subtotal)
    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate(golden)


@pytest.mark.parametrize(("field", "value"), [("invoice_number", "bad / id"), ("vendor_name", " "), ("line_items", [])])
def test_required_invoice_fields(golden, field, value):
    golden[field] = value
    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate(golden)


def test_html_keeps_table_rows_and_omits_hidden_content():
    text = ingest_html((SAMPLES / "messy.html").read_text())
    assert "Letterpress notebook Graphite | 3 | £12.50 | £37.50" in text
    assert "Legacy draft" not in text and "console.log" not in text


def test_empty_large_and_malformed_inputs():
    with pytest.raises(IngestionError, match="empty"):
        normalize_text(" \n\t")
    with pytest.raises(IngestionError, match="exceeds"):
        normalize_text("x" * (MAX_TEXT_CHARS + 1))
    with pytest.raises(IngestionError, match="5 MiB"):
        ingest_pdf(b"x" * (MAX_PDF_BYTES + 1))
    with pytest.raises(IngestionError, match="malformed"):
        ingest_pdf(b"definitely not a PDF")


def test_image_only_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(width=72, height=72)
    contents = DecodedStreamObject()
    contents.set_data(b"q 36 0 0 36 0 0 cm BI /W 1 /H 1 /CS /RGB /BPC 8 ID \xff\x00\x00 EI Q")
    page[NameObject("/Contents")] = writer._add_object(contents)
    with BytesIO() as data:
        writer.write(data)
        with pytest.raises(IngestionError, match="image-only"):
            ingest_pdf(data.getvalue())
