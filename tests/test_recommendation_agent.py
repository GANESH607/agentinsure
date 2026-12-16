"""Unit tests for the Stage 3 Recommendation Agent."""

import pytest

from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.rag import RetrievalRequest, RetrievalResult
from agents.recommendation import (
    CustomerProfileInput,
    RecommendationAgent,
    RecommendationWeights,
)
from tests.conftest import TestSessionLocal


def _mock_retriever(db, request: RetrievalRequest) -> list[RetrievalResult]:
    return [
        RetrievalResult(
            chunk_id=101,
            policy_id=1,
            insurer="Acme Health",
            product_name="Acme Family Care",
            insurance_type="health",
            section_title="Coverage",
            clause_number="2.1",
            page_number=3,
            chunk_text=(
                "Family floater health coverage for adults aged 18 to 65 years and dependents "
                "including spouse and children. Hospitalization and maternity benefits apply."
            ),
            similarity_score=0.88,
        ),
        RetrievalResult(
            chunk_id=102,
            policy_id=2,
            insurer="Shield Life",
            product_name="Shield Term Basic",
            insurance_type="term_life",
            section_title="Eligibility",
            clause_number="1.4",
            page_number=2,
            chunk_text="Individual term life cover for single applicants.",
            similarity_score=0.72,
        ),
    ]


def test_recommendation_ranks_plans_with_breakdown_and_clauses():
    agent = RecommendationAgent(
        weights=RecommendationWeights(alpha=0.4, beta=0.3, gamma=0.2, delta=0.1),
        retriever=_mock_retriever,
    )
    profile = CustomerProfileInput(
        customer_id=10,
        age=32,
        dependents=2,
        insurance_type="health",
        insurance_requirements=["hospitalization", "maternity"],
        budget=15000.0,
        viewed_policy_ids=[1],
        previous_interactions=["asked about family floater maternity"],
        sentiment="concerned",
        query="best family health plan",
    )
    with TestSessionLocal() as db:
        response = agent.recommend(db, profile)

    assert response.total_candidates == 2
    assert len(response.ranked_plans) == 2
    top = response.ranked_plans[0]
    assert top.rank == 1
    assert top.policy_id == 1
    assert 0.0 <= top.overall_score <= 1.0
    assert top.score_breakdown.sim > 0.8
    assert top.score_breakdown.behaviour > 0.5
    assert len(top.supporting_clauses) == 1
    assert top.supporting_clauses[0].clause_number == "2.1"
    assert "Clause 2.1" in top.explanation


def test_recommendation_weights_are_configurable():
    weights = RecommendationWeights(alpha=0.1, beta=0.7, gamma=0.1, delta=0.1)
    agent = RecommendationAgent(weights=weights, retriever=_mock_retriever)
    profile = CustomerProfileInput(insurance_type="health", query="health plan")
    with TestSessionLocal() as db:
        response = agent.recommend(db, profile)

    assert response.weights_used.beta == 0.7
    assert response.ranked_plans[0].score_breakdown.weights.beta == 0.7


def test_recommendation_requires_query_or_requirements():
    agent = RecommendationAgent(retriever=_mock_retriever)
    with TestSessionLocal() as db:
        with pytest.raises(ApplicationError):
            agent.recommend(db, CustomerProfileInput())
