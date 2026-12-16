"""Reusable sentence-transformer embedding service."""

from threading import Lock

import numpy as np


class EmbeddingService:
    """Load one embedding model once and normalize every embedding batch."""

    _instance: "EmbeddingService | None" = None
    _lock = Lock()

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model = None

    @classmethod
    def get_instance(cls, model_name: str) -> "EmbeddingService":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(model_name)
            elif cls._instance.model_name != model_name:
                cls._instance = cls(model_name)
        return cls._instance

    def _load(self) -> object:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError("sentence-transformers is not installed") from exc
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        """Embed texts with identical preprocessing and L2 normalization."""
        if not texts:
            raise ValueError("At least one text is required")
        cleaned = [text.strip() for text in texts]
        if any(not text for text in cleaned):
            raise ValueError("Embedding input cannot contain empty text")
        model = self._load()
        embeddings = model.encode(
            cleaned,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        result = np.asarray(embeddings, dtype="float32")
        if result.ndim != 2 or result.shape[0] != len(cleaned):
            raise RuntimeError("Embedding model returned an invalid result shape")
        norms = np.linalg.norm(result, axis=1)
        if np.any(~np.isfinite(norms)) or np.any(norms == 0):
            raise RuntimeError("Embedding model returned invalid vectors")
        return result / np.maximum(norms[:, None], 1e-12)
