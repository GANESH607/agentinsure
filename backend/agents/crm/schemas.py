"""Pydantic input and output schemas for the CRM and Workflow Agent."""

from datetime import datetime
from typing import Any, Literal

from pydantic import EmailStr, Field

from agentinsure_core.schemas.base import Schema

CRMActionType = Literal[
    "log_interaction",
    "upsert_lead",
    "schedule_callback",
    "trigger_renewal",
    "claim_status",
]


class LogInteractionInput(Schema):
    customer_id: int | None = None
    lead_id: int | None = None
    session_id: int | None = None
    channel: str = Field(min_length=1, max_length=30)
    interaction_type: str = Field(min_length=1, max_length=100)
    notes: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpsertLeadInput(Schema):
    lead_id: int | None = None
    customer_id: int | None = None
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    source: str | None = Field(default="assistant", max_length=100)
    status: str = Field(default="new", max_length=30)


class ScheduleCallbackInput(Schema):
    customer_id: int | None = None
    lead_id: int | None = None
    scheduled_at: datetime
    notes: str | None = None
    customer_requested: bool = False
    workflow_validated: bool = False


class TriggerRenewalInput(Schema):
    policy_id: int = Field(gt=0)
    due_at: datetime | None = None
    customer_requested: bool = False
    workflow_validated: bool = False


class ClaimStatusInput(Schema):
    claim_number: str = Field(min_length=1, max_length=100)


class CRMActionResult(Schema):
    """Structured outcome returned by any CRM tool or agent dispatch."""

    action: CRMActionType
    success: bool
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
