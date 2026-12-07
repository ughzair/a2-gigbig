"""V0: dense top-k cosine on the whole job post (baseline)."""
def run(index, query):
    return index.dense(query.job_text)
