.PHONY: dev stop test lint migrate seed reset help

# ── Default ────────────────────────────────────────────────────────────────────
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

# ── Docker ─────────────────────────────────────────────────────────────────────
dev: ## Start all services (Docker Compose)
	docker compose up --build

dev-d: ## Start all services (detached)
	docker compose up --build -d

stop: ## Stop all services
	docker compose down

reset: ## Stop, remove volumes, and rebuild
	docker compose down -v
	docker compose up --build -d

# ── Database ───────────────────────────────────────────────────────────────────
migrate: ## Run Alembic migrations
	alembic upgrade head

migrate-new: ## Generate a new migration (usage: make migrate-new MSG="description")
	alembic revision --autogenerate -m "$(MSG)"

seed: ## Seed the database with test data
	python scripts/seed.py

db-reset: ## Reset database (drop + recreate + migrate + seed)
	bash scripts/db-reset.sh

# ── Testing ────────────────────────────────────────────────────────────────────
test: ## Run all unit tests
	python -m pytest tests/unit -v --tb=short

test-cov: ## Run unit tests with coverage
	python -m pytest tests/unit -v --cov=apps --cov=packages --cov-report=term-missing

test-integration: ## Run integration tests (requires running DB + Redis)
	python -m pytest tests/integration -v -m integration

test-all: ## Run all tests
	python -m pytest tests/ -v --tb=short

# ── Code Quality ──────────────────────────────────────────────────────────────
lint: ## Run all linters
	black --check apps packages tests
	isort --check-only apps packages tests
	flake8 apps packages tests

format: ## Auto-format code
	black apps packages tests
	isort apps packages tests

typecheck: ## Run mypy
	mypy apps/api packages/agents packages/db packages/shared

# ── Local (without Docker) ────────────────────────────────────────────────────
run-api: ## Run API server locally (no Docker)
	uvicorn apps.api.main:app --reload --host 0.0.0.0 --port 8000

install: ## Install all development dependencies
	pip install -r requirements-dev.txt
