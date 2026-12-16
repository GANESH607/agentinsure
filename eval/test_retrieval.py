"""Retrieval metric unit tests."""

from evaluate_retrieval import calculate_metrics


def test_hit_recall_and_no_result_metrics():
    metrics = calculate_metrics(
        ranked_relevant_ids=[[3, 1, 2], [], [2]],
        relevant_ids=[{1, 3}, {4}, {2}],
        top_k=3,
    )
    assert metrics["hit_at_k"] == 2 / 3
    assert metrics["no_relevant_results"] == 1
