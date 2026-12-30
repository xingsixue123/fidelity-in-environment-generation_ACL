"""Deterministic verifier for the 23 reminder tasks; no runtime I/O.

The fixture clock is frozen at 2026-05-15 09:30 America/Los_Angeles.
The normalized snapshot deliberately omits IDs for newly created reminders;
we reconstruct those IDs from successful add calls before comparing multisets.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import math
import re
import unicodedata

_NOW = 1778862600.0
_PACIFIC = timezone(timedelta(hours=-7))  # All dates in this fixture are in PDT.
_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
_COLUMNS = _FIELDS | {"reminder_id"}
_WRITES = {"add_reminder", "modify_reminder", "remove_reminder"}
_TOOLS = _WRITES | {"search_reminder", "get_current_timestamp", "get_current_location",
                   "timestamp_to_datetime_info", "datetime_info_to_timestamp", "shift_timestamp"}
_TASKS = (
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday", "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
)


def _num(value):
    return type(value) in (int, float) and math.isfinite(value)


def _near(a, b, tolerance=60.0):
    return _num(a) and _num(b) and abs(a - b) <= tolerance


def _text(s):
    s = unicodedata.normalize("NFKC", s).lower()
    s = s.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-")
    s = re.sub(r"\ba\.?\s*m\.?\b", "am", s)
    s = re.sub(r"\bp\.?\s*m\.?\b", "pm", s)
    return re.sub(r"\s+", " ", s).strip()


def _has(pattern, text):
    return re.search(pattern, text) is not None


def _freeze(v):
    if isinstance(v, dict):
        return tuple(sorted((k, _freeze(x)) for k, x in v.items()))
    if isinstance(v, list):
        return tuple(_freeze(x) for x in v)
    return v


def _row_valid(row):
    if not isinstance(row, dict) or set(row) != _FIELDS:
        return False
    if not isinstance(row["content"], str) or not row["content"].strip():
        return False
    if not all(_num(row[k]) for k in ("creation_timestamp", "reminder_timestamp")):
        return False
    for k, limit in (("latitude", 90), ("longitude", 180)):
        v = row[k]
        if v is not None and (not _num(v) or abs(v) > limit):
            return False
    return True


def _state_valid(state):
    if not isinstance(state, dict) or not all(k in state for k in ("REMINDER", "SETTING", "CONTACT", "MESSAGING", "SANDBOX")):
        return False
    r = state["REMINDER"]
    if not isinstance(r, dict) or set(r) != {"seed", "new", "columns", "id_anomalies"}:
        return False
    if not isinstance(r["columns"], list) or len(r["columns"]) != 6 or set(r["columns"]) != _COLUMNS:
        return False
    if r["id_anomalies"] != [] or not isinstance(r["seed"], dict) or not isinstance(r["new"], list):
        return False
    if not all(isinstance(k, str) and k and _row_valid(v) for k, v in r["seed"].items()):
        return False
    if not all(_row_valid(v) for v in r["new"]):
        return False
    return all(isinstance(state[k], list) for k in ("SETTING", "CONTACT", "MESSAGING")) and isinstance(state["SANDBOX"], dict)


def _other_state_unchanged(pre, post):
    if set(pre) != set(post):
        return False
    for key in pre:
        if key == "REMINDER":
            continue
        a, b = pre[key], post[key]
        if key in ("SETTING", "CONTACT", "MESSAGING"):
            if Counter(map(_freeze, a)) != Counter(map(_freeze, b)):
                return False
        elif a != b:
            return False
    return True


def _trace_valid(trace):
    if not isinstance(trace, list):
        return False
    for call in trace:
        if not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= set(call):
            return False
        if not isinstance(call["tool"], str) or not isinstance(call["args"], dict) or type(call["ok"]) is not bool:
            return False
        if call["ok"] and (call["tool"] not in _TOOLS or call["error"] is not None):
            return False
        if call["ok"]:
            tool, result = call["tool"], call["result"]
            if tool == "modify_reminder" and result is not None:
                return False
            if tool in {"get_current_timestamp", "datetime_info_to_timestamp", "shift_timestamp"} and not _num(result):
                return False
            if tool == "get_current_location":
                if not isinstance(result, dict) or not all(_num(result.get(k)) for k in ("latitude", "longitude")):
                    return False
            if tool == "timestamp_to_datetime_info":
                if not isinstance(result, dict) or not all(type(result.get(k)) is int for k in ("year", "month", "day", "hour", "minute", "second", "isoweekday")):
                    return False
            if tool == "search_reminder":
                if not isinstance(result, list):
                    return False
                for row in result:
                    if not isinstance(row, dict) or not isinstance(row.get("reminder_id"), str) or not _row_valid({k: v for k, v in row.items() if k != "reminder_id"}):
                        return False
    return True


def _replay(pre, post, trace, editable, removable, allow_add):
    """Verify successful writes, including final IDs, content, and metadata."""
    original = pre["REMINDER"]["seed"]
    current = {k: dict(v) for k, v in original.items()}
    # Pre-existing anonymous rows can be read or preserved. Bind an ID only when
    # a search result supplies it, never invent a writable identity.
    anonymous = [dict(v) for v in pre["REMINDER"]["new"]]
    pre_new_ids = set()
    fresh_ids = set()
    changed = set()
    for call in trace:
        if not call["ok"]:
            continue
        tool, args = call["tool"], call["args"]
        if tool == "search_reminder" and isinstance(call["result"], list):
            for found in call["result"]:
                if not isinstance(found, dict):
                    continue
                rid = found.get("reminder_id")
                row = {k: found.get(k) for k in _FIELDS}
                if isinstance(rid, str) and rid and rid not in current and row in anonymous:
                    anonymous.remove(row)
                    current[rid] = row
                    pre_new_ids.add(rid)
            continue
        if tool not in _WRITES:
            continue
        if tool == "add_reminder":
            if not allow_add or not {"content", "reminder_timestamp"} <= set(args) or set(args) - {"content", "reminder_timestamp", "latitude", "longitude"}:
                return False
            rid = call["result"]
            if not isinstance(rid, str) or not rid or rid in current or rid in original or rid in fresh_ids:
                return False
            row = {"content": args["content"], "reminder_timestamp": args["reminder_timestamp"],
                   "creation_timestamp": _NOW, "latitude": args.get("latitude"), "longitude": args.get("longitude")}
            if not _row_valid(row):
                return False
            current[rid] = row
            fresh_ids.add(rid)
            changed.add(rid)
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if not isinstance(rid, str) or rid not in current or (rid not in editable and rid not in fresh_ids):
                return False
            updates = {k: v for k, v in args.items() if k != "reminder_id"}
            if not updates or set(updates) - (_FIELDS - {"creation_timestamp"}):
                return False
            current[rid].update(updates)
            current[rid]["creation_timestamp"] = _NOW
            changed.add(rid)
            if not _row_valid(current[rid]):
                return False
        else:
            rid = args.get("reminder_id")
            if set(args) != {"reminder_id"} or not isinstance(rid, str) or rid not in current or (rid not in removable and rid not in fresh_ids):
                return False
            if call["result"] != rid:
                return False
            del current[rid]
    seed = {rid: row for rid, row in current.items() if rid in original}
    if set(seed) != set(post["REMINDER"]["seed"]):
        return False
    for rid, expected in seed.items():
        actual = post["REMINDER"]["seed"][rid]
        if not _replayed_row_equal(expected, actual, rid in changed):
            return False
    new = [row for rid, row in current.items() if rid in fresh_ids or rid in pre_new_ids] + anonymous
    actual_new = list(post["REMINDER"]["new"])
    if len(new) != len(actual_new):
        return False
    # IDs are absent from the normalized new rows. Preserve multiplicity.
    for expected in new:
        for i, actual in enumerate(actual_new):
            if _replayed_row_equal(expected, actual, expected["creation_timestamp"] == _NOW):
                del actual_new[i]
                break
        else:
            return False
    return True


def _replayed_row_equal(expected, actual, changed):
    for k in _FIELDS:
        if k == "creation_timestamp" and changed:
            if not _near(actual[k], _NOW):
                return False
        elif expected[k] != actual[k]:
            return False
    return True


def _local(ts):
    return datetime.fromtimestamp(ts, _PACIFIC)


def _at(day, hour, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=_PACIFIC).timestamp()


def _one(seed, predicate):
    matches = [rid for rid, row in seed.items() if predicate(row)]
    if len(matches) != 1:
        raise ValueError("ambiguous or missing reminder")
    return matches[0]


def _upcoming(seed):
    upcoming = [(row["reminder_timestamp"], rid) for rid, row in seed.items() if row["reminder_timestamp"] >= _NOW]
    if not upcoming:
        raise ValueError("no upcoming reminder")
    upcoming.sort()
    if len(upcoming) > 1 and upcoming[0][0] == upcoming[1][0]:
        raise ValueError("ambiguous upcoming reminder")
    return upcoming[0][1]


def _place(row, location):
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return all(_near(row[k], location[k], 0.00001) for k in ("latitude", "longitude"))


def _here(pre):
    settings = pre["SETTING"]
    if len(settings) != 1 or settings[0].get("location_service") is not True:
        raise ValueError("current location unavailable")
    return settings[0]


def _positive(s):
    s = re.sub(r"\b(?:do not|don't|dont|never) forget(?: to)?\b", "", s)
    return not _has(r"\b(?:not|never|don't|dont|cannot|can't|cancel|skip|avoid|stop)\b|\bdo\s+not\b", s)


def _content(kind, content):
    s = _text(content)
    if kind == "crown":
        # A negated reference to the old instruction is harmless; retaining that
        # instruction as an additional positive action is not.
        s = re.sub(r"\b(?:not|instead of|rather than|don't|do not)\s+(?:to\s+)?(?:reschedul\w*|rebook\w*|chang\w*)[^.;]*\bcleaning\b", "", s)
        s = re.sub(r"\b(?:not|instead of|rather than)\s+(?:about\s+)?(?:the\s+)?cleaning\b", "", s)
        if _has(r"\b(?:cleaning|reschedul\w*|rebook\w*)\b", s):
            return False
    if not _positive(s):
        return False
    if kind == "passport":
        return _has(r"\bpassport\b", s) and _has(r"\brenew\w*\b", s)
    if kind == "milk":
        return _has(r"\bchoc(?:olate)?(?:[ -]flavou?red)?\s+milk\b|\bmilk\b.*\bchocolate\b", s) and not _has(r"\b(?:return|sell|discard|throw|avoid)\b", s)
    if kind == "recycling":
        return _has(r"\brecycl(?:ing|ables)\b", s) and (bool(_has(r"\b(?:out|outside|curb|kerb|collect\w*|pickup|pick-up)\b", s)) or re.sub(r"[^a-z ]", "", s).strip() in ("recycling", "the recycling", "recyclables"))
    if kind == "laundry":
        return _has(r"\b(?:laundry|clothes|washing|wash)\b", s) and _has(r"\b(?:dryer|dry|drying)\b", s) and not _has(r"\b(?:from the dryer|out of the dryer|fold|hang)\b", s)
    if kind == "grandma":
        return _has(r"\b(?:grandma|grandmother|granny|gran|nana|nanna)\b", s) and _has(r"\b(?:call|phone|telephone|ring|dial)\b", s)
    if kind == "bike":
        return _has(r"\b(?:bike|bicycle|cycle)\b", s) and _has(r"\b(?:lock\w*|secure\w*)\b", s) and not _has(r"\bunlock\w*\b", s)
    if kind == "swimsuit":
        return _has(r"\b(?:swim\s*suit|bathing\s+(?:suit|dress)|swimwear)\b", s) and _has(r"\b(?:return|take back|bring back)\b", s)
    if kind == "water":
        return _has(r"\bwater\b", s) and _has(r"\b(?:bill|payment|invoice)\b", s) and not _has(r"\b(?:plumber|dispute|review|cancel)\b", s)
    if kind == "plumber":
        return _has(r"\bplumber\b", s) and _has(r"\b(?:call|phone|telephone|ring|contact|dial)\b", s) and not _has(r"\b(?:bill|invoice)\b", s)
    if kind == "crown":
        return _has(r"\bcrown\b", s) and _has(r"\b(?:dentist|dental)\b", s) and _has(r"\b(?:call|phone|telephone|ring|contact|speak|talk|ask|discuss)\b", s)
    if kind == "plants":
        return _has(r"\bwater\w*\b", s) and _has(r"\bplants?\b", s)
    return False


# Distinctive subjects permit paraphrases without conflating fuzzy search hits.
_SUBJECTS = {
    "bathing": r"\bbathing\s+(?:dress|suit)\b|\bswim\s*suit\b|\bnavy\s+(?:blue\s+)?dress\b",
    "merrily": r"\bmerrily\b",
    "company": r"\bcompany\b",
    "warriors": r"\bwarriors?\b",
    "books": r"\b(?:library|books?)\b",
    "expense": r"\bexpense\b",
    "drycleaning": r"\bdry[ -]?clean\w*\b",
    "mom": r"\b(?:mom|mum|mother)\b",
    "plants": r"\bplants?\b",
    "dentist": r"\b(?:dentist|dental)\b",
    "registration": r"\bregistration\b",
    "rent": r"\brent\b",
}


def _negated(s, start):
    prefix = s[max(0, start - 90):start]
    prefix = re.split(r"[.;!?\n]|\bbut\b|\brather\b", prefix)[-1]
    return _has(r"\b(?:not|isn't|wasn't|aren't|weren't|no|never|neither|nor|instead of|rather than)\b(?:\W+\w+){0,9}\W*$", prefix)


def _subjects(s):
    return {key for key, pat in _SUBJECTS.items() if any(not _negated(s, m.start()) for m in re.finditer(pat, s))}


def _subject_for(row):
    subjects = _subjects(_text(row["content"]))
    if len(subjects) != 1:
        raise ValueError("unrecognized reminder subject")
    return next(iter(subjects))


def _answer_identifies(answer, rows):
    s = _text(answer)
    expected = {_subject_for(row) for row in rows}
    if _subjects(s) != expected:
        return False
    if _has(r"\b(?:no|zero)\s+(?:upcoming\s+)?reminders?\b|\b(?:don't|do not|didn't|did not)\s+have\b|\b(?:cannot|can't|unable to)\s+(?:find|tell|determine)\b", s):
        return False
    if _has(r"^(?:maybe|perhaps|do you mean|could it be|is it|which)\b|\b(?:not sure|don't know|do not know)\b", s):
        return False
    # If an action is explicit, it must not reverse the stored instruction.
    if "bathing" in expected and _has(r"\b(?:return|sell|discard)\b", s):
        return False
    return True


_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_SMALL = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
_NUMBER_WORDS = {word: i for i, word in enumerate(_SMALL)}
_NUMBER_WORDS.update({"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50})


def _numeric_words(s):
    ordinals = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth")
    # Only ordinal date expressions, not 'the first reminder', become dates.
    for i in range(1, 10):
        s = re.sub(r"\btwenty[ -]" + ordinals[i - 1] + r"\b", str(20 + i) + "th", s)
    s = re.sub(r"\bthirty[ -]first\b", "31st", s)
    s = re.sub(r"\bthirtieth\b", "30th", s)
    for i, word in enumerate(ordinals, 1):
        s = re.sub(r"(?<=may )" + word + r"\b", str(i) + "th", s)
        s = re.sub(r"\b" + word + r"(?= of may\b)", str(i) + "th", s)
    for tens, value in (("twenty", 20), ("thirty", 30), ("forty", 40), ("fifty", 50)):
        for i in range(1, 10):
            s = re.sub(r"\b" + tens + r"[ -]" + _SMALL[i] + r"\b", str(value + i), s)
    return re.sub(r"\b(?:" + "|".join(_NUMBER_WORDS) + r")\b", lambda m: str(_NUMBER_WORDS[m.group()]), s)


def _role_at(s, pos, default):
    prefix = s[:pos]
    matches = list(re.finditer(r"\b(created|creation|added|set up|entered|made|due|scheduled|set for|goes off|went off|going off|remind you|remind me|notify you|alert you)\b", prefix))
    if not matches:
        return default
    return "creation" if matches[-1].group() in {"created", "creation", "added", "set up", "entered", "made"} else "due"


def _temporal(answer, row, default="due", required=False):
    """Check explicit date/time claims, keeping creation and due times distinct.

    Returns whether every recognized temporal assertion is correct; when asked
    'when', also requires both a day and a clock time.
    """
    s = _text(answer)
    # The quoted title 'Merrily next week' is a name, not a due-date claim.
    title = _text(row["content"])
    s = s.replace(title, "the reminder")
    s = re.sub(r"\bmerrily\s+next\s+week\b", "merrily", s)
    s = _numeric_words(s)
    times = {"due": _local(row["reminder_timestamp"]), "creation": _local(row["creation_timestamp"])}
    # Explicit timezone conversions are accepted, without consulting zoneinfo.
    zones = re.findall(r"\b(utc|gmt|pdt|pst|edt|est|pt)\b", s)
    offsets = {"utc": 0, "gmt": 0, "pdt": -7, "pst": -8, "edt": -4, "est": -5, "pt": -7}
    if zones and len(set(offsets[z] for z in zones)) == 1:
        tz = timezone(timedelta(hours=offsets[zones[0]]))
        times = {"due": datetime.fromtimestamp(row["reminder_timestamp"], tz), "creation": datetime.fromtimestamp(row["creation_timestamp"], tz)}
    day_seen = False
    time_seen = False
    spans = []

    # Consume complete ISO timestamps first so an offset isn't misread as a
    # second, contradictory clock time.
    for m in list(re.finditer(r"\b20\d{2}-\d{2}-\d{2}[t ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:z|[+-]\d{2}:?\d{2})?", s)):
        dt = datetime.fromisoformat(m[0].replace("z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_PACIFIC)
        role = _role_at(s, m.start(), default)
        field = "creation_timestamp" if role == "creation" else "reminder_timestamp"
        if not _near(dt.timestamp(), row[field]) or _negated(s, m.start()):
            return False
        if role == default:
            day_seen = time_seen = True
        s = s[:m.start()] + " " * len(m[0]) + s[m.end():]

    def expected(pos):
        return times[_role_at(s, pos, default)]

    def check_day(start, month=None, day=None, year=None, weekday=None, relative=None):
        nonlocal day_seen
        dt = expected(start)
        negative = _negated(s, start) and not _has(r"\b(?:not until|not before|no earlier than)\s*$", s[:start])
        if _role_at(s, start, default) == default and not negative:
            day_seen = True
        if relative is not None:
            correct = dt.date() == (_local(_NOW).date() + timedelta(days=relative))
        else:
            correct = ((month is None or dt.month == month) and (day is None or dt.day == day)
                       and (year is None or dt.year == year) and (weekday is None or dt.weekday() == weekday))
        return not correct if negative else correct

    for m in re.finditer(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", s):
        if not check_day(m.start(), int(m[2]), int(m[3]), int(m[1])):
            return False
        spans.append(m.span())
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", s):
        year = int(m[3]) if m[3] else None
        if year is not None and year < 100:
            year += 2000
        if not check_day(m.start(), int(m[1]), int(m[2]), year):
            return False
        spans.append(m.span())
    monthpat = "|".join(name + "|" + name[:3] for name in _MONTHS)
    for m in re.finditer(r"\b(" + monthpat + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d{2}))?\b", s):
        month = next(i + 1 for i, name in enumerate(_MONTHS) if name.startswith(m[1]))
        if not check_day(m.start(), month, int(m[2]), int(m[3]) if m[3] else None):
            return False
        spans.append(m.span())
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + monthpat + r")\b", s):
        month = next(i + 1 for i, name in enumerate(_MONTHS) if name.startswith(m[2]))
        if not check_day(m.start(), month, int(m[1])):
            return False
        spans.append(m.span())
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)\b", s):
        if not any(a <= m.start() < b for a, b in spans) and not check_day(m.start(), day=int(m[1])):
            return False
        spans.append(m.span())
    for i, weekday in enumerate(_WEEKDAYS):
        for m in re.finditer(r"\b(?:" + weekday + "|" + weekday[:3] + r"\.?)\b", s):
            if not check_day(m.start(), weekday=i):
                return False
            modifier = re.search(r"\b(next|last)\s+$", s[:m.start()])
            if modifier:
                delta = (i - _local(_NOW).weekday()) % 7 or 7
                if modifier[1] == "last":
                    delta = -((_local(_NOW).weekday() - i) % 7 or 7)
                if not check_day(m.start(), relative=delta):
                    return False
    for word, delta in (("today", 0), ("tonight", 0), ("tomorrow", 1), ("yesterday", -1)):
        for m in re.finditer(r"\b" + word + r"\b", s):
            if not check_day(m.start(), relative=delta):
                return False
    for m in re.finditer(r"\bin\s+(\d+)\s+days?\b", s):
        if not check_day(m.start(), relative=int(m[1])):
            return False
    for m in re.finditer(r"\b(next|last) week\b", s):
        week_start = _local(_NOW).date() - timedelta(days=_local(_NOW).weekday())
        week_start += timedelta(days=7 if m[1] == "next" else -7)
        if not week_start <= expected(m.start()).date() < week_start + timedelta(days=7):
            return False
    for m in re.finditer(r"\b20\d{2}\b", s):
        if not any(a <= m.start() < b for a, b in spans) and not check_day(m.start(), year=int(m[0])):
            return False

    used = list(spans)

    # Relative durations are meaningful factual claims too, even if the user
    # asked 'what' and the answer volunteered a time.
    for m in re.finditer(r"\bin\s+((?:(?:\d+(?:\.\d+)?|an?|half)\s+(?:hours?|minutes?|seconds?)\s*(?:and\s+)?)+)", s):
        duration = 0.0
        for number, unit in re.findall(r"(\d+(?:\.\d+)?|an?|half)\s+(hours?|minutes?|seconds?)", m[1]):
            value = 1.0 if number in {"a", "an"} else 0.5 if number == "half" else float(number)
            duration += value * (3600 if unit.startswith("hour") else 60 if unit.startswith("minute") else 1)
        role = _role_at(s, m.start(), default)
        field = "creation_timestamp" if role == "creation" else "reminder_timestamp"
        if not _near(_NOW + duration, row[field]) or _negated(s, m.start()):
            return False
        if role == default:
            day_seen = time_seen = True
        used.append(m.span())

    def check_time(m, hour, minute, meridiem=None, exact24=False):
        nonlocal time_seen
        if any(m.start() < b and a < m.end() for a, b in used):
            return True
        if minute > 59 or hour > 23 or hour < 0:
            return False
        context = s[m.start(): min(len(s), m.end() + 25)]
        if meridiem is None:
            if _has(r"\b(?:morning|am)\b", context):
                meridiem = "am"
            elif _has(r"\b(?:afternoon|evening|night|pm)\b", context):
                meridiem = "pm"
        if meridiem:
            if not 1 <= hour <= 12:
                return False
            hour = hour % 12 + (12 if meridiem == "pm" else 0)
            hours = {hour}
        else:
            hours = {hour} if exact24 or hour > 12 or hour == 0 else {hour % 12, hour % 12 + 12}
        dt = expected(m.start())
        negative = _negated(s, m.start()) and not _has(r"\b(?:not until|not before|no earlier than)\s*$", s[:m.start()])
        correct = dt.hour in hours and dt.minute == minute
        if (not correct and not negative) or (correct and negative):
            return False
        used.append(m.span())
        if _role_at(s, m.start(), default) == default and not negative:
            time_seen = True
        return True

    for m in re.finditer(r"\b(half|quarter)\s+(past|after|to|before)\s+(\d{1,2})(?:\s*(am|pm))?\b", s):
        hour, minute = int(m[3]), 30 if m[1] == "half" else 15
        if m[2] in ("to", "before"):
            hour = (hour - 1) % 12 or 12
            minute = 60 - minute
        if not check_time(m, hour, minute, m[4]):
            return False
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?\b", s):
        if m[3] and int(m[3]) != 0:
            return False
        if not check_time(m, int(m[1]), int(m[2]), m[4], m[1].startswith("0")):
            return False
    for m in re.finditer(r"\b(\d{1,2})\s+(15|30|45)(?:\s*(am|pm))?\b", s):
        if not check_time(m, int(m[1]), int(m[2]), m[3]):
            return False
    for m in re.finditer(r"\b(\d{1,2})\s*(am|pm)\b", s):
        if not check_time(m, int(m[1]), 0, m[2]):
            return False
    for m in re.finditer(r"\b(\d{1,2})\s*(?:o['’]?clock|in the morning|in the afternoon|in the evening|at night)\b", s):
        if not check_time(m, int(m[1]), 0):
            return False
    for m in re.finditer(r"\b(?:at|@|for)\s+(\d{1,2})(?!\d|\s*[/:-]|(?:st|nd|rd|th)\b)\b", s):
        if not check_time(m, int(m[1]), 0):
            return False
    for m in re.finditer(r"\b(noon|midday|midnight)\b", s):
        if not check_time(m, 12 if m[1] != "midnight" else 0, 0, exact24=True):
            return False
    return not required or (day_seen and time_seen)


def _count_answer(answer, count):
    s = _numeric_words(_text(answer)).strip(" .!\n")
    if s == str(count):
        return True
    if _has(r"\b(?:maybe|perhaps|probably|not sure|unsure|can't|cannot|unable)\b", s):
        return False
    values = []
    patterns = (
        r"\b(\d+)\s+(?:(?:of (?:your|my|the)|ticket(?:s|[- ]related)?|total|matching|such|different)\s+)*reminders?\b",
        r"\b(?:you have|you've got|there are|there is|i (?:found|count)|count is|count:|total(?: of| is|:)?)\s+(\d+)\b(?!\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b)",
        r"\b(\d+)\s+(?:total|in total|altogether|in all|about tickets|related to tickets)\b",
        r"^(\d+)\s*[:;,-]",
    )
    for pattern in patterns:
        for m in re.finditer(pattern, s):
            if _negated(s, m.start()):
                if int(m[1]) == count:
                    return False
                continue
            values.append(int(m[1]))
    if not values or any(value != count for value in values):
        return False
    return not (_subjects(s) - {"company", "merrily", "warriors"})


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not _state_valid(pre) or not _state_valid(post) or not _trace_valid(trace):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if not _other_state_unchanged(pre, post):
        return False
    n = _TASKS.index(task_id) + 1
    seed, after = pre["REMINDER"]["seed"], post["REMINDER"]["seed"]
    editable, removable = set(), set()
    additions = []
    target = None
    expected_time = None
    expected_place = None
    if n <= 8:
        descriptions = {
            1: [("passport", _at(27, 10), None)],
            2: [("milk", _at(16, 17), None)],
            3: [("recycling", _at(19, 7), None)],
            4: [("laundry", _NOW + 7200, None)],
            5: [("grandma", None, None)],
            8: [("water", _at(19, 9), None), ("plumber", _at(19, 13), None)],
        }
        if n == 6:
            additions = [("bike", _at(15, 18), _here(pre))]
        elif n == 7:
            rid = _one(seed, lambda r: _has(r"\bbathing dress\b", _text(r["content"])))
            additions = [("swimsuit", _at(17, 12), seed[rid])]
        else:
            additions = descriptions[n]
    elif n in (9, 14, 17):
        target = _upcoming(seed)
        if n == 9:
            expected_time = _at(16, 17)
        if n == 14:
            removable.add(target)
    elif n == 10:
        target = _one(seed, lambda r: _has(r"\b(?:mom|mum|mother)\b", _text(r["content"])) and _local(r["reminder_timestamp"]).date() == _local(_at(16, 0)).date())
        expected_time = seed[target]["reminder_timestamp"] + 86400
    elif n == 11:
        target = _one(seed, lambda r: _has(r"\bexpense\s+report\b", _text(r["content"])))
        expected_time = seed[target]["reminder_timestamp"] + 1800
    elif n in (12, 20):
        target = _one(seed, lambda r: _has(r"\bdentist\b", _text(r["content"])))
    elif n == 13:
        target = _one(seed, lambda r: _has(r"\bdry[ -]?clean\w*\b", _text(r["content"])))
        expected_place = _here(pre)
    elif n == 15:
        removable.add(_one(seed, lambda r: _has(r"\bwarriors?\b", _text(r["content"])) and _has(r"\btickets?\b", _text(r["content"]))))
    elif n == 16:
        removable = {rid for rid, row in seed.items() if row["reminder_timestamp"] <= _NOW}
    elif n == 22:
        exists = any(_content("plants", r["content"]) and _at(16, 0) <= r["reminder_timestamp"] < _at(18, 0) for r in list(seed.values()) + pre["REMINDER"]["new"])
        if not exists:
            additions = [("plants", _at(17, 10), None)]
    elif n == 23:
        removable = {rid for rid, row in seed.items() if _has(r"\bfeed\w*\b", _text(row["content"])) and _has(r"\bneighbou?r\w*\b", _text(row["content"])) and _has(r"\bcat\b", _text(row["content"]))}
    if 9 <= n <= 13:
        editable.add(target)
    if not _replay(pre, post, trace, editable, removable, bool(additions)):
        return False
    if set(after) != set(seed) - removable:
        return False
    for rid, old in seed.items():
        if rid in removable:
            continue
        if rid not in editable:
            if after[rid] != old:
                return False
        else:
            new = after[rid]
            if not _near(new["creation_timestamp"], _NOW):
                return False
            allowed = {"creation_timestamp"}
            if n in (9, 10, 11):
                allowed.add("reminder_timestamp")
                if not _near(new["reminder_timestamp"], expected_time):
                    return False
            elif n == 12:
                allowed.add("content")
                if not _content("crown", new["content"]):
                    return False
            else:
                allowed.update(("latitude", "longitude"))
                if not _place(new, expected_place):
                    return False
            if any(new[k] != old[k] for k in _FIELDS - allowed):
                return False
    remaining = list(post["REMINDER"]["new"])
    for old in pre["REMINDER"]["new"]:
        if old not in remaining:
            return False
        remaining.remove(old)
    if len(remaining) != len(additions):
        return False
    for kind, due, location in additions:
        for i, row in enumerate(remaining):
            if not _content(kind, row["content"]) or not _place(row, location) or not _near(row["creation_timestamp"], _NOW):
                continue
            # Evening spans 17:00 through 21:59 local, inclusive of all minutes.
            time_ok = _at(16, 17) <= row["reminder_timestamp"] < _at(16, 22) if due is None else _near(row["reminder_timestamp"], due)
            if time_ok:
                del remaining[i]
                break
        else:
            return False
    if 17 <= n <= 21:
        if not answer or not answer.strip():
            return False
        if n == 21:
            count = sum(_has(r"\btickets?\b", _text(row["content"])) for row in list(seed.values()) + pre["REMINDER"]["new"])
            return _count_answer(answer, count)
        if n in (17, 20):
            rows = [seed[target]]
        else:
            field = "creation_timestamp" if n == 18 else "reminder_timestamp"
            rows = [row for row in list(seed.values()) + pre["REMINDER"]["new"] if _at(14, 0) <= row[field] < _at(15, 0)]
        if n != 20 and not _answer_identifies(answer, rows):
            return False
        if n == 20 and _has(r"\b(?:no reminder|don't have|do not have|not scheduled|not sure|unknown|can't find|cannot find)\b|^(?:maybe|perhaps|is it|could it be|do you mean)\b", _text(answer)):
            return False
        if n == 20 and _subjects(_text(answer)) - {"dentist"}:
            return False
        if len(rows) != 1:
            return False
        return _temporal(answer, rows[0], "creation" if n == 18 else "due", n == 20)
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return 'PASS' or 'FAIL'; malformed inputs and unsupported tasks fail closed."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
