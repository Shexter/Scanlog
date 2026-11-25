SHELL := /bin/bash
export PATH := $(HOME)/.local/bin:$(HOME)/.hermes/bin:/opt/homebrew/bin:$(PATH)

.PHONY: dev down test test-backend test-frontend eval lint typecheck schema seed

dev:
	docker compose up --build

down:
	docker compose down

test: test-backend test-frontend

test-backend:
	cd backend && uv run pytest

test-frontend:
	cd frontend && npm run test:unit

eval:
	uv run --project backend python eval/run_eval.py

lint:
	cd backend && uv run ruff check . ../eval && uv run ruff format --check . ../eval
	cd frontend && npm run lint

typecheck:
	cd backend && uv run mypy .
	cd frontend && npm run typecheck
