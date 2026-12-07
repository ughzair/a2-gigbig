"""V1: one dense retrieval per requirement, then merge."""
from rag.variants.common import merge_round_robin


def run(index, query):
    return merge_round_robin([index.dense(p) for p in query.parts()])
