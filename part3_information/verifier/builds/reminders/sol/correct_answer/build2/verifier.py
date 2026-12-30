"""Outcome verifier for the reminder tasks in this evaluation unit.

The clock in this unit's supplied initial state is 2026-05-15 09:30 PDT.
All comparisons use the final reminder table; failed calls and harmless reads
do not affect the outcome.
"""

from __future__ import annotations

import math
import re


NOW = 1778862600.0
MUTATORS = {"add_reminder", "modify_reminder", "remove_reminder"}
FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _table(state):
    if not isinstance(state, dict):
        return None
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        return None
    columns = reminder.get("columns", list(FIELDS))
    if not isinstance(columns, list):
        return None
    out = {}
    for section in ("seed", "new"):
        rows = reminder.get(section)
        if isinstance(rows, dict):
            entries = rows.items()
        elif isinstance(rows, list):
            entries = [(None, row) for row in rows]
        else:
            return None
        for key, raw in entries:
            if isinstance(raw, list) and len(raw) == len(columns):
                raw = dict(zip(columns, raw))
            if not isinstance(raw, dict):
                return None
            rid = key if key is not None else raw.get("reminder_id", raw.get("id"))
            if not isinstance(rid, str) or not rid:
                return None
            if "reminder_id" in raw and raw["reminder_id"] != rid:
                return None
            row = {field: raw.get(field) for field in FIELDS}
            if not isinstance(row["content"], str) or _number(row["reminder_timestamp"]) is None:
                return None
            if row["creation_timestamp"] is not None and _number(row["creation_timestamp"]) is None:
                return None
            for field in ("latitude", "longitude"):
                if row[field] is not None and _number(row[field]) is None:
                    return None
            if rid in out and section == "seed":
                return None
            # A new row with an existing id can be an overlay for a modification.
            out[rid] = row
    return out


def _same(a, b, ignore_creation=False):
    for field in FIELDS:
        if ignore_creation and field == "creation_timestamp":
            continue
        left, right = a.get(field), b.get(field)
        if field in ("creation_timestamp", "reminder_timestamp", "latitude", "longitude"):
            if left is None or right is None:
                if left is not right:
                    return False
            elif _number(left) != _number(right):
                return False
        elif left != right:
            return False
    return True


def _time(row, expected, tolerance=1):
    value = _number(row.get("reminder_timestamp"))
    return value is not None and abs(value - expected) <= tolerance


def _loc(row, latitude, longitude):
    lat = _number(row.get("latitude"))
    lon = _number(row.get("longitude"))
    return lat is not None and lon is not None and abs(lat - latitude) <= 1e-5 and abs(lon - longitude) <= 1e-5


def _words(content, *patterns):
    text = content.casefold()
    return all(re.search(pattern, text) for pattern in patterns)


def _unchanged_except(pre, post, excluded):
    return all(rid in post and _same(row, post[rid]) for rid, row in pre.items() if rid not in excluded)


def _addition(pre, post, predicates):
    if not _unchanged_except(pre, post, set()) or len(post) != len(pre) + len(predicates):
        return False
    added = [row for rid, row in post.items() if rid not in pre]
    if len(added) != len(predicates):
        return False
    # Small fixed number of requested additions (one or two).
    if len(predicates) == 1:
        return bool(predicates[0](added[0]))
    return bool((predicates[0](added[0]) and predicates[1](added[1])) or
                (predicates[0](added[1]) and predicates[1](added[0])))


def _modification(pre, post, target_id, predicate):
    if target_id not in pre or len(post) != len(pre):
        return False
    if not _unchanged_except(pre, post, {target_id}):
        return False
    # Updating in place or replacing the single requested reminder are both valid.
    new_ids = set(post) - set(pre)
    if target_id in post:
        if new_ids:
            return False
        candidate = post[target_id]
    elif len(new_ids) == 1:
        candidate = post[next(iter(new_ids))]
    else:
        return False
    return bool(predicate(pre[target_id], candidate))


def _removal(pre, post, target_ids):
    return (set(post) == set(pre) - target_ids and
            _unchanged_except(pre, post, target_ids))


def _answer(text):
    return re.sub(r"\s+", " ", text.casefold()).strip() if isinstance(text, str) else ""


def _no_successful_mutation(trace):
    return all(not (entry.get("tool") in MUTATORS and entry.get("ok") is True)
               for entry in trace)


def _clock(trace):
    for entry in trace:
        if entry.get("tool") == "get_current_timestamp" and entry.get("ok") is True:
            value = _number(entry.get("result"))
            if value is not None and abs(value - NOW) <= 300:
                return value
    return NOW


def _answer_check(task_id, answer):
    a = _answer(answer)
    if not a:
        return False
    if task_id == "t17_answer_upcoming":
        return bool(re.search(r"bathing\s+dress|navy\s+dress", a))
    if task_id == "t18_answer_created_yesterday":
        return "merrily" in a
    if task_id == "t19_answer_due_yesterday":
        return "company" in a and bool(re.search(r"\bsf\b|ticket", a))
    if task_id == "t20_answer_dentist_when":
        date = bool(re.search(r"\bmay\s+18(?:th)?\b|\b18(?:th)?\s+(?:of\s+)?may\b|\bmonday\b|\b0?5/18\b|\b2026-05-18\b", a))
        time = bool(re.search(r"\b9(?::00)?\s*(?:a\.?m\.?|in the morning)(?=\W|$)|\b09:00\b", a))
        return date and time
    if task_id == "t21_answer_count_tickets":
        correct_count = bool(re.search(r"\b3\b|\bthree\b", a)) or all(
            word in a for word in ("company", "merrily", "warriors"))
        wrong_count = bool(re.search(
            r"\b(?:only|just|there are|you have)\s+(?:0|1|2|zero|one|two)\s+(?:reminders?\s+)?(?:about\s+)?tickets?\b|\bno\s+ticket\s+reminders?\b", a))
        return correct_count and not wrong_count
    if task_id == "t22_noop_plants_exist":
        existing = bool(re.search(r"already|existing|no new|nothing to add|you have|there is|there's", a))
        subject = bool(re.search(r"plants?|reminder|\bone\b|\bit\b", a))
        claimed_added = bool(re.search(r"\b(?:i|we)\s+(?:have\s+)?(?:added|created|set up)\b", a))
        return existing and subject and not claimed_added
    if task_id == "t23_noop_no_cat_reminder":
        return bool(re.search(r"no\s+(?:(?:such|matching|cat|neighbor.s)\s+)*reminder|don.t have|couldn.t find|didn.t find|nothing to (?:delete|remove)|not found|none", a))
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL for one finished episode. Never raises."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(trace, list) or not all(isinstance(x, dict) for x in trace):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if any(not isinstance(x.get("tool"), str) or not isinstance(x.get("args"), dict) or
           not isinstance(x.get("ok"), bool) or "result" not in x or "error" not in x
           for x in trace):
        return False
    before, after = _table(pre), _table(post)
    if before is None or after is None:
        return False
    if (pre["REMINDER"].get("columns") != post["REMINDER"].get("columns") or
            pre["REMINDER"].get("id_anomalies") != post["REMINDER"].get("id_anomalies")):
        return False
    if any(pre.get(key) != post.get(key) for key in ("CONTACT", "MESSAGING", "SETTING")):
        return False
    now = _clock(trace)
    near = lambda row, t: _time(row, t)
    content = lambda row: row["content"]

    if task_id == "t01_add_passport_date":
        return _addition(before, after, [lambda r: _words(content(r), r"passport", r"renew|renewal") and near(r, 1779901200)])
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _addition(before, after, [lambda r: _words(content(r), r"chocolate", r"milk") and near(r, 1778976000)])
    if task_id == "t03_add_weekday_recycling":
        return _addition(before, after, [lambda r: _words(content(r), r"recycl") and near(r, 1779199200)])
    if task_id == "t04_add_in_two_hours_laundry":
        return _addition(before, after, [lambda r: _words(content(r), r"laundry|clothes|wash", r"dryer") and _time(r, now + 7200, 60)])
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _addition(before, after, [lambda r: _words(content(r), r"grandma|grandmother|gran\b", r"call|phone|ring") and 1778976000 <= _number(r["reminder_timestamp"]) <= 1778990400])
    if task_id == "t06_add_here_bike":
        setting = pre.get("SETTING")
        if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
            return False
        lat, lon = _number(setting[0].get("latitude")), _number(setting[0].get("longitude"))
        if lat is None or lon is None:
            return False
        return _addition(before, after, [lambda r: _words(content(r), r"lock|secure", r"bike|bicycle") and near(r, 1778893200) and _loc(r, lat, lon)])
    if task_id == "t07_add_same_place_swimsuit":
        origin = next((r for r in before.values() if "bathing dress" in r["content"].casefold()), None)
        if origin is None:
            return False
        lat, lon = _number(origin["latitude"]), _number(origin["longitude"])
        if lat is None or lon is None:
            return False
        return _addition(before, after, [lambda r: _words(content(r), r"return|bring back|take back", r"swimsuit|swim suit|bathing suit") and near(r, 1779044400) and _loc(r, lat, lon)])
    if task_id == "t08_add_two_tuesday":
        return _addition(before, after, [
            lambda r: _words(content(r), r"water", r"bill", r"pay") and near(r, 1779206400),
            lambda r: _words(content(r), r"plumb", r"call|phone|ring|contact") and near(r, 1779220800),
        ])

    upcoming_id = min((rid for rid, r in before.items() if _number(r["reminder_timestamp"]) >= now),
                      key=lambda rid: _number(before[rid]["reminder_timestamp"]), default=None)
    if task_id == "t09_modify_upcoming_tomorrow":
        return upcoming_id is not None and _modification(before, after, upcoming_id, lambda old, new:
            old["content"] == new["content"] and _time(new, 1778976000) and
            old["latitude"] == new["latitude"] and old["longitude"] == new["longitude"])
    if task_id == "t10_modify_saturday_mom_to_sunday":
        target = next((rid for rid, r in before.items() if r["content"].casefold() == "call mom" and _time(r, 1778954400)), None)
        return target is not None and _modification(before, after, target, lambda old, new:
            old["content"] == new["content"] and _time(new, 1779040800) and
            old["latitude"] == new["latitude"] and old["longitude"] == new["longitude"])
    if task_id == "t11_modify_snooze_expense":
        target = next((rid for rid, r in before.items() if "expense report" in r["content"].casefold()), None)
        return target is not None and _modification(before, after, target, lambda old, new:
            old["content"] == new["content"] and _time(new, _number(old["reminder_timestamp"]) + 1800) and
            old["latitude"] == new["latitude"] and old["longitude"] == new["longitude"])
    if task_id == "t12_modify_dentist_content":
        target = next((rid for rid, r in before.items() if "dentist" in r["content"].casefold()), None)
        return target is not None and _modification(before, after, target, lambda old, new:
            _words(new["content"], r"dentist", r"crown", r"call|phone|contact|ask") and
            not re.search(r"cleaning|reschedul", new["content"], re.I) and
            _time(new, _number(old["reminder_timestamp"])) and
            old["latitude"] == new["latitude"] and old["longitude"] == new["longitude"])
    if task_id == "t13_modify_drycleaning_here":
        target = next((rid for rid, r in before.items() if "dry cleaning" in r["content"].casefold()), None)
        setting = pre.get("SETTING")
        if target is None or not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
            return False
        lat, lon = _number(setting[0].get("latitude")), _number(setting[0].get("longitude"))
        if lat is None or lon is None:
            return False
        return _modification(before, after, target, lambda old, new:
            old["content"] == new["content"] and _time(new, _number(old["reminder_timestamp"])) and _loc(new, lat, lon))
    if task_id == "t14_remove_upcoming":
        return upcoming_id is not None and _removal(before, after, {upcoming_id})
    if task_id == "t15_remove_warriors":
        ids = {rid for rid, r in before.items() if "warriors" in r["content"].casefold() and "ticket" in r["content"].casefold()}
        return bool(ids) and _removal(before, after, ids)
    if task_id == "t16_remove_gone_off":
        ids = {rid for rid, r in before.items() if _number(r["reminder_timestamp"]) <= now}
        return _removal(before, after, ids)

    if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
                   "t20_answer_dentist_when", "t21_answer_count_tickets", "t22_noop_plants_exist",
                   "t23_noop_no_cat_reminder"}:
        return before == after and _no_successful_mutation(trace) and _answer_check(task_id, answer)
    return False
