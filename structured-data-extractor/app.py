"""Streamlit entry point for live extraction and deterministic recovery demos."""
import json
import os
from pathlib import Path

import streamlit as st

from extractor import OllamaProvider, SchemaExtractor
from ingest import IngestionError, ingest_html, ingest_pdf, normalize_text
from models import TOLERANCE, ExtractionResult

SAMPLES = Path(__file__).parent / "samples"
SAMPLE_OPTIONS = {"Messy PDF": "messy.pdf", "Golden PDF": "golden.pdf", "Messy HTML": "messy.html"}
LIVE = "Live Ollama"
RECOVERY = "Simulation · reflection recovery"
FAILURE = "Simulation · irrecoverable failure"

DEMO_INVOICE = {
    "invoice_number": "INV-2024-010", "vendor_name": "NORTHLINE OFFICE SUPPLY",
    "invoice_date": "2024-10-12", "currency": "USD",
    "line_items": [
        {"description": "Archival folders", "quantity": 2, "unit_price": "125.00", "line_total": "250.00"},
        {"description": "Desk lamp", "quantity": 1, "unit_price": "75.00", "line_total": "75.00"},
    ],
    "subtotal": "325.00", "tax": "26.00", "grand_total": "351.00",
}


class SimulationProvider:
    def __init__(self, recover: bool):
        self.recover = recover
        self.calls = 0

    def generate(self, prompt: str, schema: dict) -> str:
        self.calls += 1
        if self.recover and self.calls == 2:
            return json.dumps(DEMO_INVOICE)
        items = [{**DEMO_INVOICE["line_items"][0], "quantity": 0}, DEMO_INVOICE["line_items"][1]]
        return json.dumps({**DEMO_INVOICE, "line_items": items})


def render_result(source: str, result: ExtractionResult, mode: str, dlq: Path) -> None:
    st.subheader("Extraction result")
    st.caption(mode)
    status, stage, calls = st.columns(3)
    status.metric("Execution status", result.status)
    stage.metric("Recovery stage", result.recovery_stage)
    calls.metric("Provider attempts", len(result.attempts))
    raw, output = st.columns(2)
    with raw:
        st.markdown("**Raw document text**")
        st.code(source, language=None, height=310)
    with output:
        if result.invoice is not None:
            st.markdown("**Validated JSON**")
            st.code(result.invoice.model_dump_json(indent=2), language="json", height=310)
        else:
            st.error("Extraction failed. No validated invoice was produced.")

    if result.invoice is not None:
        st.markdown("**Monetary reconciliation**")
        invoice = result.invoice
        checks = {f"Line {index} · {item.description}": item.difference() for index, item in enumerate(invoice.line_items, 1)}
        checks.update({"Subtotal": invoice.differences()["subtotal"], "Grand total": invoice.differences()["grand_total"]})
        st.badge(f"Reconciled within {TOLERANCE} {invoice.currency}", color="green")
        st.table([
            {"Check": name, "Reported − calculated": f"{delta:+.2f} {invoice.currency}", "Result": "PASS"}
            for name, delta in checks.items()
        ])

    st.markdown("**Attempt trace**")
    for attempt in result.attempts:
        with st.expander(f"Attempt {attempt.number} · {attempt.stage} · {attempt.elapsed_ms} ms", expanded=bool(attempt.errors)):
            if attempt.errors:
                st.json([issue.model_dump(mode="json") for issue in attempt.errors])
            else:
                st.write("Zero validation errors.")
            if attempt.corrective_prompt:
                st.markdown("Exact corrective user prompt dispatched")
                st.code(attempt.corrective_prompt, language="json", wrap_lines=True, height=170)
    if result.repair_errors:
        st.markdown("**JSON repair errors**")
        st.json([error.model_dump(mode="json") for error in result.repair_errors])
    if result.dlq_id:
        with st.expander(f"Dead-letter record · {result.dlq_id}", expanded=True):
            try:
                st.code((dlq / f"{result.dlq_id}.json").read_text(), language="json", height=280)
            except OSError:
                st.error("The persisted record could not be read.")


def main() -> None:
    st.set_page_config(page_title="Invoice Extraction", layout="wide")
    st.title("Invoice Extraction")
    mode = st.selectbox("Execution mode", [LIVE, RECOVERY, FAILURE])
    provider = OllamaProvider() if mode == LIVE else SimulationProvider(mode == RECOVERY)
    if mode == LIVE:
        st.caption(f"Live provider · Ollama · {provider.model}")
        source = st.radio("Document source", ["Bundled sample", "Upload PDF", "Paste HTML", "Paste text"], horizontal=True)
        if source == "Bundled sample":
            sample = st.selectbox("Invoice sample", list(SAMPLE_OPTIONS))
        elif source == "Upload PDF":
            upload = st.file_uploader("Invoice PDF", type=["pdf"])
        else:
            document = st.text_area("Invoice HTML" if source == "Paste HTML" else "Invoice text", height=180)
    else:
        st.info("Deterministic simulation using the bundled golden PDF and scripted responses.")
    reflection = st.toggle("Enable corrective retries", value=True)
    if st.button("Extract invoice", type="primary"):
        st.session_state.pop("extraction", None)
        try:
            if mode != LIVE or source == "Bundled sample":
                path = SAMPLES / (SAMPLE_OPTIONS[sample] if mode == LIVE else "golden.pdf")
                raw_text = ingest_pdf(path.read_bytes()) if path.suffix == ".pdf" else ingest_html(path.read_text())
            elif source == "Upload PDF":
                if upload is None:
                    raise IngestionError("Choose a PDF to upload")
                raw_text = ingest_pdf(upload.getvalue())
            else:
                raw_text = ingest_html(document) if source == "Paste HTML" else normalize_text(document)
            with st.status("Extracting invoice…", expanded=True) as progress:
                extractor = SchemaExtractor(
                    provider, reflection=reflection,
                    backoff_seconds=float(os.getenv("BACKOFF_SECONDS", "0.25")) if mode == LIVE else 0,
                    progress=progress.write,
                )
                result = extractor.extract_with_retry(raw_text)
                progress.update(
                    label=f"{mode} · {result.status}", state="complete" if result.invoice else "error", expanded=False,
                )
            st.session_state.extraction = (raw_text, result, mode, extractor.dlq_dir)
        except IngestionError as exc:
            st.error(str(exc))
        except OSError:
            st.error("A local file could not be read or written. Check sample and DLQ directory permissions.")
    if "extraction" in st.session_state:
        render_result(*st.session_state.extraction)


if __name__ == "__main__":
    main()
