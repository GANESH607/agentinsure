"""Intent classification and insurance attribute extraction."""

import re

from agents.voice.schemas import CustomerIntent, ExtractedAttributes

_INTENT_KEYWORDS: list[tuple[CustomerIntent, tuple[str, ...]]] = [
    ("claim_status", ("claim status", "my claim", "claim number", "track claim", "claim")),
    ("renewal_request", ("renew", "renewal", "extend policy", "expiring")),
    ("callback_request", ("callback", "call me", "call back", "speak to agent", "schedule a call")),
    ("recommendation_request", ("recommend", "suggest", "best plan", "which plan", "compare plans", "looking for", "quote", "requesting health", "need health")),
    ("policy_inquiry", ("waiting period", "coverage", "exclusion", "deductible", "maternity", "hospitalization", "clause", "term life", "health")),
    ("greeting", ("hello", "hi", "hey", "good morning", "good evening")),
]


def classify_intent(text: str) -> CustomerIntent:
    """Classify customer intent from English text."""
    lower = text.lower().strip()
    if not lower:
        return "unknown"
    for intent, keywords in _INTENT_KEYWORDS:
        if any(keyword in lower for keyword in keywords):
            return intent
    return "unknown"


def extract_attributes(text: str) -> ExtractedAttributes:
    """Extract age, dependents, budget, insurance requirement, and intent."""
    lower = text.lower()
    intent = classify_intent(text)

    age: int | None = None
    age_match = re.search(
        r"(?:\bi\s*am\s*|\bi'm\s*|\bage\s*(?:is|:)?\s*)(\d{1,3})\b|\b(\d{1,3})\s*(?:years?\s*old|yo)\b",
        lower,
    )
    if age_match:
        raw_age = int(age_match.group(1) or age_match.group(2))
        if 0 <= raw_age <= 120:
            age = raw_age

    dependents: int | None = None
    dep_match = re.search(
        r"\b(\d{1,2})\s*(?:dependents?|children|kids|family members?)\b",
        lower,
    )
    if dep_match:
        dependents = int(dep_match.group(1))
    else:
        word_to_num = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
        fam_match = re.search(r"\bfamily\s+of\s+(\d{1,2}|two|three|four|five|six)\b", lower)
        if fam_match:
            raw_fam = fam_match.group(1)
            total_members = int(raw_fam) if raw_fam.isdigit() else word_to_num[raw_fam]
            dependents = max(0, total_members - 1)
        elif "no dependents" in lower or "single" in lower:
            dependents = 0

    budget: float | None = None
    budget_match = re.search(
        r"(?:budget|spend|pay|under|max(?:imum)?|up to)\s*(?:of|is|:)?\s*(?:rs\.?|inr|\$|usd)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k)?",
        lower,
    )
    if budget_match:
        val = float(budget_match.group(1).replace(",", ""))
        if budget_match.group(2) == "k":
            val *= 1000.0
        budget = val

    requirement: str | None = None
    if "health" in lower or "medical" in lower or "hospital" in lower or "family floater" in lower:
        requirement = "health"
    elif "term life" in lower or "term insurance" in lower or "life insurance" in lower:
        requirement = "term_life"
    elif "maternity" in lower:
        requirement = "health - maternity"

    return ExtractedAttributes(
        age=age,
        dependents=dependents,
        budget=budget,
        insurance_requirement=requirement,
        customer_intent=intent,
    )
