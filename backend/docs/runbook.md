# Runbook

## Deploy

Staging: `cp .env.staging.example .env.staging`, fill in real values, `make staging`. The `migrate`
service runs `alembic upgrade head` before the API starts. Check `/health/ready` through nginx.
First time only: `docker compose -f docker-compose.staging.yml exec api python -m scripts.import_locations`.

## Rollback

## Run a migration

## Restore a backup

## Rotate a secret
