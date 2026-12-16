"""Pydantic schemas for the Voice and Conversation Agent."""

from typing import Literal

from pydantic import Field, model_validator

from agentinsure_core.schemas.base import Schema

CustomerIntent = Literal[
    "policy_inquiry",
    "recommendation_request",
    "claim_status",
    "renewal_request",
    "callback_request",
    "greeting",
    "unknown",
]


class ExtractedAttributes(Schema):
    """Structured customer attributes extracted from speech or text."""

    age: int | None = Field(default=None, ge=0, le=120)
    dependents: int | None = Field(default=None, ge=0, le=20)
    budget: float | None = Field(default=None, ge=0.0)
    insurance_requirement: str | None = None
    customer_intent: CustomerIntent = "unknown"


class SessionContext(Schema):
    """Per-session conversation state retained across turns."""

    session_id: str
    turn_count: int = 0
    history: list[str] = Field(default_factory=list)
    attributes: ExtractedAttributes = Field(default_factory=ExtractedAttributes)


class VoiceInput(Schema):
    """Input contract supporting either audio bytes/path or text fallback."""

    session_id: str = Field(default="default", min_length=1, max_length=128)
    audio_path: str | None = None
    audio_bytes: bytes | None = None
    text: str | None = None
    language: str = Field(default="en", min_length=2, max_length=10)
    synthesize_speech: bool = False
    tts_output_path: str | None = None

    @model_validator(mode="after")
    def validate_input_present(self) -> "VoiceInput":
        if not self.audio_path and not self.audio_bytes and not (self.text and self.text.strip()):
            raise ValueError("Provide audio_path, audio_bytes, or non-empty text fallback")
        return self


class VoiceResponse(Schema):
    """Output contract returned by the Voice and Conversation Agent."""

    session_id: str
    input_mode: Literal["audio", "text"]
    speech_detected: bool
    transcript: str
    intent: CustomerIntent
    extracted_attributes: ExtractedAttributes
    session_context: SessionContext
    reply_text: str
    tts_audio_path: str | None = None
