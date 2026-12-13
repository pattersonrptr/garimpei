import logging
import os

import redis
from celery.schedules import crontab

from celery import Celery

logger = logging.getLogger(__name__)

broker_url = os.getenv("CELERY_BROKER_URL", "redis://redis:6379/0")
app = Celery(main="scrapers", broker=broker_url, backend=broker_url)
# No task runs forever: a hung store or API would hold one of the worker's
# processes. The soft limit raises SoftTimeLimitExceeded inside the task; the
# hard limit kills it. Each task sets its own limits under its lock.
app.conf.task_soft_time_limit = 20 * 60
app.conf.task_time_limit = 22 * 60

# Beat's only job: the daily collection, every hour, so a PC that was off
# catches up when it comes back; each store still runs once a day.
app.conf.beat_schedule = {
    "collect_daily_offers": {
        "task": "src.celery.tasks.collect_daily_offers",
        "schedule": crontab(minute=5),
    },
}

_redis = redis.Redis.from_url(broker_url, decode_responses=True)


# ---------------------------------------------------------------------------
# Daily offer collection (comparator, Phase 2e)
# ---------------------------------------------------------------------------

COLLECT_DAILY_LOCK = "collectors:daily_lock"
# Longer than a full run (about an hour for 50 books and 3 stores at 5-15 s a
# request), so two hourly ticks never collect at once; it still expires if
# the worker dies mid-run.
COLLECT_DAILY_LOCK_SECONDS = 4 * 60 * 60


@app.task(
    name="src.celery.tasks.collect_daily_offers",
    # A full run takes about an hour; both limits stay under the 4-hour lock.
    soft_time_limit=3 * 60 * 60 + 50 * 60,
    time_limit=3 * 60 * 60 + 55 * 60,
)
def collect_daily_offers():
    """Beat calls this every hour. Each store is collected once a day (the
    first tick after the PC is on), stalest books first; see CollectDaily."""
    from src.collectors.wiring import collect_daily

    if not _redis.set(
        COLLECT_DAILY_LOCK, "running", nx=True, ex=COLLECT_DAILY_LOCK_SECONDS
    ):
        logger.info("Daily collection already running, skipping this tick.")
        return {"status": "skipped", "message": "already running"}
    try:
        outcomes = collect_daily()
    finally:
        _redis.delete(COLLECT_DAILY_LOCK)

    summary = {}
    for outcome in outcomes:
        report = outcome.report
        line = outcome.status
        if report:
            line += (
                f": {report.sent} offers sent, {len(report.not_found)} not found, "
                f"{len(report.failed)} failed"
            )
        if outcome.detail:
            line += f" ({outcome.detail})"
        if outcome.status in ("collected", "already_done", "paused", "inactive"):
            logger.info("Collection %s: %s", outcome.store_name, line)
        else:
            logger.warning("Collection %s: %s", outcome.store_name, line)
        summary[outcome.store_name] = line
    return {"status": "success", "stores": summary}


# A lookup is one request per store (plus robots.txt): a few minutes at most.
LOOK_UP_LOCK_SECONDS = 15 * 60
# While the daily collection holds the lock, try again every minute for up to
# two hours; after that the book is collected with the next daily run.
LOOK_UP_RETRY_SECONDS = 60
LOOK_UP_MAX_RETRIES = 120


@app.task(
    name="src.celery.tasks.look_up_book_prices",
    bind=True,
    max_retries=LOOK_UP_MAX_RETRIES,
    soft_time_limit=LOOK_UP_LOCK_SECONDS - 60,
    time_limit=LOOK_UP_LOCK_SECONDS - 30,
)
def look_up_book_prices(self, isbn13: str):
    """The backend sends this when a user adds a book (Phase 6, slice 6e-2).
    It holds the daily collection's lock, so the stores never get two of our
    requests at once; while the collection runs, it waits its turn."""
    from src.collectors import wiring

    if not _redis.set(COLLECT_DAILY_LOCK, "lookup", nx=True, ex=LOOK_UP_LOCK_SECONDS):
        logger.info("Collection running; looking up %s later.", isbn13)
        raise self.retry(countdown=LOOK_UP_RETRY_SECONDS)
    try:
        outcomes = wiring.look_up_book(isbn13)
    finally:
        _redis.delete(COLLECT_DAILY_LOCK)

    summary = {}
    for outcome in outcomes:
        line = outcome.status
        if outcome.report:
            line += (
                f": {outcome.report.sent} offers sent, "
                f"{len(outcome.report.failed)} failed"
            )
        if outcome.detail:
            line += f" ({outcome.detail})"
        logger.info("Lookup %s at %s: %s", isbn13, outcome.store_name, line)
        summary[outcome.store_name] = line
    return {"status": "success", "isbn": isbn13, "stores": summary}
