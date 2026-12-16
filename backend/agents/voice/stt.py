"""Speech-to-text wrapper using faster-whisper."""

import logging
from pathlib import Path
import tempfile

from agentinsure_core.config.settings import settings
from agentinsure_core.errors import ApplicationError

logger = logging.getLogger(__name__)


class FasterWhisperSTT:
    """Transcribes English speech using faster-whisper."""

    def __init__(
        self,
        model_size: str | None = None,
        device: str | None = None,
        compute_type: str = "int8",
    ) -> None:
        self.model_size = model_size or settings.voice_stt_model
        self.device = device or settings.voice_stt_device
        self.compute_type = compute_type
        self._model = None

    def _load_model(self) -> None:
        if self._model is not None:
            return
        try:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        except ImportError as exc:
            raise ApplicationError(
                "faster-whisper is not installed; install faster-whisper for speech-to-text",
                status_code=503,
            ) from exc

    def transcribe(
        self,
        audio_path: str | None = None,
        audio_bytes: bytes | None = None,
        language: str = "en",
    ) -> str:
        """Convert speech audio into an English transcript."""
        self._load_model()
        temp_file: str | None = None
        target_path = audio_path

        try:
            if target_path is None:
                if not audio_bytes:
                    raise ApplicationError("No audio provided for transcription", status_code=422)
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    tmp.write(audio_bytes)
                    temp_file = tmp.name
                target_path = temp_file

            segments, _ = self._model.transcribe(target_path, language=language)
            transcript = " ".join(segment.text.strip() for segment in segments).strip()
            logger.info("FasterWhisperSTT transcribed %d characters", len(transcript))
            return transcript
        finally:
            if temp_file:
                Path(temp_file).unlink(missing_ok=True)
