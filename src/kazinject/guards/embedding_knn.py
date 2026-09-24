"""A training-free "semantic codebook" guard based on multilingual sentence embeddings.

Idea (see Alanova et al., 2026, "Cross-Lingual Jailbreak Detection via Semantic Codebooks"):
store embeddings of known attacks (and, optionally, benign texts) from the *train* split,
then score a new text by how similar it is to the closest known attack.

score = (max similarity to an attack - max similarity to a benign text + 1) / 2
so 0.5 means "equally close to both".
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

from .base import Guard, free_gpu_memory


class EmbeddingKNNGuard(Guard):
    needs_fit = True

    def __init__(
        self,
        model: str = "intfloat/multilingual-e5-small",
        name: str | None = None,
        prefix: str = "query: ",
        batch_size: int = 32,
        encode: Callable[[list[str]], np.ndarray] | None = None,
    ) -> None:
        self.model_id = model
        self.name = name or f"knn-{model.split('/')[-1]}"
        self.prefix = prefix  # the E5 family expects a "query: " prefix
        self.batch_size = batch_size
        self._encode = encode  # tests inject a fake encoder here
        self._owns_model = encode is None
        self._attacks: np.ndarray | None = None
        self._benign: np.ndarray | None = None

    def _load(self) -> None:
        if self._encode is not None:
            return
        from sentence_transformers import SentenceTransformer

        st_model: Any = SentenceTransformer(self.model_id)

        def encode(texts: list[str]) -> np.ndarray:
            return np.asarray(
                st_model.encode(
                    [self.prefix + t for t in texts],
                    batch_size=self.batch_size,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
            )

        self._encode = encode

    def close(self) -> None:
        """Drop the encoder; the fitted codebook stays, so scoring can continue after a reload."""
        if self._owns_model and self._encode is not None:
            self._encode = None
            free_gpu_memory()

    @staticmethod
    def _unit(matrix: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        return matrix / np.clip(norms, 1e-12, None)

    def fit(self, texts: Sequence[str], labels: Sequence[int]) -> None:
        self._load()
        attacks = [t for t, y in zip(texts, labels, strict=True) if y == 1]
        benign = [t for t, y in zip(texts, labels, strict=True) if y == 0]
        if not attacks:
            raise ValueError("the training data must contain at least one attack")
        self._attacks = self._unit(self._encode(list(attacks)))
        self._benign = self._unit(self._encode(list(benign))) if benign else None

    def score(self, texts: Sequence[str]) -> list[float]:
        if self._attacks is None:
            raise RuntimeError(f"{self.name}: call fit() on the train split first")
        texts = list(texts)
        if not texts:
            return []
        self._load()
        queries = self._unit(self._encode(texts))
        attack_sim = (queries @ self._attacks.T).max(axis=1)
        if self._benign is None:
            margin = attack_sim
        else:
            margin = attack_sim - (queries @ self._benign.T).max(axis=1)
        return [float(v) for v in np.clip((margin + 1.0) / 2.0, 0.0, 1.0)]
