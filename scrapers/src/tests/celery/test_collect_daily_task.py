"""The Celery side of the daily collection: the beat entry, the task's lock
and its time limits. Since 6g-3 these are the only scheduled runs (the
keyword searches went)."""

from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from celery.schedules import crontab

from src.celery.tasks import (
    COLLECT_DAILY_LOCK,
    COLLECT_DAILY_LOCK_SECONDS,
    app,
    collect_daily_offers,
)
from src.collectors.use_cases import CollectionReport, StoreOutcome

# ---------------------------------------------------------------------------
# Beat
# ---------------------------------------------------------------------------


def test_beat_runs_only_the_daily_collection_every_hour_at_five_past():
    # Every hour, so a PC that was off catches up when it comes back; each
    # store still runs once a day (CollectDaily).
    schedule = app.conf.beat_schedule

    assert set(schedule) == {"collect_daily_offers"}
    assert schedule["collect_daily_offers"]["task"] == (
        "src.celery.tasks.collect_daily_offers"
    )
    assert schedule["collect_daily_offers"]["schedule"] == crontab(minute=5)


# ---------------------------------------------------------------------------
# collect_daily_offers
# ---------------------------------------------------------------------------


def test_daily_collection_runs_under_a_lock_and_releases_it():
    report = CollectionReport(sent=4, not_found=["x"])
    outcomes = [
        StoreOutcome("estante_virtual", "collected", report),
        StoreOutcome("martins_fontes", "paused", detail=f"until {date(2026, 11, 17)}"),
    ]
    redis = MagicMock()
    redis.set.return_value = True
    with (
        patch("src.celery.tasks._redis", redis),
        patch("src.collectors.wiring.collect_daily", return_value=outcomes) as run,
    ):
        result = collect_daily_offers()

    # The run state lives in the backend since 6f-2b: the task passes no Redis.
    run.assert_called_once_with()
    assert redis.set.call_args.kwargs["nx"] is True
    redis.delete.assert_called_once_with(COLLECT_DAILY_LOCK)
    assert result["stores"] == {
        "estante_virtual": "collected: 4 offers sent, 1 not found, 0 failed",
        "martins_fontes": "paused (until 2026-11-17)",
    }


def test_daily_collection_skips_while_another_run_holds_the_lock():
    redis = MagicMock()
    redis.set.return_value = False
    with (
        patch("src.celery.tasks._redis", redis),
        patch("src.collectors.wiring.collect_daily") as run,
    ):
        result = collect_daily_offers()

    run.assert_not_called()
    redis.delete.assert_not_called()
    assert result["status"] == "skipped"


def test_daily_collection_releases_the_lock_when_it_fails():
    redis = MagicMock()
    redis.set.return_value = True
    with (
        patch("src.celery.tasks._redis", redis),
        patch("src.collectors.wiring.collect_daily", side_effect=KeyError("x")),
        pytest.raises(KeyError),
    ):
        collect_daily_offers()

    redis.delete.assert_called_once_with(COLLECT_DAILY_LOCK)


# ---------------------------------------------------------------------------
# Time limits: no task waits forever (Nov 30, 2026)
# ---------------------------------------------------------------------------


def test_every_task_has_a_hard_time_limit_above_its_soft_limit():
    tasks = [t for name, t in app.tasks.items() if name.startswith("src.celery.")]
    assert tasks
    for task in tasks:
        soft = task.soft_time_limit or app.conf.task_soft_time_limit
        hard = task.time_limit or app.conf.task_time_limit
        assert soft is not None and hard is not None, task.name
        assert soft < hard, task.name


def test_the_daily_collection_ends_before_its_lock_expires():
    task = app.tasks["src.celery.tasks.collect_daily_offers"]

    assert task.time_limit is not None
    assert task.time_limit < COLLECT_DAILY_LOCK_SECONDS
    # A full run takes about an hour: the limit must leave room for it.
    assert task.soft_time_limit is not None
    assert task.soft_time_limit >= 2 * 60 * 60
