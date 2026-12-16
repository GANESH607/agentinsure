"""Silero VAD wrapper for voice activity detection on audio inputs."""

import io
import logging
from pathlib import Path
import wave

import numpy as np

from agentinsure_core.errors import ApplicationError

logger = logging.getLogger(__name__)


def load_wav_mono_float32(
    audio_path: str | None = None,
    audio_bytes: bytes | None = None,
    target_sample_rate: int = 16000,
) -> tuple[np.ndarray, int]:
    """Read WAV audio from a file path or raw bytes into mono float32 samples."""
    if audio_path:
        path = Path(audio_path)
        if not path.exists():
            raise ApplicationError(f"Audio file not found: {audio_path}", status_code=404)
        raw = path.read_bytes()
    elif audio_bytes:
        raw = audio_bytes
    else:
        raise ApplicationError("No audio input provided", status_code=422)

    try:
        with wave.open(io.BytesIO(raw), "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
    except wave.Error as exc:
        raise ApplicationError("Invalid or unsupported WAV audio stream", status_code=422) from exc

    if sample_width != 2:
        raise ApplicationError("Only 16-bit PCM WAV audio is supported", status_code=422)

    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)

    if sample_rate != target_sample_rate and len(samples) > 0:
        duration = len(samples) / sample_rate
        new_length = max(1, int(round(duration * target_sample_rate)))
        old_idx = np.linspace(0, len(samples) - 1, num=len(samples))
        new_idx = np.linspace(0, len(samples) - 1, num=new_length)
        samples = np.interp(new_idx, old_idx, samples).astype(np.float32)
        sample_rate = target_sample_rate

    return samples, sample_rate


class SileroVADProcessor:
    """Detects speech segments using Silero VAD."""

    def __init__(self) -> None:
        self._model = None
        self._get_speech_timestamps = None

    def _load_model(self) -> None:
        if self._model is not None:
            return
        try:
            from silero_vad import get_speech_timestamps, load_silero_vad

            self._model = load_silero_vad()
            self._get_speech_timestamps = get_speech_timestamps
        except ImportError as exc:
            raise ApplicationError(
                "silero-vad is not installed; install silero-vad to enable VAD",
                status_code=503,
            ) from exc

    def has_speech(
        self,
        audio_path: str | None = None,
        audio_bytes: bytes | None = None,
    ) -> bool:
        """Return True if Silero VAD detects speech in the audio input."""
        samples, sample_rate = load_wav_mono_float32(
            audio_path=audio_path,
            audio_bytes=audio_bytes,
            target_sample_rate=16000,
        )
        if len(samples) == 0:
            return False

        self._load_model()
        import torch

        tensor = torch.from_numpy(samples)
        timestamps = self._get_speech_timestamps(
            tensor,
            self._model,
            sampling_rate=sample_rate,
        )
        detected = len(timestamps) > 0
        logger.info("SileroVAD detected_segments=%d", len(timestamps))
        return detected
