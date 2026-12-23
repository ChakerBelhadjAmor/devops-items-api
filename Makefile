PY ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
DOCKERHUB_USER ?= local
IMAGE ?= $(DOCKERHUB_USER)/devops-api
TAG ?= dev

.PHONY: help venv run test lint fmt lines build up down smoke clean

help: ## Show targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk -F':.*?## ' '{printf "  %-8s %s\n", $$1, $$2}'

venv: ## Create virtualenv and install dev deps
	$(PY) -m venv $(VENV)
	$(BIN)/pip install -q -r requirements-dev.txt

run: ## Run API locally on :8000 with reload
	$(BIN)/uvicorn app.main:app --reload --port 8000

test: ## Run tests with coverage
	$(BIN)/pytest --cov=app --cov-report=term-missing --cov-fail-under=80

lint: ## Lint with ruff
	$(BIN)/ruff check .

fmt: ## Auto-format with ruff
	$(BIN)/ruff format .

lines: ## Check all backend code in app/ stays under 150 lines
	@n=$$(cat app/*.py | wc -l); echo "app/*.py: $$n lines"; [ $$n -lt 150 ]

build: ## Build the Docker image
	docker build -t $(IMAGE):$(TAG) .

up: ## Start app + monitoring with docker compose
	docker compose up -d --build

down: ## Stop docker compose stack
	docker compose down

smoke: ## Smoke test a running API (URL=http://localhost:8000)
	bash scripts/smoke.sh $(URL)

clean: ## Remove caches
	rm -rf .pytest_cache .ruff_cache .coverage htmlcov
