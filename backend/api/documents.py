"""Document ingestion and listing routes."""

import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from agentinsure_core.database.models import Policy
from agentinsure_core.database.session import get_db
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.rag import DocumentRead, DocumentUploadRead
from api.services.document_service import ingest_document

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/documents/upload", response_model=DocumentUploadRead)
async def upload_document(
    file: UploadFile = File(...),
    insurer: str = Form(..., min_length=1, max_length=200),
    product_name: str = Form(..., min_length=1, max_length=200),
    insurance_type: str = Form(..., min_length=1, max_length=50),
    source_url: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> DocumentUploadRead:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise ApplicationError("Only PDF documents are supported", status_code=415)
    try:
        result = await ingest_document(
            db=db,
            file=file,
            insurer=insurer,
            product_name=product_name,
            insurance_type=insurance_type,
            source_url=source_url,
        )
    except ApplicationError:
        raise
    except Exception as exc:
        logger.exception("Document ingestion failed")
        raise HTTPException(status_code=500, detail="Document ingestion failed") from exc
    return result


@router.get("/documents", response_model=list[DocumentRead])
def list_documents(
    insurer: str | None = None,
    insurance_type: str | None = None,
    processing_status: str | None = None,
    db: Session = Depends(get_db),
) -> list[DocumentRead]:
    query = db.query(Policy)
    if insurer:
        query = query.filter(Policy.insurer == insurer)
    if insurance_type:
        query = query.filter(Policy.insurance_type == insurance_type)
    if processing_status:
        query = query.filter(Policy.processing_status == processing_status)

    documents = []
    for policy in query.order_by(Policy.uploaded_at.desc()).all():
        documents.append(
            DocumentRead(
                id=policy.id,
                filename=policy.source_filename or "",
                insurer=policy.insurer,
                product_name=policy.product_name,
                insurance_type=policy.insurance_type,
                document_title=policy.document_title,
                source_url=policy.source_url,
                page_count=policy.page_count,
                chunk_count=len(policy.chunks),
                processing_status=policy.processing_status,
                uploaded_at=policy.uploaded_at,
            )
        )
    return documents


@router.get("/documents/{document_id}", response_model=DocumentRead)
def get_document(document_id: int, db: Session = Depends(get_db)) -> DocumentRead:
    policy = db.get(Policy, document_id)
    if policy is None:
        raise ApplicationError("Document not found", status_code=404)
    return DocumentRead(
        id=policy.id,
        filename=policy.source_filename or "",
        insurer=policy.insurer,
        product_name=policy.product_name,
        insurance_type=policy.insurance_type,
        document_title=policy.document_title,
        source_url=policy.source_url,
        page_count=policy.page_count,
        chunk_count=len(policy.chunks),
        processing_status=policy.processing_status,
        uploaded_at=policy.uploaded_at,
    )
