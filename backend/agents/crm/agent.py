"""CRM and Workflow Agent dispatching validated CRM tool calls."""

import logging

from sqlalchemy.orm import Session

from agentinsure_core.errors import ApplicationError
from agents.crm.schemas import (
    CRMActionResult,
    CRMActionType,
    ClaimStatusInput,
    LogInteractionInput,
    ScheduleCallbackInput,
    TriggerRenewalInput,
    UpsertLeadInput,
)
from agents.crm.tools import (
    crm_claim_status,
    crm_log_interaction,
    crm_schedule_callback,
    crm_trigger_renewal,
    crm_upsert_lead,
)

logger = logging.getLogger(__name__)


class CRMAgent:
    """Executes validated CRM operations against the Stage 1 mock CRM service."""

    def execute(
        self,
        db: Session,
        action: CRMActionType,
        payload: dict[str, object],
    ) -> CRMActionResult:
        """Validate input payload for an action and invoke the corresponding CRM tool."""
        logger.info("CRMAgent executing action=%s", action)
        try:
            if action == "log_interaction":
                return crm_log_interaction(db, LogInteractionInput.model_validate(payload))
            if action == "upsert_lead":
                return crm_upsert_lead(db, UpsertLeadInput.model_validate(payload))
            if action == "schedule_callback":
                return crm_schedule_callback(db, ScheduleCallbackInput.model_validate(payload))
            if action == "trigger_renewal":
                return crm_trigger_renewal(db, TriggerRenewalInput.model_validate(payload))
            if action == "claim_status":
                return crm_claim_status(db, ClaimStatusInput.model_validate(payload))
            raise ApplicationError(f"Unsupported CRM action: {action}", status_code=400)
        except ApplicationError:
            raise
        except Exception as exc:
            logger.exception("CRMAgent failed on action=%s", action)
            raise ApplicationError(f"CRM action '{action}' failed validation or execution", status_code=400) from exc
