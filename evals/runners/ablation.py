"""Remove one component of the shipped retriever (V9) at a time."""
import os

os.environ["MODEL_PROFILE"] = "offline"

from agent.nodes.analyst import analyse_text  # noqa: E402
from evals.runners.common import save  # noqa: E402
from evals.runners.rag_eval import PERSONAS, load, mean, metrics  # noqa: E402
from rag.retriever import get_index  # noqa: E402
from rag.variants import v9_skill_graph as v9  # noqa: E402
from rag.variants.common import Query  # noqa: E402

CONFIGS = {
    "full": {},
    "no_decomposition": {"decompose": False},
    "no_graph_edges": {"graph": 0.0, "own": 0.0},
    "no_own_skill_bonus": {"own": 0.0},
    "no_industry_bonus": {"industry": 0.0},
    "no_outcome_bonus": {"outcome": 0.0},
}


def main():
    out = {}
    for name, cfg in CONFIGS.items():
        weights = {k: v for k, v in cfg.items() if k != "decompose"}
        rows = []
        for persona in PERSONAS:
            index = get_index(persona)
            for job, gold in load(persona, 40):
                spec = analyse_text(job, use_llm=False)
                reqs = spec.requirements if cfg.get("decompose", True) else []
                query = Query(f"{job['title']}. {job['description']}", reqs,
                              spec.required_skills, job.get("industry", ""))
                ranked = [i for i, _ in v9.run(index, query, **weights)[:10]]
                rows.append(metrics(ranked, gold))
        out[name] = mean(rows)
        print(name, out[name])
    save("ablation.json", out)


if __name__ == "__main__":
    main()
