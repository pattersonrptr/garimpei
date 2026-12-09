"""One-time copy of the stores' run state from Redis to the backend (Phase 6,
slice 6f-2b).

Until 6f-2b the scrapers kept each store's run state in Redis; now the backend
keeps it (decision 16). Run this once on each machine, after the backend has
the store_run_states table and before the scrapers' first run on the new
code, so a pause still running is not lost (posture rule 9). A store the
backend already has a state for is kept, so running it twice is harmless.
Redis is left as it was. Delete this module once every machine has switched.

    python -m src.collectors.copy_run_states
"""

import json
from datetime import date

from src.collectors.ports import StoreRunLog, StoreRunState

KEY_PREFIX = "collectors:run_state:"
_DATES = ("last_run", "last_blocked", "paused_until", "failed_on")


def _from_redis(raw: str) -> StoreRunState:
    data = json.loads(raw)
    return StoreRunState(
        **{
            name: date.fromisoformat(data[name]) if data.get(name) else None
            for name in _DATES
        },
        failed_attempts=int(data.get("failed_attempts") or 0),
    )


def copy_run_states(redis, run_log: StoreRunLog) -> dict[str, str]:
    """Copy every store's state from Redis; per store: copied, kept (the
    backend already has one) or failed (with why)."""
    result: dict[str, str] = {}
    for key in sorted(redis.scan_iter(match=f"{KEY_PREFIX}*")):
        name = key.removeprefix(KEY_PREFIX)
        try:
            if run_log.get(name) != StoreRunState():
                result[name] = "kept"
                continue
            run_log.save(name, _from_redis(redis.get(key)))
            result[name] = "copied"
        except Exception as e:  # noqa: BLE001 - report it, go on with the others
            result[name] = f"failed: {e}"
    return result


if __name__ == "__main__":
    from src.collectors import wiring

    for store, outcome in copy_run_states(wiring.redis(), wiring.run_log()).items():
        print(f"{store}: {outcome}")
