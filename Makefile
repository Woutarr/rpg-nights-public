# Structura Ludis - Development Makefile
# Usage: make <target>

.PHONY: help up down restart logs build clean test frontend-restart backend-restart db-reset

# Default target
help:
	@echo "Structura Ludis - Available commands:"
	@echo ""
	@echo "  Docker:"
	@echo "    make up              - Start all containers"
	@echo "    make down            - Stop all containers (preserves data)"
	@echo "    make restart         - Restart all containers"
	@echo "    make logs            - Follow all container logs"
	@echo "    make build           - Rebuild all containers"
	@echo "    make clean           - Stop containers and remove volumes (WARNING: deletes DB data)"
	@echo ""
	@echo "  Frontend:"
	@echo "    make frontend-restart  - Restart frontend with clean cache"
	@echo "    make frontend-logs     - Follow frontend logs"
	@echo "    make frontend-build    - Run frontend build check"
	@echo ""
	@echo "  Backend:"
	@echo "    make backend-restart - Restart backend container"
	@echo "    make backend-logs    - Follow backend logs"
	@echo "    make backend-shell   - Open shell in backend container"
	@echo "    make whatsapp-logs   - Follow WhatsApp sidecar logs"
	@echo ""
	@echo "  Database:"
	@echo "    make db-migrate      - Run database migrations (starts sl-db + sl-api if needed)"
	@echo "    make db-seed         - Load fixtures (keeps existing data)"
	@echo "    make db-fixtures     - Reset DB and load fresh fixtures"
	@echo "    make db-reset        - Reset database (WARNING: deletes all data)"
	@echo "    make db-shell        - Open psql shell"
	@echo "    make init-superadmin - Create first super admin (SUPER_ADMIN_EMAIL/PASSWORD env)"
	@echo ""
	@echo "  Tests (Docker; need sl-db up — make up):"
	@echo "    make test                 - All tests"
	@echo "    make test-backend         - Full backend suite (separate test DB; can take several min)"
	@echo "    make test-backend-night   - Club night tests only (quick check)"
	@echo "    make test-frontend        - Frontend tests in sl-frontend"
	@echo "    make test-backend-local   - Host: poetry run pytest (after make install)"

# =============================================================================
# Docker commands
# =============================================================================

up:
	docker compose up -d

down:
	docker compose stop

restart: down up

logs:
	docker compose logs -f

build:
	docker compose build

clean:
	@echo "WARNING: This will delete all data including the database!"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ] || exit 1
	docker compose down -v

# =============================================================================
# Frontend commands
# =============================================================================

frontend-restart:
	@echo "Restarting frontend with clean cache..."
	docker compose stop sl-frontend
	docker compose rm -f sl-frontend
	docker compose run --rm --no-deps sl-frontend npm ci
	docker compose up -d sl-frontend
	@echo "Frontend restarted. Waiting for it to be ready..."
	@sleep 3
	docker compose logs --tail=20 sl-frontend

frontend-logs:
	docker compose logs -f sl-frontend

frontend-build:
	cd frontend && npm run build

frontend-shell:
	docker compose exec sl-frontend sh

# =============================================================================
# Backend commands
# =============================================================================

backend-restart:
	docker compose restart sl-api

backend-logs:
	docker compose logs -f sl-api

backend-shell:
	docker compose exec sl-api bash

whatsapp-logs:
	docker compose logs -f sl-whatsapp

# =============================================================================
# Database commands
# =============================================================================

# compose exec can inherit DATABASE_URL=..._test from the shell; use docker exec + dev URL.
DEV_DATABASE_URL ?= postgresql+asyncpg://sl_admin:sl_password@sl-db:5432/structura_ludis

db-migrate:
	@echo "Ensuring sl-db is running..."
	docker compose up -d sl-db
	@echo "Running migrations..."
	docker compose run --rm --no-deps -e DATABASE_URL=$(DEV_DATABASE_URL) sl-api alembic upgrade head

db-seed:
	@echo "Loading fixtures (use db-fixtures to reset and reload)..."
	docker exec -i -e DATABASE_URL=$(DEV_DATABASE_URL) sl_api python -m scripts.seed_db

db-fixtures:
	@echo "WARNING: This will reset the database and load fresh fixtures!"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ] || exit 1
	@echo "Stopping backend..."
	docker compose stop sl-api
	@echo "Dropping and recreating database..."
	docker compose exec sl-db psql -U sl_admin -d postgres -c "DROP DATABASE IF EXISTS structura_ludis;"
	docker compose exec sl-db psql -U sl_admin -d postgres -c "CREATE DATABASE structura_ludis;"
	@echo "Running migrations..."
	$(MAKE) db-migrate
	@echo "Starting backend..."
	docker compose up -d sl-api
	@until docker compose exec -T sl-api true 2>/dev/null; do sleep 1; done
	@echo "Loading fixtures..."
	docker exec -i -e DATABASE_URL=$(DEV_DATABASE_URL) sl_api python -m scripts.seed_db
	@echo ""
	@echo "Done! Test accounts (password: password123):"
	@echo "  Admin:        admin@structura-ludis.dev"
	@echo "  Leiden admin: orgadmin@leidenrpg.nl  (gm1@example.com … gm7, player1@example.com … player21)"
	@echo "  Hague admin:  orgadmin@haagsespelavond.nl  (gm1@haagsespelavond.nl, player1@haagsespelavond.nl)"

db-reset:
	@echo "WARNING: This will delete all database data!"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ] || exit 1
	@echo "Stopping backend..."
	docker compose stop sl-api
	@echo "Dropping and recreating database..."
	docker compose exec sl-db psql -U sl_admin -d postgres -c "DROP DATABASE IF EXISTS structura_ludis;"
	docker compose exec sl-db psql -U sl_admin -d postgres -c "CREATE DATABASE structura_ludis;"
	@echo "Running migrations..."
	$(MAKE) db-migrate
	@echo "Starting backend..."
	docker compose up -d sl-api

init-superadmin:
	docker compose exec -T -e SUPER_ADMIN_EMAIL -e SUPER_ADMIN_PASSWORD -e SUPER_ADMIN_NAME sl-api python -m scripts.init_super_admin

db-shell:
	docker compose exec sl-db psql -U sl_admin -d structura_ludis

# =============================================================================
# Test commands
# =============================================================================

test: test-backend test-frontend

# Tests use a separate DB and a one-off API container so drop_all does not block on the running dev server.
TEST_DB_NAME ?= structura_ludis_test
TEST_DATABASE_URL = postgresql+asyncpg://sl_admin:sl_password@sl-db:5432/$(TEST_DB_NAME)

test-backend: test-db-ensure
	docker compose run --rm --no-deps \
		-e DATABASE_URL=$(TEST_DATABASE_URL) \
		-e PYTHONPATH=. \
		-e EMAIL_BACKEND=console \
		-e EMAIL_ENABLED=false \
		sl-api sh -c 'pip install -q -r requirements-dev.txt 2>/dev/null; python -m pytest -v --tb=short'

test-backend-night: test-db-ensure
	docker compose run --rm --no-deps \
		-e DATABASE_URL=$(TEST_DATABASE_URL) \
		-e PYTHONPATH=. \
		-e EMAIL_BACKEND=console \
		-e EMAIL_ENABLED=false \
		sl-api sh -c 'pip install -q -r requirements-dev.txt 2>/dev/null; python -m pytest -v --tb=short tests/api/v1/test_night.py tests/services/test_night_recurrence.py tests/services/test_night_html_sanitize.py'

test-db-ensure:
	@docker compose exec -T sl-db psql -U sl_admin -d postgres -tc \
		"SELECT 1 FROM pg_database WHERE datname = '$(TEST_DB_NAME)'" | grep -q 1 \
		|| docker compose exec -T sl-db psql -U sl_admin -d postgres -c \
		"CREATE DATABASE $(TEST_DB_NAME)"

test-frontend:
	docker compose exec -T sl-frontend npm test

# Optional: run on host after `make install` (mirrors CI).
test-backend-local:
	cd backend && poetry run pytest -v

test-frontend-local:
	cd frontend && npm test

# =============================================================================
# Development shortcuts
# =============================================================================

# Install dependencies locally (for IDE support)
install:
	cd frontend && npm ci
	cd backend && poetry install --no-interaction --no-root --with dev

# Format code
format:
	cd backend && black . && isort .
	cd frontend && npm run lint -- --fix

# Type check
typecheck:
	cd frontend && npm run build
	cd backend && mypy app
