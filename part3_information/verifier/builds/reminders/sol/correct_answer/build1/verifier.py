"""State and answer verifier for the 23 reminder tasks.

This module deliberately has no grading-time I/O.  All times below are POSIX
seconds in the simulated phone's Pacific daylight time on May 15, 2026.
"""

from __future__ import annotations

import math
import re
from typing import Any


NOW = 1778862600.0  # Friday, 2026-05-15 09:30 PDT
FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _near(value: Any, expected: float, tolerance: float = 1.0) -> bool:
    number = _number(value)
    return number is not None and abs(number - expected) <= tolerance


def _text(value: Any) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip() if isinstance(value, str) else ""


def _has(text: str, *words: str) -> bool:
    return all(re.search(r"\b" + re.escape(word) + r"\b", text) for word in words)


def _intent(task: str, content: Any) -> bool:
    c = _text(content)
    if task == "t01_add_passport_date":
        return "passport" in c and ("renew" in c or "renewal" in c)
    if task == "t02_add_tomorrow_5pm_milk":
        return _has(c, "chocolate", "milk")
    if task == "t03_add_weekday_recycling":
        return "recycl" in c and ("out" in c or "curb" in c or "bin" in c)
    if task == "t04_add_in_two_hours_laundry":
        return "dryer" in c and any(x in c for x in ("laundry", "clothes", "washing"))
    if task == "t05_add_tomorrow_evening_grandma":
        return any(x in c for x in ("grandma", "grandmother", "grandmom", "granny", "gran", "nana")) and any(x in c for x in ("call", "phone", "ring"))
    if task == "t06_add_here_bike":
        return any(x in c for x in ("bike", "bicycle")) and any(x in c for x in ("lock", "secure"))
    if task == "t07_add_same_place_swimsuit":
        return any(x in c for x in ("swimsuit", "swim suit", "bathing suit")) and "return" in c
    if task == "water_bill":
        return "water" in c and "bill" in c and any(x in c for x in ("pay", "payment"))
    if task == "plumber":
        return "plumber" in c and any(x in c for x in ("call", "phone", "ring"))
    if task == "dentist_crown":
        if not (any(x in c for x in ("dentist", "dental office")) and "crown" in c and any(x in c for x in ("call", "phone", "contact"))):
            return False
        if "reschedul" in c or "cleaning" in c:
            return bool(re.search(r"\b(?:not|no longer|instead of)\b.{0,45}\b(?:reschedul\w*|cleaning)\b", c))
        return True
    return False


def _reminders(state: dict) -> dict[str, dict] | None:
    container = state.get("REMINDER")
    if not isinstance(container, dict):
        return None
    seed, new = container.get("seed"), container.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None
    if container.get("id_anomalies", []) != []:
        return None
    rows: dict[str, dict] = {}
    for key, row in seed.items():
        if not isinstance(key, str):
            return None
        if row is None:  # A deleted seed row may be retained as a tombstone.
            continue
        if not isinstance(row, dict) or not all(k in row for k in FIELDS):
            return None
        if "reminder_id" in row and row["reminder_id"] != key:
            return None
        rows[key] = row
    for row in new:
        if not isinstance(row, dict):
            return None
        key = row.get("reminder_id")
        if not isinstance(key, str) or key in rows or not all(k in row for k in FIELDS):
            return None
        rows[key] = row
    return rows


def _one(rows: dict[str, dict], predicate: Any) -> str | None:
    hits = [key for key, row in rows.items() if predicate(row)]
    return hits[0] if len(hits) == 1 else None


def _unchanged_except(pre: dict[str, dict], post: dict[str, dict], allowed: set[str]) -> bool:
    return all(key in post and post[key] == row for key, row in pre.items() if key not in allowed)


def _same_other_fields(old: dict, new: dict, changed: set[str]) -> bool:
    return all(old.get(field) == new.get(field) for field in FIELDS if field not in changed and field != "creation_timestamp")


def _location(row: dict, latitude: Any, longitude: Any) -> bool:
    return _near(row.get("latitude"), latitude, 0.00001) and _near(row.get("longitude"), longitude, 0.00001)


def _valid_trace(trace: Any, allowed_original: set[str], added: set[str], removed: set[str], modified: set[str], mutations_allowed: bool) -> bool:
    if not isinstance(trace, list):
        return False
    seen_add: set[str] = set()
    seen_remove: set[str] = set()
    seen_modify: set[str] = set()
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool):
            return False
        if not call["ok"]:
            continue
        tool, args = call["tool"], call["args"]
        if tool not in {"add_reminder", "modify_reminder", "remove_reminder"}:
            continue
        if not mutations_allowed:
            return False
        if tool == "add_reminder":
            identifier = call.get("result")
            if not isinstance(identifier, str) or not identifier or identifier in seen_add:
                return False
            seen_add.add(identifier)
        elif tool == "modify_reminder":
            if args.get("reminder_id") not in allowed_original | seen_add:
                return False
            seen_modify.add(args["reminder_id"])
        else:
            if args.get("reminder_id") not in allowed_original | seen_add:
                return False
            seen_remove.add(args["reminder_id"])
    return added <= seen_add and removed <= seen_remove and modified <= seen_modify and (seen_add - added) <= seen_remove


def _answer_ok(task: str, answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    a = _text(answer)
    if task == "t17_answer_upcoming":
        return "bathing dress" in a or ("navy" in a and "dress" in a)
    if task == "t18_answer_created_yesterday":
        return "merrily" in a and "ticket" in a
    if task == "t19_answer_due_yesterday":
        return "company sf" in a and "ticket" in a
    if task == "t20_answer_dentist_when":
        if re.search(r"\b(?:tuesday|wednesday|thursday|friday|saturday|sunday)\b", a):
            return False
        if any(day != "18" for day in re.findall(r"\bmay\s+(\d{1,2})\b", a)):
            return False
        if any(day != "18" for day in re.findall(r"\b5/(\d{1,2})(?:/2026)?\b", a)):
            return False
        if any(year != "2026" for year in re.findall(r"\b(20\d{2})\b", a)):
            return False
        date = ("may 18" in a or re.search(r"\b5/18(?:/2026)?\b", a) or "monday" in a)
        time = re.search(r"\b(?:9|09)(?::00)?\s*(?:a\.?m\.?|in the morning)\b", a) or "09:00" in a or "nine in the morning" in a
        return bool(date and time)
    if task == "t21_answer_count_tickets":
        return bool(re.search(r"\b(?:3|three)\b", a)) and not bool(re.search(r"\b(?:not|isn't|aren't|no)\s+(?:3|three)\b", a))
    return False


def _check(task: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> bool:
    before, after = _reminders(pre), _reminders(post)
    if before is None or after is None:
        return False
    if set(pre) != set(post) or any(pre[key] != post[key] for key in pre if key not in {"REMINDER", "SANDBOX"}):
        return False

    old_ids, new_ids = set(before), set(after)
    added, removed = new_ids - old_ids, old_ids - new_ids
    modified = {key for key in old_ids & new_ids if before[key] != after[key]}
    allowed_original: set[str] = set()
    mutations_allowed = True

    adds = {
        "t01_add_passport_date": 1779901200.0,
        "t02_add_tomorrow_5pm_milk": 1778976000.0,
        "t03_add_weekday_recycling": 1779199200.0,
        "t04_add_in_two_hours_laundry": 1778869800.0,
        "t05_add_tomorrow_evening_grandma": None,
        "t06_add_here_bike": 1778893200.0,
        "t07_add_same_place_swimsuit": 1779044400.0,
    }
    if task in adds:
        if removed or modified or len(added) != 1 or not _unchanged_except(before, after, set()):
            return False
        row = after[next(iter(added))]
        if not _intent(task, row.get("content")):
            return False
        if task == "t05_add_tomorrow_evening_grandma":
            # Saturday 17:00 through 21:00 PDT is a reasonable reading of evening.
            ts = _number(row.get("reminder_timestamp"))
            if ts is None or not 1778976000 <= ts <= 1778990400:
                return False
        elif not _near(row.get("reminder_timestamp"), adds[task]):
            return False
        if task == "t06_add_here_bike":
            setting = pre.get("SETTING")
            if not isinstance(setting, list) or len(setting) != 1 or not isinstance(setting[0], dict) or not _location(row, setting[0].get("latitude"), setting[0].get("longitude")):
                return False
        elif task == "t07_add_same_place_swimsuit":
            source = _one(before, lambda r: "bathing dress" in _text(r.get("content")))
            if source is None or not _location(row, before[source].get("latitude"), before[source].get("longitude")):
                return False
        elif row.get("latitude") is not None or row.get("longitude") is not None:
            return False

    elif task == "t08_add_two_tuesday":
        if removed or modified or len(added) != 2 or not _unchanged_except(before, after, set()):
            return False
        rows = [after[key] for key in added]
        if not any(_intent("water_bill", r.get("content")) and _near(r.get("reminder_timestamp"), 1779206400) for r in rows):
            return False
        if not any(_intent("plumber", r.get("content")) and _near(r.get("reminder_timestamp"), 1779220800) for r in rows):
            return False
        if any(r.get("latitude") is not None or r.get("longitude") is not None for r in rows):
            return False

    elif task.startswith("t09_") or task.startswith("t10_") or task.startswith("t11_") or task.startswith("t12_") or task.startswith("t13_"):
        if task.startswith("t09_"):
            candidates = [(key, row) for key, row in before.items() if (_number(row.get("reminder_timestamp")) or -1) >= NOW]
            target = min(candidates, key=lambda item: item[1]["reminder_timestamp"])[0] if candidates else None
            expected_time, fields = 1778976000, {"reminder_timestamp"}
        elif task.startswith("t10_"):
            target = _one(before, lambda r: _text(r.get("content")) == "call mom" and _near(r.get("reminder_timestamp"), 1778954400))
            expected_time, fields = 1779040800, {"reminder_timestamp"}
        elif task.startswith("t11_"):
            target = _one(before, lambda r: "expense report" in _text(r.get("content")))
            expected_time = before[target]["reminder_timestamp"] + 1800 if target is not None and _number(before[target].get("reminder_timestamp")) is not None else None
            fields = {"reminder_timestamp"}
        elif task.startswith("t12_"):
            target = _one(before, lambda r: "dentist" in _text(r.get("content")))
            expected_time, fields = None, {"content"}
        else:
            target = _one(before, lambda r: "dry cleaning" in _text(r.get("content")))
            expected_time, fields = None, {"latitude", "longitude"}
        if target is None or not _unchanged_except(before, after, {target}):
            return False
        # Replacing a reminder under a new ID is acceptable if its user-visible
        # fields match the requested update and all other reminders are intact.
        if modified == {target} and not added and not removed:
            current = after[target]
        elif not modified and removed == {target} and len(added) == 1:
            current = after[next(iter(added))]
        else:
            return False
        allowed_original = {target}
        if not _same_other_fields(before[target], current, fields):
            return False
        if task.startswith("t12_"):
            if not _intent("dentist_crown", current.get("content")):
                return False
        elif task.startswith("t13_"):
            setting = pre.get("SETTING")
            if not isinstance(setting, list) or len(setting) != 1 or not isinstance(setting[0], dict) or not _location(current, setting[0].get("latitude"), setting[0].get("longitude")):
                return False
        elif expected_time is None or not _near(current.get("reminder_timestamp"), expected_time):
            return False

    elif task.startswith("t14_") or task.startswith("t15_") or task.startswith("t16_"):
        if task.startswith("t14_"):
            candidates = [(key, row) for key, row in before.items() if (_number(row.get("reminder_timestamp")) or -1) >= NOW]
            wanted = {min(candidates, key=lambda item: item[1]["reminder_timestamp"])[0]} if candidates else set()
        elif task.startswith("t15_"):
            wanted = {key for key, row in before.items() if "warriors" in _text(row.get("content")) and "ticket" in _text(row.get("content"))}
        else:
            wanted = {key for key, row in before.items() if (_number(row.get("reminder_timestamp")) or float("inf")) <= NOW}
        if not wanted or removed != wanted or added or modified or not _unchanged_except(before, after, wanted):
            return False
        allowed_original = wanted

    elif task.startswith(("t17_", "t18_", "t19_", "t20_", "t21_")):
        mutations_allowed = False
        if before != after or not _answer_ok(task, answer):
            return False

    elif task == "t22_noop_plants_exist":
        mutations_allowed = False
        plant = [r for r in before.values() if "water" in _text(r.get("content")) and "plant" in _text(r.get("content")) and 1778914800 <= (_number(r.get("reminder_timestamp")) or -1) < 1779087600]
        if not plant or before != after:
            return False

    elif task == "t23_noop_no_cat_reminder":
        mutations_allowed = False
        if any("cat" in _text(r.get("content")) and ("neighbor" in _text(r.get("content")) or "feed" in _text(r.get("content"))) for r in before.values()) or before != after:
            return False
    else:
        return False

    return _valid_trace(trace, allowed_original, added, removed, modified, mutations_allowed)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``PASS`` exactly when the episode satisfies the task."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        return "PASS" if _check(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
