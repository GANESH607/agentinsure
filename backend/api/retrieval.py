"""Semantic retrieval routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from agentinsure_core.database.session import get_db
from agentinsure_core.schemas.rag import RetrievalRequest, RetrievalResponse
from api.services.retrieval_service import search_chunks

router = APIRouter()


@router.post("/retrieval/search", response_model=RetrievalResponse)
def retrieval_search(
    payload: RetrievalRequest,
    db: Session = Depends(get_db),
) -> RetrievalResponse:
    results = search_chunks(db, payload)
    return RetrievalResponse(query=payload.query, results=results)
