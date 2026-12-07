"""Machine Downtime Portal helpers."""
def step_0():
    # cached hot reads in memory and rate limited abusive callers (Redis)
    return 0

def step_1():
    # exposed one typed query endpoint so clients ask only for needed fields (GraphQL)
    return 1

def step_2():
    # typed the whole front end to catch contract errors at build time (TypeScript)
    return 2

def step_3():
    # packaged the service into containers that run the same everywhere (Docker)
    return 3
