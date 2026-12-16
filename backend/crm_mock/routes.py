"""Mock CRM HTTP endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from agentinsure_core.database.session import get_db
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
from crm_mock.services import (
    create_callback,
    create_interaction,
    create_lead,
    create_renewal,
    get_claim_status,
    update_lead,
)

router = APIRouter()


@router.get("/health", tags=["health"])
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Report service and shared-database readiness."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok", "database": "connected"}


@router.post("/leads", response_model=LeadRead, status_code=status.HTTP_201_CREATED)
def post_lead(payload: LeadCreate, db: Session = Depends(get_db)) -> LeadRead:
    return create_lead(db, payload)


@router.patch("/leads/{lead_id}", response_model=LeadRead)
def patch_lead(lead_id: int, payload: LeadUpdate, db: Session = Depends(get_db)) -> LeadRead:
    lead = update_lead(db, lead_id, payload)
    if lead is None:
        raise ApplicationError("Lead not found", status_code=404)
    return lead


@router.post(
    "/interactions",
    response_model=InteractionRead,
    status_code=status.HTTP_201_CREATED,
)
def post_interaction(
    payload: InteractionCreate, db: Session = Depends(get_db)
) -> InteractionRead:
    return create_interaction(db, payload)


@router.post(
    "/callbacks", response_model=CallbackRead, status_code=status.HTTP_201_CREATED
)
def post_callback(
    payload: CallbackCreate, db: Session = Depends(get_db)
) -> CallbackRead:
    return create_callback(db, payload)


@router.post(
    "/renewals",
    response_model=RenewalRead,
    status_code=status.HTTP_201_CREATED,
)
def post_renewal(
    payload: RenewalCreate, db: Session = Depends(get_db)
) -> RenewalRead:
    renewal = create_renewal(db, payload)
    if renewal is None:
        raise ApplicationError("Policy not found", status_code=404)
    return renewal


@router.get("/claims/{claim_number}", response_model=ClaimStatusRead)
def claim_status(
    claim_number: str, db: Session = Depends(get_db)
) -> ClaimStatusRead:
    claim = get_claim_status(db, claim_number)
    if claim is None:
        raise ApplicationError("Claim not found", status_code=404)
    return claim
