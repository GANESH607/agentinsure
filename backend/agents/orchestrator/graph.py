"""LangGraph ReAct state machine coordinating AgentInsure specialist agents."""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
import logging
import time
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from agentinsure_core.config.settings import settings
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.rag import RetrievalResult
from agents.crm.schemas import (
    ClaimStatusInput,
    LogInteractionInput,
    ScheduleCallbackInput,
    TriggerRenewalInput,
    UpsertLeadInput,
)
from agents.evaluator.agent import SAFE_FALLBACK_RESPONSE
from agents.evaluator.schemas import ClaimVerification, EvidenceChunk
from agents.memory.schemas import SessionContextData
from agents.memory.store import append_session_messages, record_agent_trace
from agents.orchestrator.schemas import (
    OrchestratorRequest,
    OrchestratorResponse,
    SupportedOrchestratorIntent,
    ToolExecutionTrace,
)
from agents.orchestrator.tools import (
    CheckGroundingInput,
    GetSessionContextInput,
    OrchestratorToolkit,
    RetrievePoliciesInput,
    SaveSessionContextInput,
)
from agents.recommendation.schemas import CustomerProfileInput, RankedPlan, SupportingClause
from agents.voice.agent import VoiceConversationAgent
from agents.voice.schemas import CustomerIntent, ExtractedAttributes, VoiceInput

logger = logging.getLogger(__name__)


class OrchestratorState(TypedDict, total=False):
    """Typed state passed across LangGraph ReAct nodes."""

    request: OrchestratorRequest
    started_at: float
    max_steps: int
    max_retries: int
    timeout_seconds: float
    step_count: int
    retry_count: int
    input_mode: str
    transcript: str
    voice_intent: CustomerIntent
    intent: SupportedOrchestratorIntent
    extracted_attributes: dict[str, Any]
    session_context: dict[str, Any]
    pending_tool: str | None
    pending_tool_args: dict[str, Any]
    retrieved_chunks: list[dict[str, Any]]
    recommendations: list[dict[str, Any]]
    supporting_clauses: list[dict[str, Any]]
    crm_actions: list[dict[str, Any]]
    draft_answer: str
    evaluator_feedback: str
    evaluation_result: dict[str, Any]
    grounded: bool
    evaluation_action: str
    claims: list[dict[str, Any]]
    fallback_triggered: bool
    traces: list[dict[str, Any]]
    tts_audio_path: str | None


def _map_intent(text: str, voice_intent: CustomerIntent) -> SupportedOrchestratorIntent:
    lower = text.lower()
    if "quote" in lower or "premium estimate" in lower:
        return "quote_request"
    if voice_intent == "recommendation_request":
        return "recommendation"
    if voice_intent == "policy_inquiry":
        return "policy_query"
    if voice_intent == "renewal_request":
        return "renewal_request"
    if voice_intent == "callback_request":
        return "callback_request"
    if voice_intent == "claim_status":
        return "claim_status"
    if voice_intent == "greeting":
        return "greeting"
    return "unknown"


def _extract_requirements(text: str) -> list[str]:
    lower = text.lower()
    keywords = (
        "maternity",
        "hospitalization",
        "cashless",
        "family",
        "floater",
        "pre-existing",
        "critical illness",
        "opd",
        "dental",
        "term life",
    )
    return [kw for kw in keywords if kw in lower]


def build_orchestrator_graph(
    db: Session,
    toolkit: OrchestratorToolkit,
    voice_agent: VoiceConversationAgent,
    answer_generator: Callable[[str, list[EvidenceChunk], str], str] | None = None,
):
    """Compile a LangGraph StateGraph for ReAct-style multi-agent orchestration."""

    def ingest_input(state: OrchestratorState) -> OrchestratorState:
        req = state["request"]
        voice_res = voice_agent.process(
            VoiceInput(
                session_id=req.session_key,
                audio_path=req.audio_path,
                audio_bytes=req.audio_bytes,
                text=req.text,
                language=req.language,
                synthesize_speech=False,
            )
        )
        transcript = voice_res.transcript
        mapped = _map_intent(transcript, voice_res.intent)
        return {
            "input_mode": voice_res.input_mode,
            "transcript": transcript,
            "voice_intent": voice_res.intent,
            "intent": mapped,
            "extracted_attributes": voice_res.extracted_attributes.model_dump(mode="json"),
            "step_count": 0,
            "retry_count": 0,
            "retrieved_chunks": [],
            "recommendations": [],
            "supporting_clauses": [],
            "crm_actions": [],
            "traces": [],
            "evaluator_feedback": "",
            "fallback_triggered": False,
        }

    def load_memory(state: OrchestratorState) -> OrchestratorState:
        req = state["request"]
        t0 = time.perf_counter()
        ctx = toolkit.get_session_context(
            GetSessionContextInput(
                session_key=req.session_key,
                customer_id=req.customer_id,
            )
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)

        # Merge incoming attributes & profile into isolated session memory.
        attrs = dict(ctx.extracted_attributes)
        for k, v in state.get("extracted_attributes", {}).items():
            if v is not None and (k != "customer_intent" or v != "unknown"):
                attrs[k] = v

        profile = dict(ctx.customer_profile)
        profile.update(req.customer_profile)
        if attrs.get("age") is not None:
            profile.setdefault("age", attrs["age"])
        if attrs.get("dependents") is not None:
            profile.setdefault("dependents", attrs["dependents"])
        if attrs.get("budget") is not None:
            profile.setdefault("budget", attrs["budget"])

        prefs = dict(ctx.insurance_preferences)
        if req.insurance_type:
            prefs["insurance_type"] = req.insurance_type
        elif attrs.get("insurance_requirement"):
            prefs["insurance_type"] = attrs["insurance_requirement"]
        reqs_list = list(prefs.get("requirements", []))
        for item in _extract_requirements(state.get("transcript", "")):
            if item not in reqs_list:
                reqs_list.append(item)
        if reqs_list:
            prefs["requirements"] = reqs_list

        sentiment = req.sentiment or ctx.sentiment or "neutral"
        ctx.extracted_attributes = attrs
        ctx.customer_profile = profile
        ctx.insurance_preferences = prefs
        ctx.sentiment = sentiment

        traces = list(state.get("traces", []))
        traces.append(
            ToolExecutionTrace(
                step=len(traces) + 1,
                tool_name="get_session_context",
                status="success",
                input_summary={"session_key": req.session_key},
                output_summary={"history_len": len(ctx.conversation_history)},
                duration_ms=duration_ms,
            ).model_dump(mode="json")
        )
        return {"session_context": ctx.model_dump(mode="json"), "traces": traces}

    def reason_step(state: OrchestratorState) -> OrchestratorState:
        """ReAct decision node selecting only necessary tools within step/timeout limits."""
        elapsed = time.perf_counter() - state["started_at"]
        step_count = state.get("step_count", 0)
        if elapsed > state["timeout_seconds"]:
            logger.warning("Orchestrator timeout exceeded (%.2fs)", elapsed)
            return {
                "pending_tool": None,
                "draft_answer": SAFE_FALLBACK_RESPONSE,
                "fallback_triggered": True,
            }
        if step_count >= state["max_steps"]:
            logger.warning("Orchestrator max_steps=%d reached", state["max_steps"])
            return {"pending_tool": None}

        intent = state["intent"]
        req = state["request"]
        ctx = state["session_context"]
        attrs = ctx.get("extracted_attributes", {})
        prefs = ctx.get("insurance_preferences", {})
        profile = ctx.get("customer_profile", {})
        crm_done = {a["action"] for a in state.get("crm_actions", [])}

        if intent == "policy_query" and not state.get("retrieved_chunks"):
            return {
                "pending_tool": "retrieve_policies",
                "pending_tool_args": {
                    "query": state["transcript"],
                    "insurer": req.insurer,
                    "insurance_type": req.insurance_type or prefs.get("insurance_type"),
                    "top_k": 5,
                },
            }

        if intent in {"recommendation", "quote_request"} and not state.get("recommendations"):
            return {
                "pending_tool": "recommend_policies",
                "pending_tool_args": {
                    "customer_id": req.customer_id,
                    "age": profile.get("age"),
                    "dependents": profile.get("dependents") or 0,
                    "insurance_requirements": prefs.get("requirements", []),
                    "insurance_type": req.insurance_type or prefs.get("insurance_type"),
                    "budget": profile.get("budget"),
                    "viewed_policy_ids": profile.get("viewed_policy_ids", []),
                    "previous_interactions": ctx.get("previous_questions", []),
                    "sentiment": ctx.get("sentiment", "neutral"),
                    "query": state["transcript"],
                    "insurer": req.insurer,
                    "top_k": 5,
                },
            }

        if intent == "callback_request":
            crm = req.crm_details
            lead_id = crm.get("lead_id") or profile.get("lead_id")
            if "upsert_lead" not in crm_done and (crm.get("full_name") or profile.get("full_name")):
                return {
                    "pending_tool": "crm_upsert_lead",
                    "pending_tool_args": {
                        "lead_id": lead_id,
                        "customer_id": req.customer_id,
                        "full_name": crm.get("full_name") or profile.get("full_name"),
                        "email": crm.get("email") or profile.get("email"),
                        "phone": crm.get("phone") or profile.get("phone"),
                        "source": crm.get("source", "assistant"),
                        "status": crm.get("status", "callback_requested"),
                    },
                }
            if "log_interaction" not in crm_done and (
                req.customer_id or lead_id or ctx.get("session_id")
            ):
                return {
                    "pending_tool": "crm_log_interaction",
                    "pending_tool_args": {
                        "customer_id": req.customer_id,
                        "lead_id": lead_id,
                        "session_id": ctx.get("session_id"),
                        "channel": state.get("input_mode", "text"),
                        "interaction_type": "callback_request",
                        "notes": state["transcript"],
                    },
                }
            if "schedule_callback" not in crm_done:
                scheduled_at = crm.get("scheduled_at") or (
                    datetime.now(timezone.utc) + timedelta(hours=2)
                ).isoformat()
                return {
                    "pending_tool": "crm_schedule_callback",
                    "pending_tool_args": {
                        "customer_id": req.customer_id,
                        "lead_id": lead_id,
                        "scheduled_at": scheduled_at,
                        "notes": crm.get("notes") or state["transcript"],
                        "customer_requested": True,
                    },
                }

        if intent == "renewal_request" and "trigger_renewal" not in crm_done:
            crm = req.crm_details
            if crm.get("policy_id"):
                return {
                    "pending_tool": "crm_trigger_renewal",
                    "pending_tool_args": {
                        "policy_id": crm["policy_id"],
                        "due_at": crm.get("due_at"),
                        "customer_requested": True,
                    },
                }

        if intent == "claim_status" and "claim_status" not in crm_done:
            crm = req.crm_details
            if crm.get("claim_number"):
                return {
                    "pending_tool": "crm_claim_status",
                    "pending_tool_args": {"claim_number": crm["claim_number"]},
                }

        return {"pending_tool": None}

    def execute_tool(state: OrchestratorState) -> OrchestratorState:
        tool_name = state.get("pending_tool")
        args = state.get("pending_tool_args", {})
        traces = list(state.get("traces", []))
        crm_actions = list(state.get("crm_actions", []))
        ctx = dict(state["session_context"])
        t0 = time.perf_counter()

        try:
            if tool_name == "retrieve_policies":
                out = toolkit.retrieve_policies(RetrievePoliciesInput(**args))
                chunks = [r.model_dump(mode="json") for r in out.results]
                duration_ms = int((time.perf_counter() - t0) * 1000)
                traces.append(
                    ToolExecutionTrace(
                        step=len(traces) + 1,
                        tool_name=tool_name,
                        status="success",
                        input_summary={"query": args.get("query")},
                        output_summary={"chunk_count": len(chunks)},
                        duration_ms=duration_ms,
                    ).model_dump(mode="json")
                )
                return {
                    "retrieved_chunks": chunks,
                    "step_count": state.get("step_count", 0) + 1,
                    "traces": traces,
                    "pending_tool": None,
                }

            if tool_name == "recommend_policies":
                out = toolkit.recommend_policies(CustomerProfileInput(**args))
                plans = [p.model_dump(mode="json") for p in out.ranked_plans]
                clauses = [
                    c.model_dump(mode="json")
                    for p in out.ranked_plans
                    for c in p.supporting_clauses
                ]
                chunks = [
                    RetrievalResult(
                        chunk_id=c.chunk_id,
                        policy_id=c.policy_id,
                        insurer=p.insurer,
                        product_name=p.product_name,
                        insurance_type=p.insurance_type,
                        section_title=c.section_title,
                        clause_number=c.clause_number,
                        page_number=c.page_number,
                        chunk_text=c.relevant_text,
                        similarity_score=c.similarity_score,
                    ).model_dump(mode="json")
                    for p in out.ranked_plans
                    for c in p.supporting_clauses
                ]
                duration_ms = int((time.perf_counter() - t0) * 1000)
                traces.append(
                    ToolExecutionTrace(
                        step=len(traces) + 1,
                        tool_name=tool_name,
                        status="success",
                        input_summary={"insurance_type": args.get("insurance_type")},
                        output_summary={"plan_count": len(plans)},
                        duration_ms=duration_ms,
                    ).model_dump(mode="json")
                )
                return {
                    "recommendations": plans,
                    "supporting_clauses": clauses,
                    "retrieved_chunks": chunks,
                    "step_count": state.get("step_count", 0) + 1,
                    "traces": traces,
                    "pending_tool": None,
                }

            crm_dispatch = {
                "crm_upsert_lead": (toolkit.crm_upsert_lead, UpsertLeadInput),
                "crm_log_interaction": (toolkit.crm_log_interaction, LogInteractionInput),
                "crm_schedule_callback": (toolkit.crm_schedule_callback, ScheduleCallbackInput),
                "crm_trigger_renewal": (toolkit.crm_trigger_renewal, TriggerRenewalInput),
                "crm_claim_status": (toolkit.crm_claim_status, ClaimStatusInput),
            }
            if tool_name in crm_dispatch:
                fn, schema_cls = crm_dispatch[tool_name]
                res = fn(schema_cls(**args))
                res_dict = res.model_dump(mode="json")
                crm_actions.append(res_dict)
                if tool_name == "crm_upsert_lead" and res.data.get("id"):
                    profile = dict(ctx.get("customer_profile", {}))
                    profile["lead_id"] = res.data["id"]
                    ctx["customer_profile"] = profile
                duration_ms = int((time.perf_counter() - t0) * 1000)
                traces.append(
                    ToolExecutionTrace(
                        step=len(traces) + 1,
                        tool_name=tool_name,
                        status="success",
                        input_summary=args,
                        output_summary={"message": res.message},
                        duration_ms=duration_ms,
                    ).model_dump(mode="json")
                )
                return {
                    "crm_actions": crm_actions,
                    "session_context": ctx,
                    "step_count": state.get("step_count", 0) + 1,
                    "traces": traces,
                    "pending_tool": None,
                }

            raise ApplicationError(f"Unknown tool: {tool_name}", status_code=400)
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            logger.warning("Tool %s failed: %s", tool_name, exc)
            traces.append(
                ToolExecutionTrace(
                    step=len(traces) + 1,
                    tool_name=str(tool_name),
                    status="error",
                    input_summary=args,
                    error=str(exc),
                    duration_ms=duration_ms,
                ).model_dump(mode="json")
            )
            return {
                "step_count": state.get("step_count", 0) + 1,
                "traces": traces,
                "pending_tool": None,
                "crm_actions": crm_actions + [
                    {"action": str(tool_name), "success": False, "message": str(exc), "data": {}}
                ],
            }

    def generate_response(state: OrchestratorState) -> OrchestratorState:
        if state.get("fallback_triggered"):
            return {"draft_answer": SAFE_FALLBACK_RESPONSE}

        intent = state["intent"]
        feedback = state.get("evaluator_feedback", "")
        chunks = [
            EvidenceChunk(
                chunk_id=c.get("chunk_id"),
                policy_id=c.get("policy_id"),
                clause_number=c.get("clause_number"),
                page_number=c.get("page_number"),
                text=c.get("chunk_text") or c.get("text", ""),
            )
            for c in state.get("retrieved_chunks", [])
            if c.get("chunk_text") or c.get("text")
        ]

        if answer_generator is not None and chunks and intent in {"policy_query", "recommendation", "quote_request"}:
            return {"draft_answer": answer_generator(state["transcript"], chunks, feedback)}

        if intent in {"recommendation", "quote_request"}:
            plans = state.get("recommendations", [])
            if not plans:
                return {
                    "draft_answer": "The available documents do not provide enough matching insurance plan clauses."
                }
            lines = []
            for plan in plans:
                name = plan.get("product_name") or f"Policy {plan.get('policy_id')}"
                clauses = plan.get("supporting_clauses", [])
                clause_text = clauses[0]["relevant_text"] if clauses else ""
                lines.append(f"{name}: {clause_text}".strip())
            return {"draft_answer": " ".join(lines)}

        if intent == "policy_query":
            if not chunks:
                return {
                    "draft_answer": "The available documents do not provide enough relevant policy evidence."
                }
            return {"draft_answer": " ".join(c.text for c in chunks[:2])}

        if intent in {"callback_request", "renewal_request", "claim_status"}:
            actions = state.get("crm_actions", [])
            if actions:
                return {"draft_answer": " ".join(a["message"] for a in actions)}
            return {
                "draft_answer": "Please provide the required details (such as policy ID, claim number, or contact details) to complete your request."
            }

        if intent == "greeting":
            return {"draft_answer": "Hello! How can I assist you with your insurance needs today?"}

        return {"draft_answer": "Could you please clarify your insurance question or request?"}

    def evaluate_grounding(state: OrchestratorState) -> OrchestratorState:
        intent = state["intent"]
        if state.get("fallback_triggered"):
            return {
                "grounded": False,
                "evaluation_action": "fallback",
                "claims": [],
            }

        if intent not in {"policy_query", "recommendation", "quote_request"}:
            return {
                "grounded": True,
                "evaluation_action": "not_applicable",
                "claims": [],
            }

        chunks = [
            EvidenceChunk(
                chunk_id=c.get("chunk_id"),
                policy_id=c.get("policy_id"),
                clause_number=c.get("clause_number"),
                page_number=c.get("page_number"),
                text=c.get("chunk_text") or c.get("text", ""),
            )
            for c in state.get("retrieved_chunks", [])
            if c.get("chunk_text") or c.get("text")
        ]
        attempt = state.get("retry_count", 0) + 1
        t0 = time.perf_counter()
        eval_res = toolkit.check_grounding(
            CheckGroundingInput(
                answer=state["draft_answer"],
                retrieved_chunks=chunks,
                question=state["transcript"],
                attempt=attempt,
                max_retries=state["max_retries"],
            )
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)
        traces = list(state.get("traces", []))
        traces.append(
            ToolExecutionTrace(
                step=len(traces) + 1,
                tool_name="check_grounding",
                status="success" if eval_res.is_grounded else "rejected",
                input_summary={"attempt": attempt},
                output_summary={
                    "action": eval_res.action,
                    "support_ratio": eval_res.support_ratio,
                },
                duration_ms=duration_ms,
            ).model_dump(mode="json")
        )
        return {
            "grounded": eval_res.is_grounded,
            "evaluation_action": eval_res.action,
            "evaluator_feedback": eval_res.feedback,
            "draft_answer": eval_res.final_answer,
            "claims": [c.model_dump(mode="json") for c in eval_res.claims],
            "retry_count": state.get("retry_count", 0) + (1 if eval_res.action == "regenerate" else 0),
            "fallback_triggered": eval_res.action == "fallback",
            "traces": traces,
        }

    def persist_memory(state: OrchestratorState) -> OrchestratorState:
        req = state["request"]
        ctx = SessionContextData(**state["session_context"])
        ctx.previous_questions.append(state["transcript"])
        ctx.conversation_history.append({"role": "user", "content": state["transcript"]})
        ctx.conversation_history.append({"role": "assistant", "content": state["draft_answer"]})
        ctx.previous_agent_actions.append(
            {
                "intent": state["intent"],
                "tools": [t["tool_name"] for t in state.get("traces", [])],
                "grounded": state.get("grounded", True),
            }
        )
        saved_ctx = toolkit.save_session_context(SaveSessionContextInput(context=ctx))
        append_session_messages(
            db,
            session_id=saved_ctx.session_id,
            user_text=state["transcript"],
            assistant_text=state["draft_answer"],
        )
        total_ms = int((time.perf_counter() - state["started_at"]) * 1000)
        record_agent_trace(
            db,
            session_id=saved_ctx.session_id,
            agent_name="langgraph_react_orchestrator",
            status="fallback" if state.get("fallback_triggered") else "completed",
            input_data={"intent": state["intent"], "input_mode": state["input_mode"]},
            output_data={
                "tools": [t["tool_name"] for t in state.get("traces", [])],
                "evaluation_action": state.get("evaluation_action"),
            },
            duration_ms=total_ms,
        )

        tts_path: str | None = None
        if req.synthesize_speech and state["draft_answer"]:
            tts_path = voice_agent.tts.synthesize(
                state["draft_answer"],
                output_path=req.tts_output_path,
            )

        return {
            "session_context": saved_ctx.model_dump(mode="json"),
            "tts_audio_path": tts_path,
        }

    def route_after_reason(state: OrchestratorState) -> str:
        if state.get("pending_tool"):
            return "execute_tool"
        return "generate_response"

    def route_after_eval(state: OrchestratorState) -> str:
        if state.get("evaluation_action") == "regenerate":
            return "generate_response"
        return "persist_memory"

    graph = StateGraph(OrchestratorState)
    graph.add_node("ingest_input", ingest_input)
    graph.add_node("load_memory", load_memory)
    graph.add_node("reason_step", reason_step)
    graph.add_node("execute_tool", execute_tool)
    graph.add_node("generate_response", generate_response)
    graph.add_node("evaluate_grounding", evaluate_grounding)
    graph.add_node("persist_memory", persist_memory)

    graph.set_entry_point("ingest_input")
    graph.add_edge("ingest_input", "load_memory")
    graph.add_edge("load_memory", "reason_step")
    graph.add_conditional_edges(
        "reason_step",
        route_after_reason,
        {"execute_tool": "execute_tool", "generate_response": "generate_response"},
    )
    graph.add_edge("execute_tool", "reason_step")
    graph.add_edge("generate_response", "evaluate_grounding")
    graph.add_conditional_edges(
        "evaluate_grounding",
        route_after_eval,
        {"generate_response": "generate_response", "persist_memory": "persist_memory"},
    )
    graph.add_edge("persist_memory", END)

    return graph.compile()
