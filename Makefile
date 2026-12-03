.PHONY: install test lint fmt up down fe-dev fe-build

install:
	uv sync --extra dev
	npm ci --prefix frontend

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .

fmt:
	uv run ruff format .
	uv run ruff check --fix .

up:
	test -f .env || cp .env.example .env
	docker compose up --build

down:
	docker compose down

fe-dev:
	npm run dev --prefix frontend

fe-build:
	npm run build --prefix frontend
