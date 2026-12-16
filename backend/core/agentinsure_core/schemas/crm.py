"""Request and response models for mock CRM endpoints."""

from datetime import datetime

from pydantic import ConfigDict, EmailStr, Field

from agentinsure_core.schemas.base import Schema


class LeadCreate(Schema):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    source: str | None = Field(default=None, max_length=100)
    customer_id: int | None = None
    status: str = Field(default="new", max_length=30)


class LeadUpdate(Schema):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    source: str | None = Field(default=None, max_length=100)
    status: str | None = Field(default=None, max_length=30)

    model_config = ConfigDict(from_attributes=True, extra="forbid")


class LeadRead(Schema):
    id: int
    customer_id: int | None
    full_name: str
    email: str | None
    phone: str | None
    source: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class InteractionCreate(Schema):
    customer_id: int | None = None
    lead_id: int | None = None
    session_id: int | None = None
    channel: str = Field(min_length=1, max_length=30)
    interaction_type: str = Field(min_length=1, max_length=100)
    notes: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)


class InteractionRead(Schema):
    id: int
    customer_id: int | None
    lead_id: int | None
    session_id: int | None
    channel: str
    interaction_type: str
    notes: str | None
    metadata: dict[str, object] = Field(validation_alias="metadata_json")
    created_at: datetime


class CallbackCreate(Schema):
    customer_id: int | None = None
    lead_id: int | None = None
    scheduled_at: datetime
    notes: str | None = None


class CallbackRead(Schema):
    id: int
    customer_id: int | None
    lead_id: int | None
    scheduled_at: datetime
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime


class RenewalCreate(Schema):
    policy_id: int
    due_at: datetime | None = None


class RenewalRead(Schema):
    id: int
    policy_id: int
    customer_id: int
    status: str
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ClaimStatusRead(Schema):
    claim_number: str
    status: str
    description: str | None
    updated_at: datetime
