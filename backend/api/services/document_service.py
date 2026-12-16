"""Orchestrates PDF upload through metadata and FAISS storage."""

from pathlib import Path
import hashlib

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentinsure_core.config.settings import settings
from agentinsure_core.database.models import Chunk, Policy
from agentinsure_core.errors import ApplicationError
from agentinsure_core.rag.chunker import chunk_pages
from agentinsure_core.rag.embeddings import EmbeddingService
from agentinsure_core.rag.pdf_parser import PDFExtractionError, extract_pdf
from agentinsure_core.rag.text_cleaner import clean_text, remove_repeated_headers
from agentinsure_core.rag.vector_store import FaissVectorStore
from agentinsure_core.schemas.rag import DocumentUploadRead


_vector_store: FaissVectorStore | None = None


def get_vector_store() -> FaissVectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = FaissVectorStore(settings.faiss_index_dir)
    return _vector_store


async def ingest_document(
    *,
    db: Session,
    file: UploadFile,
    insurer: str,
    product_name: str,
    insurance_type: str,
    source_url: str | None,
) -> DocumentUploadRead:
    """Validate, extract, chunk, embed, index, and persist a policy PDF."""
    content = await file.read()
    if not content:
        raise ApplicationError("The uploaded PDF is empty", status_code=400)
    if len(content) > 25 * 1024 * 1024:
        raise ApplicationError("PDF exceeds the 25 MB upload limit", status_code=413)

    file_hash = hashlib.sha256(content).hexdigest()
    duplicate = db.scalar(
        select(Policy).where(
            Policy.source_filename == file.filename,
            Policy.insurer == insurer,
            Policy.product_name == product_name,
        )
    )
    if duplicate is not None:
        raise ApplicationError(
            "This document has already been uploaded for this insurer and product",
            status_code=409,
        )

    try:
        extracted = extract_pdf(content, filename=file.filename or "policy.pdf")
    except PDFExtractionError as exc:
        raise ApplicationError(str(exc), status_code=422) from exc

    raw_dir = Path(settings.raw_policy_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    safe_filename = f"{file_hash[:12]}_{file.filename}"
    stored_path = raw_dir / safe_filename
    stored_path.write_bytes(content)

    policy = Policy(
        insurer=insurer.strip(),
        product_name=product_name.strip(),
        product_type=insurance_type.strip().lower(),
        insurance_type=insurance_type.strip().lower(),
        source_filename=file.filename,
        source_url=source_url,
        document_title=extracted.title,
        page_count=len(extracted.pages),
        processing_status="processing",
    )
    db.add(policy)
    db.flush()

    try:
        raw_pages = [
            (page.page_number, clean_text(page.text))
            for page in extracted.pages
            if page.text.strip()
        ]
        cleaned_pages = remove_repeated_headers(raw_pages)
        chunks = chunk_pages(
            cleaned_pages,
            document_id=policy.id,
            insurer=insurer,
            product_name=product_name,
            insurance_type=insurance_type,
            source_filename=file.filename or "policy.pdf",
        )
        if not chunks:
            raise ApplicationError(
                "No usable policy clauses could be generated",
                status_code=422,
            )

        embedding_service = EmbeddingService.get_instance(settings.embedding_model)
        embeddings = embedding_service.embed(
            [chunk.chunk_text for chunk in chunks],
            batch_size=32,
        )
        vector_ids = get_vector_store().add(embeddings)

        for chunk, vector_id in zip(chunks, vector_ids):
            db_chunk = Chunk(
                policy_id=policy.id,
                source=file.filename or "policy.pdf",
                content=chunk.chunk_text,
                chunk_text=chunk.chunk_text,
                clause_number=chunk.clause_number,
                section_title=chunk.section_title,
                page_number=chunk.page_number,
                faiss_vector_id=vector_id,
                metadata_json={
                    "document_hash": file_hash,
                    "stored_filename": safe_filename,
                },
            )
            db.add(db_chunk)

        policy.processing_status = "completed"
        db.commit()
        db.refresh(policy)
        return DocumentUploadRead(
            document_id=policy.id,
            filename=file.filename or "policy.pdf",
            processing_status=policy.processing_status,
            pages=len(extracted.pages),
            chunks_created=len(chunks),
            status="success",
        )
    except Exception:
        db.rollback()
        policy.processing_status = "failed"
        raise
