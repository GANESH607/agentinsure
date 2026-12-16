"""Database-backed mock CRM operations."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentinsure_core.database.models import (
    Callback,
    Claim,
    Interaction,
    Lead,
    Policy,
    Renewal,
)
from agentinsure_core.schemas.crm import (
    CallbackCreate,
    InteractionCreate,
    LeadCreate,
    LeadUpdate,
    RenewalCreate,
)


def create_lead(db: Session, payload: LeadCreate) -> Lead:
    """Persist a CRM lead."""
    lead = Lead(**payload.model_dump())
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


def update_lead(db: Session, lead_id: int, payload: LeadUpdate) -> Lead | None:
    """Apply only supplied fields to an existing lead."""
    lead = db.get(Lead, lead_id)
    if lead is None:
        return None
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, field, value)
    db.commit()
    db.refresh(lead)
    return lead


def create_interaction(db: Session, payload: InteractionCreate) -> Interaction:
    """Persist an interaction event."""
    values = payload.model_dump()
    values["metadata_json"] = values.pop("metadata")
    interaction = Interaction(**values)
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction


def create_callback(db: Session, payload: CallbackCreate) -> Callback:
    """Schedule a callback record."""
    callback = Callback(**payload.model_dump())
    db.add(callback)
    db.commit()
    db.refresh(callback)
    return callback


def create_renewal(db: Session, payload: RenewalCreate) -> Renewal | None:
    """Start a renewal workflow for an existing policy."""
    policy = db.scalar(select(Policy).where(Policy.id == payload.policy_id))
    if policy is None:
        return None
    renewal = Renewal(
        policy_id=policy.id,
        customer_id=policy.customer_id,
        due_at=payload.due_at,
        status="initiated",
    )
    db.add(renewal)
    db.commit()
    db.refresh(renewal)
    return renewal


def get_claim_status(db: Session, claim_number: str) -> Claim | None:
    """Look up a claim by its public reference."""
    return db.scalar(select(Claim).where(Claim.claim_number == claim_number))
