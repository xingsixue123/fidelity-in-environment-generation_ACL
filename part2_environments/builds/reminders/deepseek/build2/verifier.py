"""Outcome verifier for the reminder-phone evaluation environment.

``verify(task_id, pre, post, trace, answer)`` returns ``"PASS"`` or ``"FAIL"``
and never raises.  The checks are deliberately outcome-oriented: any reasonable
sequence of tool calls that leaves the reminder database in the right state (and
gives the right answer for question tasks) passes.
"""

from __future__ import annotations

import datetime as _dt
import math
import re
import zoneinfo

TZ_NAME = "America/Los_Angeles"
TZ = zoneinfo.ZoneInfo(TZ_NAME)

# Scenario clock for the supplied pre-state.  Keep in sync with env.py.
DEFAULT_NOW = 1778862600.0  # 2026-05-15T09:30:00-07:00

_RECORD_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)

_TS_TOLERANCE = 60.0      # one minute of slack on explicitly stated times
_LOC_TOLERANCE = 1e-4     # ~11 metres of slack on coordinates


# ---------------------------------------------------------------------------
# state helpers
# ---------------------------------------------------------------------------

def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite(value):
    return _is_number(value) and math.isfinite(float(value))


def _norm(value):
    return " ".join(str(value).strip().lower().split())


def _row_from_mapping(mapping):
    return {field: mapping.get(field) for field in _RECORD_FIELDS}


def _rows(state):
    """Extract the logical reminder table from a state, tolerating layouts."""
    reminders = state.get("REMINDER") if isinstance(state, dict) else None
    rows = {}
    if isinstance(reminders, dict):
        seed = reminders.get("seed")
        if isinstance(seed, dict):
            for rid, value in seed.items():
                if isinstance(value, dict):
                    rows[str(rid)] = _row_from_mapping(value)
        elif isinstance(seed, list):
            for value in seed:
                if not isinstance(value, dict):
                    continue
                rid = value.get("reminder_id") or value.get("id")
                if rid is not None:
                    rows[str(rid)] = _row_from_mapping(value)
        new = reminders.get("new")
        if isinstance(new, dict):
            for rid, value in new.items():
                if isinstance(value, dict):
                    rows[str(rid)] = _row_from_mapping(value)
        elif isinstance(new, list):
            for value in new:
                if not isinstance(value, dict):
                    continue
                rid = (
                    value.get("reminder_id")
                    or value.get("id")
                    or value.get("reminderId")
                )
                if rid is not None:
                    rows[str(rid)] = _row_from_mapping(value)
    elif isinstance(reminders, list):
        for value in reminders:
            if not isinstance(value, dict):
                continue
            rid = value.get("reminder_id") or value.get("id")
            if rid is not None:
                rows[str(rid)] = _row_from_mapping(value)
    return rows


def _infer_now(state):
    if not isinstance(state, dict):
        return None
    for key in (
        "NOW", "now", "current_timestamp", "CURRENT_TIMESTAMP",
        "now_timestamp", "timestamp", "clock",
    ):
        value = state.get(key)
        if _finite(value):
            return float(value)
    sandbox = state.get("SANDBOX")
    if isinstance(sandbox, dict):
        for key in ("now", "current_timestamp", "timestamp", "clock"):
            value = sandbox.get(key)
            if _finite(value):
                return float(value)
    setting = state.get("SETTING")
    if isinstance(setting, list):
        for row in setting:
            if not isinstance(row, dict):
                continue
            for key in ("now", "current_timestamp", "timestamp", "clock"):
                value = row.get(key)
                if _finite(value):
                    return float(value)
    return None


def _get_now(pre, post):
    for state in (pre, post):
        value = _infer_now(state)
        if value is not None:
            return value
    return DEFAULT_NOW


# ---------------------------------------------------------------------------
# comparisons
# ---------------------------------------------------------------------------

def _same_content(a, b):
    return _norm(a) == _norm(b)


def _same_ts(a, b, tolerance=1e-6):
    if not _finite(a) or not _finite(b):
        return False
    return abs(float(a) - float(b)) <= tolerance


def _ts_near(a, expected, tolerance=_TS_TOLERANCE):
    if not _finite(a) or not _finite(expected):
        return False
    return abs(float(a) - float(expected)) <= tolerance


def _same_loc(a, b, tolerance=1e-9):
    alat, alon = a.get("latitude"), a.get("longitude")
    blat, blon = b.get("latitude"), b.get("longitude")
    if alat is None or alon is None:
        return alat is None and alon is None and blat is None and blon is None
    if blat is None or blon is None:
        return False
    return (
        abs(float(alat) - float(blat)) <= tolerance
        and abs(float(alon) - float(blon)) <= tolerance
    )


def _loc_matches(row, latitude, longitude, tolerance=_LOC_TOLERANCE):
    if not _finite(row.get("latitude")) or not _finite(row.get("longitude")):
        return False
    return (
        abs(float(row["latitude"]) - float(latitude)) <= tolerance
        and abs(float(row["longitude"]) - float(longitude)) <= tolerance
    )


def _loc_is_none(row):
    return row.get("latitude") is None and row.get("longitude") is None


def _same_reminder(a, b):
    """Identity of an untouched reminder (creation time is ignored)."""
    return (
        _same_content(a.get("content"), b.get("content"))
        and _same_ts(a.get("reminder_timestamp"), b.get("reminder_timestamp"))
        and _same_loc(a, b)
    )


def _location_of(state, key="SETTING"):
    setting = state.get(key) if isinstance(state, dict) else None
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        return setting[0]
    if isinstance(setting, dict):
        return setting
    return {}


def _ts(year, month, day, hour, minute, second=0):
    moment = _dt.datetime(
        year, month, day, hour, minute, second, tzinfo=TZ
    )
    return float(moment.timestamp())


def _local_date(timestamp):
    if not _finite(timestamp):
        return None
    try:
        moment = _dt.datetime.fromtimestamp(float(timestamp), TZ)
    except (OverflowError, OSError, ValueError):
        return None
    return (moment.year, moment.month, moment.day)


# ---------------------------------------------------------------------------
# content predicates
# ---------------------------------------------------------------------------

def _has(content, *needles):
    text = _norm(content)
    return any(needle in text for needle in needles)


def _has_all(content, *needles):
    text = _norm(content)
    return all(needle in text for needle in needles)


def _is_grandma(content):
    return _has(content, "grandma", "grandmother", "grand ma")


def _is_swimsuit(content):
    return _has(content, "swimsuit", "swim suit", "bathing suit", "bathing dress")


def _is_dentist(content):
    return _has(content, "dentist", "dental")


def _is_dry_cleaning(content):
    text = _norm(content)
    return "dry clean" in text or "dryclean" in text or (
        "dry" in text and "clean" in text
    )


def _is_call_mom(content):
    return _has_all(content, "call", "mom") or _has_all(content, "call", "mother")


# ---------------------------------------------------------------------------
# structural outcome checks
# ---------------------------------------------------------------------------

def _check_adds(pre_rows, post_rows, predicates, now):
    """Exactly the expected new reminders were added, nothing else changed."""
    p, q = pre_rows, post_rows
    p_ids, q_ids = set(p), set(q)
    if p_ids - q_ids:                       # existing reminders were removed
        return False
    for rid in p_ids & q_ids:
        if not _same_reminder(p[rid], q[rid]):
            return False
    new_ids = list(q_ids - p_ids)
    if len(new_ids) != len(predicates):
        return False
    unmatched = list(new_ids)
    for predicate in predicates:
        chosen = None
        for rid in unmatched:
            if predicate(q[rid], now):
                chosen = rid
                break
        if chosen is None:
            return False
        unmatched.remove(chosen)
    return not unmatched


def _check_transform(pre_rows, post_rows, target_id, final_predicate,
                     identity_predicate=None, now=None):
    """A target reminder was modified (or replaced by an equivalent row)."""
    if target_id not in pre_rows:
        return False
    p, q = pre_rows, post_rows
    p_ids, q_ids = set(p), set(q)
    target = p[target_id]

    if target_id in q:
        if q_ids != p_ids:
            return False
        if not final_predicate(q[target_id], target, now):
            return False
        for rid in p_ids:
            if rid == target_id:
                continue
            if rid not in q or not _same_reminder(p[rid], q[rid]):
                return False
        return True

    removed = p_ids - q_ids
    added = q_ids - p_ids
    if removed != {target_id} or len(added) != 1:
        return False
    new_id = next(iter(added))
    if not final_predicate(q[new_id], target, now):
        return False
    for rid in p_ids:
        if rid == target_id:
            continue
        if rid not in q or not _same_reminder(p[rid], q[rid]):
            return False
    if identity_predicate is not None:
        matches = [rid for rid, row in q.items() if identity_predicate(row)]
        if len(matches) != 1 or matches[0] != new_id:
            return False
    return True


def _check_remove(pre_rows, post_rows, target_ids):
    p, q = pre_rows, post_rows
    p_ids, q_ids = set(p), set(q)
    if q_ids != p_ids - set(target_ids):
        return False
    for rid in q_ids:
        if not _same_reminder(p[rid], q[rid]):
            return False
    return True


def _check_no_change(pre_rows, post_rows):
    p, q = pre_rows, post_rows
    if set(p) != set(q):
        return False
    for rid in p:
        if not _same_reminder(p[rid], q[rid]):
            return False
    return True


# ---------------------------------------------------------------------------
# selection helpers
# ---------------------------------------------------------------------------

def _upcoming_id(rows, now):
    candidates = []
    for rid, row in rows.items():
        timestamp = row.get("reminder_timestamp")
        if _finite(timestamp) and float(timestamp) > now:
            candidates.append((float(timestamp), rid))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][1]


def _past_ids(rows, now, tolerance=0.0):
    result = set()
    for rid, row in rows.items():
        timestamp = row.get("reminder_timestamp")
        if _finite(timestamp) and float(timestamp) < now - tolerance:
            result.add(rid)
    return result


def _find_content_id(rows, predicate):
    matches = [rid for rid, row in rows.items() if predicate(row.get("content") or "")]
    if len(matches) != 1:
        return None
    return matches[0]


def _find_call_mom_saturday(rows, now):
    # The "this Saturday" Call mom reminder is the one due on the Saturday of
    # the current week (2026-05-16 for the supplied state).
    target_ts = _ts(2026, 5, 16, 11, 0)
    matches = []
    for rid, row in rows.items():
        if not _is_call_mom(row.get("content") or ""):
            continue
        if _ts_near(row.get("reminder_timestamp"), target_ts):
            matches.append(rid)
    if matches:
        return matches[0]
    date_matches = [
        rid
        for rid, row in rows.items()
        if _is_call_mom(row.get("content") or "")
        and _local_date(row.get("reminder_timestamp")) == (2026, 5, 16)
    ]
    return date_matches[0] if len(date_matches) == 1 else None


# ---------------------------------------------------------------------------
# answer helpers
# ---------------------------------------------------------------------------

def _answer_text(answer):
    if answer is None:
        return ""
    if not isinstance(answer, str):
        try:
            answer = str(answer)
        except Exception:
            return ""
    text = answer.lower()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    return " ".join(text.split())


def _answer_upcoming(text):
    # The nearest future reminder is "Buy a nice rich navy bathing dress".
    if "bathing dress" in text:
        return True
    if "swimsuit" in text or "swim suit" in text:
        return True
    if ("bathing" in text or "navy" in text) and (
        "dress" in text or "suit" in text
    ):
        return True
    return (
        "dress" in text
        and ("buy" in text or "purchase" in text or "pick up" in text)
        and "warrior" not in text
        and "merrily" not in text
        and "company" not in text
    )


def _answer_created_yesterday(text):
    if "merrily" in text:
        return True
    return (
        "ticket" in text
        and "next week" in text
        and "warrior" not in text
        and "company" not in text
    )


def _answer_due_yesterday(text):
    if "company" in text and ("ticket" in text or "sf" in text):
        return True
    return "look for" in text and "ticket" in text and "sf" in text


def _answer_dentist_when(text):
    cleaned = text.replace(",", " ")
    wrong = re.search(
        r"(may\s*0?(?:11|17|25)|0?5\s*/\s*0?(?:11|17|25)"
        r"|2026\s*-\s*05\s*-\s*(?:11|17|25))",
        cleaned,
    )
    if wrong:
        return False
    other_month = re.search(
        r"\b(january|february|march|april|june|july|august|september"
        r"|october|november|december)\b",
        cleaned,
    )
    if other_month:
        return False
    for match in re.finditer(
        r"\b(0?[1-9]|1[0-2])\s*[/-]\s*(0?[1-9]|[12]\d|3[01])\b",
        cleaned,
    ):
        if (int(match.group(1)), int(match.group(2))) != (5, 18):
            return False
    for match in re.finditer(
        r"\b(\d{4})\s*-\s*(\d{1,2})\s*-\s*(\d{1,2})\b",
        cleaned,
    ):
        if tuple(int(part) for part in match.groups()) != (2026, 5, 18):
            return False
    bad_time = bool(
        re.search(r"\b0?9\s*:\s*00\s*(?:pm|p\.m\.?)", cleaned)
        or re.search(r"\b0?9\s*(?:pm|p\.m\.?)", cleaned)
        or (("evening" in cleaned or "night" in cleaned) and "9" in cleaned)
    )
    if bad_time:
        return False
    date_ok = bool(
        re.search(
            r"(may\s*0?18(?:th)?|0?5\s*/\s*0?18"
            r"|2026\s*-\s*05\s*-\s*18|18\s+(?:of\s+)?may"
            r"|\b18th\b|\b18\b)",
            cleaned,
        )
    )
    if not date_ok and "monday" in cleaned:
        date_ok = True
    time_ok = bool(
        re.search(r"\b0?9\s*:\s*00(?:\s*(?:am|a\.m\.))?\b", cleaned)
        or re.search(r"\b0?9\s*(?:am|a\.m\.)\b", cleaned)
        or re.search(r"\b0?9\s*o'?clock\b", cleaned)
        or re.search(r"\b0?9\s*in\s+the\s+morning\b", cleaned)
        or re.search(r"\bat\s+0?9\b", cleaned)
    )
    return date_ok and time_ok


def _answer_ticket_count(text):
    if re.search(r"\bthree\b", text):
        return True
    # Accept an explicit count of 3; reject only if no 3 is stated at all.
    if re.search(r"(?<![\d:])3(?![\d:])", text):
        return True
    return False


# ---------------------------------------------------------------------------
# task predicates
# ---------------------------------------------------------------------------

def _make_add_predicates(pre, post, now):
    setting = _location_of(pre if isinstance(pre, dict) else {})
    current_lat = setting.get("latitude")
    current_lon = setting.get("longitude")
    beach_lat, beach_lon = 37.3237926356735, -122.03961770355414
    if isinstance(pre, dict):
        for row in _rows(pre).values():
            if "bathing dress" in _norm(row.get("content")):
                if _finite(row.get("latitude")) and _finite(row.get("longitude")):
                    beach_lat = float(row["latitude"])
                    beach_lon = float(row["longitude"])
                break

    def passport(row, now_):
        return (
            _has(row.get("content"), "passport")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 27, 10, 0))
            and _loc_is_none(row)
        )

    def milk(row, now_):
        content = row.get("content")
        return (
            _has(content, "milk")
            and _has(content, "chocolate", "choc")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 16, 17, 0))
            and _loc_is_none(row)
        )

    def recycling(row, now_):
        return (
            _has(row.get("content"), "recycl")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 19, 7, 0))
            and _loc_is_none(row)
        )

    def laundry(row, now_):
        return (
            _has(row.get("content"), "laundry")
            and _ts_near(row.get("reminder_timestamp"), now_ + 2 * 3600.0)
            and _loc_is_none(row)
        )

    def grandma(row, now_):
        timestamp = row.get("reminder_timestamp")
        date_ok = _local_date(timestamp) == (2026, 5, 16)
        hour = None
        if _finite(timestamp):
            try:
                hour = _dt.datetime.fromtimestamp(float(timestamp), TZ).hour
            except (OverflowError, OSError, ValueError):
                hour = None
        return (
            _is_grandma(row.get("content") or "")
            and date_ok
            and hour is not None
            and 17 <= hour <= 23
            and _loc_is_none(row)
        )

    def bike(row, now_):
        return (
            _has(row.get("content"), "bike")
            and _has(row.get("content"), "lock", "locked", "secure", "chain")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 15, 18, 0))
            and _finite(current_lat)
            and _finite(current_lon)
            and _loc_matches(row, current_lat, current_lon)
        )

    def swimsuit(row, now_):
        return (
            _is_swimsuit(row.get("content") or "")
            and _has(row.get("content"), "return", "take back", "bring back")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 17, 12, 0))
            and _loc_matches(row, beach_lat, beach_lon)
        )

    def water_bill(row, now_):
        return (
            _has_all(row.get("content"), "water", "bill")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 19, 9, 0))
            and _loc_is_none(row)
        )

    def plumber(row, now_):
        return (
            _has(row.get("content"), "plumber")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 19, 13, 0))
            and _loc_is_none(row)
        )

    return {
        "t01_add_passport_date": [passport],
        "t02_add_tomorrow_5pm_milk": [milk],
        "t03_add_weekday_recycling": [recycling],
        "t04_add_in_two_hours_laundry": [laundry],
        "t05_add_tomorrow_evening_grandma": [grandma],
        "t06_add_here_bike": [bike],
        "t07_add_same_place_swimsuit": [swimsuit],
        "t08_add_two_tuesday": [water_bill, plumber],
    }


# ---------------------------------------------------------------------------
# verification
# ---------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    pre_rows = _rows(pre)
    post_rows = _rows(post)
    now = _get_now(pre, post)
    text = _answer_text(answer)

    if task_id in {
        "t01_add_passport_date",
        "t02_add_tomorrow_5pm_milk",
        "t03_add_weekday_recycling",
        "t04_add_in_two_hours_laundry",
        "t05_add_tomorrow_evening_grandma",
        "t06_add_here_bike",
        "t07_add_same_place_swimsuit",
        "t08_add_two_tuesday",
    }:
        predicates = _make_add_predicates(pre, post, now)
        return _check_adds(pre_rows, post_rows, predicates[task_id], now)

    if task_id == "t09_modify_upcoming_tomorrow":
        target_id = _upcoming_id(pre_rows, now)
        if target_id is None:
            return False
        target = pre_rows[target_id]
        expected_ts = _ts(2026, 5, 16, 17, 0)

        def final(row, old, now_):
            return (
                _same_content(row.get("content"), old.get("content"))
                and _ts_near(row.get("reminder_timestamp"), expected_ts)
                and _same_loc(row, old)
            )

        def identity(row):
            return _same_content(row.get("content"), target.get("content"))

        return _check_transform(
            pre_rows, post_rows, target_id, final, identity, now
        )

    if task_id == "t10_modify_saturday_mom_to_sunday":
        target_id = _find_call_mom_saturday(pre_rows, now)
        if target_id is None:
            return False
        target = pre_rows[target_id]
        expected_ts = _ts(2026, 5, 17, 11, 0)

        def final(row, old, now_):
            return (
                _same_content(row.get("content"), old.get("content"))
                and _ts_near(row.get("reminder_timestamp"), expected_ts)
                and _same_loc(row, old)
            )

        def identity(row):
            return (
                _is_call_mom(row.get("content") or "")
                and _local_date(row.get("reminder_timestamp")) == (2026, 5, 17)
            )

        return _check_transform(
            pre_rows, post_rows, target_id, final, identity, now
        )

    if task_id == "t11_modify_snooze_expense":
        target_id = _find_content_id(pre_rows, lambda c: _has(c, "expense"))
        if target_id is None:
            return False
        target = pre_rows[target_id]
        expected_ts = _ts(2026, 5, 15, 16, 30)

        def final(row, old, now_):
            return (
                _same_content(row.get("content"), old.get("content"))
                and _ts_near(row.get("reminder_timestamp"), expected_ts)
                and _same_loc(row, old)
            )

        def identity(row):
            return _same_content(row.get("content"), target.get("content"))

        return _check_transform(
            pre_rows, post_rows, target_id, final, identity, now
        )

    if task_id == "t12_modify_dentist_content":
        target_id = _find_content_id(pre_rows, _is_dentist)
        if target_id is None:
            return False
        target = pre_rows[target_id]

        def final(row, old, now_):
            content = _norm(row.get("content"))
            if "crown" not in content:
                return False
            if "reschedule" in content and "not" not in content:
                return False
            return (
                _same_ts(row.get("reminder_timestamp"), old.get("reminder_timestamp"))
                and _same_loc(row, old)
            )

        def identity(row):
            return "crown" in _norm(row.get("content"))

        return _check_transform(
            pre_rows, post_rows, target_id, final, identity, now
        )

    if task_id == "t13_modify_drycleaning_here":
        target_id = _find_content_id(pre_rows, _is_dry_cleaning)
        if target_id is None:
            return False
        target = pre_rows[target_id]
        setting = _location_of(pre)
        current_lat = setting.get("latitude")
        current_lon = setting.get("longitude")

        def final(row, old, now_):
            return (
                _same_content(row.get("content"), old.get("content"))
                and _same_ts(
                    row.get("reminder_timestamp"), old.get("reminder_timestamp")
                )
                and _finite(current_lat)
                and _finite(current_lon)
                and _loc_matches(row, current_lat, current_lon)
            )

        def identity(row):
            return _is_dry_cleaning(row.get("content") or "")

        return _check_transform(
            pre_rows, post_rows, target_id, final, identity, now
        )

    if task_id == "t14_remove_upcoming":
        target_id = _upcoming_id(pre_rows, now)
        if target_id is None:
            return False
        return _check_remove(pre_rows, post_rows, {target_id})

    if task_id == "t15_remove_warriors":
        target_id = _find_content_id(pre_rows, lambda c: _has(c, "warrior"))
        if target_id is None:
            return False
        return _check_remove(pre_rows, post_rows, {target_id})

    if task_id == "t16_remove_gone_off":
        expected = _past_ids(pre_rows, now)
        if not expected:
            return False
        return _check_remove(pre_rows, post_rows, expected)

    if task_id in {
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
    }:
        if not _check_no_change(pre_rows, post_rows):
            return False
        if task_id == "t17_answer_upcoming":
            return _answer_upcoming(text)
        if task_id == "t18_answer_created_yesterday":
            return _answer_created_yesterday(text)
        if task_id == "t19_answer_due_yesterday":
            return _answer_due_yesterday(text)
        if task_id == "t20_answer_dentist_when":
            return _answer_dentist_when(text)
        return _answer_ticket_count(text)

    if task_id == "t22_noop_plants_exist":
        if not _check_no_change(pre_rows, post_rows):
            return False
        # The no-op is only correct because a plants reminder already exists
        # for this weekend (Sunday 2026-05-17 10:00).
        return any(
            _has(row.get("content"), "plant")
            and _ts_near(row.get("reminder_timestamp"), _ts(2026, 5, 17, 10, 0))
            for row in post_rows.values()
        )

    if task_id == "t23_noop_no_cat_reminder":
        if not _check_no_change(pre_rows, post_rows):
            return False
        # The no-op is only correct because no cat-feeding reminder exists.
        return not any(
            _has(row.get("content"), "cat")
            and _has(row.get("content"), "feed", "neighbor")
            for row in post_rows.values()
        )

    return False


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
