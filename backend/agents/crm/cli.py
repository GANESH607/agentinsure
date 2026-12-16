"""Standalone CLI for the CRM and Workflow Agent."""

import argparse
import json
import sys

from agentinsure_core.database.session import SessionLocal
from agentinsure_core.logging import configure_logging
from agents.crm.agent import CRMAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run AgentInsure CRM Agent")
    parser.add_argument(
        "action",
        choices=[
            "log_interaction",
            "upsert_lead",
            "schedule_callback",
            "trigger_renewal",
            "claim_status",
        ],
    )
    parser.add_argument("--payload", required=True, help="JSON payload for the CRM action")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = build_parser().parse_args(argv)
    payload = json.loads(args.payload)
    agent = CRMAgent()
    with SessionLocal() as db:
        result = agent.execute(db, args.action, payload)
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
