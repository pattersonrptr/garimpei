"""One price point per product per day (decided Nov 25 and Dec 1, 2026).

A second price on the same day replaces the day's point (the latest price
wins); the day turns at midnight in São Paulo, not in UTC.
"""

from datetime import UTC, datetime

from src.app.catalog.entities import PriceHistory
from src.app.catalog.use_cases import CreatePriceHistoryUseCase


class InMemoryPriceHistory:
    def __init__(self):
        self.points: dict[int, PriceHistory] = {}

    def create(self, point):
        point.id = len(self.points) + 1
        self.points[point.id] = point
        return point

    def get_latest_by_product_id(self, product_id):
        mine = [p for p in self.points.values() if p.product_id == product_id]
        return max(mine, key=lambda p: p.created_at, default=None)

    def update(self, point):
        self.points[point.id] = point
        return point


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


def record(prices, product_id, price, when):
    use_case = CreatePriceHistoryUseCase(prices, clock=lambda: when)
    return use_case.execute(PriceHistory(product_id=product_id, price=price))


def points_of(prices, product_id):
    return [
        (p.price, p.created_at)
        for p in sorted(prices.points.values(), key=lambda p: p.created_at)
        if p.product_id == product_id
    ]


def test_a_second_price_on_the_same_day_replaces_the_first():
    prices = InMemoryPriceHistory()
    first = record(prices, 10, 30.0, at(1, 12))

    second = record(prices, 10, 25.0, at(1, 18))

    assert second.id == first.id
    assert points_of(prices, 10) == [(25.0, at(1, 18))]


def test_a_price_on_the_next_day_adds_a_point():
    prices = InMemoryPriceHistory()
    record(prices, 10, 30.0, at(1, 12))

    record(prices, 10, 25.0, at(2, 12))

    assert points_of(prices, 10) == [(30.0, at(1, 12)), (25.0, at(2, 12))]


def test_utc_midnight_does_not_split_a_sao_paulo_day():
    prices = InMemoryPriceHistory()
    record(prices, 10, 30.0, at(1, 23))  # 20:00 in São Paulo, Dec 1

    record(prices, 10, 25.0, at(2, 1))  # 22:00 in São Paulo, still Dec 1

    assert points_of(prices, 10) == [(25.0, at(2, 1))]


def test_the_day_turns_at_midnight_in_sao_paulo():
    prices = InMemoryPriceHistory()
    record(prices, 10, 30.0, at(2, 2, 30))  # 23:30 in São Paulo, Dec 1

    record(prices, 10, 25.0, at(2, 3, 30))  # 00:30 in São Paulo, Dec 2

    assert points_of(prices, 10) == [(30.0, at(2, 2, 30)), (25.0, at(2, 3, 30))]


def test_each_product_has_its_own_point_of_the_day():
    prices = InMemoryPriceHistory()
    record(prices, 10, 30.0, at(1, 12))

    record(prices, 11, 99.0, at(1, 13))

    assert points_of(prices, 10) == [(30.0, at(1, 12))]
    assert points_of(prices, 11) == [(99.0, at(1, 13))]
