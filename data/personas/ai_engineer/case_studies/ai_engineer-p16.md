<!--{"id": "ai_engineer-p16", "title": "Crop Yield Pipeline", "industry": "agriculture", "date": "2024-03-16", "skills": ["FastAPI", "Celery", "RAG", "PyTorch"]}-->
# Crop Yield Pipeline

A agriculture client needed help with their crop yield pipeline.

We served the model behind a typed async HTTP API.
We moved slow work into background queue workers with retries.
We answered questions from the client's own documents with cited passages.
I used PyTorch for this part.

Result: the delivered system cut reporting delay by 14%.
