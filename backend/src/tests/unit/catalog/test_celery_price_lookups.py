"""CeleryPriceLookups: the backend only sends the task; the scrapers run it."""

from src.app.catalog.adapters.celery_price_lookups import (
    LOOK_UP_TASK,
    CeleryPriceLookups,
)


class FakeCelery:
    def __init__(self):
        self.sent = []

    def send_task(self, name, args):
        self.sent.append((name, args))


def test_sends_the_scrapers_task_with_the_isbn():
    celery = FakeCelery()

    CeleryPriceLookups(celery).request("9788535914849")

    assert celery.sent == [(LOOK_UP_TASK, ["9788535914849"])]
    assert LOOK_UP_TASK == "src.celery.tasks.look_up_book_prices"
