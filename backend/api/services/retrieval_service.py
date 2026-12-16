"""Semantic retrieval with database-backed metadata filtering."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentinsure_core.config.settings import settings
from agentinsure_core.database.models import Chunk, Policy
from agentinsure_core.errors import ApplicationError
from agentinsure_core.rag.embeddings import EmbeddingService
from agentinsure_core.rag.vector_store import FaissVectorStore
from agentinsure_core.schemas.rag import RetrievalRequest, RetrievalResult


_vector_store: FaissVectorStore | None = None


def get_vector_store() -> FaissVectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = FaissVectorStore(settings.faiss_index_dir)
    return _vector_store


def search_chunks(db: Session, payload: RetrievalRequest) -> list[RetrievalResult]:
    """Embed a query, search FAISS, and resolve only persisted metadata."""
    embedding_service = EmbeddingService.get_instance(settings.embedding_model)
    try:
        query_embedding = embedding_service.embed([payload.query])[0]
    except RuntimeError as exc:
        raise ApplicationError("Embedding model is unavailable", status_code=503) from exc

    vector_store = get_vector_store()
    vector_store.reload()
    vector_ids, scores = vector_store.search(
        query_embedding,
        top_k=max(payload.top_k * 3, payload.top_k),
    )
    if not vector_ids:
        return []

    statement = (
        select(Chunk, Policy)
        .join(Policy, Policy.id == Chunk.policy_id)
        .where(Chunk.faiss_vector_id.in_(vector_ids))
    )
    if payload.insurer:
        statement = statement.where(Policy.insurer == payload.insurer)
    if payload.insurance_type:
        statement = statement.where(
            Policy.insurance_type == payload.insurance_type.lower()
        )

    rows = db.execute(statement).all()
    score_by_vector = dict(zip(vector_ids, scores))
    results: list[RetrievalResult] = []
    for chunk, policy in rows:
        if chunk.faiss_vector_id is None:
            continue
        results.append(
            RetrievalResult(
                chunk_id=chunk.id,
                policy_id=policy.id,
                insurer=policy.insurer,
                product_name=policy.product_name,
                insurance_type=policy.insurance_type,
                section_title=chunk.section_title,
                clause_number=chunk.clause_number,
                page_number=chunk.page_number,
                chunk_text=chunk.chunk_text or chunk.content,
                similarity_score=score_by_vector.get(chunk.faiss_vector_id, 0.0),
            )
        )
    results.sort(key=lambda item: item.similarity_score, reverse=True)
    return results[:payload.top_k]
