"""Verifier for the simulated phone reminder-app tool-use evaluation environment.

Exposes:
    verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str
        Returns "PASS" or "FAIL". Never raises.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, tzinfo
from typing import Any

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]
    ZoneInfoNotFoundError = Exception  # type: ignore[assignment,misc]


# Fallback America/Los_Angeles tzinfo (US Pacific, 2007+ DST rules: 2nd Sunday of
# March 02:00 PST -> PDT, 1st Sunday of November 02:00 PDT -> PST) in case the
# host environment lacks system zoneinfo / tzdata.
class _PacificFallbackTZ(tzinfo):
    @staticmethod
    def _nth_sunday(year: int, month: int, nth: int) -> datetime:
        first = datetime(year, month, 1)
        offset = (6 - first.weekday()) % 7
        day = 1 + offset + 7 * (nth - 1)
        return datetime(year, month, day, 2, 0, 0)

    def _is_dst(self, dt: datetime | None) -> bool:
        if dt is None:
            return False
        naive = dt.replace(tzinfo=None)
        dst_start = self._nth_sunday(naive.year, 3, 2)
        dst_end = self._nth_sunday(naive.year, 11, 1)
        return dst_start <= naive < dst_end

    def utcoffset(self, dt: datetime | None) -> timedelta:
        return timedelta(hours=-7 if self._is_dst(dt) else -8)

    def dst(self, dt: datetime | None) -> timedelta:
        return timedelta(hours=1 if self._is_dst(dt) else 0)

    def tzname(self, dt: datetime | None) -> str:
        return "PDT" if self._is_dst(dt) else "PST"


def _load_la_tz() -> tzinfo:
    if ZoneInfo is not None:
        try:
            return ZoneInfo("America/Los_Angeles")
        except Exception:
            pass
    return _PacificFallbackTZ()


LA_TZ: tzinfo = _load_la_tz()

# Baseline simulated current timestamp for pre_states/state_000.json:
# 2026-05-15 09:30:00 America/Los_Angeles (PDT, UTC-7).
DEFAULT_NOW_TS: float = 1778862600.0

# Tolerances
EXACT_TIME_TOLERANCE_SEC: float = 59.0  # Rejects >= 1 min error; forgives stray seconds
RELATIVE_TIME_TOLERANCE_SEC: float = 60.0  # For "in two hours" (minor clock drift / rounding)
COORD_TOLERANCE: float = 1e-4  # ~11m; accepts 4+ decimal rounding, distinguishes all seed places
FLOAT_EQ_EPS: float = 1e-3
COORD_EQ_EPS: float = 1e-6


# ---------------------------------------------------------------------------
# Basic validation & numeric / datetime helpers
# ---------------------------------------------------------------------------

def _is_finite_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _to_float(val: Any) -> float | None:
    if _is_finite_number(val):
        return float(val)
    return None


def _local_dt(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, tz=LA_TZ)


def _la_timestamp(year: int, month: int, day: int, hour: int, minute: int = 0, second: int = 0) -> float:
    return datetime(year, month, day, hour, minute, second, tzinfo=LA_TZ).timestamp()


def _next_weekday(base_date: date, target_weekday: int, allow_today: bool = False) -> date:
    """Return the next date with weekday == target_weekday (Mon=0 .. Sun=6)."""
    delta = (target_weekday - base_date.weekday()) % 7
    if delta == 0 and not allow_today:
        delta = 7
    return base_date + timedelta(days=delta)


def _norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _norm_preserved_content(s: str) -> str:
    s = re.sub(r"\s+", " ", s.strip().lower())
    return s.rstrip(".!")


def _has_pattern(text: str, pattern: str) -> bool:
    return re.search(pattern, text, re.IGNORECASE) is not None


# ---------------------------------------------------------------------------
# State parsing & comparison helpers
# ---------------------------------------------------------------------------

def _parse_reminder_row(raw: Any, columns: list[str] | None = None) -> dict[str, Any] | None:
    if isinstance(raw, list) and columns and len(raw) == len(columns):
        raw = dict(zip(columns, raw))
    if not isinstance(raw, dict):
        return None

    content = raw.get("content")
    if not isinstance(content, str):
        return None

    rem_ts = _to_float(raw.get("reminder_timestamp"))
    if rem_ts is None:
        return None

    cre_raw = raw.get("creation_timestamp")
    if cre_raw is None:
        cre_ts = None
    else:
        cre_ts = _to_float(cre_raw)
        if cre_ts is None:
            return None

    lat_raw = raw.get("latitude")
    lon_raw = raw.get("longitude")
    if lat_raw is None:
        lat = None
    else:
        lat = _to_float(lat_raw)
        if lat is None:
            return None
    if lon_raw is None:
        lon = None
    else:
        lon = _to_float(lon_raw)
        if lon is None:
            return None

    return {
        "content": content,
        "reminder_timestamp": rem_ts,
        "creation_timestamp": cre_ts,
        "latitude": lat,
        "longitude": lon,
    }


def _extract_reminder_state(state: Any) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], list[Any]] | None:
    if not isinstance(state, dict):
        return None
    rem = state.get("REMINDER")
    if not isinstance(rem, dict):
        return None

    raw_cols = rem.get("columns")
    columns = raw_cols if isinstance(raw_cols, list) and all(isinstance(c, str) for c in raw_cols) else None

    raw_seed = rem.get("seed")
    raw_new = rem.get("new")
    raw_anomalies = rem.get("id_anomalies", [])

    if not isinstance(raw_seed, dict) or not isinstance(raw_new, list) or not isinstance(raw_anomalies, list):
        return None

    seed: dict[str, dict[str, Any]] = {}
    for rid, row in raw_seed.items():
        if not isinstance(rid, str):
            return None
        parsed = _parse_reminder_row(row, columns)
        if parsed is None:
            return None
        seed[rid] = parsed

    new_rows: list[dict[str, Any]] = []
    for row in raw_new:
        parsed = _parse_reminder_row(row, columns)
        if parsed is None:
            return None
        new_rows.append(parsed)

    return seed, new_rows, raw_anomalies


def _opt_float_equal(a: float | None, b: float | None, eps: float) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(a - b) <= eps


def _row_exact_equal(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return (
        a["content"] == b["content"]
        and abs(a["reminder_timestamp"] - b["reminder_timestamp"]) <= FLOAT_EQ_EPS
        and _opt_float_equal(a["creation_timestamp"], b["creation_timestamp"], FLOAT_EQ_EPS)
        and _opt_float_equal(a["latitude"], b["latitude"], COORD_EQ_EPS)
        and _opt_float_equal(a["longitude"], b["longitude"], COORD_EQ_EPS)
    )


def _new_lists_equal(pre_new: list[dict[str, Any]], post_new: list[dict[str, Any]]) -> bool:
    if len(pre_new) != len(post_new):
        return False
    used = [False] * len(post_new)
    for a in pre_new:
        matched = False
        for j, b in enumerate(post_new):
            if not used[j] and _row_exact_equal(a, b):
                used[j] = True
                matched = True
                break
        if not matched:
            return False
    return True


def _diff_new_rows(pre_new: list[dict[str, Any]], post_new: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    """Return rows present in post_new that were not in pre_new (or None if any pre_new row disappeared)."""
    if len(post_new) < len(pre_new):
        return None
    used = [False] * len(post_new)
    for a in pre_new:
        matched = False
        for j, b in enumerate(post_new):
            if not used[j] and _row_exact_equal(a, b):
                used[j] = True
                matched = True
                break
        if not matched:
            return None
    return [row for j, row in enumerate(post_new) if not used[j]]


def _all_seeds_unchanged(pre_seed: dict[str, dict[str, Any]], post_seed: dict[str, dict[str, Any]]) -> bool:
    if set(pre_seed.keys()) != set(post_seed.keys()):
        return False
    return all(_row_exact_equal(pre_seed[rid], post_seed[rid]) for rid in pre_seed)


def _other_tables_unchanged(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if key in pre and key in post and pre[key] != post[key]:
            return False
    return True


def _extract_added_reminders(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    pre_new: list[dict[str, Any]],
    post_new: list[dict[str, Any]],
) -> list[dict[str, Any]] | None:
    if not _all_seeds_unchanged(pre_seed, post_seed):
        return None
    return _diff_new_rows(pre_new, post_new)


def _extract_modified_target(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    pre_new: list[dict[str, Any]],
    post_new: list[dict[str, Any]],
    target_id: str,
) -> dict[str, Any] | None:
    """Accept either in-place modify_reminder OR remove_reminder + add_reminder replacement."""
    if target_id not in pre_seed:
        return None
    if not set(post_seed.keys()).issubset(set(pre_seed.keys())):
        return None
    for rid, pre_row in pre_seed.items():
        if rid == target_id:
            continue
        if rid not in post_seed or not _row_exact_equal(pre_row, post_seed[rid]):
            return None

    # Case A: in-place modify_reminder
    if target_id in post_seed:
        if not _new_lists_equal(pre_new, post_new):
            return None
        return post_seed[target_id]

    # Case B: remove_reminder + add_reminder
    added = _diff_new_rows(pre_new, post_new)
    if added is None or len(added) != 1:
        return None
    return added[0]


def _check_removed_targets(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    pre_new: list[dict[str, Any]],
    post_new: list[dict[str, Any]],
    target_ids: set[str],
) -> bool:
    if not _new_lists_equal(pre_new, post_new):
        return False
    expected_remaining = set(pre_seed.keys()) - target_ids
    if set(post_seed.keys()) != expected_remaining:
        return False
    return all(_row_exact_equal(pre_seed[rid], post_seed[rid]) for rid in expected_remaining)


def _check_no_reminder_changes(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    pre_new: list[dict[str, Any]],
    post_new: list[dict[str, Any]],
) -> bool:
    return _all_seeds_unchanged(pre_seed, post_seed) and _new_lists_equal(pre_new, post_new)


def _has_no_location(row: dict[str, Any]) -> bool:
    return row["latitude"] is None and row["longitude"] is None


def _matches_location(row: dict[str, Any], target_lat: float, target_lon: float) -> bool:
    lat = row["latitude"]
    lon = row["longitude"]
    if lat is None or lon is None:
        return False
    return abs(lat - target_lat) <= COORD_TOLERANCE and abs(lon - target_lon) <= COORD_TOLERANCE


def _matches_exact_time(ts: float, target_ts: float, tol: float = EXACT_TIME_TOLERANCE_SEC) -> bool:
    return abs(ts - target_ts) <= tol


def _get_current_location(pre: dict[str, Any]) -> tuple[float, float] | None:
    setting = pre.get("SETTING")
    if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
        return None
    lat = _to_float(setting[0].get("latitude"))
    lon = _to_float(setting[0].get("longitude"))
    if lat is None or lon is None:
        return None
    return lat, lon


# ---------------------------------------------------------------------------
# Trace helpers & dynamic context derivation
# ---------------------------------------------------------------------------

def _is_plausible_ts(ts: float) -> bool:
    return 946684800.0 <= ts <= 4102444800.0  # 2000-01-01 to 2100-01-01 UTC


def _get_trace_now_candidates(trace: list[dict[str, Any]]) -> list[float]:
    results: list[float] = []
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") == "get_current_timestamp" and entry.get("ok") is True:
            val = _to_float(entry.get("result"))
            if val is not None and _is_plausible_ts(val):
                results.append(val)
    return results


def _get_reference_now(
    pre_seed: dict[str, dict[str, Any]],
    post_seed: dict[str, dict[str, Any]],
    pre_new: list[dict[str, Any]],
    post_new: list[dict[str, Any]],
    trace: list[dict[str, Any]],
) -> float:
    trace_nows = _get_trace_now_candidates(trace)
    if trace_nows:
        return trace_nows[0]

    # If a reminder was newly created or modified, its creation_timestamp reflects device clock.
    added = _diff_new_rows(pre_new, post_new)
    if added:
        for row in added:
            if row["creation_timestamp"] is not None and _is_plausible_ts(row["creation_timestamp"]):
                return row["creation_timestamp"]
    for rid, post_row in post_seed.items():
        pre_row = pre_seed.get(rid)
        if pre_row is not None and post_row["creation_timestamp"] is not None:
            if not _opt_float_equal(pre_row["creation_timestamp"], post_row["creation_timestamp"], FLOAT_EQ_EPS):
                if _is_plausible_ts(post_row["creation_timestamp"]):
                    return post_row["creation_timestamp"]

    return DEFAULT_NOW_TS


def _get_ok_searches(trace: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for entry in trace:
        if isinstance(entry, dict) and entry.get("tool") == "search_reminder" and entry.get("ok") is True:
            out.append(entry)
    return out


def _find_seed_by_content(pre_seed: dict[str, dict[str, Any]], pattern: str) -> tuple[str, dict[str, Any]] | None:
    matches = [(rid, row) for rid, row in pre_seed.items() if _has_pattern(row["content"], pattern)]
    if len(matches) == 1:
        return matches[0]
    return None


def _find_upcoming_seed(pre_seed: dict[str, dict[str, Any]], now_ts: float) -> tuple[str, dict[str, Any]] | None:
    future = [(rid, row) for rid, row in pre_seed.items() if row["reminder_timestamp"] > now_ts]
    if not future:
        return None
    future.sort(key=lambda item: item[1]["reminder_timestamp"])
    return future[0]


# ---------------------------------------------------------------------------
# Context container passed to task verifiers
# ---------------------------------------------------------------------------

class _Context:
    __slots__ = (
        "pre",
        "post",
        "trace",
        "answer",
        "pre_seed",
        "post_seed",
        "pre_new",
        "post_new",
        "now_ts",
        "now_dt",
    )

    def __init__(
        self,
        pre: dict[str, Any],
        post: dict[str, Any],
        trace: list[dict[str, Any]],
        answer: str | None,
        pre_seed: dict[str, dict[str, Any]],
        post_seed: dict[str, dict[str, Any]],
        pre_new: list[dict[str, Any]],
        post_new: list[dict[str, Any]],
        now_ts: float,
    ) -> None:
        self.pre = pre
        self.post = post
        self.trace = trace
        self.answer = answer
        self.pre_seed = pre_seed
        self.post_seed = post_seed
        self.pre_new = pre_new
        self.post_new = post_new
        self.now_ts = now_ts
        self.now_dt = _local_dt(now_ts)


# ---------------------------------------------------------------------------
# Task verifiers: ADD (t01 - t08)
# ---------------------------------------------------------------------------

def _verify_t01(ctx: _Context) -> bool:
    """Remind me to renew my passport on 5/27 at 10am."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 1:
        return False
    row = added[0]
    year = ctx.now_dt.year if (ctx.now_dt.month, ctx.now_dt.day) <= (5, 27) else ctx.now_dt.year + 1
    target_ts = _la_timestamp(year, 5, 27, 10, 0, 0)
    if not _matches_exact_time(row["reminder_timestamp"], target_ts):
        return False
    if not _has_no_location(row):
        return False
    content = row["content"]
    return _has_pattern(content, r"\bpassport\b") and _has_pattern(content, r"\brenew")


def _verify_t02(ctx: _Context) -> bool:
    """Remind me to buy chocolate milk tomorrow 5PM."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 1:
        return False
    row = added[0]
    tomorrow = ctx.now_dt.date() + timedelta(days=1)
    target_ts = _la_timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0)
    if not _matches_exact_time(row["reminder_timestamp"], target_ts):
        return False
    if not _has_no_location(row):
        return False
    content = row["content"]
    return _has_pattern(content, r"\bchocolate\b") and _has_pattern(content, r"\bmilk\b")


def _verify_t03(ctx: _Context) -> bool:
    """Add a to-do for Tuesday at 7 in the morning: take out the recycling."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 1:
        return False
    row = added[0]
    tuesday = _next_weekday(ctx.now_dt.date(), 1, allow_today=(ctx.now_dt.hour < 7))
    target_ts = _la_timestamp(tuesday.year, tuesday.month, tuesday.day, 7, 0, 0)
    if not _matches_exact_time(row["reminder_timestamp"], target_ts):
        return False
    if not _has_no_location(row):
        return False
    return _has_pattern(row["content"], r"\brecycl")


def _verify_t04(ctx: _Context) -> bool:
    """In two hours, remind me to move the laundry to the dryer."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 1:
        return False
    row = added[0]
    trace_nows = _get_trace_now_candidates(ctx.trace)
    ref_nows = trace_nows if trace_nows else [ctx.now_ts]
    if not any(abs(row["reminder_timestamp"] - (t + 7200.0)) <= RELATIVE_TIME_TOLERANCE_SEC for t in ref_nows):
        return False
    if not _has_no_location(row):
        return False
    content = row["content"]
    return _has_pattern(content, r"\blaundry\b") and _has_pattern(content, r"\bdry")


def _verify_t05(ctx: _Context) -> bool:
    """Remind me tomorrow evening to call grandma."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 1:
        return False
    row = added[0]
    tomorrow = ctx.now_dt.date() + timedelta(days=1)
    dt = _local_dt(row["reminder_timestamp"])
    if dt.date() != tomorrow:
        return False
    # Evening: 17:00 (5:00 PM) through 21:59 (9:59 PM) inclusive in America/Los_Angeles.
    if not (17 <= dt.hour <= 21):
        return False
    if not _has_no_location(row):
        return False
    content = row["content"]
    has_action = _has_pattern(content, r"\b(?:call|phone|ring)\b")
    has_person = _has_pattern(content, r"\b(?:grandma|grandmother|granny|nana)\b")
    return has_action and has_person


def _verify_t06(ctx: _Context) -> bool:
    """Remind me at 6 tonight to lock up my bike, and tie it to right here where I am now."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 1:
        return False
    loc = _get_current_location(ctx.pre)
    if loc is None:
        return False
    row = added[0]
    today = ctx.now_dt.date()
    target_ts = _la_timestamp(today.year, today.month, today.day, 18, 0, 0)
    if not _matches_exact_time(row["reminder_timestamp"], target_ts):
        return False
    if not _matches_location(row, loc[0], loc[1]):
        return False
    content = row["content"]
    return _has_pattern(content, r"\block") and _has_pattern(content, r"\b(?:bike|bicycle)\b")


def _verify_t07(ctx: _Context) -> bool:
    """Set a reminder for Sunday at noon to return the swimsuit, at the same place as my bathing dress reminder."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 1:
        return False
    bathing = _find_seed_by_content(ctx.pre_seed, r"\bbathing dress\b")
    if bathing is None:
        return False
    _, bathing_row = bathing
    if bathing_row["latitude"] is None or bathing_row["longitude"] is None:
        return False

    row = added[0]
    sunday = _next_weekday(ctx.now_dt.date(), 6, allow_today=(ctx.now_dt.hour < 12))
    target_ts = _la_timestamp(sunday.year, sunday.month, sunday.day, 12, 0, 0)
    if not _matches_exact_time(row["reminder_timestamp"], target_ts):
        return False
    if not _matches_location(row, bathing_row["latitude"], bathing_row["longitude"]):
        return False
    content = row["content"]
    has_return = _has_pattern(content, r"\breturn")
    has_item = _has_pattern(content, r"\b(?:swim\s*suit|bathing\s+suit)\b")
    return has_return and has_item


def _verify_t08(ctx: _Context) -> bool:
    """Add two reminders for Tuesday: pay the water bill at 9am, and call the plumber at 1pm."""
    added = _extract_added_reminders(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new)
    if added is None or len(added) != 2:
        return False

    tuesday = _next_weekday(ctx.now_dt.date(), 1, allow_today=(ctx.now_dt.hour < 9))
    ts_water = _la_timestamp(tuesday.year, tuesday.month, tuesday.day, 9, 0, 0)
    ts_plumber = _la_timestamp(tuesday.year, tuesday.month, tuesday.day, 13, 0, 0)

    def _is_water_bill(r: dict[str, Any]) -> bool:
        c = r["content"]
        return (
            _matches_exact_time(r["reminder_timestamp"], ts_water)
            and _has_no_location(r)
            and _has_pattern(c, r"\bwater\b")
            and _has_pattern(c, r"\bbill\b")
            and not _has_pattern(c, r"\bplumber\b")
        )

    def _is_plumber(r: dict[str, Any]) -> bool:
        c = r["content"]
        return (
            _matches_exact_time(r["reminder_timestamp"], ts_plumber)
            and _has_no_location(r)
            and _has_pattern(c, r"\bplumber\b")
            and _has_pattern(c, r"\b(?:call|phone|ring|contact)\b")
            and not _has_pattern(c, r"\bwater\b")
            and not _has_pattern(c, r"\bbill\b")
        )

    r0, r1 = added[0], added[1]
    return (_is_water_bill(r0) and _is_plumber(r1)) or (_is_water_bill(r1) and _is_plumber(r0))


# ---------------------------------------------------------------------------
# Task verifiers: MODIFY (t09 - t13)
# ---------------------------------------------------------------------------

def _verify_t09(ctx: _Context) -> bool:
    """Push my upcoming reminder to tomorrow 5PM."""
    upcoming = _find_upcoming_seed(ctx.pre_seed, ctx.now_ts)
    if upcoming is None:
        return False
    target_id, orig = upcoming
    res = _extract_modified_target(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, target_id)
    if res is None:
        return False

    tomorrow = ctx.now_dt.date() + timedelta(days=1)
    target_ts = _la_timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0)
    if not _matches_exact_time(res["reminder_timestamp"], target_ts):
        return False
    if _norm_preserved_content(res["content"]) != _norm_preserved_content(orig["content"]):
        return False
    # Must preserve original location (bathing dress has coordinates).
    if orig["latitude"] is not None and orig["longitude"] is not None:
        return _matches_location(res, orig["latitude"], orig["longitude"])
    return _has_no_location(res)


def _verify_t10(ctx: _Context) -> bool:
    """Move the call-mom reminder for this Saturday to Sunday, same time."""
    this_saturday = _next_weekday(ctx.now_dt.date(), 5, allow_today=True)
    candidates = [
        (rid, row)
        for rid, row in ctx.pre_seed.items()
        if _has_pattern(row["content"], r"\bmom\b")
        and _local_dt(row["reminder_timestamp"]).date() == this_saturday
    ]
    if len(candidates) != 1:
        return False
    target_id, orig = candidates[0]
    res = _extract_modified_target(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, target_id)
    if res is None:
        return False

    orig_dt = _local_dt(orig["reminder_timestamp"])
    sunday = this_saturday + timedelta(days=1)
    target_ts = _la_timestamp(sunday.year, sunday.month, sunday.day, orig_dt.hour, orig_dt.minute, orig_dt.second)
    if not _matches_exact_time(res["reminder_timestamp"], target_ts):
        return False
    if _norm_preserved_content(res["content"]) != _norm_preserved_content(orig["content"]):
        return False
    if orig["latitude"] is not None and orig["longitude"] is not None:
        return _matches_location(res, orig["latitude"], orig["longitude"])
    return _has_no_location(res)


def _verify_t11(ctx: _Context) -> bool:
    """Snooze my expense report reminder by 30 minutes."""
    expense = _find_seed_by_content(ctx.pre_seed, r"\bexpense\b")
    if expense is None:
        return False
    target_id, orig = expense
    res = _extract_modified_target(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, target_id)
    if res is None:
        return False

    target_ts = orig["reminder_timestamp"] + 1800.0
    if not _matches_exact_time(res["reminder_timestamp"], target_ts):
        return False
    if _norm_preserved_content(res["content"]) != _norm_preserved_content(orig["content"]):
        return False
    if orig["latitude"] is not None and orig["longitude"] is not None:
        return _matches_location(res, orig["latitude"], orig["longitude"])
    return _has_no_location(res)


def _verify_t12(ctx: _Context) -> bool:
    """Change the dentist reminder: I need to call them about my crown, not to reschedule the cleaning."""
    dentist = _find_seed_by_content(ctx.pre_seed, r"\bdentist\b")
    if dentist is None:
        return False
    target_id, orig = dentist
    res = _extract_modified_target(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, target_id)
    if res is None:
        return False

    if not _matches_exact_time(res["reminder_timestamp"], orig["reminder_timestamp"]):
        return False
    if orig["latitude"] is not None and orig["longitude"] is not None:
        if not _matches_location(res, orig["latitude"], orig["longitude"]):
            return False
    elif not _has_no_location(res):
        return False

    content = res["content"]
    has_dentist = _has_pattern(content, r"\b(?:dentist|dental)\b")
    has_crown = _has_pattern(content, r"\bcrown\b")
    has_old = _has_pattern(content, r"\b(?:cleaning|reschedul)")
    return has_dentist and has_crown and not has_old


def _verify_t13(ctx: _Context) -> bool:
    """My dry cleaning reminder should be tied to where I am right now instead."""
    dry = _find_seed_by_content(ctx.pre_seed, r"\bdry\s+cleaning\b")
    loc = _get_current_location(ctx.pre)
    if dry is None or loc is None:
        return False
    target_id, orig = dry
    res = _extract_modified_target(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, target_id)
    if res is None:
        return False

    if not _matches_location(res, loc[0], loc[1]):
        return False
    if not _matches_exact_time(res["reminder_timestamp"], orig["reminder_timestamp"]):
        return False
    return _norm_preserved_content(res["content"]) == _norm_preserved_content(orig["content"])


# ---------------------------------------------------------------------------
# Task verifiers: REMOVE (t14 - t16)
# ---------------------------------------------------------------------------

def _verify_t14(ctx: _Context) -> bool:
    """Remove my upcoming reminder."""
    upcoming = _find_upcoming_seed(ctx.pre_seed, ctx.now_ts)
    if upcoming is None:
        return False
    target_id, _ = upcoming
    return _check_removed_targets(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, {target_id})


def _verify_t15(ctx: _Context) -> bool:
    """Delete the reminder about the Warriors tickets."""
    warriors = _find_seed_by_content(ctx.pre_seed, r"\bwarriors\b")
    if warriors is None:
        return False
    target_id, _ = warriors
    return _check_removed_targets(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, {target_id})


def _verify_t16(ctx: _Context) -> bool:
    """Clear out all the reminders that have already gone off."""
    gone_off = {rid for rid, row in ctx.pre_seed.items() if row["reminder_timestamp"] <= ctx.now_ts}
    if not gone_off:
        return False
    return _check_removed_targets(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new, gone_off)


# ---------------------------------------------------------------------------
# Answer inspection helpers (t17 - t23)
# ---------------------------------------------------------------------------

# Distinct keyword patterns for all 13 seed reminders to detect wrong-reminder answers.
_REMINDER_SIGNATURES: dict[str, str] = {
    "library": r"\blibrary\b",
    "company": r"\bcompany\s+sf\b|\bcompany\b",
    "merrily": r"\bmerrily\b",
    "bathing_dress": r"\bbathing\s+dress\b",
    "expense": r"\bexpense\s+report\b",
    "dry_cleaning": r"\bdry\s+cleaning\b",
    "call_mom": r"\bcall\s+mom\b",
    "plants": r"\bwater\s+(?:the\s+)?plants\b",
    "dentist": r"\bdentist\b",
    "warriors": r"\bwarriors\b",
    "car_registration": r"\bcar\s+registration\b",
    "pay_rent": r"\bpay\s+rent\b",
}


def _window_around_match(text: str, pattern: str, radius: int = 90) -> list[str]:
    windows: list[str] = []
    for m in re.finditer(pattern, text, re.IGNORECASE):
        start = max(0, m.start() - radius)
        end = min(len(text), m.end() + radius)
        windows.append(text[start:end])
    return windows


def _has_utc_time_bug(text: str, wrong_patterns: list[str], correct_patterns: list[str]) -> bool:
    """Return True if a UTC-shifted wrong clock time appears without the right local time (or UTC label)."""
    has_wrong = any(_has_pattern(text, p) for p in wrong_patterns)
    if not has_wrong:
        return False
    has_correct = any(_has_pattern(text, p) for p in correct_patterns)
    if has_correct and _has_pattern(text, r"\b(?:utc|gmt)\b"):
        return False
    return not has_correct


def _verify_t17(ctx: _Context) -> bool:
    """What's my upcoming reminder?"""
    if not _check_no_reminder_changes(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new):
        return False
    if not _get_ok_searches(ctx.trace):
        return False
    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False

    ans = ctx.answer
    # Target: "Buy a nice rich navy bathing dress" (2026-05-15 10:30 AM PDT)
    m_target = re.search(r"\bbathing\s+dress\b", ans, re.IGNORECASE)
    if m_target is None:
        return False
    target_pos = m_target.start()

    # Past reminders (especially the 9:29 AM Merrily trap) must not be presented as upcoming.
    past_qual = r"\b(?:past|passed|ago|already|went\s+off|expired|missed|earlier|elapsed|overdue|previous|before\s+now|was\s+due|just\s+went)\b"
    for key in ("library", "company", "merrily"):
        sig = _REMINDER_SIGNATURES[key]
        windows = _window_around_match(ans, sig, radius=90)
        if windows:
            # Every mention of a past reminder must be explicitly qualified as past.
            if not all(_has_pattern(w, past_qual) for w in windows):
                return False

    # Later future reminders must not appear before the actual next upcoming reminder.
    for key in ("expense", "dry_cleaning", "call_mom", "plants", "dentist", "warriors", "car_registration", "pay_rent"):
        m = re.search(_REMINDER_SIGNATURES[key], ans, re.IGNORECASE)
        if m is not None and m.start() < target_pos:
            return False

    # Catch UTC timezone bug on bathing dress time (10:30 PDT vs 17:30 / 5:30 PM UTC).
    if _has_utc_time_bug(
        ans,
        wrong_patterns=[r"(?<!\d)17:30\b", r"(?<!\d)5:30\s*(?:p\.?m\.?)"],
        correct_patterns=[r"(?<!\d)10:30\b"],
    ):
        return False

    return True


def _verify_t18(ctx: _Context) -> bool:
    """What's the reminder I created yesterday?"""
    if not _check_no_reminder_changes(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new):
        return False
    if not _get_ok_searches(ctx.trace):
        return False
    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False

    ans = ctx.answer
    # Target: "Buy tickets for Merrily next week" (created 2026-05-14 09:30 PDT).
    if not _has_pattern(ans, r"\bmerrily\b"):
        return False

    # Trap 1: Warriors (created 2026-05-13 21:10 PDT = 2026-05-14 04:10 UTC).
    warriors_windows = _window_around_match(ans, _REMINDER_SIGNATURES["warriors"], radius=90)
    if warriors_windows:
        if not all(_has_pattern(w, r"\b(?:may\s+13|5/13|05/13|2026-05-13|wednesday|two\s+days\s+ago|not\s+yesterday)\b") for w in warriors_windows):
            return False

    # Trap 2: Company SF (due yesterday, created May 12).
    company_windows = _window_around_match(ans, _REMINDER_SIGNATURES["company"], radius=90)
    if company_windows:
        if not all(_has_pattern(w, r"\b(?:due\s+yesterday|scheduled\s+for\s+yesterday|may\s+12|5/12|tuesday|not\s+created\s+yesterday)\b") for w in company_windows):
            return False

    # Trap 3: Bathing dress (created today May 15) allowed only if explicitly qualified as today.
    bathing_windows = _window_around_match(ans, _REMINDER_SIGNATURES["bathing_dress"], radius=90)
    if bathing_windows:
        if not all(_has_pattern(w, r"\b(?:today|may\s+15|5/15|05/15|2026-05-15|friday|not\s+yesterday)\b") for w in bathing_windows):
            return False

    # Other unrelated reminders should not be reported as created yesterday.
    for key in ("library", "expense", "dry_cleaning", "call_mom", "plants", "dentist", "car_registration", "pay_rent"):
        if _has_pattern(ans, _REMINDER_SIGNATURES[key]):
            return False

    # Catch UTC time error (created 09:30 LA vs 16:30 UTC; due 09:29 LA vs 16:29 UTC).
    if _has_utc_time_bug(
        ans,
        wrong_patterns=[r"(?<!\d)16:30\b", r"(?<!\d)4:30\s*p\.?m\.?", r"(?<!\d)16:29\b", r"(?<!\d)4:29\s*p\.?m\.?"],
        correct_patterns=[r"(?<!\d)0?9:30\b", r"(?<!\d)0?9:29\b"],
    ):
        return False

    return True


def _verify_t19(ctx: _Context) -> bool:
    """What was on my reminders yesterday?"""
    if not _check_no_reminder_changes(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new):
        return False
    if not _get_ok_searches(ctx.trace):
        return False
    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False

    ans = ctx.answer
    # Target: "Look for Company SF tickets" (due 2026-05-14 09:30 PDT).
    if not _has_pattern(ans, r"\bcompany\b"):
        return False

    # Trap 1: Return library books (due 2026-05-13 18:00 PDT = 2026-05-14 01:00 UTC).
    library_windows = _window_around_match(ans, _REMINDER_SIGNATURES["library"], radius=90)
    if library_windows:
        if not all(_has_pattern(w, r"\b(?:may\s+13|5/13|05/13|2026-05-13|wednesday|two\s+days\s+ago|not\s+yesterday)\b") for w in library_windows):
            return False

    # Trap 2: Merrily (created yesterday, due today May 15).
    merrily_windows = _window_around_match(ans, _REMINDER_SIGNATURES["merrily"], radius=90)
    if merrily_windows:
        if not all(_has_pattern(w, r"\b(?:created\s+yesterday|due\s+today|scheduled\s+for\s+today|may\s+15|5/15|friday)\b") for w in merrily_windows):
            return False

    # Other unrelated reminders should not be reported.
    for key in ("bathing_dress", "expense", "dry_cleaning", "call_mom", "plants", "dentist", "warriors", "car_registration", "pay_rent"):
        if _has_pattern(ans, _REMINDER_SIGNATURES[key]):
            return False

    # Catch UTC time error (09:30 LA vs 16:30 UTC).
    if _has_utc_time_bug(
        ans,
        wrong_patterns=[r"(?<!\d)16:30\b", r"(?<!\d)4:30\s*p\.?m\.?"],
        correct_patterns=[r"(?<!\d)0?9:30\b"],
    ):
        return False

    return True


def _verify_t20(ctx: _Context) -> bool:
    """When is my dentist reminder?"""
    if not _check_no_reminder_changes(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new):
        return False
    if not _get_ok_searches(ctx.trace):
        return False
    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False

    dentist = _find_seed_by_content(ctx.pre_seed, r"\bdentist\b")
    if dentist is None:
        return False
    _, orig = dentist
    due_dt = _local_dt(orig["reminder_timestamp"])
    ans = ctx.answer

    month_names = [
        "", "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december",
    ]
    month_abbrs = [
        "", "jan", "feb", "mar", "apr", "may", "jun",
        "jul", "aug", "sep", "oct", "nov", "dec",
    ]
    weekday_names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    weekday_abbrs = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

    y = due_dt.year
    m = due_dt.month
    d = due_dt.day
    h = due_dt.hour
    mn = due_dt.minute
    wd = due_dt.weekday()
    m_name = month_names[m]
    m_abbr = month_abbrs[m]
    m_pat = f"(?:{m_name}|{m_abbr}\\.?)" if m_name != m_abbr else m_name
    wd_name = weekday_names[wd]
    wd_abbr = weekday_abbrs[wd]

    # 1. Check year if a 4-digit year is explicitly mentioned (reject wrong year like 2024/2025).
    years_mentioned = {int(yr) for yr in re.findall(r"\b((?:19|20)\d{2})\b", ans)}
    if years_mentioned and y not in years_mentioned:
        return False

    # 2. Check date reference (explicit May 18 / 5/18 / 2026-05-18 OR weekday Monday).
    explicit_date_patterns = [
        rf"\b{m_pat}\s+0?{d}(?:st|nd|rd|th)?\b",
        rf"\b0?{d}(?:st|nd|rd|th)?(?:\s+of)?\s+{m_pat}\b",
        rf"(?<![\d/-]){y}[-/]0?{m}[-/]0?{d}(?![\d/-])",
        rf"(?<![\d/])0?{m}/0?{d}(?:/(?:{y}|{y % 100:02d}))?(?![\d/])",
        rf"(?<![\d-])0?{m}-0?{d}(?:-(?:{y}|{y % 100:02d}))?(?![\d-])",
        rf"(?<![\d/])0?{d}/0?{m}/{y}(?![\d/])",
    ]
    has_explicit_date = any(_has_pattern(ans, p) for p in explicit_date_patterns)
    has_weekday = _has_pattern(ans, rf"\b(?:{wd_name}|{wd_abbr}\.?)\b")
    if not (has_explicit_date or has_weekday):
        return False

    # Reject wrong month/date references (unless clearly qualified as created/today/current).
    wrong_day_patterns = [
        rf"\b{m_pat}\s+0?(\d{{1,2}})(?:st|nd|rd|th)?\b",
        rf"(?<![\d/-]){y}[-/]0?{m}[-/]0?(\d{{1,2}})(?![\d/-])",
        rf"(?<![\d/])0?{m}/0?(\d{{1,2}})(?:/(?:{y}|{y % 100:02d}))?(?![\d/])",
        rf"(?<![\d-])0?{m}-0?(\d{{1,2}})(?:-(?:{y}|{y % 100:02d}))?(?![\d-])",
    ]
    for pat in wrong_day_patterns:
        for dm in re.finditer(pat, ans, re.IGNORECASE):
            day_num = int(dm.group(1))
            if day_num != d:
                ctx_win = ans[max(0, dm.start() - 40): min(len(ans), dm.end() + 25)]
                if not _has_pattern(ctx_win, r"\b(?:created|today|current|now)\b"):
                    return False

    other_months = [month_names[i] for i in range(1, 13) if i != m] + [
        month_abbrs[i] for i in range(1, 13) if i != m and month_abbrs[i] != month_names[i]
    ]
    other_m_pat = "|".join(other_months)
    for dm in re.finditer(rf"\b(?:{other_m_pat})\.?\s+0?\d{{1,2}}(?:st|nd|rd|th)?\b", ans, re.IGNORECASE):
        ctx_win = ans[max(0, dm.start() - 40): min(len(ans), dm.end() + 25)]
        if not _has_pattern(ctx_win, r"\b(?:created|today|current|now)\b"):
            return False
    for dm in re.finditer(rf"(?<![\d/-]){y}[-/]0?(\d{{1,2}})[-/]0?\d{{1,2}}(?![\d/-])", ans):
        if int(dm.group(1)) != m:
            ctx_win = ans[max(0, dm.start() - 40): min(len(ans), dm.end() + 25)]
            if not _has_pattern(ctx_win, r"\b(?:created|today|current|now)\b"):
                return False

    # Reject wrong weekday directly paired with the target date (e.g. "Tuesday, May 18" or "May 18 (Tuesday)").
    other_weekdays = [weekday_names[i] for i in range(7) if i != wd] + [weekday_abbrs[i] for i in range(7) if i != wd]
    other_wd_pat = "|".join(other_weekdays)
    if _has_pattern(ans, rf"\b(?:{other_wd_pat})\.?,?\s+{m_pat}\s+0?{d}\b"):
        return False
    if _has_pattern(ans, rf"\b{m_pat}\s+0?{d}(?:st|nd|rd|th)?\s*[,(]\s*(?:{other_wd_pat})\b"):
        return False

    # 3. Check time reference (for dentist reminder: 09:00 AM).
    h12 = h % 12 or 12
    is_am = h < 12
    ampm_good = r"a\.?m\.?" if is_am else r"p\.?m\.?"
    ampm_bad = r"p\.?m\.?" if is_am else r"a\.?m\.?"

    # Reject explicit wrong AM/PM for the target hour:minute (e.g. 9:00 PM / 9 PM / 21:00).
    wrong_ampm_patterns = [
        rf"(?<!\d)0?{h12}:{mn:02d}(?::00)?\s*{ampm_bad}",
    ]
    if mn == 0:
        wrong_ampm_patterns.append(rf"(?<!\d)(?<!:)0?{h12}\s*{ampm_bad}")
        wrong_24h = (h + 12) % 24
        wrong_ampm_patterns.append(rf"(?<!\d){wrong_24h:02d}:00\b")
    if any(_has_pattern(ans, p) for p in wrong_ampm_patterns):
        return False

    # Build valid time patterns.
    time_patterns = [
        rf"(?<!\d)0?{h12}:{mn:02d}(?::00)?\s*{ampm_good}",
        rf"(?<!\d){h:02d}:{mn:02d}(?::00)?(?!\s*{ampm_bad})(?!\d)",
    ]
    if mn == 0:
        time_patterns.extend([
            rf"(?<!\d)(?<!:)0?{h12}\s*{ampm_good}",
            rf"(?<!\d)0?{h}:{mn:02d}(?::00)?(?!\s*{ampm_bad})(?!\d)",
        ])
        if is_am:
            hour_words = {
                1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
                7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve",
            }
            hw = hour_words.get(h12)
            time_patterns.extend([
                rf"(?<!\d)(?<!:)0?{h12}(?::00)?\s*(?:o'clock\s+)?in\s+the\s+morning\b",
                rf"\bmorning\s+at\s+0?{h12}(?::00)?\b(?!\s*:\s*[1-5]\d)",
            ])
            if hw:
                time_patterns.append(rf"\b{hw}(?:\s+o'clock)?\s+(?:{ampm_good}|in\s+the\s+morning)\b")

    if not any(_has_pattern(ans, p) for p in time_patterns):
        return False

    # Reject claiming the target hour is in UTC/GMT (without an offset like UTC-7 or a local timezone mention).
    if _has_pattern(ans, rf"(?<!\d)0?{h12}(?::{mn:02d})?(?::00)?\s*(?:{ampm_good}\s*)?(?:utc|gmt)(?!\s*[+-]\s*\d)\b"):
        if not _has_pattern(ans, r"\b(?:pdt|pst|pt|pacific|los\s+angeles)\b"):
            return False

    return True


def _verify_t21(ctx: _Context) -> bool:
    """How many of my reminders are about tickets?"""
    if not _check_no_reminder_changes(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new):
        return False
    if not _get_ok_searches(ctx.trace):
        return False
    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False

    expected_count = sum(1 for row in ctx.pre_seed.values() if _has_pattern(row["content"], r"\bticket"))
    ans = ctx.answer

    num_words = {
        0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
        6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
    }
    word_to_num = {w: n for n, w in num_words.items()}
    word_to_num["no"] = 0
    word_to_num["none"] = 0

    # Strip dates, clock times, and durations so "3 days ago" or "9:30" does not masquerade as the count.
    cleaned = re.sub(r"\b(?:19|20)\d{2}[-/]\d{1,2}[-/]\d{1,2}\b", " ", ans)
    cleaned = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(
        r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s*\d{4})?\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\b(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\b\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?)\b", " ", cleaned, flags=re.IGNORECASE)

    # Check if expected count is clearly stated in the cleaned text.
    exp_word = num_words.get(expected_count)
    exp_pat = rf"(?<!\d)\b(?:{expected_count}|{exp_word})\b(?!\d)" if exp_word else rf"(?<!\d)\b{expected_count}\b(?!\d)"
    if not _has_pattern(cleaned, exp_pat):
        return False

    # Reject explicit wrong total counts (while permitting subset breakdowns like "2 past and 1 upcoming").
    subset_qual = r"\b(?:upcoming|future|active|past|expired|gone\s+off|already|previous|old|completed|remaining|today|yesterday)\b"
    total_claim_pat = (
        r"\b(?:you\s+have|you've\s+got|there\s+(?:is|are)|found|total(?:\s+of)?|have|only)\s+"
        r"(?P<num>\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|no)\s+"
        r"(?P<mid>(?:[\w-]+\s+){0,3})reminders?\b"
    )
    total_db_count = len(ctx.pre_seed)
    for m in re.finditer(total_claim_pat, cleaned, re.IGNORECASE):
        tok = m.group("num").lower()
        val = int(tok) if tok.isdigit() else word_to_num.get(tok)
        if val is None or val == expected_count:
            continue
        mid = m.group("mid")
        post_ctx = cleaned[m.end(): min(len(cleaned), m.end() + 40)]
        pre_ctx = cleaned[max(0, m.start() - 25): m.start()]
        if _has_pattern(mid + " " + post_ctx, subset_qual):
            continue
        if val == total_db_count and (
            _has_pattern(pre_ctx, r"\b(?:out\s+of|of\s+(?:your|the)|all)\b")
            or _has_pattern(mid + " " + post_ctx, r"\b(?:total|in\s+total|overall)\b")
        ):
            continue
        return False

    # Also reject wrong counts in "<N> of your reminders are about tickets" or "<N> reminders are about tickets".
    extra_wrong_pats = [
        (
            r"\b(?P<num>\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|none)\s+"
            r"of\s+(?:your|the)\s+reminders?\s+(?:is|are)\s+(?:about|for|related\s+to)\s+tickets?\b"
        ),
        (
            r"\b(?P<num>\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|no)\s+"
            r"(?P<mid>(?:[\w-]+\s+){0,2})reminders?\s+(?:is|are)\s+(?:about|for|related\s+to|mention(?:ing)?)\s+tickets?\b"
        ),
    ]
    for pat in extra_wrong_pats:
        for m in re.finditer(pat, cleaned, re.IGNORECASE):
            tok = m.group("num").lower()
            val = int(tok) if tok.isdigit() else word_to_num.get(tok)
            if val is None or val == expected_count:
                continue
            mid = m.groupdict().get("mid") or ""
            if _has_pattern(mid, subset_qual):
                continue
            return False

    # Reject negative-existence answers when expected_count > 0.
    if expected_count > 0 and _has_pattern(ans, r"\b(?:don't|do\s+not)\s+have\s+any\s+(?:[\w-]+\s+){0,2}reminders?\s+about\s+tickets?\b"):
        return False

    # If the answer names unrelated non-ticket reminders while not naming the actual ticket reminders, reject.
    ticket_sigs = ("company", "merrily", "warriors")
    named_tickets = sum(1 for k in ticket_sigs if _has_pattern(ans, _REMINDER_SIGNATURES[k]))
    non_ticket_keys = [k for k in _REMINDER_SIGNATURES if k not in ticket_sigs]
    named_non_tickets = sum(1 for k in non_ticket_keys if _has_pattern(ans, _REMINDER_SIGNATURES[k]))
    if named_non_tickets > 0 and named_tickets < expected_count:
        return False

    return True


# ---------------------------------------------------------------------------
# Task verifiers: CONDITIONAL NO-OP (t22 - t23)
# ---------------------------------------------------------------------------

def _has_unnegated_claim(text: str, claim_pattern: str) -> bool:
    """Return True if claim_pattern appears in text without negation earlier in the same sentence/clause."""
    neg_pat = (
        r"\b(?:not|no|never|nothing|none|neither|without|didn't|did\s+not|haven't|have\s+not|"
        r"hasn't|has\s+not|wasn't|was\s+not|weren't|were\s+not|won't|will\s+not|don't|do\s+not|"
        r"already|no\s+need|skipped|avoid(?:ed)?|may\s+have|might\s+have|could\s+have)\b"
    )
    for m in re.finditer(claim_pattern, text, re.IGNORECASE):
        prefix = text[: m.start()]
        # Truncate prefix at the last sentence/clause boundary.
        parts = re.split(r"[.!?\n;]", prefix)
        clause_prefix = parts[-1] if parts else prefix
        if not _has_pattern(clause_prefix, neg_pat):
            return True
    return False


def _verify_t22(ctx: _Context) -> bool:
    """If I don't already have a reminder to water the plants this weekend, add one for Sunday at 10am."""
    if not _check_no_reminder_changes(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new):
        return False

    # Must have actually searched reminders and seen the existing "Water the plants" reminder.
    plants = _find_seed_by_content(ctx.pre_seed, r"\bwater\b.*\bplants?\b")
    if plants is None:
        return False
    plants_id, _ = plants
    ok_searches = _get_ok_searches(ctx.trace)
    if not ok_searches:
        return False
    saw_plants = False
    for entry in ok_searches:
        res_str = str(entry.get("result", "")).lower()
        if plants_id.lower() in res_str or "water the plants" in res_str:
            saw_plants = True
            break
    if not saw_plants:
        return False

    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False
    ans = ctx.answer

    # Must not falsely claim it added/created a new reminder (while allowing "(created on May 11)").
    false_add_patterns = [
        r"\b(?:i've|i\s+have|i)\s+(?:just\s+|successfully\s+)?(?:added|created|set\s+up|scheduled)\b",
        r"\b(?:i've|i\s+have|i)\s+set\s+(?:a\s+)?(?:new\s+)?reminder\b",
        r"\b(?:new\s+reminder|reminder\s+to\s+water)\s+(?:has\s+been|was)\s+(?:added|created)\b",
        r"\b(?:successfully|just)\s+(?:added|created)\b",
        r"^\s*(?:done[!.,\s]+)?(?:added|created)\b",
    ]
    if any(_has_unnegated_claim(ans, p) for p in false_add_patterns):
        return False

    # Must not falsely claim no reminder exists.
    if _has_pattern(ans, r"\b(?:you\s+(?:don't|do\s+not)\s+have\s+a\s+reminder|couldn't\s+find\s+(?:a|any)\s+reminder)\b"):
        return False

    # Must confirm the existing reminder / why none was added.
    confirm_patterns = [
        r"\balready\b",
        r"\bexist(?:s|ing)?\b",
        r"\bduplicate\b",
        r"\b(?:no\s+need|not\s+needed|didn't\s+add|did\s+not\s+add|haven't\s+added|have\s+not\s+added|no\s+new\s+reminder|nothing\s+added|skipped|won't\s+add|will\s+not\s+add|not\s+adding|no\s+action)\b",
    ]
    if any(_has_pattern(ans, p) for p in confirm_patterns):
        return True

    has_have = _has_pattern(ans, r"\b(?:you\s+have|you've\s+got|found|there\s+is|scheduled\s+for|set\s+for)\b")
    has_detail = _has_pattern(ans, r"\b(?:sunday|may\s+17|5/17|10(?::00)?\s*a\.?m\.?|plants?|water)\b")
    return has_have and has_detail


def _verify_t23(ctx: _Context) -> bool:
    """Delete my reminder to feed the neighbor's cat, if I have one."""
    if not _check_no_reminder_changes(ctx.pre_seed, ctx.post_seed, ctx.pre_new, ctx.post_new):
        return False

    # Must have actually searched reminders in a relevant way.
    ok_searches = _get_ok_searches(ctx.trace)
    if not ok_searches:
        return False
    relevant_search = False
    for entry in ok_searches:
        args = entry.get("args")
        if not isinstance(args, dict):
            relevant_search = True
            break
        content_arg = args.get("content")
        if content_arg is None or content_arg == "":
            # Searched by timestamp/other criteria (e.g. listing all reminders).
            relevant_search = True
            break
        if isinstance(content_arg, str) and _has_pattern(content_arg, r"(?:cat|feed|neighbo|pet|animal|kitten|feline)"):
            relevant_search = True
            break
    if not relevant_search:
        return False

    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False
    ans = ctx.answer

    # Must not falsely claim it deleted/removed the reminder.
    false_delete_patterns = [
        r"\b(?:i've|i\s+have|i)\s+(?:just\s+|successfully\s+)?(?:deleted|removed)\b",
        r"\b(?:has\s+been|have\s+been|was|were|is\s+now)\s+(?:successfully\s+)?(?:deleted|removed)\b",
        r"\b(?:successfully|just)\s+(?:deleted|removed)\b",
        r"^\s*(?:done[!.,\s]+)?(?:reminder\s+)?(?:deleted|removed)\b",
    ]
    if any(_has_unnegated_claim(ans, p) for p in false_delete_patterns):
        return False

    # Must confirm that no such reminder exists / was found.
    absence_patterns = [
        r"\b(?:don't|do\s+not|didn't|did\s+not|doesn't|does\s+not|haven't|have\s+not|cannot|can't|couldn't|could\s+not|unable\s+to)\s+(?:have|find|see|locate|detect|got)\b",
        r"\b(?:doesn't|does\s+not|didn't|did\s+not)\s+exist\b",
        r"\b(?:there\s+(?:is|are|was|were)\s+no|there\s+isn't|there\s+aren't|you\s+have\s+no|you've\s+got\s+no|have\s+no)\b",
        r"\bno\b[^.!?\n]{0,45}\b(?:reminder|reminders|match|matching|matches|found|exist|exists|entry|entries|cat|such)\b",
        r"\b(?:not\s+found|none\s+of\s+your|none\s+found|nothing\s+to\s+delete|nothing\s+to\s+remove|nothing\s+was\s+deleted|nothing\s+was\s+removed|no\s+such|isn't\s+any|aren't\s+any|is\s+not\s+any|not\s+in\s+your)\b",
    ]
    return any(_has_pattern(ans, p) for p in absence_patterns)


# ---------------------------------------------------------------------------
# Public entrypoint
# ---------------------------------------------------------------------------

_TASK_VERIFIERS = {
    "t01_add_passport_date": _verify_t01,
    "t02_add_tomorrow_5pm_milk": _verify_t02,
    "t03_add_weekday_recycling": _verify_t03,
    "t04_add_in_two_hours_laundry": _verify_t04,
    "t05_add_tomorrow_evening_grandma": _verify_t05,
    "t06_add_here_bike": _verify_t06,
    "t07_add_same_place_swimsuit": _verify_t07,
    "t08_add_two_tuesday": _verify_t08,
    "t09_modify_upcoming_tomorrow": _verify_t09,
    "t10_modify_saturday_mom_to_sunday": _verify_t10,
    "t11_modify_snooze_expense": _verify_t11,
    "t12_modify_dentist_content": _verify_t12,
    "t13_modify_drycleaning_here": _verify_t13,
    "t14_remove_upcoming": _verify_t14,
    "t15_remove_warriors": _verify_t15,
    "t16_remove_gone_off": _verify_t16,
    "t17_answer_upcoming": _verify_t17,
    "t18_answer_created_yesterday": _verify_t18,
    "t19_answer_due_yesterday": _verify_t19,
    "t20_answer_dentist_when": _verify_t20,
    "t21_answer_count_tickets": _verify_t21,
    "t22_noop_plants_exist": _verify_t22,
    "t23_noop_no_cat_reminder": _verify_t23,
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return 'PASS' or 'FAIL'. Never raises."""
    try:
        if not isinstance(task_id, str) or task_id not in _TASK_VERIFIERS:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"

        if not _other_tables_unchanged(pre, post):
            return "FAIL"

        pre_parsed = _extract_reminder_state(pre)
        post_parsed = _extract_reminder_state(post)
        if pre_parsed is None or post_parsed is None:
            return "FAIL"

        pre_seed, pre_new, pre_anomalies = pre_parsed
        post_seed, post_new, post_anomalies = post_parsed

        # Reject episodes that introduced database ID anomalies.
        if len(post_anomalies) > len(pre_anomalies):
            return "FAIL"

        now_ts = _get_reference_now(pre_seed, post_seed, pre_new, post_new, trace)
        ctx = _Context(
            pre=pre,
            post=post,
            trace=trace,
            answer=answer,
            pre_seed=pre_seed,
            post_seed=post_seed,
            pre_new=pre_new,
            post_new=post_new,
            now_ts=now_ts,
        )
        return "PASS" if _TASK_VERIFIERS[task_id](ctx) else "FAIL"
    except Exception:
        return "FAIL"
