"""Typed tool registry wrapping Stage 1-3 services for LangGraph ReAct orchestration."""

from collections.abc import Callable
from typing import Any

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agentinsure_core.schemas.base import Schema
from agentinsure_core.schemas.rag import RetrievalRequest, RetrievalResult
from agents.crm.schemas import (
    CRMActionResult,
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
from agents.evaluator.agent import EvaluatorAgent
from agents.evaluator.schemas import EvaluationRequest, EvaluationResult, EvidenceChunk
from agents.memory.schemas import SessionContextData
from agents.memory.store import get_session_context, save_session_context
from agents.recommendation.agent import RecommendationAgent
from agents.recommendation.schemas import CustomerProfileInput, RecommendationResponse
from api.services.retrieval_service import search_chunks


class RetrievePoliciesInput(Schema):
    query: str = Field(min_length=1, max_length=4000)
    insurer: str | None = None
    insurance_type: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class RetrievePoliciesOutput(Schema):
    query: str
    results: list[RetrievalResult]


class CheckGroundingInput(Schema):
    answer: str = Field(min_length=1)
    retrieved_chunks: list[EvidenceChunk] = Field(default_factory=list)
    question: str | None = None
    attempt: int = Field(default=1, ge=1)
    max_retries: int = Field(default=2, ge=0)


class GetSessionContextInput(Schema):
    session_key: str = Field(min_length=1, max_length=128)
    customer_id: int | None = None


class SaveSessionContextInput(Schema):
    context: SessionContextData


class ToolDefinition(Schema):
    """Metadata and schema binding for an orchestrator tool."""

    name: str
    description: str
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]


class OrchestratorToolkit:
    """Binds a SQLAlchemy Session and injectable specialist agents to the 10 registered tools."""

    def __init__(
        self,
        db: Session,
        retriever: Callable[[Session, RetrievalRequest], list[RetrievalResult]] | None = None,
        recommendation_agent: RecommendationAgent | None = None,
        evaluator_agent: EvaluatorAgent | None = None,
    ) -> None:
        self.db = db
        self.retriever = retriever or search_chunks
        self.recommendation_agent = recommendation_agent or RecommendationAgent(
            retriever=self.retriever
        )
        self.evaluator_agent = evaluator_agent or EvaluatorAgent()

    def retrieve_policies(self, payload: RetrievePoliciesInput) -> RetrievePoliciesOutput:
        """Retrieve relevant insurance policy clauses from the RAG vector and SQL store."""
        results = self.retriever(
            self.db,
            RetrievalRequest(
                query=payload.query,
                insurer=payload.insurer,
                insurance_type=payload.insurance_type,
                top_k=payload.top_k,
            ),
        )
        return RetrievePoliciesOutput(query=payload.query, results=results)

    def recommend_policies(self, payload: CustomerProfileInput) -> RecommendationResponse:
        """Rank personalised insurance plans using similarity, profile, behaviour, and sentiment."""
        return self.recommendation_agent.recommend(self.db, payload)

    def check_grounding(self, payload: CheckGroundingInput) -> EvaluationResult:
        """Verify that every factual claim in a generated answer is supported by retrieved chunks."""
        return self.evaluator_agent.evaluate(
            EvaluationRequest(
                answer=payload.answer,
                retrieved_chunks=payload.retrieved_chunks,
                question=payload.question,
                attempt=payload.attempt,
                max_retries=payload.max_retries,
            )
        )

    def get_session_context(self, payload: GetSessionContextInput) -> SessionContextData:
        """Load isolated shared session memory from PostgreSQL for a given session_key."""
        return get_session_context(
            self.db,
            session_key=payload.session_key,
            customer_id=payload.customer_id,
        )

    def save_session_context(self, payload: SaveSessionContextInput) -> SessionContextData:
        """Persist updated shared session memory to PostgreSQL for a given session_key."""
        return save_session_context(self.db, payload.context)

    def crm_log_interaction(self, payload: LogInteractionInput) -> CRMActionResult:
        """Log a customer or lead interaction in the CRM."""
        return crm_log_interaction(self.db, payload)

    def crm_upsert_lead(self, payload: UpsertLeadInput) -> CRMActionResult:
        """Create a new CRM lead or update an existing lead by ID, email, or phone."""
        return crm_upsert_lead(self.db, payload)

    def crm_schedule_callback(self, payload: ScheduleCallbackInput) -> CRMActionResult:
        """Schedule a CRM callback only when explicitly requested by the customer or validated."""
        return crm_schedule_callback(self.db, payload)

    def crm_trigger_renewal(self, payload: TriggerRenewalInput) -> CRMActionResult:
        """Trigger a policy renewal workflow when requested by the customer or validated."""
        return crm_trigger_renewal(self.db, payload)

    def crm_claim_status(self, payload: ClaimStatusInput) -> CRMActionResult:
        """Look up the current status of an insurance claim by claim number."""
        return crm_claim_status(self.db, payload)

    def as_langchain_tools(self) -> list[StructuredTool]:
        """Export all 10 registered tools as typed LangChain StructuredTools."""
        specs: list[tuple[str, str, type[BaseModel], Callable[..., Any]]] = [
            (
                "retrieve_policies",
                "Search and retrieve relevant insurance policy clauses by query, insurer, or insurance type.",
                RetrievePoliciesInput,
                lambda **kw: self.retrieve_policies(RetrievePoliciesInput(**kw)).model_dump(mode="json"),
            ),
            (
                "recommend_policies",
                "Rank and recommend personalised insurance plans based on age, dependents, budget, requirements, behaviour, and sentiment.",
                CustomerProfileInput,
                lambda **kw: self.recommend_policies(CustomerProfileInput(**kw)).model_dump(mode="json"),
            ),
            (
                "check_grounding",
                "Evaluate whether a generated answer's factual claims are supported by retrieved policy chunks.",
                CheckGroundingInput,
                lambda **kw: self.check_grounding(CheckGroundingInput(**kw)).model_dump(mode="json"),
            ),
            (
                "get_session_context",
                "Retrieve isolated shared session memory (profile, history, preferences, attributes, sentiment, actions) for a session.",
                GetSessionContextInput,
                lambda **kw: self.get_session_context(GetSessionContextInput(**kw)).model_dump(mode="json"),
            ),
            (
                "save_session_context",
                "Save updated shared session memory to PostgreSQL for the current session.",
                SaveSessionContextInput,
                lambda **kw: self.save_session_context(SaveSessionContextInput(**kw)).model_dump(mode="json"),
            ),
            (
                "crm_log_interaction",
                "Record a customer or lead conversation interaction in the CRM.",
                LogInteractionInput,
                lambda **kw: self.crm_log_interaction(LogInteractionInput(**kw)).model_dump(mode="json"),
            ),
            (
                "crm_upsert_lead",
                "Create or update a prospective customer lead in the CRM.",
                UpsertLeadInput,
                lambda **kw: self.crm_upsert_lead(UpsertLeadInput(**kw)).model_dump(mode="json"),
            ),
            (
                "crm_schedule_callback",
                "Schedule a callback in the CRM when explicitly requested by the customer with a future timestamp.",
                ScheduleCallbackInput,
                lambda **kw: self.crm_schedule_callback(ScheduleCallbackInput(**kw)).model_dump(mode="json"),
            ),
            (
                "crm_trigger_renewal",
                "Initiate a policy renewal workflow in the CRM when explicitly requested or validated.",
                TriggerRenewalInput,
                lambda **kw: self.crm_trigger_renewal(TriggerRenewalInput(**kw)).model_dump(mode="json"),
            ),
            (
                "crm_claim_status",
                "Check the status of an existing insurance claim by claim number.",
                ClaimStatusInput,
                lambda **kw: self.crm_claim_status(ClaimStatusInput(**kw)).model_dump(mode="json"),
            ),
        ]
        return [
            StructuredTool.from_function(
                name=name,
                description=desc,
                args_schema=schema,
                func=fn,
            )
            for name, desc, schema, fn in specs
        ]


TOOL_REGISTRY_NAMES: tuple[str, ...] = (
    "retrieve_policies",
    "recommend_policies",
    "check_grounding",
    "get_session_context",
    "save_session_context",
    "crm_log_interaction",
    "crm_upsert_lead",
    "crm_schedule_callback",
    "crm_trigger_renewal",
    "crm_claim_status",
)
