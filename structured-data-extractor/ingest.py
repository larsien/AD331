"""Convert supported local documents to bounded, line-oriented text."""
import re
from io import BytesIO

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_HTML_CHARS = 200_000
MAX_TEXT_CHARS = 12_000


class IngestionError(ValueError):
    pass


def normalize_text(text: str) -> str:
    if len(text) > MAX_TEXT_CHARS:
        raise IngestionError(f"Document text exceeds {MAX_TEXT_CHARS:,} characters")
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text.replace("\r\n", "\n").replace("\r", "\n"))
    lines = (" ".join(line.split()) for line in text.splitlines())
    normalized = "\n".join(line for line in lines if line)
    if not normalized:
        raise IngestionError("Document is empty")
    return normalized


def ingest_html(html: str) -> str:
    if len(html) > MAX_HTML_CHARS:
        raise IngestionError(f"HTML exceeds {MAX_HTML_CHARS:,} characters")
    soup = BeautifulSoup(html, "html.parser")
    for element in soup.select("script, style, template, noscript, head, [hidden]"):
        if element.parent is not None:
            element.decompose()
    for row in soup.select("tr"):
        row.replace_with(" | ".join(cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"], recursive=False)))
    for br in soup.select("br"):
        br.replace_with("\n")
    return normalize_text(soup.get_text("\n", strip=True))


def ingest_pdf(data: bytes) -> str:
    if not data:
        raise IngestionError("PDF upload is empty")
    if len(data) > MAX_PDF_BYTES:
        raise IngestionError("PDF exceeds 5 MiB")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise IngestionError("Encrypted PDFs are unsupported")
        if len(reader.pages) > 20:
            raise IngestionError("PDF exceeds 20 pages")
        text = "\n".join(page.extract_text(extraction_mode="layout") for page in reader.pages)
    except (PyPdfError, ValueError, TypeError, KeyError, IndexError, RecursionError, OverflowError) as exc:
        if isinstance(exc, IngestionError):
            raise
        raise IngestionError("PDF is malformed or unreadable") from exc
    if not text.strip():
        raise IngestionError("PDF has no extractable text (blank or image-only). OCR is required for scans.")
    return normalize_text(text)
