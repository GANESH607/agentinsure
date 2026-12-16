"""Unit tests for the Stage 3 CRM and Workflow Agent."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agentinsure_core.database.base import Base
from agentinsure_core.database.models import Claim, Customer, Policy
from agentinsure_core.errors import ApplicationError
from agents.crm import CRMAgent


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as session:
        yield session
    Base.metadata.drop_all(bind=engine)


def test_crm_agent_upsert_lead_and_log_interaction(db_session):
    agent = CRMAgent()
    db = db_session
    if True:
        lead_res = agent.execute(
            db,
            "upsert_lead",
            {"full_name": "Priya Nair", "email": "priya@example.com", "phone": "9999900000"},
        )
        assert lead_res.success is True
        lead_id = lead_res.data["id"]

        # Upsert by email updates existing lead instead of duplicating
        updated_res = agent.execute(
            db,
            "upsert_lead",
            {
                "full_name": "Priya Nair",
                "email": "priya@example.com",
                "status": "qualified",
            },
        )
        assert updated_res.data["id"] == lead_id
        assert updated_res.data["status"] == "qualified"

        interaction_res = agent.execute(
            db,
            "log_interaction",
            {
                "lead_id": lead_id,
                "channel": "voice",
                "interaction_type": "plan_inquiry",
                "notes": "Interested in family floater",
            },
        )
        assert interaction_res.success is True
        assert interaction_res.data["lead_id"] == lead_id


def test_crm_agent_callback_and_renewal_validation_guards(db_session):
    agent = CRMAgent()
    future_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

    db = db_session
    if True:
        customer = Customer(full_name="Arjun Mehta", email="arjun@example.com")
        db.add(customer)
        db.flush()
        policy = Policy(
            customer_id=customer.id,
            policy_number="POL-2026-001",
            product_type="health",
            status="active",
        )
        db.add(policy)
        db.commit()

        # Must reject callback without customer_requested or workflow_validated
        with pytest.raises(ApplicationError):
            agent.execute(
                db,
                "schedule_callback",
                {"customer_id": customer.id, "scheduled_at": future_time},
            )

        # Must reject renewal without customer_requested or workflow_validated
        with pytest.raises(ApplicationError):
            agent.execute(
                db,
                "trigger_renewal",
                {"policy_id": policy.id},
            )

        # Validated callback succeeds
        cb_res = agent.execute(
            db,
            "schedule_callback",
            {
                "customer_id": customer.id,
                "scheduled_at": future_time,
                "customer_requested": True,
                "notes": "Customer asked for afternoon call",
            },
        )
        assert cb_res.success is True
        assert cb_res.data["status"] == "scheduled"

        # Validated renewal succeeds
        ren_res = agent.execute(
            db,
            "trigger_renewal",
            {"policy_id": policy.id, "workflow_validated": True},
        )
        assert ren_res.success is True
        assert ren_res.data["policy_id"] == policy.id


def test_crm_agent_claim_status(db_session):
    agent = CRMAgent()
    db = db_session
    if True:
        customer = Customer(full_name="Meera Iyer")
        db.add(customer)
        db.flush()
        db.add(
            Claim(
                customer_id=customer.id,
                claim_number="CLM-1001",
                status="under_review",
                description="Hospitalization claim",
            )
        )
        db.commit()

        res = agent.execute(db, "claim_status", {"claim_number": "CLM-1001"})
        assert res.success is True
        assert res.data["status"] == "under_review"

        with pytest.raises(ApplicationError):
            agent.execute(db, "claim_status", {"claim_number": "CLM-MISSING"})
