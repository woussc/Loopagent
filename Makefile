PYTHON ?= python

.PHONY: setup run-loop audit stress-test docker-build docker-run clean

setup:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt

run-loop:
	$(PYTHON) orchestrator/autonomous_runner.py --execute

audit:
	$(PYTHON) -m pytest -q
	$(PYTHON) -m pytest 03_auditor_skfolio/tests -q
	$(PYTHON) orchestrator/verify_experiments.py EXPERIMENTS.jsonl

stress-test:
	$(PYTHON) -m 04_nautilus_exec.execution_verifier --rows 120

docker-build:
	docker build -t loopagent:local .

docker-run:
	docker run --rm -e LLM_PROVIDER -e GEMINI_API_KEY -e OPENAI_API_KEY -e ANTHROPIC_API_KEY -e OPENROUTER_API_KEY loopagent:local

clean:
	$(PYTHON) orchestrator/cleanup_artifacts.py --root . --max-age-days 0
