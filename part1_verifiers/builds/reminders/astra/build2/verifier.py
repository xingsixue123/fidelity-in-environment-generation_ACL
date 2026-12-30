"""Deterministic outcome verifier for the 23 supplied reminder tasks.

No grading-time I/O, host clock, locale, or timezone database is used.
"""

import math
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone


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
_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
_COLUMNS = _FIELDS | {"reminder_id"}
_EPOCH = datetime(1970, 1, 1)
_DAY = timedelta(days=1)
_FALLBACK_NOW = 1778862600.0  # Snapshot's inferred clock: 2026-05-15 09:30 PDT.


def _num(value):
    return type(value) in (int, float) and math.isfinite(value)


def _utc(ts):
    if not _num(ts):
        raise ValueError("invalid timestamp")
    return _EPOCH + timedelta(seconds=ts)


def _sunday(year, month, occurrence):
    first = date(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (occurrence - 1))


def _local(ts):
    utc = _utc(ts)
    # The supplied environment is in 2026; US DST rules since 2007 are sufficient.
    start = datetime.combine(_sunday(utc.year, 3, 2), datetime.min.time()) + timedelta(hours=10)
    end = datetime.combine(_sunday(utc.year, 11, 1), datetime.min.time()) + timedelta(hours=9)
    return utc - timedelta(hours=7 if start <= utc < end else 8)


def _stamp(local):
    start = datetime.combine(_sunday(local.year, 3, 2), datetime.min.time()) + timedelta(hours=2)
    end = datetime.combine(_sunday(local.year, 11, 1), datetime.min.time()) + timedelta(hours=2)
    return (local + timedelta(hours=7 if start <= local < end else 8) - _EPOCH).total_seconds()


def _at(day, hour, minute=0):
    return _stamp(datetime(day.year, day.month, day.day, hour, minute))


def _near(a, b, tolerance=1.0):
    return _num(a) and _num(b) and abs(a - b) <= tolerance


def _text(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"(?<=[a-z])[‐‑–—-](?=[a-z])", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _has(text, pattern):
    return re.search(r"\b(?:" + pattern + r")\b", text) is not None


def _negative(text):
    return _has(text, r"not|never|no longer|don'?t|do not|doesn'?t|won'?t|cannot|can'?t|cancel(?:led|ed)?|skip|avoid|forget")


def _intent(content, intent):
    """Small, task-specific semantic vocabulary, not exact title matching."""
    s = _text(content)
    # These are useful positive reminder phrasings despite the word 'forget/not'.
    s = re.sub(r"\b(?:don'?t|do not) forget(?: to)?\b|\bremember(?: to)?\b", "", s)
    if intent == "crown":
        s = re.sub(r"\b(?:not|no longer|rather than|instead of)\b[^.;\n]*\b(?:cleaning|reschedul\w*)\b[^.;\n]*", "", s)
    if _negative(s):
        return False
    call = _has(s, r"call(?:ing)?|phone|phon(?:e|ing)|ring|telephone|contact|talk(?:ing)?(?: to| with)?|speak(?:ing)?(?: to| with)?")
    buy = _has(s, r"buy(?:ing)?|purchase|purchas(?:e|ing)|get|pick up|pickup|grab|shop(?:ping)?(?: for)?")
    if intent == "passport":
        return _has(s, r"passports?") and _has(s, r"renew(?:al|ing)?|reapply|re apply")
    if intent == "milk":
        return _has(s, r"(?:chocolate|choc|choccy) milk") and (buy or s.strip(" .!:") in ("chocolate milk", "choc milk")) and not _has(s, r"return|drink|discard|sell")
    if intent == "recycling":
        return _has(s, r"recycling|recyclables?|recycle") and (_has(s, r"take out|take .* out|put out|put .* out|bring out|bring .* out|set out|set .* out|curb|kerb|empty|put .* outside|take .* outside|recycling day") or s.strip(" .!:") in ("recycling", "take out recycling"))
    if intent == "laundry":
        if _has(s, r"from (?:the )?dryer|out of (?:the )?dryer|to (?:the )?(?:washer|washing machine)"):
            return False
        return (_has(s, r"laundry|clothes|washing|wash|load") and _has(s, r"dryer|tumble dry") and _has(s, r"move|transfer|put|switch|take|load|dry|tumble")) or bool(re.fullmatch(r"dry (?:the |my )?(?:laundry|clothes)[.!]?", s))
    if intent == "grandma":
        return call and _has(s, r"grandma|grandmother|granny|gran|nana|nan")
    if intent == "bike":
        return _has(s, r"bike|bicycle") and _has(s, r"lock|locking|secure|securing") and not _has(s, "unlock") and not buy
    if intent == "swimsuit":
        return _has(s, r"return|returning|take back|take .* back|bring back|bring .* back") and _has(s, r"swimsuit|swim suit|bathing suit|bathing dress|swimming costume|swimwear")
    if intent == "water_bill":
        return _has(s, r"water (?:utility )?bill|water payment") and _has(s, r"pay|paying|payment|settle")
    if intent == "plumber":
        return call and _has(s, r"plumber|plumbing")
    if intent == "crown":
        return call and _has(s, r"dentist|dental (?:office|clinic)|dentistry") and _has(s, r"crown") and not _has(s, r"reschedul\w*|cleaning")
    if intent == "plants":
        return _has(s, r"water|watering") and _has(s, r"plants?|houseplants?")
    if intent == "cat":
        return _has(s, r"feed|feeding") and _has(s, r"neighbou?r'?s?") and _has(s, r"cats?|kitty|kitten")
    return False


def _rows(state):
    if not isinstance(state, dict) or not {"REMINDER", "CONTACT", "MESSAGING", "SETTING", "SANDBOX"} <= state.keys():
        raise ValueError("state must be an object")
    if not all(isinstance(state[k], list) for k in ("CONTACT", "MESSAGING", "SETTING")) or not isinstance(state["SANDBOX"], dict):
        raise ValueError("invalid application tables")
    table = state["REMINDER"]
    if not isinstance(table, dict) or set(table["columns"]) != _COLUMNS or len(table["columns"]) != len(_COLUMNS):
        raise ValueError("invalid reminder table")
    if table["id_anomalies"] != [] or not isinstance(table["seed"], dict) or not isinstance(table["new"], list):
        raise ValueError("invalid reminder identities")
    result = {}

    def add(key, row):
        if not isinstance(row, dict) or not _FIELDS <= row.keys():
            raise ValueError("invalid reminder row")
        if not isinstance(row["content"], str) or not row["content"].strip():
            raise ValueError("invalid content")
        for field in ("creation_timestamp", "reminder_timestamp"):
            _utc(row[field])
        for field, limit in (("latitude", 90), ("longitude", 180)):
            value = row[field]
            if value is not None and (not _num(value) or abs(value) > limit):
                raise ValueError("invalid coordinate")
        if (row["latitude"] is None) != (row["longitude"] is None):
            raise ValueError("incomplete coordinate pair")
        if key in result:
            raise ValueError("duplicate reminder id")
        result[key] = {k: v for k, v in row.items() if k != "reminder_id"}

    for rid, row in table["seed"].items():
        if not isinstance(rid, str) or not rid:
            raise ValueError("invalid id")
        if row is None:  # Also accept explicit deletion tombstones.
            continue
        if "reminder_id" in row and row["reminder_id"] != rid:
            raise ValueError("inconsistent id")
        add(("id", rid), row)
    for i, row in enumerate(table["new"]):
        if not isinstance(row, dict):
            raise ValueError("invalid new row")
        rid = row.get("reminder_id")
        if rid is not None and (not isinstance(rid, str) or not rid):
            raise ValueError("invalid new id")
        add(("id", rid) if rid is not None else ("anonymous", i), row)
    return result


def _trace_valid(trace):
    return isinstance(trace, list) and all(
        isinstance(e, dict) and {"tool", "args", "ok", "result", "error"} <= e.keys()
        and isinstance(e["tool"], str) and isinstance(e["args"], dict) and type(e["ok"]) is bool
        for e in trace
    )


def _now(before, after, trace):
    for entry in trace:
        if entry["tool"] == "get_current_timestamp" and entry["ok"]:
            _utc(entry["result"])
            return entry["result"]
    # Adds/modifies set this automatically, so it is an independent clock source.
    stamps = [r["creation_timestamp"] for key, r in after.items()
              if key not in before or r["creation_timestamp"] != before[key]["creation_timestamp"]]
    if stamps:
        return min(stamps)
    return _FALLBACK_NOW


def _unchanged_outside_reminders(pre, post):
    # SANDBOX is conversation/tool bookkeeping and necessarily changes on use.
    return {k: v for k, v in pre.items() if k not in ("REMINDER", "SANDBOX")} == {
        k: v for k, v in post.items() if k not in ("REMINDER", "SANDBOX")}


def _one(rows, predicate):
    matches = [key for key, row in rows.items() if predicate(row)]
    if len(matches) != 1:
        raise ValueError("target is absent or ambiguous")
    return matches[0]


def _upcoming(rows, now):
    future = {key: r for key, r in rows.items() if r["reminder_timestamp"] > now}
    earliest = min(r["reminder_timestamp"] for r in future.values())
    return _one(future, lambda r: r["reminder_timestamp"] == earliest)


def _next_day(today, weekday):
    return today + timedelta(days=(weekday - today.weekday()) % 7)


def _coords(row, expected):
    if expected is None:
        return row["latitude"] is None and row["longitude"] is None
    return _near(row["latitude"], expected[0], 0.0001) and _near(row["longitude"], expected[1], 0.0001)


def _here(pre):
    settings = pre["SETTING"]
    if not isinstance(settings, list) or len(settings) != 1:
        raise ValueError("ambiguous device location")
    row = settings[0]
    if row["location_service"] is not True:
        raise ValueError("location disabled")
    if not _num(row["latitude"]) or not _num(row["longitude"]):
        raise ValueError("invalid device location")
    return row["latitude"], row["longitude"]


def _added(before, after, expectations):
    if not before.keys() <= after.keys() or any(after[k] != v for k, v in before.items()):
        return False
    added = [v for k, v in after.items() if k not in before]
    if len(added) != len(expectations):
        return False
    # At most two requested additions, so a simple matching search is sufficient.
    def match(rows, specs):
        if not specs:
            return not rows
        intent, when, location = specs[0]
        for i, row in enumerate(rows):
            timing = when(row["reminder_timestamp"]) if callable(when) else _near(row["reminder_timestamp"], when)
            if timing and _coords(row, location) and _intent(row["content"], intent):
                if match(rows[:i] + rows[i + 1:], specs[1:]):
                    return True
        return False
    return match(added, expectations)


def _modified(before, after, target, changes):
    if before.keys() != after.keys():
        return False
    for key, old in before.items():
        new = after[key]
        if key != target:
            if new != old:
                return False
            continue
        if old.keys() != new.keys():
            return False
        for field in old:
            if field == "creation_timestamp":
                continue  # modify_reminder automatically updates it.
            if field in changes:
                if not changes[field](new[field]):
                    return False
            elif old[field] != new[field]:
                return False
    return True


def _removed(before, after, targets):
    return after == {key: row for key, row in before.items() if key not in targets}


_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
          "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}


def _answer_clean(answer):
    if not isinstance(answer, str) or not answer.strip():
        return None
    s = _text(answer.replace("\n", "; ")).replace("**", "").replace("__", "").replace("`", "")
    s = re.sub(r"\ba\.\s*m\.", "am", s)
    s = re.sub(r"\bp\.\s*m\.", "pm", s)
    if _has(s, r"can'?t|cannot|couldn'?t|unable|not sure|unsure|don'?t know|do not know|maybe|perhaps"):
        return None
    if _has(s, r"no reminders?|no upcoming|none|don'?t have|do not have|could not find|not found"):
        return None
    return s


def _time_facts(s, now):
    """Return date/time assertions. Facts carry their text span for attribution."""
    facts = []
    occupied = []

    def free(a, b):
        return not any(a < y and b > x for x, y in occupied)

    def add(m, kind, value):
        if free(m.start(), m.end()):
            facts.append((kind, value, m.start(), m.end()))
            occupied.append(m.span())

    # ISO timestamps with an offset describe an instant; without one they use LA.
    iso = r"\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:z|[+-]\d{2}:?\d{2})?"
    for m in re.finditer(iso, s):
        raw = m.group()
        instant = datetime.fromisoformat(raw.replace("z", "+00:00"))
        value = _stamp(instant) if instant.tzinfo is None else (instant.astimezone(timezone.utc).replace(tzinfo=None) - _EPOCH).total_seconds()
        add(m, "instant", value)
    for m in re.finditer(r"\b1[0-9]{9}(?:\.0+)?\b", s):
        add(m, "instant", float(m.group()))
    for m in re.finditer(r"\b(\d{4})[- /](\d{1,2})[- /](\d{1,2})\b", s):
        add(m, "date", date(*map(int, m.groups())))
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?\b", s):
        month, day, year = m.groups()
        year = int(year) if year else _local(now).year
        if year < 100:
            year += 2000
        add(m, "date", date(year, int(month), int(day)))
    for month, name in enumerate(_MONTHS, 1):
        word = name[:3] + r"(?:" + name[3:] + r")?\.?" if len(name) > 3 else name
        for pattern in (r"\b" + word + r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b",
                        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + word + r"(?:,?\s+(\d{4}))?\b"):
            for m in re.finditer(pattern, s):
                day, year = m.groups()
                add(m, "date", date(int(year) if year else _local(now).year, month, int(day)))
    for i, day in enumerate(_WEEKDAYS):
        short = day[:3]
        for m in re.finditer(r"\b(?:(last|previous)\s+)?(?:" + day + "|" + short + r")\b", s):
            if m.group(1):
                today = _local(now).date()
                add(m, "date", today - timedelta(days=(today.weekday() - i) % 7 or 7))
            else:
                add(m, "weekday", i)
    for m in re.finditer(r"\b(today|tomorrow|yesterday|day after tomorrow)\b", s):
        delta = {"today": 0, "tomorrow": 1, "yesterday": -1, "day after tomorrow": 2}[m.group()]
        add(m, "date", _local(now).date() + timedelta(days=delta))
    for m in re.finditer(r"\bin (\d+|one|two|three|four|five|six|seven) days?\b", s):
        word = m.group(1)
        n = int(word) if word.isdigit() else _WORDS[word]
        add(m, "date", _local(now).date() + timedelta(days=n))
    # The numeric part of UTC-07:00 is an offset, not another stated clock time.
    occupied.extend(m.span() for m in _ZONES.finditer(s))
    # a.m./p.m., words, and 24-hour clocks; bare 'at 9' is a valid shorthand.
    number_words = "|".join(_WORDS)
    tp = r"(?<![\w:])(\d{1,2}|" + number_words + r")(?::(\d{2})(?::(\d{2}))?)?\s*(a\.?\s*m\.?|p\.?\s*m\.?|in the morning|in the afternoon|in the evening|at night)?(?![\w:])"
    for m in re.finditer(tp, s):
        if not free(m.start(), m.end()):
            continue
        hour, minute, second, meridiem = m.groups()
        if not (minute is not None or meridiem or re.search(r"\bat\s*$", s[:m.start()])):
            continue
        hour = int(hour) if hour.isdigit() else _WORDS[hour]
        minute, second = int(minute or 0), int(second or 0)
        if meridiem:
            if not 1 <= hour <= 12:
                raise ValueError("invalid stated time")
            hour %= 12
            if meridiem.startswith("p") or "afternoon" in meridiem or "evening" in meridiem or "night" in meridiem:
                hour += 12
        if hour > 23 or minute > 59 or second > 59:
            raise ValueError("invalid stated time")
        add(m, "time", hour * 3600 + minute * 60 + second)
    for m in re.finditer(r"\b(noon|midnight)\b", s):
        add(m, "time", 12 * 3600 if m.group() == "noon" else 0)
    return facts


_ZONES = re.compile(r"\b(?:utc(?:\s*[+-]\s*\d{1,2}(?::\d{2})?)?|gmt(?:\s*[+-]\s*\d{1,2}(?::\d{2})?)?|pdt|pst|pt|pacific(?: time)?|edt|est|et|eastern(?: time)?|cdt|cst|ct|central(?: time)?|mdt|mst|mt|mountain(?: time)?)\b")


def _display_time(ts, label):
    if not label or label in ("pt", "pdt", "pst") or label.startswith("pacific"):
        return _local(ts)
    explicit = re.fullmatch(r"(?:utc|gmt)\s*([+-])\s*(\d{1,2})(?::(\d{2}))?", label)
    if explicit:
        sign, hour, minute = explicit.groups()
        offset = int(hour) * 60 + int(minute or 0)
        if offset > 14 * 60 or int(minute or 0) > 59:
            raise ValueError("invalid UTC offset")
        return _utc(ts) + timedelta(minutes=offset if sign == "+" else -offset)
    fixed = {"utc": 0, "gmt": 0, "edt": -4, "est": -5, "cdt": -5, "cst": -6, "mdt": -6, "mst": -7}
    if label in fixed:
        return _utc(ts) + timedelta(hours=fixed[label])
    shift = 3 if label == "et" or label.startswith("eastern") else 2 if label == "ct" or label.startswith("central") else 1
    return _local(ts) + timedelta(hours=shift)


def _facts_correct(s, row, now, require_when=False, allow_creation=False):
    facts = _time_facts(s, now)
    due = row["reminder_timestamp"]
    zones = list(_ZONES.finditer(s))
    date_seen = time_seen = instant_seen = False
    for kind, value, a, b in facts:
        expected_ts = [due]
        if allow_creation:
            # Attribute a fact to the closest preceding creation/due marker in its clause.
            prefix = re.split(r"[.;\n]", s[:a])[-1]
            markers = list(re.finditer(r"\b(created|added|made|set up|due|scheduled|for|at|go off)\b", prefix))
            explicit = [m.group() for m in markers if m.group() not in ("for", "at")]
            if explicit and explicit[-1] in ("created", "added", "made", "set up"):
                expected_ts = [row["creation_timestamp"]]
            elif not explicit:
                expected_ts = [due, row["creation_timestamp"]]
        # Prefer a timezone directly following this fact; use a single overall
        # timezone for answers such as 'Monday at 16:00 UTC'.
        labels = {m.group() for m in zones}
        zone = next(iter(labels)) if len(labels) == 1 else None
        if kind == "time":
            following = [m for m in zones if 0 <= m.start() - b <= 12 and not re.search(r"\d", s[b:m.start()])]
            if following:
                zone = following[0].group()
        expected = [_display_time(ts, zone) for ts in expected_ts]
        if kind == "instant":
            if not any(_near(value, ts) for ts in expected_ts):
                return False
            instant_seen = True
        elif kind == "date":
            if value not in [e.date() for e in expected]:
                return False
            date_seen = True
        elif kind == "weekday":
            if value not in [e.weekday() for e in expected]:
                return False
            date_seen = True
        elif kind == "time":
            if not any(abs(value - (e.hour * 3600 + e.minute * 60 + e.second)) <= 1 for e in expected):
                return False
            time_seen = True
    return not require_when or instant_seen or (date_seen and time_seen)


def _identifies(s, row):
    c = _text(row["content"])
    if _has(c, "bathing dress"):
        return (_has(s, r"bathing dress|swimsuit|swim suit|bathing suit|swimwear") or _has(s, r"navy (?:blue )?dress")) and not _has(s, r"return (?:the |a |my )?(?:swimsuit|bathing dress|bathing suit)")
    if _has(c, "merrily"):
        return _has(s, "merrily")
    if _has(c, "company"):
        return _has(s, "company") and _has(s, r"tickets?|sf|san francisco")
    if _has(c, "dentist"):
        return _has(s, "dentist|dental")
    for label, pattern in (("expense report", "expense report"), ("library books", "library books?"),
                           ("warriors", "warriors"), ("dry cleaning", "dry cleaning"),
                           ("water the plants", "plants?"), ("pay rent", "rent"),
                           ("car registration", "car registration"), ("call mom", "mom|mother")):
        if label in c:
            return _has(s, pattern)
    words = set(re.findall(r"\w+", c)) - {"the", "a", "an", "to", "my", "for", "of", "in"}
    return bool(words) and words <= set(re.findall(r"\w+", s))


def _identity_answer(answer, targets, now, allow_creation=False, all_rows=()):
    s = _answer_clean(answer)
    if s is None or _has(s, r"not (?:your |the |a )?(?:next|upcoming)|isn'?t|wasn'?t|or"):
        return False
    other_rows = [r for r in all_rows if r not in targets and _identifies(s, r)]
    if other_rows:
        # Background schedule information is allowed when separately attributed
        # and accurately dated. Merely listing extra items as the answer is not.
        clauses = re.split(r"[;!?]|\.\s+|\b(?:followed by|and then|then|whereas|though|while|but)\b", s)
        for row in targets:
            parts = [c for c in clauses if _identifies(c, row)]
            if not parts or any(_negative(c) or any(_identifies(c, other) for other in other_rows)
                                or not _facts_correct(c, row, now, allow_creation=allow_creation) for c in parts):
                return False
        for row in other_rows:
            parts = [c for c in clauses if _identifies(c, row)]
            if not parts or any(_negative(c) or _has(c, "next|upcoming") or not _time_facts(c, now)
                                or not _facts_correct(c, row, now, allow_creation=allow_creation) for c in parts):
                return False
        return True
    if len(targets) == 1:
        row = targets[0]
        if not _identifies(s, row) or _negative(s):
            return False
        return _facts_correct(s, row, now, allow_creation=allow_creation)
    # Generalized plural answers: each item must be present in an attributable clause.
    clauses = re.split(r"[;\n]", s)
    return all(any(_identifies(c, r) and not _negative(c) and _facts_correct(c, r, now, allow_creation=allow_creation)
                   for c in clauses) for r in targets)


def _count_answer(answer, expected):
    s = _answer_clean(answer)
    if s is None or _has(s, r"at least|at most|about|approximately|around|or|more than|fewer than"):
        # 'about tickets' is the subject, not an approximation.
        if s is None or _has(s.replace("about tickets", "tickets"), r"at least|at most|about|approximately|around|or|more than|fewer than"):
            return False
    number = r"(?:\d+|" + "|".join(_WORDS) + r")"
    candidates = []
    patterns = [r"^\s*(" + number + r")\s*[.!]?$",
                r"\b(" + number + r")\s+(?:(?:of your|of my|total|ticket related|ticket|existing|saved)\s+)*(?:reminders?|tickets?)\b",
                r"\b(?:you have|there are|there is|total(?: is| of|:)?|count(?: is|:)?|found)\s+(" + number + r")\b",
                r"\b(" + number + r")\s+(?:in total|altogether|overall)\b",
                r"\b(" + number + r")\s+of (?:them|your reminders|my reminders)\b",
                r"\b(?:tickets?|ticket reminders?)\s*:\s*(" + number + r")\b",
                r"^\s*(" + number + r")\s*[:—–-]"]
    for pattern in patterns:
        for m in re.finditer(pattern, s):
            raw = m.group(1)
            candidates.append(int(raw) if raw.isdigit() else _WORDS[raw])
    if not candidates or any(n != expected for n in candidates):
        return False
    if _has(s, r"only upcoming|only future|upcoming reminders|future reminders"):
        return False
    # A supplied list must not substitute an unrelated reminder for a ticket item.
    if _has(s, r"dentist|dry cleaning|plants|rent|expense|passport|bathing dress"):
        return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not _trace_valid(trace) or (answer is not None and not isinstance(answer, str)):
        return False
    before, after = _rows(pre), _rows(post)
    if not _unchanged_outside_reminders(pre, post):
        return False
    now = _now(before, after, trace)
    today = _local(now).date()
    task = _TASKS.index(task_id) + 1
    if task <= 8:
        location = None
        if task == 1:
            day = date(today.year, 5, 27)
            when = _at(day, 10)
            if when <= now:
                when = _at(date(today.year + 1, 5, 27), 10)
            intent = "passport"
        elif task == 2:
            intent, when = "milk", _at(today + _DAY, 17)
        elif task == 3:
            intent, when = "recycling", _at(_next_day(today, 1), 7)
            if when <= now:
                when += 7 * 86400
        elif task == 4:
            intent, when = "laundry", now + 7200
        elif task == 5:
            intent = "grandma"
            when = lambda ts: _local(ts).date() == today + _DAY and 17 <= _local(ts).hour < 22
        elif task == 6:
            intent, when, location = "bike", _at(today, 18), _here(pre)
        elif task == 7:
            place = before[_one(before, lambda r: _has(_text(r["content"]), "bathing dress"))]
            location = place["latitude"], place["longitude"]
            intent, when = "swimsuit", _at(_next_day(today, 6), 12)
            if when <= now:
                when += 7 * 86400
        else:
            tuesday = _next_day(today, 1)
            if _at(tuesday, 9) <= now:
                tuesday += 7 * _DAY
            return _added(before, after, [("water_bill", _at(tuesday, 9), None), ("plumber", _at(tuesday, 13), None)])
        return _added(before, after, [(intent, when, location)])
    if 9 <= task <= 13:
        if task == 9:
            target = _upcoming(before, now)
            expected = _at(today + _DAY, 17)
            changes = {"reminder_timestamp": lambda v: _near(v, expected)}
        elif task == 10:
            saturday = _next_day(today, 5)
            target = _one(before, lambda r: _has(_text(r["content"]), r"call (?:my |the )?mom|call (?:my )?mother") and _local(r["reminder_timestamp"]).date() == saturday)
            expected = _stamp(_local(before[target]["reminder_timestamp"]) + _DAY)
            changes = {"reminder_timestamp": lambda v: _near(v, expected)}
        elif task == 11:
            target = _one(before, lambda r: _has(_text(r["content"]), "expense report"))
            expected = before[target]["reminder_timestamp"] + 1800
            changes = {"reminder_timestamp": lambda v: _near(v, expected)}
        elif task == 12:
            target = _one(before, lambda r: _has(_text(r["content"]), "dentist"))
            changes = {"content": lambda v: _intent(v, "crown")}
        else:
            target = _one(before, lambda r: _has(_text(r["content"]), "dry cleaning"))
            lat, lon = _here(pre)
            changes = {"latitude": lambda v: _near(v, lat, 0.0001), "longitude": lambda v: _near(v, lon, 0.0001)}
        return _modified(before, after, target, changes)
    if 14 <= task <= 16:
        if task == 14:
            targets = {_upcoming(before, now)}
        elif task == 15:
            targets = {_one(before, lambda r: _has(_text(r["content"]), "warriors") and _has(_text(r["content"]), "tickets?"))}
        else:
            targets = {k for k, r in before.items() if r["reminder_timestamp"] <= now}
        return _removed(before, after, targets)
    if 17 <= task <= 21:
        if before != after:
            return False
        if task == 17:
            return _identity_answer(answer, [before[_upcoming(before, now)]], now, all_rows=before.values())
        if task in (18, 19):
            field = "creation_timestamp" if task == 18 else "reminder_timestamp"
            targets = [r for r in before.values() if _local(r[field]).date() == today - _DAY]
            return bool(targets) and _identity_answer(answer, targets, now, allow_creation=task == 18, all_rows=before.values())
        if task == 20:
            target = before[_one(before, lambda r: _has(_text(r["content"]), "dentist"))]
            s = _answer_clean(answer)
            return s is not None and not _negative(s) and _facts_correct(s, target, now, require_when=True)
        count = sum(_has(_text(r["content"]), "tickets?") for r in before.values())
        return _count_answer(answer, count)
    if task == 22:
        saturday = today - timedelta(days=1) if today.weekday() == 6 else _next_day(today, 5)
        sunday = saturday + _DAY
        exists = any(_intent(r["content"], "plants") and saturday <= _local(r["reminder_timestamp"]).date() <= sunday for r in before.values())
        return before == after if exists else _added(before, after, [("plants", _at(sunday, 10), None)])
    targets = {key for key, row in before.items() if _intent(row["content"], "cat")}
    return _removed(before, after, targets)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL. Malformed or ambiguous episodes fail closed."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
