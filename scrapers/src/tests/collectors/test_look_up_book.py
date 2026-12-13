"""Looking up one book's prices right after a user adds it (Phase 6, slice
6e-2): every active store is asked for the ISBN once, under the same posture
rules as the daily collection, which keeps owning the stores' day."""

from datetime import date

from src.collectors.offers import CollectedOffer
from src.collectors.ports import (
    StoreBlockedError,
    StoreRunState,
    StoreUnavailableError,
)
from src.collectors.use_cases import LookUpBook
from src.tests.collectors.fakes import (
    InMemoryRunLog,
    RecordingLookups,
    RecordingSink,
    ScriptedSource,
    StoreSwitches,
)

TODAY = date(2026, 12, 2)
YESTERDAY = date(2026, 12, 1)
ISBN = "9780316037709"


def offer(url="https://store/1", price=10.0):
    return CollectedOffer(isbn=ISBN, url=url, price=price, condition="new")


def store(name, answer):
    source = ScriptedSource({ISBN: answer})
    source.store_name = name
    return source


def look_up(sources, run_log=None, sink=None, switches=None, lookups=None):
    return LookUpBook(
        sources,
        sink or RecordingSink(),
        run_log or InMemoryRunLog(),
        TODAY,
        switches or StoreSwitches(),
        lookups or RecordingLookups(),
    ).execute(ISBN)


def by_store(outcomes):
    return {o.store_name: o for o in outcomes}


def test_every_active_store_is_asked_and_its_offers_are_sent():
    first = store("first", [offer("https://first/1"), offer("https://first/2")])
    second = store("second", [offer("https://second/1")])
    sink = RecordingSink()

    outcomes = by_store(look_up([first, second], sink=sink))

    assert first.asked == [ISBN] and second.asked == [ISBN]
    assert [o.status for o in outcomes.values()] == ["collected", "collected"]
    assert outcomes["first"].report.sent == 2
    assert [(name, o.url) for name, o in sink.sent] == [
        ("first", "https://first/1"),
        ("first", "https://first/2"),
        ("second", "https://second/1"),
    ]


def test_a_store_without_the_book_reports_not_found():
    outcomes = by_store(look_up([store("first", [])]))

    assert outcomes["first"].report.not_found == [ISBN]


def test_a_store_switched_off_is_not_asked():
    off = store("off", [offer()])

    outcomes = by_store(look_up([off], switches=StoreSwitches(off=["off"])))

    assert outcomes["off"].status == "inactive"
    assert off.asked == []


def test_the_store_switch_unreadable_skips_the_store_but_not_the_others():
    first, second = store("first", [offer()]), store("second", [offer()])
    switches = StoreSwitches(error=ConnectionError("backend down"))

    outcomes = by_store(look_up([first, second], switches=switches))

    assert [o.status for o in outcomes.values()] == ["failed", "failed"]
    assert first.asked == [] and second.asked == []


def test_a_paused_store_is_not_asked():
    paused = store("paused", [offer()])
    log = InMemoryRunLog({"paused": StoreRunState(paused_until=date(2026, 12, 5))})

    outcomes = by_store(look_up([paused], run_log=log))

    assert outcomes["paused"].status == "paused"
    assert paused.asked == []


def test_a_store_that_blocked_us_today_is_not_asked_again_today():
    blocked = store("blocked", [offer()])
    log = InMemoryRunLog({"blocked": StoreRunState(last_blocked=TODAY)})

    outcomes = by_store(look_up([blocked], run_log=log))

    assert outcomes["blocked"].status == "skipped"
    assert blocked.asked == []


def test_a_block_stops_the_store_for_the_rest_of_the_day():
    log = InMemoryRunLog()

    outcomes = by_store(look_up([store("s", StoreBlockedError("403"))], run_log=log))

    assert outcomes["s"].status == "blocked"
    state = log.get("s")
    assert state.last_blocked == TODAY
    assert state.last_run == TODAY  # the daily collection leaves it alone today
    assert state.paused_until is None


def test_a_block_the_day_after_another_pauses_the_store_for_a_week():
    log = InMemoryRunLog({"s": StoreRunState(last_blocked=YESTERDAY)})

    look_up([store("s", StoreBlockedError("captcha"))], run_log=log)

    assert log.get("s").paused_until == date(2026, 12, 9)


def test_a_lookup_does_not_count_as_the_stores_daily_collection():
    log = InMemoryRunLog({"s": StoreRunState(last_run=YESTERDAY)})

    look_up([store("s", [offer()])], run_log=log)

    assert log.get("s") == StoreRunState(last_run=YESTERDAY)


def test_a_store_already_collected_today_is_still_asked_for_the_new_book():
    collected = store("s", [offer()])
    log = InMemoryRunLog({"s": StoreRunState(last_run=TODAY)})

    outcomes = by_store(look_up([collected], run_log=log))

    assert outcomes["s"].status == "collected"
    assert collected.asked == [ISBN]


def test_one_store_down_does_not_stop_the_others():
    down = store("down", StoreUnavailableError("timeout"))
    up = store("up", [offer()])

    outcomes = by_store(look_up([down, up]))

    assert outcomes["down"].report.failed == [(ISBN, "store unavailable: timeout")]
    assert outcomes["up"].report.sent == 1


# --- The last run's offer count and error (Phase 6, slice 6f-2b) ------------


def test_a_block_during_a_lookup_records_why_and_keeps_the_offer_count():
    log = InMemoryRunLog({"s": StoreRunState(last_run=YESTERDAY, last_offer_count=40)})

    look_up([store("s", StoreBlockedError("HTTP 429"))], run_log=log)

    state = log.get("s")
    assert state.last_error == "HTTP 429"
    assert state.last_offer_count == 40


def test_a_lookup_leaves_the_offer_count_and_the_error_alone():
    before = StoreRunState(last_run=YESTERDAY, last_offer_count=40, last_error="x")
    log = InMemoryRunLog({"s": before})

    look_up([store("s", [offer()])], run_log=log)

    assert log.get("s") == before


def test_the_backend_is_told_once_every_store_was_asked():
    sink = RecordingSink()
    lookups = RecordingLookups(sink=sink)
    first = store("first", [offer("https://first/1")])
    second = store("second", [offer("https://second/1")])

    look_up([first, second], sink=sink, lookups=lookups)

    assert lookups.told == [(ISBN, 2)]  # after both stores' offers were sent


def test_a_lookup_where_no_store_was_asked_still_ends():
    lookups = RecordingLookups()

    look_up(
        [store("off", [offer()])], switches=StoreSwitches(off=["off"]), lookups=lookups
    )

    assert [isbn for isbn, _ in lookups.told] == [ISBN]


def test_failing_to_tell_the_backend_keeps_the_outcomes():
    lookups = RecordingLookups(error=RuntimeError("backend down"))

    outcomes = by_store(look_up([store("first", [offer()])], lookups=lookups))

    assert outcomes["first"].status == "collected"
