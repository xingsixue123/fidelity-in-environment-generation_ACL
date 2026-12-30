"""Deterministic verifier for the reminder tasks in spec_g3."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import math
import re


NOW = 1778862600.0  # Device clock: 2026-05-15 09:30 PDT.
PDT = timezone(timedelta(hours=-7))
FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
TASK_IDS = (
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike", "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
)


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _same_number(a, b, tolerance=0.000001):
    return _number(a) and _number(b) and abs(a - b) <= tolerance


def _at(ts, year, month, day, hour, minute=0):
    return _same_number(ts, datetime(year, month, day, hour, minute, tzinfo=PDT).timestamp(), 59)


def _date(ts):
    if not _number(ts):
        raise ValueError("bad timestamp")
    return datetime.fromtimestamp(ts, PDT)


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.casefold()).strip()


def _has(s, *words):
    n = _norm(s)
    return all(re.search(r"\b" + re.escape(w) + r"\b", n) for w in words)


def _content(kind, s):
    if not isinstance(s, str):
        return False
    n = _norm(s)
    if kind == "passport":
        return _has(n, "passport") and bool(re.search(r"\brenew\w*\b", n))
    if kind == "milk":
        return _has(n, "chocolate", "milk")
    if kind == "recycling":
        return _has(n, "recycling")
    if kind == "laundry":
        return _has(n, "laundry", "dryer")
    if kind == "grandma":
        return _has(n, "grandma") and bool(re.search(r"\b(call|phone|ring)\b", n))
    if kind == "bike":
        return _has(n, "bike") and bool(re.search(r"\b(lock|secure)\b", n))
    if kind == "swimsuit":
        return ("swimsuit" in n or "bathing suit" in n) and "return" in n
    if kind == "water_bill":
        return _has(n, "water", "bill") and "plumber" not in n
    if kind == "plumber":
        return _has(n, "plumber") and bool(re.search(r"\b(call|phone|ring)\b", n)) and "water bill" not in n
    if kind == "crown":
        if not (_has(n, "dentist", "crown") and re.search(r"\b(call|phone|ring|contact)\b", n)):
            return False
        if re.search(r"\b(cleaning|reschedul\w*)\b", n):
            return bool(re.search(r"\b(not|don t|do not|instead of|rather than|no)\b.{0,35}\b(cleaning|reschedul\w*)\b", n)) and not bool(re.search(r"\b(also|and)\s+reschedul\w*\b", n))
        return True
    if kind == "plants":
        return _has(n, "water", "plants")
    if kind == "cat":
        return _has(n, "feed", "cat") and ("neighbor" in n or "neighbour" in n)
    return False


def _loc(row, lat, lon):
    return _same_number(row.get("latitude"), lat, 0.000001) and _same_number(row.get("longitude"), lon, 0.000001)


def _no_loc(row):
    return row.get("latitude") is None and row.get("longitude") is None


def _rows_equal(a, b):
    return all(a.get(k) == b.get(k) for k in FIELDS)


def _new_counter(rows):
    def key(row):
        return (row.get("content"), float(row["creation_timestamp"]),
                float(row["reminder_timestamp"]),
                None if row.get("latitude") is None else float(row["latitude"]),
                None if row.get("longitude") is None else float(row["longitude"]))
    return Counter(key(row) for row in rows)


def _valid_state(state):
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        return False
    rem = state["REMINDER"]
    if not isinstance(rem.get("seed"), dict) or not isinstance(rem.get("new"), list):
        return False
    for row in list(rem["seed"].values()) + rem["new"]:
        if not isinstance(row, dict) or set(row) != set(FIELDS) or not isinstance(row.get("content"), str):
            return False
        if not _number(row.get("creation_timestamp")) or not _number(row.get("reminder_timestamp")):
            return False
        for k in ("latitude", "longitude"):
            if row.get(k) is not None and not _number(row[k]):
                return False
    return True


def _trace_replays(pre, post, trace):
    """Reconstruct reminder writes; reads and failed calls do not change state."""
    seed = {k: dict(v) for k, v in pre["REMINDER"]["seed"].items()}
    if pre["REMINDER"]["new"]:
        return False  # The specified initial state has no anonymous new rows.
    new = {}
    allowed = {"add_reminder", "modify_reminder", "remove_reminder", "search_reminder",
               "get_current_timestamp", "timestamp_to_datetime_info", "datetime_info_to_timestamp",
               "shift_timestamp", "get_current_location"}
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict) or not isinstance(call.get("ok"), bool):
            return False
        if not call["ok"]:
            continue
        tool, args = call["tool"], call["args"]
        if tool not in allowed:
            return False
        if tool == "add_reminder":
            ident = call.get("result")
            if not isinstance(ident, str) or not ident or ident in seed or ident in new:
                return False
            if not isinstance(args.get("content"), str) or not _number(args.get("reminder_timestamp")):
                return False
            new[ident] = {"content": args["content"], "creation_timestamp": NOW,
                          "reminder_timestamp": args["reminder_timestamp"],
                          "latitude": args.get("latitude"), "longitude": args.get("longitude")}
        elif tool == "modify_reminder":
            ident = args.get("reminder_id")
            row = seed.get(ident) if isinstance(ident, str) else None
            if row is None:
                row = new.get(ident) if isinstance(ident, str) else None
            if row is None or not any(k in args for k in ("content", "reminder_timestamp", "latitude", "longitude")):
                return False
            for k in ("content", "reminder_timestamp", "latitude", "longitude"):
                if k in args:
                    row[k] = args[k]
            row["creation_timestamp"] = NOW
        elif tool == "remove_reminder":
            ident = args.get("reminder_id")
            if ident in seed:
                del seed[ident]
            elif ident in new:
                del new[ident]
            else:
                return False
    actual = post["REMINDER"]
    return seed == actual["seed"] and _new_counter(list(new.values())) == _new_counter(actual["new"])


def _diff(pre, post):
    a, b = pre["REMINDER"], post["REMINDER"]
    old, new = a["seed"], b["seed"]
    removed = set(old) - set(new)
    changed = {i for i in old.keys() & new.keys() if not _rows_equal(old[i], new[i])}
    added = b["new"]
    return removed, changed, added


def _factual_time(text, expected):
    """Check any volunteered clock, weekday or May date against the intended event."""
    s = text.casefold()
    dt = _date(expected)
    claims = []
    for m in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2})\s*(a\.?m\.?|p\.?m\.?)?", s):
        claims.append((int(m[1]), int(m[2]), m[3]))
    for m in re.finditer(r"(?<![\d:])(\d{1,2})\s*(a\.?m\.?|p\.?m\.?)\b", s):
        if m.start() and s[m.start()-1] == ":":
            continue
        claims.append((int(m[1]), 0, m[2]))
    for m in re.finditer(r"\b(?:at|around|by)\s+(\d{1,2})(?![\d:])\b", s):
        claims.append((int(m[1]), 0, None))
    for hour, minute, marker in claims:
        if marker:
            hour = hour % 12 + (12 if marker[0] == "p" else 0)
            if hour != dt.hour or minute != dt.minute:
                return False
        elif minute != dt.minute or hour not in (dt.hour, dt.hour % 12 or 12):
            return False
    days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    mentioned = {i for i, day in enumerate(days) if re.search(r"\b" + day + r"\b", s)}
    if mentioned and mentioned != {dt.weekday()}:
        return False
    for m in re.finditer(r"\bmay\s+(\d{1,2})\b", s):
        if int(m[1]) != dt.day:
            return False
    for m in re.finditer(r"\b5[/.-](\d{1,2})\b", s):
        if int(m[1]) != dt.day:
            return False
    return True


def _answer(task, answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    n = _norm(answer)
    if task == 17:
        due = re.split(r"\bcreated\b", answer, flags=re.I)[0]
        return ("bathing dress" in n or ("navy" in n and "dress" in n)) and _factual_time(due, 1778866200.0) and not bool(re.search(r"\b(no upcoming|none upcoming)\b", n))
    if task == 18:
        if "merrily" not in n or any(w in n for w in ("company sf", "warriors", "library books")):
            return False
        parts = re.split(r"\bdue\b", answer, maxsplit=1, flags=re.I)
        return _factual_time(parts[0], 1778776200.0) and (len(parts) == 1 or _factual_time(parts[1], 1778862540.0))
    if task == 19:
        due = re.split(r"\b(?:created|set up)\b", answer, maxsplit=1, flags=re.I)[0]
        return "company sf" in n and "ticket" in n and _factual_time(due, 1778776200.0) and not any(w in n for w in ("warriors", "merrily", "library books", "return your books"))
    if task == 20:
        if "half past nine" in n or "9 30" in n or "nine thirty" in n:
            return False
        date_ok = "monday" in n or "may 18" in n or "5 18" in n
        time_ok = bool(re.search(r"\b9(?::00)?\s*(?:a\.?m\.?|in the morning|o clock)?\b", answer.casefold())) or bool(re.search(r"\b(at )?nine\b", n))
        return date_ok and time_ok and _factual_time(answer, 1779120000.0)
    if task == 21:
        count = sum("ticket" in _norm(r["content"]) for r in pre["REMINDER"]["seed"].values())
        words = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
        return bool(re.search(r"\b" + str(count) + r"\b", n)) or bool(re.search(r"\b" + words.get(count, "") + r"\b", n))
    if task == 22:
        return bool(re.search(r"\b(already|existing|exists|scheduled|no need|didn t add)\b", n)) or "have one" in n or "have a reminder" in n
    if task == 23:
        return bool(re.search(r"\b(no|none|nothing|don t|do not|couldn t find|not found)\b", n)) and bool(re.search(r"\b(cat|neighbor|neighbour|reminder|delete|one)\b", n))
    return False


def _task_pass(task, pre, post, answer):
    old, after = pre["REMINDER"]["seed"], post["REMINDER"]["seed"]
    removed, changed, added = _diff(pre, post)
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return False
    current_lat, current_lon = settings[0].get("latitude"), settings[0].get("longitude")
    if task in (1, 2, 3, 4, 5, 6, 7, 8):
        if removed or changed or len(added) != (2 if task == 8 else 1):
            return False
        if task == 8:
            return (any(_content("water_bill", r["content"]) and _at(r["reminder_timestamp"], 2026, 5, 19, 9) and _no_loc(r) for r in added)
                    and any(_content("plumber", r["content"]) and _at(r["reminder_timestamp"], 2026, 5, 19, 13) and _no_loc(r) for r in added))
        r = added[0]
        if task == 1:
            return _content("passport", r["content"]) and _at(r["reminder_timestamp"], 2026, 5, 27, 10) and _no_loc(r)
        if task == 2:
            return _content("milk", r["content"]) and _at(r["reminder_timestamp"], 2026, 5, 16, 17) and _no_loc(r)
        if task == 3:
            return _content("recycling", r["content"]) and _at(r["reminder_timestamp"], 2026, 5, 19, 7) and _no_loc(r)
        if task == 4:
            return _content("laundry", r["content"]) and _same_number(r["reminder_timestamp"], NOW + 7200, 59) and _no_loc(r)
        if task == 5:
            dt = _date(r["reminder_timestamp"])
            return _content("grandma", r["content"]) and (dt.year, dt.month, dt.day) == (2026, 5, 16) and 17 <= dt.hour < 22 and _no_loc(r)
        if task == 6:
            return _content("bike", r["content"]) and _at(r["reminder_timestamp"], 2026, 5, 15, 18) and _loc(r, current_lat, current_lon)
        if task == 7:
            bathing = [v for v in old.values() if "bathing dress" in _norm(v["content"])]
            return len(bathing) == 1 and _content("swimsuit", r["content"]) and _at(r["reminder_timestamp"], 2026, 5, 17, 12) and _loc(r, bathing[0]["latitude"], bathing[0]["longitude"])
    if task in (9, 10, 11, 12, 13):
        if removed or added or len(changed) != 1:
            return False
        ident = next(iter(changed))
        before, r = old[ident], after[ident]
        if not _same_number(r["creation_timestamp"], NOW):
            return False
        if task == 9:
            future = [(i, v) for i, v in old.items() if v["reminder_timestamp"] > NOW]
            target = min(future, key=lambda p: p[1]["reminder_timestamp"])[0]
            return ident == target and _at(r["reminder_timestamp"], 2026, 5, 16, 17) and all(r[k] == before[k] for k in ("content", "latitude", "longitude"))
        if task == 10:
            mothers = [(i, v) for i, v in old.items() if _has(v["content"], "call", "mom") and v["reminder_timestamp"] > NOW and _date(v["reminder_timestamp"]).weekday() == 5]
            target = min(mothers, key=lambda p: p[1]["reminder_timestamp"])[0]
            return ident == target and _same_number(r["reminder_timestamp"], before["reminder_timestamp"] + 86400, 59) and all(r[k] == before[k] for k in ("content", "latitude", "longitude"))
        if task == 11:
            return "expense report" in _norm(before["content"]) and _same_number(r["reminder_timestamp"], before["reminder_timestamp"] + 1800, 59) and all(r[k] == before[k] for k in ("content", "latitude", "longitude"))
        if task == 12:
            return "dentist" in _norm(before["content"]) and _content("crown", r["content"]) and all(r[k] == before[k] for k in ("reminder_timestamp", "latitude", "longitude"))
        if task == 13:
            return "dry cleaning" in _norm(before["content"]) and _loc(r, current_lat, current_lon) and all(r[k] == before[k] for k in ("content", "reminder_timestamp"))
    if task in (14, 15, 16):
        if changed or added:
            return False
        if task == 14:
            future = [(i, v) for i, v in old.items() if v["reminder_timestamp"] > NOW]
            return len(removed) == 1 and removed == {min(future, key=lambda p: p[1]["reminder_timestamp"])[0]}
        if task == 15:
            return removed == {i for i, v in old.items() if "warriors" in _norm(v["content"]) and "ticket" in _norm(v["content"])} and bool(removed)
        return removed == {i for i, v in old.items() if v["reminder_timestamp"] <= NOW}
    if task in (17, 18, 19, 20, 21, 22, 23):
        if removed or changed or added:
            return False
        if task in (22, 23) and (answer is None or answer == ""):
            return True
        return _answer(task, answer, pre)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode fulfills its reminder request."""
    try:
        if task_id not in TASK_IDS:
            return "FAIL"
        task = TASK_IDS.index(task_id) + 1
        if not _valid_state(pre) or not _valid_state(post) or not isinstance(trace, list):
            return "FAIL"
        if pre.keys() != post.keys() or any(pre[k] != post[k] for k in pre if k != "REMINDER"):
            return "FAIL"
        if pre["REMINDER"].keys() != post["REMINDER"].keys() or any(pre["REMINDER"].get(k) != post["REMINDER"].get(k) for k in pre["REMINDER"] if k not in ("seed", "new")):
            return "FAIL"
        if not _trace_replays(pre, post, trace):
            return "FAIL"
        return "PASS" if _task_pass(task, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
