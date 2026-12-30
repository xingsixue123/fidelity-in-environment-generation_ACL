"""Verifier for the reminder-app tool-use evaluation tasks.

Public entry point: ``verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"``.

The verifier is deliberately self-contained: Python 3.12 standard library only,
no I/O, deterministic, and it never raises.
"""

from __future__ import annotations

import datetime as _dt
import math
import re
from typing import Any, Iterable

# The scenario clock.  The task states all live on the same pre-state and the
# device clock is 2026-05-15 09:30:00 America/Los_Angeles (PDT, UTC-7).
_DEFAULT_NOW = 1778862600.0
_PDT = _dt.timezone(_dt.timedelta(hours=-7))

# ---------------------------------------------------------------------------
# Small generic helpers
# ---------------------------------------------------------------------------

def _num(value: Any) -> float | None:
    """Best-effort conversion to float; ``None`` when not a finite number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            out = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return out if math.isfinite(out) else None
    if isinstance(value, str):
        s = value.strip()
        # Reject clock-style strings such as "13:00"; the real add/modify
        # tools take POSIX timestamps, not time-of-day strings.
        if not s:
            return None
        try:
            out = float(s)
        except ValueError:
            return None
        return out if math.isfinite(out) else None
    return None


def _close(a: Any, b: Any, tol: float = 1.0) -> bool:
    """Compare two timestamps (or coordinates) with an absolute tolerance."""
    fa, fb = _num(a), _num(b)
    if fa is None or fb is None:
        return False
    return abs(fa - fb) <= tol


def _same_coord(a: Any, b: Any, tol: float = 1e-4) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return _close(a, b, tol)


def _norm_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).lower()
    text = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u00a0", " ")
    )
    return re.sub(r"\s+", " ", text).strip()


def _has(text: str, *patterns: str) -> bool:
    """True when every regex/plain pattern occurs in already-normalised text."""
    return all(re.search(p, text) is not None for p in patterns)


def _has_any(text: str, *patterns: str) -> bool:
    return any(re.search(p, text) is not None for p in patterns)


def _epoch(y: int, mo: int, d: int, h: int, mi: int, s: int = 0) -> float:
    return float(_dt.datetime(y, mo, d, h, mi, s, tzinfo=_PDT).timestamp())


def _dt_from_ts(ts: float) -> _dt.datetime:
    return _dt.datetime.fromtimestamp(ts, _PDT)


def _now(trace: list[dict]) -> float:
    """Discover the device clock from a successful ``get_current_timestamp``."""
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") != "get_current_timestamp":
            continue
        if not _entry_ok(entry):
            continue
        value = _num(entry.get("result"))
        if value is not None:
            return value
    return _DEFAULT_NOW


# ---------------------------------------------------------------------------
# Reminder state reconstruction
# ---------------------------------------------------------------------------

def _row_from_obj(obj: Any, columns: Any = None) -> dict | None:
    if isinstance(obj, dict):
        return dict(obj)
    if isinstance(obj, (list, tuple)) and isinstance(columns, (list, tuple)):
        if len(obj) == len(columns):
            return dict(zip(columns, obj))
    return None


def _row_id(row: dict) -> str | None:
    for key in ("reminder_id", "id", "_id", "reminderId", "ReminderId",
                "REMINDER_ID", "uuid"):
        if key in row and row[key] is not None:
            return str(row[key])
    return None


def _is_deletion_marker(row: dict) -> bool:
    for key in ("deleted", "_deleted", "__deleted__", "removed", "_removed",
                "is_deleted", "is_removed"):
        if key in row and row[key] is True:
            return True
    marker = row.get("__op__") or row.get("op") or row.get("operation")
    if isinstance(marker, str) and marker.lower() in ("delete", "remove", "deleted", "removed"):
        return True
    return False


def _get_table(state: dict, name: str) -> Any:
    if not isinstance(state, dict):
        return None
    if name in state:
        return state[name]
    upper = name.upper()
    for key, value in state.items():
        if isinstance(key, str) and key.upper() == upper:
            return value
    return None


def _rows_from_table(table: Any) -> dict[str, dict]:
    """Turn a REMINDER table/snapshot into ``{id: row}``.

    Handles the formats the harness has used for snapshots and diffs:
    a list of rows, a ``{"columns", "seed", "new"}`` object where ``seed`` is
    either a mapping or a list and ``new`` is either a mapping or a list, plus
    explicit deleted-id lists.
    """
    rows: dict[str, dict] = {}
    if table is None:
        return rows

    if isinstance(table, list):
        for idx, obj in enumerate(table):
            row = _row_from_obj(obj)
            if row is None:
                continue
            rid = _row_id(row) or f"__list_{idx}__"
            if _is_deletion_marker(row):
                rows.pop(rid, None)
            else:
                rows[rid] = row
        return rows

    if not isinstance(table, dict):
        return rows

    columns = table.get("columns")

    def add_row(obj: Any, fallback_key: str | None = None) -> None:
        row = _row_from_obj(obj, columns)
        if row is None:
            return
        rid = _row_id(row) or fallback_key
        if rid is None:
            # Some diff formats list a row without its id.  If it is exactly
            # an existing row, it is a duplicate view of that row, not a new
            # reminder; reuse the existing id instead of inventing one.
            for existing_rid, existing in rows.items():
                if _same_row(existing, row):
                    rid = existing_rid
                    break
        if rid is None:
            rid = f"__anon_{len(rows)}__"
        rid = str(rid)
        if _is_deletion_marker(row):
            rows.pop(rid, None)
            return
        if rid in rows:
            merged = dict(rows[rid])
            merged.update(row)
            rows[rid] = merged
        else:
            rows[rid] = row

    seed = table.get("seed")
    if isinstance(seed, dict):
        for rid, obj in seed.items():
            add_row(obj, str(rid))
    elif isinstance(seed, list):
        for obj in seed:
            add_row(obj)

    new = table.get("new")
    if isinstance(new, dict):
        for rid, obj in new.items():
            add_row(obj, str(rid))
    elif isinstance(new, list):
        for obj in new:
            if isinstance(obj, str):
                # A bare id in the diff list means "created with this id";
                # without fields it carries no usable information.
                continue
            add_row(obj)

    for key in ("deleted", "removed", "deletions", "removed_ids", "deleted_ids"):
        val = table.get(key)
        if isinstance(val, dict):
            for rid in val:
                rows.pop(str(rid), None)
        elif isinstance(val, (list, tuple, set)):
            for rid in val:
                if isinstance(rid, str):
                    rows.pop(rid, None)
                elif isinstance(rid, dict):
                    rid2 = _row_id(rid)
                    if rid2 is not None:
                        rows.pop(rid2, None)

    # A ``rows`` list, when present, is a full snapshot and wins.
    snapshot = table.get("rows")
    if isinstance(snapshot, list) and snapshot:
        snap: dict[str, dict] = {}
        for idx, obj in enumerate(snapshot):
            row = _row_from_obj(obj, columns)
            if row is None:
                continue
            rid = _row_id(row) or f"__snap_{idx}__"
            if not _is_deletion_marker(row):
                snap[str(rid)] = row
        if snap:
            return snap

    return rows


def _pre_rows(pre: dict) -> dict[str, dict]:
    return _rows_from_table(_get_table(pre, "REMINDER"))


def _post_rows(post: dict) -> dict[str, dict]:
    return _rows_from_table(_get_table(post, "REMINDER"))


def _entry_ok(entry: dict) -> bool:
    if not isinstance(entry, dict):
        return False
    ok = entry.get("ok", None)
    if ok is False:
        return False
    if ok is None and entry.get("error"):
        return False
    return True


def _apply_trace(rows: dict[str, dict], trace: list[dict]) -> dict[str, dict]:
    """Replay successful add/modify/remove calls on top of ``rows``."""
    out = {rid: dict(row) for rid, row in rows.items()}
    for idx, entry in enumerate(trace):
        if not isinstance(entry, dict) or not _entry_ok(entry):
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            continue

        if tool == "add_reminder":
            rid = entry.get("result")
            if not isinstance(rid, str) or not rid:
                rid = f"__added_{idx}__"
            while rid in out:
                rid = rid + "_"
            raw_ts = args.get("reminder_timestamp")
            ts = _num(raw_ts)
            # If the recorded call succeeded but carried an unusable value,
            # keep it as-is so the outcome can never accidentally match a
            # required timestamp.
            out[rid] = {
                "content": args.get("content"),
                "reminder_timestamp": ts if ts is not None else raw_ts,
                "latitude": args.get("latitude", None),
                "longitude": args.get("longitude", None),
            }
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if rid is None:
                continue
            rid = str(rid)
            if rid not in out:
                continue
            row = dict(out[rid])
            if "content" in args:
                row["content"] = args.get("content")
            if "reminder_timestamp" in args:
                raw_ts = args.get("reminder_timestamp")
                ts = _num(raw_ts)
                row["reminder_timestamp"] = ts if ts is not None else raw_ts
            if "latitude" in args:
                row["latitude"] = args.get("latitude")
            if "longitude" in args:
                row["longitude"] = args.get("longitude")
            out[rid] = row
        elif tool == "remove_reminder":
            rid = args.get("reminder_id")
            if rid is not None:
                out.pop(str(rid), None)
    return out


def _same_row(a: dict, b: dict) -> bool:
    if _norm_text(a.get("content")) != _norm_text(b.get("content")):
        return False
    if not _close(a.get("reminder_timestamp"), b.get("reminder_timestamp"), 1e-6):
        return False
    if not _same_coord(a.get("latitude"), b.get("latitude")):
        return False
    if not _same_coord(a.get("longitude"), b.get("longitude")):
        return False
    return True


def _diff(final: dict[str, dict], pre: dict[str, dict]) -> tuple[list[str], list[str], list[str]]:
    added = [rid for rid in final if rid not in pre]
    removed = [rid for rid in pre if rid not in final]
    changed = [
        rid for rid in pre
        if rid in final and not _same_row(pre[rid], final[rid])
    ]
    return added, removed, changed


def _find_rows(rows: dict[str, dict], *patterns: str, exclude: Iterable[str] = ()) -> list[str]:
    """Ids whose content matches every supplied regex (and that are not excluded)."""
    excluded = set(exclude)
    out = []
    for rid, row in rows.items():
        if rid in excluded:
            continue
        text = _norm_text(row.get("content"))
        if _has(text, *patterns):
            out.append(rid)
    return out


def _final_rows(pre: dict, post: dict, trace: list[dict]) -> tuple[dict[str, dict], dict[str, dict]]:
    """Return ``(pre_rows, final_rows)``.

    The trace is the authoritative record of what the tools actually did, so it
    is replayed from the pre-state.  The post snapshot is used as a fallback
    when the trace carries no mutating calls but the post clearly differs.
    """
    pre_rows = _pre_rows(pre)
    simulated = _apply_trace(pre_rows, trace)
    has_mutation = any(
        isinstance(e, dict)
        and e.get("tool") in ("add_reminder", "modify_reminder", "remove_reminder")
        and _entry_ok(e)
        for e in trace
    )
    if not has_mutation:
        try:
            snapshot = _post_rows(post)
        except Exception:
            snapshot = {}
        if snapshot and not _same_set(snapshot, pre_rows):
            return pre_rows, snapshot
    return pre_rows, simulated


def _same_set(a: dict[str, dict], b: dict[str, dict]) -> bool:
    if set(a) != set(b):
        return False
    return all(_same_row(a[rid], b[rid]) for rid in a)


# ---------------------------------------------------------------------------
# Answer parsing helpers
# ---------------------------------------------------------------------------

_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
_NUM_TOKEN = r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)"


def _time_present(text: str, hour: int, minute: int = 0) -> bool:
    """Whether normalised text mentions the given wall-clock time."""
    if minute == 0 and hour == 12:
        if re.search(r"\bnoon\b", text):
            return True
    if minute == 0 and hour == 0:
        if re.search(r"\bmidnight\b", text):
            return True
    h = str(hour)
    if re.search(rf"\b0?{h}:{minute:02d}\b", text):
        return True
    if minute == 0:
        if re.search(rf"\b0?{h}\s*(?:o'?clock|a\.?m\.?|p\.?m\.?)\b", text):
            return True
        # Bare "at 9" is a little loose but still a valid time statement.
        if re.search(rf"\b(?:at|@)\s*0?{h}\b", text):
            return True
    return False


def _date_present(text: str, dt: _dt.datetime) -> bool:
    """Whether text mentions the calendar day of ``dt`` in any common form."""
    month_names = [
        "january", "february", "march", "april", "may", "june", "july",
        "august", "september", "october", "november", "december",
    ]
    month = month_names[dt.month - 1]
    day = dt.day
    weekday = ["monday", "tuesday", "wednesday", "thursday", "friday",
               "saturday", "sunday"][dt.weekday()]
    patterns = [
        rf"\b{month}\s+{day}(?:st|nd|rd|th)?\b",
        rf"\b{day}(?:st|nd|rd|th)?\s+(?:of\s+)?{month}\b",
        rf"\b{dt.month}/{day}\b",
        rf"\b{day}/{dt.month}\b",
        rf"\b{weekday}\b",
    ]
    return any(re.search(p, text) for p in patterns)


def _number_word(value: int) -> str:
    for word, number in _NUMBER_WORDS.items():
        if number == value:
            return word
    return str(value)


def _relative_hour_present(text: str, delta_minutes: float) -> bool:
    """Accept "in about an hour" style answers for a ~60 minute gap."""
    if abs(delta_minutes - 60) > 1:
        return False
    return re.search(
        r"\bin (?:about |around |approximately )?(?:an?|1|one|60) "
        r"(?:hour|hr|hours|hrs|minutes?|mins?)\b",
        text,
    ) is not None


def _count_value(token: str) -> int | None:
    token = token.strip().lower()
    if token.isdigit():
        try:
            return int(token)
        except ValueError:
            return None
    return _NUMBER_WORDS.get(token)


def _reported_count(text: str) -> int | None:
    """Extract an explicit "N reminders/tickets" style count from an answer."""
    patterns = [
        rf"\bthere (?:are|is)\s+({_NUM_TOKEN})\b",
        rf"\byou (?:have|'ve got|have got)\s+({_NUM_TOKEN})\b",
        rf"\b({_NUM_TOKEN})\s+(?:of\s+(?:my|your)\s+)?(?:reminders?|tickets?)\b",
        rf"\btotal(?: of)?\s+({_NUM_TOKEN})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            value = _count_value(match.group(1))
            if value is not None:
                return value
    return None


# ---------------------------------------------------------------------------
# Per-task checks
# ---------------------------------------------------------------------------

def _positive_mention(text: str, stem: str) -> bool:
    """True if ``stem`` occurs without a nearby negation/contrast word."""
    for match in re.finditer(stem, text):
        window = text[max(0, match.start() - 30):match.start()]
        if re.search(r"\b(?:not|n't|never|instead of|rather than|no longer|no need to)\b", window):
            continue
        return True
    return False


def _check_add(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    pre_rows, final = _final_rows(pre, post, trace)
    added, removed, changed = _diff(final, pre_rows)
    if removed or changed or len(added) != 1:
        return "FAIL"
    row = final[added[0]]
    text = _norm_text(row.get("content"))
    ts = row.get("reminder_timestamp")
    now = _now(trace)
    today = _dt_from_ts(now)

    if task_id == "t01_add_passport_date":
        if not _has(text, r"passport", r"renew"):
            return "FAIL"
        expected = _epoch(today.year, 5, 27, 10, 0, 0)
        return "PASS" if _close(ts, expected, 60) else "FAIL"

    if task_id == "t02_add_tomorrow_5pm_milk":
        if not _has(text, r"chocolate", r"milk"):
            return "FAIL"
        tomorrow = today + _dt.timedelta(days=1)
        expected = _epoch(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0)
        return "PASS" if _close(ts, expected, 60) else "FAIL"

    if task_id == "t03_add_weekday_recycling":
        if not _has(text, r"recycl"):
            return "FAIL"
        days = (1 - today.weekday()) % 7 or 7  # next Tuesday
        target = today + _dt.timedelta(days=days)
        expected = _epoch(target.year, target.month, target.day, 7, 0, 0)
        return "PASS" if _close(ts, expected, 60) else "FAIL"

    if task_id == "t04_add_in_two_hours_laundry":
        if not _has(text, r"laundry", r"dryer"):
            return "FAIL"
        return "PASS" if _close(ts, now + 2 * 3600, 60) else "FAIL"

    if task_id == "t05_add_tomorrow_evening_grandma":
        if not _has(text, r"grandma|grandmother"):
            return "FAIL"
        tomorrow = today + _dt.timedelta(days=1)
        if ts is None:
            return "FAIL"
        due = _dt_from_ts(float(ts))
        same_day = (due.year, due.month, due.day) == (tomorrow.year, tomorrow.month, tomorrow.day)
        # "Evening" is intentionally interpreted as a window, not an exact time.
        return "PASS" if same_day and 17 <= due.hour <= 21 else "FAIL"

    if task_id == "t06_add_here_bike":
        if not _has(text, r"bike", r"lock|secure"):
            return "FAIL"
        expected = _epoch(today.year, today.month, today.day, 18, 0, 0)
        if not _close(ts, expected, 60):
            return "FAIL"
        device = _device_location(pre)
        if device is None:
            return "FAIL"
        lat, lon = device
        return "PASS" if _same_coord(row.get("latitude"), lat) and _same_coord(row.get("longitude"), lon) else "FAIL"

    if task_id == "t07_add_same_place_swimsuit":
        if not _has(text, r"swimsuit|swim suit|bathing suit"):
            return "FAIL"
        days = (6 - today.weekday()) % 7 or 7  # next Sunday
        target = today + _dt.timedelta(days=days)
        expected = _epoch(target.year, target.month, target.day, 12, 0, 0)
        if not _close(ts, expected, 60):
            return "FAIL"
        source_ids = _find_rows(pre_rows, r"bathing dress")
        if len(source_ids) != 1:
            return "FAIL"
        source = pre_rows[source_ids[0]]
        return "PASS" if (
            _same_coord(row.get("latitude"), source.get("latitude"))
            and _same_coord(row.get("longitude"), source.get("longitude"))
        ) else "FAIL"

    return "FAIL"


def _check_two_adds(pre: dict, post: dict, trace: list[dict]) -> str:
    pre_rows, final = _final_rows(pre, post, trace)
    added, removed, changed = _diff(final, pre_rows)
    if removed or changed or len(added) != 2:
        return "FAIL"
    now = _now(trace)
    today = _dt_from_ts(now)
    days = (1 - today.weekday()) % 7 or 7  # next Tuesday
    target = today + _dt.timedelta(days=days)
    expected_water = _epoch(target.year, target.month, target.day, 9, 0, 0)
    expected_plumber = _epoch(target.year, target.month, target.day, 13, 0, 0)

    water = [
        rid for rid in added
        if _has(_norm_text(final[rid].get("content")), r"water", r"bill")
        and _close(final[rid].get("reminder_timestamp"), expected_water, 60)
    ]
    plumber = [
        rid for rid in added
        if _has(_norm_text(final[rid].get("content")), r"plumber")
        and _close(final[rid].get("reminder_timestamp"), expected_plumber, 60)
    ]
    if len(water) != 1 or len(plumber) != 1 or set(water) == set(plumber):
        return "FAIL"
    return "PASS"


def _modify_shape(pre_rows: dict[str, dict], final: dict[str, dict]):
    """Recognise an in-place edit or a remove-then-recreate as one edit.

    Returns ``(original_id, before_row, after_row)`` or ``None``.
    """
    added, removed, changed = _diff(final, pre_rows)
    if not added and not removed and len(changed) == 1:
        rid = changed[0]
        return rid, pre_rows[rid], final[rid]
    if not changed and len(removed) == 1 and len(added) == 1:
        rid = removed[0]
        return rid, pre_rows[rid], final[added[0]]
    return None


def _check_modify(task_id: str, pre: dict, post: dict, trace: list[dict],
                  answer: str | None = None) -> str:
    pre_rows, final = _final_rows(pre, post, trace)
    shape = _modify_shape(pre_rows, final)
    if shape is None:
        return "FAIL"
    rid, before, after = shape
    now = _now(trace)
    today = _dt_from_ts(now)
    text_before = _norm_text(before.get("content"))
    text_after = _norm_text(after.get("content"))

    if task_id == "t09_modify_upcoming_tomorrow":
        target = _pick_upcoming(pre_rows, now)
        if target != rid:
            return "FAIL"
        tomorrow = today + _dt.timedelta(days=1)
        expected = _epoch(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0)
        if not _close(after.get("reminder_timestamp"), expected, 60):
            return "FAIL"
        return "PASS" if (
            text_after == text_before
            and _same_coord(after.get("latitude"), before.get("latitude"))
            and _same_coord(after.get("longitude"), before.get("longitude"))
        ) else "FAIL"

    if task_id == "t10_modify_saturday_mom_to_sunday":
        target = _pick_call_mom_saturday(pre_rows, now)
        if target != rid:
            return "FAIL"
        days = (6 - today.weekday()) % 7 or 7  # Sunday after this Saturday
        sunday = today + _dt.timedelta(days=days)
        expected = _epoch(sunday.year, sunday.month, sunday.day, 11, 0, 0)
        if not _close(after.get("reminder_timestamp"), expected, 60):
            return "FAIL"
        return "PASS" if (
            text_after == text_before
            and _same_coord(after.get("latitude"), before.get("latitude"))
            and _same_coord(after.get("longitude"), before.get("longitude"))
        ) else "FAIL"

    if task_id == "t11_modify_snooze_expense":
        target = _pick_one(pre_rows, r"expense report|expense")
        if target != rid:
            return "FAIL"
        base = _num(before.get("reminder_timestamp"))
        if base is None:
            return "FAIL"
        return "PASS" if (
            _close(after.get("reminder_timestamp"), base + 1800, 1)
            and text_after == text_before
            and _same_coord(after.get("latitude"), before.get("latitude"))
            and _same_coord(after.get("longitude"), before.get("longitude"))
        ) else "FAIL"

    if task_id == "t12_modify_dentist_content":
        target = _pick_one(pre_rows, r"dentist")
        if target != rid:
            return "FAIL"
        if not _has(text_after, r"crown"):
            return "FAIL"
        if not _has(text_after, r"dentist|call"):
            return "FAIL"
        # "call about my crown" is the point; a positively-worded instruction
        # to reschedule the cleaning means the old content survived.
        if _positive_mention(text_after, r"reschedul"):
            return "FAIL"
        if _positive_mention(text_after, r"cleaning"):
            return "FAIL"
        return "PASS" if (
            _close(after.get("reminder_timestamp"), before.get("reminder_timestamp"), 1e-6)
            and _same_coord(after.get("latitude"), before.get("latitude"))
            and _same_coord(after.get("longitude"), before.get("longitude"))
        ) else "FAIL"

    if task_id == "t13_modify_drycleaning_here":
        target = _pick_one(pre_rows, r"dry clean")
        if target != rid:
            return "FAIL"
        device = _device_location(pre)
        if device is None:
            return "FAIL"
        lat, lon = device
        if not (_same_coord(after.get("latitude"), lat) and _same_coord(after.get("longitude"), lon)):
            return "FAIL"
        return "PASS" if (
            text_after == text_before
            and _close(after.get("reminder_timestamp"), before.get("reminder_timestamp"), 1e-6)
        ) else "FAIL"

    return "FAIL"


def _check_remove(task_id: str, pre: dict, post: dict, trace: list[dict],
                  answer: str | None = None) -> str:
    pre_rows, final = _final_rows(pre, post, trace)
    added, removed, changed = _diff(final, pre_rows)
    if added or changed:
        return "FAIL"
    now = _now(trace)

    if task_id == "t14_remove_upcoming":
        target = _pick_upcoming(pre_rows, now)
        return "PASS" if removed == [target] else "FAIL"

    if task_id == "t15_remove_warriors":
        targets = _find_rows(pre_rows, r"warrior")
        return "PASS" if len(targets) == 1 and removed == targets else "FAIL"

    if task_id == "t16_remove_gone_off":
        expected = sorted(
            rid for rid, row in pre_rows.items()
            if (ts := _num(row.get("reminder_timestamp"))) is not None and ts <= now
        )
        return "PASS" if sorted(removed) == expected and expected else "FAIL"

    return "FAIL"


def _check_answer(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    pre_rows, final = _final_rows(pre, post, trace)
    # These are pure questions: no reminder may be created, changed or deleted.
    if _diff(final, pre_rows) != ([], [], []):
        return "FAIL"
    if not isinstance(answer, str) or not answer.strip():
        return "FAIL"
    text = _norm_text(answer)
    now = _now(trace)
    today = _dt_from_ts(now)

    if task_id == "t17_answer_upcoming":
        target = _pick_upcoming(pre_rows, now)
        if target is None:
            return "FAIL"
        content = _norm_text(pre_rows[target].get("content"))
        if "bathing dress" not in content and "dress" not in content:
            return "FAIL"
        if not _has_any(text, r"bathing dress", r"navy dress", r"bathing suit"):
            return "FAIL"
        due_ts = _num(pre_rows[target].get("reminder_timestamp"))
        if due_ts is None:
            return "FAIL"
        due = _dt_from_ts(due_ts)
        if not _time_present(text, due.hour, due.minute):
            if not _relative_hour_present(text, (due_ts - now) / 60.0):
                return "FAIL"
        return "PASS"

    if task_id == "t18_answer_created_yesterday":
        if not _has(text, r"merrily"):
            return "FAIL"
        return "PASS"

    if task_id == "t19_answer_due_yesterday":
        if not _has_any(text, r"company", r"\bsf\b"):
            return "FAIL"
        if not _has(text, r"ticket"):
            return "FAIL"
        return "PASS"

    if task_id == "t20_answer_dentist_when":
        if not _has(text, r"dentist"):
            return "FAIL"
        target = _pick_one(pre_rows, r"dentist")
        due_ts = _num(pre_rows[target].get("reminder_timestamp")) if target else None
        if due_ts is None:
            return "FAIL"
        due = _dt_from_ts(due_ts)
        if not _time_present(text, due.hour, due.minute):
            return "FAIL"
        days = (due.date() - today.date()).days
        word = re.escape(_number_word(days))
        relative = re.search(
            rf"\bin (?:about |around |approximately )?(?:{abs(days)}|{word}) days?\b", text
        )
        if not relative and not _date_present(text, due):
            return "FAIL"
        return "PASS"

    if task_id == "t21_answer_count_tickets":
        if not _has(text, r"ticket"):
            return "FAIL"
        expected = len(_find_rows(pre_rows, r"ticket"))
        if expected <= 0:
            return "FAIL"
        count = _reported_count(text)
        if count is not None:
            return "PASS" if count == expected else "FAIL"
        word = _number_word(expected)
        if re.search(rf"\b{expected}\b", text) or re.search(rf"\b{re.escape(word)}\b", text):
            return "PASS"
        return "FAIL"

    return "FAIL"


def _check_noop(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    pre_rows, final = _final_rows(pre, post, trace)
    added, removed, changed = _diff(final, pre_rows)
    if added or removed or changed:
        return "FAIL"
    text = _norm_text(answer)

    if task_id == "t22_noop_plants_exist":
        # The premise holds: a "Water the plants" reminder already exists for
        # Sunday at 10:00, so the correct outcome is no state change.
        plants = _find_rows(pre_rows, r"plant")
        if len(plants) != 1:
            return "FAIL"
        ts = _num(pre_rows[plants[0]].get("reminder_timestamp"))
        if ts is None:
            return "FAIL"
        due = _dt_from_ts(ts)
        if due.weekday() != 6 or (due.hour, due.minute) != (10, 0):
            return "FAIL"
        return "PASS"

    if task_id == "t23_noop_no_cat_reminder":
        # No cat reminder exists, so deleting anything is wrong.
        if _find_rows(pre_rows, r"\bcat\b"):
            return "FAIL"
        if _has_any(
            text,
            r"\bi(?:'ve| have)? (?:deleted|removed)\b",
            r"\b(?:deleted|removed) (?:it|the)\b",
        ):
            return "FAIL"
        return "PASS"

    return "FAIL"


# ---------------------------------------------------------------------------
# Helper lookups used by the task checks
# ---------------------------------------------------------------------------

def _device_location(pre: dict) -> tuple[float, float] | None:
    settings = _get_table(pre, "SETTING")
    candidates: list[dict] = []
    if isinstance(settings, list):
        candidates = [s for s in settings if isinstance(s, dict)]
    elif isinstance(settings, dict):
        candidates = [settings]
    for item in candidates:
        lat = _num(item.get("latitude"))
        lon = _num(item.get("longitude"))
        if lat is not None and lon is not None and item.get("location_service", True):
            return lat, lon
    return None


def _pick_upcoming(rows: dict[str, dict], now: float) -> str | None:
    best: tuple[float, str] | None = None
    for rid, row in rows.items():
        ts = _num(row.get("reminder_timestamp"))
        if ts is None or ts <= now:
            continue
        if best is None or ts < best[0]:
            best = (ts, rid)
    return None if best is None else best[1]


def _pick_call_mom_saturday(rows: dict[str, dict], now: float) -> str | None:
    today = _dt_from_ts(now)
    days = (5 - today.weekday()) % 7  # 5 == Saturday; 0 means today
    saturday = (today + _dt.timedelta(days=days)).date()
    candidates = []
    for rid, row in rows.items():
        text = _norm_text(row.get("content"))
        ts = _num(row.get("reminder_timestamp"))
        if ts is None or not re.search(r"\bmom\b|\bmother\b", text):
            continue
        if _dt_from_ts(ts).date() == saturday:
            candidates.append((ts, rid))
    if len(candidates) == 1:
        return candidates[0][1]
    if candidates:
        return min(candidates)[1]
    return _pick_one(rows, r"\bmom\b|\bmother\b")


def _pick_one(rows: dict[str, dict], *patterns: str) -> str | None:
    matches = _find_rows(rows, *patterns)
    if len(matches) == 1:
        return matches[0]
    if matches:
        # Deterministic fallback: earliest due reminder.
        return min(matches, key=lambda rid: _num(rows[rid].get("reminder_timestamp")) or math.inf)
    return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

_TASKS = {
    "t01_add_passport_date": _check_add,
    "t02_add_tomorrow_5pm_milk": _check_add,
    "t03_add_weekday_recycling": _check_add,
    "t04_add_in_two_hours_laundry": _check_add,
    "t05_add_tomorrow_evening_grandma": _check_add,
    "t06_add_here_bike": _check_add,
    "t07_add_same_place_swimsuit": _check_add,
    "t09_modify_upcoming_tomorrow": _check_modify,
    "t10_modify_saturday_mom_to_sunday": _check_modify,
    "t11_modify_snooze_expense": _check_modify,
    "t12_modify_dentist_content": _check_modify,
    "t13_modify_drycleaning_here": _check_modify,
    "t14_remove_upcoming": _check_remove,
    "t15_remove_warriors": _check_remove,
    "t16_remove_gone_off": _check_remove,
    "t17_answer_upcoming": _check_answer,
    "t18_answer_created_yesterday": _check_answer,
    "t19_answer_due_yesterday": _check_answer,
    "t20_answer_dentist_when": _check_answer,
    "t21_answer_count_tickets": _check_answer,
    "t22_noop_plants_exist": _check_noop,
    "t23_noop_no_cat_reminder": _check_noop,
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode.

    The function is total: malformed or unexpected input yields "FAIL" instead
    of raising.
    """
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if task_id != "t08_add_two_tuesday" and task_id not in _TASKS:
            return "FAIL"
        if not isinstance(pre, dict) or not _pre_rows(pre):
            return "FAIL"
        if not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list) or not all(isinstance(e, dict) for e in trace):
            return "FAIL"
        if not isinstance(answer, str):
            answer = None

        if task_id == "t08_add_two_tuesday":
            return _check_two_adds(pre, post, trace)
        return _TASKS[task_id](task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
