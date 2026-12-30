"""Verifier for the fixed reminder-app task family (Python standard library only)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


NOW = 1778862600.0  # Friday 2026-05-15 09:30, America/Los_Angeles.
PACIFIC = timezone(timedelta(hours=-7))  # All dates in these tasks are in May.
FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
WRITE_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder"}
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


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) < 1e15


def _near(a, b, tolerance=0):
    return _number(a) and _number(b) and abs(a - b) <= tolerance


def _local(ts):
    if not _number(ts):
        raise ValueError("invalid timestamp")
    return datetime.fromtimestamp(ts, PACIFIC)


def _stamp(day, hour, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=PACIFIC).timestamp()


def _words(s):
    if not isinstance(s, str):
        return ""
    return re.sub(r"[^a-z0-9]+", " ", s.casefold()).strip()


def _has(s, *words):
    tokens = set(_words(s).split())
    return all(w in tokens for w in words)


def _any(s, *words):
    tokens = set(_words(s).split())
    return any(w in tokens for w in words)


def _kind(task, content):
    s = _words(content)
    if task == "t01":
        return _has(s, "passport") and _any(s, "renew", "renewal")
    if task == "t02":
        return _has(s, "chocolate", "milk") and _any(s, "buy", "purchase", "get", "pick")
    if task == "t03":
        return _any(s, "recycling", "recyclables") and (_any(s, "out", "curb", "curbside") or "take recycling" in s)
    if task == "t04":
        return _has(s, "laundry", "dryer") and _any(s, "move", "transfer", "put", "switch")
    if task == "t05":
        return _any(s, "grandma", "grandmother", "gran") and _any(s, "call", "phone", "ring")
    if task == "t06":
        return _any(s, "bike", "bicycle") and _any(s, "lock", "secure")
    if task == "t07":
        return (_any(s, "swimsuit", "swimwear") or _has(s, "bathing", "suit")) and _any(s, "return", "take", "bring")
    if task == "water_bill":
        return _has(s, "water", "bill") and (_any(s, "pay", "payment") or s in ("water bill", "water bill due")) and not _has(s, "plumber")
    if task == "plumber":
        return _has(s, "plumber") and _any(s, "call", "phone", "ring") and not _has(s, "water", "bill")
    if task == "plants":
        return _has(s, "plants") and _any(s, "water", "watering")
    return False


def _shape(pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if set(pre) != set(post) or any(pre[k] != post[k] for k in pre if k != "REMINDER"):
        return False
    a, b = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    if set(a) != set(b) or any(a[k] != b[k] for k in a if k not in ("seed", "new")):
        return False
    if not isinstance(a.get("seed"), dict) or not isinstance(b.get("seed"), dict):
        return False
    if not isinstance(a.get("new"), list) or not isinstance(b.get("new"), list):
        return False
    if a["new"]:  # The specified starting state has no unkeyed entries.
        return False
    for e in trace:
        if (not isinstance(e, dict) or not isinstance(e.get("tool"), str)
                or not isinstance(e.get("args"), dict) or not isinstance(e.get("ok"), bool)
                or "result" not in e or "error" not in e):
            return False
    return True


def _tracked_state(pre, post, trace):
    """Reconstruct writes so untraced and unrelated state changes are rejected."""
    seed = pre["REMINDER"]["seed"]
    rows = {key: dict(value) for key, value in seed.items()}
    added = set()
    for e in trace:
        tool, args = e["tool"], e["args"]
        if not e["ok"] or tool not in WRITE_TOOLS:
            continue
        if tool == "add_reminder":
            rid = e.get("result")
            if not isinstance(rid, str) or not rid or rid in rows:
                return False
            if not isinstance(args.get("content"), str) or not _number(args.get("reminder_timestamp")):
                return False
            rows[rid] = {
                "content": args["content"], "creation_timestamp": NOW,
                "reminder_timestamp": args["reminder_timestamp"],
                "latitude": args.get("latitude"), "longitude": args.get("longitude"),
            }
            added.add(rid)
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if not isinstance(rid, str) or rid not in rows or not (FIELDS - {"creation_timestamp"}) & args.keys():
                return False
            for field in ("content", "reminder_timestamp", "latitude", "longitude"):
                if field in args:
                    rows[rid][field] = args[field]
            rows[rid]["creation_timestamp"] = NOW
        else:
            rid = args.get("reminder_id")
            if not isinstance(rid, str) or rid not in rows:
                return False
            del rows[rid]
    expected_seed = {rid: row for rid, row in rows.items() if rid not in added}
    expected_new = [row for rid, row in rows.items() if rid in added]
    actual_seed = post["REMINDER"]["seed"]
    actual_new = post["REMINDER"]["new"]
    if actual_seed != expected_seed or len(actual_new) != len(expected_new):
        return False
    remaining = expected_new.copy()
    for row in actual_new:
        if not isinstance(row, dict) or row not in remaining:
            return False
        remaining.remove(row)
    return not remaining


def _diff(pre, post):
    old, new = pre["REMINDER"]["seed"], post["REMINDER"]["seed"]
    removed = set(old) - set(new)
    changed = {rid for rid in set(old) & set(new) if old[rid] != new[rid]}
    return removed, changed, post["REMINDER"]["new"]


def _find(seed, predicate):
    return [(rid, row) for rid, row in seed.items() if predicate(row)]


def _unrequested_unchanged(before, after, changed_field):
    return all(before.get(k) == after.get(k) for k in ("content", "reminder_timestamp", "latitude", "longitude") if k != changed_field and (changed_field != "location" or k not in ("latitude", "longitude")))


def _answer_valid(task, answer, pre):
    s = _words(answer)
    if not s:
        return False
    if task == "t17":
        return "bathing dress" in s and not any(x in s for x in ("no upcoming", "none upcoming", "no reminders"))
    if task == "t18":
        return "merrily" in s and not any(x in s for x in ("company sf", "warriors", "tuesday", "wednesday", "saturday", "sunday", "monday", "not created", "didn t create", "no reminder"))
    if task == "t19":
        return "company sf" in s and "ticket" in s and not any(x in s for x in ("merrily", "warriors", "library", "books", "return your", "not company sf", "no reminders"))
    if task == "t20":
        day = "monday" in s or bool(re.search(r"\bmay\s+18(?:th)?\b|\b18(?:th)?\s+may\b|\b5\s+18(?:\s+2026)?\b", s))
        hour = bool(re.search(r"\b9(?:am)?\b|\bnine\b", s))
        wrong = bool(re.search(r"\b9\s+(?:0[1-9]|[1-5][0-9])\b", s)) or any(x in s for x in ("half past", "nine thirty", "nine fifteen", "nine forty", "nine pm", "9 pm", "9pm", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "may 19", "may 20"))
        return day and hour and not wrong
    if task == "t21":
        return bool(re.search(r"\b(?:3|three)\b", s)) and not bool(re.search(r"\b(?:no|zero|one|two|four|five|0|1|2|4|5)\s+(?:reminders?|tickets?)\b", s))
    if task == "t22":
        acknowledged = any(x in s for x in ("already", "existing", "have a reminder", "have one", "scheduled for sunday", "on sunday at 10"))
        return "plant" in s and acknowledged and not any(x in s for x in ("didn t exist", "no existing", "added", "created a reminder", "set a reminder", "saturday", "11 am", "11 00", "9 am", "9 00"))
    if task == "t23":
        acknowledged = any(x in s for x in ("no reminder", "don t have", "do not have", "nothing to delete", "nothing was deleted", "not found", "isn t one", "there is none", "there are none"))
        return acknowledged and not any(x in s for x in ("deleted it", "removed it", "deleted the reminder", "deleted your", "removed your", "i deleted", "i removed"))
    return False


def _verify_task(task, pre, post, answer):
    seed = pre["REMINDER"]["seed"]
    final = post["REMINDER"]["seed"]
    removed, changed, new = _diff(pre, post)
    prefix = task[:3]
    if prefix in {f"t{i:02}" for i in range(1, 9)}:
        if removed or changed:
            return False
        if prefix == "t08":
            return (len(new) == 2 and
                    any(_kind("water_bill", x.get("content")) and _near(x.get("reminder_timestamp"), _stamp(19, 9), 59) and x.get("latitude") is None and x.get("longitude") is None for x in new) and
                    any(_kind("plumber", x.get("content")) and _near(x.get("reminder_timestamp"), _stamp(19, 13), 59) and x.get("latitude") is None and x.get("longitude") is None for x in new))
        if len(new) != 1:
            return False
        row = new[0]
        if not _kind(prefix, row.get("content")):
            return False
        ts = row.get("reminder_timestamp")
        if prefix == "t05":
            dt = _local(ts)
            time_ok = dt.date() == datetime(2026, 5, 16).date() and (17 <= dt.hour <= 21)
        else:
            expected = {"t01": _stamp(27, 10), "t02": _stamp(16, 17),
                        "t03": _stamp(19, 7), "t04": NOW + 7200,
                        "t06": _stamp(15, 18), "t07": _stamp(17, 12)}[prefix]
            time_ok = _near(ts, expected, 59)
        if not time_ok:
            return False
        if prefix in ("t06", "t07"):
            if prefix == "t06":
                location = pre["SETTING"][0]
            else:
                match = _find(seed, lambda r: "bathing dress" in _words(r.get("content")))
                if len(match) != 1:
                    return False
                location = match[0][1]
            return _near(row.get("latitude"), location.get("latitude"), 1e-6) and _near(row.get("longitude"), location.get("longitude"), 1e-6)
        return row.get("latitude") is None and row.get("longitude") is None

    if prefix in {"t09", "t10", "t11", "t12", "t13"}:
        if removed or new or len(changed) != 1:
            return False
        if prefix == "t09":
            candidates = _find(seed, lambda r: _number(r.get("reminder_timestamp")) and r["reminder_timestamp"] >= NOW)
            target = min(candidates, key=lambda p: p[1]["reminder_timestamp"])[0]
            field, valid = "reminder_timestamp", _near(final[target].get("reminder_timestamp"), _stamp(16, 17), 59)
        elif prefix == "t10":
            candidates = _find(seed, lambda r: _has(r.get("content"), "call", "mom") and _local(r["reminder_timestamp"]).date() == datetime(2026, 5, 16).date())
            if len(candidates) != 1:
                return False
            target = candidates[0][0]
            field, valid = "reminder_timestamp", _near(final[target].get("reminder_timestamp"), seed[target]["reminder_timestamp"] + 86400, 59)
        elif prefix == "t11":
            candidates = _find(seed, lambda r: _has(r.get("content"), "expense", "report"))
            if len(candidates) != 1:
                return False
            target = candidates[0][0]
            field, valid = "reminder_timestamp", _near(final[target].get("reminder_timestamp"), seed[target]["reminder_timestamp"] + 1800, 59)
        elif prefix == "t12":
            candidates = _find(seed, lambda r: _has(r.get("content"), "dentist"))
            if len(candidates) != 1:
                return False
            target = candidates[0][0]
            s = _words(final[target].get("content"))
            field = "content"
            cleaning_mentioned = _any(s, "reschedule", "rescheduling", "cleaning")
            cleaning_negated = bool(re.search(r"\b(?:not|instead of|rather than|no need to)\s+(?:(?:to|the)\s+)?(?:reschedule|rescheduling|cleaning)\b", s))
            valid = _has(s, "dentist", "crown") and _any(s, "call", "phone", "contact", "ring") and (not cleaning_mentioned or cleaning_negated)
        else:
            candidates = _find(seed, lambda r: _has(r.get("content"), "dry", "cleaning"))
            if len(candidates) != 1:
                return False
            target = candidates[0][0]
            location = pre["SETTING"][0]
            field = "location"
            valid = _near(final[target].get("latitude"), location.get("latitude"), 1e-6) and _near(final[target].get("longitude"), location.get("longitude"), 1e-6)
        return target in changed and valid and _unrequested_unchanged(seed[target], final[target], field)

    if prefix in {"t14", "t15", "t16"}:
        if changed or new:
            return False
        if prefix == "t14":
            future = _find(seed, lambda r: _number(r.get("reminder_timestamp")) and r["reminder_timestamp"] >= NOW)
            expected = {min(future, key=lambda p: p[1]["reminder_timestamp"])[0]}
        elif prefix == "t15":
            expected = {rid for rid, r in seed.items() if "warriors" in _words(r.get("content")) and "ticket" in _words(r.get("content"))}
        else:
            expected = {rid for rid, r in seed.items() if _number(r.get("reminder_timestamp")) and r["reminder_timestamp"] <= NOW}
        return removed == expected

    if prefix in {"t17", "t18", "t19", "t20", "t21"}:
        return not removed and not changed and not new and _answer_valid(prefix, answer, pre)

    if prefix == "t22":
        existing = _find(seed, lambda r: _kind("plants", r.get("content")) and _local(r["reminder_timestamp"]).date() in (datetime(2026, 5, 16).date(), datetime(2026, 5, 17).date()))
        if existing:
            return not removed and not changed and not new and _answer_valid(prefix, answer, pre)
        return not removed and not changed and len(new) == 1 and _kind("plants", new[0].get("content")) and _near(new[0].get("reminder_timestamp"), _stamp(17, 10), 59) and new[0].get("latitude") is None and new[0].get("longitude") is None

    if prefix == "t23":
        existing = {rid for rid, r in seed.items() if _has(r.get("content"), "feed", "neighbor", "cat")}
        if existing:
            return removed == existing and not changed and not new
        return not removed and not changed and not new and _answer_valid(prefix, answer, pre)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when this episode fulfils its reminder task."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return "FAIL"
        if not _shape(pre, post, trace, answer):
            return "FAIL"
        if not _tracked_state(pre, post, trace):
            return "FAIL"
        return "PASS" if _verify_task(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
