"""CRM and workflow specialist agent."""

from agents.crm.agent import CRMAgent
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

__all__ = [
    "CRMActionResult",
    "CRMActionType",
    "CRMAgent",
    "ClaimStatusInput",
    "LogInteractionInput",
    "ScheduleCallbackInput",
    "TriggerRenewalInput",
    "UpsertLeadInput",
    "crm_claim_status",
    "crm_log_interaction",
    "crm_schedule_callback",
    "crm_trigger_renewal",
    "crm_upsert_lead",
]
