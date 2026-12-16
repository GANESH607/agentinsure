"""Pydantic schemas for PostgreSQL-backed shared session memory."""

from typing import Any

from pydantic import Field

from agentinsure_core.schemas.base import Schema


class SessionContextData(Schema):
    """Isolated session memory shared across all orchestrated specialist agents."""

    session_key: str = Field(min_length=1, max_length=128)
    session_id: int | None = None
    customer_id: int | None = None
    customer_profile: dict[str, Any] = Field(default_factory=dict)
    conversation_history: list[dict[str, Any]] = Field(default_factory=list)
    previous_questions: list[str] = Field(default_factory=list)
    insurance_preferences: dict[str, Any] = Field(default_factory=dict)
    extracted_attributes: dict[str, Any] = Field(default_factory=dict)
    sentiment: str = "neutral"
    previous_agent_actions: list[dict[str, Any]] = Field(default_factory=list)
