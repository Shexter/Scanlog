SHELL := /bin/bash
export PATH := $(HOME)/.local/bin:$(HOME)/.hermes/bin:/opt/homebrew/bin:$(PATH)

.PHONY: dev down test test-backend test-frontend test-e2e eval lint typecheck schema seed

dev:
	docker compose up --build

down:
	docker compose down

test: test-backend test-frontend

test-backend:
	cd backend && uv run pytest

test-frontend:
	cd frontend && npm run test:unit

test-e2e:
	rm -f backend/e2e_db.sqlite3
	cd frontend && npm run test:e2e

seed:
	cd backend && CELERY_TASK_ALWAYS_EAGER=true uv run python manage.py seed_demo

eval:
	uv run --project backend python eval/run_eval.py

lint:
	cd backend && uv run ruff check . ../eval && uv run ruff format --check . ../eval
	cd frontend && npm run lint

typecheck:
	cd backend && uv run mypy .
	cd frontend && npm run typecheck

schema:
	mkdir -p frontend/src/api
	cd backend && uv run python manage.py spectacular --format openapi-json --file ../frontend/src/api/openapi.json
	cd frontend && npm run generate:api
