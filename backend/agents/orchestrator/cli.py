"""Standalone CLI for the Stage 4 LangGraph ReAct Orchestrator."""

import argparse
import json
import sys

from agentinsure_core.database.session import SessionLocal
from agentinsure_core.logging import configure_logging
from agents.orchestrator.agent import ReActOrchestratorAgent
from agents.orchestrator.schemas import OrchestratorRequest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run AgentInsure LangGraph ReAct Orchestrator")
    parser.add_argument("--session-key", default="cli-session")
    parser.add_argument("--customer-id", type=int, default=None)
    parser.add_argument("--text", default=None, help="Customer text input")
    parser.add_argument("--audio", default=None, help="Path to 16-bit WAV audio file")
    parser.add_argument("--insurance-type", default=None)
    parser.add_argument("--crm-json", default="{}", help="JSON object of CRM details")
    parser.add_argument("--tts", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = build_parser().parse_args(argv)
    crm_details = json.loads(args.crm_json)
    agent = ReActOrchestratorAgent()
    request = OrchestratorRequest(
        session_key=args.session_key,
        customer_id=args.customer_id,
        text=args.text,
        audio_path=args.audio,
        insurance_type=args.insurance_type,
        crm_details=crm_details,
        synthesize_speech=args.tts,
    )
    with SessionLocal() as db:
        result = agent.run(db, request)
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
