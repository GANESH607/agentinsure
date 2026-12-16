"""Initial SQLAlchemy entities for customer and assistant workflows."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agentinsure_core.database.base import Base


class TimestampMixin:
    """Created and updated timestamps shared by mutable records."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Customer(TimestampMixin, Base):
    """A customer profile shared across application services."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), index=True)
    phone: Mapped[str | None] = mapped_column(String(40), index=True)

    sessions: Mapped[list["ConversationSession"]] = relationship(back_populates="customer")
    policies: Mapped[list["Policy"]] = relationship(back_populates="customer")
    leads: Mapped[list["Lead"]] = relationship(back_populates="customer")
    interactions: Mapped[list["Interaction"]] = relationship(back_populates="customer")
    callbacks: Mapped[list["Callback"]] = relationship(back_populates="customer")
    renewals: Mapped[list["Renewal"]] = relationship(back_populates="customer")
    claims: Mapped[list["Claim"]] = relationship(back_populates="customer")


class ConversationSession(TimestampMixin, Base):
    """A chat or voice conversation session."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="chat")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")

    customer: Mapped[Customer | None] = relationship(back_populates="sessions")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    interactions: Mapped[list["Interaction"]] = relationship(back_populates="session")
    agent_traces: Mapped[list["AgentTrace"]] = relationship(back_populates="session")


class Message(Base):
    """A message belonging to an assistant conversation."""

    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_session_created", "session_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[ConversationSession] = relationship(back_populates="messages")


class Policy(TimestampMixin, Base):
    """An insurance policy belonging to a customer."""

    __tablename__ = "policies"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=True, index=True
    )
    policy_number: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    product_type: Mapped[str] = mapped_column(String(100), nullable=False, default="unknown")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    insurer: Mapped[str | None] = mapped_column(String(200), index=True)
    product_name: Mapped[str | None] = mapped_column(String(200), index=True)
    insurance_type: Mapped[str | None] = mapped_column(String(50), index=True)
    source_filename: Mapped[str | None] = mapped_column(String(300), index=True)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    document_title: Mapped[str | None] = mapped_column(String(300))
    page_count: Mapped[int | None] = mapped_column(Integer)
    processing_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="processing", index=True
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    customer: Mapped[Customer | None] = relationship(back_populates="policies")
    renewals: Mapped[list["Renewal"]] = relationship(back_populates="policy")
    chunks: Mapped[list["Chunk"]] = relationship(back_populates="policy")
    claims: Mapped[list["Claim"]] = relationship(back_populates="policy")


class Chunk(Base):
    """A source text segment reserved for future knowledge workflows."""

    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    policy_id: Mapped[int | None] = mapped_column(
        ForeignKey("policies.id", ondelete="SET NULL"), index=True
    )
    source: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSON, nullable=False, default=dict
    )
    chunk_text: Mapped[str | None] = mapped_column(Text)
    clause_number: Mapped[str | None] = mapped_column(String(100), index=True)
    section_title: Mapped[str | None] = mapped_column(String(300), index=True)
    page_number: Mapped[int | None] = mapped_column(Integer, index=True)
    faiss_vector_id: Mapped[int | None] = mapped_column(Integer, unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    policy: Mapped[Policy | None] = relationship(back_populates="chunks")


class Lead(TimestampMixin, Base):
    """A prospective customer record maintained by the mock CRM."""

    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), index=True)
    phone: Mapped[str | None] = mapped_column(String(40), index=True)
    source: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="new", index=True)

    customer: Mapped[Customer | None] = relationship(back_populates="leads")
    interactions: Mapped[list["Interaction"]] = relationship(back_populates="lead")
    callbacks: Mapped[list["Callback"]] = relationship(back_populates="lead")


class Interaction(Base):
    """A recorded customer or lead interaction."""

    __tablename__ = "interactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )
    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), index=True
    )
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("sessions.id", ondelete="SET NULL"), index=True
    )
    channel: Mapped[str] = mapped_column(String(30), nullable=False)
    interaction_type: Mapped[str] = mapped_column(String(100), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSON, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    customer: Mapped[Customer | None] = relationship(back_populates="interactions")
    lead: Mapped[Lead | None] = relationship(back_populates="interactions")
    session: Mapped[ConversationSession | None] = relationship(back_populates="interactions")


class Callback(TimestampMixin, Base):
    """A requested callback associated with a customer or lead."""

    __tablename__ = "callbacks"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )
    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), index=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="scheduled")
    notes: Mapped[str | None] = mapped_column(Text)

    customer: Mapped[Customer | None] = relationship(back_populates="callbacks")
    lead: Mapped[Lead | None] = relationship(back_populates="callbacks")


class Renewal(TimestampMixin, Base):
    """A policy renewal workflow record."""

    __tablename__ = "renewals"

    id: Mapped[int] = mapped_column(primary_key=True)
    policy_id: Mapped[int] = mapped_column(
        ForeignKey("policies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="initiated")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    policy: Mapped[Policy] = relationship(back_populates="renewals")
    customer: Mapped[Customer] = relationship(back_populates="renewals")


class Claim(TimestampMixin, Base):
    """A claim status record."""

    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    policy_id: Mapped[int | None] = mapped_column(
        ForeignKey("policies.id", ondelete="SET NULL"), index=True
    )
    claim_number: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="submitted", index=True)
    description: Mapped[str | None] = mapped_column(Text)

    customer: Mapped[Customer] = relationship(back_populates="claims")
    policy: Mapped[Policy | None] = relationship(back_populates="claims")


class EvaluationRun(Base):
    """Metadata for a future assistant evaluation run."""

    __tablename__ = "evaluation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    agent_traces: Mapped[list["AgentTrace"]] = relationship(back_populates="evaluation_run")


class AgentTrace(Base):
    """An extensible record of assistant-agent execution metadata."""

    __tablename__ = "agent_traces"
    __table_args__ = (Index("ix_agent_traces_session_created", "session_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("sessions.id", ondelete="SET NULL"), index=True
    )
    evaluation_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("evaluation_runs.id", ondelete="SET NULL"), index=True
    )
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="completed")
    input_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    output_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped[ConversationSession | None] = relationship(back_populates="agent_traces")
    evaluation_run: Mapped[EvaluationRun | None] = relationship(
        back_populates="agent_traces"
    )


class SessionMemory(TimestampMixin, Base):
    """Persistent shared session memory isolated per session_key."""

    __tablename__ = "session_memories"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("sessions.id", ondelete="SET NULL"), index=True
    )
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), index=True
    )
    customer_profile: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    conversation_history: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    previous_questions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    insurance_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    extracted_attributes: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    sentiment: Mapped[str] = mapped_column(String(30), nullable=False, default="neutral")
    previous_agent_actions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )


class User(TimestampMixin, Base):
    """Registered application user authenticated via email and OTP."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class EmailOTP(Base):
    """Time-limited 6-digit email verification OTP."""

    __tablename__ = "email_otps"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    otp_code: Mapped[str] = mapped_column(String(10), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
