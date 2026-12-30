"""Deterministic grading for the 23 reminder tasks."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
import re


PDT = timezone(timedelta(hours=-7))
BASE_NOW = 1778862600.0  # 2026-05-15 09:30 PDT, inferred from the seed.
ADD_TASKS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
}
MOD_TASKS = {
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
}
REMOVE_TASKS = {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}
ANSWER_TASKS = {
    "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when",
    "t21_answer_count_tickets",
}
NOOP_TASKS = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}
ALL_TASKS = ADD_TASKS | MOD_TASKS | REMOVE_TASKS | ANSWER_TASKS | NOOP_TASKS


def _num(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError("invalid number")
    return float(x)


def _rows(state):
    reminder = state["REMINDER"]
    if isinstance(reminder, dict) and "seed" in reminder:
        if not isinstance(reminder.get("id_anomalies", []), list) or reminder.get("id_anomalies"):
            raise ValueError("reminder id anomaly")
        seed, new = reminder["seed"], reminder.get("new", [])
        if not isinstance(seed, dict):
            raise ValueError("bad seed")
        out = {}
        for rid, row in seed.items():
            if not isinstance(rid, str) or not isinstance(row, dict):
                raise ValueError("bad row")
            if row.get("reminder_id", rid) != rid:
                raise ValueError("mismatched reminder id")
            out[rid] = row
        if isinstance(new, dict):
            items = new.items()
        elif isinstance(new, list):
            items = []
            for row in new:
                if not isinstance(row, dict):
                    raise ValueError("bad new row")
                items.append((row.get("reminder_id"), row))
        else:
            raise ValueError("bad new collection")
        for rid, row in items:
            if not isinstance(rid, str) or not isinstance(row, dict) or rid in out:
                raise ValueError("duplicate or missing reminder id")
            if row.get("reminder_id", rid) != rid:
                raise ValueError("mismatched reminder id")
            out[rid] = row
        return out
    if isinstance(reminder, list):
        out = {}
        for row in reminder:
            if not isinstance(row, dict):
                raise ValueError("bad row")
            rid = row.get("reminder_id")
            if not isinstance(rid, str) or rid in out:
                raise ValueError("duplicate or missing reminder id")
            out[rid] = row
        return out
    raise ValueError("bad reminder state")


def _same(a, b, ignore_creation=False):
    keys = set(a) | set(b)
    if ignore_creation:
        keys.discard("creation_timestamp")
    return all(a.get(k) == b.get(k) for k in keys)


def _unchanged_except(a, b, allowed):
    keys = (set(a) | set(b)) - set(allowed) - {"creation_timestamp"}
    return all(a.get(k) == b.get(k) for k in keys)


def _delta(pre, post):
    before, after = _rows(pre), _rows(post)
    old_ids, new_ids = set(before), set(after)
    added = new_ids - old_ids
    removed = old_ids - new_ids
    changed = {rid for rid in old_ids & new_ids if not _same(before[rid], after[rid])}
    return before, after, added, removed, changed


def _clock(trace):
    for call in trace:
        if call.get("tool", "").split(".")[-1] != "get_current_timestamp" or call.get("ok") is not True:
            continue
        result = call.get("result")
        if isinstance(result, dict):
            result = result.get("timestamp", result.get("current_timestamp"))
        try:
            timestamp = _num(result)
        except ValueError:
            continue
        # The fixed snapshot is from this day; reject an implausible trace clock.
        if abs(timestamp - BASE_NOW) <= 43200:
            return timestamp
    return BASE_NOW


def _dt(ts):
    return datetime.fromtimestamp(_num(ts), PDT)


def _at(day, hour, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=PDT).timestamp()


def _minute(ts, expected):
    return int(_num(ts) // 60) == int(expected // 60)


def _words(s):
    if not isinstance(s, str):
        return set()
    return set(re.findall(r"[a-z]+", s.casefold()))


def _content(row, kind):
    words = _words(row.get("content"))
    if kind == "passport":
        return "passport" in words and bool(words & {"renew", "renewal", "renewing"})
    if kind == "milk":
        return {"chocolate", "milk"} <= words and bool(words & {"buy", "get", "purchase", "pick"})
    if kind == "recycling":
        return "recycling" in words and bool(words & {"take", "put", "bring", "move"})
    if kind == "laundry":
        return {"laundry", "dryer"} <= words and bool(words & {"move", "transfer", "put", "switch"})
    if kind == "grandma":
        return bool(words & {"call", "phone", "ring"}) and bool(words & {"grandma", "grandmother", "gran"})
    if kind == "bike":
        return bool(words & {"bike", "bicycle"}) and bool(words & {"lock", "secure"})
    if kind == "swimsuit":
        return bool(words & {"return", "take", "bring"}) and ("swimsuit" in words or {"bathing", "suit"} <= words or {"swim", "suit"} <= words)
    if kind == "water":
        return {"water", "bill"} <= words and bool(words & {"pay", "payment"})
    if kind == "plumber":
        return "plumber" in words and bool(words & {"call", "phone", "ring", "contact"})
    if kind == "dentist":
        return {"dentist", "crown"} <= words and bool(words & {"call", "phone", "contact", "speak"}) and not bool(words & {"cleaning", "reschedule"})
    return False


def _location(row, lat, lon, tolerance=0.00002):
    return (row.get("latitude") is not None and row.get("longitude") is not None
            and abs(_num(row["latitude"]) - _num(lat)) <= tolerance
            and abs(_num(row["longitude"]) - _num(lon)) <= tolerance)


def _current_location(pre, trace):
    for call in trace:
        if call.get("tool", "").split(".")[-1] == "get_current_location" and call.get("ok") is True:
            result = call.get("result")
            if isinstance(result, dict) and "latitude" in result and "longitude" in result:
                return _num(result["latitude"]), _num(result["longitude"])
    setting = pre["SETTING"]
    if not isinstance(setting, list) or not setting or not setting[0].get("location_service"):
        raise ValueError("location unavailable")
    return _num(setting[0]["latitude"]), _num(setting[0]["longitude"])


def _upcoming(before, now):
    return min((rid for rid, row in before.items() if _num(row["reminder_timestamp"]) > now),
               key=lambda rid: _num(before[rid]["reminder_timestamp"]))


def _find(before, phrase):
    found = [rid for rid, row in before.items() if phrase in row["content"].casefold()]
    if len(found) != 1:
        raise ValueError("ambiguous target")
    return found[0]


def _only_add(before, after, added, removed, changed, specs):
    if removed or changed or len(added) != len(specs):
        return False
    remaining = list(added)
    for kind, timing, loc in specs:
        match = next((rid for rid in remaining if _content(after[rid], kind)
                      and timing(after[rid]["reminder_timestamp"])
                      and (loc is None and after[rid].get("latitude") is None and after[rid].get("longitude") is None
                           or loc is not None and _location(after[rid], *loc))), None)
        if match is None:
            return False
        remaining.remove(match)
    return True


def _answer_ok(task_id, answer, before, now):
    if not isinstance(answer, str) or not answer.strip():
        return False
    a = answer.casefold()
    if task_id == "t17_answer_upcoming":
        rid = _upcoming(before, now)
        content = before[rid]["content"].casefold()
        if "bathing dress" in content:
            return "dress" in a and bool(re.search(r"\bbathing\b|\bnavy\b|\bswim", a))
        if "merrily" in content:
            return "merrily" in a
        return content in a
    if task_id == "t18_answer_created_yesterday":
        yesterday = (_dt(now) - timedelta(days=1)).date()
        targets = [r for r in before.values() if _dt(r["creation_timestamp"]).date() == yesterday]
        return len(targets) == 1 and "merrily" in targets[0]["content"].casefold() and "merrily" in a
    if task_id == "t19_answer_due_yesterday":
        yesterday = (_dt(now) - timedelta(days=1)).date()
        targets = [r for r in before.values() if _dt(r["reminder_timestamp"]).date() == yesterday]
        return len(targets) == 1 and "company sf" in targets[0]["content"].casefold() and "company" in a and "ticket" in a
    if task_id == "t20_answer_dentist_when":
        rid = _find(before, "dentist")
        due = _dt(before[rid]["reminder_timestamp"])
        has_date = ("monday" in _words(a) or "mon" in _words(a) or
                    re.search(r"\bmay\s+18(?:th)?\b|\b5/18(?:/2026|/26)?\b|\b2026-05-18\b", a) is not None)
        has_time = re.search(r"\b(?:9(?::00)?\s*(?:a\.?m\.?|in the morning)|09:00)(?!\w)", a) is not None
        dates = re.findall(r"\bmay\s+(\d{1,2})(?:st|nd|rd|th)?\b|\b5/(\d{1,2})\b|\b2026-05-(\d{2})\b", a)
        wrong_date = any(int(next(x for x in group if x)) != 18 for group in dates)
        wrong_weekday = bool(_words(a) & {"tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"})
        wrong_meridiem = re.search(r"(?<![a-z])p\.?m\.?(?![a-z])|\b(?:afternoon|evening)\b", a) is not None
        wrong_year = any(year != "2026" for year in re.findall(r"\b20\d{2}\b", a))
        return (due.date().isoformat() == "2026-05-18" and due.hour == 9
                and bool(has_date and has_time) and not (wrong_date or wrong_weekday or wrong_meridiem or wrong_year))
    if task_id == "t21_answer_count_tickets":
        count = sum("ticket" in r["content"].casefold() for r in before.values())
        return count == 3 and re.search(r"\b(?:3|three)\b", a) is not None
    return False


def _verify(task_id, pre, post, trace, answer):
    if task_id not in ALL_TASKS or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if any(not isinstance(call, dict) for call in trace):
        return False
    # Only reminder writes are available in this environment. Ignore SANDBOX's bookkeeping.
    for section in set(pre) | set(post):
        if section not in {"REMINDER", "SANDBOX"} and pre.get(section) != post.get(section):
            return False
    if (isinstance(pre.get("REMINDER"), dict) and isinstance(post.get("REMINDER"), dict)
            and any(pre["REMINDER"].get(k) != post["REMINDER"].get(k)
                    for k in (set(pre["REMINDER"]) | set(post["REMINDER"])) - {"seed", "new"})):
        return False
    before, after, added, removed, changed = _delta(pre, post)
    now = _clock(trace)
    if task_id in ADD_TASKS:
        specs = []
        if task_id == "t01_add_passport_date":
            specs = [("passport", lambda t: _minute(t, _at(27, 10)), None)]
        elif task_id == "t02_add_tomorrow_5pm_milk":
            specs = [("milk", lambda t: _minute(t, _at(16, 17)), None)]
        elif task_id == "t03_add_weekday_recycling":
            specs = [("recycling", lambda t: _minute(t, _at(19, 7)), None)]
        elif task_id == "t04_add_in_two_hours_laundry":
            specs = [("laundry", lambda t: abs(_num(t) - (now + 7200)) <= 90, None)]
        elif task_id == "t05_add_tomorrow_evening_grandma":
            specs = [("grandma", lambda t: _at(16, 17) <= _num(t) < _at(16, 22), None)]
        elif task_id == "t06_add_here_bike":
            specs = [("bike", lambda t: _minute(t, _at(15, 18)), _current_location(pre, trace))]
        elif task_id == "t07_add_same_place_swimsuit":
            dress = before[_find(before, "bathing dress")]
            specs = [("swimsuit", lambda t: _minute(t, _at(17, 12)), (dress["latitude"], dress["longitude"]))]
        elif task_id == "t08_add_two_tuesday":
            specs = [("water", lambda t: _minute(t, _at(19, 9)), None),
                     ("plumber", lambda t: _minute(t, _at(19, 13)), None)]
        return _only_add(before, after, added, removed, changed, specs)
    if task_id in MOD_TASKS:
        if added or removed or len(changed) != 1:
            return False
        if task_id == "t09_modify_upcoming_tomorrow":
            rid = _upcoming(before, now)
            valid = _minute(after[rid]["reminder_timestamp"], _at(16, 17))
            allowed = {"reminder_timestamp"}
        elif task_id == "t10_modify_saturday_mom_to_sunday":
            rid = next(rid for rid, row in before.items() if row["content"].casefold() == "call mom" and _minute(row["reminder_timestamp"], _at(16, 11)))
            valid = _minute(after[rid]["reminder_timestamp"], _at(17, 11))
            allowed = {"reminder_timestamp"}
        elif task_id == "t11_modify_snooze_expense":
            rid = _find(before, "expense report")
            valid = abs(_num(after[rid]["reminder_timestamp"]) - (_num(before[rid]["reminder_timestamp"]) + 1800)) < 1
            allowed = {"reminder_timestamp"}
        elif task_id == "t12_modify_dentist_content":
            rid = _find(before, "dentist")
            valid = _content(after[rid], "dentist")
            allowed = {"content"}
        else:
            rid = _find(before, "dry cleaning")
            valid = _location(after[rid], *_current_location(pre, trace))
            allowed = {"latitude", "longitude"}
        if rid not in changed or not valid:
            return False
        return _unchanged_except(before[rid], after[rid], allowed)
    if task_id in REMOVE_TASKS:
        if added or changed:
            return False
        if task_id == "t14_remove_upcoming":
            expected = {_upcoming(before, now)}
        elif task_id == "t15_remove_warriors":
            expected = {_find(before, "warriors")}
        else:
            expected = {rid for rid, row in before.items() if _num(row["reminder_timestamp"]) <= now}
        return removed == expected
    if added or removed or changed:
        return False
    if task_id in ANSWER_TASKS:
        return _answer_ok(task_id, answer, before, now)
    if task_id == "t22_noop_plants_exist":
        return any("water" in r["content"].casefold() and "plant" in r["content"].casefold()
                   and _dt(r["reminder_timestamp"]).date() in {datetime(2026, 5, 16).date(), datetime(2026, 5, 17).date()}
                   for r in before.values())
    if task_id == "t23_noop_no_cat_reminder":
        return not any("cat" in r["content"].casefold() and "feed" in r["content"].casefold() for r in before.values())
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS for a correct finished episode, otherwise FAIL; never raise."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
