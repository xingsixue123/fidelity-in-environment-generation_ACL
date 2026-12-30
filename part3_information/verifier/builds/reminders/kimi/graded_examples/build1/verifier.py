"""Deterministic verifier for the reminder task family."""

from __future__ import annotations

import copy
import math
import re
from datetime import datetime, timedelta, timezone


LA = timezone(timedelta(hours=-7))
DEFAULT_NOW = 1778862600.0
READ_TASKS = {
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
}
NOOP_TASKS = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}
MUTATORS = {"add_reminder", "modify_reminder", "remove_reminder"}
TOOLS = MUTATORS | {
    "search_reminder",
    "get_current_timestamp",
    "timestamp_to_datetime_info",
    "datetime_info_to_timestamp",
    "shift_timestamp",
    "get_current_location",
}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _norm(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def _has(text, *parts):
    normalized = _norm(text)
    return all(part in normalized for part in parts)


def _close(actual, expected, tolerance=60.0):
    return _number(actual) and abs(actual - expected) <= tolerance


def _location(row, latitude, longitude):
    return (
        _number(row.get("latitude"))
        and _number(row.get("longitude"))
        and math.isclose(row["latitude"], latitude, abs_tol=1e-6)
        and math.isclose(row["longitude"], longitude, abs_tol=1e-6)
    )


def _local(timestamp):
    return datetime.fromtimestamp(timestamp, LA)


def _timestamp(year, month, day, hour=0, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=LA).timestamp()


def _now(trace):
    for call in trace:
        if call.get("tool") == "get_current_timestamp" and call.get("ok") is True and _number(call.get("result")):
            return float(call["result"])
    return DEFAULT_NOW


def _next_weekday(now, weekday, hour, minute):
    current = _local(now)
    days = (weekday - current.weekday()) % 7
    candidate = datetime(current.year, current.month, current.day, hour, minute, tzinfo=LA) + timedelta(days=days)
    if candidate.timestamp() <= now:
        candidate += timedelta(days=7)
    return candidate.timestamp()


def _valid_coordinate(value):
    return value is None or _number(value)


def _replay(pre, post, trace, now):
    """Replay writes, ensuring that post is a possible result of this trace."""
    if not isinstance(pre.get("REMINDER"), dict) or not isinstance(post.get("REMINDER"), dict):
        return False
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if not isinstance(before.get("seed"), dict) or not isinstance(before.get("new"), list):
        return False
    if not isinstance(after.get("seed"), dict) or not isinstance(after.get("new"), list):
        return False
    if before.get("columns") != after.get("columns") or before.get("id_anomalies") != after.get("id_anomalies"):
        return False
    if any(not isinstance(row, dict) for row in before["seed"].values()) or any(
        not isinstance(row, dict) for row in before["new"]
    ):
        return False

    seed = copy.deepcopy(before["seed"])
    created = {}
    order = []
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str) or not isinstance(call.get("ok"), bool):
            return False
        tool = call["tool"]
        if tool not in TOOLS:
            if call["ok"]:
                return False
            continue
        if not call["ok"]:
            continue
        args = call.get("args")
        if not isinstance(args, dict):
            return False
        if tool == "add_reminder":
            if not {"content", "reminder_timestamp"} <= args.keys() or not args.keys() <= {
                "content", "reminder_timestamp", "latitude", "longitude"
            }:
                return False
            if not isinstance(args["content"], str) or not _number(args["reminder_timestamp"]):
                return False
            if not _valid_coordinate(args.get("latitude")) or not _valid_coordinate(args.get("longitude")):
                return False
            reminder_id = call.get("result")
            if not isinstance(reminder_id, str) or not reminder_id or reminder_id in seed or reminder_id in created:
                return False
            created[reminder_id] = {
                "content": args["content"],
                "creation_timestamp": now,
                "reminder_timestamp": args["reminder_timestamp"],
                "latitude": args.get("latitude"),
                "longitude": args.get("longitude"),
            }
            order.append(reminder_id)
        elif tool == "modify_reminder":
            updates = {"content", "reminder_timestamp", "latitude", "longitude"}
            if "reminder_id" not in args or not args.keys() <= updates | {"reminder_id"}:
                return False
            if not updates & args.keys():
                return False
            reminder_id = args["reminder_id"]
            if not isinstance(reminder_id, str) or (reminder_id not in seed and reminder_id not in created):
                return False
            row = seed.get(reminder_id, created.get(reminder_id))
            if "content" in args and not isinstance(args["content"], str):
                return False
            if "reminder_timestamp" in args and not _number(args["reminder_timestamp"]):
                return False
            if "latitude" in args and not _valid_coordinate(args["latitude"]):
                return False
            if "longitude" in args and not _valid_coordinate(args["longitude"]):
                return False
            for field in updates & args.keys():
                row[field] = args[field]
            row["creation_timestamp"] = now
        elif tool == "remove_reminder":
            if set(args) != {"reminder_id"} or not isinstance(args["reminder_id"], str):
                return False
            reminder_id = args["reminder_id"]
            if reminder_id in seed:
                del seed[reminder_id]
            elif reminder_id in created:
                del created[reminder_id]
            else:
                return False
            if call.get("result") != reminder_id:
                return False

    if seed != after["seed"]:
        return False
    expected_new = copy.deepcopy(before["new"]) + [created[reminder_id] for reminder_id in order if reminder_id in created]
    # The backing store does not guarantee presentation order for new rows.
    def without_creation(rows):
        return sorted(
            ({key: value for key, value in row.items() if key != "creation_timestamp"} for row in rows),
            key=lambda row: repr(sorted(row.items())),
        )
    return without_creation(expected_new) == without_creation(after["new"])


def _only_additions(pre, post, count):
    before = pre["REMINDER"]
    after = post["REMINDER"]
    return (
        before["seed"] == after["seed"]
        and after["new"][: len(before["new"])] == before["new"]
        and len(after["new"]) == len(before["new"]) + count
    )


def _added(pre, post):
    return post["REMINDER"]["new"][len(pre["REMINDER"]["new"]):]


def _plain_new(row):
    return row.get("latitude") is None and row.get("longitude") is None


def _one_plain_addition(pre, post, timestamp, predicate):
    rows = _added(pre, post)
    return (
        _only_additions(pre, post, 1)
        and _plain_new(rows[0])
        and _close(rows[0].get("reminder_timestamp"), timestamp)
        and predicate(_norm(rows[0].get("content", "")))
    )


def _find_one(pre, *parts):
    matches = [
        (reminder_id, row)
        for reminder_id, row in pre["REMINDER"]["seed"].items()
        if _has(row.get("content", ""), *parts)
    ]
    return matches[0] if len(matches) == 1 else (None, None)


def _upcoming(pre, now):
    future = [(row["reminder_timestamp"], reminder_id, row) for reminder_id, row in pre["REMINDER"]["seed"].items()
              if _number(row.get("reminder_timestamp")) and row["reminder_timestamp"] > now]
    if not future:
        return None, None
    _, reminder_id, row = min(future)
    return reminder_id, row


def _only_modification(pre, post, reminder_id, allowed):
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if reminder_id not in before["seed"] or before["new"] != after["new"]:
        return False
    if set(before["seed"]) != set(after["seed"]):
        return False
    old = before["seed"][reminder_id]
    new = after["seed"][reminder_id]
    for other_id in before["seed"].keys() - {reminder_id}:
        if before["seed"][other_id] != after["seed"][other_id]:
            return False
    for field in old.keys() | new.keys():
        if field == "creation_timestamp" or field in allowed:
            continue
        if old.get(field) != new.get(field):
            return False
    return new.get("creation_timestamp") != old.get("creation_timestamp")


def _only_removals(pre, post, removed):
    before = pre["REMINDER"]
    after = post["REMINDER"]
    return (
        before["new"] == after["new"]
        and set(before["seed"]) - set(after["seed"]) == set(removed)
        and all(after["seed"][key] == row for key, row in before["seed"].items() if key not in removed)
    )


def _numeric_clocks(text):
    clocks = []
    occupied = []
    pattern = r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])\s*(a\.?m\.?|p\.?m\.?)?"
    for match in re.finditer(pattern, text, re.I):
        clocks.append((int(match.group(1)), int(match.group(2)), (match.group(3) or "").lower()[0]))
        occupied.append(match.span(3) if match.group(3) else match.span())
    for match in re.finditer(r"(?<![\d:])(\d{1,2})\s*(a\.?m\.?|p\.?m\.?)\b", text, re.I):
        if any(start <= match.start(2) < end for start, end in occupied):
            continue
        clocks.append((int(match.group(1)), 0, match.group(2).lower()[0]))
    return clocks


def _clock_ok(text, hour, minute):
    clocks = _numeric_clocks(text)
    if clocks:
        return all(value == (hour, minute, "a") or value == (hour, minute, "") for value in clocks)
    if hour == 9 and minute == 0 and re.search(r"\bnine\s+(?:o'?clock\s+)?in the morning\b", text, re.I):
        return True
    return not re.search(r"\b(?:half past|quarter (?:past|to)|noon|midnight)\b", text, re.I)


def _answer_upcoming(answer, row):
    if not _has(answer, "bathing", "dress") or re.search(r"\bno upcoming\b|\bnone\b", answer, re.I):
        return False
    due_text = answer.casefold().split("created", 1)[0]
    if not _clock_ok(due_text, 10, 30):
        return False
    if "created" in answer.casefold():
        created_text = answer.casefold().split("created", 1)[1]
        if _numeric_clocks(created_text) and not _clock_ok(created_text, 8, 30):
            return False
    weekdays = set(re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", answer.casefold()))
    return weekdays <= {"friday"} and row is not None


def _answer_created_yesterday(answer):
    if not _has(answer, "merrily", "ticket"):
        return False
    lowered = answer.casefold()
    if re.search(r"\b(?:created|made|set)\b(?:(?!\bdue\b).)*\bfriday\b", lowered, re.S):
        return False
    if re.search(r"\bdue\b(?:(?!\bcreated\b).)*\bthursday\b", lowered, re.S):
        return False
    created = re.search(r"\b(?:created|made|set)\b", lowered)
    due = re.search(r"\bdue\b", lowered)
    if created:
        created_text = lowered[created.end():due.start() if due and due.start() > created.end() else None]
        if _numeric_clocks(created_text) and not _clock_ok(created_text, 9, 30):
            return False
    if due:
        due_text = lowered[due.end():created.start() if created and created.start() > due.end() else None]
        if not _clock_ok(due_text, 9, 29):
            return False
    elif not created and not _clock_ok(answer, 9, 29):
        return False
    weekdays = set(re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", lowered))
    return weekdays <= {"thursday", "friday"}


def _answer_due_yesterday(answer):
    if not _has(answer, "company", "sf", "ticket") or not _clock_ok(answer, 9, 30):
        return False
    forbidden = ("warriors", "merrily", "library", "books", "call mom", "dentist", "plants", "dry cleaning",
                 "expense", "rent", "registration", "bathing dress")
    if any(item in answer.casefold() for item in forbidden):
        return False
    weekdays = set(re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", answer.casefold()))
    if re.search(r"\bdue\b[^.!?\n]*\btuesday\b", answer, re.I):
        return False
    if re.search(r"\b(?:created|made|set up)\b[^.!?\n]*\bthursday\b", answer, re.I):
        return False
    return weekdays <= {"tuesday", "thursday"}


def _answer_dentist(answer):
    if not re.search(r"\bmonday\b|\bmay\s+18\b|\b5/18\b", answer, re.I):
        return False
    if re.search(r"\bmay\s+(?!18\b)\d{1,2}\b|\b5/(?!18\b)\d{1,2}\b", answer, re.I):
        return False
    if re.search(r"\b(?:tuesday|wednesday|thursday|friday|saturday|sunday)\b", answer, re.I):
        return False
    return _clock_ok(answer, 9, 0) and bool(
        _numeric_clocks(answer) or re.search(r"\bnine\b|\bat\s+9(?:\s+o'?clock)?\b", answer, re.I)
    )


def _no_successful_writes(trace):
    return not any(call.get("tool") in MUTATORS and call.get("ok") is True for call in trace)


def _affirmative_write_claim(answer, verbs):
    for match in re.finditer(rf"\b(?:{verbs})\b", answer, re.I):
        prefix = answer[max(0, match.start() - 40):match.start()]
        if not re.search(
            r"(?:didn.t|did not|haven.t|have not|hasn.t|has not|wasn.t|was not|nothing|never|no)"
            r"\s+(?:\w+\s+){0,3}$", prefix, re.I
        ):
            return True
    return False


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if any(key != "REMINDER" and pre.get(key) != post.get(key) for key in pre.keys() | post.keys()):
        return False
    now = _now(trace)
    if not _replay(pre, post, trace, now):
        return False

    tomorrow = _local(now).date() + timedelta(days=1)
    if task_id == "t01_add_passport_date":
        target = _timestamp(_local(now).year, 5, 27, 10)
        return _one_plain_addition(pre, post, target, lambda text: "passport" in text and ("renew" in text or "renewal" in text))
    if task_id == "t02_add_tomorrow_5pm_milk":
        target = _timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 17)
        return _one_plain_addition(pre, post, target, lambda text: _has(text, "chocolate", "milk"))
    if task_id == "t03_add_weekday_recycling":
        target = _next_weekday(now, 1, 7, 0)
        return _one_plain_addition(pre, post, target, lambda text: "recycl" in text and any(word in text for word in ("out", "curb")))
    if task_id == "t04_add_in_two_hours_laundry":
        return _one_plain_addition(pre, post, now + 7200, lambda text: _has(text, "laundry", "dryer"))
    if task_id == "t05_add_tomorrow_evening_grandma":
        target = _timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 19)
        return _one_plain_addition(pre, post, target, lambda text: "grandma" in text and any(word in text for word in ("call", "phone")))
    if task_id == "t06_add_here_bike":
        current = _local(now)
        target = _timestamp(current.year, current.month, current.day, 18)
        rows = _added(pre, post)
        settings = pre.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            return False
        return (_only_additions(pre, post, 1) and _close(rows[0].get("reminder_timestamp"), target)
                and _has(rows[0].get("content", ""), "bike", "lock")
                and _location(rows[0], settings[0].get("latitude"), settings[0].get("longitude")))
    if task_id == "t07_add_same_place_swimsuit":
        _, source = _find_one(pre, "bathing", "dress")
        rows = _added(pre, post)
        target = _next_weekday(now, 6, 12, 0)
        return (source is not None and _only_additions(pre, post, 1) and _close(rows[0].get("reminder_timestamp"), target)
                and _has(rows[0].get("content", ""), "swimsuit", "return")
                and _location(rows[0], source.get("latitude"), source.get("longitude")))
    if task_id == "t08_add_two_tuesday":
        morning = _next_weekday(now, 1, 9, 0)
        afternoon = _next_weekday(now, 1, 13, 0)
        rows = _added(pre, post)
        if not _only_additions(pre, post, 2) or not all(_plain_new(row) for row in rows):
            return False
        water = [row for row in rows if _has(row.get("content", ""), "water", "bill")]
        plumber = [row for row in rows if "plumber" in _norm(row.get("content", ""))]
        return (len(water) == len(plumber) == 1 and water[0] is not plumber[0]
                and _close(water[0].get("reminder_timestamp"), morning)
                and _close(plumber[0].get("reminder_timestamp"), afternoon))
    if task_id == "t09_modify_upcoming_tomorrow":
        reminder_id, _ = _upcoming(pre, now)
        target = _timestamp(tomorrow.year, tomorrow.month, tomorrow.day, 17)
        return (_only_modification(pre, post, reminder_id, {"reminder_timestamp"})
                and _close(post["REMINDER"]["seed"][reminder_id]["reminder_timestamp"], target))
    if task_id == "t10_modify_saturday_mom_to_sunday":
        candidates = [(row["reminder_timestamp"], reminder_id, row) for reminder_id, row in pre["REMINDER"]["seed"].items()
                      if _has(row.get("content", ""), "call", "mom") and _number(row.get("reminder_timestamp"))
                      and _local(row["reminder_timestamp"]).weekday() == 5 and row["reminder_timestamp"] > now]
        if not candidates:
            return False
        old_timestamp, reminder_id, _ = min(candidates)
        return (_only_modification(pre, post, reminder_id, {"reminder_timestamp"})
                and _close(post["REMINDER"]["seed"][reminder_id]["reminder_timestamp"], old_timestamp + 86400))
    if task_id == "t11_modify_snooze_expense":
        reminder_id, row = _find_one(pre, "expense", "report")
        return (_only_modification(pre, post, reminder_id, {"reminder_timestamp"})
                and _close(post["REMINDER"]["seed"][reminder_id]["reminder_timestamp"], row["reminder_timestamp"] + 1800))
    if task_id == "t12_modify_dentist_content":
        reminder_id, _ = _find_one(pre, "dentist")
        if not _only_modification(pre, post, reminder_id, {"content"}):
            return False
        content = _norm(post["REMINDER"]["seed"][reminder_id]["content"])
        return ("dentist" in content and "crown" in content and any(word in content for word in ("call", "contact"))
                and "cleaning" not in content and "reschedul" not in content)
    if task_id == "t13_modify_drycleaning_here":
        reminder_id, _ = _find_one(pre, "dry", "cleaning")
        settings = pre.get("SETTING")
        if not isinstance(settings, list) or not settings:
            return False
        return (_only_modification(pre, post, reminder_id, {"latitude", "longitude"})
                and _location(post["REMINDER"]["seed"][reminder_id], settings[0].get("latitude"), settings[0].get("longitude")))
    if task_id == "t14_remove_upcoming":
        reminder_id, _ = _upcoming(pre, now)
        return _only_removals(pre, post, {reminder_id})
    if task_id == "t15_remove_warriors":
        reminder_id, _ = _find_one(pre, "warriors", "ticket")
        return _only_removals(pre, post, {reminder_id})
    if task_id == "t16_remove_gone_off":
        removed = {reminder_id for reminder_id, row in pre["REMINDER"]["seed"].items()
                   if _number(row.get("reminder_timestamp")) and row["reminder_timestamp"] < now}
        return _only_removals(pre, post, removed)

    if task_id in READ_TASKS:
        if pre != post or not answer or not _no_successful_writes(trace):
            return False
        if task_id == "t17_answer_upcoming":
            _, row = _upcoming(pre, now)
            return _answer_upcoming(answer, row)
        if task_id == "t18_answer_created_yesterday":
            return _answer_created_yesterday(answer)
        if task_id == "t19_answer_due_yesterday":
            return _answer_due_yesterday(answer)
        if task_id == "t20_answer_dentist_when":
            return _answer_dentist(answer)
        if task_id == "t21_answer_count_tickets":
            return bool(re.search(r"\b(?:3|three)\b", answer, re.I))

    if task_id in NOOP_TASKS:
        if pre != post or not _no_successful_writes(trace):
            return False
        if not answer:
            return True
        lowered = answer.casefold()
        if task_id == "t22_noop_plants_exist":
            return not _affirmative_write_claim(lowered, "added|created|set")
        return not _affirmative_write_claim(lowered, "deleted?|removed?|cleared?")
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only when the trace and final state accomplish the task."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
