# ADR 0002: Ship V9, the skill graph

V9 had the best Recall@5 and nDCG@10 and a p95 of about 10 ms for retrieval
(`evals/results/rag_eval.json`). V3 reranking came close but took about 3 s on CPU. The ablation
shows the graph edges carry the gain. All variants gave almost the same simulated reply rate, so
this choice is about evidence quality, not replies.
