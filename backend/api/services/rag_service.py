"""Grounded RAG answer generation with an optional OpenAI-compatible LLM."""

import os

import httpx
from sqlalchemy.orm import Session

from agentinsure_core.config.settings import settings
from agentinsure_core.database.models import Policy
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.rag import (
    Citation,
    QuestionRequest,
    QuestionResponse,
    RetrievalRequest,
)
from api.services.retrieval_service import search_chunks


SYSTEM_PROMPT = (
    "You are an insurance policy assistant. Answer only using the retrieved policy "
    "evidence provided below. Never invent coverage, premiums, waiting periods, "
    "exclusions, eligibility, or claim rules. Cite clause numbers and pages explicitly. "
    "Distinguish explicit statements from missing information. Never combine conditions "
    "from different policies without identifying each source. If evidence is insufficient, "
    "say that the available documents do not provide enough information."
)


def _generate_answer(question: str, evidence: list[dict[str, object]]) -> str:
    api_key = settings.llm_api_key or os.getenv("OPENAI_API_KEY")
    base_url = settings.llm_base_url or os.getenv(
        "OPENAI_BASE_URL",
        "https://api.openai.com/v1",
    )
    model = settings.llm_model or os.getenv("OPENAI_MODEL")
    if not api_key or not model:
        raise ApplicationError("LLM answer generation is not configured", status_code=503)

    evidence_text = "\n\n".join(
        f"[Source {index + 1}] policy_id={item['policy_id']} "
        f"clause={item['clause_number']} page={item['page_number']} "
        f"text={item['chunk_text']}"
        for index, item in enumerate(evidence)
    )
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "temperature": 0,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {
                            "role": "user",
                            "content": f"Question: {question}\n\nRetrieved evidence:\n{evidence_text}",
                        },
                    ],
                },
            )
            response.raise_for_status()
            data = response.json()
        return data["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
        raise ApplicationError("LLM answer generation is unavailable", status_code=503) from exc


def answer_question(db: Session, payload: QuestionRequest) -> QuestionResponse:
    """Retrieve evidence and produce a citation-validated response."""
    retrieval = RetrievalRequest(
        query=payload.question,
        insurer=payload.insurer,
        insurance_type=payload.insurance_type,
        top_k=payload.top_k,
    )
    results = search_chunks(db, retrieval)
    if not results:
        return QuestionResponse(
            question=payload.question,
            answer="The available documents do not provide enough relevant evidence.",
            citations=[],
            retrieval_count=0,
            grounded=False,
        )

    citations = [
        Citation(
            policy_id=result.policy_id,
            document_name="",
            clause_number=result.clause_number,
            page_number=result.page_number,
            chunk_id=result.chunk_id,
            relevant_text=result.chunk_text,
        )
        for result in results
    ]
    evidence = [result.model_dump() for result in results]

    try:
        answer = _generate_answer(payload.question, evidence)
        grounded = True
    except ApplicationError as exc:
        answer = (
            "Answer generation is unavailable because no LLM is configured or reachable. "
            "Relevant policy clauses are returned as citations."
        )
        grounded = False

    policy_documents = {
        citation.policy_id: db.get(Policy, citation.policy_id)
        for citation in citations
    }
    for citation in citations:
        policy = policy_documents[citation.policy_id]
        if policy is not None:
            citation.document_name = policy.source_filename or ""
    return QuestionResponse(
        question=payload.question,
        answer=answer,
        citations=citations,
        retrieval_count=len(results),
        grounded=grounded,
    )
