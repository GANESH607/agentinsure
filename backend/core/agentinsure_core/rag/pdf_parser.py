"""PDF extraction with page-level source preservation."""

from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import fitz


class PDFExtractionError(ValueError):
    """Raised when a PDF cannot be ingested safely."""


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True)
class ExtractedPDF:
    title: str | None
    metadata: dict[str, object]
    pages: list[PageText]

    @property
    def usable_text_length(self) -> int:
        return sum(len(page.text.strip()) for page in self.pages)


def extract_pdf(source: str | Path | bytes | BinaryIO, filename: str = "") -> ExtractedPDF:
    """Extract text page by page and reject unreadable or scanned-only PDFs."""
    try:
        if isinstance(source, bytes):
            document = fitz.open(stream=source, filetype="pdf")
        elif hasattr(source, "read"):
            document = fitz.open(stream=source.read(), filetype="pdf")
        else:
            document = fitz.open(str(source), filetype="pdf")
    except Exception as exc:
        raise PDFExtractionError("The uploaded file is not a readable PDF.") from exc

    try:
        if document.is_encrypted:
            raise PDFExtractionError("Encrypted PDF documents are not supported.")
        if document.page_count == 0:
            raise PDFExtractionError("The PDF contains no pages.")

        pages = [
            PageText(page_number=index + 1, text=page.get_text("text") or "")
            for index, page in enumerate(document)
        ]
        metadata = dict(document.metadata or {})
        title = str(metadata.get("title") or "").strip() or Path(filename).stem or None
    finally:
        document.close()

    result = ExtractedPDF(title=title, metadata=metadata, pages=pages)
    if result.usable_text_length == 0:
        raise PDFExtractionError(
            "No extractable text was found. OCR is required for this scanned PDF."
        )
    return result
