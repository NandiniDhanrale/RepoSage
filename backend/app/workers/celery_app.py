"""Celery application shared by all background workers."""

from celery import Celery

from backend.app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "reposage",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["backend.app.workers.tasks"],
)

celery_app.conf.update(
    task_acks_late=True,
    task_time_limit=600,  # agent runs get at most 10 minutes
    worker_prefetch_multiplier=1,
    task_default_queue="reposage",
)
