"""Scoring functions for personalised insurance plan ranking."""

import re

from agentinsure_core.schemas.rag import RetrievalResult
from agents.recommendation.schemas import CustomerProfileInput, RecommendationWeights


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, round(value, 4)))


def compute_sim_score(chunks: list[RetrievalResult]) -> float:
    """Compute normalized semantic similarity from retrieved policy chunks."""
    if not chunks:
        return 0.0
    max_sim = max(chunk.similarity_score for chunk in chunks)
    avg_sim = sum(chunk.similarity_score for chunk in chunks) / len(chunks)
    # Blend peak clause match with overall policy clause relevance.
    return _clamp(0.7 * max_sim + 0.3 * avg_sim)


def compute_profile_score(
    profile: CustomerProfileInput,
    policy_type: str | None,
    combined_text: str,
) -> tuple[float, list[str]]:
    """Score customer profile compatibility using only observed metadata and clauses."""
    text_lower = combined_text.lower()
    subscores: list[float] = []
    reasons: list[str] = []

    if profile.insurance_type:
        if policy_type and policy_type.lower() == profile.insurance_type.lower():
            subscores.append(1.0)
            reasons.append(f"matches requested {profile.insurance_type} insurance type")
        else:
            subscores.append(0.1)

    if profile.insurance_requirements:
        matched = [
            req for req in profile.insurance_requirements if req.strip().lower() in text_lower
        ]
        ratio = len(matched) / len(profile.insurance_requirements)
        subscores.append(ratio)
        if matched:
            reasons.append(f"covers requirements: {', '.join(matched)}")

    if profile.dependents > 0:
        family_terms = ("family", "floater", "dependent", "spouse", "child", "children")
        if any(term in text_lower for term in family_terms):
            subscores.append(1.0)
            reasons.append(f"references family/dependent coverage for {profile.dependents} dependents")
        else:
            subscores.append(0.35)

    if profile.age is not None:
        age_terms = ("age", "entry age", "senior", "adult", "years")
        if any(term in text_lower for term in age_terms):
            subscores.append(0.85)
            reasons.append(f"includes explicit age eligibility language (age {profile.age})")
        else:
            subscores.append(0.5)

    if profile.budget is not None:
        # Only match explicit monetary/premium figures if present in retrieved text; never invent.
        money_matches = re.findall(r"(?:rs\.?|inr|\$|usd)?\s*(\d[\d,]*)", text_lower)
        numeric_values = [
            float(m.replace(",", "")) for m in money_matches if m.replace(",", "").isdigit()
        ]
        if numeric_values and any(val <= profile.budget for val in numeric_values):
            subscores.append(0.9)
            reasons.append("contains cost/limit terms within stated budget")
        elif "premium" in text_lower or "sum insured" in text_lower or "deductible" in text_lower:
            subscores.append(0.6)
            reasons.append("mentions premium or cost-sharing terms")
        else:
            subscores.append(0.4)

    if not subscores:
        return 0.5, ["baseline profile compatibility"]

    return _clamp(sum(subscores) / len(subscores)), reasons


def compute_behaviour_score(
    profile: CustomerProfileInput,
    policy_id: int,
    combined_text: str,
) -> tuple[float, list[str]]:
    """Score alignment with previously viewed policies and prior interaction signals."""
    score = 0.25
    reasons: list[str] = []

    if policy_id in profile.viewed_policy_ids:
        score += 0.45
        reasons.append("previously viewed by customer")

    if profile.previous_interactions:
        text_lower = combined_text.lower()
        tokens = {
            token
            for interaction in profile.previous_interactions
            for token in re.findall(r"[a-z]{4,}", interaction.lower())
        }
        if tokens:
            hits = sum(1 for token in tokens if token in text_lower)
            overlap = min(1.0, hits / max(1, min(len(tokens), 6)))
            score += 0.30 * overlap
            if hits > 0:
                reasons.append("aligns with prior interaction topics")

    if not reasons:
        reasons.append("no prior viewing or interaction match")

    return _clamp(score), reasons


def compute_sentiment_score(
    sentiment: str,
    combined_text: str,
) -> tuple[float, list[str]]:
    """Score how well policy clauses address the customer's current sentiment."""
    text_lower = combined_text.lower()
    normalized = sentiment.lower().strip()

    if normalized in {"negative", "concerned"}:
        reassurance_terms = (
            "cashless",
            "claim",
            "waiting period",
            "grace period",
            "support",
            "grievance",
            "no claim",
            "coverage",
        )
        hits = sum(1 for term in reassurance_terms if term in text_lower)
        score = _clamp(0.35 + 0.15 * min(hits, 4))
        reason = (
            "highlights clear claim/waiting-period terms for concerned customer"
            if hits > 0
            else "standard clarity for concerned customer"
        )
        return score, [reason]

    if normalized == "positive":
        benefit_terms = ("benefit", "cover", "wellness", "bonus", "renewal", "hospitalization")
        hits = sum(1 for term in benefit_terms if term in text_lower)
        score = _clamp(0.45 + 0.12 * min(hits, 4))
        return score, ["aligns with positive exploratory intent"]

    return 0.5, ["neutral sentiment alignment"]


def compute_weighted_score(
    sim: float,
    profile: float,
    behaviour: float,
    sentiment: float,
    weights: RecommendationWeights,
) -> float:
    """Calculate Score = alpha*Sim + beta*Profile + gamma*Behaviour + delta*Sentiment."""
    total_weight = weights.alpha + weights.beta + weights.gamma + weights.delta
    raw = (
        weights.alpha * sim
        + weights.beta * profile
        + weights.gamma * behaviour
        + weights.delta * sentiment
    )
    return _clamp(raw / total_weight)
