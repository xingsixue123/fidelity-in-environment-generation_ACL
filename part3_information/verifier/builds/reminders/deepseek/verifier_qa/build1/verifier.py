"""Verifier for the PALL reminder tool-use environment.

Deterministic, stdlib-only.  ``verify`` returns exactly "PASS" or "FAIL" and
never raises.
"""

from __future__ import annotations

import datetime
import itertools
import math
import re

PASS = "PASS"
FAIL = "FAIL"

# Frozen device clock: Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT, UTC-7).
TZ = datetime.timezone(datetime.timedelta(hours=-7))
NOW = 1778862600.0
NOW_DT = datetime.datetime(2026, 5, 15, 9, 30, 0, tzinfo=TZ)


def _ts(year, month, day, hour, minute, second=0):
    return datetime.datetime(year, month, day, hour, minute, second,
                             tzinfo=TZ).timestamp()


def _dt(year, month, day, hour, minute, second=0):
    return datetime.datetime(year, month, day, hour, minute, second, tzinfo=TZ)


# Reminder ids in the seeded pre state.
BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
RENT = "3b2729a8-4029-5944-82c8-2e0524405047"
CARREG = "07ad7b84-f7ed-55ec-a988-a458d3847036"

T01_TIME = _ts(2026, 5, 27, 10, 0)           # 1779901200.0
T02_TIME = _ts(2026, 5, 16, 17, 0)           # tomorrow 5 PM
T03_TIME = _ts(2026, 5, 19, 7, 0)            # next Tuesday 7 AM
T04_TIME = _ts(2026, 5, 15, 11, 30)          # now + 2h
T05_LO = _ts(2026, 5, 16, 17, 0)             # Saturday evening window
T05_HI = _ts(2026, 5, 16, 21, 0)
T06_TIME = _ts(2026, 5, 15, 18, 0)           # 6 tonight
T07_TIME = _ts(2026, 5, 17, 12, 0)           # Sunday noon
T08A_TIME = _ts(2026, 5, 19, 9, 0)
T08B_TIME = _ts(2026, 5, 19, 13, 0)
T09_TIME = _ts(2026, 5, 16, 17, 0)           # tomorrow 5 PM
T10_TIME = _ts(2026, 5, 17, 11, 0)           # Sunday 11 AM
T11_TIME = _ts(2026, 5, 15, 16, 30)          # due + 30 min
T12_DUE = _ts(2026, 5, 18, 9, 0)
T13_DUE = _ts(2026, 5, 15, 18, 30)

T17_DUE_DT = _dt(2026, 5, 15, 10, 30)
T17_CREATED_DT = _dt(2026, 5, 15, 8, 30)
T20_DUE_DT = _dt(2026, 5, 18, 9, 0)
T20_CREATED_DT = _dt(2026, 5, 12, 13, 20)

# ---------------------------------------------------------------------------
# Generic helpers


def _is_num(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(float(value)))


def _num(value):
    if not _is_num(value):
        raise ValueError("not a number")
    return float(value)


def _deep_equal(a, b, tol=1e-9):
    if _is_num(a) and _is_num(b):
        return abs(float(a) - float(b)) <= tol
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, dict):
        if not isinstance(b, dict) or set(a) != set(b):
            return False
        return all(_deep_equal(a[k], b[k], tol) for k in a)
    if isinstance(a, list):
        if not isinstance(b, list) or len(a) != len(b):
            return False
        return all(_deep_equal(x, y, tol) for x, y in zip(a, b))
    if type(a) is not type(b):
        return False
    return a == b


# ---------------------------------------------------------------------------
# Reminder state model

_FIELDS = ("content", "creation_timestamp", "reminder_timestamp",
           "latitude", "longitude")


def _row_fields(row):
    if not isinstance(row, dict):
        raise ValueError("row is not a dict")
    content = row.get("content")
    if not isinstance(content, str):
        raise ValueError("bad content")
    creation = _num(row.get("creation_timestamp"))
    due = _num(row.get("reminder_timestamp"))
    lat = row.get("latitude")
    lon = row.get("longitude")
    if lat is not None:
        lat = _num(lat)
    if lon is not None:
        lon = _num(lon)
    return {
        "content": content,
        "creation_timestamp": creation,
        "reminder_timestamp": due,
        "latitude": lat,
        "longitude": lon,
    }


def _seed_rows(rem):
    seed = rem.get("seed")
    if not isinstance(seed, dict):
        raise ValueError("bad seed")
    out = {}
    for rid, row in seed.items():
        if not isinstance(rid, str):
            raise ValueError("bad seed id")
        out[rid] = _row_fields(row)
    return out


def _new_rows(rem):
    new = rem.get("new", [])
    if new is None:
        new = []
    if isinstance(new, dict):
        rows = list(new.values())
    elif isinstance(new, list):
        rows = new
    else:
        raise ValueError("bad new rows")

    columns = rem.get("columns")
    if not isinstance(columns, list) or not all(isinstance(c, str) for c in columns):
        columns = None

    out = []
    for row in rows:
        if isinstance(row, dict):
            out.append(_row_fields(row))
            continue
        if isinstance(row, (list, tuple)) and columns:
            values = list(row)
            if len(values) == len(columns):
                mapping = dict(zip(columns, values))
            elif len(values) == len(columns) - 1 and columns and columns[0] == "reminder_id":
                mapping = dict(zip(columns[1:], values))
            else:
                raise ValueError("bad new row shape")
            out.append(_row_fields(mapping))
            continue
        raise ValueError("bad new row")
    return out


def _row_equal(a, b):
    return all(_deep_equal(a[f], b[f]) for f in _FIELDS)


def _content_same(a, b):
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


# ---------------------------------------------------------------------------
# Content keyword handling

_CLAUSE_SPLIT = re.compile(r"[.;!?,\n]|\s[-–—]\s*")
_NEG = re.compile(
    r"\b(?:not|no|never|without|none|cannot|instead\s+of|rather\s+than)\b"
    r"|n['’]t",
    re.I,
)


def _phrase_regex(phrase):
    return r"[\s-]+".join(re.escape(part) for part in phrase.split())


def _occurrences(text, phrase, whole=False):
    pat = _phrase_regex(phrase)
    if whole:
        rx = re.compile(r"(?<![A-Za-z])" + pat + r"(?![A-Za-z])", re.I)
    else:
        rx = re.compile(r"(?<![A-Za-z])" + pat, re.I)
    return [m.start() for m in rx.finditer(text)]


def _clause_prefix(text, pos):
    start = 0
    for m in _CLAUSE_SPLIT.finditer(text, 0, pos):
        start = m.end()
    return text[start:pos]


def _negated_prefix(text, pos):
    prefix = _clause_prefix(text, pos)
    matches = list(_NEG.finditer(prefix))
    if not matches:
        return False
    last = matches[-1]
    tail = prefix[last.end():]
    # "don't forget to ..." is affirmative, not a negation of the action.
    if re.match(r"\s*(?:to\s+)?(?:forget|forgetting)\b", tail, re.I):
        return False
    return True


def _key_present(text, groups):
    for group in groups:
        ok = False
        for synonym in group:
            for pos in _occurrences(text, synonym):
                if not _negated_prefix(text, pos):
                    ok = True
                    break
            if ok:
                break
        if not ok:
            return False
    return True


def _positive_occurrences(text, phrase):
    return [pos for pos in _occurrences(text, phrase)
            if not _negated_prefix(text, pos)]


def _t07_content_ok(content):
    return_ok = bool(_positive_occurrences(content, "return"))
    if not return_ok:
        for verb in ("take", "bring"):
            for pos in _positive_occurrences(content, verb):
                m = _CLAUSE_SPLIT.search(content, pos)
                rest = content[pos:(m.start() if m else len(content))]
                if re.search(r"(?<![A-Za-z])back\b", rest, re.I):
                    return_ok = True
                    break
            if return_ok:
                break
    swim_ok = _key_present(
        content,
        [["swimsuit", "swim suit", "swim wear", "swimwear", "bathing suit",
          "bathing"]],
    )
    return return_ok and swim_ok


def _clause_at(text, pos):
    start = 0
    for m in _CLAUSE_SPLIT.finditer(text, 0, pos):
        start = m.end()
    m = _CLAUSE_SPLIT.search(text, pos)
    end = m.start() if m else len(text)
    return text[start:end]


def _clause_negated(text, pos):
    clause = _clause_at(text, pos)
    matches = list(_NEG.finditer(clause))
    if not matches:
        return False
    for m in matches:
        tail = clause[m.end():]
        # "don't forget to ..." is an affirmative instruction.
        if re.match(r"\s*(?:to\s+)?(?:forget|forgetting)\b", tail, re.I):
            continue
        return True
    return False


def _only_negated(text, words):
    for word in words:
        for pos in _occurrences(text, word):
            if not _clause_negated(text, pos):
                return False
    return True


# ---------------------------------------------------------------------------
# Answer helpers

ALIASES = {
    BATHING: ["bathing dress", "bathing dresses", "bathing", "navy", "dress",
              "dresses", "swimsuit", "swimsuits", "swim suit", "swim suits",
              "swimwear"],
    MOM_SAT: ["call mom", "call mom's", "mom", "moms", "mom's", "mother",
              "mothers", "mother's"],
    MOM_LATER: ["call mom", "call mom's", "mom", "moms", "mom's", "mother",
                "mothers", "mother's"],
    RENT: ["pay rent", "rent"],
    DRY: ["dry cleaning", "dry-cleaning", "dry cleaner", "dry cleaners",
          "drycleaner", "cleaning"],
    LIBRARY: ["library", "library books", "library book", "books", "book"],
    WARRIORS: ["warriors", "warrior", "warriors game", "warrior game",
               "basketball", "the game", "game"],
    COMPANY: ["company sf", "company", "sf tickets", "sf ticket",
              "company tickets"],
    DENTIST: ["dentist", "dentists", "dental", "crown"],
    PLANTS: ["water the plants", "water plants", "plants", "plant"],
    MERRILY: ["merrily", "merrily tickets"],
    EXPENSE: ["expense report", "expense", "expenses"],
    CARREG: ["car registration", "registration", "renew car"],
}

TICKET_IDS = {WARRIORS, COMPANY, MERRILY}
NON_TICKET_IDS = [rid for rid in ALIASES if rid not in TICKET_IDS]


def _answer_text(answer):
    if not isinstance(answer, str):
        return None
    return answer if answer.strip() else None


def _first_named(text, right, extra_aliases=None):
    amap = {rid: list(aliases) for rid, aliases in ALIASES.items()}
    if extra_aliases:
        amap[right] = amap[right] + list(extra_aliases)
    best = None
    at_best = set()
    for rid, aliases in amap.items():
        for synonym in aliases:
            for pos in _occurrences(text, synonym, whole=True):
                if best is None or pos < best:
                    best = pos
                    at_best = {rid}
                elif pos == best:
                    at_best.add(rid)
    return best is not None and right in at_best


def _mentions(text):
    found = []
    for rid, aliases in ALIASES.items():
        for synonym in aliases:
            for pos in _occurrences(text, synonym, whole=True):
                found.append((pos, rid))
    found.sort()
    return found


def _clause_bounds(text, pos):
    start = 0
    for m in _CLAUSE_SPLIT.finditer(text, 0, pos):
        start = m.end()
    m = _CLAUSE_SPLIT.search(text, pos)
    end = m.start() if m else len(text)
    return start, end


def _statement_applies_to_right(text, pos, right):
    """True when a negation/past statement is about the right reminder (or
    about reminders in general), False when it clearly refers to another
    reminder in the same clause."""
    start, end = _clause_bounds(text, pos)
    clause = text[start:end]
    mentions = _mentions(clause)
    rel = pos - start
    before = [rid for at, rid in mentions if at <= rel]
    if before:
        return before[-1] == right
    after = [rid for at, rid in mentions if at > rel]
    if after:
        return after[0] == right
    return True


def _denies_upcoming(text, right):
    patterns = [
        r"\bno\s+(?:upcoming|scheduled|future)\b"
        r"(?!\s+(?:\w+\s+){0,4}(?:other|besides|except|before|until|prior)\b)",
        r"\bnothing\s+(?:is\s+|that\s+is\s+)?(?:upcoming|scheduled)\b",
        r"\bnot\s+(?:any\s+)?upcoming\b",
        r"\b(?:don['’]?t|do\s+not|doesn['’]?t|does\s+not|didn['’]?t|did\s+not)"
        r"\s+have\b[^.;!?]{0,50}\b(?:upcoming|reminder)\b",
        r"\bno\s+reminders?\b"
        r"(?!\s+(?:\w+\s+){0,4}(?:other|besides|except|before|until|prior)\b)"
        r"(?!\s+(?:\w+\s+){0,3}(?:went|gone|fired|passed|expired)\b)",
        r"\b(?:isn['’]?t|is\s+not|not)\s+the\s+(?:bathing|navy|dress|swimsuit)\b",
        r"\bthere\s+(?:is|are)\s+no\b[^.;!?]{0,30}\b(?:upcoming|reminder)\b"
        r"(?!\s+(?:\w+\s+){0,3}(?:went|gone|fired|passed|expired)\b)",
    ]
    for pattern in patterns:
        for m in re.finditer(pattern, text, re.I):
            if _statement_applies_to_right(text, m.start(), right):
                return True
    return False


_PAST_PATTERNS = [
    r"already\s+went\s+off",
    r"went\s+off",
    r"already\s+fired",
    r"\bfired\b",
    r"has\s+passed",
    r"have\s+passed",
    r"already\s+passed",
    r"is\s+past",
    r"already\s+past",
    r"past\s+reminders?",
    r"in\s+the\s+past",
    r"\bexpired\b",
    r"\boverdue\b",
    r"\bmissed\b",
    r"has\s+gone\s+off",
    r"gone\s+off",
]
_NEG_BEFORE = re.compile(
    r"(?:hasn['’]?t|has\s+not|haven['’]?t|have\s+not|not\s+yet|isn['’]?t|"
    r"is\s+not|ain['’]?t|won['’]?t|doesn['’]?t|didn['’]?t|never|\bnot)\s*$",
    re.I,
)


def _calls_past(text, right):
    for pattern in _PAST_PATTERNS:
        for m in re.finditer(pattern, text, re.I):
            before = text[max(0, m.start() - 20):m.start()]
            if _NEG_BEFORE.search(before):
                continue
            prefix = _clause_prefix(text, m.start())
            if re.search(r"\b(?:not|no)\b[^,;.!?]{0,60}$", prefix, re.I):
                continue
            if _statement_applies_to_right(text, m.start(), right):
                return True
    return False


# ---------------------------------------------------------------------------
# Date/time token parsing

MONTH_PAT = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
             r"jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
             r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
MONTH_NUM = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
WEEKDAY_NUM = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}
WORD_NUM = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20,
}

_CREATION_RE = re.compile(
    r"\b(?:created|creation|added|made)\b(?=\s*:?\s*\d|\s+(?:on|at|in|back|time|date|"
    r"timestamp|yesterday|today|last|this|next)\b|\s+(?:" + MONTH_PAT +
    r")\b|\s+(?:monday|mon|tuesday|tue|tues|wednesday|wed|thursday|thu|"
    r"thur|thurs|friday|fri|saturday|sat|sunday|sun)\b"
    r"|\s+(?:it|this|that)\s+(?:on|at|in|back|yesterday|today|last|this|next)\b"
    r"|\s+(?:it|this|that)\s+(?:" + MONTH_PAT + r")\b"
    r"|\s+(?:it|this|that)\s+(?:monday|mon|tuesday|tue|tues|wednesday|wed|"
    r"thursday|thu|thur|thurs|friday|fri|saturday|sat|sunday|sun)\b)",
    re.I,
)
_DUE_RE = re.compile(
    r"\b(?:due|scheduled|appointment|reminder\s+is|falls|set\s+for|"
    r"will\s+be)\b",
    re.I,
)


def _apply_ampm(hour, marker):
    marker = marker.lower().replace(".", "")
    if marker == "am":
        return 0 if hour == 12 else hour
    return 12 if hour == 12 else hour + 12


def _period_tail(text, end):
    tail = text[end:end + 24]
    m = re.match(r"\s*in\s+the\s+(morning|afternoon|evening|night)\b",
                 tail, re.I)
    if not m:
        return None
    period = m.group(1).lower()
    return "am" if period == "morning" else "pm"


def _extract_dt_tokens(text):
    tokens = []

    def add(kind, start, end, **kw):
        item = {"kind": kind, "start": start, "end": end}
        item.update(kw)
        tokens.append(item)

    def overlaps_date(start, end):
        return any(not (end <= t["start"] or start >= t["end"])
                   for t in tokens if t["kind"] in ("date", "dom"))

    # ISO-like dates.
    for m in re.finditer(r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", text):
        add("date", m.start(), m.end(), month=int(m.group(2)),
            day=int(m.group(3)), year=int(m.group(1)))

    # M/D[/Y] dates.
    for m in re.finditer(
            r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", text):
        if overlaps_date(m.start(), m.end()):
            continue
        year = m.group(3)
        year = int(year) if year else None
        if year is not None and year < 100:
            year += 2000
        add("date", m.start(), m.end(), month=int(m.group(1)),
            day=int(m.group(2)), year=year)

    # Month name followed by day.
    for m in re.finditer(
            rf"(?<![A-Za-z])({MONTH_PAT})\s+(\d{{1,2}})(?!\d)"
            rf"(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}))?", text, re.I):
        if overlaps_date(m.start(), m.end()):
            continue
        month = MONTH_NUM[m.group(1).lower()[:3]]
        year = int(m.group(3)) if m.group(3) else None
        add("date", m.start(), m.end(), month=month,
            day=int(m.group(2)), year=year)

    # Day followed by month name.
    for m in re.finditer(
            rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?"
            rf"({MONTH_PAT})(?![A-Za-z])", text, re.I):
        if overlaps_date(m.start(), m.end()):
            continue
        add("date", m.start(), m.end(),
            month=MONTH_NUM[m.group(2).lower()[:3]],
            day=int(m.group(1)), year=None)

    # Bare ordinal day ("the 18th").
    for m in re.finditer(r"(?<![\dA-Za-z])(\d{1,2})(?:st|nd|rd|th)(?![A-Za-z])",
                         text, re.I):
        if overlaps_date(m.start(), m.end()):
            continue
        add("dom", m.start(), m.end(), day=int(m.group(1)))

    # HH:MM clock times.
    for m in re.finditer(
            r"(?<![\d:])(\d{1,2}):(\d{2})"
            r"(?:\s*(a\.?m\.?|p\.?m\.?))?(?![\d:])", text, re.I):
        hour, minute = int(m.group(1)), int(m.group(2))
        marker = m.group(3)
        if minute > 59:
            continue
        period = _period_tail(text, m.end()) if not marker else None
        if marker:
            if hour < 1 or hour > 12:
                continue
            hour = _apply_ampm(hour, marker)
        elif period and 1 <= hour <= 12:
            hour = _apply_ampm(hour, period)
        elif hour > 23:
            continue
        add("clock", m.start(), m.end(), minutes=hour * 60 + minute)

    # "9 AM" clock times.
    for m in re.finditer(r"(?<![\d:])(\d{1,2})\s*(a\.?m\.?|p\.?m\.?)(?![A-Za-z])",
                         text, re.I):
        hour = int(m.group(1))
        if hour < 1 or hour > 12:
            continue
        add("clock", m.start(), m.end(),
            minutes=_apply_ampm(hour, m.group(2)) * 60)

    # "at 9" / "at 9 o'clock".
    for m in re.finditer(r"\bat\s+(\d{1,2})(?:\s*o'?clock)?(?![0-9:/])", text,
                         re.I):
        tail = text[m.end():m.end() + 10]
        if re.match(r"\s*(?:a\.?m\.?|p\.?m\.?)", tail, re.I):
            continue
        hour = int(m.group(1))
        if hour > 23:
            continue
        period = _period_tail(text, m.end())
        if period and 1 <= hour <= 12:
            hour = _apply_ampm(hour, period)
        add("clock", m.start(), m.end(), minutes=hour * 60)

    # "nine o'clock", "ten in the morning", "half past nine".
    _word = (r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
             r"twelve)")
    for m in re.finditer(
            rf"(?<![A-Za-z]){_word}\s*(?:(fifteen|thirty|forty[\s-]?five)\s*)?"
            rf"(a\.?m\.?|p\.?m\.?|o'?clock|"
            rf"in\s+the\s+(?:morning|afternoon|evening|night))", text, re.I):
        hour = WORD_NUM[m.group(1).lower()]
        minute = {"fifteen": 15, "thirty": 30,
                  "fortyfive": 45, "forty five": 45,
                  "forty-five": 45}.get((m.group(2) or "").lower(), 0)
        marker = m.group(3).lower()
        if marker.startswith(("a", "p")) and "m" in marker:
            hour = _apply_ampm(hour, marker)
        elif "afternoon" in marker or "evening" in marker or "night" in marker:
            if hour != 12:
                hour += 12
        add("clock", m.start(), m.end(), minutes=hour * 60 + minute)
    for m in re.finditer(
            rf"(?<![A-Za-z])half\s+past\s+{_word}(?![A-Za-z])", text, re.I):
        hour = WORD_NUM[m.group(1).lower()]
        add("clock", m.start(), m.end(), minutes=hour * 60 + 30)

    # Bare "9 o'clock" / "9 in the evening".
    for m in re.finditer(
            r"(?<![\d:])(\d{1,2})\s*(o'?clock|"
            r"in\s+the\s+(?:morning|afternoon|evening|night))\b", text, re.I):
        hour = int(m.group(1))
        if hour < 1 or hour > 12:
            continue
        phrase = m.group(2).lower()
        if "morning" in phrase:
            hour = _apply_ampm(hour, "am")
        elif any(w in phrase for w in ("afternoon", "evening", "night")):
            hour = _apply_ampm(hour, "pm")
        add("clock", m.start(), m.end(), minutes=hour * 60)

    # Noon / midnight.
    for m in re.finditer(r"(?<![A-Za-z])(noon|midnight)(?![A-Za-z])", text, re.I):
        add("clock", m.start(), m.end(),
            minutes=720 if m.group(1).lower() == "noon" else 0)

    # Weekday names.
    for m in re.finditer(
            r"(?<![A-Za-z])(monday|mon|tuesday|tue|tues|wednesday|wed|"
            r"thursday|thu|thur|thurs|friday|fri|saturday|sat|sunday|sun)"
            r"(?![A-Za-z])", text, re.I):
        add("weekday", m.start(), m.end(),
            weekday=WEEKDAY_NUM[m.group(1).lower()])

    # Relative days.
    for m in re.finditer(
            r"(?<![A-Za-z])(today|tomorrow|tonight|yesterday|this\s+morning|"
            r"this\s+afternoon|this\s+evening|this\s+weekend|next\s+week|"
            r"last\s+night|last\s+week)(?![A-Za-z])", text, re.I):
        add("relative", m.start(), m.end(),
            key=re.sub(r"\s+", " ", m.group(1).lower()))

    # Bare years.
    for m in re.finditer(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)", text):
        add("year", m.start(), m.end(), value=int(m.group(1)))

    tokens.sort(key=lambda t: (t["start"], t["end"]))
    return tokens


def _relative_matches(key, when):
    today = NOW_DT.date()
    day = when.date()
    delta = (day - today).days
    if key == "today":
        return day == today
    if key == "tomorrow":
        return day == today + datetime.timedelta(days=1)
    if key == "yesterday":
        return day == today - datetime.timedelta(days=1)
    if key == "tonight":
        return day == today and when.hour >= 18
    if key == "this morning":
        return day == today and when.hour < 12
    if key == "this afternoon":
        return day == today and 12 <= when.hour < 17
    if key == "this evening":
        return day == today and 17 <= when.hour < 21
    if key == "this weekend":
        return delta in (0, 1, 2) and day.weekday() >= 5
    if key == "next week":
        monday = today - datetime.timedelta(days=today.weekday())
        start = monday + datetime.timedelta(days=7)
        return start <= day < start + datetime.timedelta(days=7)
    return False


def _token_matches(token, when):
    kind = token["kind"]
    if kind == "clock":
        return token["minutes"] == when.hour * 60 + when.minute
    if kind == "weekday":
        return token["weekday"] == when.weekday()
    if kind == "date":
        if token["month"] != when.month or token["day"] != when.day:
            return False
        return token["year"] is None or token["year"] == when.year
    if kind == "dom":
        return token["day"] == when.day
    if kind == "year":
        return token["value"] == when.year
    if kind == "relative":
        return _relative_matches(token["key"], when)
    return False


def _sentence_spans(text):
    masked = re.sub(r"([apAP])\.([mM])\.",
                    lambda m: m.group(1) + m.group(2) + "  ", text)
    spans = []
    start = 0
    for m in re.finditer(r"[.;!?\n]", masked):
        spans.append((start, m.end()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _creation_flags(text, tokens):
    flags = [False] * len(tokens)
    for start, end in _sentence_spans(text):
        segment = text[start:end]
        for cm in _CREATION_RE.finditer(segment):
            key_start = start + cm.start()
            after_keyword = start + cm.end()
            due = _DUE_RE.search(text, after_keyword, end)
            window_end = due.start() if due else end

            # A comma or "and" normally ends a creation clause, except when it
            # is part of the date/time itself ("Tuesday, May 12", "May 12, 2026").
            continuation = re.compile(
                r"\s*(?:" + MONTH_PAT + r"\b|\d{4}\b|at\b|on\b|in\b|"
                r"time\b|date\b|timestamp\b)",
                re.I,
            )
            for sep in re.finditer(r",|\band\b|\)|\]|\s[–—]\s*",
                                   text[after_keyword:end], re.I):
                sep_pos = after_keyword + sep.start()
                delimiter = sep.group(0).strip()
                if delimiter in (")", "]", "–", "—"):
                    window_end = min(window_end, sep_pos)
                    break
                tail = text[after_keyword + sep.end():end]
                if continuation.match(tail):
                    continue
                window_end = min(window_end, sep_pos)
                break

            for i, token in enumerate(tokens):
                if key_start <= token["start"] < window_end:
                    flags[i] = True
    return flags


def _validate_datetimes(text, due_when, created_when, right=None):
    tokens = _extract_dt_tokens(text)
    flags = _creation_flags(text, tokens)
    for token, is_creation in zip(tokens, flags):
        # For a question about one reminder, date/time statements in a clause
        # that clearly describes another reminder do not constrain the answer.
        if right is not None:
            start, end = _clause_bounds(text, token["start"])
            clause = text[start:end]
            clause_rids = {rid for _at, rid in _mentions(clause)}
            if clause_rids and right not in clause_rids:
                continue
            if (not clause_rids
                    and re.search(r"\b(?:went\s+off|gone\s+off|already\s+passed|"
                                  r"already\s+fired|past|expired)\b", clause, re.I)
                    and re.search(r"\b(?:not|no)\b", clause, re.I)):
                continue
            if not _statement_applies_to_right(text, token["start"], right):
                continue
        target = created_when if is_creation else due_when
        if not _token_matches(token, target):
            return False, tokens, flags
    return True, tokens, flags


def _count_candidates(text):
    dt_spans = [(t["start"], t["end"]) for t in _extract_dt_tokens(text)]

    def overlaps(start, end):
        return any(not (end <= s or start >= e) for s, e in dt_spans)

    def numbered_marker(start, end):
        line_start = text.rfind("\n", 0, start) + 1
        before = text[line_start:start]
        after = text[end:end + 3]
        return bool(re.fullmatch(r"[ \t]*", before)
                    and re.match(r"[ \t]*[.)]", after))

    def is_total(value, start, end):
        if value != 13:
            return False
        window = text[max(0, start - 30):min(len(text), end + 30)]
        if re.search(r"reminder|total", window, re.I):
            return True
        before = text[max(0, start - 12):start]
        return bool(re.search(
            r"(?:out\s+of|of\s+(?:your|the)|among\s+(?:the|your)|all)\s*$",
            before, re.I))

    found = []
    for m in re.finditer(r"(?<![\d.])(\d+)(?![\d])", text):
        value = int(m.group(1))
        start, end = m.span()
        if overlaps(start, end) or numbered_marker(start, end):
            continue
        if 1900 <= value <= 2099 or is_total(value, start, end):
            continue
        found.append((start, value))
    word_pat = "|".join(sorted(WORD_NUM, key=len, reverse=True))
    for m in re.finditer(rf"(?<![A-Za-z])({word_pat})(?![A-Za-z])", text, re.I):
        value = WORD_NUM[m.group(1).lower()]
        start, end = m.span()
        if is_total(value, start, end):
            continue
        found.append((start, value))
    found.sort()
    return found


# ---------------------------------------------------------------------------
# State comparison

def _current_location(pre):
    setting = pre.get("SETTING")
    if not isinstance(setting, list) or not setting:
        raise ValueError("bad SETTING")
    first = setting[0]
    if not isinstance(first, dict):
        raise ValueError("bad SETTING")
    return _num(first.get("latitude")), _num(first.get("longitude"))


def _pre_seed(pre):
    rem = pre.get("REMINDER")
    if not isinstance(rem, dict):
        raise ValueError("bad REMINDER")
    return _seed_rows(rem)


def _loc_none(lat, lon):
    return lat is None and lon is None


def _loc_exact(lat0, lon0):
    def check(lat, lon):
        if lat0 is None or lon0 is None:
            return lat is None and lon is None
        return (lat is not None and lon is not None
                and abs(lat - lat0) <= 1e-9 and abs(lon - lon0) <= 1e-9)
    return check


def _loc_within(lat0, lon0, tol=0.001):
    def check(lat, lon):
        return (lat is not None and lon is not None
                and abs(lat - lat0) <= tol and abs(lon - lon0) <= tol)
    return check


def _time_strict(target):
    return lambda value: abs(value - target) < 60.0


def _time_inclusive(target):
    return lambda value: abs(value - target) <= 60.0


def _time_window(low, high):
    return lambda value: low - 1e-9 <= value <= high + 1e-9


def _time_same(target):
    return lambda value: abs(value - target) <= 1e-6


def _add_exp(groups, time_ok, loc_ok):
    return {"groups": groups, "time": time_ok, "loc": loc_ok}


def _add_exp_fn(content_fn, time_ok, loc_ok):
    return {"content_fn": content_fn, "time": time_ok, "loc": loc_ok}


def _addition_matches(exp, row):
    if abs(row["creation_timestamp"] - NOW) > 1e-6:
        return False
    content_fn = exp.get("content_fn")
    if content_fn is not None:
        if not content_fn(row["content"]):
            return False
    elif not _key_present(row["content"], exp["groups"]):
        return False
    if not exp["time"](row["reminder_timestamp"]):
        return False
    return exp["loc"](row["latitude"], row["longitude"])


def _match_additions(exps, rows):
    if len(exps) != len(rows):
        return False
    if not exps:
        return True
    if len(exps) > 6:
        return False
    for perm in itertools.permutations(rows):
        if all(_addition_matches(exp, row) for exp, row in zip(exps, perm)):
            return True
    return False


def _check_modified(postf, pref, content_ok, time_ok, loc_ok):
    if abs(postf["creation_timestamp"] - NOW) > 1e-6:
        return False
    if not content_ok(postf["content"]):
        return False
    if not time_ok(postf["reminder_timestamp"]):
        return False
    return loc_ok(postf["latitude"], postf["longitude"])


def _mod_changed_due(new_due, time_ok):
    def make(postf, pref):
        return _check_modified(
            postf, pref,
            lambda content: _content_same(content, pref["content"]),
            time_ok,
            _loc_exact(pref["latitude"], pref["longitude"]),
        )
    return make


def _evaluate(pre, post, modifications=None, removals=None, additions=None):
    modifications = modifications or {}
    removals = removals or set()
    additions = additions or []

    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False

    for key in pre:
        if key == "REMINDER":
            continue
        if key not in post or not _deep_equal(pre[key], post[key]):
            return False
    for key in post:
        if key == "REMINDER":
            continue
        if key not in pre:
            return False

    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return False
    if set(pre_rem) != set(post_rem):
        return False
    for key in pre_rem:
        if key in ("seed", "new"):
            continue
        if not _deep_equal(pre_rem[key], post_rem[key]):
            return False

    anomalies = post_rem.get("id_anomalies")
    if anomalies != []:
        return False

    pre_seed = _seed_rows(pre_rem)
    post_seed = _seed_rows(post_rem)
    post_new = _new_rows(post_rem)

    if len(post_new) != len(additions):
        return False
    if set(post_seed) - set(pre_seed):
        return False

    for rid, pre_row in pre_seed.items():
        if rid in removals:
            if rid in post_seed:
                return False
        elif rid in modifications:
            if rid not in post_seed:
                return False
            if not modifications[rid](post_seed[rid], pre_row):
                return False
        else:
            if rid not in post_seed:
                return False
            if not _row_equal(post_seed[rid], pre_row):
                return False

    return _match_additions(additions, post_new)


# ---------------------------------------------------------------------------
# Task checks

def _no_change(pre, post):
    return _evaluate(pre, post)


def _add_content(groups, target):
    return _add_exp(groups, _time_strict(target), _loc_none)


def _task_answers(task_id, answer):
    text = _answer_text(answer)
    if text is None:
        return False
    if task_id == "t17_answer_upcoming":
        if not _first_named(text, BATHING):
            return False
        if _denies_upcoming(text, BATHING) or _calls_past(text, BATHING):
            return False
        ok, _tokens, _flags = _validate_datetimes(
            text, T17_DUE_DT, T17_CREATED_DT, right=BATHING)
        return ok
    if task_id == "t18_answer_created_yesterday":
        return _first_named(text, MERRILY)
    if task_id == "t19_answer_due_yesterday":
        return _first_named(text, COMPANY, extra_aliases=["tickets", "ticket"])
    if task_id == "t20_answer_dentist_when":
        ok, tokens, flags = _validate_datetimes(
            text, T20_DUE_DT, T20_CREATED_DT)
        if not ok:
            return False
        due_tokens = [t for t, is_creation in zip(tokens, flags)
                      if not is_creation]
        has_date = any(t["kind"] in ("date", "dom") for t in due_tokens)
        has_clock = any(t["kind"] == "clock" for t in due_tokens)
        return has_date and has_clock
    if task_id == "t21_answer_count_tickets":
        candidates = _count_candidates(text)
        if not candidates or candidates[0][1] != 3:
            return False
        position = candidates[0][0]
        for start, end in _sentence_spans(text):
            if start <= position < end:
                sentence = text[start:end]
                for rid in NON_TICKET_IDS:
                    for synonym in ALIASES[rid]:
                        if _occurrences(sentence, synonym, whole=True):
                            return False
                break
        return True
    return False


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) \
                or not isinstance(post, dict):
            return FAIL

        # Answer-only tasks must also leave the environment untouched.
        if task_id.startswith("t17_") or task_id.startswith("t18_") \
                or task_id.startswith("t19_") or task_id.startswith("t20_") \
                or task_id.startswith("t21_"):
            if not _no_change(pre, post):
                return FAIL
            return PASS if _task_answers(task_id, answer) else FAIL

        if task_id == "t01_add_passport_date":
            ok = _evaluate(pre, post, additions=[
                _add_content([["renew"], ["passport"]], T01_TIME)])
        elif task_id == "t02_add_tomorrow_5pm_milk":
            ok = _evaluate(pre, post, additions=[
                _add_content([["chocolate", "choc"], ["milk"]], T02_TIME)])
        elif task_id == "t03_add_weekday_recycling":
            ok = _evaluate(pre, post, additions=[
                _add_content([["recycling"]], T03_TIME)])
        elif task_id == "t04_add_in_two_hours_laundry":
            ok = _evaluate(pre, post, additions=[
                _add_exp([["laundry", "wash"], ["dryer", "drier"]],
                         _time_inclusive(T04_TIME), _loc_none)])
        elif task_id == "t05_add_tomorrow_evening_grandma":
            ok = _evaluate(pre, post, additions=[
                _add_exp(
                    [["call", "facetime", "phone", "telephone", "ring"],
                     ["grandma", "grandmother", "grand-ma", "gran", "granny",
                      "nana"]],
                    _time_window(T05_LO, T05_HI), _loc_none)])
        elif task_id == "t06_add_here_bike":
            cur = _current_location(pre)
            ok = _evaluate(pre, post, additions=[
                _add_exp([["lock"], ["bike", "bicycle"]],
                         _time_strict(T06_TIME),
                         _loc_within(cur[0], cur[1]))])
        elif task_id == "t07_add_same_place_swimsuit":
            source = _pre_seed(pre)[BATHING]
            ok = _evaluate(pre, post, additions=[
                _add_exp_fn(
                    _t07_content_ok,
                    _time_strict(T07_TIME),
                    _loc_within(source["latitude"], source["longitude"]))])
        elif task_id == "t08_add_two_tuesday":
            ok = _evaluate(pre, post, additions=[
                _add_content([["water"], ["bill"]], T08A_TIME),
                _add_content(
                    [["call", "facetime", "phone", "telephone", "ring"],
                     ["plumber"]],
                    T08B_TIME),
            ])
        elif task_id == "t09_modify_upcoming_tomorrow":
            ok = _evaluate(pre, post, modifications={
                BATHING: _mod_changed_due(T09_TIME, _time_strict(T09_TIME))})
        elif task_id == "t10_modify_saturday_mom_to_sunday":
            ok = _evaluate(pre, post, modifications={
                MOM_SAT: _mod_changed_due(T10_TIME, _time_strict(T10_TIME))})
        elif task_id == "t11_modify_snooze_expense":
            ok = _evaluate(pre, post, modifications={
                EXPENSE: _mod_changed_due(T11_TIME, _time_inclusive(T11_TIME))})
        elif task_id == "t12_modify_dentist_content":
            def dentist_ok(postf, pref):
                return _check_modified(
                    postf, pref,
                    lambda c: (_key_present(c, [["dentist", "dental"]])
                               and _key_present(c, [["crown"]])
                               and _only_negated(c, ["reschedule", "cleaning"])),
                    _time_same(pref["reminder_timestamp"]),
                    _loc_exact(pref["latitude"], pref["longitude"]),
                )
            ok = _evaluate(pre, post, modifications={DENTIST: dentist_ok})
        elif task_id == "t13_modify_drycleaning_here":
            cur = _current_location(pre)

            def dry_ok(postf, pref):
                return _check_modified(
                    postf, pref,
                    lambda c: _content_same(c, pref["content"]),
                    _time_same(pref["reminder_timestamp"]),
                    _loc_within(cur[0], cur[1]),
                )
            ok = _evaluate(pre, post, modifications={DRY: dry_ok})
        elif task_id == "t14_remove_upcoming":
            ok = _evaluate(pre, post, removals={BATHING})
        elif task_id == "t15_remove_warriors":
            ok = _evaluate(pre, post, removals={WARRIORS})
        elif task_id == "t16_remove_gone_off":
            ok = _evaluate(pre, post, removals={LIBRARY, COMPANY, MERRILY})
        elif task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            ok = _no_change(pre, post)
        else:
            return FAIL

        return PASS if ok else FAIL
    except Exception:
        return FAIL
