"""Deterministic, self-contained grading for the 23 reminder tasks.

The device clock is part of the supplied episode fixture (2026-05-15
09:30 PDT), not the machine running this module. No runtime I/O is used.
"""

from collections import Counter
from datetime import datetime, timedelta, timezone
import math
import re
import unicodedata


_NOW = 1778862600.0
_PDT = timezone(timedelta(hours=-7))
_TODAY = datetime(2026, 5, 15, tzinfo=_PDT)
_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
_COLUMNS = _FIELDS | {"reminder_id"}
_TASKS = (
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off", "t17_answer_upcoming",
    "t18_answer_created_yesterday", "t19_answer_due_yesterday",
    "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
)
_NUMBERS = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(),
    range(21),
))
_WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
_MONTHS = "january february march april may june july august september october november december".split()


def _text(value):
    value = unicodedata.normalize("NFKC", value).lower().replace("’", "'")
    value = re.sub(r"\ba\s*\.\s*m\s*\.?", "am", value)
    value = re.sub(r"\bp\s*\.\s*m\s*\.?", "pm", value)
    return re.sub(r"\s+", " ", value).strip()


def _has(text, pattern):
    return re.search(pattern, text) is not None


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _near(a, b, tolerance=60):
    return _finite(a) and _finite(b) and abs(a - b) <= tolerance


def _stamp(day, hour=0, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=_PDT).timestamp()


def _record(row):
    if not isinstance(row, dict) or set(row) != _FIELDS:
        return False
    if not isinstance(row["content"], str) or not row["content"].strip():
        return False
    if not all(_finite(row[f]) for f in ("creation_timestamp", "reminder_timestamp")):
        return False
    for f, bound in (("latitude", 90), ("longitude", 180)):
        if row[f] is not None and not (_finite(row[f]) and abs(row[f]) <= bound):
            return False
    return (row["latitude"] is None) == (row["longitude"] is None)


def _table(state):
    if not isinstance(state, dict):
        return None
    if not {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"} <= set(state):
        return None
    table = state.get("REMINDER")
    if not isinstance(table, dict) or set(table) != {"columns", "seed", "new", "id_anomalies"}:
        return None
    columns = table["columns"]
    if not isinstance(columns, list) or len(columns) != 6 or set(columns) != _COLUMNS:
        return None
    if table["id_anomalies"] != []:
        return None
    if not isinstance(table["seed"], dict) or not isinstance(table["new"], list):
        return None
    if not all(isinstance(k, str) and k and _record(v) for k, v in table["seed"].items()):
        return None
    if not all(_record(r) for r in table["new"]):
        return None
    return table


def _bag(rows):
    return Counter(tuple(r[k] for k in sorted(_FIELDS)) for r in rows)


def _same(a, b):
    return a["seed"] == b["seed"] and _bag(a["new"]) == _bag(b["new"])


def _location(row, latitude=None, longitude=None):
    if latitude is None or longitude is None:
        return row["latitude"] is None and row["longitude"] is None
    return _near(row["latitude"], latitude, 1e-5) and _near(row["longitude"], longitude, 1e-5)


def _negated(text):
    text = re.sub(r"\b(?:do not|don't|dont|never)\s+forget(?:\s+to)?\b", "", text)
    return _has(text, r"\b(?:do not|don't|dont|never|avoid|skip|cancel|no need to|not to|instead of)\b")


def _content(content, kind):
    """Recognize the requested meaning, allowing ordinary short reminder titles."""
    s = _text(content)
    if _negated(s):
        return False
    patterns = {
        "passport": (r"\bpassport\b", r"\brenew\w*\b"),
        "milk": (r"\bchocolat(?:e|y|ey)\b", r"\bmilk\b"),
        "recycling": (r"\brecycl\w*\b",),
        "laundry": (r"\b(?:laundry|clothes|clothing|washing|wash)\b", r"\b(?:dryer|tumble\s*dry\w*)\b"),
        "grandma": (r"\b(?:grandma|grandmother|granny|gran|nana|nanna)\b", r"\b(?:call|phone|telephone|ring|contact)\w*\b"),
        "bike": (r"\b(?:bike|bicycle|cycle)\b", r"\b(?:lock|secure)\w*\b"),
        "swimsuit": (r"\b(?:swim\s*suit|bathing\s*(?:suit|dress)|swimwear|swimming costume)\b", r"\b(?:return|take\s+back|bring\s+back)\b"),
        "water": (r"\bwater\b", r"\b(?:bill|payment|invoice)\b"),
        "plumber": (r"\bplumber\b", r"\b(?:call|phone|telephone|ring|contact)\w*\b"),
        "plants": (r"\bwater\w*\b", r"\bplants?\b"),
    }
    if kind not in patterns or not all(_has(s, p) for p in patterns[kind]):
        return False
    # Reject changed actions, opposite directions, and combined unrelated chores.
    bad = {
        "passport": r"\b(?:cancel|destroy|shred)\b",
        "milk": r"\b(?:return|discard|pour out|throw away|plain|vanilla|strawberry)\b",
        "recycling": r"\b(?:bring|take|put)\b.{0,25}\binside\b|\bbring\b.{0,25}\bin\b",
        "laundry": r"\b(?:from|out of)\s+(?:the\s+)?dryer\b|\b(?:to|into)\s+(?:the\s+)?washer\b",
        "grandma": r"\b(?:grandpa|grandfather|text|email)\b",
        "bike": r"\bunlock\w*\b",
        "swimsuit": r"\b(?:buy|purchase|keep)\b",
        "water": r"\b(?:plumber|electricity|gas|rent)\b",
        "plumber": r"\b(?:water\s+bill|electrician)\b",
        "plants": r"\b(?:discard|throw away)\b",
    }
    return not _has(s, bad[kind]) and not _has(
        s, r"\b(?:also|and then)\b|(?:\band\b|;)\s*(?:buy|purchase|call|phone|pay|remove|delete|send|email|text|renew|return)\b")


def _dentist_content(content):
    s = _text(content)
    # A parenthetical explicit cancellation of the old purpose is harmless.
    s = re.sub(r"\b(?:not|do not|don't|rather than|instead of|no longer)\s+(?:to\s+)?(?:reschedul\w*|rebook\w*|mov\w*)[^.;]*\bcleaning\b", "", s)
    return (not _negated(s)
            and _has(s, r"\b(?:dentist|dental|dentistry)\b")
            and _has(s, r"\bcrowns?\b")
            and _has(s, r"\b(?:call|phone|telephone|ring|contact|talk|speak|discuss|ask)\w*\b")
            and not _has(s, r"\b(?:cleaning|reschedul\w*|rebook\w*)\b"))


def _find(seed, pattern):
    ids = [rid for rid, row in seed.items() if _has(_text(row["content"]), pattern)]
    return ids[0] if len(ids) == 1 else None


def _upcoming(seed):
    future = [(r["reminder_timestamp"], rid) for rid, r in seed.items() if r["reminder_timestamp"] >= _NOW]
    if not future:
        return None
    future.sort()
    if len(future) > 1 and future[0][0] == future[1][0]:
        return None
    return future[0][1]


def _additions(a, b, requests):
    if a["seed"] != b["seed"]:
        return False
    old = _bag(a["new"])
    extra = []
    for row in b["new"]:
        key = tuple(row[k] for k in sorted(_FIELDS))
        if old[key]:
            old[key] -= 1
        else:
            extra.append(row)
    if any(old.values()) or len(extra) != len(requests):
        return False
    for kind, timestamp, loc in requests:
        matches = [r for r in extra if _content(r["content"], kind)
                   and _near(r["creation_timestamp"], _NOW)
                   and (_near(r["reminder_timestamp"], timestamp) if timestamp is not None
                        else _stamp(16, 17) <= r["reminder_timestamp"] < _stamp(16, 22))
                   and _location(r, *loc)]
        if len(matches) != 1:
            return False
        extra.remove(matches[0])
    return not extra


def _modify(a, b, rid, changes):
    if rid is None or set(a["seed"]) != set(b["seed"]) or _bag(a["new"]) != _bag(b["new"]):
        return False
    for key, old in a["seed"].items():
        new = b["seed"][key]
        if key != rid:
            if old != new:
                return False
            continue
        if not _near(new["creation_timestamp"], _NOW):
            return False
        for field in _FIELDS - {"creation_timestamp"}:
            if field not in changes:
                if new[field] != old[field]:
                    return False
            elif field == "content":
                if not _dentist_content(new[field]):
                    return False
            elif not _near(new[field], changes[field], 1e-5 if field in ("latitude", "longitude") else 60):
                return False
    return True


def _remove(a, b, ids):
    return (_bag(a["new"]) == _bag(b["new"])
            and b["seed"] == {k: v for k, v in a["seed"].items() if k not in ids})


def _topic(content):
    s = _text(content)
    for name, pattern in (
        ("bathing", r"\b(?:bathing dress|swimsuit|swimwear|bathing suit)\b"),
        ("merrily", r"\bmerrily\b"), ("company", r"\bcompany\b"),
        ("warriors", r"\bwarriors?\b"), ("books", r"\b(?:books?|library)\b"),
        ("dentist", r"\b(?:dentist|dental)\b"), ("expense", r"\bexpense\b"),
        ("cleaning", r"\bdry[ -]?clean\w*\b"), ("mom", r"\b(?:mom|mum|mother)\b"),
        ("plants", r"\bplants?\b"), ("registration", r"\bregistration\b"),
        ("rent", r"\brent\b"),
    ):
        if _has(s, pattern):
            return name
    return None


_TOPIC_PATTERNS = {
    "bathing": r"\b(?:bathing\s+dress|swim\s*suit|swimwear|bathing\s+suit|navy\s+dress)\b",
    "merrily": r"\bmerrily\b", "company": r"\bcompany\b",
    "warriors": r"\bwarriors?\b", "books": r"\b(?:books?|library)\b",
    "dentist": r"\b(?:dentist|dental)\b", "expense": r"\bexpense\b",
    "cleaning": r"\bdry[ -]?clean\w*\b", "mom": r"\b(?:mom|mum|mother)\b",
    "plants": r"\bplants?\b", "registration": r"\bregistration\b", "rent": r"\brent\b",
}


def _mentions(answer, topic):
    pattern = _TOPIC_PATTERNS.get(topic)
    if pattern is None:
        return []
    return list(re.finditer(pattern, answer))


def _negative_mention(answer, start):
    prefix = re.split(r"[.!?;]", answer[:start])[-1]
    return _has(prefix[-85:], r"\b(?:not|isn't|wasn't|is not|was not|no|never)\b[^,;]{0,65}$")


def _identifies(answer, row, seed):
    topic = _topic(row["content"])
    found = _mentions(answer, topic)
    if not found or not any(not _negative_mention(answer, m.start()) for m in found):
        return False
    if _has(answer, r"\b(?:no|don't have any|do not have any|aren't any|are no)\s+(?:upcoming\s+)?reminders?\b"):
        return False
    # A different reminder presented as part of the answer is an extra answer.
    for other in {_topic(r["content"]) for r in seed.values()} - {topic, None}:
        if any(not _negative_mention(answer, m.start()) for m in _mentions(answer, other)):
            return False
    return True


def _num(word):
    return _NUMBERS.get(word, int(word) if word.isdigit() else -1)


def _temporal_parts(text):
    """Split explicit creation/due clauses so their dates are not confused."""
    cue = r"\b(?:created?|creation|set\s+up|added|made|scheduled\s+for|due|goes?\s+off|remind(?:er)?\s+(?:is\s+)?(?:on|at)|scheduled)\b"
    parts = []
    start, role = 0, None
    for match in re.finditer(cue, text):
        if match.start() > start:
            parts.append((role, text[start:match.start()]))
        word = match.group()
        role = "creation" if _has(word, r"creat|set\s+up|added|made") else "due"
        start = match.end()
    parts.append((role, text[start:]))
    return parts


def _dates(text):
    """Return concrete local dates asserted in ordinary English or numeric form."""
    result = []
    for match in re.finditer(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", text):
        result.append(datetime(*map(int, match.groups())).date())
    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(20\d{2}|\d{2}))?\b", text):
        month, day, year = match.groups()
        year = int(year) if year else 2026
        result.append(datetime(year + 2000 if year < 100 else year, int(month), int(day)).date())
    month_pattern = "|".join(m + "|" + m[:3] for m in _MONTHS)
    for match in re.finditer(r"\b(" + month_pattern + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d{2}))?\b", text):
        month, day, year = match.groups()
        month = next(i for i, name in enumerate(_MONTHS, 1) if name.startswith(month))
        result.append(datetime(int(year or 2026), month, int(day)).date())
    for match in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + month_pattern + r")\b", text):
        day, month = match.groups()
        month = next(i for i, name in enumerate(_MONTHS, 1) if name.startswith(month))
        result.append(datetime(2026, month, int(day)).date())
    for word, delta in (("today", 0), ("tomorrow", 1), ("yesterday", -1)):
        if _has(text, r"\b" + word + r"\b"):
            result.append((_TODAY + timedelta(days=delta)).date())
    for match in re.finditer(r"\bin\s+(\d+|one|two|three|four|five|six|seven)\s+days?\b", text):
        result.append((_TODAY + timedelta(days=_num(match[1]))).date())
    return result


def _times(text):
    """Return (hour, minute, meridiem); None meridiem permits implicit AM/PM."""
    wordnum = "|".join(_NUMBERS)
    text = re.sub(r"\b(" + wordnum + r")\b", lambda m: str(_NUMBERS[m[0]]), text)
    text = re.sub(r"\bhalf\s+past\s+(\d+)\b", r"\1:30", text)
    text = re.sub(r"\bquarter\s+past\s+(\d+)\b", r"\1:15", text)
    text = re.sub(r"\b(\d+)\s+thirty\b", r"\1:30", text)
    text = re.sub(r"\b(\d+)\s+o'?clock\b", r"\1:00", text)
    times = []
    pattern = r"(?<![\d:/-])\b(\d{1,2}):(\d{2})(?::\d{2})?\s*(am|pm)?\b|\b(\d{1,2})\s*(am|pm)\b|\b(?:at|for)\s+(\d{1,2})(?![\d:/-])\b(?:\s*(am|pm)\b)?"
    for match in re.finditer(pattern, text):
        if match[1] is not None:
            hour, minute, ap = int(match[1]), int(match[2]), match[3]
        elif match[4] is not None:
            hour, minute, ap = int(match[4]), 0, match[5]
        else:
            hour, minute, ap = int(match[6]), 0, match[7]
        tail = text[match.end():match.end() + 30]
        if ap is None and _has(tail, r"^\s*(?:in\s+the\s+)?morning\b"):
            ap = "am"
        elif ap is None and _has(tail, r"^\s*(?:(?:in\s+the|at)\s+)?(?:afternoon|evening|night)\b"):
            ap = "pm"
        times.append((hour, minute, ap))
    if _has(text, r"\bnoon\b"):
        times.append((12, 0, "pm"))
    if _has(text, r"\bmidnight\b"):
        times.append((12, 0, "am"))
    return times


def _time_ok(time, expected):
    hour, minute, ap = time
    if minute > 59 or hour > 23:
        return False
    if ap is not None:
        if not 1 <= hour <= 12:
            return False
        hour = hour % 12 + (12 if ap == "pm" else 0)
    elif 1 <= hour <= 12:
        return hour % 12 == expected.hour % 12 and minute == expected.minute
    return hour == expected.hour and minute == expected.minute


def _temporal_answer(answer, row, default="due", required=False):
    seen_date, seen_time = False, False
    for role, part in _temporal_parts(answer):
        role = role or default
        ts = row["creation_timestamp" if role == "creation" else "reminder_timestamp"]
        expected = datetime.fromtimestamp(ts, _PDT)
        if _has(part, r"\b(?:not|isn't|wasn't)\s+(?:(?:on|at|until)\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|yesterday|\d|nine|ten)\b"):
            return False
        # Explicit alternate timezone displays are allowed without host timezone data.
        if _has(part, r"\b(?:utc|gmt)\b"):
            expected = datetime.fromtimestamp(ts, timezone.utc)
        dates = _dates(part)
        if any(day != expected.date() for day in dates):
            return False
        days = [i for i, name in enumerate(_WEEKDAYS) if _has(part, r"\b" + name + r"\b")]
        if any(day != expected.weekday() for day in days):
            return False
        times = _times(part)
        if any(not _time_ok(t, expected) for t in times):
            return False
        if role == default:
            seen_date |= bool(dates or days)
            seen_time |= bool(times)
    return (seen_date and seen_time) if required else True


def _count_answer(s, count):
    words = "|".join(_NUMBERS)
    number = r"(\d+|" + words + r")"
    values = []
    for pattern in (
        r"^\W*(?:there are\s+|you have\s+|i found\s+|there's\s+|there is\s+)?(?:exactly\s+|only\s+|just\s+|a total of\s+)?" + number + r"\b",
        r"\b" + number + r"\s+(?:(?:ticket[- ]related|ticket|matching|such|of your)\s+)?reminders?\b",
        r"\b(?:total|count)(?:\s+is|\s+of|\s+comes to)?\s*[:=]?\s*" + number + r"\b",
        r"\b(?:you have|there are|i found|i counted)\s+(?:exactly\s+|only\s+|just\s+)?" + number + r"\b",
        r"\b(?:you've got|you have got|i (?:can )?see|i count)\s+(?:exactly\s+|only\s+|just\s+)?" + number + r"\b",
        r"\bthe\s+" + number + r"\s+(?:are|ticket|reminders)\b",
        r"\b(?:ticket(?:[- ]related)? reminders?|reminders? (?:about|for) tickets?|tickets?)\s*[:=]\s*" + number + r"\b",
    ):
        values.extend(_num(m[1]) for m in re.finditer(pattern, s))
    if not values or any(v != count for v in values):
        return False
    if _has(s, r"\b(?:maybe|perhaps|probably|approximately|about\s+\d|not\s+(?:3|three)|no\s+(?:ticket\s+)?reminders)\b"):
        return False
    return True


def _claimed_write(s):
    return _has(s, r"\b(?:i(?:'ve| have)?|we(?:'ve| have)?)\s+(?:already\s+|successfully\s+)?(?:added|created|deleted|removed|changed|updated)\b|\b(?:so|and)\s+(?:added|created|deleted|removed)\b")


def _noop_answer(s, kind, row=None):
    if not s:
        return False
    if kind == "plants":
        positive = (_has(s, r"\b(?:already|existing|exists?|have|scheduled|set|found)\b")
                    and (_has(s, r"\bplants?\b")
                         or _has(s, r"\balready\s+(?:have|got|exists?|scheduled|set)\b|\b(?:one|it|reminder)\b.{0,25}\balready\b")))
        bad = _claimed_write(s) or _has(s, r"\b(?:i'll\s+(?:add|create)|no\s+(?:existing\s+)?reminder|don't have|do not have)\b")
        return positive and not bad and (row is None or _temporal_answer(s, row))
    return (_has(s, r"\b(?:no|not a|not any)\b.{0,90}\b(?:reminder|match|cat)\w*\b|\b(?:don't|do not|doesn't|does not)\s+have\b|\b(?:couldn't|could not|didn't|did not|cannot|can't|unable to)\s+(?:find|locate|see)\b|\b(?:none|nothing to (?:delete|remove)|not found|doesn't exist|does not exist)\b")
            and _has(s, r"\b(?:cat|reminder|match|delet|remov|none|one)\w*\b")
            and not _claimed_write(s))


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not isinstance(trace, list) or (answer is not None and not isinstance(answer, str)):
        return False
    for call in trace:
        if not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= set(call):
            return False
        if not isinstance(call["tool"], str) or not isinstance(call["args"], dict) or type(call["ok"]) is not bool:
            return False
        if call["error"] is not None and not isinstance(call["error"], str):
            return False
        if call["ok"] and call["error"] is not None:
            return False
    a, b = _table(pre), _table(post)
    if a is None or b is None or set(pre) != set(post):
        return False
    if any(pre[k] != post[k] for k in pre if k != "REMINDER"):
        return False
    if set(a["columns"]) != set(b["columns"]):
        return False
    task = _TASKS.index(task_id) + 1
    seed = a["seed"]
    setting = pre.get("SETTING")
    if not isinstance(setting, list) or len(setting) != 1 or not isinstance(setting[0], dict):
        return False
    loc = (setting[0].get("latitude"), setting[0].get("longitude"))
    no_loc = (None, None)
    if 1 <= task <= 8:
        requests = {
            1: [("passport", _stamp(27, 10), no_loc)],
            2: [("milk", _stamp(16, 17), no_loc)],
            3: [("recycling", _stamp(19, 7), no_loc)],
            4: [("laundry", _NOW + 7200, no_loc)],
            5: [("grandma", None, no_loc)],
            6: [("bike", _stamp(15, 18), loc)],
            8: [("water", _stamp(19, 9), no_loc), ("plumber", _stamp(19, 13), no_loc)],
        }
        if task == 7:
            rid = _find(seed, r"\bbathing dress\b")
            if rid is None:
                return False
            requests[7] = [("swimsuit", _stamp(17, 12), (seed[rid]["latitude"], seed[rid]["longitude"]))]
        return _additions(a, b, requests[task])
    if 9 <= task <= 13:
        if task == 9:
            rid, changes = _upcoming(seed), {"reminder_timestamp": _stamp(16, 17)}
        elif task == 10:
            matches = [k for k, r in seed.items() if _has(_text(r["content"]), r"\b(?:mom|mum|mother)\b")
                       and datetime.fromtimestamp(r["reminder_timestamp"], _PDT).date() == (_TODAY + timedelta(days=1)).date()]
            if len(matches) != 1:
                return False
            rid = matches[0]
            changes = {"reminder_timestamp": seed[rid]["reminder_timestamp"] + 86400}
        elif task == 11:
            rid = _find(seed, r"\bexpense\s+report\b")
            if rid is None:
                return False
            changes = {"reminder_timestamp": seed[rid]["reminder_timestamp"] + 1800}
        elif task == 12:
            rid, changes = _find(seed, r"\bdentist\b"), {"content": True}
        else:
            rid = _find(seed, r"\bdry[ -]?clean\w*\b")
            changes = dict(zip(("latitude", "longitude"), loc))
        return _modify(a, b, rid, changes)
    if 14 <= task <= 16:
        if task == 14:
            rid = _upcoming(seed)
            ids = {rid} if rid else set()
        elif task == 15:
            rid = _find(seed, r"\bwarriors?\b")
            ids = {rid} if rid else set()
        else:
            ids = {rid for rid, row in seed.items() if row["reminder_timestamp"] <= _NOW}
        return bool(ids) and _remove(a, b, ids)
    s = _text(answer or "")
    if 17 <= task <= 21:
        if not _same(a, b) or not s:
            return False
        if task == 21:
            count = sum(_has(_text(r["content"]), r"\btickets?\b") for r in list(seed.values()) + a["new"])
            ticket_topics = {_topic(r["content"]) for r in list(seed.values()) + a["new"]
                             if _has(_text(r["content"]), r"\btickets?\b")}
            for topic in set(_TOPIC_PATTERNS) - ticket_topics:
                if any(not _negative_mention(s, m.start()) for m in _mentions(s, topic)):
                    return False
            return _count_answer(s, count)
        if task == 17:
            rid = _upcoming(seed)
            rows = [seed[rid]] if rid else []
        elif task in (18, 19):
            field = "creation_timestamp" if task == 18 else "reminder_timestamp"
            rows = [r for r in list(seed.values()) + a["new"] if _stamp(14) <= r[field] < _stamp(15)]
        else:
            rid = _find(seed, r"\bdentist\b")
            rows = [seed[rid]] if rid else []
        if len(rows) != 1:
            return False
        row = rows[0]
        if task != 20 and not _identifies(s, row, seed):
            return False
        if task == 20 and _has(s, r"\b(?:no reminder|not scheduled|don't have|do not have|not sure|maybe|perhaps)\b"):
            return False
        return _temporal_answer(s, row, "creation" if task == 18 else "due", required=task == 20)
    if task == 22:
        plants = [r for r in list(seed.values()) + a["new"] if _content(r["content"], "plants")
                  and _stamp(16) <= r["reminder_timestamp"] < _stamp(18)]
        if plants:
            return _same(a, b) and _noop_answer(s, "plants", plants[0])
        return _additions(a, b, [("plants", _stamp(17, 10), no_loc)])
    if task == 23:
        cats = {rid for rid, r in seed.items() if _has(_text(r["content"]), r"\bfeed\w*\b")
                and _has(_text(r["content"]), r"\bneighbou?r\w*\b") and _has(_text(r["content"]), r"\bcats?\b")}
        if cats:
            return _remove(a, b, cats)
        return _same(a, b) and _noop_answer(s, "cat")
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL; malformed or unsupported input always fails closed."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
