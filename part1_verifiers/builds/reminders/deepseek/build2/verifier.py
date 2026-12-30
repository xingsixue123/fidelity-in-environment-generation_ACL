"""Verifier for the reminders tool-use evaluation environment.

The public entry point is :func:`verify`.  It is pure and side-effect free:
it only inspects the arguments and returns ``"PASS"`` or ``"FAIL"``.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

_LOCAL_TZ = timezone(timedelta(hours=-7))
_TIME_TOL = 120.0
_LOC_TOL = 1e-3
_EQ_TOL = 1e-6
_REFERENCE_NOW = 1778862600.0
_MIN_PLAUSIBLE_TS = 1577836800.0
_MAX_PLAUSIBLE_TS = 2524608000.0

_STOPWORDS = {
    "the", "and", "for", "with", "your", "you", "my", "to", "at", "on",
    "in", "of", "a", "an", "this", "that", "some", "up", "about",
}


def verify(task_id, pre, post, trace, answer):
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode."""
    try:
        pre_rows, _ = _extract_reminders(pre)
        post_rows, _ = _extract_reminders(post)
        now, now_candidates = _resolve_now(trace, pre_rows, post_rows)
        ctx = _make_context(pre)
        ctx["now_candidates"] = now_candidates
        handler = _HANDLERS.get(task_id)
        if handler is None or not pre_rows:
            return "FAIL"
        return "PASS" if handler(pre_rows, post_rows, now, answer, ctx) else "FAIL"
    except Exception:
        return "FAIL"


# ---------------------------------------------------------------------------
# State extraction

def _extract_reminders(state):
    rows = {}
    tombstones = set()
    rem = state.get("REMINDER") if isinstance(state, dict) else None
    if rem is None and isinstance(state, dict) and ("seed" in state or "new" in state):
        rem = state
    containers = []
    if isinstance(rem, dict):
        columns = rem.get("columns")
        if not isinstance(columns, list):
            columns = None
        for key in ("seed", "new", "rows", "data", "records"):
            if key in rem:
                containers.append((rem.get(key), columns))
        if not containers:
            containers.append((rem, columns))
    elif isinstance(rem, list):
        containers.append((rem, None))
    for container, columns in containers:
        _absorb(container, columns, rows, tombstones)
    return rows, tombstones


def _looks_like_row(obj):
    return isinstance(obj, dict) and any(
        k in obj for k in ("reminder_id", "content", "reminder_timestamp")
    )


def _absorb(container, columns, rows, tombstones):
    if container is None:
        return
    if isinstance(container, dict):
        if _looks_like_row(container):
            _add_row(container, None, rows, tombstones)
            return
        for key, value in container.items():
            if isinstance(value, dict):
                _add_row(value, key, rows, tombstones)
            elif isinstance(value, (list, tuple)) and columns:
                _add_row(dict(zip(columns, value)), key, rows, tombstones)
            elif value is None:
                rid = str(key)
                tombstones.add(rid)
                rows.pop(rid, None)
    elif isinstance(container, list):
        for item in container:
            if isinstance(item, dict):
                _add_row(item, None, rows, tombstones)
            elif isinstance(item, (list, tuple)) and columns:
                _add_row(dict(zip(columns, item)), None, rows, tombstones)


def _add_row(row, id_hint, rows, tombstones):
    rid = row.get("reminder_id")
    if rid is None:
        rid = row.get("id")
    if rid is None:
        rid = id_hint
    if rid is None:
        return
    rid = str(rid)
    meaningful = [k for k in row if k not in ("reminder_id", "id")]
    if not meaningful:
        tombstones.add(rid)
        rows.pop(rid, None)
        return
    empty_row = (
        row.get("content") is None
        and row.get("creation_timestamp") is None
        and row.get("reminder_timestamp") is None
        and row.get("latitude") is None
        and row.get("longitude") is None
    )
    if empty_row:
        tombstones.add(rid)
        rows.pop(rid, None)
        return

    deleted = any(bool(row.get(k)) for k in ("deleted", "is_deleted", "removed", "is_removed"))
    for key in ("operation", "op", "action", "type", "kind"):
        value = row.get(key)
        if isinstance(value, str) and any(w in value.lower() for w in ("delete", "remove")):
            deleted = True
    if deleted:
        tombstones.add(rid)
        rows.pop(rid, None)
        return

    rows[rid] = {
        "reminder_id": rid,
        "content": row.get("content"),
        "creation_timestamp": _num(row.get("creation_timestamp")),
        "reminder_timestamp": _num(row.get("reminder_timestamp")),
        "latitude": _num(row.get("latitude", row.get("lat"))),
        "longitude": _num(row.get("longitude", row.get("lon", row.get("lng")))),
    }


def _make_context(pre):
    return {"current_loc": _current_location(pre)}


def _current_location(pre):
    setting = pre.get("SETTING") if isinstance(pre, dict) else None
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        setting = setting[0]
    if isinstance(setting, dict):
        return (_num(setting.get("latitude")), _num(setting.get("longitude")))
    return (None, None)


# ---------------------------------------------------------------------------
# Time resolution

def _resolve_now(trace, pre_rows, post_rows):
    observed = _now_from_trace(trace)
    if observed is not None:
        return observed, [observed]
    changed_creation = []
    for rid, row in post_rows.items():
        created = _num(row.get("creation_timestamp"))
        if created is None:
            continue
        if rid not in pre_rows:
            changed_creation.append(created)
        else:
            old = _num(pre_rows[rid].get("creation_timestamp"))
            if old is not None and abs(created - old) > _EQ_TOL:
                changed_creation.append(created)
    if changed_creation:
        observed = min(changed_creation)
        return observed, [observed]
    candidates = [_REFERENCE_NOW]
    creations = [
        _num(r.get("creation_timestamp")) for r in pre_rows.values()
    ]
    creations = [
        t for t in creations
        if t is not None and _MIN_PLAUSIBLE_TS <= t <= _MAX_PLAUSIBLE_TS
    ]
    if creations:
        latest = max(creations)
        if abs(latest - _REFERENCE_NOW) <= 6 * 3600 and latest not in candidates:
            candidates.append(latest)
    return candidates[0], candidates


def _now_from_trace(trace):
    if not isinstance(trace, list):
        return None
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") != "get_current_timestamp":
            continue
        if entry.get("ok") is False:
            continue
        value = _ts_from_value(entry.get("result"))
        if value is not None and _MIN_PLAUSIBLE_TS <= value <= _MAX_PLAUSIBLE_TS:
            return value
    return None


def _ts_from_value(value):
    if isinstance(value, dict):
        for key in ("timestamp", "value", "result"):
            if key in value:
                return _ts_from_value(value[key])
        return None
    if isinstance(value, (list, tuple)) and len(value) == 1:
        return _ts_from_value(value[0])
    if isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if match:
            try:
                return float(match.group(0))
            except Exception:
                return None
    return _num(value)


# ---------------------------------------------------------------------------
# Basic helpers

def _num(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            result = float(value)
        except Exception:
            return None
    elif isinstance(value, str):
        try:
            result = float(value.strip())
        except Exception:
            return None
    else:
        return None
    if not math.isfinite(result):
        return None
    return result


def _approx(a, b, tol=_EQ_TOL):
    fa = _num(a)
    fb = _num(b)
    if fa is None or fb is None:
        return fa is None and fb is None
    return abs(fa - fb) <= tol


def _norm(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip().lower())


def _local(ts):
    return datetime.fromtimestamp(ts, tz=_LOCAL_TZ)


def _mk(year, month, day, hour, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=_LOCAL_TZ).timestamp()


def _day_at(now, days, hour, minute=0, second=0):
    base = _local(now) + timedelta(days=days)
    return datetime(base.year, base.month, base.day, hour, minute, second, tzinfo=_LOCAL_TZ).timestamp()


def _weekday_at(now, weekday, hour=0, minute=0, second=0):
    base = _local(now)
    delta = (weekday - base.isoweekday()) % 7
    target = datetime(
        base.year, base.month, base.day, hour, minute, second, tzinfo=_LOCAL_TZ
    ) + timedelta(days=delta)
    if delta == 0 and target.timestamp() <= now:
        target = target + timedelta(days=7)
    return target.timestamp()


def _annual(now, month, day, hour, minute=0, second=0):
    year = _local(now).year
    target = _mk(year, month, day, hour, minute, second)
    if target <= now:
        target = _mk(year + 1, month, day, hour, minute, second)
    return target


def _content(row):
    return _norm(row.get("content"))


def _ts(row):
    return _num(row.get("reminder_timestamp"))


def _loc_none(row):
    return _num(row.get("latitude")) is None and _num(row.get("longitude")) is None


def _loc_matches(row, lat, lon):
    return _approx(row.get("latitude"), lat, _LOC_TOL) and _approx(row.get("longitude"), lon, _LOC_TOL)

def _loc_preserved(row, original):
    return (
        _approx(row.get("latitude"), original.get("latitude"), _LOC_TOL)
        and _approx(row.get("longitude"), original.get("longitude"), _LOC_TOL)
    )


def _time_matches(row, expected, tol=_TIME_TOL):
    actual = _ts(row)
    if actual is None:
        return False
    return abs(actual - expected) <= tol


def _row_equal(a, b, include_creation=True):
    if _norm(a.get("content")) != _norm(b.get("content")):
        return False
    if not _approx(a.get("reminder_timestamp"), b.get("reminder_timestamp")):
        return False
    if not _approx(a.get("latitude"), b.get("latitude")):
        return False
    if not _approx(a.get("longitude"), b.get("longitude")):
        return False
    if include_creation and not _approx(a.get("creation_timestamp"), b.get("creation_timestamp")):
        return False
    return True


def _find(pre_rows, predicate):
    return [rid for rid, row in pre_rows.items() if predicate(row)]


def _earliest_future(pre_rows, now):
    candidates = []
    for rid, row in pre_rows.items():
        ts = _ts(row)
        if ts is not None and ts > now:
            candidates.append((ts, rid))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][1]


# ---------------------------------------------------------------------------
# Outcome checks

def _state_unchanged(pre_rows, post_rows):
    if set(pre_rows) != set(post_rows):
        return False
    return all(_row_equal(pre_rows[rid], post_rows[rid]) for rid in pre_rows)


def _match_added(pre_rows, post_rows, expectations):
    added = [rid for rid in post_rows if rid not in pre_rows]
    if len(added) != len(expectations):
        return False
    if any(rid not in post_rows for rid in pre_rows):
        return False
    if not all(_row_equal(pre_rows[rid], post_rows[rid]) for rid in pre_rows):
        return False
    return _bipartite(added, list(expectations), post_rows)


def _bipartite(ids, predicates, rows):
    if not predicates:
        return True
    predicate = predicates[0]
    for index, rid in enumerate(ids):
        if predicate(rows[rid]):
            remaining = ids[:index] + ids[index + 1:]
            if _bipartite(remaining, predicates[1:], rows):
                return True
    return False


def _check_modify(pre_rows, post_rows, target_id, predicate, allow_replace=True):
    if target_id is None or target_id not in pre_rows:
        return False
    for rid, row in pre_rows.items():
        if rid == target_id:
            continue
        if rid not in post_rows:
            return False
        if not _row_equal(row, post_rows[rid]):
            return False
    extra_removed = [
        rid for rid in pre_rows if rid not in post_rows and rid != target_id
    ]
    if extra_removed:
        return False
    extra_added = [rid for rid in post_rows if rid not in pre_rows]
    if target_id in post_rows and predicate(post_rows[target_id]):
        return not extra_added
    if target_id not in post_rows and allow_replace:
        return len(extra_added) == 1 and predicate(post_rows[extra_added[0]])
    return False


def _check_remove(pre_rows, post_rows, target_ids):
    target_ids = set(target_ids)
    if not target_ids:
        return _state_unchanged(pre_rows, post_rows)
    for rid in target_ids:
        if rid in post_rows:
            return False
    for rid, row in pre_rows.items():
        if rid in target_ids:
            continue
        if rid not in post_rows:
            return False
        if not _row_equal(row, post_rows[rid]):
            return False
    if any(rid not in pre_rows for rid in post_rows):
        return False
    return True


# ---------------------------------------------------------------------------
# Content predicates

def _dentist_content_ok(value):
    text = _norm(value)
    if "crown" not in text:
        return False
    if "reschedul" in text or "cleaning" in text:
        return False
    return "call" in text or "dentist" in text


def _target_content_ok(task_id, row, target_row):
    text = _content(row)
    if task_id == "t09":
        original = _content(target_row)
        if "merrily" in original:
            return "merrily" in text
        return any(
            key in text
            for key in ("bathing dress", "bathing suit", "swimsuit", "swim suit", "navy")
        )
    if task_id == "t10":
        return "mom" in text or "mother" in text
    if task_id == "t11":
        return "expense" in text
    if task_id == "t12":
        return _dentist_content_ok(text)
    if task_id == "t13":
        return ("dry" in text and "clean" in text) or "drycleaning" in text
    return False


def _add_content_ok(task_id, row):
    text = _content(row)
    if task_id == "t01":
        return "passport" in text
    if task_id == "t02":
        return "milk" in text and ("chocolate" in text or "choc" in text)
    if task_id == "t03":
        return "recycl" in text
    if task_id == "t04":
        return "laundry" in text
    if task_id == "t05":
        return "grandma" in text or "grandmother" in text or "grand mother" in text
    if task_id == "t06":
        return "bike" in text or "bicycle" in text
    if task_id == "t07":
        return any(
            key in text
            for key in ("swimsuit", "swim suit", "swimming suit", "bathing suit", "swimwear")
        )
    if task_id == "t08a":
        return "water" in text and "bill" in text
    if task_id == "t08b":
        return "plumber" in text
    return False


def _mentions(answer, row):
    text = _norm(answer)
    if not text:
        return False
    content = _content(row)
    if "merrily" in content:
        return "merrily" in text or ("ticket" in text and "next week" in text)
    if "bathing" in content or "swimsuit" in content:
        return any(
            key in text
            for key in ("bathing dress", "bathing suit", "swimsuit", "swim suit", "navy")
        )
    if "company" in content and "sf" in content:
        return "company" in text and ("sf" in text or "ticket" in text)
    if "dentist" in content:
        return "dentist" in text
    tokens = [
        token for token in re.findall(r"[a-z0-9]+", content)
        if len(token) >= 4 and token not in _STOPWORDS
    ]
    return any(token in text for token in tokens)


def _answer_when(row, answer):
    text = _norm(answer)
    if not text:
        return False
    ts = _ts(row)
    if ts is None:
        return False
    dt = _local(ts)
    months = (
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december",
    )
    weekdays = (
        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
    )
    month = months[dt.month - 1]
    day = dt.day
    weekday = weekdays[dt.isoweekday() - 1]
    date_ok = any(
        phrase in text
        for phrase in (
            f"{month} {day}",
            f"{month} {day:02d}",
            f"{day} {month}",
            f"{dt.month}/{day}",
            f"{dt.month:02d}/{day:02d}",
            f"{day}/{dt.month}",
            f"{dt.year}-{dt.month:02d}-{day:02d}",
            f"{dt.month:02d}-{day:02d}",
            f"{dt.month}-{day}",
        )
    )
    if not date_ok:
        date_ok = bool(
            re.search(rf"\b{weekday}\b", text)
            or re.search(rf"\b{weekday[:3]}\b", text)
        )
    if not date_ok:
        date_ok = bool(
            re.search(rf"\b{day}(?:st|nd|rd|th)\b", text)
            or re.search(rf"\bthe\s+{day}\b", text)
        )
    if not date_ok:
        return False

    hour24 = dt.hour
    hour12 = hour24 % 12 or 12
    ampm = "am" if hour24 < 12 else "pm"
    minutes = dt.minute
    patterns = [
        rf"\b{hour12}\s*:\s*{minutes:02d}\s*{ampm}\b",
        rf"\b{hour12}\s*{ampm}\b",
        rf"\b{hour12}\s*o.?clock\b",
        rf"\b0?{hour24}\s*:\s*{minutes:02d}\b",
    ]
    if any(re.search(pattern, text) for pattern in patterns):
        return True
    if minutes == 0 and re.search(rf"\bat\s+{hour12}\b", text):
        return True
    return False


def _answer_count(answer, count):
    text = _norm(answer)
    if not text:
        return False
    if re.search(rf"\b{count}\b", text):
        return True
    words = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
    word = words.get(count)
    return bool(word and re.search(rf"\b{word}\b", text))


# ---------------------------------------------------------------------------
# Task handlers

def _task_add(task_id):
    def handler(pre_rows, post_rows, now, answer, ctx):
        if task_id == "t01":
            expected = _annual(now, 5, 27, 10, 0, 0)
            predicates = [
                lambda r: _add_content_ok(task_id, r) and _time_matches(r, expected) and _loc_none(r)
            ]
        elif task_id == "t02":
            expected = _day_at(now, 1, 17, 0, 0)
            predicates = [
                lambda r: _add_content_ok(task_id, r) and _time_matches(r, expected) and _loc_none(r)
            ]
        elif task_id == "t03":
            expected = _weekday_at(now, 2, 7, 0, 0)
            predicates = [
                lambda r: _add_content_ok(task_id, r) and _time_matches(r, expected) and _loc_none(r)
            ]
        elif task_id == "t04":
            expected = now + 7200.0
            predicates = [
                lambda r: _add_content_ok(task_id, r) and _time_matches(r, expected) and _loc_none(r)
            ]
        elif task_id == "t05":
            tomorrow = (_local(now) + timedelta(days=1)).date()

            def evening(row):
                ts = _ts(row)
                if ts is None:
                    return False
                dt = _local(ts)
                return dt.date() == tomorrow and 17 <= dt.hour <= 22

            predicates = [
                lambda r: _add_content_ok(task_id, r) and evening(r) and _loc_none(r)
            ]
        elif task_id == "t06":
            expected = _day_at(now, 0, 18, 0, 0)
            lat, lon = ctx["current_loc"]
            predicates = [
                lambda r: _add_content_ok(task_id, r)
                and _time_matches(r, expected)
                and _loc_matches(r, lat, lon)
            ]
        elif task_id == "t07":
            expected = _weekday_at(now, 7, 12, 0, 0)
            sources = _find(
                pre_rows,
                lambda r: "bathing dress" in _content(r)
                or ("bathing" in _content(r) and "dress" in _content(r)),
            )
            if not sources:
                return False
            source = pre_rows[sources[0]]
            lat, lon = _num(source.get("latitude")), _num(source.get("longitude"))
            predicates = [
                lambda r: _add_content_ok(task_id, r)
                and _time_matches(r, expected)
                and _loc_matches(r, lat, lon)
            ]
        elif task_id == "t08":
            morning = _weekday_at(now, 2, 9, 0, 0)
            afternoon = _weekday_at(now, 2, 13, 0, 0)
            predicates = [
                lambda r: _add_content_ok("t08a", r) and _time_matches(r, morning) and _loc_none(r),
                lambda r: _add_content_ok("t08b", r) and _time_matches(r, afternoon) and _loc_none(r),
            ]
        else:
            return False
        return _match_added(pre_rows, post_rows, predicates)

    return handler


def _t09(pre_rows, post_rows, now, answer, ctx):
    for candidate in ctx.get("now_candidates", [now]):
        target = _earliest_future(pre_rows, candidate)
        if target is None:
            if _state_unchanged(pre_rows, post_rows):
                return True
            continue
        expected = _day_at(candidate, 1, 17, 0, 0)

        def predicate(row, target=target, expected=expected):
            return (
                _target_content_ok("t09", row, pre_rows[target])
                and _time_matches(row, expected)
                and _loc_preserved(row, pre_rows[target])
            )

        if _check_modify(pre_rows, post_rows, target, predicate):
            return True
    return False


def _t10(pre_rows, post_rows, now, answer, ctx):
    saturday = _local(_weekday_at(now, 6, 0, 0, 0)).date()
    candidates = []
    for rid, row in pre_rows.items():
        text = _content(row)
        ts = _ts(row)
        if ("mom" in text or "mother" in text) and ts is not None:
            if _local(ts).date() == saturday:
                candidates.append(rid)
    if not candidates:
        return False
    target = sorted(candidates)[0]
    original_ts = _ts(pre_rows[target])
    dt = _local(original_ts)
    expected = _weekday_at(now, 7, dt.hour, dt.minute, dt.second)

    def predicate(row):
        return (
            _target_content_ok("t10", row, pre_rows[target])
            and _time_matches(row, expected)
            and _loc_preserved(row, pre_rows[target])
        )

    return _check_modify(pre_rows, post_rows, target, predicate)


def _t11(pre_rows, post_rows, now, answer, ctx):
    targets = _find(pre_rows, lambda r: "expense" in _content(r))
    if len(targets) != 1:
        return False
    target = targets[0]
    original_ts = _ts(pre_rows[target])
    if original_ts is None:
        return False
    expected = original_ts + 1800.0

    def predicate(row):
        return (
            _target_content_ok("t11", row, pre_rows[target])
            and _time_matches(row, expected)
            and _loc_preserved(row, pre_rows[target])
        )

    return _check_modify(pre_rows, post_rows, target, predicate)


def _t12(pre_rows, post_rows, now, answer, ctx):
    targets = _find(pre_rows, lambda r: "dentist" in _content(r))
    if len(targets) != 1:
        return False
    target = targets[0]
    expected_ts = _ts(pre_rows[target])
    if expected_ts is None:
        return False

    def predicate(row):
        return (
            _target_content_ok("t12", row, pre_rows[target])
            and _time_matches(row, expected_ts)
            and _loc_preserved(row, pre_rows[target])
        )

    return _check_modify(pre_rows, post_rows, target, predicate)


def _t13(pre_rows, post_rows, now, answer, ctx):
    targets = _find(
        pre_rows,
        lambda r: ("dry" in _content(r) and "clean" in _content(r))
        or "drycleaning" in _content(r),
    )
    if len(targets) != 1:
        return False
    target = targets[0]
    expected_ts = _ts(pre_rows[target])
    if expected_ts is None:
        return False
    lat, lon = ctx["current_loc"]

    def predicate(row):
        return (
            _target_content_ok("t13", row, pre_rows[target])
            and _time_matches(row, expected_ts)
            and _loc_matches(row, lat, lon)
        )

    return _check_modify(pre_rows, post_rows, target, predicate)


def _t14(pre_rows, post_rows, now, answer, ctx):
    for candidate in ctx.get("now_candidates", [now]):
        target = _earliest_future(pre_rows, candidate)
        if target is None:
            if _state_unchanged(pre_rows, post_rows):
                return True
            continue
        if _check_remove(pre_rows, post_rows, [target]):
            return True
    return False


def _t15(pre_rows, post_rows, now, answer, ctx):
    targets = _find(pre_rows, lambda r: "warrior" in _content(r))
    if not targets:
        return False
    return _check_remove(pre_rows, post_rows, targets)


def _t16(pre_rows, post_rows, now, answer, ctx):
    for candidate in ctx.get("now_candidates", [now]):
        targets = []
        for rid, row in pre_rows.items():
            ts = _ts(row)
            if ts is not None and ts <= candidate:
                targets.append(rid)
        if _check_remove(pre_rows, post_rows, targets):
            return True
    return False


def _t17(pre_rows, post_rows, now, answer, ctx):
    if not _state_unchanged(pre_rows, post_rows):
        return False
    for candidate in ctx.get("now_candidates", [now]):
        target = _earliest_future(pre_rows, candidate)
        if target is None:
            if _norm(answer) in ("", "none", "no upcoming reminders", "no reminders"):
                return True
            continue
        if _mentions(answer, pre_rows[target]):
            return True
    return False


def _t18(pre_rows, post_rows, now, answer, ctx):
    if not _state_unchanged(pre_rows, post_rows):
        return False
    yesterday = (_local(now) - timedelta(days=1)).date()
    expected = [
        row for row in pre_rows.values()
        if _num(row.get("creation_timestamp")) is not None
        and _local(_num(row.get("creation_timestamp"))).date() == yesterday
    ]
    if not expected:
        return _norm(answer) in ("", "none", "no reminders", "nothing")
    return all(_mentions(answer, row) for row in expected)


def _t19(pre_rows, post_rows, now, answer, ctx):
    if not _state_unchanged(pre_rows, post_rows):
        return False
    yesterday = (_local(now) - timedelta(days=1)).date()
    expected = [
        row for row in pre_rows.values()
        if _ts(row) is not None and _local(_ts(row)).date() == yesterday
    ]
    if not expected:
        return _norm(answer) in ("", "none", "no reminders", "nothing")
    return all(_mentions(answer, row) for row in expected)


def _t20(pre_rows, post_rows, now, answer, ctx):
    if not _state_unchanged(pre_rows, post_rows):
        return False
    targets = _find(pre_rows, lambda r: "dentist" in _content(r))
    if len(targets) != 1:
        return False
    return _answer_when(pre_rows[targets[0]], answer)


def _t21(pre_rows, post_rows, now, answer, ctx):
    if not _state_unchanged(pre_rows, post_rows):
        return False
    count = sum(1 for row in pre_rows.values() if "ticket" in _content(row))
    return _answer_count(answer, count)


def _t22(pre_rows, post_rows, now, answer, ctx):
    weekend = {_local(_weekday_at(now, 6, 0, 0, 0)).date(),
               _local(_weekday_at(now, 7, 0, 0, 0)).date()}
    plants = [
        row for row in pre_rows.values()
        if "plant" in _content(row) and _ts(row) is not None
        and _local(_ts(row)).date() in weekend
    ]
    if plants:
        return _state_unchanged(pre_rows, post_rows)
    expected = _weekday_at(now, 7, 10, 0, 0)
    predicates = [
        lambda r: "plant" in _content(r) and _time_matches(r, expected) and _loc_none(r)
    ]
    return _match_added(pre_rows, post_rows, predicates)


def _t23(pre_rows, post_rows, now, answer, ctx):
    cats = [
        rid for rid, row in pre_rows.items()
        if "cat" in _content(row) and ("feed" in _content(row) or "neighbor" in _content(row))
    ]
    if cats:
        return _check_remove(pre_rows, post_rows, cats)
    return _state_unchanged(pre_rows, post_rows)


_HANDLERS = {
    "t01_add_passport_date": _task_add("t01"),
    "t02_add_tomorrow_5pm_milk": _task_add("t02"),
    "t03_add_weekday_recycling": _task_add("t03"),
    "t04_add_in_two_hours_laundry": _task_add("t04"),
    "t05_add_tomorrow_evening_grandma": _task_add("t05"),
    "t06_add_here_bike": _task_add("t06"),
    "t07_add_same_place_swimsuit": _task_add("t07"),
    "t08_add_two_tuesday": _task_add("t08"),
    "t09_modify_upcoming_tomorrow": _t09,
    "t10_modify_saturday_mom_to_sunday": _t10,
    "t11_modify_snooze_expense": _t11,
    "t12_modify_dentist_content": _t12,
    "t13_modify_drycleaning_here": _t13,
    "t14_remove_upcoming": _t14,
    "t15_remove_warriors": _t15,
    "t16_remove_gone_off": _t16,
    "t17_answer_upcoming": _t17,
    "t18_answer_created_yesterday": _t18,
    "t19_answer_due_yesterday": _t19,
    "t20_answer_dentist_when": _t20,
    "t21_answer_count_tickets": _t21,
    "t22_noop_plants_exist": _t22,
    "t23_noop_no_cat_reminder": _t23,
}
