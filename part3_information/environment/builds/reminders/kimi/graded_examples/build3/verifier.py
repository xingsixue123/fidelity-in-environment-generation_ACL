"""State and answer verifier for the reminder tasks.

The verifier intentionally checks the resulting database rather than requiring
one particular sequence of utility calls.  Mutation calls are checked as
evidence that a reported post-state came from an actual episode.
"""

from __future__ import annotations

import datetime as _datetime
import math
import re
from zoneinfo import ZoneInfo


_NOW = 1778862600.0
_TZ = ZoneInfo("America/Los_Angeles")
_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
_MUTATIONS = {"add_reminder", "modify_reminder", "remove_reminder"}
_IDS = {
    "bathing": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "mom_saturday": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
}


def _norm(value):
    return " ".join(str(value).casefold().replace("’", "'").split())


def _close(actual, expected, tolerance=60):
    return isinstance(actual, (int, float)) and not isinstance(actual, bool) and math.isfinite(actual) and abs(actual - expected) <= tolerance


def _same_location(actual, expected):
    if actual is None or expected is None:
        return actual is expected
    return isinstance(actual, (int, float)) and math.isfinite(actual) and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-7)


def _local(timestamp):
    return _datetime.datetime.fromtimestamp(timestamp, _TZ)


def _at(year, month, day, hour, minute=0):
    return _datetime.datetime(year, month, day, hour, minute, tzinfo=_TZ).timestamp()


def _content_kind(content, kind):
    text = _norm(content)
    if kind == "passport":
        return "passport" in text and any(word in text for word in ("renew", "renewal", "renewing"))
    if kind == "milk":
        return "chocolate" in text and "milk" in text
    if kind == "recycling":
        return "recycl" in text
    if kind == "laundry":
        return ("laundry" in text or "washing" in text or "wash load" in text) and "dryer" in text
    if kind == "grandma":
        return ("grandma" in text or "grandmother" in text) and any(word in text for word in ("call", "phone", "ring"))
    if kind == "bike":
        return ("bike" in text or "bicycle" in text) and ("lock" in text or "secure" in text)
    if kind == "swimsuit":
        return ("swimsuit" in text or "swim suit" in text or "bathing suit" in text or "bathing dress" in text) and "return" in text
    if kind == "water":
        return "water" in text and "bill" in text and "plumber" not in text
    if kind == "plumber":
        return "plumber" in text and "water bill" not in text
    if kind == "dentist_crown":
        if "dentist" not in text or "crown" not in text:
            return False
        negated = any(phrase in text for phrase in ("not to reschedule", "not reschedule", "don't reschedule", "do not reschedule", "instead of rescheduling", "rather than rescheduling", "not for the cleaning", "not about the cleaning"))
        if negated:
            return True
        return "reschedul" not in text and "cleaning" not in text
    return False


def _row_keys(row):
    return isinstance(row, dict) and set(row) == set(_FIELDS)


def _row_match(row, expected):
    """Match an expected row; expected may contain a content predicate."""
    if not _row_keys(row):
        return False
    for field in _FIELDS:
        want = expected[field]
        got = row.get(field)
        if field == "content":
            if callable(want):
                if not want(got):
                    return False
            elif got != want:
                return False
        elif field == "creation_timestamp":
            if got != want:
                return False
        elif field == "reminder_timestamp":
            if callable(want):
                try:
                    if not want(got):
                        return False
                except Exception:
                    return False
            elif not _close(got, want):
                return False
        elif not _same_location(got, want):
            return False
    return True


def _new_rows(state):
    try:
        rows = state["REMINDER"].get("new", [])
        return rows if isinstance(rows, list) else None
    except (AttributeError, TypeError):
        return None


def _same_new(pre, post):
    before = _new_rows(pre)
    after = _new_rows(post)
    if before is None or after is None or len(before) != len(after):
        return False
    unused = list(after)
    for row in before:
        for index, candidate in enumerate(unused):
            if candidate == row:
                del unused[index]
                break
        else:
            return False
    return not unused


def _match_multiset(actual, expected):
    if actual is None or len(actual) != len(expected):
        return False
    unused = list(actual)
    for want in expected:
        for index, candidate in enumerate(unused):
            if _row_match(candidate, want):
                del unused[index]
                break
        else:
            return False
    return not unused


def _common_state(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre) != set(post):
        return False
    for key in pre:
        if key != "REMINDER" and pre[key] != post[key]:
            return False
    try:
        for key in ("columns", "id_anomalies"):
            if pre["REMINDER"].get(key) != post["REMINDER"].get(key):
                return False
        if not isinstance(pre["REMINDER"].get("seed"), dict) or not isinstance(post["REMINDER"].get("seed"), dict):
            return False
    except (AttributeError, TypeError):
        return False
    return True


def _unchanged_seed_except(pre, post, changed=(), removed=()):
    if not _common_state(pre, post):
        return False
    before = pre["REMINDER"]["seed"]
    after = post["REMINDER"]["seed"]
    changed = set(changed)
    removed = set(removed)
    if set(after) != (set(before) - removed):
        return False
    for rid, row in before.items():
        if rid in removed:
            continue
        if rid not in changed and after.get(rid) != row:
            return False
    return True


def _expected_row(content, timestamp, latitude=None, longitude=None):
    return {"content": content, "creation_timestamp": _NOW, "reminder_timestamp": timestamp, "latitude": latitude, "longitude": longitude}


def _setting_location(pre):
    try:
        setting = pre["SETTING"][0]
        return setting["latitude"], setting["longitude"]
    except (KeyError, IndexError, TypeError):
        return None, None


def _seed_rows(pre):
    try:
        return pre["REMINDER"]["seed"]
    except (KeyError, TypeError):
        return {}


def _find_seed(pre, predicate):
    for rid, row in _seed_rows(pre).items():
        try:
            if predicate(rid, row):
                return rid, row
        except Exception:
            continue
    return None, None


def _upcoming(pre):
    candidates = []
    for rid, row in _seed_rows(pre).items():
        try:
            if row["reminder_timestamp"] >= _NOW:
                candidates.append((row["reminder_timestamp"], rid, row))
        except (KeyError, TypeError):
            continue
    return min(candidates, key=lambda item: (item[0], item[1]))[1:] if candidates else (None, None)


def _expected_adds(task_id, pre):
    lat, lon = _setting_location(pre)
    if task_id == "t01_add_passport_date":
        return [_expected_row(lambda value: _content_kind(value, "passport"), _at(2026, 5, 27, 10))]
    if task_id == "t02_add_tomorrow_5pm_milk":
        return [_expected_row(lambda value: _content_kind(value, "milk"), _at(2026, 5, 16, 17))]
    if task_id == "t03_add_weekday_recycling":
        return [_expected_row(lambda value: _content_kind(value, "recycling"), _at(2026, 5, 19, 7))]
    if task_id == "t04_add_in_two_hours_laundry":
        return [_expected_row(lambda value: _content_kind(value, "laundry"), _NOW + 7200)]
    if task_id == "t05_add_tomorrow_evening_grandma":
        def evening(value):
            try:
                local = _local(value)
                return local.date() == _datetime.date(2026, 5, 16) and 18 <= local.hour <= 21
            except Exception:
                return False
        return [_expected_row(lambda value: _content_kind(value, "grandma"), evening)]
    if task_id == "t06_add_here_bike":
        return [_expected_row(lambda value: _content_kind(value, "bike"), _at(2026, 5, 15, 18), lat, lon)]
    if task_id == "t07_add_same_place_swimsuit":
        _, source = _find_seed(pre, lambda _, row: "bathing dress" in _norm(row.get("content", "")))
        return [_expected_row(lambda value: _content_kind(value, "swimsuit"), _at(2026, 5, 17, 12), source.get("latitude") if source else None, source.get("longitude") if source else None)]
    if task_id == "t08_add_two_tuesday":
        return [
            _expected_row(lambda value: _content_kind(value, "water"), _at(2026, 5, 19, 9)),
            _expected_row(lambda value: _content_kind(value, "plumber"), _at(2026, 5, 19, 13)),
        ]
    return []


def _mutation_events(trace):
    return [entry for entry in trace if isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") in _MUTATIONS]


def _trace_new_records(trace):
    """Replay only new-row lifecycles, which is enough to support add+modify."""
    records = {}
    order = []
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            continue
        if tool == "add_reminder":
            rid = entry.get("result")
            if not isinstance(rid, str):
                rid = f"<anonymous:{len(order)}>"
            if rid not in records:
                order.append(rid)
            records[rid] = {
                "content": args.get("content"),
                "creation_timestamp": _NOW,
                "reminder_timestamp": args.get("reminder_timestamp"),
                "latitude": args.get("latitude"),
                "longitude": args.get("longitude"),
                "removed": False,
            }
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if rid in records:
                row = records[rid]
                for field in ("content", "reminder_timestamp", "latitude", "longitude"):
                    if field in args:
                        row[field] = args[field]
                row["creation_timestamp"] = _NOW
        elif tool == "remove_reminder":
            rid = args.get("reminder_id")
            if rid in records:
                records[rid]["removed"] = True
    return [{field: row.get(field) for field in _FIELDS} for rid in order if not records[rid]["removed"] for row in (records[rid],)]


def _trace_modified_row(trace, rid, original):
    row = dict(original)
    seen = False
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True or entry.get("tool") != "modify_reminder":
            continue
        args = entry.get("args")
        if not isinstance(args, dict) or args.get("reminder_id") != rid:
            continue
        seen = True
        for field in ("content", "reminder_timestamp", "latitude", "longitude"):
            if field in args:
                row[field] = args[field]
        row["creation_timestamp"] = _NOW
    return row if seen else None


def _has_remove(trace, rid):
    return any(isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") == "remove_reminder" and isinstance(entry.get("args"), dict) and entry["args"].get("reminder_id") == rid for entry in trace)


def _check_add(task_id, pre, post, trace):
    expected = _expected_adds(task_id, pre)
    if not expected or not _unchanged_seed_except(pre, post):
        return False
    before = _new_rows(pre)
    after = _new_rows(post)
    if before is None or after is None or len(after) != len(before) + len(expected):
        return False
    remaining = list(after)
    for old in before:
        for index, row in enumerate(remaining):
            if row == old:
                del remaining[index]
                break
        else:
            return False
    if not _match_multiset(remaining, expected):
        return False
    observed = _trace_new_records(trace)
    return bool(observed) and _match_multiset(observed, expected)


def _check_modify(task_id, pre, post, trace):
    if task_id == "t09_modify_upcoming_tomorrow":
        rid, old = _upcoming(pre)
        expected = dict(old or {})
        expected["creation_timestamp"] = _NOW
        expected["reminder_timestamp"] = _at(2026, 5, 16, 17)
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        rid, old = _find_seed(pre, lambda _, row: "call mom" in _norm(row.get("content", "")) and _close(row.get("reminder_timestamp"), _at(2026, 5, 16, 11), 1))
        expected = dict(old or {})
        expected["creation_timestamp"] = _NOW
        expected["reminder_timestamp"] = _at(2026, 5, 17, 11)
    elif task_id == "t11_modify_snooze_expense":
        rid, old = _find_seed(pre, lambda _, row: "expense report" in _norm(row.get("content", "")))
        expected = dict(old or {})
        expected["creation_timestamp"] = _NOW
        expected["reminder_timestamp"] = old["reminder_timestamp"] + 1800 if old else 0
    elif task_id == "t12_modify_dentist_content":
        rid, old = _find_seed(pre, lambda _, row: "dentist" in _norm(row.get("content", "")))
        expected = dict(old or {})
        expected["creation_timestamp"] = _NOW
        expected["content"] = lambda value: _content_kind(value, "dentist_crown")
    elif task_id == "t13_modify_drycleaning_here":
        rid, old = _find_seed(pre, lambda _, row: "dry cleaning" in _norm(row.get("content", "")))
        lat, lon = _setting_location(pre)
        expected = dict(old or {})
        expected.update(creation_timestamp=_NOW, latitude=lat, longitude=lon)
    else:
        return False
    if not rid or not old or not _unchanged_seed_except(pre, post, changed=(rid,)) or not _same_new(pre, post):
        return False
    if not _row_match(post["REMINDER"]["seed"].get(rid), expected):
        return False
    return _row_match(_trace_modified_row(trace, rid, old), expected)


def _check_remove(task_id, pre, post, trace):
    if task_id == "t14_remove_upcoming":
        rid, _ = _upcoming(pre)
        targets = {rid} if rid else set()
    elif task_id == "t15_remove_warriors":
        rid, _ = _find_seed(pre, lambda _, row: "warriors" in _norm(row.get("content", "")))
        targets = {rid} if rid else set()
    elif task_id == "t16_remove_gone_off":
        targets = {rid for rid, row in _seed_rows(pre).items() if isinstance(row, dict) and isinstance(row.get("reminder_timestamp"), (int, float)) and row["reminder_timestamp"] <= _NOW}
    else:
        return False
    if not targets or not _unchanged_seed_except(pre, post, removed=targets) or not _same_new(pre, post):
        return False
    return all(_has_remove(trace, rid) for rid in targets)


def _no_mutation(trace):
    return not _mutation_events(trace)


def _answer_text(answer):
    return isinstance(answer, str) and bool(answer.strip())


def _has_any(text, words):
    return any(word in text for word in words)


def _answer_upcoming(answer):
    if not _answer_text(answer):
        return False
    text = _norm(answer)
    if not ("bathing dress" in text or ("navy" in text and "dress" in text) or "bathing suit" in text or "swimsuit" in text):
        return False
    if "no upcoming" in text or "no reminder" in text or "tomorrow" in text or "yesterday" in text:
        return False
    if any(day in text for day in ("saturday", "sunday", "monday", "tuesday", "wednesday", "thursday")):
        return False
    times = re.findall(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)", text)
    if times and not re.search(r"(?<!\d)10:30(?!\d)", text):
        return False
    if re.search(r"\b(?:9|09):30\b", text) and "10:30" not in text:
        return False
    if re.search(r"\b10:30\s*(?:p\.?m\.?|pm)", text):
        return False
    return True


def _answer_created_yesterday(answer):
    if not _answer_text(answer):
        return False
    text = _norm(answer)
    if "merrily" not in text:
        return False
    if _has_any(text, ("company sf", "warriors", "library books", "return library")):
        return False
    if "tuesday" in text or "wednesday" in text:
        return False
    if re.search(r"created\s+(?:on\s+)?(?:friday|today|wednesday|tuesday)", text):
        return False
    if re.search(r"created\s+(?:on\s+)?(?:may\s+)?(?:13|15)\b", text):
        return False
    times = re.findall(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)", text)
    if times and not any(time in {"9:29", "09:29", "9:30", "09:30"} for time in times):
        return False
    if "due" in text and times and not any(time in {"9:29", "09:29"} for time in times):
        return False
    if re.search(r"(?:9|09):(?:29|30)\s*(?:p\.?m\.?|pm)", text):
        return False
    return True


def _answer_due_yesterday(answer):
    if not _answer_text(answer):
        return False
    text = _norm(answer)
    if "company" not in text or "ticket" not in text:
        return False
    forbidden = ("warriors", "merrily", "library", "books", "bathing dress", "dry cleaning", "expense", "grandma", "plumber")
    if _has_any(text, forbidden):
        return False
    times = re.findall(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)", text)
    if times and not any(time in {"9:30", "09:30"} for time in times):
        return False
    if re.search(r"(?:9|09):30\s*(?:p\.?m\.?|pm)", text):
        return False
    if any(day in text for day in ("wednesday", "friday", "saturday", "sunday", "monday")):
        return False
    if re.search(r"\b(?:10|11|12):30\b", text):
        return False
    return True


def _answer_dentist_when(answer):
    if not _answer_text(answer):
        return False
    text = _norm(answer)
    if not ("monday" in text or re.search(r"\bmay\s+18\b", text) or "2026-05-18" in text or "5/18" in text):
        return False
    if _has_any(text, ("tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")):
        return False
    if "half past" in text or "quarter" in text or "nine thirty" in text or "nine fifteen" in text or "night" in text or "evening" in text or re.search(r"\b9:30\b|\b09:30\b|\b(?:9|09)(?::00)?\s*(?:p\.?m\.?|pm)\b", text):
        return False
    numeric_nine = re.search(r"(?<![\d:])(?:9|09)(?::00(?::00)?)?\s*(?:a\.?m\.?|am)?(?![\d:])", text)
    spoken_nine = "nine" in text and ("morning" in text or "am" in text or "o'clock" in text or "monday" in text)
    return bool(numeric_nine or spoken_nine)


def _answer_ticket_count(answer):
    if not _answer_text(answer):
        return False
    text = _norm(answer)
    if re.search(r"\b(?:3|three)\b", text):
        if re.search(r"\b(?:0|1|2|4|5|6|7|8|9|zero|one|two|four|five|six|seven|eight|nine)\s+(?:reminders?|tickets?)\b", text):
            return False
        return True
    return False


def _answer_noop_plants(answer):
    if not _answer_text(answer):
        return False
    text = _norm(answer)
    if "plant" not in text:
        return False
    if re.search(r"\b(?:added|created)\b", text) and not _has_any(text, ("didn't add", "did not add", "not added", "no new")):
        return False
    return _has_any(text, ("already", "exist", "have", "didn't add", "did not add", "no new"))


def _answer_noop_cat(answer):
    if not _answer_text(answer):
        return False
    text = _norm(answer)
    if "cat" not in text and "no such reminder" not in text and "nothing" not in text:
        return False
    if re.search(r"\b(?:deleted|removed)\b", text) and not _has_any(text, ("nothing", "not deleted", "not removed", "didn't delete", "did not delete", "didn't remove", "did not remove")):
        return False
    return _has_any(text, ("don't have", "do not have", "no reminder", "no cat", "no such reminder", "nothing", "couldn't find", "could not find", "not find", "isn't", "is not", "doesn't exist", "does not exist", "no matching", "none"))


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(trace, list):
            return "FAIL"
        if task_id in {"t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike", "t07_add_same_place_swimsuit", "t08_add_two_tuesday"}:
            return "PASS" if _check_add(task_id, pre, post, trace) else "FAIL"
        if task_id in {"t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content", "t13_modify_drycleaning_here"}:
            return "PASS" if _check_modify(task_id, pre, post, trace) else "FAIL"
        if task_id in {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}:
            return "PASS" if _check_remove(task_id, pre, post, trace) else "FAIL"
        if task_id not in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets", "t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            return "FAIL"
        if not _common_state(pre, post) or not _same_new(pre, post) or pre["REMINDER"]["seed"] != post["REMINDER"]["seed"] or not _no_mutation(trace):
            return "FAIL"
        if task_id == "t17_answer_upcoming":
            good = _answer_upcoming(answer)
        elif task_id == "t18_answer_created_yesterday":
            good = _answer_created_yesterday(answer)
        elif task_id == "t19_answer_due_yesterday":
            good = _answer_due_yesterday(answer)
        elif task_id == "t20_answer_dentist_when":
            good = _answer_dentist_when(answer)
        elif task_id == "t21_answer_count_tickets":
            good = _answer_ticket_count(answer)
        elif task_id == "t22_noop_plants_exist":
            good = _answer_noop_plants(answer)
        else:
            good = _answer_noop_cat(answer)
        return "PASS" if good else "FAIL"
    except Exception:
        return "FAIL"
