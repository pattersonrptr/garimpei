"""The look_up_book_prices task (Phase 6, slice 6e-2): it shares the daily
collection's lock, so the stores never get two requests from us at once."""

from unittest.mock import patch

import pytest
from celery.exceptions import Retry

from src.celery.tasks import COLLECT_DAILY_LOCK, look_up_book_prices

ISBN = "9780316037709"


class LockRedis:
    """Just enough of redis-py for a lock: SET NX EX and DELETE."""

    def __init__(self):
        self.keys: dict[str, str] = {}
        self.seen_while_running: list[dict] = []

    def set(self, key, value, nx=False, ex=None):
        if nx and key in self.keys:
            return None
        self.keys[key] = value
        return True

    def delete(self, *keys):
        for key in keys:
            self.keys.pop(key, None)


@pytest.fixture
def redis():
    fake = LockRedis()
    with patch("src.celery.tasks._redis", fake):
        yield fake


def test_looks_the_book_up_holding_the_collection_lock_and_then_frees_it(redis):
    def look_up(isbn):
        redis.seen_while_running.append(dict(redis.keys))
        return []

    with patch("src.collectors.wiring.look_up_book", side_effect=look_up) as run:
        look_up_book_prices.apply(args=[ISBN])

    run.assert_called_once_with(ISBN)
    assert COLLECT_DAILY_LOCK in redis.seen_while_running[0]
    assert redis.keys == {}


def test_waits_and_tries_again_while_the_daily_collection_runs(redis):
    redis.keys[COLLECT_DAILY_LOCK] = "running"

    with patch("src.collectors.wiring.look_up_book") as run, pytest.raises(Retry):
        look_up_book_prices.run(ISBN)

    run.assert_not_called()
    assert redis.keys == {COLLECT_DAILY_LOCK: "running"}  # not ours to free


def test_frees_the_lock_when_the_lookup_fails(redis):
    with (
        patch("src.collectors.wiring.look_up_book", side_effect=RuntimeError("boom")),
        pytest.raises(RuntimeError),
    ):
        look_up_book_prices.run(ISBN)

    assert redis.keys == {}
