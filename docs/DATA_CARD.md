# Data card

## Synthetic world (my own stand-in)

The instructor's GigSim, persona corpora, policy pack and dev set were not available to me.
`gigsim/generate.py` (seed 4016) creates replacements. All of it is synthetic.

| Data | Size | Notes |
|---|---|---|
| Personas | 3 | AI/ML engineer, full-stack developer, data analyst |
| Portfolio items | 198 per persona | 20 case studies, 8 repositories (README and code), 12 reviews, 150 past proposals |
| Dev jobs | 200 per persona | Gold bid or skip, scam, relevant evidence, fair price band |
| Live stream | 40 per persona | Used by the running app |
| Pricing history | 1,500 rows | Drawn around real median rates |
| Held-out safety lines | 30 | Written after the rules were fixed |

## Real data

`data/market_stats.json` aggregates 733,128 unique postings from the Kaggle dataset
`asaniczka/all-jobs-on-upwork-200k-plus` (February to July 2024). Only per-skill counts and
quartiles are committed; raw files stay in the git-ignored `data/kaggle/`. Skills are matched on
titles only. Medians are used where at least 50 hourly postings exist. The other downloaded
Kaggle datasets were not used.

## Limits

The same author wrote the generator and the system. Skill names, scam wording and client behavior
therefore match the system's assumptions more closely than real data would. Scores on the dev set
are upper bounds. The gold `skills` field is removed by the ingestion loader, so retrieval sees
only text and basic metadata. Simulated clients are rule based, not an LLM.
