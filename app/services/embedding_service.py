from __future__ import annotations

import logging

import numpy as np

try:
    from sentence_transformers import SentenceTransformer
except Exception:  # pragma: no cover
    SentenceTransformer = None

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or settings.embedding_model
        self.model = None

    def _ensure_model(self):
        if self.model is None and SentenceTransformer is not None:
            self.model = SentenceTransformer(self.model_name, local_files_only=True)

    def embed_text(self, text: str) -> list[float] | None:
        if not text:
            return None
        try:
            self._ensure_model()
            if self.model is not None:
                vector = self.model.encode(text, normalize_embeddings=True)
                return np.asarray(vector, dtype=float).tolist()
        except Exception:
            logger.warning("Local embedding model unavailable; semantic mapping requires review")
        return None

    def cosine_similarity(self, left: list[float], right: list[float]) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0
        left_array = np.asarray(left, dtype=float)
        right_array = np.asarray(right, dtype=float)
        dot = float(np.dot(left_array, right_array))
        left_norm = float(np.linalg.norm(left_array))
        right_norm = float(np.linalg.norm(right_array))
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return dot / (left_norm * right_norm)
