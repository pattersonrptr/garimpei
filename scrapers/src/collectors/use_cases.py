import logging
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from src.collectors.ports import (
    CollectionQueue,
    FinishedLookups,
    OfferSink,
    OfferSource,
    StoreBlockedError,
    StoreDirectory,
    StoreRunLog,
    StoreRunState,
    StoreUnavailableError,
)

logger = logging.getLogger(__name__)


@dataclass
class CollectionReport:
    sent: int = 0
    not_found: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    blocked: str | None = None  # why the store stopped, if it did
    skipped: list[str] = field(default_factory=list)  # not asked after a block


class CollectOffers:
    """Ask one store for each ISBN and send what it shows to the sink.

    A block stops the store right away; the remaining ISBNs are skipped, not
    retried. A failure on one ISBN is reported and the run goes on.
    """

    def __init__(self, source: OfferSource, sink: OfferSink):
        self.source = source
        self.sink = sink

    def execute(self, isbns: Iterable[str]) -> CollectionReport:
        report = CollectionReport()
        pending = list(isbns)
        for i, isbn in enumerate(pending):
            try:
                offers = self.source.find_offers(isbn)
            except StoreBlockedError as e:
                report.blocked = str(e)
                report.skipped = pending[i + 1 :]
                report.failed.append((isbn, f"blocked: {e}"))
                logger.warning("%s blocked: %s", self.source.store_name, e)
                break
            except StoreUnavailableError as e:
                report.failed.append((isbn, f"store unavailable: {e}"))
                continue
            if not offers:
                report.not_found.append(isbn)
                continue
            for offer in offers:
                try:
                    self.sink.send(self.source.store_name, offer)
                    report.sent += 1
                except Exception as e:  # noqa: BLE001 - one bad send must not stop the run
                    report.failed.append((isbn, f"send failed: {e}"))
        return report


# Posture rule 9: two days blocked in a row pause the store for a week.
PAUSE_AFTER_BLOCKS = timedelta(days=7)
# A run that sends nothing and fails (the store or the backend down) is tried
# again on the next hourly tick, up to this many times a day.
MAX_FAILED_ATTEMPTS_PER_DAY = 3


@dataclass(frozen=True)
class StoreOutcome:
    store_name: str
    # collected | blocked | paused | failed | already_done | skipped | inactive
    status: str
    report: CollectionReport | None = None
    detail: str = ""


class CollectDaily:
    """Collect every store once a day, the stalest books first.

    Meant to be called often (every hour): a store already collected today, or
    paused, is skipped, so a PC that was off at the usual time catches up when
    it is turned on. A block stops the store for the rest of the day; a second
    day in a row pauses it for a week. A run that sent nothing and only failed
    is not counted as done, so the next call tries again (a few times a day).
    """

    def __init__(
        self,
        sources: Iterable[OfferSource],
        queue: CollectionQueue,
        sink: OfferSink,
        run_log: StoreRunLog,
        today: date,
        stores: StoreDirectory | None = None,
    ):
        self.sources = list(sources)
        self.queue = queue
        self.sink = sink
        self.run_log = run_log
        self.today = today
        self.stores = stores

    def execute(self) -> list[StoreOutcome]:
        return [self._collect(source) for source in self.sources]

    def _collect(self, source: OfferSource) -> StoreOutcome:
        name = source.store_name
        if self.stores is not None:
            switched_off = _switched_off(self.stores, name)
            if switched_off:
                return switched_off
        try:
            state = self.run_log.get(name)
        except Exception as e:  # noqa: BLE001 - the backend is down: try next hour
            logger.warning("%s: could not read the run state: %s", name, e)
            return StoreOutcome(name, "failed", detail=f"run state: {e}")
        if _paused(state, self.today):
            return StoreOutcome(name, "paused", detail=f"until {state.paused_until}")
        if state.last_run == self.today:
            return StoreOutcome(name, "already_done")
        attempts = state.failed_attempts if state.failed_on == self.today else 0
        if attempts >= MAX_FAILED_ATTEMPTS_PER_DAY:
            return StoreOutcome(name, "skipped", detail=f"{attempts} failed attempts")

        try:
            isbns = self.queue.isbns_for(name)
        except Exception as e:  # noqa: BLE001 - the backend is down: try next hour
            logger.warning("%s: could not read the collection queue: %s", name, e)
            return StoreOutcome(name, "failed", detail=f"queue: {e}")

        report = CollectOffers(source, self.sink).execute(isbns)

        if report.blocked:
            _record_block(
                self.run_log, name, state, self.today, report.blocked, report.sent
            )
            return StoreOutcome(name, "blocked", report, report.blocked)

        if report.sent == 0 and report.failed:
            _save(
                self.run_log,
                name,
                replace(
                    state,
                    failed_on=self.today,
                    failed_attempts=attempts + 1,
                    last_error=report.failed[0][1],
                ),
            )
            return StoreOutcome(
                name, "failed", report, f"attempt {attempts + 1}, nothing sent"
            )

        _save(
            self.run_log,
            name,
            replace(
                state,
                last_run=self.today,
                paused_until=None,
                last_offer_count=report.sent,
                last_error=None,
            ),
        )
        return StoreOutcome(name, "collected", report)


def _switched_off(stores: StoreDirectory, name: str) -> "StoreOutcome | None":
    """The outcome for a store switched off in the admin, or whose switch
    cannot be read; None when the store may be asked."""
    try:
        if not stores.is_active(name):
            return StoreOutcome(name, "inactive")
    except Exception as e:  # noqa: BLE001 - the backend is down: try later
        logger.warning("%s: could not read the store switch: %s", name, e)
        return StoreOutcome(name, "failed", detail=f"switch: {e}")
    return None


def _paused(state: StoreRunState, today: date) -> bool:
    return bool(state.paused_until and today < state.paused_until)


def _save(run_log: StoreRunLog, name: str, state: StoreRunState) -> None:
    """Keep the store's new state. If the backend cannot take it, the run still
    counts; the store may be asked again on the next tick."""
    try:
        run_log.save(name, state)
    except Exception as e:  # noqa: BLE001 - the backend is down
        logger.warning("%s: could not save the run state: %s", name, e)


def _record_block(
    run_log: StoreRunLog,
    name: str,
    state: StoreRunState,
    today: date,
    reason: str,
    offer_count: int | None = None,
) -> None:
    """A block stops the store for the rest of the day; a second day in a row
    pauses it for a week (posture rule 9). The reason is kept as the last
    error; the offer count only when the daily collection gives one."""
    pause = state.last_blocked == today - timedelta(days=1)
    paused_until = today + PAUSE_AFTER_BLOCKS if pause else None
    blocked = replace(
        state,
        last_run=today,
        last_blocked=today,
        paused_until=paused_until,
        last_error=reason,
    )
    if offer_count is not None:
        blocked = replace(blocked, last_offer_count=offer_count)
    _save(run_log, name, blocked)
    if pause:
        # Decision 11: logs only for now; this is the line to look for.
        logger.error(
            "%s blocked two days in a row; paused until %s. Check the "
            "store by hand before it runs again.",
            name,
            paused_until,
        )


class LookUpBook:
    """Ask every active store for one book right after a user adds it
    (Phase 6, slice 6e-2).

    Same posture as the daily collection: a store switched off, paused or
    that blocked us today is not asked, and a block is recorded the same way.
    A lookup is not the store's daily collection: it leaves the run state
    alone otherwise, and asks even a store already collected today.

    Once every store was asked (or skipped), it tells the backend the lookup
    ended (6h-3); failing to tell it is logged, not raised.
    """

    def __init__(
        self,
        sources: Iterable[OfferSource],
        sink: OfferSink,
        run_log: StoreRunLog,
        today: date,
        stores: StoreDirectory,
        lookups: FinishedLookups,
    ):
        self.sources = list(sources)
        self.sink = sink
        self.run_log = run_log
        self.today = today
        self.stores = stores
        self.lookups = lookups

    def execute(self, isbn13: str) -> list[StoreOutcome]:
        outcomes = [self._look_up(source, isbn13) for source in self.sources]
        try:
            self.lookups.finished(isbn13)
        except Exception:
            # The page then falls back to its "still searching" timer (6h-3).
            logger.warning("Could not tell the backend %s was looked up", isbn13)
        return outcomes

    def _look_up(self, source: OfferSource, isbn13: str) -> StoreOutcome:
        name = source.store_name
        switched_off = _switched_off(self.stores, name)
        if switched_off:
            return switched_off
        state = self.run_log.get(name)
        if _paused(state, self.today):
            return StoreOutcome(name, "paused", detail=f"until {state.paused_until}")
        if state.last_blocked == self.today:
            return StoreOutcome(name, "skipped", detail="blocked us today")

        report = CollectOffers(source, self.sink).execute([isbn13])
        if report.blocked:
            _record_block(self.run_log, name, state, self.today, report.blocked)
            return StoreOutcome(name, "blocked", report, report.blocked)
        return StoreOutcome(name, "collected", report)
