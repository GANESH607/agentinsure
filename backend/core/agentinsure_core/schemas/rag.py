"""Pydantic contracts for document ingestion and grounded retrieval."""

from datetime import datetime

from pydantic import Field

from agentinsure_core.schemas.base import Schema


class DocumentRead(Schema):
    id: int
    filename: str
    insurer: str | None
    product_name: str | None
    insurance_type: str | None
    document_title: str | None
    source_url: str | None
    page_count: int | None
    chunk_count: int
    processing_status: str
    uploaded_at: datetime


class DocumentUploadRead(Schema):
    document_id: int
    filename: str
    processing_status: str
    pages: int
    chunks_created: int
    status: str


class RetrievalRequest(Schema):
    query: str = Field(min_length=1, max_length=4000)
    insurer: str | None = None
    insurance_type: str | None = None
    top_k: int = Field(default=5, ge=1, le=50)


class RetrievalResult(Schema):
    chunk_id: int
    policy_id: int
    insurer: str | None
    product_name: str | None
    insurance_type: str | None
    section_title: str | None
    clause_number: str | None
    page_number: int | None
    chunk_text: str
    similarity_score: float


class RetrievalResponse(Schema):
    query: str
    results: list[RetrievalResult]


class QuestionRequest(Schema):
    question: str = Field(min_length=1, max_length=4000)
    insurer: str | None = None
    insurance_type: str | None = None
    top_k: int = Field(default=5, ge=1, le=50)


class Citation(Schema):
    policy_id: int
    document_name: str
    clause_number: str | None
    page_number: int | None
    chunk_id: int
    relevant_text: str


class QuestionResponse(Schema):
    question: str
    answer: str
    citations: list[Citation]
    retrieval_count: int
    grounded: bool
