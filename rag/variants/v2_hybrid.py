"""V2: BM25 + dense with reciprocal rank fusion, per requirement."""
from rag.variants.common import hybrid, merge_round_robin


def run(index, query):
    return merge_round_robin([hybrid(index, p) for p in query.parts()])
