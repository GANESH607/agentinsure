"""Voice and Conversation Agent orchestrating VAD, STT, NLU, session context, and TTS."""

import logging
from typing import Protocol

from agents.voice.nlu import extract_attributes
from agents.voice.schemas import (
    ExtractedAttributes,
    SessionContext,
    VoiceInput,
    VoiceResponse,
)
from agents.voice.stt import FasterWhisperSTT
from agents.voice.tts import EdgeTTSSynthesizer
from agents.voice.vad import SileroVADProcessor

logger = logging.getLogger(__name__)


class VADProtocol(Protocol):
    def has_speech(
        self, audio_path: str | None = None, audio_bytes: bytes | None = None
    ) -> bool: ...


class STTProtocol(Protocol):
    def transcribe(
        self,
        audio_path: str | None = None,
        audio_bytes: bytes | None = None,
        language: str = "en",
    ) -> str: ...


class TTSProtocol(Protocol):
    def synthesize(self, text: str, output_path: str | None = None) -> str: ...


class VoiceConversationAgent:
    """Handles audio or text input, extracts attributes, manages session context, and outputs TTS."""

    def __init__(
        self,
        vad: VADProtocol | None = None,
        stt: STTProtocol | None = None,
        tts: TTSProtocol | None = None,
    ) -> None:
        self.vad = vad or SileroVADProcessor()
        self.stt = stt or FasterWhisperSTT()
        self.tts = tts or EdgeTTSSynthesizer()
        self._sessions: dict[str, SessionContext] = {}

    def get_session(self, session_id: str) -> SessionContext:
        if session_id not in self._sessions:
            self._sessions[session_id] = SessionContext(session_id=session_id)
        return self._sessions[session_id]

    def _merge_attributes(
        self,
        existing: ExtractedAttributes,
        incoming: ExtractedAttributes,
    ) -> ExtractedAttributes:
        return ExtractedAttributes(
            age=incoming.age if incoming.age is not None else existing.age,
            dependents=(
                incoming.dependents
                if incoming.dependents is not None
                else existing.dependents
            ),
            budget=incoming.budget if incoming.budget is not None else existing.budget,
            insurance_requirement=(
                incoming.insurance_requirement
                if incoming.insurance_requirement is not None
                else existing.insurance_requirement
            ),
            customer_intent=(
                incoming.customer_intent
                if incoming.customer_intent != "unknown"
                else existing.customer_intent
            ),
        )

    def _build_reply(self, ctx: SessionContext) -> str:
        attrs = ctx.attributes
        intent = attrs.customer_intent
        if intent == "greeting":
            return "Hello! How can I assist you with your insurance questions today?"
        if intent == "callback_request":
            return "I have noted your callback request. Please confirm your preferred time and contact details."
        if intent == "claim_status":
            return "I can help check your claim status. Please share your claim number."
        if intent == "renewal_request":
            return "I can assist with your policy renewal once you confirm your policy ID."
        if intent == "recommendation_request":
            details = []
            if attrs.insurance_requirement:
                details.append(f"type={attrs.insurance_requirement}")
            if attrs.age is not None:
                details.append(f"age={attrs.age}")
            if attrs.dependents is not None:
                details.append(f"dependents={attrs.dependents}")
            if attrs.budget is not None:
                details.append(f"budget={attrs.budget}")
            summary = ", ".join(details) if details else "your preferences"
            return f"Got it. I will look for insurance plans matching {summary}."
        if intent == "policy_inquiry":
            return "I have captured your policy question and can check the relevant policy clauses."
        return "Could you please share more details about the insurance coverage or help you need?"

    def process(self, payload: VoiceInput) -> VoiceResponse:
        """Process audio (with VAD + STT) or text fallback, update session context, and optionally synthesize TTS."""
        session = self.get_session(payload.session_id)

        if payload.audio_path or payload.audio_bytes:
            input_mode = "audio"
            speech_detected = self.vad.has_speech(
                audio_path=payload.audio_path,
                audio_bytes=payload.audio_bytes,
            )
            if not speech_detected:
                reply = "No speech was detected in the audio. Please try speaking again or enter text."
                return VoiceResponse(
                    session_id=payload.session_id,
                    input_mode="audio",
                    speech_detected=False,
                    transcript="",
                    intent=session.attributes.customer_intent,
                    extracted_attributes=session.attributes,
                    session_context=session,
                    reply_text=reply,
                    tts_audio_path=None,
                )
            transcript = self.stt.transcribe(
                audio_path=payload.audio_path,
                audio_bytes=payload.audio_bytes,
                language=payload.language,
            )
        else:
            input_mode = "text"
            speech_detected = True
            transcript = (payload.text or "").strip()

        extracted = extract_attributes(transcript)
        session.turn_count += 1
        session.history.append(transcript)
        session.attributes = self._merge_attributes(session.attributes, extracted)
        reply_text = self._build_reply(session)

        tts_path: str | None = None
        if payload.synthesize_speech:
            tts_path = self.tts.synthesize(reply_text, output_path=payload.tts_output_path)

        logger.info(
            "VoiceConversationAgent processed session=%s mode=%s intent=%s",
            payload.session_id,
            input_mode,
            extracted.customer_intent,
        )
        return VoiceResponse(
            session_id=payload.session_id,
            input_mode=input_mode,  # type: ignore[arg-type]
            speech_detected=speech_detected,
            transcript=transcript,
            intent=extracted.customer_intent,
            extracted_attributes=extracted,
            session_context=session,
            reply_text=reply_text,
            tts_audio_path=tts_path,
        )
