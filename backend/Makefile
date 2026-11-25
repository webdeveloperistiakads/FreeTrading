.PHONY: dev down test lint format typecheck migrate migration seed shell logs

dev: ## Start API, worker, beat, PostgreSQL, Redis, Meilisearch and MinIO
	docker compose up --build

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

migrate: ## Apply all database migrations
	uv run alembic upgrade head

migration: ## Create a migration: make migration name=add_products
	uv run alembic revision --autogenerate -m "$(name)"

seed: ## Load demo data
	uv run python -m scripts.seed

shell: ## Python shell inside the api container
	docker compose exec api python

logs: ## Follow the logs of every service
	docker compose logs -f
