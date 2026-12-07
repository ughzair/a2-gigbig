"""V5: summary, README and code vectors indexed separately, scored and returned per project."""
from collections import defaultdict

from rag.variants.common import hybrid, merge_round_robin


def _by_project(index, ranking):
    projects = defaultdict(list)
    for rank, (iid, _) in enumerate(ranking):
        projects[index.items[iid]["project"]].append((rank, iid))
    # A project scores by the sum of reciprocal ranks of its parts.
    order = sorted(projects.values(), key=lambda hits: -sum(1 / (10 + r) for r, _ in hits))
    return [(iid, 1 / (n + 1)) for n, iid in enumerate(i for hits in order for _, i in hits)]


def run(index, query):
    return merge_round_robin([_by_project(index, hybrid(index, p)) for p in query.parts()])
