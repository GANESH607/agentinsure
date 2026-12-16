"""Grounded question-answering routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from agentinsure_core.database.session import get_db
from agentinsure_core.schemas.rag import QuestionRequest, QuestionResponse
from api.services.rag_service import answer_question

router = APIRouter()


@router.post("/questions/ask", response_model=QuestionResponse)
def ask_question(
    payload: QuestionRequest,
    db: Session = Depends(get_db),
) -> QuestionResponse:
    return answer_question(db, payload)
