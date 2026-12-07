"""Open embedding and reranker models on CPU (fastembed/ONNX), with an in-process cache."""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np

EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
RERANK_MODEL = os.getenv("RERANK_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")
_cache: dict[str, np.ndarray] = {}


@lru_cache
def _embedder():
    from fastembed import TextEmbedding

    return TextEmbedding(EMBED_MODEL, cache_dir=os.getenv("MODEL_CACHE", ".cache/models"))


@lru_cache
def _reranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(RERANK_MODEL, cache_dir=os.getenv("MODEL_CACHE", ".cache/models"))


def embed(texts: list[str]) -> np.ndarray:
    missing = [t for t in dict.fromkeys(texts) if t not in _cache]
    if missing:
        for text, vec in zip(missing, _embedder().embed(missing)):
            _cache[text] = vec / (np.linalg.norm(vec) or 1.0)
    return np.vstack([_cache[t] for t in texts])


def rerank(query: str, docs: list[str]) -> list[float]:
    return [float(s) for s in _reranker().rerank(query, docs)] if docs else []
