"""Stage 4 integration tests for LangGraph ReAct Orchestrator."""

import io
import wave

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agentinsure_core.database.base import Base
from agentinsure_core.database.models import AgentTrace, Callback, Interaction, Lead
from agentinsure_core.errors import ApplicationError
from agentinsure_core.schemas.rag import RetrievalRequest, RetrievalResult
from agents.evaluator.agent import SAFE_FALLBACK_RESPONSE
from agents.memory import get_session_context
from agents.orchestrator import (
    TOOL_REGISTRY_NAMES,
    OrchestratorRequest,
    OrchestratorToolkit,
    ReActOrchestratorAgent,
)
from agents.voice.agent import VoiceConversationAgent
from agents.voice.vad import load_wav_mono_float32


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


def _mock_retriever(db, request: RetrievalRequest) -> list[RetrievalResult]:
    return [
        RetrievalResult(
            chunk_id=201,
            policy_id=11,
            insurer="AgentInsure",
            product_name="Complete Health Shield",
            insurance_type="health",
            section_title="Maternity Benefits",
            clause_number="3.2",
            page_number=1,
            chunk_text=(
                "Maternity expenses have a 24 month continuous waiting period. "
                "Family floater hospitalization covers spouse and dependent children."
            ),
            similarity_score=0.91,
        ),
        RetrievalResult(
            chunk_id=202,
            policy_id=12,
            insurer="Acme Health",
            product_name="Basic Term Plan",
            insurance_type="term_life",
            section_title="Eligibility",
            clause_number="1.1",
            page_number=1,
            chunk_text="Individual term life coverage without maternity benefits.",
            similarity_score=0.55,
        ),
    ]


class _StubVAD:
    def has_speech(self, audio_path=None, audio_bytes=None) -> bool:
        load_wav_mono_float32(audio_path=audio_path, audio_bytes=audio_bytes)
        return True


class _StubSTT:
    def transcribe(self, audio_path=None, audio_bytes=None, language="en") -> str:
        return "We are a family of four looking for health insurance with maternity coverage."


class _StubTTS:
    def synthesize(self, text: str, output_path=None) -> str:
        return output_path or "voice_reply.mp3"


def _make_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


def test_all_ten_tools_registered_with_descriptions(db_session):
    toolkit = OrchestratorToolkit(db=db_session, retriever=_mock_retriever)
    tools = toolkit.as_langchain_tools()
    names = {t.name for t in tools}
    assert names == set(TOOL_REGISTRY_NAMES)
    for tool in tools:
        assert tool.description.strip()
        assert tool.args_schema is not None


def test_text_workflow_recommendation_then_callback(db_session):
    agent = ReActOrchestratorAgent(retriever=_mock_retriever)

    # Turn 1: Family of four requests health insurance with maternity coverage
    turn1 = agent.run(
        db_session,
        OrchestratorRequest(
            session_key="family-sess-1",
            text="We are a family of four looking for health insurance with maternity coverage.",
        ),
    )
    assert turn1.intent == "recommendation"
    assert turn1.extracted_attributes.dependents == 3
    assert turn1.extracted_attributes.insurance_requirement == "health"
    assert turn1.grounded is True
    assert turn1.evaluation_action == "accept"
    assert len(turn1.recommendations) >= 1
    assert turn1.recommendations[0].product_name == "Complete Health Shield"
    assert turn1.supporting_clauses[0].clause_number == "3.2"
    assert "maternity" in turn1.session_context.insurance_preferences.get("requirements", [])

    # Turn 2: Customer requests a callback in the same session
    turn2 = agent.run(
        db_session,
        OrchestratorRequest(
            session_key="family-sess-1",
            text="Please schedule a callback for me.",
            crm_details={
                "full_name": "Rohan Verma",
                "email": "rohan@example.com",
                "phone": "9876543210",
            },
        ),
    )
    assert turn2.intent == "callback_request"
    executed_tools = [t.tool_name for t in turn2.traces]
    assert "crm_upsert_lead" in executed_tools
    assert "crm_log_interaction" in executed_tools
    assert "crm_schedule_callback" in executed_tools
    # Recommendation should not be invoked unnecessarily on a callback request
    assert "recommend_policies" not in executed_tools

    assert db_session.scalar(select(Lead).where(Lead.email == "rohan@example.com")) is not None
    assert len(db_session.scalars(select(Interaction)).all()) == 1
    assert len(db_session.scalars(select(Callback)).all()) == 1
    assert len(db_session.scalars(select(AgentTrace)).all()) == 2


def test_voice_integration_workflow(db_session):
    voice = VoiceConversationAgent(vad=_StubVAD(), stt=_StubSTT(), tts=_StubTTS())
    agent = ReActOrchestratorAgent(voice_agent=voice, retriever=_mock_retriever)

    res = agent.run(
        db_session,
        OrchestratorRequest(
            session_key="voice-sess-1",
            audio_bytes=_make_wav_bytes(),
            synthesize_speech=True,
            tts_output_path="reply.mp3",
        ),
    )
    assert res.input_mode == "audio"
    assert res.intent == "recommendation"
    assert res.grounded is True
    assert res.tts_audio_path == "reply.mp3"
    assert len(res.recommendations) >= 1


def test_evaluator_retry_limit_triggers_safe_fallback(db_session):
    agent = ReActOrchestratorAgent(
        retriever=_mock_retriever,
        answer_generator=lambda q, chunks, fb: "Maternity coverage has a 1 day waiting period and 999999 bonus.",
    )
    res = agent.run(
        db_session,
        OrchestratorRequest(
            session_key="fallback-sess-1",
            text="What is the maternity waiting period?",
            max_retries=1,
        ),
    )
    assert res.grounded is False
    assert res.evaluation_action == "fallback"
    assert res.fallback_triggered is True
    assert res.answer == SAFE_FALLBACK_RESPONSE


def test_session_isolation_and_greeting_avoids_unnecessary_agents(db_session):
    agent = ReActOrchestratorAgent(retriever=_mock_retriever)
    greet = agent.run(
        db_session,
        OrchestratorRequest(session_key="cust-1-sess", customer_id=1, text="Hello"),
    )
    assert greet.intent == "greeting"
    assert [t.tool_name for t in greet.traces] == ["get_session_context"]

    with pytest.raises(ApplicationError):
        get_session_context(db_session, session_key="cust-1-sess", customer_id=2)


def test_orchestrator_api_endpoints(api_client):
    tools_res = api_client.get("/api/v1/orchestrator/tools")
    assert tools_res.status_code == 200
    assert len(tools_res.json()) == 10

    chat_res = api_client.post(
        "/api/v1/orchestrator/chat",
        json={"session_key": "api-sess-1", "text": "Hello"},
    )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert body["intent"] == "greeting"
    assert body["session_key"] == "api-sess-1"

    sess_res = api_client.get("/api/v1/orchestrator/sessions/api-sess-1")
    assert sess_res.status_code == 200
    assert sess_res.json()["previous_questions"] == ["Hello"]
