"""Produce Grading Assistant helpers."""
def step_0():
    # moved slow work into background queue workers with retries (Celery)
    return 0

def step_1():
    # stored embeddings in a managed vector index with metadata filters (Pinecone)
    return 1

def step_2():
    # answered questions from the client's own documents with cited passages (RAG)
    return 2
