from __future__ import annotations

import logging
from functools import lru_cache
from typing import List

import numpy as np
from sentence_transformers import SentenceTransformer

from config import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    logger.info("Loading embedding model: %s", settings.embedding_model)
    return SentenceTransformer(settings.embedding_model)


def embed_text(text: str) -> List[float]:
    model = get_embedding_model()
    vec = model.encode([text], normalize_embeddings=True)
    # vec: shape (1, 384)
    arr = np.asarray(vec[0], dtype=np.float32)
    return arr.tolist()


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = get_embedding_model()
    vecs = model.encode(texts, normalize_embeddings=True)
    arr = np.asarray(vecs, dtype=np.float32)
    return [v.tolist() for v in arr]
