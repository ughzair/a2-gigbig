.PHONY: install dev test eval seed demo lint
PY ?= python

install:
	$(PY) -m pip install -e ".[dev]"
	npm --prefix apps/web ci

dev:
	npm --prefix apps/web run build
	$(PY) scripts/run_local.py

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check .
	$(PY) scripts/check_rules.py

eval:
	$(PY) -m evals.runners.rag_eval
	$(PY) -m evals.runners.ablation
	$(PY) -m evals.runners.decision_eval --check
	$(PY) -m evals.runners.gigsim_outcomes
	$(PY) -m evals.runners.safety_eval

seed:
	$(PY) scripts/build_market_stats.py
	$(PY) -m gigsim.generate

demo:
	$(PY) scripts/smoke.py 1
