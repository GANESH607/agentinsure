"""Standalone CLI for the Voice and Conversation Agent."""

import argparse
import json
import sys

from agentinsure_core.logging import configure_logging
from agents.voice.agent import VoiceConversationAgent
from agents.voice.schemas import VoiceInput


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run AgentInsure Voice and Conversation Agent")
    parser.add_argument("--session-id", default="cli-session")
    parser.add_argument("--text", default=None, help="Text fallback input")
    parser.add_argument("--audio", default=None, help="Path to 16-bit WAV audio file")
    parser.add_argument("--tts", action="store_true", help="Synthesize reply audio with edge-tts")
    parser.add_argument("--tts-out", default=None, help="Output path for synthesized TTS audio")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = build_parser().parse_args(argv)
    agent = VoiceConversationAgent()
    result = agent.process(
        VoiceInput(
            session_id=args.session_id,
            text=args.text,
            audio_path=args.audio,
            synthesize_speech=args.tts,
            tts_output_path=args.tts_out,
        )
    )
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
