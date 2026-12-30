.PHONY: install run web test eval lint tf-validate

install:
	python3 -m pip install -e ".[dev]"

run:
	adk run meal_planner

web:
	adk web .

test:
	pytest -v

eval:
	python3 evals/run_evals.py

lint:
	ruff check .

tf-validate:
	terraform -chdir=infra/terraform init -backend=false
	terraform -chdir=infra/terraform validate
