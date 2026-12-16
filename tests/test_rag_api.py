"""FastAPI RAG route tests with external models mocked."""

from unittest.mock import patch

import numpy as np


def test_retrieval_empty_index_returns_empty(api_client):
    with patch(
        "api.services.retrieval_service.EmbeddingService.get_instance"
    ) as embedding_factory:
        embedding_factory.return_value.embed.return_value = np.array(
            [[1.0, 0.0]],
            dtype="float32",
        )
        with patch(
            "api.services.retrieval_service.get_vector_store"
        ) as get_store:
            get_store.return_value.search.return_value = ([], [])
            response = api_client.post(
                "/api/v1/retrieval/search",
                json={"query": "waiting period", "top_k": 5},
            )
    assert response.status_code == 200
    assert response.json() == {"query": "waiting period", "results": []}


def test_question_no_evidence_returns_unsupported(api_client):
    with patch(
        "api.services.rag_service.search_chunks",
        return_value=[],
    ):
        response = api_client.post(
            "/api/v1/questions/ask",
            json={"question": "Are Mars trips covered?", "top_k": 5},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["retrieval_count"] == 0
    assert body["citations"] == []
    assert body["grounded"] is False


def test_document_list_and_missing_document(api_client):
    response = api_client.get("/api/v1/documents")
    assert response.status_code == 200
    assert response.json() == []

    missing = api_client.get("/api/v1/documents/999")
    assert missing.status_code == 404


def test_browser_upload_preflight_allows_frontend_origin(api_client):
    response = api_client.options(
        "/api/v1/documents/upload",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
