from app.workers.celery_app import celery_app
from app.workers.tasks import ping


def test_ping_task_returns_pong() -> None:
    assert ping.apply().get() == "pong"


def test_celery_config() -> None:
    assert celery_app.conf.timezone == "Asia/Dhaka"
    assert celery_app.conf.task_serializer == "json"
