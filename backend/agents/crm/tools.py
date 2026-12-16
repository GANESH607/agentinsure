"""Validated CRM tool functions reusing Stage 1 mock CRM services."""

from datetime import datetime, timezone
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentinsure_core.database.models import Lead, Policy
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.crm import (
    CallbackCreate,
    CallbackRead,
    ClaimStatusRead,
    InteractionCreate,
    InteractionRead,
    LeadCreate,
    LeadRead,
    LeadUpdate,
    RenewalCreate,
    RenewalRead,
)
from agents.crm.schemas import (
    CRMActionResult,
    ClaimStatusInput,
    LogInteractionInput,
    ScheduleCallbackInput,
    TriggerRenewalInput,
    UpsertLeadInput,
)
from crm_mock.services import (
    create_callback,
    create_interaction,
    create_lead,
    create_renewal,
    get_claim_status,
    update_lead,
)

logger = logging.getLogger(__name__)


def crm_log_interaction(db: Session, payload: LogInteractionInput) -> CRMActionResult:
    """Validate and persist a customer or lead interaction."""
    if payload.customer_id is None and payload.lead_id is None and payload.session_id is None:
        raise ApplicationError(
            "Interaction requires at least one of customer_id, lead_id, or session_id",
            status_code=422,
        )
    record = create_interaction(
        db,
        InteractionCreate(
            customer_id=payload.customer_id,
            lead_id=payload.lead_id,
            session_id=payload.session_id,
            channel=payload.channel,
            interaction_type=payload.interaction_type,
            notes=payload.notes,
            metadata=payload.metadata,
        ),
    )
    data = InteractionRead.model_validate(record).model_dump(mode="json")
    logger.info("Logged CRM interaction id=%s type=%s", record.id, record.interaction_type)
    return CRMActionResult(
        action="log_interaction",
        success=True,
        message="Interaction logged successfully.",
        data=data,
    )


def crm_upsert_lead(db: Session, payload: UpsertLeadInput) -> CRMActionResult:
    """Create a new lead or update an existing lead matched by ID, email, or phone."""
    existing: Lead | None = None
    if payload.lead_id is not None:
        existing = db.get(Lead, payload.lead_id)
        if existing is None:
            raise ApplicationError(f"Lead {payload.lead_id} not found", status_code=404)
    elif payload.email:
        existing = db.scalar(select(Lead).where(Lead.email == str(payload.email)))
    elif payload.phone:
        existing = db.scalar(select(Lead).where(Lead.phone == payload.phone))

    if existing is not None:
        updated = update_lead(
            db,
            existing.id,
            LeadUpdate(
                full_name=payload.full_name,
                email=payload.email,
                phone=payload.phone,
                source=payload.source,
                status=payload.status,
            ),
        )
        data = LeadRead.model_validate(updated).model_dump(mode="json")
        logger.info("Updated CRM lead id=%s", existing.id)
        return CRMActionResult(
            action="upsert_lead",
            success=True,
            message=f"Updated existing lead {existing.id}.",
            data=data,
        )

    created = create_lead(
        db,
        LeadCreate(
            customer_id=payload.customer_id,
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            source=payload.source,
            status=payload.status,
        ),
    )
    data = LeadRead.model_validate(created).model_dump(mode="json")
    logger.info("Created CRM lead id=%s", created.id)
    return CRMActionResult(
        action="upsert_lead",
        success=True,
        message=f"Created new lead {created.id}.",
        data=data,
    )


def crm_schedule_callback(db: Session, payload: ScheduleCallbackInput) -> CRMActionResult:
    """Schedule a callback only when explicitly requested or workflow-validated."""
    if not (payload.customer_requested or payload.workflow_validated):
        raise ApplicationError(
            "Callback cannot be scheduled without an explicit customer request or validated workflow condition",
            status_code=422,
        )
    if payload.customer_id is None and payload.lead_id is None:
        raise ApplicationError(
            "Callback requires customer_id or lead_id",
            status_code=422,
        )
    scheduled_utc = (
        payload.scheduled_at
        if payload.scheduled_at.tzinfo is not None
        else payload.scheduled_at.replace(tzinfo=timezone.utc)
    )
    if scheduled_utc <= datetime.now(timezone.utc):
        raise ApplicationError(
            "Callback scheduled_at must be in the future",
            status_code=422,
        )

    record = create_callback(
        db,
        CallbackCreate(
            customer_id=payload.customer_id,
            lead_id=payload.lead_id,
            scheduled_at=scheduled_utc,
            notes=payload.notes,
        ),
    )
    data = CallbackRead.model_validate(record).model_dump(mode="json")
    logger.info("Scheduled CRM callback id=%s at=%s", record.id, scheduled_utc.isoformat())
    return CRMActionResult(
        action="schedule_callback",
        success=True,
        message="Callback scheduled successfully.",
        data=data,
    )


def crm_trigger_renewal(db: Session, payload: TriggerRenewalInput) -> CRMActionResult:
    """Trigger a policy renewal only when customer-requested or workflow-validated."""
    if not (payload.customer_requested or payload.workflow_validated):
        raise ApplicationError(
            "Renewal cannot be triggered without an explicit customer request or validated workflow condition",
            status_code=422,
        )
    policy = db.get(Policy, payload.policy_id)
    if policy is None:
        raise ApplicationError(f"Policy {payload.policy_id} not found", status_code=404)
    if policy.customer_id is None:
        raise ApplicationError(
            f"Policy {payload.policy_id} has no associated customer for renewal",
            status_code=422,
        )
    if policy.status.lower() in {"cancelled", "terminated"}:
        raise ApplicationError(
            f"Policy {payload.policy_id} is {policy.status} and cannot be renewed",
            status_code=422,
        )

    record = create_renewal(
        db,
        RenewalCreate(policy_id=payload.policy_id, due_at=payload.due_at),
    )
    if record is None:
        raise ApplicationError(f"Policy {payload.policy_id} not found", status_code=404)

    data = RenewalRead.model_validate(record).model_dump(mode="json")
    logger.info("Triggered CRM renewal id=%s policy_id=%s", record.id, record.policy_id)
    return CRMActionResult(
        action="trigger_renewal",
        success=True,
        message=f"Renewal initiated for policy {payload.policy_id}.",
        data=data,
    )


def crm_claim_status(db: Session, payload: ClaimStatusInput) -> CRMActionResult:
    """Look up the status of an insurance claim."""
    claim_number = payload.claim_number.strip()
    if not claim_number:
        raise ApplicationError("claim_number must not be empty", status_code=422)
    claim = get_claim_status(db, claim_number)
    if claim is None:
        raise ApplicationError(f"Claim {claim_number} not found", status_code=404)

    data = ClaimStatusRead.model_validate(claim).model_dump(mode="json")
    logger.info("Retrieved CRM claim status claim_number=%s status=%s", claim_number, claim.status)
    return CRMActionResult(
        action="claim_status",
        success=True,
        message=f"Claim {claim_number} status: {claim.status}.",
        data=data,
    )
