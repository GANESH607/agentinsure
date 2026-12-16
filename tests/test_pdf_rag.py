"""Checkpoint 1 and 2 RAG unit tests."""

import fitz
import numpy as np

from agentinsure_core.rag.chunker import chunk_pages, detect_clauses
from agentinsure_core.rag.pdf_parser import PDFExtractionError, extract_pdf
from agentinsure_core.rag.text_cleaner import clean_text
from agentinsure_core.rag.vector_store import FaissVectorStore


def make_pdf(tmp_path, pages: list[str]):
    path = tmp_path / "health_policy.pdf"
    document = fitz.open()
    for text in pages:
        page = document.new_page()
        page.insert_text((72, 72), text)
    document.save(path)
    document.close()
    return path


def test_valid_multipage_pdf_preserves_page_numbers(tmp_path):
    path = make_pdf(
        tmp_path,
        [
            "1. Introduction\nThis health policy provides hospitalization cover.",
            "3.2 Maternity Benefits\nMaternity has a 24 month waiting period.",
        ],
    )
    extracted = extract_pdf(path, filename=path.name)
    assert len(extracted.pages) == 2
    assert "hospitalization" in extracted.pages[0].text
    assert "maternity" in extracted.pages[1].text.lower()


def test_invalid_and_empty_pdf_are_rejected(tmp_path):
    invalid = tmp_path / "invalid.pdf"
    invalid.write_text("not a pdf")
    try:
        extract_pdf(invalid)
        assert False, "invalid PDF should be rejected"
    except PDFExtractionError:
        pass

    empty = tmp_path / "empty.pdf"
    document = fitz.open()
    document.new_page()
    document.save(empty)
    document.close()
    try:
        extract_pdf(empty)
        assert False, "empty extraction should be rejected"
    except PDFExtractionError as exc:
        assert "OCR" in str(exc)


def test_cleaning_and_clause_detection():
    cleaned = clean_text("  3.2   Maternity\r\nMaternity  benefits")
    assert "  " not in cleaned
    clauses = detect_clauses(
        "1. Introduction\nThis policy covers eligible members.\n"
        "3.2 Maternity Benefits\nA 24 month waiting period applies."
    )
    assert len(clauses) == 2
    assert clauses[1][0] == "3.2"
    assert clauses[1][1] == "Maternity Benefits"


def test_chunk_generation_preserves_metadata():
    chunks = chunk_pages(
        [(12, "3.2 Maternity Benefits\nA 24 month waiting period applies.")],
        document_id=7,
        insurer="Acme Health",
        product_name="Family Shield",
        insurance_type="health",
        source_filename="health_policy.pdf",
    )
    assert chunks
    assert all(chunk.document_id == 7 for chunk in chunks)
    assert all(chunk.page_number == 12 for chunk in chunks)
    assert all(chunk.source_filename == "health_policy.pdf" for chunk in chunks)


def test_faiss_persistence_and_search(tmp_path):
    store = FaissVectorStore(tmp_path)
    vectors = np.array([[1.0, 0.0], [0.0, 1.0]], dtype="float32")
    ids = store.add(vectors)
    assert ids == [0, 1]
    assert store.ntotal == 2

    ids2, scores = store.search(np.array([1.0, 0.0], dtype="float32"), top_k=1)
    assert ids2 == [0]
    assert scores[0] >= 0.99

    reloaded = FaissVectorStore(tmp_path)
    assert reloaded.ntotal == 2
