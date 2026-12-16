"""Standalone CLI for the Recommendation Agent."""

import argparse
import json
import sys

from agentinsure_core.database.session import SessionLocal
from agentinsure_core.logging import configure_logging
from agents.recommendation.agent import RecommendationAgent
from agents.recommendation.schemas import CustomerProfileInput, RecommendationWeights


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run AgentInsure Recommendation Agent")
    parser.add_argument("--query", type=str, default=None, help="Customer insurance query")
    parser.add_argument("--type", dest="insurance_type", type=str, default=None)
    parser.add_argument("--age", type=int, default=None)
    parser.add_argument("--dependents", type=int, default=0)
    parser.add_argument("--budget", type=float, default=None)
    parser.add_argument("--requirements", nargs="*", default=[])
    parser.add_argument("--viewed", nargs="*", type=int, default=[])
    parser.add_argument(
        "--sentiment",
        choices=["positive", "neutral", "negative", "concerned"],
        default="neutral",
    )
    parser.add_argument("--alpha", type=float, default=0.40)
    parser.add_argument("--beta", type=float, default=0.30)
    parser.add_argument("--gamma", type=float, default=0.20)
    parser.add_argument("--delta", type=float, default=0.10)
    parser.add_argument("--top-k", type=int, default=5)
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = build_parser().parse_args(argv)
    weights = RecommendationWeights(
        alpha=args.alpha,
        beta=args.beta,
        gamma=args.gamma,
        delta=args.delta,
    )
    profile = CustomerProfileInput(
        query=args.query,
        insurance_type=args.insurance_type,
        age=args.age,
        dependents=args.dependents,
        budget=args.budget,
        insurance_requirements=args.requirements,
        viewed_policy_ids=args.viewed,
        sentiment=args.sentiment,
        top_k=args.top_k,
    )
    agent = RecommendationAgent(weights=weights)
    with SessionLocal() as db:
        result = agent.recommend(db, profile)
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
