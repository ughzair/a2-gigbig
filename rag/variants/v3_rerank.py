"""V3: V2 candidates re-scored by a cross-encoder."""
from rag.variants.common import hybrid, merge_round_robin, reranked


def run(index, query):
    return merge_round_robin([reranked(index, p, hybrid(index, p)) for p in query.parts()])
