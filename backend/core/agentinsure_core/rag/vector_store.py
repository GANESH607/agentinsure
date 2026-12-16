"""Persistent FAISS inner-product vector store."""

from pathlib import Path
from threading import Lock

import numpy as np


class FaissVectorStore:
    """Manage a persistent IndexFlatIP and PostgreSQL-compatible vector IDs."""

    def __init__(self, index_dir: str | Path) -> None:
        self.index_dir = Path(index_dir)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.index_dir / "policy_index.faiss"
        self._lock = Lock()
        self._index = None
        self._dimension: int | None = None
        self._load()

    def _load(self) -> None:
        try:
            import faiss
        except ImportError as exc:
            raise RuntimeError("faiss-cpu is not installed") from exc
        if self.index_path.exists():
            self._index = faiss.read_index(str(self.index_path))
            self._dimension = int(self._index.d)
        else:
            self._dimension = None
            self._index = None

    def add(self, vectors: np.ndarray) -> list[int]:
        """Append normalized vectors and return their sequential FAISS IDs."""
        if vectors.ndim != 2 or vectors.shape[0] == 0:
            raise ValueError("Vectors must be a non-empty two-dimensional array")
        vectors = np.asarray(vectors, dtype="float32")
        try:
            import faiss
        except ImportError as exc:
            raise RuntimeError("faiss-cpu is not installed") from exc

        with self._lock:
            if self._dimension is None:
                self._dimension = int(vectors.shape[1])
                self._index = faiss.IndexFlatIP(self._dimension)
            elif int(vectors.shape[1]) != self._dimension:
                raise ValueError(
                    f"Expected {self._dimension} embedding dimensions, got {vectors.shape[1]}"
                )
            start = int(self._index.ntotal)
            self._index.add(vectors)
            ids = list(range(start, start + vectors.shape[0]))
            faiss.write_index(self._index, str(self.index_path))
        return ids

    def reload(self) -> None:
        """Reload the index from disk to include documents ingested by other requests."""
        with self._lock:
            self._load()

    def search(self, query: np.ndarray, top_k: int = 5) -> tuple[list[int], list[float]]:
        """Return vector IDs and inner-product scores for a query."""
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        if self._index is None or int(self._index.ntotal) == 0:
            return [], []
        query = np.asarray(query, dtype="float32")
        if query.ndim == 1:
            query = query.reshape(1, -1)
        if int(query.shape[1]) != self._dimension:
            raise ValueError("Query embedding dimension does not match the index")
        try:
            import faiss
        except ImportError as exc:
            raise RuntimeError("faiss-cpu is not installed") from exc
        del faiss
        with self._lock:
            scores, vector_ids = self._index.search(query, top_k)
        valid = []
        valid_scores = []
        for vector_id, score in zip(vector_ids[0].tolist(), scores[0].tolist()):
            if vector_id >= 0:
                valid.append(int(vector_id))
                valid_scores.append(float(score))
        return valid, valid_scores

    @property
    def ntotal(self) -> int:
        return 0 if self._index is None else int(self._index.ntotal)
