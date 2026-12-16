"""LangGraph ReAct Orchestrator Agent coordinating all Stage 3 specialist agents."""

from collections.abc import Callable
import logging
import time

from sqlalchemy.orm import Session

from agentinsure_core.config.settings import settings
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.rag import RetrievalRequest, RetrievalResult
from agents.evaluator.agent import EvaluatorAgent
from agents.evaluator.schemas import ClaimVerification, EvidenceChunk
from agents.memory.schemas import SessionContextData
from agents.orchestrator.graph import build_orchestrator_graph
from agents.orchestrator.schemas import (
    OrchestratorRequest,
    OrchestratorResponse,
    ToolExecutionTrace,
)
from agents.orchestrator.tools import OrchestratorToolkit
from agents.recommendation.agent import RecommendationAgent
from agents.recommendation.schemas import RankedPlan, SupportingClause
from agents.voice.agent import VoiceConversationAgent
from agents.voice.schemas import ExtractedAttributes

logger = logging.getLogger(__name__)


class ReActOrchestratorAgent:
    """High-level facade executing the compiled LangGraph ReAct workflow."""

    def __init__(
        self,
        voice_agent: VoiceConversationAgent | None = None,
        recommendation_agent: RecommendationAgent | None = None,
        evaluator_agent: EvaluatorAgent | None = None,
        retriever: Callable[[Session, RetrievalRequest], list[RetrievalResult]] | None = None,
        answer_generator: Callable[[str, list[EvidenceChunk], str], str] | None = None,
    ) -> None:
        self.voice_agent = voice_agent or VoiceConversationAgent()
        self.recommendation_agent = recommendation_agent
        self.evaluator_agent = evaluator_agent
        self.retriever = retriever
        self.answer_generator = answer_generator

    def run(self, db: Session, request: OrchestratorRequest) -> OrchestratorResponse:
        """Execute the full LangGraph ReAct orchestration pipeline for a turn."""
        max_steps = request.max_steps or settings.orchestrator_max_steps
        max_retries = (
            settings.orchestrator_max_retries
            if request.max_retries is None
            else request.max_retries
        )
        timeout_seconds = request.timeout_seconds or settings.orchestrator_timeout_seconds

        toolkit = OrchestratorToolkit(
            db=db,
            retriever=self.retriever,
            recommendation_agent=self.recommendation_agent,
            evaluator_agent=self.evaluator_agent,
        )
        graph = build_orchestrator_graph(
            db=db,
            toolkit=toolkit,
            voice_agent=self.voice_agent,
            answer_generator=self.answer_generator,
        )

        logger.info(
            "ReActOrchestratorAgent starting session_key=%s max_steps=%d max_retries=%d",
            request.session_key,
            max_steps,
            max_retries,
        )
        try:
            final_state = graph.invoke(
                {
                    "request": request,
                    "started_at": time.perf_counter(),
                    "max_steps": max_steps,
                    "max_retries": max_retries,
                    "timeout_seconds": timeout_seconds,
                }
            )
        except ApplicationError:
            raise
        except Exception as exc:
            logger.exception("Orchestrator graph execution failed")
            raise ApplicationError("Orchestration failed unexpectedly", status_code=500) from exc

        ctx = SessionContextData(**final_state["session_context"])
        return OrchestratorResponse(
            session_key=ctx.session_key,
            session_id=ctx.session_id,
            input_mode=final_state["input_mode"],
            transcript=final_state["transcript"],
            intent=final_state["intent"],
            voice_intent=final_state["voice_intent"],
            extracted_attributes=ExtractedAttributes(**final_state["extracted_attributes"]),
            answer=final_state["draft_answer"],
            grounded=final_state.get("grounded", True),
            evaluation_action=final_state.get("evaluation_action", "not_applicable"),
            claims=[ClaimVerification(**c) for c in final_state.get("claims", [])],
            recommendations=[RankedPlan(**p) for p in final_state.get("recommendations", [])],
            supporting_clauses=[
                SupportingClause(**c) for c in final_state.get("supporting_clauses", [])
            ],
            crm_actions=final_state.get("crm_actions", []),
            session_context=ctx,
            traces=[ToolExecutionTrace(**t) for t in final_state.get("traces", [])],
            tts_audio_path=final_state.get("tts_audio_path"),
            steps_used=final_state.get("step_count", 0),
            fallback_triggered=final_state.get("fallback_triggered", False),
        )
