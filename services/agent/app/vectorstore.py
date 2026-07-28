from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class ChunkMeta:
    file_path: str
    text: str


class VectorStore:
    """In-memory cosine-similarity vector store over a small, fixed set of
    embeddings (the chunks of a single pull request's diff). Embeddings are
    expected to already be L2-normalized, so similarity is a plain dot
    product.
    """

    def __init__(self, vectors: np.ndarray, metas: list[ChunkMeta]):
        self._vectors = vectors
        self._metas = metas

    def top_k(
        self, query: np.ndarray, k: int, exclude_index: int | None = None
    ) -> list[tuple[float, ChunkMeta]]:
        if self._vectors.shape[0] == 0 or k <= 0:
            return []

        sims = self._vectors @ query
        order = np.argsort(-sims)

        results: list[tuple[float, ChunkMeta]] = []
        for idx in order:
            idx = int(idx)
            if exclude_index is not None and idx == exclude_index:
                continue
            results.append((float(sims[idx]), self._metas[idx]))
            if len(results) >= k:
                break
        return results
