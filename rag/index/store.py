"""Per-persona index: Qdrant for dense vectors, BM25 for exact terms, a skill graph for V9."""
from __future__ import annotations

import os
import re
import uuid
from collections import defaultdict

from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi

from agent.skills import named_skills
from rag.embed import embed
from rag.ingest.loaders import chunk


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9+#./]+", text.lower())


class Index:
    def __init__(self, persona: str, items: list[dict]):
        self.persona = persona
        url = os.getenv("QDRANT_URL")
        self.client = QdrantClient(url=url) if url else QdrantClient(":memory:")
        self.collection = f"pf_{persona.replace('@', '_')}_{uuid.uuid4().hex[:6]}"
        self.items: dict[str, dict] = {}
        self.chunks: list[tuple[str, str]] = []  # (item id, chunk text)
        self.item_skills: dict[str, list[str]] = {}
        self._wins: dict[str, float] = defaultdict(float)
        self.bm25 = None  # built once there is something to index
        self.client.create_collection(
            self.collection,
            vectors_config=models.VectorParams(size=embed(["x"]).shape[1],
                                               distance=models.Distance.COSINE))
        self.add(items)

    def add(self, items: list[dict]) -> None:
        """Incremental: only the new items are embedded; BM25 is rebuilt (cheap)."""
        new_chunks: list[tuple[str, str]] = []
        for item in items:
            if item["id"] in self.items:
                continue
            self.items[item["id"]] = item
            self.item_skills[item["id"]] = named_skills(item["text"])
            if item["type"] == "proposal":
                self._wins[item["project"]] += {"won": 1.0, "replied": 0.5}.get(
                    item["outcome"], 0.0)
            elif item["type"] != "cv":
                new_chunks += [(item["id"], f"{item['title']}. {c}") for c in chunk(item["text"])]
        if not new_chunks:
            return
        start = len(self.chunks)
        vectors = embed([c for _, c in new_chunks])
        self.client.upsert(self.collection, points=[
            models.PointStruct(id=start + i, vector=v.tolist(),
                               payload={"item": iid, "persona": self.persona})
            for i, ((iid, _), v) in enumerate(zip(new_chunks, vectors))])
        self.chunks += new_chunks
        self.bm25 = BM25Okapi([tokens(c) for _, c in self.chunks])

    def dense(self, query: str, limit: int = 40) -> list[tuple[str, float]]:
        hits = self.client.query_points(self.collection, query=embed([query])[0].tolist(),
                                        limit=limit).points
        return _best_per_item([(self.chunks[h.id][0], h.score) for h in hits])

    def sparse(self, query: str, limit: int = 40) -> list[tuple[str, float]]:
        if self.bm25 is None:
            return []
        scores = self.bm25.get_scores(tokens(query))
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:limit]
        return _best_per_item([(self.chunks[i][0], float(scores[i])) for i in order
                               if scores[i] > 0])

    def win_score(self, item_id: str) -> float:
        """0..1: how often past proposals about this project won or got replies."""
        top = max(self._wins.values(), default=0) or 1.0
        return self._wins.get(self.items[item_id]["project"], 0.0) / top

    def projects_with(self, skill: str) -> set[str]:
        return {self.items[i]["project"] for i, s in self.item_skills.items()
                if skill in s and self.items[i]["type"] not in ("proposal", "cv")}


def _best_per_item(pairs: list[tuple[str, float]]) -> list[tuple[str, float]]:
    best: dict[str, float] = {}
    for iid, score in pairs:
        best[iid] = max(score, best.get(iid, score))
    return sorted(best.items(), key=lambda x: -x[1])


def rrf(*rankings: list[tuple[str, float]], k: int = 60) -> list[tuple[str, float]]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, (iid, _) in enumerate(ranking):
            scores[iid] += 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: -x[1])
