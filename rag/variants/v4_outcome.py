"""V4: V2 plus a boost for projects whose past proposals won or got replies."""
from rag.variants.common import boost_outcomes, hybrid, merge_round_robin


def run(index, query):
    return merge_round_robin([boost_outcomes(index, hybrid(index, p)) for p in query.parts()])
