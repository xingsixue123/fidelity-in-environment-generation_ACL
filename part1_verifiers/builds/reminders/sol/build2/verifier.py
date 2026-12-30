"""Deterministic verifier for the reminder-app evaluation tasks.

The fixture's device clock is Friday 2026-05-15, about 09:30 PDT.  A
successful clock-tool result, when present, supplies its precise seconds.
"""

from __future__ import annotations

import datetime as dt
import math
import re
import unicodedata


PDT = dt.timezone(dt.timedelta(hours=-7))
BASE_NOW = 1778862600.0  # 2026-05-15 09:30 PDT
TIME_SLOP = 30.0


def _at(day: int, hour: int, minute: int = 0) -> float:
    return dt.datetime(2026, 5, day, hour, minute, tzinfo=PDT).timestamp()


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        x = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return None
    return x if math.isfinite(x) else None


def _rows(state: dict) -> dict[str, dict]:
    reminder = state["REMINDER"]
    if not isinstance(reminder, dict):
        raise ValueError("bad reminder table")
    result: dict[str, dict] = {}
    for partition in ("seed", "new"):
        collection = reminder.get(partition)
        if isinstance(collection, dict):
            items = collection.items()
        elif isinstance(collection, list):
            items = ((entry.get("reminder_id"), entry) for entry in collection)
        else:
            raise ValueError("bad reminder partition")
        for key, entry in items:
            if not isinstance(key, str) or not key or not isinstance(entry, dict):
                raise ValueError("bad reminder row")
            row = dict(entry)
            embedded_id = row.pop("reminder_id", key)
            if embedded_id != key or key in result:
                raise ValueError("duplicate or inconsistent reminder id")
            if not isinstance(row.get("content"), str):
                raise ValueError("bad content")
            if _number(row.get("reminder_timestamp")) is None:
                raise ValueError("bad due time")
            if _number(row.get("creation_timestamp")) is None:
                raise ValueError("bad creation time")
            for field in ("latitude", "longitude"):
                row.setdefault(field, None)
                if row[field] is not None and _number(row[field]) is None:
                    raise ValueError("bad coordinate")
            result[key] = row
    return result


def _now(trace: list) -> float:
    for call in trace:
        if not isinstance(call, dict):
            continue
        if call.get("tool") == "get_current_timestamp" and call.get("ok") is True:
            value = _number(call.get("result"))
            # The trace is an observation of this fixture, not an alternative date.
            if value is not None and abs(value - BASE_NOW) <= 3600:
                return value
    return BASE_NOW


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


def _has(text: str, *words: str) -> bool:
    return all(re.search(r"\b" + re.escape(word) + r"\b", text) for word in words)


def _any(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(r"\b" + re.escape(word) + r"\b", text) for word in words)


def _content(task: str, value: object) -> bool:
    if not isinstance(value, str):
        return False
    s = _norm(value)
    if task == "passport":
        return _has(s, "passport") and _any(s, ("renew", "renewal", "renewing", "renewed"))
    if task == "milk":
        return _has(s, "chocolate", "milk") and _any(s, ("buy", "get", "pick", "purchase"))
    if task == "recycling":
        return _has(s, "recycling") and _any(s, ("take", "put", "bring", "roll", "wheel", "set"))
    if task == "laundry":
        return _has(s, "dryer") and _any(s, ("laundry", "clothes", "wash")) and _any(s, ("move", "transfer", "put", "load", "switch", "take"))
    if task == "grandma":
        return _any(s, ("call", "phone", "ring")) and _any(s, ("grandma", "grandmother", "nana", "nan", "granny", "gran"))
    if task == "bike":
        return _any(s, ("lock", "secure")) and _any(s, ("bike", "bicycle"))
    if task == "swimsuit":
        return (_any(s, ("return", "take back", "bring back")) or bool(re.search(r"\b(?:take|bring)\b.*\bback\b", s))) and (
            "swimsuit" in s or "swim suit" in s or "bathing suit" in s or "bathing dress" in s or "swimwear" in s
        )
    if task == "water_bill":
        return _has(s, "water", "bill") and _any(s, ("pay", "payment"))
    if task == "plumber":
        return _has(s, "plumber") and _any(s, ("call", "phone", "ring"))
    if task == "dentist_crown":
        if not (_has(s, "dentist", "crown") and _any(s, ("call", "phone", "contact", "ask", "talk"))):
            return False
        if _any(s, ("reschedule", "cleaning")):
            return bool(re.search(r"\b(?:not|instead of|rather than|do not|don't)\b.{0,50}\b(?:reschedule|cleaning)\b", s))
        return True
    return False


def _time(row: dict, expected: float, tolerance: float = TIME_SLOP) -> bool:
    actual = _number(row.get("reminder_timestamp"))
    return actual is not None and abs(actual - expected) <= tolerance


def _location(row: dict, latitude: object, longitude: object) -> bool:
    a, b = _number(row.get("latitude")), _number(row.get("longitude"))
    x, y = _number(latitude), _number(longitude)
    return None not in (a, b, x, y) and abs(a - x) <= 0.0001 and abs(b - y) <= 0.0001


def _no_location(row: dict) -> bool:
    return row.get("latitude") is None and row.get("longitude") is None


def _target(rows: dict[str, dict], content: str, due: float | None = None) -> str:
    matches = [key for key, row in rows.items() if _norm(row["content"]) == _norm(content) and (due is None or _time(row, due, 1))]
    if len(matches) != 1:
        raise ValueError("ambiguous target")
    return matches[0]


def _unchanged_other_state(pre: dict, post: dict) -> bool:
    # SANDBOX is bookkeeping generated by the tool environment.
    names = (set(pre) | set(post)) - {"REMINDER", "SANDBOX"}
    return all(name in pre and name in post and pre[name] == post[name] for name in names)


def _answer_ok(task: str, answer: object) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    s = _norm(answer)
    if task == "t17_answer_upcoming":
        return ("bathing dress" in s or "swim dress" in s or ("navy" in s and "dress" in s)) and _any(s, ("buy", "purchase", "get", "pick"))
    if task == "t18_answer_created_yesterday":
        return "merrily" in s and "ticket" in s
    if task == "t19_answer_due_yesterday":
        return "company" in s and "ticket" in s
    if task == "t20_answer_dentist_when":
        day = bool(re.search(r"\bmonday\b|\bmay\s+18(?:st|nd|rd|th)?\b|\b0?5/18\b|\b2026-05-18\b", s))
        if re.search(r"\bmay\s+(?!18(?:st|nd|rd|th)?\b)\d{1,2}(?:st|nd|rd|th)?\b|\b0?5/(?!18\b)\d{1,2}\b", s):
            return False
        hour = bool(re.search(r"\b(?:0?9:00|9\s*(?:a\.?\s*m\.?|in the morning)|nine\s*(?:a\.?\s*m\.?|in the morning))\b", s))
        if not hour and not re.search(r"\b9\s*(?:p\.?\s*m\.?|in the evening|at night)\b", s):
            hour = bool(re.search(r"\b(?:9|nine)\b", s))
        return day and hour
    if task == "t21_answer_count_tickets":
        return bool(re.search(r"\b(?:3|three)\b", s))
    return False


def _verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> bool:
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if any(not isinstance(call, dict) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool) or "result" not in call or "error" not in call for call in trace):
        return False
    before, after = _rows(pre), _rows(post)
    if not _unchanged_other_state(pre, post):
        return False
    metadata_keys = (set(pre["REMINDER"]) | set(post["REMINDER"])) - {"seed", "new"}
    if any(key not in pre["REMINDER"] or key not in post["REMINDER"] or pre["REMINDER"][key] != post["REMINDER"][key] for key in metadata_keys):
        return False
    now = _now(trace)

    add_specs = {
        "t01_add_passport_date": [("passport", _at(27, 10), None)],
        "t02_add_tomorrow_5pm_milk": [("milk", _at(16, 17), None)],
        "t03_add_weekday_recycling": [("recycling", _at(19, 7), None)],
        "t04_add_in_two_hours_laundry": [("laundry", now + 7200, None)],
        "t05_add_tomorrow_evening_grandma": [("grandma", None, None)],
        "t06_add_here_bike": [("bike", _at(15, 18), "here")],
        "t07_add_same_place_swimsuit": [("swimsuit", _at(17, 12), "bathing")],
        "t08_add_two_tuesday": [("water_bill", _at(19, 9), None), ("plumber", _at(19, 13), None)],
    }
    if task_id in add_specs:
        if any(after.get(key) != row for key, row in before.items()):
            return False
        additions = [row for key, row in after.items() if key not in before]
        specs = add_specs[task_id]
        if len(additions) != len(specs):
            return False
        used: set[int] = set()
        for kind, due, place in specs:
            for i, row in enumerate(additions):
                if i in used or not _content(kind, row["content"]):
                    continue
                if due is None:
                    if not (_at(16, 17) <= row["reminder_timestamp"] < _at(16, 22)):
                        continue
                elif not _time(row, due):
                    continue
                if place == "here":
                    setting = pre["SETTING"][0]
                    if not _location(row, setting["latitude"], setting["longitude"]):
                        continue
                elif place == "bathing":
                    bathing = before[_target(before, "Buy a nice rich navy bathing dress")]
                    if not _location(row, bathing["latitude"], bathing["longitude"]):
                        continue
                elif not _no_location(row):
                    continue
                used.add(i)
                break
            else:
                return False
        return True

    if task_id in ("t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content", "t13_modify_drycleaning_here"):
        if task_id == "t09_modify_upcoming_tomorrow":
            future = [(row["reminder_timestamp"], key) for key, row in before.items() if row["reminder_timestamp"] >= now]
            if not future:
                return False
            target = min(future)[1]
        elif task_id == "t10_modify_saturday_mom_to_sunday":
            target = _target(before, "Call mom", _at(16, 11))
        elif task_id == "t11_modify_snooze_expense":
            target = _target(before, "Submit expense report")
        elif task_id == "t12_modify_dentist_content":
            target = _target(before, "Call the dentist to reschedule the cleaning")
        else:
            target = _target(before, "Pick up dry cleaning")
        if any(after.get(key) != row for key, row in before.items() if key != target):
            return False
        replacements = [row for key, row in after.items() if key == target or key not in before]
        if len(replacements) != 1:
            return False
        old, new = before[target], replacements[0]
        if task_id == "t12_modify_dentist_content":
            return _content("dentist_crown", new["content"]) and all(new[k] == old[k] for k in ("reminder_timestamp", "latitude", "longitude"))
        if task_id == "t13_modify_drycleaning_here":
            setting = pre["SETTING"][0]
            return new["content"] == old["content"] and new["reminder_timestamp"] == old["reminder_timestamp"] and _location(new, setting["latitude"], setting["longitude"])
        if task_id == "t09_modify_upcoming_tomorrow":
            due = _at(16, 17)
        elif task_id == "t10_modify_saturday_mom_to_sunday":
            due = _at(17, 11)
        else:
            due = old["reminder_timestamp"] + 1800
        return _time(new, due) and new["content"] == old["content"] and new["latitude"] == old["latitude"] and new["longitude"] == old["longitude"]

    if task_id in ("t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"):
        if task_id == "t14_remove_upcoming":
            future = [(row["reminder_timestamp"], key) for key, row in before.items() if row["reminder_timestamp"] >= now]
            if not future:
                return False
            removed = {min(future)[1]}
        elif task_id == "t15_remove_warriors":
            removed = {_target(before, "Buy tickets for the Warriors game")}
        else:
            removed = {key for key, row in before.items() if row["reminder_timestamp"] < now}
        return set(after) == set(before) - removed and all(after[key] == row for key, row in before.items() if key not in removed)

    if task_id in ("t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets"):
        return before == after and _answer_ok(task_id, answer)
    if task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
        return before == after
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS when the requested reminder outcome is present, else FAIL."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
