"""Loads every module's tables so SQLAlchemy knows all foreign keys.

Phase: 3

The API gets them through its routers. Scripts (seed, import) and Celery tasks only import a few
modules, so they call load_all_models() first.
"""

import importlib
import pkgutil

import app.core.idempotency  # noqa: F401  (the idempotency_keys table)
import app.modules


def load_all_models() -> None:
    for module in pkgutil.iter_modules(app.modules.__path__):
        try:
            importlib.import_module(f"app.modules.{module.name}.models")
        except ModuleNotFoundError:
            continue
