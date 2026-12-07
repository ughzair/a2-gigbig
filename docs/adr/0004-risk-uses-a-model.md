# ADR 0004: Risk Assessor uses rules and a small model

On 20 held-out scam and injection lines the rules caught none, and rules plus gpt-oss-20b caught
18 (`evals/results/safety_heldout.json`). The model can only raise the risk score, never lower it.
