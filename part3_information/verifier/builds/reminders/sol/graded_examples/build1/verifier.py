"""Deterministic verifier for the reminder-app tasks."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import math
import re


TZ = timezone(timedelta(hours=-7))  # Every date in this task suite is in PDT.
NOW = 1778862600.0  # Friday, 2026-05-15 09:30 on the device clock.
FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
WRITE_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder"}
TASK_IDS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday", "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense",
    "t12_modify_dentist_content", "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off", "t17_answer_upcoming",
    "t18_answer_created_yesterday", "t19_answer_due_yesterday",
    "t20_answer_dentist_when", "t21_answer_count_tickets", "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _time(day: int, hour: int, minute: int = 0) -> float:
    return datetime(2026, 5, day, hour, minute, tzinfo=TZ).timestamp()


def _row(x):
    if not isinstance(x, dict) or set(x) != set(FIELDS):
        raise ValueError("bad reminder row")
    if not isinstance(x["content"], str) or not _number(x["creation_timestamp"]) or not _number(x["reminder_timestamp"]):
        raise ValueError("bad reminder fields")
    if any(x[k] is not None and not _number(x[k]) for k in ("latitude", "longitude")):
        raise ValueError("bad coordinates")
    return {k: x[k] for k in FIELDS}


def _state(state):
    if not isinstance(state, dict) or set(state) != {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"} or not isinstance(state.get("REMINDER"), dict):
        raise ValueError("bad state")
    r = state["REMINDER"]
    if (set(r) != {"seed", "new", "columns", "id_anomalies"}
            or r.get("columns") != ["reminder_id", *FIELDS]
            or not isinstance(r.get("id_anomalies"), list)
            or not isinstance(r.get("seed"), dict) or not isinstance(r.get("new"), list)):
        raise ValueError("bad reminder state")
    seed = {k: _row(v) for k, v in r["seed"].items() if isinstance(k, str)}
    if len(seed) != len(r["seed"]):
        raise ValueError("bad ids")
    new = [_row(x) for x in r["new"]]
    return seed, new


def _same_rows(a, b):
    # New entries have no ID in the supplied state and may be reordered.
    return Counter(tuple(x[k] for k in FIELDS) for x in a) == Counter(tuple(x[k] for k in FIELDS) for x in b)


def _replay(pre, post, trace):
    if not isinstance(trace, list):
        return False
    before, before_new = _state(pre)
    after, after_new = _state(post)
    if any(pre.get(k) != post.get(k) for k in set(pre) | set(post) if k != "REMINDER"):
        return False
    if pre["REMINDER"].get("columns") != post["REMINDER"].get("columns"):
        return False
    if pre["REMINDER"].get("id_anomalies") != post["REMINDER"].get("id_anomalies"):
        return False

    rows = deepcopy(before)
    new_ids = set()
    # The provided task pre-state has no anonymous new entries. If a caller
    # supplies some, they are retained and compared in the final state.
    clock = NOW
    for call in trace:
        if (not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"}.issubset(call)
                or not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict)
                or not isinstance(call.get("ok"), bool)):
            return False
        tool, args = call["tool"], call["args"]
        if tool == "get_current_timestamp" and call["ok"] and _number(call.get("result")):
            clock = call["result"]
        if tool not in WRITE_TOOLS or not call["ok"]:
            continue
        if tool == "add_reminder":
            rid = call.get("result")
            if not isinstance(rid, str) or not rid or rid in rows:
                return False
            if not isinstance(args.get("content"), str) or not _number(args.get("reminder_timestamp")):
                return False
            loc = [args.get(k) for k in ("latitude", "longitude")]
            if any(v is not None and not _number(v) for v in loc):
                return False
            rows[rid] = dict(content=args["content"], creation_timestamp=clock,
                             reminder_timestamp=args["reminder_timestamp"], latitude=loc[0], longitude=loc[1])
            new_ids.add(rid)
        else:
            rid = args.get("reminder_id")
            if not isinstance(rid, str) or rid not in rows:
                return False
            if tool == "remove_reminder":
                del rows[rid]
                new_ids.discard(rid)
            else:
                if not any(k in args for k in ("content", "reminder_timestamp", "latitude", "longitude")):
                    return False
                updated = rows[rid].copy()
                for k in ("content", "reminder_timestamp", "latitude", "longitude"):
                    if k in args:
                        updated[k] = args[k]
                updated["creation_timestamp"] = clock
                rows[rid] = _row(updated)
    predicted_seed = {k: v for k, v in rows.items() if k not in new_ids}
    predicted_new = before_new + [rows[k] for k in new_ids]
    return predicted_seed == after and _same_rows(predicted_new, after_new)


def _unchanged(pre, post, *, except_ids=(), removed=(), added=0):
    a, a_new = _state(pre)
    b, b_new = _state(post)
    except_ids, removed = set(except_ids), set(removed)
    if set(a) - set(b) != removed or set(b) - set(a):
        return False
    if any(a[k] != b[k] for k in set(a) & set(b) if k not in except_ids):
        return False
    return len(b_new) - len(a_new) == added


def _text(s):
    return re.sub(r"[^a-z0-9]+", " ", s.casefold()).strip()


def _has(s, *words):
    t = " " + _text(s) + " "
    return all(" " + w + " " in t for w in words)


def _content(task, s):
    t = _text(s)
    negative = any(x in t for x in ("do not ", "don t ", "not ", "never ")) and "don t forget" not in t
    if task == "t01": return not negative and _has(s, "passport") and ("renew" in t or "renewal" in t)
    if task == "t02": return not negative and _has(s, "chocolate", "milk") and any(_has(s, w) for w in ("buy", "get", "purchase"))
    if task == "t03": return not negative and "recycl" in t and ("out" in t.split() or "curb" in t.split())
    if task == "t04": return not negative and ("laundry" in t or "clothes" in t) and "dryer" in t and any(_has(s, w) for w in ("move", "put", "transfer", "switch"))
    if task == "t05": return not negative and ("grandma" in t or "grandmother" in t) and any(_has(s, w) for w in ("call", "phone", "ring"))
    if task == "t06": return not negative and ("bike" in t or "bicycle" in t) and any(_has(s, w) for w in ("lock", "secure"))
    if task == "t07": return not negative and any(x in t for x in ("swimsuit", "swim suit", "bathing suit")) and ("return" in t.split() or "take back" in t or "bring back" in t)
    if task == "t08a": return not negative and _has(s, "water", "bill") and "plumber" not in t
    if task == "t08b": return not negative and "plumber" in t and any(_has(s, w) for w in ("call", "phone")) and "water bill" not in t
    return False


def _close(a, b, tolerance=60):
    return _number(a) and abs(a - b) <= tolerance


def _location(row, lat, lon):
    return _number(row["latitude"]) and _number(row["longitude"]) and abs(row["latitude"] - lat) < 1e-5 and abs(row["longitude"] - lon) < 1e-5


def _plain_location(row):
    return row["latitude"] is None and row["longitude"] is None


def _find(pre, words, *, day=None):
    seed, _ = _state(pre)
    matches = [(k, r) for k, r in seed.items() if all(w in _text(r["content"]) for w in words)]
    if day is not None:
        matches = [(k, r) for k, r in matches if datetime.fromtimestamp(r["reminder_timestamp"], TZ).day == day]
    if len(matches) != 1:
        raise ValueError("ambiguous target")
    return matches[0]


def _answer(task, answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    s = _text(answer)
    days = set(re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", s))
    if task == "t17" and days - {"friday"}: return False
    if task == "t18" and days - {"thursday", "friday"}: return False
    if task == "t19" and days - {"tuesday", "thursday"}: return False
    if task == "t20" and days - {"monday"}: return False
    if task in {"t17", "t18", "t19", "t20"}:
        allowed_dates = {"t17": {15}, "t18": {14, 15}, "t19": {12, 14}, "t20": {18}}[task]
        mentioned_dates = [int(x) for x in re.findall(r"\bmay\s+(\d{1,2})\b", s)]
        mentioned_dates += [int(x) for x in re.findall(r"\b5/(\d{1,2})\b", answer)]
        if any(x not in allowed_dates for x in mentioned_dates): return False
        if any(x in s for x in ("at night", "in the evening", "in the afternoon")): return False
    if task == "t17" and any(x in s for x in ("due tomorrow", "due yesterday", "remind me tomorrow", "remind me yesterday")): return False
    if task == "t18" and any(x in s for x in ("created today", "created tomorrow", "created two days ago")): return False
    if task == "t19" and any(x in s for x in ("due today", "due tomorrow", "on my reminders today")): return False
    if task == "t20" and any(x in s for x in ("due today", "due tomorrow", "this weekend")): return False
    if task in {"t17", "t18", "t19", "t20"}:
        allowed = {"t17": {(10, 30), (8, 30)}, "t18": {(9, 29), (9, 30)},
                   "t19": {(9, 30)}, "t20": {(9, 0)}}[task]
        for m in re.finditer(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b", answer.casefold()):
            h, minute = int(m[1]), int(m[2] or 0)
            if h == 12: h = 0
            if m[3].startswith("p"): h += 12
            if (h, minute) not in allowed: return False
        for m in re.finditer(r"\b(\d{1,2}):(\d{2})\b", answer):
            if (int(m[1]), int(m[2])) not in allowed: return False
    if task == "t17":
        return "bathing dress" in s and "not bathing dress" not in s and not any(x in s for x in ("no upcoming", "expense report", "dry cleaning", "merrily", "company sf"))
    if task == "t18":
        return "merrily" in s and "not merrily" not in s and not any(x in s for x in ("company sf", "warriors", "not yesterday"))
    if task == "t19":
        return "company sf" in s and "not company sf" not in s and not any(x in s for x in ("warriors", "merrily", "library", "books", "no reminders"))
    if task == "t20":
        if any(x in s for x in ("half past", "9 30", "nine thirty", "9 15", "nine fifteen", "10 am", "ten in the morning", "tuesday", "sunday", "19 may", "may 19", "no dentist")):
            return False
        hour = bool(re.search(r"\b9(?::?00)?\s*(?:a\s*m|am)?\b", s)) or "nine" in s
        return hour and ("monday" in s or "may 18" in s or "18 may" in s)
    if task == "t21":
        return bool(re.search(r"\b3\b|\bthree\b", s)) and "not three" not in s and "not 3" not in s and not bool(re.search(r"\b(?:0|1|2|4|5|zero|one|two|four|five)\s+(?:ticket|reminder)", s))
    if task == "t22":
        return "plant" in s and any(x in s for x in ("already", "existing", "have a reminder", "have one")) and not any(x in s for x in ("i added", "we added", "i created", "we created"))
    if task == "t23":
        return any(x in s for x in ("cat", "none found", "nothing to delete")) and any(x in s for x in ("no reminder", "don t have", "couldn t find", "could not find", "nothing to delete", "nothing was deleted", "none found", "no such reminder"))
    return True


def _task(task_id, pre, post, answer):
    short = task_id[:3]
    before, before_new = _state(pre)
    after, after_new = _state(post)
    new = after_new[len(before_new):]
    no_extra = lambda **kw: _unchanged(pre, post, **kw)

    if short in {"t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08"}:
        if not no_extra(added=2 if short == "t08" else 1):
            return False
        targets = {
            "t01": [("t01", _time(27, 10))],
            "t02": [("t02", _time(16, 17))],
            "t03": [("t03", _time(19, 7))],
            "t04": [("t04", NOW + 7200)],
            "t05": [("t05", _time(16, 19))],
            "t06": [("t06", _time(15, 18))],
            "t07": [("t07", _time(17, 12))],
            "t08": [("t08a", _time(19, 9)), ("t08b", _time(19, 13))],
        }[short]
        unused = list(new)
        for label, when in targets:
            candidates = [r for r in unused if _content(label, r["content"]) and _close(r["reminder_timestamp"], when)]
            if short == "t05":
                candidates = [r for r in unused if _content(label, r["content"]) and _time(16, 18) <= r["reminder_timestamp"] < _time(16, 22)]
            if len(candidates) != 1:
                return False
            r = candidates[0]
            unused.remove(r)
            if short == "t06":
                loc = pre["SETTING"][0]
                if not _location(r, loc["latitude"], loc["longitude"]): return False
            elif short == "t07":
                _, source = _find(pre, ("bathing", "dress"))
                if not _location(r, source["latitude"], source["longitude"]): return False
            elif not _plain_location(r):
                return False
        return not unused

    if short in {"t09", "t10", "t11", "t12", "t13"}:
        if short == "t09": key, old = min(((k, r) for k, r in before.items() if r["reminder_timestamp"] >= NOW), key=lambda x: x[1]["reminder_timestamp"])
        elif short == "t10": key, old = _find(pre, ("call", "mom"), day=16)
        elif short == "t11": key, old = _find(pre, ("expense", "report"))
        elif short == "t12": key, old = _find(pre, ("dentist",))
        else: key, old = _find(pre, ("dry", "cleaning"))
        if not no_extra(except_ids=(key,)) or key not in after:
            return False
        cur = after[key]
        if short == "t12":
            t = _text(cur["content"])
            if not ("dentist" in t and "crown" in t and ("call" in t or "phone" in t or "contact" in t)):
                return False
            if ("clean" in t or "reschedul" in t) and not any(x in t for x in ("not reschedule", "not about the cleaning", "not the cleaning")):
                return False
        elif cur["content"] != old["content"]:
            return False
        when = {"t09": _time(16, 17), "t10": old["reminder_timestamp"] + 86400,
                "t11": old["reminder_timestamp"] + 1800,
                "t12": old["reminder_timestamp"], "t13": old["reminder_timestamp"]}[short]
        if not _close(cur["reminder_timestamp"], when, 60 if short == "t09" else 0):
            return False
        if short == "t13":
            loc = pre["SETTING"][0]
            return _location(cur, loc["latitude"], loc["longitude"])
        return cur["latitude"] == old["latitude"] and cur["longitude"] == old["longitude"]

    if short in {"t14", "t15", "t16"}:
        if short == "t14":
            key = min(((k, r) for k, r in before.items() if r["reminder_timestamp"] >= NOW), key=lambda x: x[1]["reminder_timestamp"])[0]
            removed = {key}
        elif short == "t15":
            removed = {_find(pre, ("warriors",))[0]}
        else:
            removed = {k for k, r in before.items() if r["reminder_timestamp"] <= NOW}
        return no_extra(removed=removed)

    if short in {"t17", "t18", "t19", "t20", "t21", "t22", "t23"}:
        return pre == post and _answer(short, answer)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only for a supported task with a faithful and correct episode."""
    try:
        if not isinstance(task_id, str) or task_id not in TASK_IDS:
            return "FAIL"
        if not _replay(pre, post, trace):
            return "FAIL"
        return "PASS" if _task(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
