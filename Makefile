.PHONY: help setup dev-api dev-web test test-api test-web lint build crawl generate

help:
	@echo "OpenExam Developer Commands:"
	@echo "  make setup      - Install Python (uv) and Node dependencies"
	@echo "  make dev-api    - Start FastAPI backend on :8000"
	@echo "  make dev-web    - Start Next.js frontend on :3000"
	@echo "  make test       - Run backend pytest and frontend vitest"
	@echo "  make lint       - Run ruff (Python) and tsc/eslint (Web)"
	@echo "  make build      - Build Next.js production bundle"
	@echo "  make crawl      - Run one-shot HK RSS crawl via CLI"
	@echo "  make generate   - Run one-shot daily paper generation via CLI"

setup:
	cd apps/api && uv sync --python 3.12 --extra dev
	cd apps/web && npm install

dev-api:
	cd apps/api && uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

dev-web:
	cd apps/web && npx next dev -H 127.0.0.1 -p 3000

test-api:
	cd apps/api && uv run pytest -v

test-web:
	cd apps/web && npm run test

test: test-api test-web

lint:
	cd apps/api && uv run ruff check app tests
	cd apps/web && npm run typecheck && npm run lint

build:
	cd apps/web && npm run build

crawl:
	cd apps/api && uv run python -m app.cli crawl --pack hk-jre

generate:
	cd apps/api && uv run python -m app.cli generate-daily --pack hk-jre
