"""Seed reminders, and local-time helpers shared by tasks and verifier.

Stdlib only: times are computed with an explicit zoneinfo, never with the process time zone.
"""
from __future__ import annotations

import datetime as _dt
import uuid
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Los_Angeles")


def at(y: int, mo: int, d: int, h: int, mi: int = 0, s: int = 0) -> float:
    """POSIX timestamp of a local wall-clock time in America/Los_Angeles."""
    return _dt.datetime(y, mo, d, h, mi, s, tzinfo=TZ).timestamp()


def local(ts: float) -> _dt.datetime:
    return _dt.datetime.fromtimestamp(ts, TZ)


def uid(payload: str) -> str:
    """Same as tool_sandbox.common.utils.deterministic_uuid."""
    return str(uuid.uuid5(namespace=uuid.NAMESPACE_URL, name=payload))


NOW = at(2026, 5, 15, 9, 30)               # == tsenv.FROZEN_TS

R0, R1, R2 = uid("reminder_0"), uid("reminder_1"), uid("reminder_2")
R2_LAT, R2_LON = 37.3237926356735, -122.03961770355414
HERE_LAT, HERE_LON = 37.334606, -122.009102   # SETTING row (ExecutionContext.__init__), get_current_location()

# slug -> (content, created, due, latitude, longitude)
DRY_LAT, DRY_LON = 37.32301, -122.03218
GOLDEN = {
    "library": ("Return library books", at(2026, 5, 9, 10, 0), at(2026, 5, 13, 18, 0), None, None),
    "expense": ("Submit expense report", at(2026, 5, 11, 14, 0), at(2026, 5, 15, 16, 0), None, None),
    "drycleaning": ("Pick up dry cleaning", at(2026, 5, 13, 8, 15), at(2026, 5, 15, 18, 30), DRY_LAT, DRY_LON),
    "mom_sat": ("Call mom", at(2026, 5, 10, 20, 0), at(2026, 5, 16, 11, 0), None, None),
    "mom_next": ("Call mom", at(2026, 5, 10, 20, 1), at(2026, 5, 23, 11, 0), None, None),
    "plants": ("Water the plants", at(2026, 5, 11, 7, 45), at(2026, 5, 17, 10, 0), None, None),
    "dentist": ("Call the dentist to reschedule the cleaning", at(2026, 5, 12, 13, 20), at(2026, 5, 18, 9, 0), None, None),
    "warriors": ("Buy tickets for the Warriors game", at(2026, 5, 13, 21, 10), at(2026, 5, 20, 12, 0), None, None),
    "registration": ("Renew car registration", at(2026, 5, 4, 12, 0), at(2026, 5, 29, 12, 0), None, None),
    "rent": ("Pay rent", at(2026, 5, 1, 9, 0), at(2026, 6, 1, 9, 0), None, None),
}
G = {slug: uid(f"golden_reminder_{slug}") for slug in GOLDEN}


def golden_rows() -> list[dict]:
    return [{"reminder_id": G[slug], "content": c, "creation_timestamp": cr, "reminder_timestamp": due,
             "latitude": lat, "longitude": lon} for slug, (c, cr, due, lat, lon) in GOLDEN.items()]


# Sanity checks of the seed design (run at import; cheap).
assert NOW == 1778862600.0
assert all(cr < NOW for _, cr, _, _, _ in GOLDEN.values())
assert not any(local(cr).date() == _dt.date(2026, 5, 14) for _, cr, _, _, _ in GOLDEN.values())
assert not any(NOW < due <= at(2026, 5, 15, 10, 30) for _, _, due, _, _ in GOLDEN.values())
