"""Deterministic, self-contained grader for the 23 reminder tasks.

No fixture files, system clock, timezone database, or external services are read.
The public boundary deliberately fails closed on malformed episodes.
"""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
import math
import re
import unicodedata


_NOW = 1778862600.0  # Device clock established by the supplied episode traces.
_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
_COLUMNS = _FIELDS | {"reminder_id"}
_WRITES = {"add_reminder", "modify_reminder", "remove_reminder"}
_TOOLS = _WRITES | {"search_reminder", "get_current_timestamp", "timestamp_to_datetime_info",
                    "datetime_info_to_timestamp", "shift_timestamp", "get_current_location"}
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


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _close(a, b, tolerance=60.0):
    return _number(a) and _number(b) and abs(a - b) <= tolerance


def _local(timestamp):
    """America/Los_Angeles, using the post-2007 US DST rules, without tzdb I/O."""
    utc = datetime.fromtimestamp(timestamp, timezone.utc).replace(tzinfo=None)
    year = utc.year
    march = date(year, 3, 8)
    november = date(year, 11, 1)
    start = datetime.combine(march + timedelta(days=(6 - march.weekday()) % 7), datetime.min.time())
    end = datetime.combine(november + timedelta(days=(6 - november.weekday()) % 7), datetime.min.time())
    dst = start + timedelta(hours=10) <= utc < end + timedelta(hours=9)
    return utc - timedelta(hours=7 if dst else 8)


def _stamp(day, hour=0, minute=0, second=0):
    local = datetime(day.year, day.month, day.day, hour, minute, second)
    # Both candidates are checked against the same conversion, including DST boundaries.
    for offset in (7, 8):
        candidate = (local + timedelta(hours=offset)).replace(tzinfo=timezone.utc).timestamp()
        if _local(candidate) == local:
            return candidate
    raise ValueError("Nonexistent local time")


def _weekday(day, weekday):
    return day + timedelta(days=(weekday - day.weekday()) % 7)


def _norm(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-")
    text = re.sub(r"\ba\s*\.\s*m\s*\.?", "am", text)
    text = re.sub(r"\bp\s*\.\s*m\s*\.?", "pm", text)
    return re.sub(r"\s+", " ", text).strip()


def _has(text, pattern):
    return re.search(pattern, text) is not None


def _frozen(value):
    if isinstance(value, dict):
        return tuple(sorted((k, _frozen(v)) for k, v in value.items()))
    if isinstance(value, list):
        return tuple(_frozen(v) for v in value)
    return value


def _same_rows(a, b):
    return Counter(_frozen(r) for r in a) == Counter(_frozen(r) for r in b)


def _row_ok(row):
    if not isinstance(row, dict) or set(row) != _FIELDS:
        return False
    if not isinstance(row["content"], str) or not row["content"].strip():
        return False
    if not all(_number(row[k]) for k in ("creation_timestamp", "reminder_timestamp")):
        return False
    # Check timestamp representability, too; bool, NaN and infinity are never timestamps.
    _local(row["creation_timestamp"])
    _local(row["reminder_timestamp"])
    for key, limit in (("latitude", 90), ("longitude", 180)):
        v = row[key]
        if v is not None and (not _number(v) or not -limit <= v <= limit):
            return False
    return True


def _state_ok(state):
    if not isinstance(state, dict) or not {"REMINDER", "SETTING", "CONTACT", "MESSAGING", "SANDBOX"} <= set(state):
        return False
    r = state["REMINDER"]
    if not isinstance(r, dict) or set(r) != {"seed", "new", "columns", "id_anomalies"}:
        return False
    if not isinstance(r["columns"], list) or len(r["columns"]) != 6 or set(r["columns"]) != _COLUMNS:
        return False
    if r["id_anomalies"] != [] or not isinstance(r["seed"], dict) or not isinstance(r["new"], list):
        return False
    if not all(isinstance(k, str) and k and _row_ok(v) for k, v in r["seed"].items()):
        return False
    if not all(_row_ok(v) for v in r["new"]):
        return False
    if not all(isinstance(state[k], list) for k in ("SETTING", "CONTACT", "MESSAGING")):
        return False
    return isinstance(state["SANDBOX"], dict)


def _other_state_same(pre, post):
    if set(pre) != set(post):
        return False
    for key in pre:
        if key == "REMINDER":
            continue
        if key in {"SETTING", "CONTACT", "MESSAGING"}:
            if not _same_rows(pre[key], post[key]):
                return False
        elif pre[key] != post[key]:
            return False
    return True


def _trace_clock(trace):
    now = None
    for call in trace:
        if (not isinstance(call, dict) or not isinstance(call.get("tool"), str)
                or not isinstance(call.get("args"), dict) or type(call.get("ok")) is not bool
                or "result" not in call or "error" not in call):
            raise ValueError("Malformed trace")
        if call["ok"]:
            if call["tool"] not in _TOOLS or call["error"] is not None:
                raise ValueError("Invalid successful call")
            if call["tool"] == "get_current_timestamp":
                t = call["result"]
                if not _number(t):
                    raise ValueError("Invalid clock")
                _local(t)
                if now is None:
                    now = t
    return _NOW if now is None else now


def _replay(pre, post, trace, now):
    """Check write provenance, including corrections and deleted temporary additions.

    The snapshot deliberately strips IDs from new rows. Trace return values retain
    those IDs, so replay them and compare the surviving new rows as a multiset.
    """
    before = pre["REMINDER"]
    live = {key: dict(row) for key, row in before["seed"].items()}
    original = set(live)
    touched = set()
    clock = now
    for call in trace:
        if not call["ok"]:
            continue
        tool, args = call["tool"], call["args"]
        if tool == "get_current_timestamp":
            clock = call["result"]
            if clock < now or clock - now > 86400:
                return False
        elif tool == "add_reminder":
            if not {"content", "reminder_timestamp"} <= set(args) or set(args) - (_FIELDS - {"creation_timestamp"}):
                return False
            key = call["result"]
            if not isinstance(key, str) or not key or key in live or key in original:
                return False
            row = dict(content=args["content"], reminder_timestamp=args["reminder_timestamp"],
                       creation_timestamp=clock, latitude=args.get("latitude"), longitude=args.get("longitude"))
            if not _row_ok(row):
                return False
            live[key] = row
            touched.add(key)
        elif tool == "modify_reminder":
            key = args.get("reminder_id")
            changes = {k: v for k, v in args.items() if k != "reminder_id"}
            if not isinstance(key, str) or key not in live or not changes or set(changes) - (_FIELDS - {"creation_timestamp"}):
                return False
            live[key].update(changes)
            live[key]["creation_timestamp"] = clock
            if not _row_ok(live[key]):
                return False
            touched.add(key)
        elif tool == "remove_reminder":
            key = args.get("reminder_id")
            if set(args) != {"reminder_id"} or not isinstance(key, str) or key not in live or call["result"] != key:
                return False
            del live[key]

    def matches(expected, actual, changed):
        for field in _FIELDS:
            if field == "creation_timestamp" and changed:
                if not _close(expected[field], actual[field]):
                    return False
            elif expected[field] != actual[field]:
                return False
        return True

    after = post["REMINDER"]
    expected_seed = {k: v for k, v in live.items() if k in original}
    if set(expected_seed) != set(after["seed"]):
        return False
    if not all(matches(v, after["seed"][k], k in touched) for k, v in expected_seed.items()):
        return False
    # Existing anonymous rows have no tool-addressable ID in the supplied format.
    expected_new = [(r, False) for r in before["new"]]
    expected_new += [(v, True) for k, v in live.items() if k not in original]
    unmatched = list(after["new"])
    for expected, changed in expected_new:
        index = next((i for i, row in enumerate(unmatched) if matches(expected, row, changed)), None)
        if index is None:
            return False
        unmatched.pop(index)
    return not unmatched


def _negated(text, start):
    prefix = text[max(0, start - 100):start]
    prefix = re.split(r"[,.;!?\n]|\b(?:but|however)\b", prefix)[-1]
    prefix = re.sub(r"\b(?:do not|don't|dont|never) forget\b", "remember", prefix)
    return _has(prefix, r"\b(?:not|no|never|without|neither|isn't|isnt|aren't|arent|don't|dont|doesn't|doesnt|"
                        r"didn't|didnt|wasn't|wasnt|won't|wont|cannot|can't|cant|instead of|rather than|except)\b")


_TOPICS = {
    "passport": r"\bpassport\b",
    "milk": r"\bchocolate\s+milk\b",
    "recycling": r"\brecycl(?:e|ing|ables?)\b",
    "laundry": r"\b(?:laundry|clothes|clothing|washing)\b",
    "grandma": r"\b(?:grandma|grandmother|granny|nana|nan)\b",
    "bike": r"\b(?:bike|bicycle|cycle)\b",
    "swimsuit": r"\b(?:swim\s*suit|bathing\s+suit|swimwear)\b",
    "water": r"\bwater\s+(?:utility\s+)?bill\b",
    "plumber": r"\bplumber\b",
    "bathing": r"\bbathing\s+dress\b",
    "expense": r"\bexpense\s+report\b",
    "drycleaning": r"\bdry[ -]?clean(?:ing|ers?)\b",
    "mom": r"\b(?:mom|mum|mother)\b",
    "plants": r"\bplants?\b",
    "dentist": r"\b(?:dentist|dental)\b",
    "warriors": r"\bwarriors?\b",
    "company": r"\bcompany\b",
    "merrily": r"\bmerrily\b",
    "books": r"\b(?:library|books?)\b",
    "registration": r"\b(?:car|vehicle|auto)\s+registration\b",
    "rent": r"\brent\b",
    "cat": r"\bcat\b",
}


def _topic(text, topic):
    return _has(text, _TOPICS[topic])


def _affirmed_topic(text, topic):
    return any(not _negated(text, m.start()) for m in re.finditer(_TOPICS[topic], text))


def _content(text, kind):
    s = _norm(text)
    if not _affirmed_topic(s, kind):
        return False
    clean = re.sub(r"\b(?:do not|don't|dont|never) forget\b", "remember", s)
    if _has(clean, r"\b(?:skip|cancel|avoid|don't|dont|do not|never)\b"):
        return False
    related = {kind}
    if kind == "swimsuit":
        related.add("bathing")
    if any(topic not in related and _affirmed_topic(s, topic) for topic in _TOPICS):
        return False
    if kind == "passport":
        return _has(s, r"\brenew(?:al|ing)?\b")
    if kind == "milk":
        return not _has(s, r"\b(?:return|discard|throw|sell|drink|make|mix|donate)\b")
    if kind == "recycling":
        return (_has(s, r"\b(?:out|curb|kerb|take|put|bring|collect|collection|pickup|bin|bins)\b")
                or re.fullmatch(r"(?:the )?recycling(?: reminder)?[.!]?", s) is not None)
    if kind == "laundry":
        return (_has(s, r"\b(?:dryer|tumble[ -]?dry(?:er)?)\b")
                and not _has(s, r"\b(?:from|out of) (?:the )?dryer\b|\b(?:empty|unload|remove|fold|hang)\b"))
    if kind == "grandma":
        return _has(s, r"\b(?:call|phone|telephone|ring|dial|contact)\b")
    if kind == "bike":
        return _has(s, r"\b(?:lock|secure|padlock|chain)\b") and not _has(s, r"\bunlock\b")
    if kind == "swimsuit":
        return _has(s, r"\b(?:return|bring back|take back|give back)\b")
    if kind == "water":
        return not _topic(s, "plumber") and not _has(s, r"\b(?:dispute|cancel|ignore|read)\b")
    if kind == "plumber":
        return _has(s, r"\b(?:call|phone|telephone|ring|contact|dial)\b") and not _topic(s, "water")
    if kind == "plants":
        return _has(s, r"\b(?:water|watering|irrigate|irrigation)\b")
    return True


def _crown_content(text):
    s = _norm(text)
    if not _affirmed_topic(s, "dentist") or not _has(s, r"\bcrown\b"):
        return False
    for m in re.finditer(r"\b(?:cleaning|reschedul\w*)\b", s):
        if not _negated(s, m.start()):
            return False
    crown = re.search(r"\bcrown\b", s)
    return not _negated(s, crown.start()) and not _has(s, r"\b(?:cancel|skip|avoid)\b")


def _location(pre):
    settings = pre["SETTING"]
    if len(settings) != 1 or not isinstance(settings[0], dict):
        raise ValueError("Ambiguous device")
    row = settings[0]
    if row.get("location_service") is not True:
        raise ValueError("Location unavailable")
    lat, lon = row["latitude"], row["longitude"]
    if not _number(lat) or not _number(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Invalid location")
    return lat, lon


def _loc_matches(row, coords):
    if coords is None:
        return row["latitude"] is None and row["longitude"] is None
    return _close(row["latitude"], coords[0], 1e-5) and _close(row["longitude"], coords[1], 1e-5)


def _one(seed, predicate):
    matches = [(k, r) for k, r in seed.items() if predicate(r)]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous reminder")
    return matches[0]


def _upcoming(seed, now):
    future = [(k, r) for k, r in seed.items() if r["reminder_timestamp"] >= now]
    if not future:
        raise ValueError("No upcoming reminder")
    earliest = min(r["reminder_timestamp"] for _, r in future)
    return _one(seed, lambda r: r["reminder_timestamp"] == earliest)


def _unchanged(pre, post):
    return pre["seed"] == post["seed"] and _same_rows(pre["new"], post["new"])


def _added(pre, post, requirements):
    if pre["seed"] != post["seed"]:
        return False
    rows = list(post["new"])
    for row in pre["new"]:
        if row not in rows:
            return False
        rows.remove(row)
    if len(rows) != len(requirements):
        return False
    for kind, when, coords in requirements:
        def match(row):
            time_ok = when(row["reminder_timestamp"]) if callable(when) else _close(row["reminder_timestamp"], when)
            return _content(row["content"], kind) and time_ok and _loc_matches(row, coords)
        index = next((i for i, row in enumerate(rows) if match(row)), None)
        if index is None:
            return False
        rows.pop(index)
    return not rows


def _modified(pre, post, key, allowed, predicate):
    if set(pre["seed"]) != set(post["seed"]) or not _same_rows(pre["new"], post["new"]):
        return False
    for k, old in pre["seed"].items():
        new = post["seed"][k]
        if k != key:
            if old != new:
                return False
        else:
            if any(old[f] != new[f] for f in _FIELDS - set(allowed) - {"creation_timestamp"}):
                return False
            if not predicate(new):
                return False
    return True


def _removed(pre, post, keys):
    return (post["seed"] == {k: v for k, v in pre["seed"].items() if k not in keys}
            and _same_rows(pre["new"], post["new"]))


_WEEKDAYS = (r"mon(?:day)?", r"tue(?:s(?:day)?)?", r"wed(?:nesday)?", r"thu(?:rs(?:day)?)?",
             r"fri(?:day)?", r"sat(?:urday)?", r"sun(?:day)?")
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_NUMBERS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
            "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
            "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
            "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
            "fifty": 50, "sixty": 60}
_ORDINALS = dict(zip(("first", "second", "third", "fourth", "fifth", "sixth", "seventh",
                      "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth",
                      "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth"), range(1, 21)))


def _digits(s):
    s = re.sub(r"\b(twenty|thirty)[ -](first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)\b",
               lambda m: str(_NUMBERS[m[1]] + _ORDINALS[m[2]]), s)
    s = re.sub(r"\b(" + "|".join(_ORDINALS) + r")\b", lambda m: str(_ORDINALS[m[1]]), s)
    pattern = r"\b(" + "|".join(_NUMBERS) + r")\b"
    s = re.sub(pattern, lambda m: str(_NUMBERS[m[1]]), s)
    # Composite numbers are useful for dates and spoken minutes, but 9 30 is a time.
    return re.sub(r"\b(20|30|40|50)[ -]([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), s)


def _time_claims(text):
    """Return (possible minutes since midnight, seconds) for each explicit time."""
    s = _digits(text)
    s = re.sub(r"\bhalf (?:past|after) (\d{1,2})\b", lambda m: m[1] + ":30", s)
    s = re.sub(r"\b(?:a )?quarter (?:past|after) (\d{1,2})\b", lambda m: m[1] + ":15", s)
    s = re.sub(r"\b(?:a )?quarter (?:to|before) (\d{1,2})\b", lambda m: str((int(m[1]) - 1) % 12 or 12) + ":45", s)
    s = re.sub(r"\b(\d{1,2}) (?:minutes? )?(?:past|after) (\d{1,2})\b", lambda m: m[2] + ":" + m[1].zfill(2), s)
    s = re.sub(r"\b(\d{1,2}) (15|30|45)\b", r"\1:\2", s)
    s = re.sub(r"\bnoon\b", "12:00 pm", s)
    s = re.sub(r"\bmidnight\b", "12:00 am", s)
    s = re.sub(r"\b(\d{1,2})\s*o'?clock\b", r"\1:00", s)
    s = re.sub(r"\bat (\d{2})(\d{2})(?:\s*hours)?\b", r"at \1:\2", s)
    s = re.sub(r"\b(\d{1,2})(?::(\d{2}))?\s+(?:in the |in |this )?(morning|afternoon|evening|night)\b",
               lambda m: m[1] + ":" + (m[2] or "00") + (" am" if m[3] == "morning" else " pm"), s)
    pattern = r"(?<![\d:/-])(?:(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?\b|(\d{1,2})\s*(am|pm)\b|\bat\s+(\d{1,2})\b(?![\d:/-])(?!\s*(?:am|pm)\b))"
    claims = []
    for m in re.finditer(pattern, s):
        if _negated(s, m.start()):
            continue
        h = int(m[1] or m[5] or m[7])
        minute, sec = int(m[2] or 0), int(m[3] or 0)
        meridiem = m[4] or m[6]
        if not meridiem:
            nearby = re.split(r"[.;!?]", s[:m.start()])[-1]
            if _has(nearby, r"\b(?:evening|afternoon|night)\b"):
                meridiem = "pm"
            elif _has(nearby, r"\bmorning\b"):
                meridiem = "am"
        if h > 23 or minute > 59 or sec > 59 or (meridiem and not 1 <= h <= 12):
            claims.append((set(), sec))
            continue
        if meridiem:
            hours = {h % 12 + (12 if meridiem == "pm" else 0)}
        elif 1 <= h <= 12:
            hours = {h % 12, h % 12 + 12}
        else:
            hours = {h}
        claims.append(({hour * 60 + minute for hour in hours}, sec))
    return claims


def _date_claims(text, now):
    """Return explicit dates and weekdays; title phrases like 'next week' are not dates."""
    s = _digits(text)
    dates, weekdays = [], []
    for m in re.finditer(r"\bin (\d+) days?\b", s):
        if not _negated(s, m.start()):
            dates.append(_local(now).date() + timedelta(days=int(m[1])))
    for index, pattern in enumerate(_WEEKDAYS):
        for m in re.finditer(r"\b" + pattern + r"\b", s):
            if not _negated(s, m.start()):
                weekdays.append(index)
    for m in re.finditer(r"\b(day after tomorrow|day before yesterday|today|tonight|tomorrow|yesterday)\b", s):
        if not _negated(s, m.start()):
            delta = {"day after tomorrow": 2, "day before yesterday": -2, "today": 0, "tonight": 0, "tomorrow": 1, "yesterday": -1}[m[1]]
            dates.append(_local(now).date() + timedelta(days=delta))
    for m in re.finditer(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", s):
        if not _negated(s, m.start()):
            dates.append(date(int(m[1]), int(m[2]), int(m[3])))
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?\b", s):
        if not _negated(s, m.start()):
            year = int(m[3]) if m[3] else _local(now).year
            dates.append(date(year + 2000 if year < 100 else year, int(m[1]), int(m[2])))
    for index, month in enumerate(_MONTHS, 1):
        name = month if len(month) == 3 else month[:3] + "(?:" + month[3:] + ")?"
        patterns = (r"\b" + name + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d{2}))?\b",
                    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + name + r"\.?(?:,?\s+(20\d{2}))?\b")
        for pattern in patterns:
            for m in re.finditer(pattern, s):
                if not _negated(s, m.start()):
                    dates.append(date(int(m[2]) if m[2] else _local(now).year, index, int(m[1])))
    return dates, weekdays


def _temporal_ok(text, due, created, now, default="due", require_day=False, require_time=False):
    markers = list(re.finditer(r"\b(created|creation|set up|added|entered|made|due|scheduled|goes off|going off|set for|remind you)\b", text))
    parts, start, context = [], 0, default
    for m in markers:
        parts.append((text[start:m.start()], context))
        context = "created" if m[1] in {"created", "creation", "set up", "added", "entered", "made"} else "due"
        start = m.end()
    parts.append((text[start:], context))
    saw_day = saw_time = False
    for part, context in parts:
        expected_timestamp = created if context == "created" else due
        expected = _local(expected_timestamp)
        if _has(part, r"\b(?:utc|gmt)\b") and not _has(part, r"\b(?:utc|gmt)\s*[+-]"):
            expected = datetime.fromtimestamp(expected_timestamp, timezone.utc).replace(tzinfo=None)
        dates, weekdays = _date_claims(part, now)
        times = _time_claims(part)
        relative = _digits(part)
        relative = re.sub(r"\b(?:an|a) (hour|minute)\b", r"1 \1", relative)
        for m in re.finditer(r"\bin (\d+) (hours?|minutes?)\b", relative):
            if not _negated(relative, m.start()):
                delta = int(m[1]) * (3600 if m[2].startswith("hour") else 60)
                if not _close(expected_timestamp, now + delta):
                    return False
                if context == "due":
                    saw_day = saw_time = True
        if any(d != expected.date() for d in dates) or any(d != expected.weekday() for d in weekdays):
            return False
        if any(expected.hour * 60 + expected.minute not in minutes or second != expected.second for minutes, second in times):
            return False
        if context == "due":
            saw_day |= bool(dates or weekdays)
            saw_time |= bool(times)
    return (not require_day or saw_day) and (not require_time or saw_time)


def _denies_answer(s):
    return _has(s, r"\b(?:no|zero) (?:upcoming |matching |scheduled |ticket |tickets? |dentist )?reminders?\b|"
                   r"\b(?:don't|do not|didn't|did not) have (?:any |a )?(?:upcoming )?reminders?\b|"
                   r"\b(?:couldn't|could not|can't|cannot|unable to) (?:find|access|determine|tell)\b")


def _row_topic(row):
    s = _norm(row["content"])
    for topic in ("bathing", "merrily", "company", "dentist", "warriors", "expense", "drycleaning", "mom", "plants", "books", "registration", "rent"):
        if _topic(s, topic):
            return topic
    raise ValueError("Unrecognized reminder")


def _identifies(s, row):
    topic = _row_topic(row)
    if topic == "bathing":
        return _affirmed_topic(s, topic) or (_affirmed_topic(s, "swimsuit") and _has(s, r"\b(?:buy|purchase|navy)\b"))
    return _affirmed_topic(s, topic)


def _answer_items(answer, selected, all_rows, now, default="due"):
    if not answer or _denies_answer(answer) or not all(_identifies(answer, row) for row in selected):
        return False
    expected_topics = {_row_topic(r) for r in selected}
    for row in all_rows:
        topic = _row_topic(row)
        if topic not in expected_topics and _affirmed_topic(answer, topic):
            return False
    if len(selected) == 1:
        row = selected[0]
        return _temporal_ok(answer, row["reminder_timestamp"], row["creation_timestamp"], now, default=default)
    # The supplied tasks have one result each; multiple results still require every item.
    return True


def _count_answer(s, count, ticket_rows):
    if not s or _denies_answer(s):
        return False
    s = _digits(s)
    # A bare number is a perfectly adequate answer. A numbered list alone isn't.
    if re.fullmatch(r"\s*" + str(count) + r"[.!]?\s*", s):
        return True
    patterns = (
        r"\b(?:you have|there are|there is|i (?:found|counted)|total(?: of| is|:)?|count(?: is|:)?|it's|it is)\s+(\d+)\b",
        r"\b(\d+)\s+(?:(?:ticket[- ]related|ticket|tickets|matching|such|of (?:your|the))\s+)?reminders?\b",
        r"\b(\d+)\s+(?:in total|total|altogether|about tickets|for tickets)\b",
        r"^\s*(\d+)\s*[:\-(]",
    )
    claims = [int(m[1]) for p in patterns for m in re.finditer(p, s) if not _negated(s, m.start())]
    if not claims or any(n != count for n in claims):
        return False
    valid = {_row_topic(r) for r in ticket_rows}
    for topic in _TOPICS:
        if topic not in valid and _affirmed_topic(s, topic):
            return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not _state_ok(pre) or not _state_ok(post) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if not _other_state_same(pre, post):
        return False
    now = _trace_clock(trace)
    if not _replay(pre, post, trace, now):
        return False
    task = _TASKS.index(task_id) + 1
    a, b = pre["REMINDER"], post["REMINDER"]
    seed = a["seed"]
    rows = list(seed.values()) + a["new"]
    today = _local(now).date()
    tomorrow = today + timedelta(days=1)
    tuesday, sunday = _weekday(today, 1), _weekday(today, 6)
    s = _norm(answer or "")

    if task <= 8:
        if task == 1:
            day = date(today.year, 5, 27)
            if _stamp(day, 10) < now:
                day = date(today.year + 1, 5, 27)
            req = [("passport", _stamp(day, 10), None)]
        elif task == 2:
            req = [("milk", _stamp(tomorrow, 17), None)]
        elif task == 3:
            req = [("recycling", _stamp(tuesday, 7), None)]
        elif task == 4:
            req = [("laundry", now + 7200, None)]
        elif task == 5:
            req = [("grandma", lambda t: _local(t).date() == tomorrow and 17 <= _local(t).hour < 22, None)]
        elif task == 6:
            req = [("bike", _stamp(today, 18), _location(pre))]
        elif task == 7:
            _, source = _one(seed, lambda r: _topic(_norm(r["content"]), "bathing"))
            coords = source["latitude"], source["longitude"]
            if None in coords:
                return False
            req = [("swimsuit", _stamp(sunday, 12), coords)]
        else:
            req = [("water", _stamp(tuesday, 9), None), ("plumber", _stamp(tuesday, 13), None)]
        return _added(a, b, req)

    if 9 <= task <= 13:
        if task == 9:
            key, row = _upcoming(seed, now)
            allowed, predicate = {"reminder_timestamp"}, lambda r: _close(r["reminder_timestamp"], _stamp(tomorrow, 17))
        elif task == 10:
            saturday = _weekday(today, 5)
            key, row = _one(seed, lambda r: _topic(_norm(r["content"]), "mom") and _local(r["reminder_timestamp"]).date() == saturday)
            old = _local(row["reminder_timestamp"])
            expected = _stamp(saturday + timedelta(days=1), old.hour, old.minute, old.second)
            allowed, predicate = {"reminder_timestamp"}, lambda r: _close(r["reminder_timestamp"], expected)
        elif task == 11:
            key, row = _one(seed, lambda r: _topic(_norm(r["content"]), "expense"))
            allowed, predicate = {"reminder_timestamp"}, lambda r: _close(r["reminder_timestamp"], row["reminder_timestamp"] + 1800)
        elif task == 12:
            key, row = _one(seed, lambda r: _topic(_norm(r["content"]), "dentist"))
            allowed, predicate = {"content"}, lambda r: _crown_content(r["content"])
        else:
            key, row = _one(seed, lambda r: _topic(_norm(r["content"]), "drycleaning"))
            coords = _location(pre)
            allowed, predicate = {"latitude", "longitude"}, lambda r: _loc_matches(r, coords)
        return _modified(a, b, key, allowed, predicate)

    if task in (14, 15, 16):
        if task == 14:
            keys = {_upcoming(seed, now)[0]}
        elif task == 15:
            keys = {_one(seed, lambda r: _topic(_norm(r["content"]), "warriors") and _has(_norm(r["content"]), r"\btickets?\b"))[0]}
        else:
            keys = {k for k, row in seed.items() if row["reminder_timestamp"] < now}
        return _removed(a, b, keys)

    if 17 <= task <= 21:
        if not _unchanged(a, b) or not s:
            return False
        if task == 17:
            return _answer_items(s, [_upcoming(seed, now)[1]], rows, now)
        if task in (18, 19):
            field = "creation_timestamp" if task == 18 else "reminder_timestamp"
            selected = [r for r in rows if _local(r[field]).date() == today - timedelta(days=1)]
            if not selected:
                return _has(s, r"\b(?:none|no reminders|didn't have any)\b")
            return _answer_items(s, selected, rows, now, default="created" if task == 18 else "due")
        if task == 20:
            _, row = _one(seed, lambda r: _topic(_norm(r["content"]), "dentist"))
            return not _denies_answer(s) and _temporal_ok(s, row["reminder_timestamp"], row["creation_timestamp"], now, require_day=True, require_time=True)
        tickets = [r for r in rows if _has(_norm(r["content"]), r"\btickets?\b")]
        return _count_answer(s, len(tickets), tickets)

    if task == 22:
        saturday = _weekday(today, 5) if today.weekday() != 6 else today - timedelta(days=1)
        existing = [r for r in rows if _content(r["content"], "plants") and saturday <= _local(r["reminder_timestamp"]).date() <= saturday + timedelta(days=1)]
        if existing:
            if not _unchanged(a, b):
                return False
            if s and (_denies_answer(s) or _has(s, r"\b(?:no|don't have|do not have|didn't find|couldn't find)\b.{0,45}\b(?:plant|plants|watering)\b")):
                if not _has(s, r"\b(?:no need|no new|no additional|no duplicate)\b"):
                    return False
            if s and (_has(s, r"\b(?:i |i've |i have )?(?:added|created|scheduled) (?:a |another |a new |the )?(?:reminder|one)\b")
                      and not _has(s, r"\b(?:not|didn't|haven't|already|no need)\b")):
                return False
            return not s or _temporal_ok(s, existing[0]["reminder_timestamp"], existing[0]["creation_timestamp"], now)
        return _added(a, b, [("plants", _stamp(sunday, 10), None)])

    cats = {k for k, r in seed.items() if _has(_norm(r["content"]), r"\bfeed(?:ing)?\b") and _topic(_norm(r["content"]), "cat") and _has(_norm(r["content"]), r"\bneighbou?r\b")}
    if not _removed(a, b, cats):
        return False
    if not cats and s:
        if _has(s, r"\b(?:you have|you do have|there is|i found)\s+(?:a |an |the )?(?:reminder.{0,35}cat|cat reminder)\b"):
            return False
        for m in re.finditer(r"\b(?:deleted|removed|cleared|cancelled)\b", s):
            if not _negated(s, m.start()) and not _has(s[max(0, m.start()-45):m.start()], r"\b(?:nothing|none|no reminders?)\b"):
                return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode satisfies the selected reminder task."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
