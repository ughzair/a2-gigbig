"""The V0 row of the results table: same jobs, writer and judge as llm_eval, V0 retrieval."""
from evals.runners import llm_eval
from evals.runners.common import dataset, evidence_for, save
from gigsim.taxonomy import PERSONAS


def main():
    jobs = [(p, j, c) for p in PERSONAS
            for j, g, c in [r for r in dataset(p) if r[1]["bid"]][:llm_eval.PER_PERSONA]]
    llm_eval.evidence_for = lambda persona, job, _: evidence_for(persona, job, "v0")
    model = llm_eval.CONFIGS["writer_20b"]
    rows = llm_eval.run_config("v0_writer_20b", model, jobs)
    save("llm_v0_proposals.json", rows)
    save("llm_v0.json", llm_eval.summarise(rows, model))
    print(llm_eval.summarise(rows, model))


if __name__ == "__main__":
    main()
