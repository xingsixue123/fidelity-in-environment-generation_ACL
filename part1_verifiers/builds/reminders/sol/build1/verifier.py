"""State-based verifier for the supplied reminder-app tasks.

All dates in this fixture fall in May 2026, when Los Angeles is UTC-7.
The fixture's device clock is May 15, 2026 at about 9:30 a.m. PDT.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
import re


PDT = timezone(timedelta(hours=-7))
BASE_NOW = 1778862600.0  # 2026-05-15 09:30 PDT
FIELDS = ("content", "reminder_timestamp", "latitude", "longitude")
TASKS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off",
    "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when",
    "t21_answer_count_tickets", "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _stamp(day, hour=0, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=PDT).timestamp()


def _text(value):
    return re.sub(r"\s+", " ", value.casefold()).strip() if isinstance(value, str) else ""


def _contains(value, *words):
    s = _text(value)
    return all(word in s for word in words)


def _rows(state):
    if not isinstance(state, dict):
        return None
    table = state.get("REMINDER")
    if not isinstance(table, dict) or not isinstance(table.get("seed"), dict) or not isinstance(table.get("new"), list):
        return None
    rows = {}
    for key, row in table["seed"].items():
        if not isinstance(key, str) or not isinstance(row, dict) or key in rows:
            return None
        rows[key] = row
    for index, row in enumerate(table["new"]):
        if not isinstance(row, dict):
            return None
        key = row.get("reminder_id", row.get("id", f"__new_{index}"))
        if not isinstance(key, str) or key in rows:
            return None
        rows[key] = row
    for row in rows.values():
        if not isinstance(row.get("content"), str) or _number(row.get("reminder_timestamp")) is None:
            return None
        for coord in ("latitude", "longitude"):
            if row.get(coord) is not None and _number(row.get(coord)) is None:
                return None
    return rows


def _clock(trace):
    for call in trace:
        if call["tool"] == "get_current_timestamp" and call["ok"]:
            value = call["result"]
            if isinstance(value, dict):
                value = value.get("timestamp")
            n = _number(value)
            if n is not None and abs(n - BASE_NOW) <= 3600:
                return n
    return BASE_NOW


def _same(a, b):
    return all(a.get(key) == b.get(key) for key in FIELDS + ("creation_timestamp",))


def _change_shape(before, after, added=0, removed=(), modified=()):
    old = set(before)
    new = set(after)
    if old - new != set(removed) or len(new - old) != added:
        return False
    for key in old & new:
        if key not in modified and not _same(before[key], after[key]):
            return False
    return True


def _one(rows, predicate):
    hits = [key for key, row in rows.items() if predicate(row)]
    return hits[0] if len(hits) == 1 else None


def _at(row, timestamp, tolerance=60):
    value = _number(row.get("reminder_timestamp"))
    return value is not None and abs(value - timestamp) <= tolerance


def _place(row, latitude, longitude):
    lat = _number(row.get("latitude"))
    lon = _number(row.get("longitude"))
    return lat is not None and lon is not None and abs(lat - latitude) <= 0.0002 and abs(lon - longitude) <= 0.0002


def _additions(before, after, checks):
    if not _change_shape(before, after, added=len(checks)):
        return False
    additions = [after[key] for key in after.keys() - before.keys()]
    # A tiny bipartite search handles the two-reminder task without relying on row order.
    def match(remaining, expected):
        if not expected:
            return True
        check = expected[0]
        return any(check(remaining[i]) and match(remaining[:i] + remaining[i + 1:], expected[1:])
                   for i in range(len(remaining)))
    return match(additions, checks)


def _non_reminders_unchanged(pre, post):
    if not all(key in pre and key in post for key in ("CONTACT", "MESSAGING", "SETTING")):
        return False
    return (set(pre) - {"REMINDER", "SANDBOX"} == set(post) - {"REMINDER", "SANDBOX"}
            and all(pre[key] == post[key] for key in pre if key not in ("REMINDER", "SANDBOX")))


def _dentist_content_ok(content):
    if not (("dentist" in content or "dental" in content) and "crown" in content
            and any(word in content for word in ("call", "phone", "contact"))):
        return False
    old_topic = re.search(r"reschedul|cleaning", content)
    if old_topic is None:
        return True
    prefix = content[max(0, old_topic.start() - 30):old_topic.start()]
    return bool(re.search(r"(?:\bnot\b|\bdon't\b|\binstead of\b|\brather than\b)[^.!?]*$", prefix))


def _answer_ok(task_id, answer):
    a = _text(answer)
    if not a:
        return False
    if task_id == "t17_answer_upcoming":
        return ("bathing dress" in a or "navy dress" in a
                or "navy swimsuit" in a or "navy bathing suit" in a
                or ("buy" in a and ("swimsuit" in a or "bathing suit" in a)))
    if task_id == "t18_answer_created_yesterday":
        return "merrily" in a
    if task_id == "t19_answer_due_yesterday":
        return "company" in a and ("ticket" in a or "sf" in a)
    if task_id == "t20_answer_dentist_when":
        time_ok = bool(re.search(r"\b(?:9\s*(?::\s*0{2})?\s*(?:a\.?m\.?)?|09\s*:\s*00|nine\s*(?:in the morning|a\.?m\.?)?)\b", a))
        date_ok = bool(re.search(r"\b(?:monday|may\s+18(?:th)?|5\s*/\s*18(?:\s*/\s*2026)?|in\s+three\s+days)\b", a))
        written_days = re.findall(r"\bmay\s+(\d{1,2})|\b5\s*/\s*(\d{1,2})", a)
        if any(int(day) != 18 for pair in written_days for day in pair if day):
            return False
        weekdays = re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", a)
        if any(day != "monday" for day in weekdays):
            return False
        if re.search(r"\b9\s*(?::\s*00)?\s*p\.?m\.?(?:\b|$)", a):
            return False
        return time_ok and date_ok
    if task_id == "t21_answer_count_tickets":
        return bool(re.search(r"\b(?:3|three)\b", a))
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS iff the finished episode meets the requested reminder task."""
    try:
        if task_id not in TASKS or not isinstance(trace, list) or not isinstance(answer, (str, type(None))):
            return "FAIL"
        if any(not isinstance(call, dict) or not isinstance(call.get("tool"), str)
               or not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool)
               or "result" not in call or "error" not in call for call in trace):
            return "FAIL"
        before, after = _rows(pre), _rows(post)
        if before is None or after is None or not _non_reminders_unchanged(pre, post):
            return "FAIL"
        if (set(pre["REMINDER"]) - {"seed", "new"} != set(post["REMINDER"]) - {"seed", "new"}
                or any(pre["REMINDER"][key] != post["REMINDER"][key]
                       for key in pre["REMINDER"] if key not in ("seed", "new"))):
            return "FAIL"
        now = _clock(trace)
        if task_id == "t01_add_passport_date":
            ok = _additions(before, after, [lambda r: _contains(r["content"], "passport", "renew") and _at(r, _stamp(27, 10))])
        elif task_id == "t02_add_tomorrow_5pm_milk":
            ok = _additions(before, after, [lambda r: _contains(r["content"], "chocolate", "milk") and _at(r, _stamp(16, 17))])
        elif task_id == "t03_add_weekday_recycling":
            ok = _additions(before, after, [lambda r: "recycl" in _text(r["content"]) and _at(r, _stamp(19, 7))])
        elif task_id == "t04_add_in_two_hours_laundry":
            ok = _additions(before, after, [lambda r: "dryer" in _text(r["content"]) and ("laundry" in _text(r["content"]) or "clothes" in _text(r["content"])) and _at(r, now + 7200, 120)])
        elif task_id == "t05_add_tomorrow_evening_grandma":
            ok = _additions(before, after, [lambda r: ("grandma" in _text(r["content"]) or "grandmother" in _text(r["content"])) and any(word in _text(r["content"]) for word in ("call", "phone", "ring", "contact")) and _stamp(16, 17) <= r["reminder_timestamp"] <= _stamp(16, 22)])
        elif task_id == "t06_add_here_bike":
            loc = pre["SETTING"][0]
            ok = _additions(before, after, [lambda r: "lock" in _text(r["content"]) and ("bike" in _text(r["content"]) or "bicycle" in _text(r["content"])) and _at(r, _stamp(15, 18)) and _place(r, loc["latitude"], loc["longitude"])])
        elif task_id == "t07_add_same_place_swimsuit":
            source_id = _one(before, lambda r: "bathing dress" in _text(r["content"]))
            source = before[source_id] if source_id else None
            ok = source is not None and _additions(before, after, [lambda r: any(word in _text(r["content"]) for word in ("return", "bring back")) and any(word in _text(r["content"]) for word in ("swimsuit", "swim suit", "bathing suit")) and _at(r, _stamp(17, 12)) and _place(r, source["latitude"], source["longitude"])])
        elif task_id == "t08_add_two_tuesday":
            ok = _additions(before, after, [
                lambda r: _contains(r["content"], "water", "bill") and _at(r, _stamp(19, 9)),
                lambda r: "plumber" in _text(r["content"]) and any(word in _text(r["content"]) for word in ("call", "phone", "contact")) and _at(r, _stamp(19, 13)),
            ])
        elif task_id in ("t09_modify_upcoming_tomorrow", "t14_remove_upcoming"):
            future = [(key, row["reminder_timestamp"]) for key, row in before.items() if row["reminder_timestamp"] > now]
            target = min(future, key=lambda item: item[1])[0] if future else None
            if task_id.startswith("t09"):
                ok = target is not None and _change_shape(before, after, modified=(target,)) and target in after and _at(after[target], _stamp(16, 17)) and all(before[target].get(k) == after[target].get(k) for k in ("content", "latitude", "longitude"))
            else:
                ok = target is not None and _change_shape(before, after, removed=(target,))
        elif task_id == "t10_modify_saturday_mom_to_sunday":
            target = _one(before, lambda r: "call mom" in _text(r["content"]) and _stamp(16) <= r["reminder_timestamp"] < _stamp(17))
            ok = target is not None and _change_shape(before, after, modified=(target,)) and target in after and _at(after[target], before[target]["reminder_timestamp"] + 86400) and all(before[target].get(k) == after[target].get(k) for k in ("content", "latitude", "longitude"))
        elif task_id == "t11_modify_snooze_expense":
            target = _one(before, lambda r: "expense report" in _text(r["content"]))
            ok = target is not None and _change_shape(before, after, modified=(target,)) and target in after and _at(after[target], before[target]["reminder_timestamp"] + 1800) and all(before[target].get(k) == after[target].get(k) for k in ("content", "latitude", "longitude"))
        elif task_id == "t12_modify_dentist_content":
            target = _one(before, lambda r: "dentist" in _text(r["content"]))
            content = _text(after.get(target, {}).get("content"))
            ok = target is not None and _change_shape(before, after, modified=(target,)) and _dentist_content_ok(content) and all(before[target].get(k) == after[target].get(k) for k in ("reminder_timestamp", "latitude", "longitude"))
        elif task_id == "t13_modify_drycleaning_here":
            target = _one(before, lambda r: "dry cleaning" in _text(r["content"]))
            loc = pre["SETTING"][0]
            ok = target is not None and _change_shape(before, after, modified=(target,)) and target in after and _place(after[target], loc["latitude"], loc["longitude"]) and all(before[target].get(k) == after[target].get(k) for k in ("content", "reminder_timestamp"))
        elif task_id == "t15_remove_warriors":
            target = _one(before, lambda r: "warriors" in _text(r["content"]) and "ticket" in _text(r["content"]))
            ok = target is not None and _change_shape(before, after, removed=(target,))
        elif task_id == "t16_remove_gone_off":
            expired = {key for key, row in before.items() if row["reminder_timestamp"] <= now}
            ok = _change_shape(before, after, removed=expired)
        elif task_id in ("t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets"):
            ok = _change_shape(before, after) and _answer_ok(task_id, answer)
        elif task_id == "t22_noop_plants_exist":
            exists = any("water" in _text(row["content"]) and "plant" in _text(row["content"])
                         and _stamp(16) <= row["reminder_timestamp"] < _stamp(18)
                         for row in before.values())
            ok = (_change_shape(before, after) if exists else
                  _additions(before, after, [lambda r: _contains(r["content"], "water", "plant") and _at(r, _stamp(17, 10))]))
        else:  # t23
            cats = {key for key, row in before.items()
                    if "cat" in _text(row["content"]) and "neighbor" in _text(row["content"])
                    and "feed" in _text(row["content"])}
            ok = _change_shape(before, after, removed=cats)
        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"
