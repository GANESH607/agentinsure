"""Pydantic schemas for the Grounding Evaluator Agent."""

from typing import Literal

from pydantic import Field

from agentinsure_core.schemas.base import Schema
from agentinsure_core.schemas.rag import RetrievalResult


class EvidenceChunk(Schema):
    """A retrieved policy chunk used as grounding evidence."""

    chunk_id: int | None = None
    policy_id: int | None = None
    clause_number: str | None = None
    page_number: int | None = None
    text: str = Field(min_length=1)

    @classmethod
    def from_retrieval_result(cls, result: RetrievalResult) -> "EvidenceChunk":
        return cls(
            chunk_id=result.chunk_id,
            policy_id=result.policy_id,
            clause_number=result.clause_number,
            page_number=result.page_number,
            text=result.chunk_text,
        )


class ClaimVerification(Schema):
    """Verification outcome for a single extracted factual claim."""

    claim: str
    supported: bool
    supporting_chunk_ids: list[int] = Field(default_factory=list)
    supporting_clauses: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str


class EvaluationRequest(Schema):
    """Input contract for evaluating a generated answer against retrieved chunks."""

    answer: str = Field(min_length=1)
    retrieved_chunks: list[EvidenceChunk] = Field(default_factory=list)
    question: str | None = None
    attempt: int = Field(default=1, ge=1)
    max_retries: int = Field(default=2, ge=0)


class EvaluationResult(Schema):
    """Structured grounding evaluation result."""

    is_grounded: bool
    action: Literal["accept", "reject", "regenerate", "fallback"]
    claims: list[ClaimVerification]
    supported_claims: list[str]
    unsupported_claims: list[str]
    support_ratio: float = Field(ge=0.0, le=1.0)
    attempt: int
    max_retries: int
    feedback: str
    final_answer: str
