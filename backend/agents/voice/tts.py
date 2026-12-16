"""Text-to-speech output using edge-tts."""

import asyncio
import logging
from pathlib import Path
import tempfile

from agentinsure_core.config.settings import settings
from agentinsure_core.errors import ApplicationError

logger = logging.getLogger(__name__)


class EdgeTTSSynthesizer:
    """Synthesizes English speech output using edge-tts."""

    def __init__(self, voice: str | None = None) -> None:
        self.voice = voice or settings.voice_tts_voice

    async def _synthesize_async(self, text: str, output_path: str) -> str:
        try:
            import edge_tts
        except ImportError as exc:
            raise ApplicationError(
                "edge-tts is not installed; install edge-tts for speech synthesis",
                status_code=503,
            ) from exc

        communicator = edge_tts.Communicate(text, self.voice)
        await communicator.save(output_path)
        return output_path

    def synthesize(self, text: str, output_path: str | None = None) -> str:
        """Generate a speech audio file from text and return its path."""
        if not text.strip():
            raise ApplicationError("Cannot synthesize empty text", status_code=422)

        target = output_path
        if target is None:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                target = tmp.name

        Path(target).parent.mkdir(parents=True, exist_ok=True)
        try:
            asyncio.run(self._synthesize_async(text, target))
        except RuntimeError:
            # Handle environments where an event loop is already running.
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(self._synthesize_async(text, target))
            finally:
                loop.close()

        logger.info("EdgeTTSSynthesizer wrote audio to %s", target)
        return target
