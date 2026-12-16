"""PostgreSQL-backed shared session memory and trace persistence."""

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentinsure_core.database.models import (
    AgentTrace,
    ConversationSession,
    Message,
    SessionMemory,
)
from agentinsure_core.errors import ApplicationError
from agents.memory.schemas import SessionContextData

logger = logging.getLogger(__name__)


def get_session_context(
    db: Session,
    session_key: str,
    customer_id: int | None = None,
) -> SessionContextData:
    """Load an isolated session context by session_key, creating it if absent."""
    clean_key = session_key.strip()
    if not clean_key:
        raise ApplicationError("session_key must not be empty", status_code=422)

    record = db.scalar(
        select(SessionMemory).where(SessionMemory.session_key == clean_key)
    )
    if record is None:
        conv = ConversationSession(customer_id=customer_id, channel="chat", status="active")
        db.add(conv)
        db.flush()
        record = SessionMemory(
            session_key=clean_key,
            session_id=conv.id,
            customer_id=customer_id,
            customer_profile={},
            conversation_history=[],
            previous_questions=[],
            insurance_preferences={},
            extracted_attributes={},
            sentiment="neutral",
            previous_agent_actions=[],
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        logger.info("Created isolated session memory session_key=%s", clean_key)
    elif customer_id is not None and record.customer_id is not None and record.customer_id != customer_id:
        raise ApplicationError(
            "Session isolation violation: session belongs to a different customer",
            status_code=403,
        )

    return SessionContextData(
        session_key=record.session_key,
        session_id=record.session_id,
        customer_id=record.customer_id,
        customer_profile=dict(record.customer_profile or {}),
        conversation_history=list(record.conversation_history or []),
        previous_questions=list(record.previous_questions or []),
        insurance_preferences=dict(record.insurance_preferences or {}),
        extracted_attributes=dict(record.extracted_attributes or {}),
        sentiment=record.sentiment or "neutral",
        previous_agent_actions=list(record.previous_agent_actions or []),
    )


def save_session_context(db: Session, context: SessionContextData) -> SessionContextData:
    """Persist updated shared session memory for a single isolated session."""
    record = db.scalar(
        select(SessionMemory).where(SessionMemory.session_key == context.session_key)
    )
    if record is None:
        get_session_context(db, context.session_key, customer_id=context.customer_id)
        record = db.scalar(
            select(SessionMemory).where(SessionMemory.session_key == context.session_key)
        )
        assert record is not None

    if (
        context.customer_id is not None
        and record.customer_id is not None
        and record.customer_id != context.customer_id
    ):
        raise ApplicationError(
            "Session isolation violation: cannot overwrite another customer's session",
            status_code=403,
        )

    if context.customer_id is not None and record.customer_id is None:
        record.customer_id = context.customer_id
    record.customer_profile = context.customer_profile
    record.conversation_history = context.conversation_history
    record.previous_questions = context.previous_questions
    record.insurance_preferences = context.insurance_preferences
    record.extracted_attributes = context.extracted_attributes
    record.sentiment = context.sentiment
    record.previous_agent_actions = context.previous_agent_actions
    db.commit()
    db.refresh(record)
    logger.info("Saved session memory session_key=%s", context.session_key)
    return SessionContextData(
        session_key=record.session_key,
        session_id=record.session_id,
        customer_id=record.customer_id,
        customer_profile=dict(record.customer_profile or {}),
        conversation_history=list(record.conversation_history or []),
        previous_questions=list(record.previous_questions or []),
        insurance_preferences=dict(record.insurance_preferences or {}),
        extracted_attributes=dict(record.extracted_attributes or {}),
        sentiment=record.sentiment or "neutral",
        previous_agent_actions=list(record.previous_agent_actions or []),
    )


def append_session_messages(
    db: Session,
    session_id: int | None,
    user_text: str,
    assistant_text: str,
) -> None:
    """Persist user and assistant messages to the Stage 1 messages table."""
    if session_id is None:
        return
    db.add(Message(session_id=session_id, role="user", content=user_text))
    db.add(Message(session_id=session_id, role="assistant", content=assistant_text))
    db.commit()


def record_agent_trace(
    db: Session,
    session_id: int | None,
    agent_name: str,
    status: str,
    input_data: dict[str, Any],
    output_data: dict[str, Any],
    duration_ms: int | None = None,
) -> int:
    """Record a concise, non-sensitive agent execution trace in PostgreSQL."""
    trace = AgentTrace(
        session_id=session_id,
        agent_name=agent_name,
        status=status,
        input_data=input_data,
        output_data=output_data,
        duration_ms=duration_ms,
    )
    db.add(trace)
    db.commit()
    db.refresh(trace)
    return trace.id
