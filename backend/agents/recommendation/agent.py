"""Recommendation Agent using Stage 2 RAG retrieval and multi-factor ranking."""

from collections import defaultdict
from collections.abc import Callable
import logging

from sqlalchemy.orm import Session

from agentinsure_core.config.settings import settings
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.rag import RetrievalRequest, RetrievalResult
from agents.recommendation.schemas import (
    CustomerProfileInput,
    RankedPlan,
    RecommendationResponse,
    RecommendationWeights,
    ScoreBreakdown,
    SupportingClause,
)
from agents.recommendation.scoring import (
    compute_behaviour_score,
    compute_profile_score,
    compute_sentiment_score,
    compute_sim_score,
    compute_weighted_score,
)
from api.services.retrieval_service import search_chunks

logger = logging.getLogger(__name__)

RetrieverFn = Callable[[Session, RetrievalRequest], list[RetrievalResult]]


class RecommendationAgent:
    """Ranks insurance plans using semantic retrieval, profile, behaviour, and sentiment."""

    def __init__(
        self,
        weights: RecommendationWeights | None = None,
        retriever: RetrieverFn | None = None,
    ) -> None:
        self.weights = weights or RecommendationWeights(
            alpha=settings.rec_alpha,
            beta=settings.rec_beta,
            gamma=settings.rec_gamma,
            delta=settings.rec_delta,
        )
        self._retriever = retriever or search_chunks

    def _build_query(self, profile: CustomerProfileInput) -> str:
        parts: list[str] = []
        if profile.query and profile.query.strip():
            parts.append(profile.query.strip())
        if profile.insurance_type:
            parts.append(f"{profile.insurance_type} insurance policy")
        if profile.insurance_requirements:
            parts.extend(req.strip() for req in profile.insurance_requirements if req.strip())
        if profile.dependents > 0:
            parts.append("family floater dependents")
        query = " ".join(parts).strip()
        if not query:
            raise ApplicationError(
                "At least one of query, insurance_type, or insurance_requirements is required",
                status_code=422,
            )
        return query

    def recommend(
        self,
        db: Session,
        profile: CustomerProfileInput,
        weights: RecommendationWeights | None = None,
    ) -> RecommendationResponse:
        """Retrieve relevant policy clauses and rank candidate insurance plans."""
        active_weights = weights or self.weights
        query = self._build_query(profile)
        logger.info(
            "RecommendationAgent running query=%r customer_id=%s top_k=%d",
            query,
            profile.customer_id,
            profile.top_k,
        )

        retrieval_request = RetrievalRequest(
            query=query,
            insurer=profile.insurer,
            insurance_type=profile.insurance_type,
            top_k=min(50, max(profile.top_k * 4, 10)),
        )
        try:
            chunks = self._retriever(db, retrieval_request)
        except ApplicationError:
            raise
        except Exception as exc:
            logger.exception("RecommendationAgent retrieval failed")
            raise ApplicationError("Policy retrieval failed during recommendation", status_code=503) from exc

        if not chunks:
            return RecommendationResponse(
                query=query,
                ranked_plans=[],
                weights_used=active_weights,
                total_candidates=0,
            )

        grouped: dict[int, list[RetrievalResult]] = defaultdict(list)
        for chunk in chunks:
            grouped[chunk.policy_id].append(chunk)

        scored_plans: list[RankedPlan] = []
        for policy_id, policy_chunks in grouped.items():
            policy_chunks.sort(key=lambda c: c.similarity_score, reverse=True)
            lead = policy_chunks[0]
            combined_text = " ".join(c.chunk_text for c in policy_chunks)

            sim_score = compute_sim_score(policy_chunks)
            profile_score, profile_reasons = compute_profile_score(
                profile, lead.insurance_type, combined_text
            )
            behaviour_score, behaviour_reasons = compute_behaviour_score(
                profile, policy_id, combined_text
            )
            sentiment_score, sentiment_reasons = compute_sentiment_score(
                profile.sentiment, combined_text
            )
            overall = compute_weighted_score(
                sim_score,
                profile_score,
                behaviour_score,
                sentiment_score,
                active_weights,
            )

            supporting = [
                SupportingClause(
                    chunk_id=c.chunk_id,
                    policy_id=c.policy_id,
                    clause_number=c.clause_number,
                    page_number=c.page_number,
                    section_title=c.section_title,
                    relevant_text=c.chunk_text,
                    similarity_score=c.similarity_score,
                )
                for c in policy_chunks[:3]
            ]
            clause_refs = ", ".join(
                f"Clause {c.clause_number} (p.{c.page_number})"
                if c.clause_number
                else f"Chunk {c.chunk_id}"
                for c in supporting
            )
            all_reasons = profile_reasons + behaviour_reasons + sentiment_reasons
            explanation = (
                f"Ranked with overall score {overall:.3f} based on retrieved clauses "
                f"[{clause_refs}]: {'; '.join(all_reasons)}."
            )

            scored_plans.append(
                RankedPlan(
                    rank=1,
                    policy_id=policy_id,
                    insurer=lead.insurer,
                    product_name=lead.product_name,
                    insurance_type=lead.insurance_type,
                    overall_score=overall,
                    score_breakdown=ScoreBreakdown(
                        sim=sim_score,
                        profile=profile_score,
                        behaviour=behaviour_score,
                        sentiment=sentiment_score,
                        weights=active_weights,
                    ),
                    supporting_clauses=supporting,
                    explanation=explanation,
                )
            )

        scored_plans.sort(key=lambda plan: plan.overall_score, reverse=True)
        top_plans = scored_plans[: profile.top_k]
        for idx, plan in enumerate(top_plans, start=1):
            plan.rank = idx

        return RecommendationResponse(
            query=query,
            ranked_plans=top_plans,
            weights_used=active_weights,
            total_candidates=len(grouped),
        )
