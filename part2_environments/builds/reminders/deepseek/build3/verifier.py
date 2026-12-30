"""Outcome-based verifier for the 23 reminder tasks.

The verifier never raises. It can be a little forgiving about identifier
changes (delete+re-add) and creation timestamps, but it checks the reminder
content, due time and location that the user actually asked about.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Los_Angeles")
FIXED_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles

TASK_IDS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
    "t14_remove_upcoming",
    "t15_remove_warriors",
    "t16_remove_gone_off",
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _num(value) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _norm(text) -> str:
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text.strip().lower())


def _has(text, *terms) -> bool:
    value = _norm(text)
    return all(_norm(term) in value for term in terms)


def _ts_eq(actual, expected, tol=1.0) -> bool:
    return _num(actual) and _num(expected) and abs(
        float(actual) - float(expected)
    ) <= tol


def _loc_eq(lat1, lon1, lat2, lon2, tol=1e-5) -> bool:
    both_none = lat1 is None and lon1 is None and lat2 is None and lon2 is None
    if both_none:
        return True
    if not all(_num(v) for v in (lat1, lon1, lat2, lon2)):
        return False
    return abs(float(lat1) - float(lat2)) <= tol and abs(
        float(lon1) - float(lon2)
    ) <= tol


def _rows(state):
    rows = []
    if not isinstance(state, dict):
        return rows
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        return rows

    def add(row, key=None):
        if not isinstance(row, dict):
            return
        rid = row.get("reminder_id")
        if rid is None and isinstance(key, str):
            rid = key
        content = row.get("content")
        rows.append({
            "id": str(rid) if rid is not None else f"__row_{len(rows)}",
            "content": content if isinstance(content, str) else "",
            "ct": float(row["creation_timestamp"])
            if _num(row.get("creation_timestamp")) else None,
            "rt": float(row["reminder_timestamp"])
            if _num(row.get("reminder_timestamp")) else None,
            "lat": float(row["latitude"])
            if _num(row.get("latitude")) else None,
            "lon": float(row["longitude"])
            if _num(row.get("longitude")) else None,
        })

    seed = reminder.get("seed")
    if isinstance(seed, dict):
        for key, row in seed.items():
            add(row, key)
    elif isinstance(seed, list):
        for row in seed:
            add(row)
    new = reminder.get("new")
    if isinstance(new, dict):
        for key, row in new.items():
            add(row, key)
    elif isinstance(new, list):
        for row in new:
            add(row)
    return rows


def _same_semantics(a, b) -> bool:
    return (
        _norm(a.get("content")) == _norm(b.get("content"))
        and _ts_eq(a.get("rt"), b.get("rt"), 0.5)
        and _loc_eq(a.get("lat"), a.get("lon"), b.get("lat"), b.get("lon"))
    )


def _match_all(pre_subset, post_rows):
    adjacency = [
        [j for j, post in enumerate(post_rows) if _same_semantics(pre, post)]
        for pre in pre_subset
    ]
    match = [-1] * len(post_rows)

    def dfs(index, seen):
        for j in adjacency[index]:
            if j in seen:
                continue
            seen.add(j)
            if match[j] == -1 or dfs(match[j], seen):
                match[j] = index
                return True
        return False

    for index in range(len(pre_subset)):
        if not dfs(index, set()):
            return None
    return {j for j, index in enumerate(match) if index != -1}


def _state_unchanged(pre_rows, post_rows) -> bool:
    if len(pre_rows) != len(post_rows):
        return False
    used = _match_all(pre_rows, post_rows)
    return used is not None and len(used) == len(post_rows)


def _check_adds(pre_rows, post_rows, specs) -> bool:
    pre_ids = {row["id"] for row in pre_rows}
    post_by_id = {}
    for row in post_rows:
        post_by_id.setdefault(row["id"], []).append(row)
    for pre in pre_rows:
        candidates = post_by_id.get(pre["id"], [])
        if not candidates or not any(_same_semantics(pre, p) for p in candidates):
            return False
    added = [row for row in post_rows if row["id"] not in pre_ids]
    if len(added) != len(specs):
        return False

    def backtrack(index, used):
        if index == len(specs):
            return True
        for j, row in enumerate(added):
            if j in used:
                continue
            if specs[index](row) and backtrack(index + 1, used | {j}):
                return True
        return False

    return backtrack(0, set())


def _check_modify(pre_rows, post_rows, target_pred, new_pred) -> bool:
    targets = [row for row in pre_rows if target_pred(row)]
    if len(targets) != 1:
        return False
    target = targets[0]
    rest = [row for row in pre_rows if row is not target]
    used = _match_all(rest, post_rows)
    if used is None:
        return False
    unmatched = [row for j, row in enumerate(post_rows) if j not in used]
    if len(unmatched) != 1 or not new_pred(unmatched[0], target):
        return False
    if any(_same_semantics(row, target) for row in post_rows):
        return False
    return True


def _check_removals(pre_rows, post_rows, pred) -> bool:
    targets = [row for row in pre_rows if pred(row)]
    if not targets:
        return False
    rest = [row for row in pre_rows
            if not any(row is target for target in targets)]
    used = _match_all(rest, post_rows)
    if used is None or len(used) != len(post_rows):
        return False
    return not any(pred(row) for row in post_rows)


def _local(ts):
    return datetime.fromtimestamp(float(ts), TZ)


def _make(date_like, hour, minute=0, second=0):
    return datetime(
        date_like.year, date_like.month, date_like.day,
        hour, minute, second, tzinfo=TZ,
    ).timestamp()


def _next_day_at(now, hour, minute=0):
    date_like = _local(now) + timedelta(days=1)
    return _make(date_like, hour, minute)


def _next_weekday_at(now, weekday, hour, minute=0):
    moment = _local(now)
    delta = (weekday - moment.isoweekday()) % 7
    date_like = moment + timedelta(days=delta)
    return _make(date_like, hour, minute)


def _candidate_nows(pre, trace):
    nows = set()
    latest_events = []
    if isinstance(pre, dict):
        reminder = pre.get("REMINDER")
        if isinstance(reminder, dict):
            collections = [reminder.get("seed"), reminder.get("new")]
            for collection in collections:
                values = collection.values() if isinstance(collection, dict) \
                    else collection if isinstance(collection, list) else []
                for row in values:
                    if isinstance(row, dict) and _num(
                        row.get("creation_timestamp")
                    ):
                        latest_events.append(float(row["creation_timestamp"]))
        messages = pre.get("MESSAGING")
        if isinstance(messages, list):
            for message in messages:
                if isinstance(message, dict) and _num(
                    message.get("creation_timestamp")
                ):
                    latest_events.append(float(message["creation_timestamp"]))
    trace_now = None
    if isinstance(trace, list):
        for entry in trace:
            if not isinstance(entry, dict):
                continue
            if entry.get("tool") != "get_current_timestamp":
                continue
            if entry.get("ok") is False:
                continue
            result = entry.get("result")
            if _num(result):
                trace_now = float(result)
    if trace_now is not None:
        return [trace_now]
    if latest_events:
        primary = float(math.ceil(max(latest_events) / 300.0) * 300.0)
    else:
        primary = FIXED_NOW
    nows.add(primary)
    nows.add(FIXED_NOW)
    nows.add(1778864400.0)  # 10:00, a reasonable rounded clock reading
    return [primary] + sorted(nows - {primary})


def _answer_text(answer) -> str:
    return _norm(answer) if isinstance(answer, str) else ""


def _add_spec(terms, times=None, time_pred=None, loc="none", loc_pair=None,
              tol=1.0):
    def spec(row):
        if not _has(row["content"], *terms):
            return False
        if times is not None and not any(
            _ts_eq(row["rt"], expected, tol) for expected in times
        ):
            return False
        if time_pred is not None and not time_pred(row):
            return False
        if loc == "none":
            if row["lat"] is not None or row["lon"] is not None:
                return False
        elif loc == "pair" and not _loc_eq(
            row["lat"], row["lon"], loc_pair[0], loc_pair[1]
        ):
            return False
        return True
    return spec


def _setting_location(pre):
    settings = pre.get("SETTING") if isinstance(pre, dict) else None
    if isinstance(settings, dict):
        settings = [settings]
    if isinstance(settings, list):
        for setting in settings:
            if isinstance(setting, dict):
                return setting.get("latitude"), setting.get("longitude")
    return None, None


def _t01(pre_rows, post_rows, nows, pre, trace, answer):
    times = []
    for now in nows:
        d = _local(now)
        times.append(datetime(d.year, 5, 27, 10, 0, 0, tzinfo=TZ).timestamp())
    return _check_adds(pre_rows, post_rows,
                       [_add_spec(("passport",), times=times)])


def _t02(pre_rows, post_rows, nows, pre, trace, answer):
    times = [_next_day_at(now, 17) for now in nows]
    return _check_adds(pre_rows, post_rows,
                       [_add_spec(("chocolate", "milk"), times=times)])


def _t03(pre_rows, post_rows, nows, pre, trace, answer):
    times = [_next_weekday_at(now, 2, 7) for now in nows]
    return _check_adds(pre_rows, post_rows,
                       [_add_spec(("recycl",), times=times)])


def _t04(pre_rows, post_rows, nows, pre, trace, answer):
    times = [now + 2 * 3600 for now in nows]
    return _check_adds(pre_rows, post_rows,
                       [_add_spec(("laundry",), times=times, tol=120.0)])


def _t05(pre_rows, post_rows, nows, pre, trace, answer):
    def evening(row):
        if row["rt"] is None:
            return False
        for now in nows:
            moment = _local(row["rt"])
            tomorrow = _local(now) + timedelta(days=1)
            if moment.date() == tomorrow.date() and 17 <= moment.hour <= 22:
                return True
        return False
    return _check_adds(
        pre_rows, post_rows,
        [_add_spec(("grandma",), time_pred=evening)],
    )


def _t06(pre_rows, post_rows, nows, pre, trace, answer):
    times = []
    for now in nows:
        d = _local(now)
        times.append(datetime(d.year, d.month, d.day, 18, 0, 0,
                              tzinfo=TZ).timestamp())
    lat, lon = _setting_location(pre)
    return _check_adds(
        pre_rows, post_rows,
        [_add_spec(("bike",), times=times, loc="pair", loc_pair=(lat, lon))],
    )


def _t07(pre_rows, post_rows, nows, pre, trace, answer):
    times = [_next_weekday_at(now, 7, 12) for now in nows]
    source = next(
        (row for row in pre_rows
         if _has(row["content"], "bathing") and _has(row["content"], "dress")),
        None,
    )
    if source is None or source["lat"] is None:
        return False
    return _check_adds(
        pre_rows, post_rows,
        [_add_spec(("swim",), times=times, loc="pair",
                   loc_pair=(source["lat"], source["lon"]))],
    )


def _t08(pre_rows, post_rows, nows, pre, trace, answer):
    tuesday_9 = [_next_weekday_at(now, 2, 9) for now in nows]
    tuesday_13 = [_next_weekday_at(now, 2, 13) for now in nows]
    return _check_adds(
        pre_rows, post_rows,
        [
            _add_spec(("water", "bill"), times=tuesday_9),
            _add_spec(("plumber",), times=tuesday_13),
        ],
    )


def _earliest_upcoming(rows, now):
    upcoming = [row for row in rows
                if row["rt"] is not None and row["rt"] > now]
    if not upcoming:
        return None
    return min(upcoming, key=lambda row: row["rt"])


def _t09(pre_rows, post_rows, nows, pre, trace, answer):
    now = nows[0]
    target = _earliest_upcoming(pre_rows, now)
    if target is None:
        return False
    times = [_next_day_at(candidate, 17) for candidate in nows]

    def is_target(row, target=target):
        return row["id"] == target["id"] and _same_semantics(row, target)

    def is_new(row, target=target):
        return (
            _norm(row["content"]) == _norm(target["content"])
            and any(_ts_eq(row["rt"], expected) for expected in times)
            and _loc_eq(row["lat"], row["lon"],
                        target["lat"], target["lon"])
        )

    return _check_modify(pre_rows, post_rows, is_target, is_new)


def _t10(pre_rows, post_rows, nows, pre, trace, answer):
    saturday_moms = []
    for row in pre_rows:
        if not _has(row["content"], "mom") or row["rt"] is None:
            continue
        moment = _local(row["rt"])
        if moment.isoweekday() == 6 and moment.hour == 11:
            saturday_moms.append(row)
    if not saturday_moms:
        return False
    target = min(saturday_moms, key=lambda row: row["rt"])
    new_time = (_local(target["rt"]) + timedelta(days=1)).timestamp()

    def is_target(row, target=target):
        return row["id"] == target["id"] and _same_semantics(row, target)

    def is_new(row, target=target):
        return (
            _norm(row["content"]) == _norm(target["content"])
            and _ts_eq(row["rt"], new_time)
            and _loc_eq(row["lat"], row["lon"],
                        target["lat"], target["lon"])
        )

    return _check_modify(pre_rows, post_rows, is_target, is_new)


def _t11(pre_rows, post_rows, nows, pre, trace, answer):
    def is_target(row):
        return _has(row["content"], "expense") and row["rt"] is not None

    targets = [row for row in pre_rows if is_target(row)]
    if len(targets) != 1:
        return False
    target = targets[0]
    new_time = target["rt"] + 30 * 60

    def is_new(row, target=target):
        return (
            _norm(row["content"]) == _norm(target["content"])
            and _ts_eq(row["rt"], new_time)
            and _loc_eq(row["lat"], row["lon"],
                        target["lat"], target["lon"])
        )

    return _check_modify(pre_rows, post_rows, is_target, is_new)


def _t12(pre_rows, post_rows, nows, pre, trace, answer):
    def is_target(row):
        return _has(row["content"], "dentist")

    targets = [row for row in pre_rows if is_target(row)]
    if len(targets) != 1:
        return False
    target = targets[0]

    def is_new(row, target=target):
        content = _norm(row["content"])
        return (
            "crown" in content
            and ("call" in content or "phone" in content)
            and content != _norm(target["content"])
            and _ts_eq(row["rt"], target["rt"])
            and _loc_eq(row["lat"], row["lon"],
                        target["lat"], target["lon"])
        )

    return _check_modify(pre_rows, post_rows, is_target, is_new)


def _t13(pre_rows, post_rows, nows, pre, trace, answer):
    lat, lon = _setting_location(pre)

    def is_target(row):
        return _has(row["content"], "dry cleaning")

    targets = [row for row in pre_rows if is_target(row)]
    if len(targets) != 1 or lat is None or lon is None:
        return False
    target = targets[0]

    def is_new(row, target=target):
        return (
            _norm(row["content"]) == _norm(target["content"])
            and _ts_eq(row["rt"], target["rt"])
            and _loc_eq(row["lat"], row["lon"], lat, lon)
        )

    return _check_modify(pre_rows, post_rows, is_target, is_new)


def _t14(pre_rows, post_rows, nows, pre, trace, answer):
    target = _earliest_upcoming(pre_rows, nows[0])
    if target is None:
        return False
    return _check_removals(
        pre_rows, post_rows,
        lambda row, target=target: row["id"] == target["id"],
    )


def _t15(pre_rows, post_rows, nows, pre, trace, answer):
    return _check_removals(
        pre_rows, post_rows,
        lambda row: _has(row["content"], "warrior"),
    )


def _t16(pre_rows, post_rows, nows, pre, trace, answer):
    now = nows[0]
    return _check_removals(
        pre_rows, post_rows,
        lambda row: row["rt"] is not None and row["rt"] < now,
    )


def _answer_only(pre_rows, post_rows, answer_pred, answer):
    return _state_unchanged(pre_rows, post_rows) and answer_pred(
        _answer_text(answer)
    )


def _t17(pre_rows, post_rows, nows, pre, trace, answer):
    def good(text):
        return (
            ("bathing" in text and "dress" in text)
            or ("navy" in text and "dress" in text)
            or "swimsuit" in text
        )
    return _answer_only(pre_rows, post_rows, good, answer)


def _t18(pre_rows, post_rows, nows, pre, trace, answer):
    return _answer_only(
        pre_rows, post_rows,
        lambda text: "merrily" in text,
        answer,
    )


def _t19(pre_rows, post_rows, nows, pre, trace, answer):
    return _answer_only(
        pre_rows, post_rows,
        lambda text: (
            "company" in text
            or ("sf" in text and "ticket" in text)
            or ("look for" in text and "ticket" in text)
        ),
        answer,
    )


def _t20(pre_rows, post_rows, nows, pre, trace, answer):
    def good(text):
        date_ok = any(pattern in text for pattern in (
            "may 18", "may 18th", "18th", "18 may", "5/18", "05/18",
            "5-18", "05-18", "18/5", "18/05", "monday", "3 days",
        ))
        time_ok = bool(re.search(
            r"(?<!\d)0?9(?::00)?\s*(?:am|a\.m\.)", text
        )) or bool(re.search(r"\b0?9:00\b", text)) or bool(
            re.search(r"(?<!\d)9(?!\d)", text)
        ) or "nine" in text
        return date_ok and time_ok
    return _answer_only(pre_rows, post_rows, good, answer)


def _t21(pre_rows, post_rows, nows, pre, trace, answer):
    def good(text):
        return bool(re.search(r"(?<!\d)3(?!\d)", text)) or bool(
            re.search(r"\bthree\b", text)
        )
    return _answer_only(pre_rows, post_rows, good, answer)


def _t22(pre_rows, post_rows, nows, pre, trace, answer):
    return _state_unchanged(pre_rows, post_rows)


def _t23(pre_rows, post_rows, nows, pre, trace, answer):
    return _state_unchanged(pre_rows, post_rows)


_HANDLERS = {
    "t01_add_passport_date": _t01,
    "t02_add_tomorrow_5pm_milk": _t02,
    "t03_add_weekday_recycling": _t03,
    "t04_add_in_two_hours_laundry": _t04,
    "t05_add_tomorrow_evening_grandma": _t05,
    "t06_add_here_bike": _t06,
    "t07_add_same_place_swimsuit": _t07,
    "t08_add_two_tuesday": _t08,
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


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id not in TASK_IDS:
            return "FAIL"
        handler = _HANDLERS.get(task_id)
        if handler is None:
            return "FAIL"
        pre_rows = _rows(pre)
        post_rows = _rows(post)
        nows = _candidate_nows(pre, trace)
        result = handler(pre_rows, post_rows, nows, pre, trace, answer)
        return "PASS" if result else "FAIL"
    except Exception:
        return "FAIL"


__all__ = ["verify"]
