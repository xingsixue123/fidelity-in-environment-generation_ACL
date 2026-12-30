"""Outcome verifier for the reminder tasks.  No grading-time I/O is used."""

from __future__ import annotations

import math
import re
from typing import Any


NOW = 1778862600.0  # Device clock in the supplied episode (May 15, 2026, 9:30 PDT).
BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"
SAT_MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
PAST = {
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",  # Company SF tickets
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",  # Merrily tickets
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",  # Library books
}
FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
ADD_TASKS = {f"t{i:02d}" for i in range(1, 9)}
TOOL_NAMES = {
    "add_reminder", "modify_reminder", "search_reminder", "remove_reminder",
    "get_current_timestamp", "timestamp_to_datetime_info",
    "datetime_info_to_timestamp", "shift_timestamp", "get_current_location",
}
TASK_IDS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike", "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when",
    "t21_answer_count_tickets", "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}
EDIT_TARGETS = {
    "t09": BATH, "t10": SAT_MOM, "t11": EXPENSE,
    "t12": DENTIST, "t13": DRY,
}
REMOVE_TARGETS = {"t14": {BATH}, "t15": {WARRIORS}, "t16": PAST}


def _num(x: Any) -> float | None:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return None
    return float(x)


def _close(x: Any, target: float, tolerance: float = 60) -> bool:
    n = _num(x)
    return n is not None and abs(n - target) < tolerance


def _coordinates(row: dict, latitude: float, longitude: float) -> bool:
    a, b = _num(row.get("latitude")), _num(row.get("longitude"))
    return a is not None and b is not None and abs(a - latitude) <= 1e-5 and abs(b - longitude) <= 1e-5


def _rows(state: dict) -> dict[str, dict] | None:
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        return None
    seed, new = reminder.get("seed"), reminder.get("new")
    if not isinstance(seed, dict) or not isinstance(new, (list, dict)):
        return None
    rows: dict[str, dict] = {}
    for ident, row in seed.items():
        if not isinstance(ident, str) or not isinstance(row, dict) or not FIELDS <= row.keys():
            return None
        rows[ident] = row
    if isinstance(new, dict):
        additions = list(new.items())
    else:
        additions = []
        for row in new:
            if not isinstance(row, dict):
                return None
            additions.append((row.get("reminder_id"), row))
    for ident, row in additions:
        if not isinstance(ident, str) or not isinstance(row, dict) or not FIELDS <= row.keys() or ident in rows:
            return None
        rows[ident] = row
    return rows


def _same_other_rows(before: dict, after: dict, allowed: set[str]) -> bool:
    return all(ident in after and after[ident] == row for ident, row in before.items() if ident not in allowed)


def _words(s: Any) -> str:
    if not isinstance(s, str):
        return ""
    return re.sub(r"[^a-z0-9]+", " ", s.casefold()).strip()


def _has(s: str, *terms: str) -> bool:
    return any(re.search(r"\b" + re.escape(term) + r"\b", s) for term in terms)


def _content(kind: str, value: Any) -> bool:
    s = _words(value)
    if kind == "passport":
        return _has(s, "passport") and _has(s, "renew", "renewal")
    if kind == "milk":
        return _has(s, "chocolate") and _has(s, "milk") and _has(s, "buy", "purchase", "get", "pick up")
    if kind == "recycling":
        return _has(s, "recycling", "recyclables") and _has(s, "take", "put", "bring", "move", "set", "out", "curb")
    if kind == "laundry":
        return _has(s, "laundry", "clothes", "wash") and _has(s, "dryer") and _has(s, "move", "transfer", "put", "switch")
    if kind == "grandma":
        return _has(s, "grandma", "grandmother", "nana", "gran") and _has(s, "call", "phone", "ring")
    if kind == "bike":
        return _has(s, "bike", "bicycle") and _has(s, "lock", "secure")
    if kind == "swimsuit":
        return _has(s, "swimsuit", "bathing suit", "swim suit") and _has(s, "return", "bring back", "take back")
    if kind == "water":
        return _has(s, "pay", "payment") and "water bill" in s
    if kind == "plumber":
        return _has(s, "plumber") and _has(s, "call", "phone", "contact", "ring")
    if kind == "dentist":
        if not (_has(s, "dentist", "dental") and _has(s, "crown") and _has(s, "call", "phone", "contact", "ask", "speak", "talk", "discuss")):
            return False
        return not ("reschedule" in s and "cleaning" in s and "not reschedule" not in s)
    return False


def _same_purpose(task: str, old: Any, new: Any) -> bool:
    if _words(old) == _words(new):
        return True
    s = _words(new)
    if task == "t09":
        return "bathing dress" in s and _has(s, "buy", "purchase", "get") and _has(s, "navy")
    if task == "t10":
        return _has(s, "mom", "mother", "mum") and _has(s, "call", "phone", "ring")
    if task == "t11":
        return "expense report" in s and _has(s, "submit", "file", "send", "turn in")
    if task == "t13":
        return "dry cleaning" in s and _has(s, "pick up", "collect", "retrieve", "get")
    return False


def _new_matches(before: dict, after: dict, specs: list[tuple[str, float | tuple[float, float], tuple[float, float] | None]]) -> bool:
    if not _same_other_rows(before, after, set()) or len(after) != len(before) + len(specs):
        return False
    additions = [row for ident, row in after.items() if ident not in before]
    remaining = list(specs)
    for row in additions:
        if not isinstance(row, dict):
            return False
        for i, (kind, when, place) in enumerate(remaining):
            stamp = row.get("reminder_timestamp")
            if isinstance(when, tuple):
                time_ok = _num(stamp) is not None and when[0] <= stamp < when[1]
            else:
                time_ok = _close(stamp, when)
            if place is None:
                place_ok = row.get("latitude") is None and row.get("longitude") is None
            else:
                place_ok = _coordinates(row, *place)
            if _content(kind, row.get("content")) and time_ok and place_ok:
                remaining.pop(i)
                break
        else:
            return False
    return not remaining


def _answer(task: str, answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    s = _words(answer)
    if task == "t17":
        return "bathing dress" in s and _has(s, "buy", "purchase", "bought", "navy")
    if task == "t18":
        return "merrily" in s and _has(s, "ticket", "tickets")
    if task == "t19":
        return "company" in s and _has(s, "ticket", "tickets")
    if task == "t20":
        date_ok = bool(re.search(r"\b(?:monday|mon|may 18|5 18|05 18|18 may|three days|3 days)\b", s))
        time_ok = bool(re.search(r"\b(?:9|09)(?: 00)?\s*(?:a\s*m|am)\b|\b09 00\b|\bnine(?: o clock)? in the morning\b", s))
        return date_ok and time_ok
    if task == "t21":
        return s in {"3", "three"} or bool(re.search(
            r"\b(?:3|three)\s+(?:\w+\s+){0,2}(?:reminders?|tickets?)\b|\b(?:reminders?|tickets?)\s*(?:3|three)\b|\b(?:there are|i found|you have)\s+(?:3|three)\b", s
        ))
    return False


def _trace_ok(trace: Any, task: str, before: dict) -> bool:
    if not isinstance(trace, list):
        return False
    task = task[:3]
    successful_mutations = 0
    allowed_seed_ids = set()
    if task in EDIT_TARGETS:
        allowed_seed_ids = {EDIT_TARGETS[task]}
    elif task in REMOVE_TARGETS:
        allowed_seed_ids = REMOVE_TARGETS[task]
    for call in trace:
        if (not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= call.keys()
                or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict)
                or not isinstance(call.get("ok"), bool)):
            return False
        if call["ok"] and call["tool"] not in TOOL_NAMES:
            return False
        if call["ok"] and call["tool"] in {"add_reminder", "modify_reminder", "remove_reminder"}:
            successful_mutations += 1
            if task not in ADD_TASKS and task not in EDIT_TARGETS and task not in REMOVE_TARGETS:
                return False
            if call["tool"] != "add_reminder":
                ident = call["args"].get("reminder_id")
                if ident in before and ident not in allowed_seed_ids:
                    return False
    return successful_mutations > 0 if task in ADD_TASKS or task in EDIT_TARGETS or task in REMOVE_TARGETS else True


def _verify(task: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict) or pre.keys() != post.keys():
        return False
    if any(pre[key] != post[key] for key in pre if key not in {"REMINDER", "SANDBOX"}):
        return False
    before, after = _rows(pre), _rows(post)
    if before is None or after is None or not _trace_ok(trace, task, before):
        return False
    t = task[:3]
    if t == "t01":
        return _new_matches(before, after, [("passport", 1779901200, None)])
    if t == "t02":
        return _new_matches(before, after, [("milk", 1778976000, None)])
    if t == "t03":
        return _new_matches(before, after, [("recycling", 1779199200, None)])
    if t == "t04":
        return _new_matches(before, after, [("laundry", NOW + 7200, None)])
    if t == "t05":
        return _new_matches(before, after, [("grandma", (1778976000, 1778994000), None)])  # Sat 5–10 pm PDT
    if t == "t06":
        setting = pre.get("SETTING")
        if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
            return False
        lat, lon = _num(setting[0].get("latitude")), _num(setting[0].get("longitude"))
        return lat is not None and lon is not None and _new_matches(before, after, [("bike", 1778893200, (lat, lon))])
    if t == "t07":
        source = before.get(BATH)
        if source is None:
            return False
        lat, lon = _num(source.get("latitude")), _num(source.get("longitude"))
        return lat is not None and lon is not None and _new_matches(before, after, [("swimsuit", 1779044400, (lat, lon))])
    if t == "t08":
        return _new_matches(before, after, [("water", 1779206400, None), ("plumber", 1779220800, None)])
    if t in EDIT_TARGETS:
        ident = EDIT_TARGETS[t]
        if ident not in before or ident not in after or before.keys() != after.keys() or not _same_other_rows(before, after, {ident}):
            return False
        old, new = before[ident], after[ident]
        if t in {"t09", "t10", "t11"}:
            expected = {"t09": 1778976000, "t10": 1779040800, "t11": 1778887800}[t]
            return (_close(new.get("reminder_timestamp"), expected)
                    and _same_purpose(t, old.get("content"), new.get("content"))
                    and all(old.get(k) == new.get(k) for k in ("latitude", "longitude")))
        if t == "t12":
            return _content("dentist", new.get("content")) and all(old.get(k) == new.get(k) for k in ("reminder_timestamp", "latitude", "longitude"))
        setting = pre.get("SETTING")
        if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
            return False
        lat, lon = _num(setting[0].get("latitude")), _num(setting[0].get("longitude"))
        return (lat is not None and lon is not None and _coordinates(new, lat, lon)
                and _same_purpose(t, old.get("content"), new.get("content"))
                and old.get("reminder_timestamp") == new.get("reminder_timestamp"))
    if t in REMOVE_TARGETS:
        targets = REMOVE_TARGETS[t]
        return targets <= before.keys() and after.keys() == before.keys() - targets and _same_other_rows(before, after, targets)
    if t in {"t17", "t18", "t19", "t20", "t21"}:
        return before == after and _answer(t, answer)
    if t in {"t22", "t23"}:
        if before != after:
            return False
        if isinstance(answer, str):
            s = _words(answer)
            if t == "t22" and re.search(r"\b(?:i|we)(?: ve| have)? (?:added|created|set(?: up)?) (?:a|the|your|one|new)(?: new)? reminder\b", s):
                return False
            if t == "t22" and ("don t have a reminder to water" in s or "do not have a reminder to water" in s or "no water the plants reminder" in s):
                return False
            if t == "t23" and re.search(r"\b(?:i|we)(?: ve| have)? (?:deleted|removed) (?:the|your|a|it)\b", s):
                return False
            if t == "t23" and ("found a cat reminder" in s or "have a cat reminder" in s):
                return False
        return True
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``PASS`` only when the episode achieved the requested outcome."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
