"""Factory: the shipped variant is chosen in agent/config.yaml (retrieval.variant)."""
from __future__ import annotations

import importlib
import threading

from rag.index.store import Index
from rag.ingest.loaders import load_persona
from rag.variants.common import Query

VARIANTS = {
    "v0": "v0_naive", "v1": "v1_decompose", "v2": "v2_hybrid", "v3": "v3_rerank",
    "v4": "v4_outcome", "v5": "v5_multivector", "v8": "v8_corrective", "v9": "v9_skill_graph",
}
_indexes: dict[str, Index] = {}
_lock = threading.Lock()


def get_index(persona: str) -> Index:
    with _lock:
        if persona not in _indexes:
            _indexes[persona] = Index(persona, load_persona(persona))
        return _indexes[persona]


def retrieve(persona: str, query: Query, variant: str, k: int = 5) -> list[dict]:
    index = get_index(persona)
    run = importlib.import_module(f"rag.variants.{VARIANTS[variant]}").run
    return [{**index.items[i], "score": round(float(s), 4)} for i, s in run(index, query)[:k]]
