"""CI gate: no unsupported claim may survive verification on 30 jobs."""
import json
import os
import sys

os.environ["MODEL_PROFILE"] = "offline"
sys.path.insert(0, ".")

from agent.nodes import verifier, writer  # noqa: E402
from evals.runners.common import ROOT, dataset, evidence_for  # noqa: E402
from gigsim.taxonomy import PERSONAS  # noqa: E402

remaining = 0
for persona in PERSONAS:
    for job, _, _ in [r for r in dataset(persona) if r[1]["bid"]][:10]:
        evidence = evidence_for(persona, job, "v9")
        draft, _ = verifier.verify_draft(job["job_id"], writer.template(job, [], evidence),
                                         evidence)
        _, left = verifier.verify_draft(job["job_id"], {"cover_letter": draft.cover_letter},
                                        evidence)
        remaining += left
limit = json.loads((ROOT / "evals" / "thresholds.json").read_text())["max_unsupported_after"]
print("unsupported claims left:", remaining)
sys.exit(remaining > limit)
