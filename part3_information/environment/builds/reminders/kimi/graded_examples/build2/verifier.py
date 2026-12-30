from __future__ import annotations

import json
import math
import re
from collections import Counter


NOW = 1778862600.0
TIME_TOLERANCE = 60.0
LOCATION_TOLERANCE = 1e-6
TASK_IDS = frozenset({
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday", "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
})


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _close(actual, expected, tolerance=TIME_TOLERANCE):
    return _number(actual) and abs(actual - expected) <= tolerance


def _canonical(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _added_rows(pre, post):
    before = list(pre.get("new", []))
    after = list(post.get("new", []))
    existing = Counter(_canonical(row) for row in before)
    additions = []
    for row in after:
        key = _canonical(row)
        if existing[key]:
            existing[key] -= 1
        else:
            additions.append(row)
    if any(existing.values()):
        return None
    return additions


def _reminder_parts(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    if set(pre) != set(post):
        return None
    if any(pre[key] != post[key] for key in pre if key != "REMINDER"):
        return None
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict) or set(before) != set(after):
        return None
    if before.get("columns") != after.get("columns") or before.get("id_anomalies") != after.get("id_anomalies"):
        return None
    if not isinstance(before.get("seed"), dict) or not isinstance(after.get("seed"), dict):
        return None
    if not isinstance(before.get("new"), list) or not isinstance(after.get("new"), list):
        return None
    return before, after


def _now(pre):
    timestamps = [
        row.get("creation_timestamp") for row in pre.get("MESSAGING", [])
        if isinstance(row, dict) and _number(row.get("creation_timestamp"))
    ]
    return float(math.ceil(max(timestamps) / 300) * 300) if timestamps else NOW


def _text(row):
    return row.get("content", "").casefold() if isinstance(row, dict) and isinstance(row.get("content"), str) else ""


def _has(row, *terms):
    text = _text(row)
    return all(any(term in text for term in group) if isinstance(group, tuple) else group in text for group in terms)


def _valid_new_row(row, now, timestamp, predicate, location=None):
    if not isinstance(row, dict) or set(row) != {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}:
        return False
    if not _close(row["creation_timestamp"], now) or not _close(row["reminder_timestamp"], timestamp):
        return False
    if not predicate(row):
        return False
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return (
        _number(row["latitude"]) and _number(row["longitude"])
        and abs(row["latitude"] - location[0]) <= LOCATION_TOLERANCE
        and abs(row["longitude"] - location[1]) <= LOCATION_TOLERANCE
    )


def _check_add(pre, post, specifications):
    parts = _reminder_parts(pre, post)
    if parts is None:
        return False
    before, after = parts
    if before["seed"] != after["seed"]:
        return False
    additions = _added_rows(before, after)
    if additions is None or len(additions) != len(specifications):
        return False
    unused = list(range(len(additions)))
    for timestamp, predicate, location in specifications:
        found = None
        for index in unused:
            if _valid_new_row(additions[index], _now(pre), timestamp, predicate, location):
                found = index
                break
        if found is None:
            return False
        unused.remove(found)
    return not unused


def _check_modify(pre, post, reminder_id, timestamp=None, content=None, location=None):
    parts = _reminder_parts(pre, post)
    if parts is None:
        return False
    before, after = parts
    if before["new"] != after["new"] or reminder_id not in before["seed"] or reminder_id not in after["seed"]:
        return False
    if set(before["seed"]) != set(after["seed"]):
        return False
    if any(before["seed"][key] != after["seed"][key] for key in before["seed"] if key != reminder_id):
        return False
    original = before["seed"][reminder_id]
    changed = after["seed"][reminder_id]
    if not isinstance(original, dict) or not isinstance(changed, dict) or set(original) != set(changed):
        return False
    if not _close(changed.get("creation_timestamp"), _now(pre)):
        return False
    for field in original:
        if field == "creation_timestamp":
            continue
        if field == "reminder_timestamp" and timestamp is not None:
            if not _close(changed.get(field), timestamp):
                return False
        elif field == "content" and content is not None:
            if not content(changed):
                return False
        elif field in ("latitude", "longitude") and location is not None:
            index = 0 if field == "latitude" else 1
            if not _number(changed.get(field)) or abs(changed[field] - location[index]) > LOCATION_TOLERANCE:
                return False
        elif changed.get(field) != original.get(field):
            return False
    return True


def _check_remove(pre, post, removed_ids):
    parts = _reminder_parts(pre, post)
    if parts is None:
        return False
    before, after = parts
    if before["new"] != after["new"] or not set(removed_ids).issubset(before["seed"]):
        return False
    expected = {key: value for key, value in before["seed"].items() if key not in removed_ids}
    return after["seed"] == expected


def _times(answer):
    found = []
    spans = []
    pattern = r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)"
    for match in re.finditer(pattern, answer, re.I):
        hour = int(match.group(1)) % 12
        if match.group(3).lower().startswith("p"):
            hour += 12
        found.append(hour * 60 + int(match.group(2) or 0))
        spans.append(match.span())
    for match in re.finditer(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?", answer):
        if not any(start <= match.start() < end for start, end in spans):
            found.append(int(match.group(1)) * 60 + int(match.group(2)))
    return found


def _weekdays(answer):
    return set(re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", answer.casefold()))


def _may_days(answer):
    return {int(value) for value in re.findall(r"\bmay\s+(\d{1,2})(?:st|nd|rd|th)?\b", answer, re.I)}


def _has_nine_am(answer):
    text = answer.casefold().replace(".", "")
    if re.search(r"\b(?:0?9:00|9|nine)\s*(?::00)?\s*(?:am|in the morning)\b", text):
        return True
    return bool(re.search(r"\b(?:0?9:00)(?::00)?\b", text) and not re.search(r"\b0?9:00(?::00)?\s*pm\b", text))


def _answer_upcoming(answer):
    text = answer.casefold()
    if re.search(r"\b(?:no|none|without)\s+(?:\w+\s+){0,2}upcoming\b|don'?t have any upcoming", text):
        return False
    if "bathing" not in text or "dress" not in text:
        return False
    if _weekdays(answer) - {"friday"} or _may_days(answer) - {15}:
        return False
    times = _times(answer)
    return set(times) <= {630, 510}


def _answer_created_yesterday(answer):
    text = answer.casefold()
    if "merrily" not in text or "ticket" not in text:
        return False
    if _weekdays(answer) - {"thursday", "friday"} or _may_days(answer) - {14, 15}:
        return False
    times = _times(answer)
    return set(times) <= {569}


def _answer_due_yesterday(answer):
    text = answer.casefold()
    if "company" not in text or "ticket" not in text:
        return False
    if any(word in text for word in ("warriors", "merrily", "library", "return your books", "return the books")):
        return False
    if _weekdays(answer) - {"tuesday", "thursday"} or _may_days(answer) - {12, 14}:
        return False
    times = _times(answer)
    return set(times) <= {570}


def _answer_dentist_when(answer):
    text = answer.casefold()
    has_day = "monday" in text or bool(re.search(r"\bmay\s+18(?:th)?\b|2026[-/]0?5[-/]18", text))
    if _weekdays(answer) - {"monday"} or _may_days(answer) - {18}:
        return False
    return has_day and _has_nine_am(answer)


def _answer_ticket_count(answer):
    text = answer.casefold()
    if not re.search(r"\b(?:3|three)\b", text):
        return False
    return not re.search(r"\b(?:not|isn'?t|aren'?t)\s+(?:exactly\s+)?(?:3|three)\b", text)


def _verify(task_id, pre, post, trace, answer):
    del trace
    if task_id not in TASK_IDS:
        return False
    if task_id.startswith("t01_"):
        return _check_add(pre, post, [(1779901200.0, lambda row: _has(row, "passport", ("renew", "renewal")), None)])
    if task_id.startswith("t02_"):
        predicate = lambda row: bool(re.search(r"\bchocolate[\s-]+(?:flavou?red[\s-]+)?milk\b", _text(row)))
        return _check_add(pre, post, [(1778976000.0, predicate, None)])
    if task_id.startswith("t03_"):
        return _check_add(pre, post, [(1779199200.0, lambda row: _has(row, "recycl"), None)])
    if task_id.startswith("t04_"):
        return _check_add(pre, post, [(_now(pre) + 7200, lambda row: _has(row, "laundry", "dryer"), None)])
    if task_id.startswith("t05_"):
        return _check_add(pre, post, [(1778983200.0, lambda row: _has(row, "grandma", ("call", "phone")), None)])
    if task_id.startswith("t06_"):
        setting = pre.get("SETTING", [{}])[0]
        location = (setting.get("latitude"), setting.get("longitude"))
        if not all(_number(value) for value in location):
            return False
        return _check_add(pre, post, [(1778893200.0, lambda row: _has(row, "bike", "lock"), location)])
    if task_id.startswith("t07_"):
        source = pre.get("REMINDER", {}).get("seed", {}).get("54f20be9-eac3-5e76-8e57-724e48d3d477", {})
        location = (source.get("latitude"), source.get("longitude"))
        if not all(_number(value) for value in location):
            return False
        predicate = lambda row: _has(row, "return") and bool(re.search(r"\b(?:swimsuit|swim suit|bathing suit|bathing dress)\b", _text(row)))
        return _check_add(pre, post, [(1779044400.0, predicate, location)])
    if task_id.startswith("t08_"):
        return _check_add(pre, post, [
            (1779206400.0, lambda row: _has(row, "water", "bill") and "plumber" not in _text(row), None),
            (1779220800.0, lambda row: _has(row, "plumber") and not _has(row, "water", "bill"), None),
        ])
    if task_id.startswith("t09_"):
        return _check_modify(pre, post, "54f20be9-eac3-5e76-8e57-724e48d3d477", timestamp=1778976000.0)
    if task_id.startswith("t10_"):
        return _check_modify(pre, post, "fc00981c-b277-521a-87b8-99f7e61894f0", timestamp=1779040800.0)
    if task_id.startswith("t11_"):
        return _check_modify(pre, post, "e32f677b-edd6-5ce5-99ff-f02b434dafb7", timestamp=1778887800.0)
    if task_id.startswith("t12_"):
        def dentist_content(row):
            text = _text(row)
            if "crown" not in text or not any(word in text for word in ("call", "phone", "contact")):
                return False
            if not any(word in text for word in ("cleaning", "reschedul")):
                return True
            return any(phrase in text for phrase in ("not ", "n't", "instead", "rather than", "no longer"))
        return _check_modify(pre, post, "cbdfbe44-36f3-5f24-8625-1ae3043bca4e", content=dentist_content)
    if task_id.startswith("t13_"):
        setting = pre.get("SETTING", [{}])[0]
        location = (setting.get("latitude"), setting.get("longitude"))
        if not all(_number(value) for value in location):
            return False
        return _check_modify(pre, post, "5c43aa33-07a9-5554-a147-c446d7330c7a", location=location)
    if task_id.startswith("t14_"):
        return _check_remove(pre, post, {"54f20be9-eac3-5e76-8e57-724e48d3d477"})
    if task_id.startswith("t15_"):
        return _check_remove(pre, post, {"815135de-edc2-594e-a160-165c92cfa089"})
    if task_id.startswith("t16_"):
        now = _now(pre)
        removed = {key for key, row in pre.get("REMINDER", {}).get("seed", {}).items() if _number(row.get("reminder_timestamp")) and row["reminder_timestamp"] <= now}
        return _check_remove(pre, post, removed)
    if task_id.startswith("t22_") or task_id.startswith("t23_"):
        return pre == post

    if pre != post:
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    if task_id.startswith("t17_"):
        return _answer_upcoming(answer)
    if task_id.startswith("t18_"):
        return _answer_created_yesterday(answer)
    if task_id.startswith("t19_"):
        return _answer_due_yesterday(answer)
    if task_id.startswith("t20_"):
        return _answer_dentist_when(answer)
    if task_id.startswith("t21_"):
        return _answer_ticket_count(answer)
    return False


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
