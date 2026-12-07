"""Skill taxonomy for the synthetic world.

Each skill has a name and 'implied' phrasings: ways of describing the work without naming the
tool. The corpora use both, so retrieval cannot rely on exact names only.
"""

SKILLS: dict[str, list[str]] = {
    # AI / ML
    "Python": ["scripting the whole pipeline in the Django-and-notebook ecosystem language"],
    "PyTorch": ["wrote the training loop with tensors and autograd"],
    "scikit-learn": ["fit classical estimators with cross-validated grid search"],
    "LangChain": ["chained prompt templates, tools and output parsers around a model"],
    "LangGraph": ["modelled the assistant as a state machine with checkpoints"],
    "RAG": ["answered questions from the client's own documents with cited passages"],
    "Pinecone": ["stored embeddings in a managed vector index with metadata filters"],
    "FastAPI": ["served the model behind a typed async HTTP API"],
    "Computer Vision": ["detected and counted objects in camera frames"],
    "NLP": ["classified and extracted fields from free-text messages"],
    "MLflow": ["tracked every experiment run and promoted models through a registry"],
    "Docker": ["packaged the service into containers that run the same everywhere"],
    "Celery": ["moved slow work into background queue workers with retries"],
    "AWS": ["deployed on Lambda, S3 and managed compute"],
    # Web
    "React": ["built the interface from reusable components with hooks"],
    "Next.js": ["server-rendered the storefront with file-based routes"],
    "TypeScript": ["typed the whole front end to catch contract errors at build time"],
    "Node.js": ["wrote the JavaScript back end that handles requests"],
    "PostgreSQL": ["designed the relational schema and tuned slow queries with indexes"],
    "Django": ["used the batteries-included Python web framework with its admin"],
    "Stripe": ["added subscription billing, checkout and webhook handling"],
    "Tailwind CSS": ["styled responsive layouts with utility classes"],
    "GraphQL": ["exposed one typed query endpoint so clients ask only for needed fields"],
    "Redis": ["cached hot reads in memory and rate limited abusive callers"],
    "Playwright": ["automated browser tests of the main user journeys"],
    "Shopify": ["customised a hosted store theme and checkout"],
    # Data
    "SQL": ["wrote window functions and joins over the warehouse tables"],
    "Power BI": ["published Microsoft dashboards with DAX measures"],
    "Tableau": ["built interactive workbooks that managers filter themselves"],
    "pandas": ["cleaned and reshaped messy tabular files in dataframes"],
    "dbt": ["version-controlled the warehouse transformations as tested models"],
    "Airflow": ["scheduled the daily pipeline as a dependency graph of tasks"],
    "Excel": ["automated the finance spreadsheet with formulas and pivot tables"],
    "Looker Studio": ["connected free Google reporting to the marketing sources"],
    "BigQuery": ["queried billions of rows in Google's serverless warehouse"],
    "A/B Testing": ["ran controlled experiments and reported significance"],
    "Forecasting": ["predicted next quarter's demand from seasonal history"],
    # Skills no persona has (used for jobs that should be skipped)
    "Unity": ["built a 3D game scene"],
    "Solidity": ["wrote smart contracts on Ethereum"],
    "Swift": ["shipped a native iPhone app"],
    "Kotlin": ["shipped a native Android app"],
    "Video Editing": ["cut and colour graded footage"],
    "SEO": ["improved search ranking with keyword research"],
    "AutoCAD": ["drafted technical drawings"],
    "SAP": ["configured enterprise resource planning modules"],
}

OUTSIDE = ["Unity", "Solidity", "Swift", "Kotlin", "Video Editing", "SEO", "AutoCAD", "SAP"]

# Hourly market base rate per skill (USD); used for budgets and fair price bands.
BASE_RATE = {s: 30 for s in SKILLS}
BASE_RATE.update({
    "PyTorch": 45, "LangChain": 45, "LangGraph": 50, "RAG": 48, "Pinecone": 42,
    "Computer Vision": 45, "NLP": 42, "AWS": 40, "React": 35, "Next.js": 38,
    "Stripe": 36, "GraphQL": 36, "Excel": 18, "Looker Studio": 20, "Power BI": 28,
    "Tableau": 30, "dbt": 40, "Airflow": 40, "BigQuery": 36, "Forecasting": 38,
    "Shopify": 25, "Solidity": 55, "Swift": 42, "Kotlin": 40, "SAP": 50,
})

PERSONAS = {
    "ai_engineer": {
        "name": "Ayaan Rahman (synthetic)", "headline": "AI/ML Engineer",
        "skills": ["Python", "PyTorch", "scikit-learn", "LangChain", "LangGraph", "RAG",
                   "Pinecone", "FastAPI", "Computer Vision", "NLP", "MLflow", "Docker",
                   "Celery", "AWS"],
        "hourly_rate": 40, "min_budget": 300, "weekly_connects": 80,
    },
    "web_developer": {
        "name": "Sara Iqbal (synthetic)", "headline": "Full-Stack Web Developer",
        "skills": ["React", "Next.js", "TypeScript", "Node.js", "PostgreSQL", "Django",
                   "Stripe", "Tailwind CSS", "GraphQL", "Redis", "Playwright", "Shopify",
                   "Docker", "Python"],
        "hourly_rate": 32, "min_budget": 250, "weekly_connects": 80,
    },
    "data_analyst": {
        "name": "Omar Siddiqui (synthetic)", "headline": "Data Analyst",
        "skills": ["SQL", "Power BI", "Tableau", "pandas", "dbt", "Airflow", "Excel",
                   "Looker Studio", "BigQuery", "A/B Testing", "Forecasting", "Python"],
        "hourly_rate": 28, "min_budget": 150, "weekly_connects": 60,
    },
}

INDUSTRIES = ["healthcare", "fintech", "e-commerce", "logistics", "education", "real estate",
              "hospitality", "manufacturing", "media", "agriculture"]
