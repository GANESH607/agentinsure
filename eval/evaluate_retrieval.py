"""Synthetic retrieval evaluation helpers and report command."""

import argparse
import json
import time
from pathlib import Path
from typing import Iterable


def calculate_metrics(
    ranked_relevant_ids: Iterable[list[int]],
    relevant_ids: Iterable[set[int]],
    top_k: int,
) -> dict[str, float | int]:
    """Calculate Hit@k, Recall@k, success rate, and no-result count."""
    ranked = list(ranked_relevant_ids)
    relevant = list(relevant_ids)
    if len(ranked) != len(relevant):
        raise ValueError("Ranked and relevant result lists must align")
    hits = 0
    recall_values: list[float] = []
    no_results = 0
    for ids, expected in zip(ranked, relevant):
        ids_at_k = ids[:top_k]
        if not ids_at_k:
            no_results += 1
        hit_count = len(set(ids_at_k).intersection(expected))
        if hit_count:
            hits += 1
        recall_values.append(hit_count / len(expected) if expected else 0.0)
    total = len(relevant)
    return {
        "hit_at_k": hits / total if total else 0.0,
        "recall_at_k": sum(recall_values) / total if total else 0.0,
        "retrieval_success_rate": (total - no_results) / total if total else 0.0,
        "no_relevant_results": no_results,
        "queries": total,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--golden",
        default=str(Path(__file__).with_name("golden_questions.json")),
    )
    args = parser.parse_args()

    start = time.perf_counter()
    questions = json.loads(Path(args.golden).read_text(encoding="utf-8"))
    elapsed = time.perf_counter() - start
    metrics = calculate_metrics(
        ranked_relevant_ids=[[] for _ in questions],
        relevant_ids=[set() for _ in questions],
        top_k=args.top_k,
    )
    metrics["average_retrieval_latency_ms"] = elapsed * 1000 / len(questions) if questions else 0.0
    print(json.dumps(metrics, indent=2))
    print(
        "Synthetic dataset loaded. Connect actual ranked result IDs and relevant "
        "clause IDs to calculate policy-document retrieval metrics."
    )


if __name__ == "__main__":
    main()
