"""Pydantic schemas for the Recommendation Agent."""

from typing import Literal

from pydantic import Field, model_validator

from agentinsure_core.schemas.base import Schema


class RecommendationWeights(Schema):
    """Configurable weights for Score = alpha*Sim + beta*Profile + gamma*Behaviour + delta*Sentiment."""

    alpha: float = Field(default=0.40, ge=0.0, le=1.0, description="Weight for semantic similarity")
    beta: float = Field(default=0.30, ge=0.0, le=1.0, description="Weight for profile compatibility")
    gamma: float = Field(default=0.20, ge=0.0, le=1.0, description="Weight for behaviour signals")
    delta: float = Field(default=0.10, ge=0.0, le=1.0, description="Weight for sentiment alignment")

    @model_validator(mode="after")
    def validate_positive_sum(self) -> "RecommendationWeights":
        total = self.alpha + self.beta + self.gamma + self.delta
        if total <= 0:
            raise ValueError("At least one recommendation weight must be greater than zero")
        return self


class CustomerProfileInput(Schema):
    """Customer profile, behaviour, and sentiment inputs for plan ranking."""

    customer_id: int | None = None
    age: int | None = Field(default=None, ge=0, le=120)
    dependents: int = Field(default=0, ge=0, le=20)
    insurance_requirements: list[str] = Field(default_factory=list)
    insurance_type: str | None = Field(default=None, max_length=50)
    budget: float | None = Field(default=None, ge=0.0)
    viewed_policy_ids: list[int] = Field(default_factory=list)
    previous_interactions: list[str] = Field(default_factory=list)
    sentiment: Literal["positive", "neutral", "negative", "concerned"] = "neutral"
    query: str | None = Field(default=None, max_length=4000)
    insurer: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class ScoreBreakdown(Schema):
    """Individual component scores and weights used for ranking."""

    sim: float = Field(ge=0.0, le=1.0)
    profile: float = Field(ge=0.0, le=1.0)
    behaviour: float = Field(ge=0.0, le=1.0)
    sentiment: float = Field(ge=0.0, le=1.0)
    weights: RecommendationWeights


class SupportingClause(Schema):
    """A retrieved policy clause supporting a recommended plan."""

    chunk_id: int
    policy_id: int
    clause_number: str | None = None
    page_number: int | None = None
    section_title: str | None = None
    relevant_text: str
    similarity_score: float


class RankedPlan(Schema):
    """A single ranked insurance plan with score breakdown and grounded explanation."""

    rank: int = Field(ge=1)
    policy_id: int
    insurer: str | None = None
    product_name: str | None = None
    insurance_type: str | None = None
    overall_score: float = Field(ge=0.0, le=1.0)
    score_breakdown: ScoreBreakdown
    supporting_clauses: list[SupportingClause]
    explanation: str


class RecommendationResponse(Schema):
    """Output contract returned by the Recommendation Agent."""

    query: str
    ranked_plans: list[RankedPlan]
    weights_used: RecommendationWeights
    total_candidates: int
