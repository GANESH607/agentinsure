"""Pydantic input/output schemas for the Stage 4 LangGraph ReAct Orchestrator."""

from typing import Any, Literal

from pydantic import Field

from agentinsure_core.schemas.base import Schema
from agents.evaluator.schemas import ClaimVerification
from agents.memory.schemas import SessionContextData
from agents.recommendation.schemas import RankedPlan, SupportingClause
from agents.voice.schemas import CustomerIntent, ExtractedAttributes

SupportedOrchestratorIntent = Literal[
    "policy_query",
    "recommendation",
    "quote_request",
    "renewal_request",
    "callback_request",
    "claim_status",
    "greeting",
    "unknown",
]


class ToolExecutionTrace(Schema):
    """Concise non-sensitive trace of a single tool invocation."""

    step: int
    tool_name: str
    status: Literal["success", "error", "rejected"]
    input_summary: dict[str, Any] = Field(default_factory=dict)
    output_summary: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    error: str | None = None


class OrchestratorRequest(Schema):
    """Input contract for the LangGraph ReAct Orchestrator (text or voice audio)."""

    session_key: str = Field(default="default", min_length=1, max_length=128)
    customer_id: int | None = None
    text: str | None = None
    audio_path: str | None = None
    audio_bytes: bytes | None = None
    language: str = Field(default="en", min_length=2, max_length=10)
    synthesize_speech: bool = False
    tts_output_path: str | None = None
    insurer: str | None = None
    insurance_type: str | None = None
    sentiment: Literal["positive", "neutral", "negative", "concerned"] | None = None
    customer_profile: dict[str, Any] = Field(default_factory=dict)
    crm_details: dict[str, Any] = Field(default_factory=dict)
    max_steps: int | None = Field(default=None, ge=1, le=20)
    max_retries: int | None = Field(default=None, ge=0, le=5)
    timeout_seconds: float | None = Field(default=None, gt=0.0, le=120.0)


class OrchestratorResponse(Schema):
    """Structured output returned after ReAct orchestration, evaluation, and memory persistence."""

    session_key: str
    session_id: int | None = None
    input_mode: Literal["text", "audio"]
    transcript: str
    intent: SupportedOrchestratorIntent
    voice_intent: CustomerIntent
    extracted_attributes: ExtractedAttributes
    answer: str
    grounded: bool
    evaluation_action: Literal["accept", "reject", "regenerate", "fallback", "not_applicable"]
    claims: list[ClaimVerification] = Field(default_factory=list)
    recommendations: list[RankedPlan] = Field(default_factory=list)
    supporting_clauses: list[SupportingClause] = Field(default_factory=list)
    crm_actions: list[dict[str, Any]] = Field(default_factory=list)
    session_context: SessionContextData
    traces: list[ToolExecutionTrace] = Field(default_factory=list)
    tts_audio_path: str | None = None
    steps_used: int = 0
    fallback_triggered: bool = False
