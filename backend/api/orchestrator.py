"""FastAPI endpoints for the Stage 4 LangGraph ReAct Orchestrator."""

import importlib.util

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from agentinsure_core.database.session import get_db
from agents.memory.schemas import SessionContextData
from agents.memory.store import get_session_context
from agents.orchestrator.agent import ReActOrchestratorAgent
from agents.orchestrator.schemas import OrchestratorRequest, OrchestratorResponse
from agents.orchestrator.tools import OrchestratorToolkit
from agents.voice.agent import VoiceConversationAgent
from agents.voice.schemas import VoiceInput, VoiceResponse

router = APIRouter(prefix="/orchestrator", tags=["orchestrator"])


@router.get("/voice-status")
def voice_agent_status() -> dict[str, object]:
    """Report availability of Voice Agent components (VAD, STT, TTS, NLU)."""
    vad_ok = importlib.util.find_spec("silero_vad") is not None
    stt_ok = importlib.util.find_spec("faster_whisper") is not None
    tts_ok = importlib.util.find_spec("edge_tts") is not None
    return {
        "nlu_ready": True,
        "text_fallback_ready": True,
        "vad_installed": vad_ok,
        "stt_installed": stt_ok,
        "tts_installed": tts_ok,
        "audio_pipeline_ready": vad_ok and stt_ok,
    }


@router.post("/voice-test", response_model=VoiceResponse)
def test_voice_agent(payload: VoiceInput) -> VoiceResponse:
    """Run the Voice and Conversation Agent directly on text or audio."""
    agent = VoiceConversationAgent()
    return agent.process(payload)


@router.post("/voice-upload", response_model=OrchestratorResponse)
async def orchestrate_voice_upload(
    session_key: str = Form("default"),
    synthesize_speech: bool = Form(False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> OrchestratorResponse:
    """Upload a 16-bit WAV audio clip and run it through Voice + LangGraph Orchestrator."""
    audio_bytes = await file.read()
    agent = ReActOrchestratorAgent()
    return agent.run(
        db,
        OrchestratorRequest(
            session_key=session_key,
            audio_bytes=audio_bytes,
            synthesize_speech=synthesize_speech,
        ),
    )


@router.post("/chat", response_model=OrchestratorResponse)
def orchestrate_turn(
    payload: OrchestratorRequest,
    db: Session = Depends(get_db),
) -> OrchestratorResponse:
    """Execute one turn through the LangGraph ReAct orchestrator."""
    agent = ReActOrchestratorAgent()
    return agent.run(db, payload)


@router.get("/sessions/{session_key}", response_model=SessionContextData)
def read_session_context(
    session_key: str,
    customer_id: int | None = None,
    db: Session = Depends(get_db),
) -> SessionContextData:
    """Retrieve isolated shared session memory for a session."""
    return get_session_context(db, session_key=session_key, customer_id=customer_id)


@router.get("/tools")
def list_orchestrator_tools(db: Session = Depends(get_db)) -> list[dict[str, str]]:
    """List all registered LangGraph tools and their descriptions."""
    toolkit = OrchestratorToolkit(db=db)
    return [
        {"name": tool.name, "description": tool.description}
        for tool in toolkit.as_langchain_tools()
    ]
