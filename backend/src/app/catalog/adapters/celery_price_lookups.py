"""PriceLookups over Celery: the backend only sends the task to the broker;
the scrapers' workers run it (Phase 6, slice 6e-2)."""

import os
from functools import cache

from celery import Celery

from src.app.catalog.ports import PriceLookups

LOOK_UP_TASK = "src.celery.tasks.look_up_book_prices"


@cache
def celery_client() -> Celery:
    broker_url = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/0")
    return Celery(main="scrapers", broker=broker_url, backend=broker_url)


class CeleryPriceLookups(PriceLookups):
    def __init__(self, celery):
        self.celery = celery

    def request(self, isbn13: str) -> None:
        self.celery.send_task(LOOK_UP_TASK, args=[isbn13])
