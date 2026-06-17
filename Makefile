.DEFAULT_GOAL := help

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
COMPOSE        := docker compose
COMPOSE_TEST   := docker compose -f docker-compose.test.yml
TEST_DB_URL    := postgresql+asyncpg://postgres:postgres@localhost:5433/app_test

.PHONY: help install up down logs backend frontend migrate seed db-reset \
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
backend: ## Run the FastAPI backend locally (auto-starts db + minio, migrates, then uvicorn)
	$(COMPOSE) up -d --wait db
	@# Start a local MinIO unless a real/external S3 is configured. A custom
	@# S3_ENDPOINT_URL that isn't localhost/minio means a remote S3 — skip it.
	@endpoint="$${S3_ENDPOINT_URL:-$$(grep -E '^S3_ENDPOINT_URL=' backend/.env 2>/dev/null | cut -d= -f2-)}"; \
	case "$$endpoint" in \
		""|*localhost*|*127.0.0.1*|*minio*) \
			echo "→ starting local MinIO"; $(COMPOSE) up -d --wait minio ;; \
		*) echo "→ external S3 configured ($$endpoint) — skipping MinIO" ;; \
	esac
	cd backend && uv run alembic upgrade head
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend: ## Run the Vite dev server locally
	cd frontend && npm run dev

migrate: ## Apply Alembic migrations to the dev database
	cd backend && uv run alembic upgrade head

seed: ## Seed the dev DB with demo conversations + artifacts (figures/CSVs on S3) + plain threads. Needs MinIO up. Use ARGS=--reset to wipe first.
	cd backend && uv run python -m scripts.seed $(ARGS)

db-reset: ## Wipe the dev DB clean (drop all tables, re-run migrations)
	cd backend && uv run alembic downgrade base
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
