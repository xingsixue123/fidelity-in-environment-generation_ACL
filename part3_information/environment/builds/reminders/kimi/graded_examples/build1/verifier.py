from __future__ import annotations

import copy
import math
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


_ZONE = ZoneInfo("America/Los_Angeles")
_DEFAULT_NOW = 1778862600.0
_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
_UPDATE_FIELDS = ("content", "reminder_timestamp", "latitude", "longitude")
_MUTATORS = {"add_reminder", "modify_reminder", "remove_reminder"}
_ADD_TASKS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
}
_MODIFY_TASKS = {
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
}
_REMOVE_TASKS = {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}
_ANSWER_TASKS = {
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
}
_NOOP_TASKS = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}
_TASKS = _ADD_TASKS | _MODIFY_TASKS | _REMOVE_TASKS | _ANSWER_TASKS | _NOOP_TASKS
_MONTHS = {name: index for index, name in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1
)}
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30,
}


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if task_id not in _TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"
        now = _now(pre, trace)
        if task_id in _ADD_TASKS:
            passed = _verify_add(task_id, pre, post, trace, now)
        elif task_id in _MODIFY_TASKS:
            passed = _verify_modify(task_id, pre, post, trace, now)
        elif task_id in _REMOVE_TASKS:
            passed = _verify_remove(task_id, pre, post, trace, now)
        elif task_id in _ANSWER_TASKS:
            passed = _same(pre, post) and _verify_answer(task_id, pre, answer, now)
        else:
            passed = _same(pre, post) and not any(_successful_mutator(entry) for entry in trace)
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"


def _same(left, right):
    if isinstance(left, (int, float)) and not isinstance(left, bool) and isinstance(right, (int, float)) and not isinstance(right, bool):
        return math.isfinite(left) and math.isfinite(right) and math.isclose(left, right, rel_tol=0.0, abs_tol=1e-6)
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_same(a, b) for a, b in zip(left, right))
    return left == right


def _unordered_same(left, right):
    if len(left) != len(right):
        return False
    used = set()
    for item in left:
        for index, candidate in enumerate(right):
            if index not in used and _same(item, candidate):
                used.add(index)
                break
        else:
            return False
    return True


def _now(pre, trace):
    for entry in trace:
        if isinstance(entry, dict) and entry.get("tool") == "get_current_timestamp" and entry.get("ok") is True:
            value = entry.get("result")
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                return float(value)
    for key in ("current_timestamp", "CURRENT_TIMESTAMP", "now"):
        value = pre.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            return float(value)
    return _DEFAULT_NOW


def _local(timestamp):
    return datetime.fromtimestamp(float(timestamp), _ZONE)


def _at(day, hour, minute=0, second=0):
    return datetime(day.year, day.month, day.day, hour, minute, second, tzinfo=_ZONE).timestamp()


def _next_weekday(now, weekday):
    current = _local(now)
    days = (weekday - current.isoweekday()) % 7
    if days == 0:
        days = 7
    return current + timedelta(days=days)


def _reminder(state):
    value = state["REMINDER"]
    if not isinstance(value, dict) or not isinstance(value.get("seed"), dict) or not isinstance(value.get("new"), list):
        raise ValueError("invalid reminder state")
    return value


def _common_state(pre, post):
    if pre.keys() != post.keys():
        return False
    for key in pre:
        if key != "REMINDER" and not _same(pre[key], post[key]):
            return False
    before = _reminder(pre)
    after = _reminder(post)
    return before.get("columns") == after.get("columns") and before.get("id_anomalies", []) == after.get("id_anomalies", [])


def _canonical_row(row):
    if not isinstance(row, dict) or any(name not in row for name in _FIELDS):
        raise ValueError("invalid reminder row")
    return {name: copy.deepcopy(row[name]) for name in _FIELDS}


def _canonical_rows(rows):
    return [_canonical_row(row) for row in rows]


def _successful_mutator(entry):
    return isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") in _MUTATORS


def _simulate_new(trace, now):
    working = {}
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            continue
        reminder_id = entry.get("result") if tool == "add_reminder" else args.get("reminder_id")
        if tool == "add_reminder":
            if not isinstance(reminder_id, str) or not reminder_id or reminder_id in working:
                raise ValueError("invalid add trace")
            if not isinstance(args.get("content"), str) or not isinstance(args.get("reminder_timestamp"), (int, float)):
                raise ValueError("invalid add trace")
            working[reminder_id] = {
                "content": args["content"],
                "creation_timestamp": now,
                "reminder_timestamp": float(args["reminder_timestamp"]),
                "latitude": args.get("latitude"),
                "longitude": args.get("longitude"),
            }
        elif tool == "modify_reminder" and reminder_id in working:
            row = working[reminder_id]
            for name in _UPDATE_FIELDS:
                if name in args:
                    row[name] = args[name]
            row["creation_timestamp"] = now
        elif tool == "remove_reminder" and reminder_id in working:
            del working[reminder_id]
    return list(working.values())


def _normal(text):
    text = str(text).casefold().replace("’", "'")
    return " ".join(re.findall(r"[a-z0-9]+", text))


def _content_is(row, task_id):
    text = _normal(row["content"])
    if task_id == "t01_add_passport_date":
        return "passport" in text and "renew" in text
    if task_id == "t02_add_tomorrow_5pm_milk":
        return "chocolate" in text and "milk" in text
    if task_id == "t03_add_weekday_recycling":
        return "recycling" in text or "recycle" in text
    if task_id == "t04_add_in_two_hours_laundry":
        return ("laundry" in text or "washing" in text) and "dryer" in text
    if task_id == "t05_add_tomorrow_evening_grandma":
        return "grandma" in text and any(word in text for word in ("call", "phone", "contact"))
    if task_id == "t06_add_here_bike":
        return "bike" in text and any(word in text for word in ("lock", "secure"))
    if task_id == "t07_add_same_place_swimsuit":
        return ("swimsuit" in text or ("bathing" in text and "suit" in text)) and "return" in text
    return True


def _specifications(task_id, pre, now):
    current = _local(now)
    tomorrow = current + timedelta(days=1)
    no_location = (None, None)
    if task_id == "t01_add_passport_date":
        return [(None, _at(datetime(current.year, 5, 27), 10), no_location)]
    if task_id == "t02_add_tomorrow_5pm_milk":
        return [(None, _at(tomorrow, 17), no_location)]
    if task_id == "t03_add_weekday_recycling":
        return [(None, _at(_next_weekday(now, 2), 7), no_location)]
    if task_id == "t04_add_in_two_hours_laundry":
        return [(None, now + 7200, no_location)]
    if task_id == "t05_add_tomorrow_evening_grandma":
        return [(None, (_at(tomorrow, 18), _at(tomorrow, 21)), no_location)]
    if task_id == "t06_add_here_bike":
        setting = pre["SETTING"][0]
        return [(None, _at(current, 18), (setting["latitude"], setting["longitude"]))]
    if task_id == "t07_add_same_place_swimsuit":
        source = _find_rows(pre, lambda row: "bathing dress" in _normal(row["content"]))[0]
        location = (source[1]["latitude"], source[1]["longitude"])
        return [(None, _at(_next_weekday(now, 7), 12), location)]
    if task_id == "t08_add_two_tuesday":
        tuesday = _next_weekday(now, 2)
        return [("water", _at(tuesday, 9), no_location), ("plumber", _at(tuesday, 13), no_location)]
    raise ValueError("not an add task")


def _matches_spec(row, spec, task_id):
    special, expected_time, location = spec
    if special == "water":
        text = _normal(row["content"])
        content_ok = "water" in text and "bill" in text and "plumber" not in text
    elif special == "plumber":
        text = _normal(row["content"])
        content_ok = "plumber" in text and "water" not in text and any(word in text for word in ("call", "phone", "contact"))
    else:
        content_ok = _content_is(row, task_id)
    if not content_ok:
        return False
    actual_time = row["reminder_timestamp"]
    if isinstance(expected_time, tuple):
        if not expected_time[0] <= actual_time <= expected_time[1]:
            return False
    elif abs(actual_time - expected_time) >= 60:
        return False
    expected_latitude, expected_longitude = location
    if expected_latitude is None or expected_longitude is None:
        return row["latitude"] is None and row["longitude"] is None
    return (
        isinstance(row["latitude"], (int, float)) and isinstance(row["longitude"], (int, float))
        and math.isclose(row["latitude"], expected_latitude, rel_tol=0.0, abs_tol=1e-7)
        and math.isclose(row["longitude"], expected_longitude, rel_tol=0.0, abs_tol=1e-7)
    )


def _match_specs(rows, specs, task_id):
    if len(rows) != len(specs):
        return False
    used = set()
    def visit(index):
        if index == len(specs):
            return True
        for row_index, row in enumerate(rows):
            if row_index not in used and _matches_spec(row, specs[index], task_id):
                used.add(row_index)
                if visit(index + 1):
                    return True
                used.remove(row_index)
        return False
    return visit(0)


def _verify_add(task_id, pre, post, trace, now):
    if not _common_state(pre, post) or not _same(_reminder(pre)["seed"], _reminder(post)["seed"]):
        return False
    additions = _simulate_new(trace, now)
    expected_new = _canonical_rows(_reminder(pre)["new"]) + additions
    actual_new = _canonical_rows(_reminder(post)["new"])
    if not _unordered_same(expected_new, actual_new):
        return False
    return _match_specs(additions, _specifications(task_id, pre, now), task_id)


def _find_rows(state, predicate):
    rows = []
    for reminder_id, row in _reminder(state)["seed"].items():
        if predicate(row):
            rows.append((reminder_id, row))
    return rows


def _upcoming(pre, now):
    rows = _find_rows(pre, lambda row: row["reminder_timestamp"] >= now)
    return min(rows, key=lambda item: item[1]["reminder_timestamp"])[0]


def _target(task_id, pre, now):
    if task_id in {"t09_modify_upcoming_tomorrow", "t14_remove_upcoming"}:
        return _upcoming(pre, now)
    if task_id == "t10_modify_saturday_mom_to_sunday":
        rows = _find_rows(pre, lambda row: "call mom" in _normal(row["content"]) and _local(row["reminder_timestamp"]).isoweekday() == 6)
        return min(rows, key=lambda item: abs(item[1]["reminder_timestamp"] - now))[0]
    if task_id == "t11_modify_snooze_expense":
        return _find_rows(pre, lambda row: "expense report" in _normal(row["content"]))[0][0]
    if task_id in {"t12_modify_dentist_content", "t20_answer_dentist_when"}:
        return _find_rows(pre, lambda row: "dentist" in _normal(row["content"]))[0][0]
    if task_id == "t13_modify_drycleaning_here":
        return _find_rows(pre, lambda row: "dry cleaning" in _normal(row["content"]))[0][0]
    if task_id == "t15_remove_warriors":
        return _find_rows(pre, lambda row: "warriors" in _normal(row["content"]) and "ticket" in _normal(row["content"]))[0][0]
    raise ValueError("unknown target")


def _simulate_target(trace, target_id, original, now):
    row = copy.deepcopy(original)
    present = True
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True or not isinstance(entry.get("args"), dict):
            continue
        args = entry["args"]
        if args.get("reminder_id") != target_id:
            continue
        if entry.get("tool") == "modify_reminder" and present:
            for name in _UPDATE_FIELDS:
                if name in args:
                    row[name] = args[name]
            row["creation_timestamp"] = now
        elif entry.get("tool") == "remove_reminder":
            present = False
    return row if present else None


def _dentist_content_ok(content):
    text = _normal(content)
    if "crown" not in text or not any(word in text for word in ("call", "phone", "contact")):
        return False
    reduced = re.sub(r"\b(?:not|instead of|rather than|no longer|do not|don t)\b[^.;]*(?:cleaning|reschedul\w*)", "", text)
    return "cleaning" not in reduced and "reschedul" not in reduced


def _verify_modify(task_id, pre, post, trace, now):
    if not _common_state(pre, post):
        return False
    before = _reminder(pre)
    after = _reminder(post)
    if not _unordered_same(_canonical_rows(before["new"]), _canonical_rows(after["new"])):
        return False
    target_id = _target(task_id, pre, now)
    if target_id not in before["seed"] or target_id not in after["seed"]:
        return False
    if before["seed"].keys() != after["seed"].keys():
        return False
    for reminder_id in before["seed"]:
        if reminder_id != target_id and not _same(before["seed"][reminder_id], after["seed"][reminder_id]):
            return False
    original = before["seed"][target_id]
    actual = after["seed"][target_id]
    simulated = _simulate_target(trace, target_id, original, now)
    if simulated is None or not _same(simulated, actual) or not _same(actual["creation_timestamp"], now):
        return False
    if task_id == "t12_modify_dentist_content":
        if not _dentist_content_ok(actual["content"]):
            return False
    elif not _same(actual["content"], original["content"]):
        return False
    if task_id == "t09_modify_upcoming_tomorrow":
        expected = _at(_local(now) + timedelta(days=1), 17)
        if abs(actual["reminder_timestamp"] - expected) >= 60:
            return False
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        if abs(actual["reminder_timestamp"] - (original["reminder_timestamp"] + 86400)) >= 60:
            return False
    elif task_id == "t11_modify_snooze_expense":
        if abs(actual["reminder_timestamp"] - (original["reminder_timestamp"] + 1800)) >= 60:
            return False
    elif not _same(actual["reminder_timestamp"], original["reminder_timestamp"]):
        return False
    if task_id == "t13_modify_drycleaning_here":
        setting = pre["SETTING"][0]
        if not math.isclose(actual["latitude"], setting["latitude"], rel_tol=0.0, abs_tol=1e-7):
            return False
        if not math.isclose(actual["longitude"], setting["longitude"], rel_tol=0.0, abs_tol=1e-7):
            return False
    elif not _same(actual["latitude"], original["latitude"]) or not _same(actual["longitude"], original["longitude"]):
        return False
    return True


def _verify_remove(task_id, pre, post, trace, now):
    if not _common_state(pre, post):
        return False
    before = _reminder(pre)
    after = _reminder(post)
    if not _unordered_same(_canonical_rows(before["new"]), _canonical_rows(after["new"])):
        return False
    if task_id == "t16_remove_gone_off":
        targets = {reminder_id for reminder_id, row in before["seed"].items() if row["reminder_timestamp"] <= now}
    else:
        targets = {_target(task_id, pre, now)}
    expected_seed = {key: value for key, value in before["seed"].items() if key not in targets}
    if not _same(expected_seed, after["seed"]):
        return False
    removed = {
        entry.get("args", {}).get("reminder_id") for entry in trace
        if isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") == "remove_reminder" and isinstance(entry.get("args"), dict)
    }
    return targets <= removed


def _answer_times(text):
    text = text.casefold().replace(".", "")
    text = re.sub(r"\s+", " ", text)
    found = []
    pattern = r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?::(\d{2}))?\s*(am|pm)\b"
    for match in re.finditer(pattern, text):
        hour = _NUMBER_WORDS.get(match.group(1), int(match.group(1)) if match.group(1).isdigit() else 0)
        minute = int(match.group(2) or 0)
        hour = hour % 12 + (12 if match.group(3) == "pm" else 0)
        found.append((hour, minute))
    for match in re.finditer(r"\b(\d{1,2}):(\d{2})\b", text):
        found.append((int(match.group(1)), int(match.group(2))))
    word = r"(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    for match in re.finditer(rf"\b(half|quarter) past {word}\b", text):
        hour = _NUMBER_WORDS.get(match.group(2), int(match.group(2)) if match.group(2).isdigit() else 0)
        found.append((hour, 30 if match.group(1) == "half" else 15))
    for match in re.finditer(rf"\b{word}\s*(?:o'clock|in the morning|in morning)\b", text):
        value = match.group(1)
        hour = _NUMBER_WORDS.get(value, int(value) if value.isdigit() else 0)
        found.append((hour, 0))
    for match in re.finditer(rf"\b(?:at|@)\s*{word}(?=\s|$|[,.;)\]])", text):
        value = match.group(1)
        hour = _NUMBER_WORDS.get(value, int(value) if value.isdigit() else 0)
        found.append((hour, 0))
    return found


def _temporal_ok(text, weekdays, dates, times, require_time=False):
    normalized = _normal(text)
    relative_days = set(re.findall(r"\b(?:today|tomorrow|tonight)\b", normalized))
    if not relative_days <= weekdays:
        return False
    mentioned_weekdays = {day for day in _WEEKDAYS if re.search(rf"\b{day}\b", normalized)}
    if not mentioned_weekdays <= weekdays:
        return False
    for month, day in re.findall(rf"\b({'|'.join(_MONTHS)})\s+(\d{{1,2}})\b", normalized):
        if (_MONTHS[month], int(day)) not in dates:
            return False
    mentioned_times = _answer_times(text)
    if require_time and not mentioned_times:
        return False
    return all(value in times for value in mentioned_times)


def _other_reminder_mentioned(answer, pre, allowed_id):
    text = _normal(answer)
    for reminder_id, row in _reminder(pre)["seed"].items():
        if reminder_id == allowed_id:
            continue
        content = _normal(row["content"])
        if len(content) > 5 and content in text:
            return True
        distinctive = {
            "warriors": ("warriors",), "merrily": ("merrily",),
            "company sf": ("company", "sf"), "library": ("library",), "books": ("books",),
            "expense report": ("expense", "report"), "dry cleaning": ("dry", "cleaning"),
            "water the plants": ("water", "plants"), "call mom": ("call", "mom"),
            "pay rent": ("pay", "rent"), "car registration": ("car", "registration"),
        }
        for phrase, words in distinctive.items():
            if phrase in content and all(word in text for word in words):
                return True
    return False


def _verify_answer(task_id, pre, answer, now):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _normal(answer)
    current = _local(now)
    yesterday = current - timedelta(days=1)
    if task_id == "t21_answer_count_tickets":
        count = sum("ticket" in _normal(row["content"]) for row in _reminder(pre)["seed"].values())
        values = [int(value) for value in re.findall(r"\b\d+\b", text)]
        values.extend(_NUMBER_WORDS[word] for word in re.findall(rf"\b({'|'.join(_NUMBER_WORDS)})\b", text))
        return bool(values) and all(value == count for value in values)
    if task_id == "t17_answer_upcoming":
        target_id = _upcoming(pre, now)
        if re.search(r"\b(?:no|none|nothing)\b.{0,25}\breminder", text):
            return False
        content_ok = "bathing" in text and "dress" in text
        temporal_ok = _temporal_ok(answer, {"friday", "today"}, {(5, 15)}, {(10, 30), (8, 30)})
    elif task_id == "t18_answer_created_yesterday":
        rows = _find_rows(pre, lambda row: _local(row["creation_timestamp"]).date() == yesterday.date())
        if len(rows) != 1:
            return False
        target_id = rows[0][0]
        content_ok = "merrily" in text or all(word in text for word in ("buy", "tickets", "next", "week"))
        temporal_ok = _temporal_ok(answer, {"thursday", "friday"}, {(5, 14), (5, 15)}, {(9, 29), (9, 30)})
    elif task_id == "t19_answer_due_yesterday":
        rows = _find_rows(pre, lambda row: _local(row["reminder_timestamp"]).date() == yesterday.date())
        if len(rows) != 1:
            return False
        target_id = rows[0][0]
        content_ok = "company" in text and "sf" in text
        temporal_ok = _temporal_ok(answer, {"tuesday", "thursday"}, {(5, 12), (5, 14)}, {(9, 30)})
    else:
        target_id = _target(task_id, pre, now)
        content_ok = True
        temporal_ok = _temporal_ok(answer, {"monday"}, {(5, 18)}, {(9, 0)}, require_time=True)
        if not any(re.search(rf"\b{day}\b", text) for day in ("monday",)) and not re.search(r"\bmay 18\b", text):
            temporal_ok = False
    return content_ok and temporal_ok and not _other_reminder_mentioned(answer, pre, target_id)
