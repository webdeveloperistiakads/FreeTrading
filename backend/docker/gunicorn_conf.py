"""gunicorn with uvicorn workers, for the API container (see api.Dockerfile).

Workers: WEB_CONCURRENCY, else 2 x CPU + 1. Every worker has its own database pool, so keep
containers x workers x (DB_POOL_SIZE + DB_MAX_OVERFLOW), plus the Celery workers, below the
database's max_connections (docs/runbook.md).

Phase: 8
"""

import multiprocessing
import os

bind = "0.0.0.0:8000"
worker_class = "uvicorn_worker.UvicornWorker"
workers = int(os.environ.get("WEB_CONCURRENCY") or 2 * multiprocessing.cpu_count() + 1)
timeout = 60
graceful_timeout = 30
keepalive = 65  # longer than nginx keeps its idle upstream connections
max_requests = 5000
max_requests_jitter = 500
# The app writes one JSON line per request itself; an access log would also record query strings
# (signed links, webhook tokens).
accesslog = None
errorlog = "-"
