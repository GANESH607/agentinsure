"""Unit tests for the Stage 3 Voice and Conversation Agent."""

import io
import wave

import pytest

from agentinsure_core.errors import ApplicationError
from agents.voice import VoiceConversationAgent, VoiceInput, extract_attributes
from agents.voice.vad import load_wav_mono_float32


class _StubVAD:
    def __init__(self, detected: bool = True) -> None:
        self.detected = detected

    def has_speech(self, audio_path=None, audio_bytes=None) -> bool:
        load_wav_mono_float32(audio_path=audio_path, audio_bytes=audio_bytes)
        return self.detected


class _StubSTT:
    def __init__(self, transcript: str) -> None:
        self.transcript = transcript

    def transcribe(self, audio_path=None, audio_bytes=None, language="en") -> str:
        return self.transcript


class _StubTTS:
    def synthesize(self, text: str, output_path=None) -> str:
        return output_path or "stub_reply.mp3"


def _make_wav_bytes(duration_samples: int = 1600, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * duration_samples)
    return buf.getvalue()


def test_attribute_extraction_and_text_fallback_session_context():
    agent = VoiceConversationAgent(vad=_StubVAD(), stt=_StubSTT(""), tts=_StubTTS())

    turn1 = agent.process(
        VoiceInput(
            session_id="sess-1",
            text="Hi, I am 34 years old and looking for a health insurance plan.",
        )
    )
    assert turn1.input_mode == "text"
    assert turn1.intent == "recommendation_request"
    assert turn1.extracted_attributes.age == 34
    assert turn1.extracted_attributes.insurance_requirement == "health"

    # Turn 2 merges dependents and budget into existing session context
    turn2 = agent.process(
        VoiceInput(
            session_id="sess-1",
            text="I have 2 dependents and my budget is 12000.",
        )
    )
    assert turn2.session_context.turn_count == 2
    assert turn2.session_context.attributes.age == 34
    assert turn2.session_context.attributes.dependents == 2
    assert turn2.session_context.attributes.budget == 12000.0
    assert turn2.session_context.attributes.insurance_requirement == "health"


def test_audio_pipeline_with_vad_stt_and_tts():
    wav_bytes = _make_wav_bytes()
    agent = VoiceConversationAgent(
        vad=_StubVAD(detected=True),
        stt=_StubSTT("I am 40 years old, recommend term life insurance under 15k."),
        tts=_StubTTS(),
    )
    res = agent.process(
        VoiceInput(
            session_id="audio-1",
            audio_bytes=wav_bytes,
            synthesize_speech=True,
            tts_output_path="out.mp3",
        )
    )
    assert res.input_mode == "audio"
    assert res.speech_detected is True
    assert res.intent == "recommendation_request"
    assert res.extracted_attributes.age == 40
    assert res.extracted_attributes.budget == 15000.0
    assert res.extracted_attributes.insurance_requirement == "term_life"
    assert res.tts_audio_path == "out.mp3"


def test_audio_no_speech_and_invalid_wav_handling():
    wav_bytes = _make_wav_bytes()
    silent_agent = VoiceConversationAgent(
        vad=_StubVAD(detected=False),
        stt=_StubSTT("ignored"),
        tts=_StubTTS(),
    )
    res = silent_agent.process(VoiceInput(session_id="s-silent", audio_bytes=wav_bytes))
    assert res.speech_detected is False
    assert res.transcript == ""

    with pytest.raises(ApplicationError):
        silent_agent.process(VoiceInput(session_id="s-bad", audio_bytes=b"not-a-wav"))


def test_extract_attributes_claim_intent():
    attrs = extract_attributes("Can you check my claim status?")
    assert attrs.customer_intent == "claim_status"
