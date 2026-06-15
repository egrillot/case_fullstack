.DEFAULT_GOAL := help

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
COMPOSE        := docker compose
COMPOSE_TEST   := docker compose -f docker-compose.test.yml
TEST_DB_URL    := postgresql+asyncpg://postgres:postgres@localhost:5433/app_test

.PHONY: help install up down logs backend frontend agent migrate \
        test test-backend test-frontend test-up test-down

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
install: ## Install backend (uv) and frontend (npm) dependencies
	cd backend && uv sync
	cd frontend && npm install

# ---------------------------------------------------------------------------
# Run — full stack
# ---------------------------------------------------------------------------
up: ## Run the whole stack (db, minio, backend, frontend) via docker-compose
	$(COMPOSE) up --build

down: ## Stop and remove the stack
	$(COMPOSE) down

logs: ## Tail logs of the running stack
	$(COMPOSE) logs -f

# ---------------------------------------------------------------------------
# Run — individual components (local, no full compose)
# ---------------------------------------------------------------------------
backend: ## Run the FastAPI backend locally (needs db + minio; e.g. `make up` for infra)
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend: ## Run the Vite dev server locally
	cd frontend && npm run dev

agent: ## Run the original CLI data-analysis agent
	cd backend && uv run python ../main.py

migrate: ## Apply Alembic migrations to the dev database
	cd backend && uv run alembic upgrade head

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
test: test-up ## Run all tests (spins up test db/minio, then tears down)
	@$(MAKE) test-backend || ($(MAKE) test-down && exit 1)
	@$(MAKE) test-frontend || ($(MAKE) test-down && exit 1)
	@$(MAKE) test-down

test-up: ## Start the ephemeral test db + minio and wait until healthy
	$(COMPOSE_TEST) up -d --wait

test-down: ## Stop the ephemeral test services
	$(COMPOSE_TEST) down -v

test-backend: ## Run backend tests (pytest) against the test db
	cd backend && DATABASE_URL=$(TEST_DB_URL) uv run pytest -q

test-frontend: ## Run frontend tests (vitest)
	cd frontend && npm run test
