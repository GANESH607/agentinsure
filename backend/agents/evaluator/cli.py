"""Standalone CLI for the Grounding Evaluator Agent."""

import argparse
import json
import sys

from agentinsure_core.logging import configure_logging
from agents.evaluator.agent import EvaluatorAgent
from agents.evaluator.schemas import EvaluationRequest, EvidenceChunk


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run AgentInsure Grounding Evaluator Agent")
    parser.add_argument("--answer", required=True, help="Generated answer text to verify")
    parser.add_argument(
        "--chunk",
        action="append",
        default=[],
        help="Retrieved policy chunk text (can be passed multiple times)",
    )
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--max-retries", type=int, default=2)
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = build_parser().parse_args(argv)
    chunks = [
        EvidenceChunk(chunk_id=idx + 1, text=text)
        for idx, text in enumerate(args.chunk)
    ]
    agent = EvaluatorAgent()
    result = agent.evaluate(
        EvaluationRequest(
            answer=args.answer,
            retrieved_chunks=chunks,
            attempt=args.attempt,
            max_retries=args.max_retries,
        )
    )
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
