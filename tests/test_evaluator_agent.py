"""Unit tests for the Stage 3 Evaluator Agent."""

from agents.evaluator import (
    SAFE_FALLBACK_RESPONSE,
    EvaluationRequest,
    EvaluatorAgent,
    EvidenceChunk,
)


def test_evaluator_accepts_grounded_answer():
    chunks = [
        EvidenceChunk(
            chunk_id=1,
            policy_id=10,
            clause_number="4.2",
            page_number=7,
            text="Pre-existing diseases have a waiting period of 24 months from policy inception.",
        )
    ]
    agent = EvaluatorAgent()
    result = agent.evaluate(
        EvaluationRequest(
            answer="Pre-existing diseases have a waiting period of 24 months from policy inception.",
            retrieved_chunks=chunks,
        )
    )
    assert result.is_grounded is True
    assert result.action == "accept"
    assert result.unsupported_claims == []
    assert result.support_ratio == 1.0


def test_evaluator_rejects_fabricated_numbers_and_requests_regeneration():
    chunks = [
        EvidenceChunk(
            chunk_id=1,
            policy_id=10,
            clause_number="4.2",
            page_number=7,
            text="Pre-existing diseases have a waiting period of 24 months from policy inception.",
        )
    ]
    agent = EvaluatorAgent()
    result = agent.evaluate(
        EvaluationRequest(
            answer="Pre-existing diseases have a waiting period of 6 months from policy inception.",
            retrieved_chunks=chunks,
            attempt=1,
            max_retries=2,
        )
    )
    assert result.is_grounded is False
    assert result.action == "regenerate"
    assert len(result.unsupported_claims) == 1


def test_evaluator_retry_succeeds_or_falls_back():
    chunks = [
        EvidenceChunk(
            chunk_id=1,
            policy_id=10,
            clause_number="3.1",
            page_number=4,
            text="Cashless hospitalization is available at network hospitals after 30 days.",
        )
    ]
    agent = EvaluatorAgent()

    # Case 1: regeneration fixes the answer on retry
    res_ok = agent.evaluate_with_retry(
        question="When is cashless hospitalization available?",
        initial_answer="Cashless hospitalization is available immediately with zero waiting period.",
        retrieved_chunks=chunks,
        regenerate_fn=lambda q, fb: "Cashless hospitalization is available at network hospitals after 30 days.",
        max_retries=2,
    )
    assert res_ok.is_grounded is True
    assert res_ok.action == "accept"

    # Case 2: regeneration stays unsupported -> safe fallback after retry limit
    res_fallback = agent.evaluate_with_retry(
        question="When is cashless hospitalization available?",
        initial_answer="Cashless hospitalization covers 100% of dental implants after 1 day.",
        retrieved_chunks=chunks,
        regenerate_fn=lambda q, fb: "Dental implants are covered 100% after 1 day.",
        max_retries=1,
    )
    assert res_fallback.is_grounded is False
    assert res_fallback.action == "fallback"
    assert res_fallback.final_answer == SAFE_FALLBACK_RESPONSE
