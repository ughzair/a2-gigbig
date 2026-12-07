"""V8: corrective loop in LangGraph: retrieve, grade, re-query when weak, refuse when none."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agent.skills import lexicon, skills_in
from rag.variants.common import hybrid, merge_round_robin, reranked

GOOD = -2.0  # cross-encoder logit below this means "does not support the requirement"


class S(TypedDict):
    index: object
    requirement: str
    query: str
    attempts: int
    results: list


def retrieve(s: S):
    ranked = reranked(s["index"], s["query"], hybrid(s["index"], s["query"]), top=15)
    return {"results": ranked, "attempts": s["attempts"] + 1}


def grade(s: S):
    if any(score >= GOOD for _, score in s["results"]):
        return "keep"
    return "rewrite" if s["attempts"] < 2 else "refuse"


def rewrite(s: S):
    names = skills_in(s["requirement"])
    extra = " ".join(f"{n} {lexicon()[n]['desc']}" for n in names)
    return {"query": extra or s["requirement"]}


def keep(s: S):
    return {"results": [r for r in s["results"] if r[1] >= GOOD]}


def refuse(s: S):
    return {"results": []}


def _build():
    g = StateGraph(S)
    for name, fn in [("retrieve", retrieve), ("rewrite", rewrite), ("keep", keep),
                     ("refuse", refuse)]:
        g.add_node(name, fn)
    g.add_edge(START, "retrieve")
    g.add_conditional_edges("retrieve", grade, ["keep", "rewrite", "refuse"])
    g.add_edge("rewrite", "retrieve")
    g.add_edge("keep", END)
    g.add_edge("refuse", END)
    return g.compile()


GRAPH = _build()


def run(index, query):
    return merge_round_robin([
        GRAPH.invoke({"index": index, "requirement": p, "query": p, "attempts": 0,
                      "results": []})["results"]
        for p in query.parts()])
