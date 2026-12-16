"""Independent grounding evaluator for generated insurance answers."""

from collections.abc import Callable
import logging
import re

from agentinsure_core.config.settings import settings
from agentinsure_core.errors import ApplicationError
from agents.evaluator.schemas import (
    ClaimVerification,
    EvaluationRequest,
    EvaluationResult,
    EvidenceChunk,
)

logger = logging.getLogger(__name__)

SAFE_FALLBACK_RESPONSE = (
    "I cannot verify all details of that answer from the retrieved policy documents. "
    "Sufficient verified policy information is unavailable to answer reliably; please "
    "consult the policy wording or request a human specialist."
)

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
        "in", "is", "it", "its", "of", "on", "or", "that", "the", "this", "to", "under",
        "was", "were", "will", "with", "policy", "plan", "insurance", "coverage",
    }
)

_META_INSUFFICIENT_PATTERNS = (
    "available documents do not provide",
    "insufficient information",
    "not enough information",
    "cannot verify",
)


def _tokenize_content(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if len(t) > 2 and t not in _STOPWORDS}


def _extract_numbers(text: str) -> set[str]:
    return {m.replace(",", "") for m in re.findall(r"\b\d[\d,]*(?:\.\d+)?%?\b", text)}


class EvaluatorAgent:
    """Checks factual claims in a generated answer against retrieved policy chunks."""

    def __init__(self, min_token_overlap: float | None = None) -> None:
        overlap = settings.evaluator_min_overlap if min_token_overlap is None else min_token_overlap
        if not 0.0 < overlap <= 1.0:
            raise ApplicationError("min_token_overlap must be in (0, 1]", status_code=422)
        self.min_token_overlap = overlap

    def extract_claims(self, answer: str) -> list[str]:
        """Split an answer into candidate factual claims."""
        cleaned = answer.strip()
        if not cleaned:
            return []
        # Remove inline citation tags like [Source 1] before claim splitting.
        cleaned = re.sub(r"\[[^\]]+\]", "", cleaned)
        raw_sentences = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
        claims: list[str] = []
        for sentence in raw_sentences:
            s = sentence.strip(" -•\t\r\n")
            if len(s) < 12:
                continue
            s_lower = s.lower()
            if any(pat in s_lower for pat in _META_INSUFFICIENT_PATTERNS):
                continue
            claims.append(s)
        return claims

    def verify_claim(
        self, claim: str, chunks: list[EvidenceChunk]
    ) -> ClaimVerification:
        """Verify whether a single factual claim is supported by retrieved chunks."""
        if not chunks:
            return ClaimVerification(
                claim=claim,
                supported=False,
                confidence=0.0,
                reason="No retrieved policy chunks provided as evidence",
            )

        claim_tokens = _tokenize_content(claim)
        claim_numbers = _extract_numbers(claim)

        best_overlap = 0.0
        best_chunk: EvidenceChunk | None = None
        supporting_chunk_ids: list[int] = []
        supporting_clauses: list[str] = []

        for chunk in chunks:
            chunk_tokens = _tokenize_content(chunk.text)
            chunk_numbers = _extract_numbers(chunk.text)

            # All numeric figures asserted in the claim must exist in the supporting chunk.
            numbers_ok = claim_numbers.issubset(chunk_numbers)
            overlap = (
                len(claim_tokens & chunk_tokens) / len(claim_tokens)
                if claim_tokens
                else 0.0
            )
            if overlap > best_overlap:
                best_overlap = overlap
                best_chunk = chunk

            if numbers_ok and overlap >= self.min_token_overlap:
                if chunk.chunk_id is not None:
                    supporting_chunk_ids.append(chunk.chunk_id)
                if chunk.clause_number:
                    supporting_clauses.append(chunk.clause_number)

        if supporting_chunk_ids or (
            best_chunk is not None
            and claim_numbers.issubset(_extract_numbers(best_chunk.text))
            and best_overlap >= self.min_token_overlap
        ):
            return ClaimVerification(
                claim=claim,
                supported=True,
                supporting_chunk_ids=supporting_chunk_ids,
                supporting_clauses=supporting_clauses,
                confidence=round(min(1.0, best_overlap), 4),
                reason="Claim aligns with retrieved policy evidence",
            )

        if claim_numbers and best_chunk is not None and not claim_numbers.issubset(
            _extract_numbers(best_chunk.text)
        ):
            reason = f"Numeric values {sorted(claim_numbers)} are not supported by retrieved chunks"
        else:
            reason = (
                f"Insufficient lexical/semantic overlap with retrieved chunks "
                f"(best={best_overlap:.2f} < {self.min_token_overlap:.2f})"
            )

        return ClaimVerification(
            claim=claim,
            supported=False,
            confidence=round(best_overlap, 4),
            reason=reason,
        )

    def evaluate(self, request: EvaluationRequest) -> EvaluationResult:
        """Evaluate all factual claims in an answer and decide accept/regenerate/fallback."""
        logger.info(
            "EvaluatorAgent evaluating attempt=%d/%d chunks=%d",
            request.attempt,
            request.max_retries + 1,
            len(request.retrieved_chunks),
        )
        claims_text = self.extract_claims(request.answer)
        if not claims_text:
            # Pure abstention / no factual assertions made.
            is_abstention = any(
                pat in request.answer.lower() for pat in _META_INSUFFICIENT_PATTERNS
            )
            if is_abstention:
                return EvaluationResult(
                    is_grounded=True,
                    action="accept",
                    claims=[],
                    supported_claims=[],
                    unsupported_claims=[],
                    support_ratio=1.0,
                    attempt=request.attempt,
                    max_retries=request.max_retries,
                    feedback="Answer appropriately abstains due to insufficient evidence.",
                    final_answer=request.answer,
                )

        verifications = [
            self.verify_claim(claim, request.retrieved_chunks) for claim in claims_text
        ]
        supported = [v.claim for v in verifications if v.supported]
        unsupported = [v.claim for v in verifications if not v.supported]
        total = len(verifications)
        support_ratio = round(len(supported) / total, 4) if total > 0 else 0.0

        if total > 0 and not unsupported:
            return EvaluationResult(
                is_grounded=True,
                action="accept",
                claims=verifications,
                supported_claims=supported,
                unsupported_claims=[],
                support_ratio=1.0,
                attempt=request.attempt,
                max_retries=request.max_retries,
                feedback="All factual claims are supported by retrieved policy clauses.",
                final_answer=request.answer,
            )

        feedback = (
            "Unsupported claims detected: " + "; ".join(unsupported)
            if unsupported
            else "No verifiable grounded claims found in answer."
        )

        if request.attempt <= request.max_retries:
            return EvaluationResult(
                is_grounded=False,
                action="regenerate",
                claims=verifications,
                supported_claims=supported,
                unsupported_claims=unsupported,
                support_ratio=support_ratio,
                attempt=request.attempt,
                max_retries=request.max_retries,
                feedback=feedback,
                final_answer=request.answer,
            )

        return EvaluationResult(
            is_grounded=False,
            action="fallback",
            claims=verifications,
            supported_claims=supported,
            unsupported_claims=unsupported,
            support_ratio=support_ratio,
            attempt=request.attempt,
            max_retries=request.max_retries,
            feedback=f"Retry limit exceeded ({request.max_retries}). Returning safe fallback.",
            final_answer=SAFE_FALLBACK_RESPONSE,
        )

    def evaluate_with_retry(
        self,
        question: str,
        initial_answer: str,
        retrieved_chunks: list[EvidenceChunk],
        regenerate_fn: Callable[[str, str], str] | None = None,
        max_retries: int = 2,
    ) -> EvaluationResult:
        """Evaluate an answer and optionally regenerate until grounded or retry limit reached."""
        current_answer = initial_answer
        for attempt in range(1, max_retries + 2):
            result = self.evaluate(
                EvaluationRequest(
                    question=question,
                    answer=current_answer,
                    retrieved_chunks=retrieved_chunks,
                    attempt=attempt,
                    max_retries=max_retries,
                )
            )
            if result.action == "accept" or result.action == "fallback":
                return result
            if regenerate_fn is None:
                # Cannot regenerate without callback; if retries remain, return reject/fallback cleanly.
                if attempt > max_retries:
                    return result
                continue
            current_answer = regenerate_fn(question, result.feedback)

        return result
