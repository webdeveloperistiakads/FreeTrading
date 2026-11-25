"""Send OTP and order SMS.

Phase: 2
"""

from app.workers.celery_app import celery_app


@celery_app.task(name="sms.send_sms")
def send_sms() -> None:
    raise NotImplementedError("Phase 2")
