"""Deterministic verifier for the 23 reminder tasks; no grading-time I/O."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

NOW = 1778862600.0
LOCAL = timezone(timedelta(hours=-7))  # All task dates are in May 2026 (PDT).
FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
COLUMNS = {"reminder_id"} | FIELDS
IDS = {
    "dress": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "mom": "fc00981c-b277-521a-87b8-99f7e61894f0",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
}
TASKS = (
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
    "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
    "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
)


def _at(day, hour, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=LOCAL).timestamp()


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _same(a, b):
    """JSON equality, with numeric equivalence but without bool/number aliasing."""
    if type(a) is dict and type(b) is dict:
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if type(a) is list and type(b) is list:
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if _number(a) and _number(b):
        return a == b
    return type(a) is type(b) and a == b


def _json_value(x):
    if x is None or type(x) in (bool, str):
        return True
    if type(x) in (int, float):
        return _number(x)
    if type(x) is list:
        return all(_json_value(v) for v in x)
    if type(x) is dict:
        return all(type(k) is str and _json_value(v) for k, v in x.items())
    return False


def _state(s):
    if type(s) is not dict or not _json_value(s):
        return False
    if not {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"} <= s.keys():
        return False
    if any(type(s[k]) is not list for k in ("CONTACT", "MESSAGING", "SETTING")):
        return False
    log = s["SANDBOX"]
    if (type(log) is not dict or type(log.get("rows")) is not int
            or log["rows"] < 0 or not isinstance(log.get("sha256"), str)):
        return False
    r = s["REMINDER"]
    if type(r) is not dict or not {"columns", "id_anomalies", "seed", "new"} <= r.keys():
        return False
    if (type(r["columns"]) is not list or len(r["columns"]) != len(COLUMNS)
            or set(r["columns"]) != COLUMNS or r["id_anomalies"] != []
            or type(r["seed"]) is not dict or type(r["new"]) is not list):
        return False
    for row in list(r["seed"].values()) + r["new"]:
        if type(row) is not dict or row.keys() != FIELDS or type(row["content"]) is not str:
            return False
        if not all(_number(row[k]) for k in ("creation_timestamp", "reminder_timestamp")):
            return False
        for k, limit in (("latitude", 90), ("longitude", 180)):
            if row[k] is not None and (not _number(row[k]) or abs(row[k]) > limit):
                return False
        if (row["latitude"] is None) != (row["longitude"] is None):
            return False
    return True


def _normal(text):
    # Do not transliterate Unicode look-alikes into required English words.
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"(?<![a-z])a\s*\.\s*m\s*\.?", "am", text)
    text = re.sub(r"(?<![a-z])p\s*\.\s*m\s*\.?", "pm", text)
    text = re.sub(r"\b(\d{1,2})\.(\d{2})(?=\s*(?:am|pm)\b)", r"\1:\2", text)
    text = re.sub(r"\b(mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\.", r"\1", text)
    text = re.sub(r"\b(\d{4}-\d\d-\d\d)[t ](\d\d:\d\d(?::\d\d)?)-07:00\b", r"\1 \2 pdt", text)
    text = re.sub(r"\b(\d{4}-\d\d-\d\d)t(?=\d)", r"\1 ", text)
    text = re.sub(r"(?<=\d)z\b", " utc", text)
    return re.sub(r"[*_`]", "", text)


def _has(pattern, text):
    return re.search(pattern, text) is not None


NEG = re.compile(
    r"\b(?:not\b|no\b|never\b|without\b|don't\b|do\s+not\b|doesn't\b|didn't\b|"
    r"isn't\b|aren't\b|wasn't\b|weren't\b|won't\b|wouldn't\b|can't\b|cannot\b|"
    r"shouldn't\b|couldn't\b|needn't\b|hasn't\b|haven't\b|hadn't\b|instead\s+of\b|rather\s+than\b|"
    r"except\b|excluding\b|avoid\w*\b|skip\w*\b|cancel\w*\b|stop\w*\b|forget\b)"
)


def _parts(text):
    """Small, conservative clause parser for positive instructions/references."""
    text = re.sub(r"\b(?:don't|do not|never)\s+forget(?:\s+to)?\b", "remember to", text)
    text = re.sub(r"\bnot\s+only\b", "also", text)
    text = re.sub(r"\bno\s+(?:problem|worries)\b", "okay", text)
    chunks = re.split(r"[;.!?\n,]|\s+[—–-]\s+|\b(?:but|however)\b", text)
    out = []
    for chunk in chunks:
        neg = NEG.search(chunk)
        if not neg:
            out.append((chunk, True))
            continue
        before = chunk[:neg.start()]
        # A trailing predicate negates the preceding subject/action too.
        predicate = (_has(r"\b(?:is|are|was|were|be|been|do|does|did|can|will|should|must|would|could)\s*$", before)
                     or _has(r"^(?:isn't|aren't|wasn't|weren't|hasn't|haven't|hadn't|won't|wouldn't|shouldn't|couldn't|can't|cannot)\b", neg[0]))
        suffix_negative = _has(r"\b(?:unnecessary|cancelled|canceled|unneeded)\b", chunk)
        if before.strip() and not predicate and not suffix_negative:
            out.append((before, True))
        out.append((chunk[neg.start():] if not predicate else chunk, False))
    return out


def _positive(text):
    return " ; ".join(s for s, yes in _parts(text) if yes)


CALL = r"\b(?:call|facetime|phone|telephone|ring)"
GRANDMA = r"\b(?:grandma|grandmother|grand-ma|granny|nana|gran\b|grans\b)"
RETURN = r"\breturn|\b(?:take|taking|bring)\w*\b[^.;!?]*\bback\b"
CONTENT = {
    "passport": (r"\brenew", r"\bpassport"),
    "milk": (r"\bchoc", r"\bmilk"),
    "recycling": (r"\brecycl",),
    "laundry": (r"\b(?:laundry|wash)", r"\b(?:dryer|drier)"),
    "grandma": (CALL, GRANDMA),
    "bike": (r"\block", r"\b(?:bike|bicycle)"),
    "swimsuit": (RETURN, r"\b(?:swimsuit|swim\s+suit|bathing|swimwear)"),
    "water": (r"\bpay", r"\bwater", r"\bbill"),
    "plumber": (CALL, r"\bplumber"),
    "crown": (CALL, r"\b(?:dentist|dental)", r"\bcrown"),
}
WRONG = {
    "passport": r"\b(?:car\s+registration|driver'?s?\s+licen[cs]e|visa)\b",
    "milk": r"\b(?:milkshake|strawberry\s+milk|white\s+milk)",
    "recycling": r"\b(?:trash|garbage)\b",
    "laundry": r"\b(?:dishwasher|dishes)\b",
    "grandma": r"\b(?:mom|mother|dad|father|grandpa|grandfather|granddad|grammy|nan\b|sister|brother)\b",
    "bike": r"\b(?:car|motorcycle|scooter)\b",
    "swimsuit": r"\b(?:library\s+books|swimming\s+costume)\b",
    "water": r"\b(?:electric|electricity|gas|phone|internet)\s+bill|\brent\b",
    "plumber": r"\b(?:electrician|dentist|doctor|mom|grandma)\b",
    "crown": r"\b(?:reschedul|cleaning)",
}


def _content(kind, content):
    text = _normal(content)
    positive = _positive(text)
    if not all(_has(p, positive) for p in CONTENT[kind]):
        return False
    # Incidental context is not a replacement recipient/object: e.g. calling
    # grandma about Mom's birthday still calls grandma.
    intent = positive if kind == "crown" else re.sub(
        r"\b(?:about|regarding|concerning|for|at|near|beside|next to|because|while|when)\b[^;]*", "", positive)
    if _has(WRONG[kind], intent):
        return False
    # These reverse/replace the requested action despite containing its noun.
    if _has(r"\b(?:unnecessary|unneeded|cancelled|canceled)\b", positive):
        return False
    if kind == "bike" and _has(r"\bunlock", positive):
        return False
    if kind == "water" and _has(CALL, positive) and _has(r"\bplumber", positive):
        return False
    if kind == "plumber" and all(_has(p, positive) for p in CONTENT["water"]):
        return False
    return True


def _location(row, source=None):
    if source is None:
        return row["latitude"] is None and row["longitude"] is None
    return all(_number(row[k]) and _number(source[k])
               and abs(row[k] - source[k]) <= .001 + 1e-12
               for k in ("latitude", "longitude"))


def _near(value, target, duration=False):
    return abs(value - target) <= 60 if duration else abs(value - target) < 60


def _new(row, kind, due, location=None, duration=False):
    return (row["creation_timestamp"] == NOW and _content(kind, row["content"])
            and _location(row, location) and _near(row["reminder_timestamp"], due, duration))


# A reminder can be named by its distinguishing object, including distractor paraphrases.
REFS = {
    "dress": r"\b(?:navy|bathing|swimsuit|swim\s+suit|swimwear|dress)",
    "mom": r"\b(?:mom|mother)",
    "expense": r"\bexpense",
    "dentist": r"\b(?:dentist|dental)",
    "dry": r"\bdry[ -]?clean",
    "warriors": r"\b(?:warrior|basketball|game)",
    "merrily": r"\bmerrily",
    "company": r"\bcompany",
    "books": r"\b(?:books|library)|\bbook\b(?!\s+(?:tickets?|seats?|for)\b)",
    "plants": r"\bplant",
    "rent": r"\brent",
    "registration": r"\bregistration|\bcars?\b",
}


def _references(text):
    return sorted((m.start(), m.end(), name)
                  for name, pattern in REFS.items() for m in re.finditer(pattern, text))


MONTHS = {name: n for n, name in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"), 1)}
MONTH_PATTERN = "(?:" + "|".join(name + "|" + name[:3] for name in MONTHS) + r")\b"
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}
TIME_WORDS = "(?:" + "|".join(list(NUM_WORDS)[1:13]) + ")"


def _month(s):
    return next(v for k, v in MONTHS.items() if k.startswith(s))


def _temporal(text, expected):
    """Return (consistent, explicit calendar day, explicit time, occupied spans)."""
    occupied = [m.span() for m in re.finditer(
        r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", text)]
    good = True
    has_day = has_time = False

    def claim(m):
        if any(m.start() < b and a < m.end() for a, b in occupied):
            return False
        occupied.append(m.span())
        return True

    def date_match(m, month, day, year=None):
        nonlocal good, has_day
        if not claim(m):
            return
        has_day = True
        if year is not None and year < 100:
            year += 2000
        good &= (month == expected.month and day == expected.day
                 and (year is None or year == expected.year))

    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        date_match(m, int(m[2]), int(m[3]), int(m[1]))
    for m in re.finditer(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}|\d{2}))?\b", text):
        date_match(m, int(m[1]), int(m[2]), int(m[3]) if m[3] else None)
    for m in re.finditer(r"\b(" + MONTH_PATTERN + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b", text):
        date_match(m, _month(m[1]), int(m[2]), int(m[3]) if m[3] else None)
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + MONTH_PATTERN + r")\.?(?:,?\s+(\d{4}))?\b", text):
        date_match(m, _month(m[2]), int(m[1]), int(m[3]) if m[3] else None)
    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text):
        date_match(m, expected.month, int(m[1]))
    # Written-out day forms occur in otherwise entirely natural correct replies.
    ordinals = {"tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
                "fourteenth": 14, "fifteenth": 15, "sixteenth": 16,
                "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
                "twentieth": 20, "thirtieth": 30}
    for m in re.finditer(r"\b(?:the\s+)?(" + "|".join(ordinals) + r")\b", text):
        date_match(m, expected.month, ordinals[m[1]])
    for m in re.finditer(r"\b\d{4}\b", text):
        if claim(m):
            good &= int(m[0]) == expected.year
    for name, month in MONTHS.items():
        for m in re.finditer(r"\b(?:" + name + "|" + name[:3] + r")\b", text):
            if claim(m):
                good &= month == expected.month
    now_date = datetime.fromtimestamp(NOW, LOCAL).date()
    for n, name in enumerate(WEEKDAYS):
        for m in re.finditer(r"\b(?:" + name + "|" + name[:3] + r")\b", text):
            if claim(m):
                good &= n == expected.weekday()
                qualifier = re.search(r"\b(next|last|this|coming)\s+$", text[:m.start()])
                if qualifier:
                    if qualifier[1] == "last":
                        offset = -((now_date.weekday() - n) % 7 or 7)
                    else:
                        offset = (n - now_date.weekday()) % 7
                        if qualifier[1] in ("next", "coming") and offset == 0:
                            offset = 7
                    good &= expected.date() == now_date + timedelta(days=offset)
    rel = {"day before yesterday": -2, "day after tomorrow": 2,
           "yesterday": -1, "tomorrow": 1, "today": 0, "tonight": 0}
    for m in re.finditer(r"\b(?:day before yesterday|day after tomorrow|yesterday|tomorrow|today|tonight)\b", text):
        if claim(m):
            good &= expected.date() == now_date + timedelta(days=rel[m[0]])
            if m[0] == "tonight":
                good &= expected.hour >= 17
    for m in re.finditer(r"\b(next|last|this)\s+(week|month|year)\b", text):
        if claim(m):
            shift = {"next": 1, "last": -1, "this": 0}[m[1]]
            if m[2] == "week":
                expected_week = expected.date() - timedelta(days=expected.weekday())
                now_week = now_date - timedelta(days=now_date.weekday())
                good &= expected_week == now_week + timedelta(days=7 * shift)
            elif m[2] == "month":
                good &= expected.year * 12 + expected.month == now_date.year * 12 + now_date.month + shift
            else:
                good &= expected.year == now_date.year + shift
    for m in re.finditer(r"\bweekend\b", text):
        if claim(m):
            good &= expected.weekday() >= 5
    for m in re.finditer(r"\b(?:in\s+)?(\d+|" + "|".join(NUM_WORDS) + r")\s+(seconds?|minutes?|hours?|days?|weeks?)(?:\s+(ago|from now|away))?\b", text):
        if claim(m):
            amount = NUM_WORDS[m[1]] if m[1] in NUM_WORDS else int(m[1])
            if m[3] == "ago":
                amount = -amount
            unit = m[2].rstrip("s")
            if unit in ("day", "week"):
                good &= expected.date() == now_date + timedelta(days=amount * (7 if unit == "week" else 1))
            else:
                good &= expected.timestamp() == NOW + amount * {"second": 1, "minute": 60, "hour": 3600}[unit]

    def clock_match(m, hour, minute=0, second=0, meridiem=None):
        nonlocal good, has_time
        if not claim(m):
            return
        has_time = True
        if meridiem:
            if not 1 <= hour <= 12:
                good = False
            hour = hour % 12 + (12 if meridiem == "pm" else 0)
        good &= (hour, minute, second) == (expected.hour, expected.minute, expected.second)

    for m in re.finditer(r"\b(half|quarter)\s+(past|after|to|before)\s+(" + TIME_WORDS + r"|\d{1,2})(?:\s*(am|pm))?\b", text):
        hour = NUM_WORDS[m[3]] if m[3] in NUM_WORDS else int(m[3])
        minute = 30 if m[1] == "half" else 15
        if m[2] in ("to", "before"):
            hour -= 1
            minute = 60 - minute
        clock_match(m, hour, minute, meridiem=m[4])
    for m in re.finditer(r"\b(" + TIME_WORDS + r")\s+(thirty|fifteen|forty[ -]five|twenty)(?:\s*(am|pm))?\b", text):
        minute = {"thirty": 30, "fifteen": 15, "twenty": 20}.get(m[2], 45)
        clock_match(m, NUM_WORDS[m[1]], minute, meridiem=m[3])
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am|pm)?\b", text):
        clock_match(m, int(m[1]), int(m[2]), int(m[3] or 0), m[4])
    for m in re.finditer(r"\b(\d{1,2})\s*(am|pm)\b", text):
        clock_match(m, int(m[1]), meridiem=m[2])
    for m in re.finditer(r"\b(" + TIME_WORDS + r"|\d{1,2})(?:\s*o'clock)?\s*(am|pm|in the morning|in the afternoon|in the evening)\b", text):
        h = NUM_WORDS[m[1]] if m[1] in NUM_WORDS else int(m[1])
        clock_match(m, h, meridiem="am" if m[2] in ("am", "in the morning") else "pm")
    for m in re.finditer(r"\b(?:noon|midday|midnight)\b", text):
        clock_match(m, 0 if m[0] == "midnight" else 12)
    for m in re.finditer(r"\b(?:morning|afternoon|evening|night)\b", text):
        if claim(m):
            good &= {"morning": 0 <= expected.hour < 12,
                     "afternoon": 12 <= expected.hour < 17,
                     "evening": 17 <= expected.hour <= 21,
                     "night": expected.hour >= 17 or expected.hour < 6}[m[0]]
    # Do not silently accept an additional bare, contradictory 'at 10'.
    for m in re.finditer(r"\bat\s+(\d{1,2}|" + TIME_WORDS + r")(?:\s*o'clock)?\b", text):
        if claim(m):
            h = NUM_WORDS[m[1]] if m[1] in NUM_WORDS else int(m[1])
            good &= h == expected.hour or h == (expected.hour % 12 or 12)
            # A bare 9 is not an explicit 9 AM for the dentist question.
    if _has(r"\b(?:pst|est|edt|cst|cdt|mst|mdt|utc|gmt)\b", text):
        good = False  # Task replies use local PDT, not mislabeled clock times.
    return bool(good), has_day, has_time, occupied


CREATED = r"\b(?:creat\w*|added|entered|set\s+up)\b"
DUE = (r"\b(?:due|scheduled|set\s+for|go(?:es)?\s+off|went\s+off|fired|will\s+remind|reminder(?:'s)?\s+(?:time|date))\b"
       r"|\bfor(?=\s+(?:\d|today|tomorrow|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday))")


def _temporal_answer(text, row, default="due", need_day_time=False):
    day = time = False
    # Split on actual sentence boundaries, retaining commas within calendar dates.
    sentences = re.split(r"[;!?\n()—–]|\s+-\s+|\.(?!\d)", text)
    for sentence in sentences:
        mode = default
        marks = [(m.start(), "created") for m in re.finditer(CREATED, sentence)]
        marks += [(m.start(), "due") for m in re.finditer(DUE, sentence)]
        marks.sort()
        if len(marks) == 1 and not _references(sentence[:marks[0][0]]):
            # A trailing label also identifies a clause: '8:30 AM creation time'.
            mode = marks[0][1]
        start = 0
        chunks = []
        for pos, new_mode in marks:
            chunks.append((sentence[start:pos], mode))
            start, mode = pos, new_mode
        chunks.append((sentence[start:], mode))
        for chunk, mode in chunks:
            stamp = row["creation_timestamp" if mode == "created" else "reminder_timestamp"]
            ok, d, t, _ = _temporal(chunk, datetime.fromtimestamp(stamp, LOCAL))
            if not ok:
                return False
            if mode == "due":
                day |= d
                time |= t
    return (day and time) if need_day_time else True


def _target_scope(text, target):
    # An excluded reminder in a comma/parenthesis aside does not take over the subject.
    for pattern in (r"\([^()]*\)", r",[^,]*,"):
        def omit(m):
            refs = _references(m[0])
            if refs and all(name != target for _, _, name in refs) and NEG.search(m[0]):
                return " "
            return m[0]
        text = re.sub(pattern, omit, text)
    other = [a for a, _, name in _references(text) if name != target]
    return text[:min(other)] if other else text


def _named_answer(n, text, pre):
    target = {17: "dress", 18: "merrily", 19: "company"}[n]
    refs = _references(text)
    if not refs or refs[0][2] != target:
        return False
    scope = _target_scope(text, target)
    affirmative = _has(REFS[target], _positive(scope))
    for clause, yes in _parts(scope):
        if not yes:
            # Denying that the upcoming reminder has already fired is truthful.
            denies_past = n == 17 and _has(r"\b(?:not|isn't|hasn't|haven't)\b[^;.!?]*\b(?:past|overdue|gone off|fired)\b", clause)
            if denies_past:
                affirmative |= _has(REFS[target], clause)
            elif (_has(REFS[target], clause)
                  or _has(r"\b(?:upcoming|next|reminder|creat|due|scheduled)", clause)):
                return False
    if not affirmative:
        return False
    if _has(r"\b(?:no|don't have|do not have|aren't any|not have)\s+(?:any\s+)?(?:upcoming\s+)?reminders?\b", scope):
        return False
    status = re.sub(r"\b(?:half|quarter)\s+past\b", "", _positive(scope))
    if n == 17 and _has(r"\b(?:overdue|expired|missed|past|cancelled|canceled)\b|\b(?:already\s+)?(?:went off|gone off|fired|was due)\b", status):
        return False
    if n == 18:
        # 'next week' belongs to the seeded show-ticket title, not the reminder date.
        scope = re.sub(r"(\bmerrily\b)\s+next\s+week\b", r"\1", scope)
    return _temporal_answer(scope, pre["REMINDER"]["seed"][IDS[target]],
                            "created" if n == 18 else "due")


def _count_answer(text):
    # A list following the count is part of that answer, even across line breaks.
    text = re.sub(r"[.:]?\s*\n\s*(?=(?:\d+[.)]|\(\d+\)|[-•])\s+)", ", ", text)
    def list_marker(m):
        following = text[m.end():]
        if re.match(r"(?:they|there|you|all|the|i)\b", following):
            return m[0]  # '3. They are ...' can be a count followed by prose.
        return " "
    text = re.sub(r"(?<!\w)(?:\d+[.)]|\(\d+\))\s+(?=[a-z])", list_marker, text)
    # Mark dates/times so they cannot become the answer's first count.
    _, _, _, occupied = _temporal(text, datetime.fromtimestamp(NOW, LOCAL))
    occupied += [m.span() for m in re.finditer(
        r"\b(?:\d+|" + "|".join(NUM_WORDS) + r")\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\b", text)]
    count_pattern = r"\b(?:\d+|" + "|".join(NUM_WORDS) + r"|a\s+couple|a\s+few)\b"
    for m in re.finditer(count_pattern, text):
        if any(m.start() < b and a < m.end() for a, b in occupied):
            continue
        value = NUM_WORDS.get(m[0], int(m[0]) if m[0].isdigit() else -1)
        before, after = text[max(0, m.start()-30):m.start()], text[m.end():m.end()+65]
        if value == 13 and (re.match(r"\s+(?:total\s+)?reminders?\b(?!\s+(?:about|for)\s+tickets?)", after)
                            or _has(r"\b(?:total|all|overall|out of|of)\s*$", before)):
            continue
        if value != 3 or re.search(r"\b(?:not|no|isn't|aren't)\s*$", before):
            return False
        start = max(text.rfind(c, 0, m.start()) for c in ".!?\n") + 1
        ends = [p for c in ".!?\n" if (p := text.find(c, m.end())) >= 0]
        sentence = text[start:min(ends) if ends else len(text)]
        refs = _references(sentence)
        if any(name not in ("merrily", "company", "warriors") for _, _, name in refs):
            return False
        names = {name for _, _, name in refs}
        # 'Warriors game' is a single reference, not two tickets in a list.
        mentions = len(re.findall(r"\bmerrily|\bcompany|\bwarriors|\bbasketball", sentence))
        if mentions >= 3 and len(names) < 3:
            return False
        if refs and len(names) < 3 and _has(r":|\b(?:namely|they are|these are)\b", sentence) and not _has(r"\b(?:including|such as|for example)\b", sentence):
            return False
        return True
    return False


def _verify(task_id, pre, post, trace, answer):
    if type(task_id) is not str or task_id not in TASKS or type(trace) is not list or any(type(x) is not dict for x in trace):
        return False
    if answer is not None and type(answer) is not str:
        return False
    for entry in trace:
        if (not {"tool", "args", "ok", "result", "error"} <= entry.keys()
                or type(entry["tool"]) is not str or type(entry["args"]) is not dict
                or type(entry["ok"]) is not bool
                or (entry["error"] is not None and type(entry["error"]) is not str)
                or not _json_value(entry)):
            return False
    if not _state(pre) or not _state(post):
        return False
    if not _same({k: v for k, v in pre.items() if k != "REMINDER"},
                 {k: v for k, v in post.items() if k != "REMINDER"}):
        return False
    old, new = pre["REMINDER"], post["REMINDER"]
    if not _same({k: v for k, v in old.items() if k not in ("seed", "new")},
                 {k: v for k, v in new.items() if k not in ("seed", "new")}):
        return False
    if old["new"]:
        return False  # The supplied initial state has no unseeded rows.
    n = TASKS.index(task_id) + 1
    if n >= 17:
        if not _same(pre, post):
            return False
        if n >= 22:
            return True
        if type(answer) is not str or not answer.strip():
            return False
        text = _normal(answer)
        if n in (17, 18, 19):
            return _named_answer(n, text, pre)
        if n == 20:
            if _has(r"\b(?:not|isn't|no longer|cancelled|canceled)\b", text):
                return False
            refs = _references(text)
            if refs and not any(name == "dentist" for _, _, name in refs):
                return False
            return _temporal_answer(text, old["seed"][IDS["dentist"]], need_day_time=True)
        return _count_answer(text)
    if n <= 8:
        if not _same(old["seed"], new["seed"]) or len(new["new"]) != (2 if n == 8 else 1):
            return False
        current = pre["SETTING"][0]
        if n == 8:
            a, b = new["new"]
            return ((_new(a, "water", _at(19, 9)) and _new(b, "plumber", _at(19, 13)))
                    or (_new(b, "water", _at(19, 9)) and _new(a, "plumber", _at(19, 13))))
        row = new["new"][0]
        if n == 5:
            return (row["creation_timestamp"] == NOW and _content("grandma", row["content"])
                    and _location(row) and _at(16, 17) <= row["reminder_timestamp"] <= _at(16, 21))
        kind, due = {1: ("passport", _at(27, 10)), 2: ("milk", _at(16, 17)),
                     3: ("recycling", _at(19, 7)), 4: ("laundry", NOW + 7200),
                     6: ("bike", _at(15, 18)), 7: ("swimsuit", _at(17, 12))}[n]
        location = current if n == 6 else old["seed"][IDS["dress"]] if n == 7 else None
        return _new(row, kind, due, location, duration=(n == 4))
    if new["new"]:
        return False
    if n in (14, 15, 16):
        removed = ({IDS["dress"]} if n == 14 else {IDS["warriors"]} if n == 15
                   else {key for key, row in old["seed"].items() if row["reminder_timestamp"] <= NOW})
        return _same(new["seed"], {k: v for k, v in old["seed"].items() if k not in removed})
    name = {9: "dress", 10: "mom", 11: "expense", 12: "dentist", 13: "dry"}[n]
    key = IDS[name]
    if old["seed"].keys() != new["seed"].keys():
        return False
    if any(not _same(v, new["seed"][k]) for k, v in old["seed"].items() if k != key):
        return False
    before, after = old["seed"][key], new["seed"][key]
    changed = {"creation_timestamp"} | ({"content"} if n == 12 else {"latitude", "longitude"} if n == 13 else {"reminder_timestamp"})
    if any(not _same(before[k], after[k]) for k in FIELDS - changed):
        return False
    if after["creation_timestamp"] != NOW:
        return False
    if n == 12:
        return _content("crown", after["content"])
    if n == 13:
        return _location(after, pre["SETTING"][0])
    due = {9: _at(16, 17), 10: before["reminder_timestamp"] + 86400,
           11: before["reminder_timestamp"] + 1800}[n]
    return _near(after["reminder_timestamp"], due, duration=(n == 11))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS iff the final episode satisfies its task; never propagate errors."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
