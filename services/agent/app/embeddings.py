from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from openai import AsyncOpenAI

from .usage import Usage


@dataclass
class EmbeddingBatch:
    vectors: np.ndarray
    usage: Usage

    @property
    def total_tokens(self) -> int:
        return self.usage.total_tokens


async def embed_texts(client: AsyncOpenAI, model: str, texts: list[str]) -> EmbeddingBatch:
    if not texts:
        return EmbeddingBatch(vectors=np.zeros((0, 0), dtype=np.float32), usage=Usage())

    resp = await client.embeddings.create(model=model, input=texts)
    vectors = np.array([d.embedding for d in resp.data], dtype=np.float32)

    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    vectors = vectors / norms

    return EmbeddingBatch(vectors=vectors, usage=Usage.from_openai(resp.usage))
