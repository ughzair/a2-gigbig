"""V9: skill graph (skills -> projects -> industry/outcome), dense similarity as tie-break."""
import networkx as nx

from agent.skills import skills_in
from rag.variants.common import merge_round_robin


def build_graph(index) -> nx.Graph:
    g = nx.Graph()
    for iid, item in index.items.items():
        if item["type"] in ("proposal", "cv"):
            continue
        g.add_edge(("project", item["project"]), ("item", iid))
        g.add_edge(("project", item["project"]), ("industry", item["industry"]))
        for skill in index.item_skills[iid]:
            g.add_edge(("skill", skill), ("project", item["project"]))
    return g


def run(index, query, **weights):
    w = {"graph": 0.3, "industry": 0.1, "own": 0.1, "outcome": 0.05} | weights
    graph = build_graph(index)
    rankings = []
    for part in query.parts():
        dense = dict(index.dense(part, limit=200))
        scores = dict(dense)
        for skill in skills_in(part):
            if ("skill", skill) not in graph:
                continue
            for project in graph[("skill", skill)]:
                bonus = w["graph"] + (w["industry"] if graph.has_edge(
                    project, ("industry", query.industry)) else 0)
                for kind, iid in graph[project]:
                    if kind == "item":
                        own = w["own"] if skill in index.item_skills[iid] else 0
                        base = dense.get(iid, 0.4)
                        extra = bonus + own + w["outcome"] * index.win_score(iid)
                        scores[iid] = base + (extra if w["graph"] or w["own"] else 0)
        rankings.append(sorted(scores.items(), key=lambda x: -x[1]))
    return merge_round_robin(rankings)
