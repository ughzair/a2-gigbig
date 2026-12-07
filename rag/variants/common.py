"""Shared helpers. A variant is: run(index, query: Query) -> ranked [(item_id, score)]."""
from __future__ import annotations

from dataclasses import dataclass, field

from rag.embed import rerank
from rag.index.store import Index, rrf


@dataclass
class Query:
    job_text: str
    requirements: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    industry: str = ""

    def parts(self) -> list[str]:
        return self.requirements or [self.job_text]


def merge_round_robin(rankings: list[list[tuple[str, float]]]) -> list[tuple[str, float]]:
    """Interleave per-requirement results so every requirement reaches the top k."""
    out: dict[str, float] = {}
    for depth in range(max((len(r) for r in rankings), default=0)):
        for ranking in rankings:
            if depth < len(ranking):
                iid = ranking[depth][0]
                out.setdefault(iid, 1.0 / (len(out) + 1))
    return list(out.items())


def hybrid(index: Index, text: str) -> list[tuple[str, float]]:
    return rrf(index.dense(text), index.sparse(text))


def reranked(index: Index, text: str, candidates: list[tuple[str, float]],
             top: int = 20) -> list[tuple[str, float]]:
    ids = [i for i, _ in candidates[:top]]
    scores = rerank(text, [index.items[i]["text"][:1200] for i in ids])
    return sorted(zip(ids, scores), key=lambda x: -x[1])


def boost_outcomes(index: Index, ranking: list[tuple[str, float]],
                   weight: float = 0.15) -> list[tuple[str, float]]:
    boosted = [(iid, 1.0 / (rank + 1) + weight * index.win_score(iid))
               for rank, (iid, _) in enumerate(ranking)]
    return sorted(boosted, key=lambda x: -x[1])
