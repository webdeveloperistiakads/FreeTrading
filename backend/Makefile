.PHONY: dev run down test lint format typecheck security migrate migration seed import-locations shell logs staging staging-down

dev: ## Start API, worker, beat, PostgreSQL, Redis, Meilisearch and MinIO
	docker compose up --build

run: ## Run the API without Docker on API_PORT (default 8010)
	uv run uvicorn app.main:app --reload --port $${API_PORT:-8010}

down: ## Stop everything
	docker compose down

test: ## Run all tests
	uv run pytest --cov=app

lint: ## Check code style (ruff check + ruff format --check)
	uv run ruff check .
	uv run ruff format --check .

format: ## Fix code style
	uv run ruff check . --fix
	uv run ruff format .

typecheck: ## Check types
	uv run mypy app

security: ## Scan our code and the packages for known weaknesses
	uv run bandit -c pyproject.toml -r app scripts -q -x '*/tests/*'
	uv run pip-audit

migrate: ## Apply all database migrations
	uv run alembic upgrade head

migration: ## Create a migration: make migration name=add_products
	uv run alembic revision --autogenerate -m "$(name)"

seed: ## Load demo data
	uv run python -m scripts.seed

import-locations: ## Load divisions, districts and upazilas (safe to repeat)
	uv run python -m scripts.import_locations

shell: ## Python shell inside the api container
	docker compose exec api python

logs: ## Follow the logs of every service
	docker compose logs -f

staging: ## Start the staging stack (needs .env.staging)
	docker compose -f docker-compose.staging.yml --env-file .env.staging up -d --build

staging-down: ## Stop the staging stack
	docker compose -f docker-compose.staging.yml --env-file .env.staging down
