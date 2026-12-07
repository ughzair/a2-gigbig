# Signature extension: X2 proposal experiments

I compare two opening strategies in the simulator. A (`evidence_first`) opens with the job's
needs and the related work. B (`question_first`) opens with a question about the first milestone.
Both go to the same 150 bid-worthy dev jobs, and each client uses the same random draw for both,
so the comparison is paired. I use an exact McNemar test.

Run: `python -m evals.runners.gigsim_outcomes`. Result: `evals/results/ab_experiment.json`.

The simulated client rewards an opening that mentions words from the job title, so the winner
partly reflects how the simulator was written. The result shows that the experiment pipeline and
test work. It is not evidence about real clients.
