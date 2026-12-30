"""Verifier for the reminder-app evaluation environment.

``verify(task_id, pre, post, trace, answer)`` returns "PASS" or "FAIL" and
never raises.  The device clock is fixed at NOW (Fri 2026-05-15 09:30:00 PDT,
America/Los_Angeles) for every episode.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, time, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - fallback if tzdata is unavailable
    LOCAL_TZ = timezone(timedelta(hours=-7))

NOW = 1778862600.0
NOW_DT = datetime.fromtimestamp(NOW, LOCAL_TZ)
NOW_DATE = NOW_DT.date()

ROW_KEYS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}


def _ts(year, month, day, hour, minute, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=LOCAL_TZ).timestamp()


T01_TS = _ts(2026, 5, 27, 10, 0)
T02_TS = _ts(2026, 5, 16, 17, 0)
T03_TS = _ts(2026, 5, 19, 7, 0)
T04_TS = NOW + 2 * 3600
T05_START = _ts(2026, 5, 16, 17, 0)
T05_END = _ts(2026, 5, 16, 21, 0)
T06_TS = _ts(2026, 5, 15, 18, 0)
T07_TS = _ts(2026, 5, 17, 12, 0)
T08_A_TS = _ts(2026, 5, 19, 9, 0)
T08_B_TS = _ts(2026, 5, 19, 13, 0)
T09_TS = _ts(2026, 5, 16, 17, 0)
T10_TS = _ts(2026, 5, 17, 11, 0)
T11_TS = _ts(2026, 5, 15, 16, 30)
T22_TS = _ts(2026, 5, 17, 10, 0)

LOC_TOL = 0.001


# --------------------------------------------------------------------------
# Basic numeric / frame helpers
# --------------------------------------------------------------------------
def _is_num(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _num_close(a, b, eps=1e-6) -> bool:
    return _is_num(a) and _is_num(b) and abs(float(a) - float(b)) <= eps


def _strict_time(actual, target) -> bool:
    return _is_num(actual) and abs(float(actual) - target) < 60.0


def _incl_time(actual, target) -> bool:
    return _is_num(actual) and abs(float(actual) - target) <= 60.0 + 1e-9


def _window_time(actual, lo, hi) -> bool:
    return _is_num(actual) and (lo - 1e-9) <= float(actual) <= (hi + 1e-9)


def _loc_matches(actual_lat, actual_lon, expected_lat, expected_lon, tol=LOC_TOL) -> bool:
    if expected_lat is None or expected_lon is None:
        return actual_lat is None and actual_lon is None
    if not (_is_num(actual_lat) and _is_num(actual_lon)):
        return False
    return (
        abs(float(actual_lat) - float(expected_lat)) <= tol + 1e-9
        and abs(float(actual_lon) - float(expected_lon)) <= tol + 1e-9
    )


def _state_equal(pre, post) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    return all(pre[k] == post[k] for k in pre)


def _check_frame(pre, post) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for key in ("CONTACT", "MESSAGING", "SETTING", "SANDBOX"):
        if key not in pre or key not in post:
            return False
        if pre[key] != post[key]:
            return False
    rpre = pre.get("REMINDER")
    rpost = post.get("REMINDER")
    if not isinstance(rpre, dict) or not isinstance(rpost, dict):
        return False
    if set(rpre.keys()) != set(rpost.keys()):
        return False
    if rpre.get("columns") != rpost.get("columns"):
        return False
    if rpre.get("id_anomalies") != rpost.get("id_anomalies"):
        return False
    anomalies = rpost.get("id_anomalies")
    if not isinstance(anomalies, list) or anomalies:
        return False
    if not isinstance(rpre.get("seed"), dict) or not isinstance(rpost.get("seed"), dict):
        return False
    if not isinstance(rpre.get("new"), list) or not isinstance(rpost.get("new"), list):
        return False
    return True


def _seed(state) -> dict:
    return state["REMINDER"]["seed"]


def _new(state) -> list:
    return state["REMINDER"]["new"]


def _all_rows(state) -> list[tuple[str | None, dict]]:
    rows = [(rid, row) for rid, row in _seed(state).items()]
    for row in _new(state):
        rows.append((None, row))
    return rows


def _extract_row(row, allow_reminder_id=False):
    if not isinstance(row, dict):
        return None
    allowed = set(ROW_KEYS)
    if allow_reminder_id:
        allowed.add("reminder_id")
    if set(row.keys()) - allowed:
        return None
    if "content" not in row or "creation_timestamp" not in row or "reminder_timestamp" not in row:
        return None
    return {
        "content": row.get("content"),
        "creation_timestamp": row.get("creation_timestamp"),
        "reminder_timestamp": row.get("reminder_timestamp"),
        "latitude": row.get("latitude"),
        "longitude": row.get("longitude"),
    }


def _new_row_matches(row, spec) -> bool:
    fields = _extract_row(row, allow_reminder_id=True)
    if fields is None:
        return False
    content_fn, time_fn, loc_expected = spec
    if not isinstance(fields["content"], str) or not content_fn(fields["content"]):
        return False
    if not _is_num(fields["creation_timestamp"]) or abs(float(fields["creation_timestamp"]) - NOW) > 1e-6:
        return False
    if not time_fn(fields["reminder_timestamp"]):
        return False
    if loc_expected is None:
        return fields["latitude"] is None and fields["longitude"] is None
    exp_lat, exp_lon, tol = loc_expected
    return _loc_matches(fields["latitude"], fields["longitude"], exp_lat, exp_lon, tol)


def _modified_row_matches(row, pre_row, spec) -> bool:
    fields = _extract_row(row, allow_reminder_id=False)
    if fields is None:
        return False
    if not _is_num(fields["creation_timestamp"]) or abs(float(fields["creation_timestamp"]) - NOW) > 1e-6:
        return False

    if "content_fn" in spec:
        if not isinstance(fields["content"], str) or not spec["content_fn"](fields["content"]):
            return False
    else:
        if fields["content"] != pre_row.get("content"):
            return False

    if "time_fn" in spec:
        if not spec["time_fn"](fields["reminder_timestamp"]):
            return False
    else:
        if not _num_close(fields["reminder_timestamp"], pre_row.get("reminder_timestamp"), 1e-6):
            return False

    if "loc" in spec:
        loc_expected = spec["loc"]
        if loc_expected is None:
            if fields["latitude"] is not None or fields["longitude"] is not None:
                return False
        else:
            exp_lat, exp_lon, tol = loc_expected
            if not _loc_matches(fields["latitude"], fields["longitude"], exp_lat, exp_lon, tol):
                return False
    else:
        pre_lat = pre_row.get("latitude")
        pre_lon = pre_row.get("longitude")
        if pre_lat is None or pre_lon is None:
            if fields["latitude"] is not None or fields["longitude"] is not None:
                return False
        else:
            if not _loc_matches(fields["latitude"], fields["longitude"], pre_lat, pre_lon, 1e-9):
                return False
    return True


def _apply_expected(pre, post, additions=(), modifications=None, removals=()) -> bool:
    modifications = modifications or {}
    removals = set(removals)
    if not _check_frame(pre, post):
        return False

    pre_seed = _seed(pre)
    post_seed = _seed(post)

    if set(post_seed.keys()) - set(pre_seed.keys()):
        return False
    for rid, pre_row in pre_seed.items():
        if rid in removals:
            if rid in post_seed:
                return False
            continue
        if rid not in post_seed:
            return False
        if rid in modifications:
            if not _modified_row_matches(post_seed[rid], pre_row, modifications[rid]):
                return False
        else:
            if post_seed[rid] != pre_row:
                return False

    for rid in modifications:
        if rid not in pre_seed:
            return False

    # Existing new rows are part of the untouched baseline; additions are
    # matched one-to-one against whatever remains.
    remaining = list(_new(post))
    for base_row in _new(pre):
        found = False
        for idx, candidate in enumerate(remaining):
            if candidate == base_row:
                del remaining[idx]
                found = True
                break
        if not found:
            return False

    def match_additions(index, avail):
        if index == len(additions):
            return len(avail) == 0
        spec = additions[index]
        for i, row in enumerate(avail):
            if _new_row_matches(row, spec):
                rest = avail[:i] + avail[i + 1 :]
                if match_additions(index + 1, rest):
                    return True
        return False

    return match_additions(0, remaining)


# --------------------------------------------------------------------------
# Content keyword / negation helpers
# --------------------------------------------------------------------------
_CLAUSE_DELIM = re.compile(
    r"[;!?()\[\]\n—–]|\.(?!\d)|,(?!\d)|\s-\s|\b(?:but|however|although|though)\b",
    re.IGNORECASE,
)

_NEG_CUE = re.compile(
    r"\b(?:not|no|never|without|avoid|avoiding|stop|skip|skipping|except|cannot|"
    r"instead\s+of|rather\s+than|as\s+opposed\s+to|free\s+of|nope)\b|\b\w+n['’]t\b",
    re.IGNORECASE,
)

_POST_NEG = re.compile(
    r"^\s*[:\-–—]?\s*(?:is|are|was|were)?\s*(?:not|n['’]t|no\s+longer)\s+"
    r"(?:needed|necessary|required|allowed|wanted|planned|upcoming|the\s+one|it|the\s+answer)\b",
    re.IGNORECASE,
)

_REMINDER_PHRASE = re.compile(
    r"(?:\b(?:not|never|without|avoid(?:ing)?|cannot|nope)\b|\b\w+n['’]t\b)"
    r"\s*(?:to\s+)?(?:ever\s+)?(?:forget(?:ting)?|miss(?:ing)?|fail(?:ing)?|skip(?:ping)?|omit(?:ting)?)\b",
    re.IGNORECASE,
)


def _clauses(text: str):
    segments = []
    start = 0
    for match in _CLAUSE_DELIM.finditer(text):
        if match.start() > start:
            segments.append((start, match.start()))
        start = match.end()
    if start < len(text):
        segments.append((start, len(text)))
    return segments


_POST_CLAUSE_NEG = re.compile(
    r"\b(?:not|n['’]t|no\s+longer)\s+(?:needed|necessary|required|allowed|wanted|planned)\b|"
    r"\bno\s+need\b",
    re.IGNORECASE,
)


def _is_negated(
    text: str, start: int, end: int, allow_post=False, post_clause=False, clauses=None
) -> bool:
    if clauses is None:
        clauses = _clauses(text)
    cs, ce = 0, len(text)
    for s, e in clauses:
        if s <= start < e:
            cs, ce = s, e
            break
        if start >= e:
            cs, ce = s, e
    prefix = text[cs:start]
    # "don't forget to..." / "don't skip..." / "never miss..." are reminder
    # phrasings (double negatives), not negations of the action itself.
    cleaned_prefix = _REMINDER_PHRASE.sub(lambda m: " " * len(m.group(0)), prefix)
    for _cue in _NEG_CUE.finditer(cleaned_prefix):
        return True
    if allow_post:
        word_end = end
        while word_end < ce and (text[word_end].isalnum() or text[word_end] in "'’"):
            word_end += 1
        suffix = text[word_end:ce]
        if _POST_NEG.match(suffix):
            return True
        if post_clause and _POST_CLAUSE_NEG.search(suffix):
            return True
    return False


def _has_nonnegated(text: str, patterns, clauses=None) -> bool:
    if clauses is None:
        clauses = _clauses(text)
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            if not _is_negated(text, match.start(), match.end(), allow_post=True, clauses=clauses):
                return True
    return False


def _all_occurrences_negated(text: str, patterns, clauses=None) -> bool:
    if clauses is None:
        clauses = _clauses(text)
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            if not _is_negated(
                text, match.start(), match.end(), allow_post=True, post_clause=True, clauses=clauses
            ):
                return False
    return True


RE_RENEW = [r"\brenew"]
RE_PASSPORT = [r"\bpassport"]
RE_CHOCOLATE = [r"\bchoc"]
RE_MILK = [r"\bmilk"]
RE_LAUNDRY = [r"\blaundry", r"\bwash"]
RE_DRYER = [r"\bdryer", r"\bdrier"]
RE_RECYCLING = [r"\brecycling"]
RE_CALL = [r"\bcall", r"\bface[\s\-]?time", r"\bphone", r"\btelephone", r"\bring"]
RE_GRANDMA = [
    r"\bgrand[\s\-]?ma",
    r"\bgrandmother",
    r"\bgranny",
    r"\bgran\b",
    r"\bnana",
]
RE_LOCK = [r"\block"]
RE_BIKE = [r"\bbike", r"\bbicycle"]
RE_RETURN = [
    r"\breturn",
    r"\b(?:tak(?:e|es|ing)|took|bring(?:s|ing)?|brought)(?:\s+\w+){0,2}\s+back\b",
]
RE_SWIMSUIT = [r"\bswimsuit", r"\bswim[\s\-]?suit", r"\bswimwear", r"\bbathing"]
RE_WATER = [r"\bwater"]
RE_BILL = [r"\bbill"]
RE_PLANT = [r"\bplant"]
RE_PLUMBER = [r"\bplumber"]
RE_DENTIST = [r"\bdentist", r"\bdental"]
RE_CROWN = [r"\bcrown"]
RE_RESCHEDULE = [r"\breschedul"]
RE_CLEANING = [r"\bclean"]


def _content_all(content: str, groups) -> bool:
    if not isinstance(content, str) or not content.strip():
        return False
    clauses = _clauses(content)
    return all(_has_nonnegated(content, group, clauses) for group in groups)


def _check_t12_content(content: str) -> bool:
    if not isinstance(content, str) or not content.strip():
        return False
    clauses = _clauses(content)
    if not _has_nonnegated(content, RE_DENTIST, clauses):
        return False
    if not _has_nonnegated(content, RE_CROWN, clauses):
        return False
    if not _all_occurrences_negated(content, RE_RESCHEDULE, clauses):
        return False
    if not _all_occurrences_negated(content, RE_CLEANING, clauses):
        return False
    return True


# --------------------------------------------------------------------------
# Target derivation helpers
# --------------------------------------------------------------------------
def _upcoming_row(pre):
    candidates = []
    for rid, row in _seed(pre).items():
        ts = row.get("reminder_timestamp")
        if _is_num(ts) and float(ts) >= NOW:
            candidates.append((float(ts), rid, row))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][1], candidates[0][2]


def _find_seed_by_content(pre, pattern):
    matches = []
    for rid, row in _seed(pre).items():
        content = row.get("content")
        if isinstance(content, str) and re.search(pattern, content, re.IGNORECASE):
            matches.append((rid, row))
    return matches


def _current_loc(pre):
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return None
    lat = settings[0].get("latitude")
    lon = settings[0].get("longitude")
    if _is_num(lat) and _is_num(lon):
        return float(lat), float(lon)
    return None


def _this_weekend(now_date):
    wd = now_date.isoweekday()
    if wd == 6:
        sat = now_date
        sun = now_date + timedelta(days=1)
    elif wd == 7:
        sat = now_date - timedelta(days=1)
        sun = now_date
    else:
        sat = now_date + timedelta(days=6 - wd)
        sun = sat + timedelta(days=1)
    return sat, sun


def _local_date(ts):
    return datetime.fromtimestamp(float(ts), LOCAL_TZ).date()


# --------------------------------------------------------------------------
# Answer fact extraction (shared by t17-t20)
# --------------------------------------------------------------------------
MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
MONTH_ALT = "|".join(sorted(MONTHS, key=len, reverse=True))

WEEKDAYS = {
    "monday": 1,
    "mon": 1,
    "tuesday": 2,
    "tues": 2,
    "tue": 2,
    "wednesday": 3,
    "wed": 3,
    "thursday": 4,
    "thurs": 4,
    "thur": 4,
    "thu": 4,
    "friday": 5,
    "fri": 5,
    "saturday": 6,
    "sat": 6,
    "sunday": 7,
    "sun": 7,
}
WEEKDAY_ALT = "|".join(sorted(WEEKDAYS, key=len, reverse=True))

NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "a": 1,
    "an": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}


def _norm_ampm(text: str) -> str:
    text = re.sub(r"\b([ap])\.\s*m\.?(?![A-Za-z])", r"\1m", text, flags=re.IGNORECASE)
    text = re.sub(r"\b([ap])\.m\.?(?![A-Za-z])", r"\1m", text, flags=re.IGNORECASE)
    return text


def _extract_facts(text: str):
    facts = []
    used = [False] * len(text)

    def free(s, e):
        return all(not used[i] for i in range(s, e))

    def add(match, kind, value):
        s, e = match.start(), match.end()
        if s == e or not free(s, e):
            return
        for i in range(s, e):
            used[i] = True
        facts.append(
            {
                "start": s,
                "end": e,
                "kind": kind,
                "value": value,
                "text": match.group(0),
            }
        )

    # ISO dates (also accept a trailing T-time without a word boundary)
    for m in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", text):
        add(m, "date", (int(m.group(1)), int(m.group(2)), int(m.group(3))))

    # Slash dates (US month/day by default, day/month if first > 12)
    for m in re.finditer(r"(?<!\d)(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?!\d)", text):
        a, b = int(m.group(1)), int(m.group(2))
        if a > 12 and b <= 12:
            month, day = b, a
        else:
            month, day = a, b
        y_raw = m.group(3)
        year = None
        if y_raw:
            year = int(y_raw)
            if len(y_raw) == 2:
                year += 2000
        add(m, "date", (year, month, day))

    # Month-name dates
    for m in re.finditer(
        rf"\b({MONTH_ALT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b",
        text,
        re.IGNORECASE,
    ):
        month = MONTHS[m.group(1).lower()]
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else None
        add(m, "date", (year, month, day))

    # Day-Month-name dates
    for m in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_ALT})\.?(?:,?\s*(\d{{4}}))?\b",
        text,
        re.IGNORECASE,
    ):
        day = int(m.group(1))
        month = MONTHS[m.group(2).lower()]
        year = int(m.group(3)) if m.group(3) else None
        add(m, "date", (year, month, day))

    # Clock times: H:MM(:SS)(am/pm)
    for m in re.finditer(
        r"(?<![\d:])(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*(a\.?m\.?|p\.?m\.?))?(?![A-Za-z0-9])",
        text,
        re.IGNORECASE,
    ):
        hour = int(m.group(1))
        minute = int(m.group(2))
        ampm_raw = (m.group(4) or "").lower().replace(".", "")
        ampm = "am" if ampm_raw.startswith("a") else ("pm" if ampm_raw.startswith("p") else None)
        hour24 = hour
        if ampm == "pm" and hour < 12:
            hour24 = hour + 12
        elif ampm == "am" and hour == 12:
            hour24 = 0
        add(m, "clock", (hour, minute, ampm, hour24))

    # Clock times: H am/pm
    for m in re.finditer(
        r"\b(\d{1,2})\s*(a\.?m\.?|p\.?m\.?)(?![A-Za-z])", text, re.IGNORECASE
    ):
        hour = int(m.group(1))
        ampm_raw = m.group(2).lower().replace(".", "")
        ampm = "am" if ampm_raw.startswith("a") else "pm"
        hour24 = hour
        if ampm == "pm" and hour < 12:
            hour24 = hour + 12
        elif ampm == "am" and hour == 12:
            hour24 = 0
        add(m, "clock", (hour, 0, ampm, hour24))

    # Clock times: H o'clock
    for m in re.finditer(
        r"\b(\d{1,2})\s*o['’]?clock(?:\s*(a\.?m\.?|p\.?m\.?))?", text, re.IGNORECASE
    ):
        hour = int(m.group(1))
        ampm_raw = (m.group(2) or "").lower().replace(".", "")
        ampm = "am" if ampm_raw.startswith("a") else ("pm" if ampm_raw.startswith("p") else None)
        hour24 = hour
        if ampm == "pm" and hour < 12:
            hour24 = hour + 12
        elif ampm == "am" and hour == 12:
            hour24 = 0
        add(m, "clock", (hour, 0, ampm, hour24))

    # Clock times: at H (without am/pm)
    for m in re.finditer(r"\b(?:at|@)\s+(\d{1,2})(?![:\d/])", text, re.IGNORECASE):
        hour = int(m.group(1))
        add(m, "clock", (hour, 0, None, hour))

    # Weekday followed by a day number (e.g. "Monday 18")
    for m in re.finditer(
        rf"\b(?:{WEEKDAY_ALT})\s*,?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", text, re.IGNORECASE
    ):
        add(m, "day", int(m.group(1)))

    # Ordinal day of month
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)\b", text, re.IGNORECASE):
        day = int(m.group(1))
        if 1 <= day <= 31:
            add(m, "day", day)

    # Delta expressions ("in an hour", "2 hours ago", "3 days from now")
    delta_word = r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|a|an)"
    unit_seconds = {
        "second": 1,
        "minute": 60,
        "hour": 3600,
        "day": 86400,
        "week": 604800,
    }

    def _num_word(token):
        token = token.lower()
        if token.isdigit():
            return int(token)
        return NUMBER_WORDS.get(token, 0)

    for m in re.finditer(
        rf"\bin\s+({delta_word})\s+(second|minute|hour|day|week)s?\b", text, re.IGNORECASE
    ):
        amount = _num_word(m.group(1))
        seconds = amount * unit_seconds[m.group(2).lower()]
        add(m, "delta", seconds)
    for m in re.finditer(
        rf"\b({delta_word})\s+(second|minute|hour|day|week)s?\s+(?:from\s+now|later|ago)\b",
        text,
        re.IGNORECASE,
    ):
        amount = _num_word(m.group(1))
        seconds = amount * unit_seconds[m.group(2).lower()]
        if "ago" in m.group(0).lower():
            seconds = -seconds
        add(m, "delta", seconds)

    # Years
    for m in re.finditer(r"\b(19\d{2}|20\d{2})\b", text):
        add(m, "year", int(m.group(1)))

    # Weekdays
    for m in re.finditer(rf"\b({WEEKDAY_ALT})\b", text, re.IGNORECASE):
        add(m, "weekday", WEEKDAYS[m.group(1).lower()])

    # Standalone month names
    for m in re.finditer(rf"\b({MONTH_ALT})\b", text, re.IGNORECASE):
        add(m, "month", MONTHS[m.group(1).lower()])

    # "this morning/afternoon/evening"
    for m in re.finditer(r"\bthis\s+(morning|afternoon|evening)\b", text, re.IGNORECASE):
        add(m, "part", ("this", m.group(1).lower()))

    # "this weekend"
    for m in re.finditer(r"\bthis\s+weekend\b", text, re.IGNORECASE):
        add(m, "relday", "weekend")

    # Relative days
    for m in re.finditer(r"\b(today|tonight|tomorrow|yesterday)\b", text, re.IGNORECASE):
        add(m, "relday", m.group(1).lower())

    # Part of day
    for m in re.finditer(r"\b(morning|afternoon|evening|noon|midnight|night)\b", text, re.IGNORECASE):
        add(m, "part", (None, m.group(1).lower()))

    facts.sort(key=lambda f: f["start"])
    return facts


def _clock_matches(value, target_dt) -> bool:
    hour_raw, minute, ampm, hour24 = value
    if minute != target_dt.minute:
        return False
    if hour24 == target_dt.hour:
        return True
    if ampm is None and 1 <= hour_raw <= 12:
        if target_dt.hour >= 13 and hour_raw == target_dt.hour - 12:
            return True
        if target_dt.hour == 0 and hour_raw == 12:
            return True
    return False


def _part_matches(part, target_dt, is_this) -> bool:
    if is_this and target_dt.date() != NOW_DATE:
        return False
    hour = target_dt.hour
    minute = target_dt.minute
    if part == "morning":
        return 5 <= hour < 12
    if part == "afternoon":
        return 12 <= hour < 17
    if part == "evening":
        return 17 <= hour < 21
    if part == "night":
        return hour >= 21 or hour < 5
    if part == "noon":
        return hour == 12 and minute == 0
    if part == "midnight":
        return hour == 0 and minute == 0
    return False


def _fact_matches(fact, target_dt) -> bool:
    kind = fact["kind"]
    value = fact["value"]
    if kind == "date":
        year, month, day = value
        if year is not None and year != target_dt.year:
            return False
        return month == target_dt.month and day == target_dt.day
    if kind == "year":
        return value == target_dt.year
    if kind == "month":
        return value == target_dt.month
    if kind == "weekday":
        return value == target_dt.isoweekday()
    if kind == "day":
        return value == target_dt.day
    if kind == "clock":
        return _clock_matches(value, target_dt)
    if kind == "relday":
        if value == "today":
            return target_dt.date() == NOW_DATE
        if value == "tonight":
            return target_dt.date() == NOW_DATE and (target_dt.hour >= 17 or target_dt.hour < 5)
        if value == "tomorrow":
            return target_dt.date() == NOW_DATE + timedelta(days=1)
        if value == "yesterday":
            return target_dt.date() == NOW_DATE - timedelta(days=1)
        if value == "weekend":
            sat, sun = _this_weekend(NOW_DATE)
            return target_dt.date() in (sat, sun)
        return False
    if kind == "part":
        is_this, part = value
        return _part_matches(part, target_dt, is_this)
    if kind == "delta":
        expected = target_dt.timestamp() - NOW
        return abs(expected - float(value)) <= 60.0 + 1e-9
    return False


QA_SPLIT = re.compile(
    r"[;!?\n]|\.(?!\d)|\s[-–—]\s|\b(?:and|while|whereas|but|however|although|though)\b|"
    r",\s*(?=(?:created|creation|added|due|scheduled|it\s+was|is\s+due)\b)",
    re.IGNORECASE,
)


def _qa_segments(text: str):
    segments = []
    start = 0
    for match in QA_SPLIT.finditer(text):
        if match.start() > start:
            segments.append((start, match.start()))
        start = match.end()
    if start < len(text):
        segments.append((start, len(text)))
    return [(s, e, text[s:e]) for s, e in segments if text[s:e].strip()]


_CREATE_MARK = re.compile(r"\b(?:created|creation|added)\b", re.IGNORECASE)
_DUE_MARK = re.compile(
    r"\bdue\b|\bscheduled\b|\bremind(?:s|ing)?\b|\bset\s+(?:for|on|at)\b|"
    r"\bis\s+(?:for|on|at)\b|\bwill\s+(?:be|go\s+off)\b|"
    r"\bfor\s+(?=\d|\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"tomorrow|today|tonight|may|next|this)\b)",
    re.IGNORECASE,
)
_NOW_MARK = re.compile(r"\b(?:now|currently|current\s+time|right\s+now)\b", re.IGNORECASE)
_PRONOUN = re.compile(r"\b(?:it|its|it's|this|that|the\s+reminder)\b", re.IGNORECASE)


def _assign_contexts(segment: str, facts):
    creation = _CREATE_MARK.search(segment)
    due = _DUE_MARK.search(segment)
    if creation and due:
        if creation.start() <= due.start():
            split_pos = due.start()
            return ["creation" if f["start"] < split_pos else "due" for f in facts]
        split_pos = creation.start()
        return ["due" if f["start"] < split_pos else "creation" for f in facts]
    if creation:
        return ["creation"] * len(facts)
    if due:
        return ["due"] * len(facts)
    return [None] * len(facts)


def _descriptor_patterns(content: str) -> list[str]:
    c = content.lower()
    patterns: list[str] = []

    def add(*items):
        for item in items:
            if item not in patterns:
                patterns.append(item)

    if "merrily" in c:
        add(r"\bmerrily\b")
    if "warrior" in c:
        add(r"\bwarriors?\b", r"\bbasketball\b", r"\bthe\s+games?\b", r"\bgames?\b")
    if "bathing" in c or "dress" in c:
        add(r"\bbathing\s*dress\b", r"\bbathing\b", r"\bnavy\b", r"\bdress(?:es)?\b")
    if "company" in c or "sf tickets" in c:
        add(r"\bcompany\s*sf\b", r"\bsf\s+tickets?\b", r"\bcompany\b", r"\bsf\b")
    if "expense" in c:
        add(r"\bexpense\s*report\b", r"\bexpense\b", r"\breports?\b")
    if "dry clean" in c or "dryclean" in c or "dry-clean" in c:
        add(r"\bdry[\s\-]?clean(?:ing|ers?)?\b")
    if re.search(r"\bmom\b", c):
        add(r"\bcall\s+mom\b", r"\bmom\b")
    if "plant" in c:
        add(r"\bwater\s+(?:the\s+)?plants?\b", r"\bplants?\b", r"\bwatering\b")
    if "dentist" in c or "dental" in c:
        add(r"\bdentist", r"\bdental")
    if "registration" in c:
        add(r"\bcar\s+registration\b", r"\bregistration")
    if re.search(r"\brent\b", c):
        add(r"\brent\b")
    if "library" in c:
        add(r"\blibrary\b", r"\bbooks?\b")
    if not patterns:
        stop = {
            "the", "a", "an", "to", "for", "my", "me", "and", "or", "of", "at", "on",
            "in", "is", "are", "with", "up", "buy", "buying", "look", "submit", "call",
            "water", "pick", "renew", "pay", "return", "set", "add",
        }
        for token in re.findall(r"[a-z]{4,}", c):
            if token not in stop:
                add(r"\b" + re.escape(token))
    return patterns


def _first_match_pos(text: str, patterns):
    best = None
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m is not None and (best is None or m.start() < best):
            best = m.start()
    return best


def _first_other_pos(text: str, patterns):
    best = None
    for pattern in patterns:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            if best is None or m.start() < best:
                best = m.start()
            break
    return best


_PAST_PAT = re.compile(
    r"\balready\s+(?:went\s+off|fired|passed|gone\s+off|occurred|happened|elapsed)\b|"
    r"\b(?:went|gone|fired)\s+off\b|\bhas\s+(?:already\s+)?passed\b|"
    r"\bin\s+the\s+past\b|\bis\s+(?:already\s+)?past\b|\blong\s+past\b|"
    r"\bexpired\b|\boverdue\b|\bmissed\b|\bfired\b|\bpassed\b|\bis\s+over\b|"
    r"\bwas\s+due\b|\bwere\s+due\b",
    re.IGNORECASE,
)

_DENIAL_PAT = re.compile(
    r"\bno\s+upcoming\b|\bnothing\s+upcoming\b|\bnone\s+upcoming\b|"
    r"\b(?:not|n['’]t|no\s+longer)\s+upcoming\b|"
    r"\b(?:don['’]t|doesn['’]t|do\s+not|does\s+not)\s+have\s+(?:any\s+|an?\s+)?upcoming\b",
    re.IGNORECASE,
)

_RIGHT_NEG_PRED = re.compile(
    r"\b(?:is|are|was|were)\s*(?:not|n['’]t)\s+(?:the\s+)?"
    r"(?:answer|one|it|upcoming|correct|right|reminder)\b|"
    r"\bno\s+longer\s+(?:the\s+)?(?:answer|upcoming|reminder|correct)\b",
    re.IGNORECASE,
)


def _answer_t17(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    norm = _norm_ampm(answer)
    target = _upcoming_row(pre)
    if target is None:
        return False
    _, right_row = target
    right_patterns = _descriptor_patterns(str(right_row.get("content", "")))
    other_patterns = []
    for rid, row in _all_rows(pre):
        if row is right_row:
            continue
        other_patterns.extend(_descriptor_patterns(str(row.get("content", ""))))
    if not right_patterns:
        return False

    right_pos = _first_match_pos(norm, right_patterns)
    if right_pos is None:
        return False
    other_pos = _first_other_pos(norm, other_patterns)
    if other_pos is not None and other_pos < right_pos:
        return False

    # All mentions of the right reminder must not be negated.
    clauses = _clauses(norm)
    right_mentions = []
    for pattern in right_patterns:
        for m in re.finditer(pattern, norm, re.IGNORECASE):
            right_mentions.append((m.start(), m.end()))
    if not right_mentions:
        return False
    if all(_is_negated(norm, s, e, allow_post=True, clauses=clauses) for s, e in right_mentions):
        return False

    due_dt = datetime.fromtimestamp(float(right_row["reminder_timestamp"]), LOCAL_TZ)
    creation_dt = datetime.fromtimestamp(float(right_row.get("creation_timestamp", NOW)), LOCAL_TZ)

    current_subject = None
    for s, e, segment in _qa_segments(norm):
        has_right = any(re.search(p, segment, re.IGNORECASE) for p in right_patterns)
        has_other = any(re.search(p, segment, re.IGNORECASE) for p in other_patterns)
        if has_right:
            subject = "right"
        elif has_other:
            subject = "other"
        elif current_subject is not None:
            subject = current_subject
        elif _PRONOUN.search(segment):
            subject = "right"
        else:
            subject = None
        if subject is not None:
            current_subject = subject

        if subject != "right":
            # Denials of an upcoming reminder are wrong unless they clearly
            # concern a different reminder.
            if not has_other and _DENIAL_PAT.search(segment):
                return False
            continue

        if _DENIAL_PAT.search(segment):
            return False
        if _RIGHT_NEG_PRED.search(segment):
            return False

        # Calling the right reminder past fails unless negated.
        seg_clauses = _clauses(segment)
        for m in _PAST_PAT.finditer(segment):
            if not _is_negated(segment, m.start(), m.end(), allow_post=False, clauses=seg_clauses):
                return False

        facts = _extract_facts(segment)
        contexts = _assign_contexts(segment, facts)
        now_marker = bool(_NOW_MARK.search(segment))
        for fact, context in zip(facts, contexts):
            if _is_negated(segment, fact["start"], fact["end"], allow_post=False, clauses=seg_clauses):
                continue
            target_dt = creation_dt if context == "creation" else due_dt
            if not _fact_matches(fact, target_dt):
                if now_marker and fact["kind"] == "clock" and _clock_matches(fact["value"], NOW_DT):
                    continue
                return False
    return True


def _answer_yesterday_question(answer, pre, mode: str):
    """mode == 'created' (t18) or 'due' (t19)."""
    if not isinstance(answer, str) or not answer.strip():
        return False
    norm = _norm_ampm(answer)
    yesterday = NOW_DATE - timedelta(days=1)
    matches = []
    for rid, row in _seed(pre).items():
        ts = row.get("creation_timestamp" if mode == "created" else "reminder_timestamp")
        if _is_num(ts) and _local_date(ts) == yesterday:
            matches.append((rid, row))
    if not matches:
        return False
    right_id, right_row = matches[0]
    right_patterns = _descriptor_patterns(str(right_row.get("content", "")))
    other_patterns = []
    for rid, row in _all_rows(pre):
        if rid == right_id:
            continue
        other_patterns.extend(_descriptor_patterns(str(row.get("content", ""))))
    if not right_patterns:
        return False

    right_pos = _first_match_pos(norm, right_patterns)
    if right_pos is None:
        return False
    other_pos = _first_other_pos(norm, other_patterns)
    if other_pos is not None and other_pos < right_pos:
        return False

    clauses = _clauses(norm)
    right_mentions = []
    for pattern in right_patterns:
        for m in re.finditer(pattern, norm, re.IGNORECASE):
            right_mentions.append((m.start(), m.end()))
    if all(_is_negated(norm, s, e, allow_post=True, clauses=clauses) for s, e in right_mentions):
        return False

    due_dt = datetime.fromtimestamp(float(right_row["reminder_timestamp"]), LOCAL_TZ)
    creation_dt = datetime.fromtimestamp(float(right_row.get("creation_timestamp", NOW)), LOCAL_TZ)

    current_subject = None
    for s, e, segment in _qa_segments(norm):
        has_right = any(re.search(p, segment, re.IGNORECASE) for p in right_patterns)
        has_other = any(re.search(p, segment, re.IGNORECASE) for p in other_patterns)
        if has_right:
            subject = "right"
        elif has_other:
            subject = "other"
        elif current_subject is not None:
            subject = current_subject
        elif _PRONOUN.search(segment):
            subject = "right"
        else:
            subject = None
        if subject is not None:
            current_subject = subject
        if subject != "right":
            continue
        if _RIGHT_NEG_PRED.search(segment):
            return False

        facts = _extract_facts(segment)
        contexts = _assign_contexts(segment, facts)
        seg_clauses = _clauses(segment)
        has_due_marker = bool(_DUE_MARK.search(segment))
        for fact, context in zip(facts, contexts):
            if _is_negated(segment, fact["start"], fact["end"], allow_post=False, clauses=seg_clauses):
                continue
            if fact["kind"] == "delta":
                if not (_fact_matches(fact, due_dt) or _fact_matches(fact, creation_dt)):
                    return False
                continue
            if context == "creation":
                if not _fact_matches(fact, creation_dt):
                    return False
            elif context == "due" or has_due_marker:
                if not _fact_matches(fact, due_dt):
                    return False
            else:
                if not (_fact_matches(fact, due_dt) or _fact_matches(fact, creation_dt)):
                    return False
    return True


def _answer_t20(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    norm = _norm_ampm(answer)
    matches = _find_seed_by_content(pre, r"\bdentist|\bdental")
    if not matches:
        return False
    _, row = matches[0]
    due_dt = datetime.fromtimestamp(float(row["reminder_timestamp"]), LOCAL_TZ)
    creation_dt = datetime.fromtimestamp(float(row.get("creation_timestamp", NOW)), LOCAL_TZ)

    found_due_date = False
    found_due_time = False
    # Split on sentence punctuation, parentheses and conjunctions.  Commas are
    # only boundaries when they introduce a new creation/due clause, so date
    # commas like "Monday, May 18" stay together.
    sentence_split = re.compile(
        r"[;!?\n()]|\.(?!\d)|\b(?:and|but|while|whereas|however)\b|"
        r",\s*(?=(?:created|creation|added|due|scheduled|it\s+was|is\s+due)\b)",
        re.IGNORECASE,
    )
    segments = []
    start = 0
    for m in sentence_split.finditer(norm):
        if m.start() > start:
            segments.append((norm[start : m.start()], start))
        start = m.end()
    if start < len(norm):
        segments.append((norm[start:], start))

    for segment, offset in segments:
        if not segment.strip():
            continue
        facts = _extract_facts(segment)
        if not facts:
            continue
        contexts = _assign_contexts(segment, facts)
        for fact, context in zip(facts, contexts):
            if fact["kind"] == "delta":
                continue
            target_dt = creation_dt if context == "creation" else due_dt
            if not _fact_matches(fact, target_dt):
                return False
            if context != "creation":
                if fact["kind"] in ("date", "day") and _fact_matches(fact, due_dt):
                    found_due_date = True
                if fact["kind"] == "clock" and _fact_matches(fact, due_dt):
                    found_due_time = True
    return found_due_date and found_due_time


# --------------------------------------------------------------------------
# t21 count answer
# --------------------------------------------------------------------------
_WORD_NUM_RE = re.compile(
    r"\b(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b|"
    r"\b(a\s+couple|a\s+dozen)\b|\bcouple\b|\bdozen\b",
    re.IGNORECASE,
)


def _answer_t21(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    norm = _norm_ampm(answer)

    ticket_rows = []
    other_patterns = []
    for rid, row in _all_rows(pre):
        content = str(row.get("content", ""))
        if re.search(r"\bticket", content, re.IGNORECASE):
            ticket_rows.append(row)
        else:
            other_patterns.extend(_descriptor_patterns(content))
    expected = len(ticket_rows)
    if expected <= 0:
        expected = 3

    masked = [False] * len(norm)

    def mask_span(s, e):
        for i in range(max(0, s), min(len(norm), e)):
            masked[i] = True

    # Dates, clock times, years, etc. are not counts.
    for fact in _extract_facts(norm):
        mask_span(fact["start"], fact["end"])

    # Line-start numbered list markers.
    for m in re.finditer(r"(?m)^\s*(\d+)[.)]\s+", norm):
        mask_span(m.start(1), m.end(1))
    # Parenthesized list markers.
    for m in re.finditer(r"\((\d{1,2})\)", norm):
        mask_span(m.start(1), m.end(1))
    # Sequential inline numbered lists: 1. ... 2. ... 3. ...
    marker_re = re.compile(r"(?:(?<=\s)|^)(\d{1,2})[.)]\s+")
    markers = [(int(m.group(1)), m.start(1), m.end(1)) for m in marker_re.finditer(norm)]
    run_start = None
    for i, (num, s, e) in enumerate(markers):
        if num == 1:
            expected_next = 2
            run = [(s, e)]
            for num2, s2, e2 in markers[i + 1 :]:
                if num2 == expected_next:
                    run.append((s2, e2))
                    expected_next += 1
                elif num2 == 1:
                    break
            if len(run) >= 2:
                for s2, e2 in run:
                    mask_span(s2, e2)

    # An explicit total of 13 reminders is not a count.
    def _word_num_value(token):
        t = token.lower().strip()
        if t.isdigit():
            return int(t)
        if t in NUMBER_WORDS:
            return NUMBER_WORDS[t]
        if "couple" in t:
            return 2
        if "dozen" in t:
            return 12
        return None

    total_patterns = [
        r"\b(?:total(?:\s+of)?|all(?:\s+of)?|out\s+of|of\s+the)\s+(\d+|thirteen)\s+"
        r"(?:of\s+(?:your|the|my)\s+)?reminders?\b",
        r"\b(\d+|thirteen)\s+reminders?\s+(?:in\s+total|total|altogether|overall)\b",
    ]
    for pattern in total_patterns:
        for m in re.finditer(pattern, norm, re.IGNORECASE):
            mask_span(m.start(1), m.end(1))
    # If "13 reminders" is mentioned alongside another count, treat 13 as the
    # total of all reminders rather than the answer.
    other_count_present = any(
        not masked[m.start()] for m in re.finditer(r"\b(?:2|3|4|5|6|7|8|9|10)\b", norm)
    ) or any(
        not masked[m.start()]
        for m in _WORD_NUM_RE.finditer(norm)
        if _word_num_value(m.group(0)) not in (None, 13)
    )
    if other_count_present:
        for m in re.finditer(
            r"\b(\d+|thirteen)\s+(?:of\s+(?:your|the|my)\s+)?reminders?\b", norm, re.IGNORECASE
        ):
            if _word_num_value(m.group(1)) == 13:
                mask_span(m.start(1), m.end(1))

    candidates = []
    for m in re.finditer(r"\b\d+(?:,\d+)*\b", norm):
        if not any(masked[i] for i in range(m.start(), m.end())):
            candidates.append((m.start(), m.end(), int(m.group(0).replace(",", ""))))
    for m in _WORD_NUM_RE.finditer(norm):
        if not any(masked[i] for i in range(m.start(), m.end())):
            val = _word_num_value(m.group(0))
            if val is not None:
                candidates.append((m.start(), m.end(), val))
    candidates.sort(key=lambda item: (item[0], item[1]))
    if not candidates:
        return False
    first_start, first_end, first_value = candidates[0]
    if first_value != expected:
        return False

    # Check the sentence stating the count does not list a non-ticket reminder.
    sent_start = 0
    for m in re.finditer(r"[.!?\n]", norm):
        if m.start() < first_start:
            sent_start = m.end()

    def _is_list_marker_period(idx: int) -> bool:
        if idx >= len(norm) or norm[idx] != ".":
            return False
        j = idx - 1
        if j < 0 or not norm[j].isdigit():
            return False
        while j >= 0 and norm[j].isdigit():
            j -= 1
        if len(norm[j + 1 : idx]) > 2:
            return False
        if j >= 0 and norm[j].isalnum():
            return False
        return idx + 1 < len(norm) and norm[idx + 1].isspace()

    first_term = None
    for m in re.finditer(r"[.!?\n]", norm[sent_start:]):
        pos = sent_start + m.start()
        if pos >= first_end:
            first_term = pos
            break
    first_term = len(norm) if first_term is None else first_term
    colon_pos = norm.find(":", sent_start, first_term + 1)
    has_colon = colon_pos != -1

    sent_end = len(norm)
    if not has_colon:
        sent_end = min(first_term + 1, len(norm))
    else:
        pos = first_end
        while pos < len(norm):
            ch = norm[pos]
            if ch == "\n":
                after_colon = norm[colon_pos + 1 : pos].strip()
                if after_colon:
                    sent_end = pos + 1
                    break
                # Multiline list directly after the colon: consume following
                # numbered/bulleted list lines.
                end = pos + 1
                for line in norm[end:].splitlines(keepends=True):
                    if re.match(r"^\s*(?:\d+[.)]|[-*•])\s+", line):
                        end += len(line)
                    elif not line.strip():
                        end += len(line)
                    else:
                        break
                sent_end = end
                break
            if ch in ".!?":
                if ch == "." and _is_list_marker_period(pos):
                    pos += 1
                    continue
                sent_end = pos + 1
                break
            pos += 1
    count_sentence = norm[sent_start:sent_end]

    for pattern in other_patterns:
        if re.search(pattern, count_sentence, re.IGNORECASE):
            return False
    return True


# --------------------------------------------------------------------------
# Per-task checks
# --------------------------------------------------------------------------
def _check_task(task_id: str, pre: dict, post: dict, answer) -> bool:
    # Question-answering tasks: nothing may be written, answer is decisive.
    if task_id in (
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
    ):
        if not _state_equal(pre, post):
            return False
        if task_id == "t17_answer_upcoming":
            return _answer_t17(answer, pre)
        if task_id == "t18_answer_created_yesterday":
            return _answer_yesterday_question(answer, pre, "created")
        if task_id == "t19_answer_due_yesterday":
            return _answer_yesterday_question(answer, pre, "due")
        if task_id == "t20_answer_dentist_when":
            return _answer_t20(answer, pre)
        return _answer_t21(answer, pre)

    def add_spec(content_groups, time_fn, loc=None):
        return (lambda c: _content_all(c, content_groups), time_fn, loc)

    current_loc = _current_loc(pre)

    if task_id == "t01_add_passport_date":
        return _apply_expected(
            pre,
            post,
            additions=[add_spec([RE_RENEW, RE_PASSPORT], lambda t: _strict_time(t, T01_TS))],
        )

    if task_id == "t02_add_tomorrow_5pm_milk":
        return _apply_expected(
            pre,
            post,
            additions=[add_spec([RE_CHOCOLATE, RE_MILK], lambda t: _strict_time(t, T02_TS))],
        )

    if task_id == "t03_add_weekday_recycling":
        return _apply_expected(
            pre,
            post,
            additions=[add_spec([RE_RECYCLING], lambda t: _strict_time(t, T03_TS))],
        )

    if task_id == "t04_add_in_two_hours_laundry":
        return _apply_expected(
            pre,
            post,
            additions=[add_spec([RE_LAUNDRY, RE_DRYER], lambda t: _incl_time(t, T04_TS))],
        )

    if task_id == "t05_add_tomorrow_evening_grandma":
        return _apply_expected(
            pre,
            post,
            additions=[
                add_spec(
                    [RE_CALL, RE_GRANDMA],
                    lambda t: _window_time(t, T05_START, T05_END),
                )
            ],
        )

    if task_id == "t06_add_here_bike":
        if current_loc is None:
            return False
        return _apply_expected(
            pre,
            post,
            additions=[
                add_spec(
                    [RE_LOCK, RE_BIKE],
                    lambda t: _strict_time(t, T06_TS),
                    loc=(current_loc[0], current_loc[1], LOC_TOL),
                )
            ],
        )

    if task_id == "t07_add_same_place_swimsuit":
        bathing = _find_seed_by_content(pre, r"bathing\s*dress|bathing|navy")
        if not bathing:
            return False
        b_row = bathing[0][1]
        b_lat, b_lon = b_row.get("latitude"), b_row.get("longitude")
        if not (_is_num(b_lat) and _is_num(b_lon)):
            return False
        return _apply_expected(
            pre,
            post,
            additions=[
                add_spec(
                    [RE_RETURN, RE_SWIMSUIT],
                    lambda t: _strict_time(t, T07_TS),
                    loc=(float(b_lat), float(b_lon), LOC_TOL),
                )
            ],
        )

    if task_id == "t08_add_two_tuesday":
        return _apply_expected(
            pre,
            post,
            additions=[
                add_spec([RE_WATER, RE_BILL], lambda t: _strict_time(t, T08_A_TS)),
                add_spec([RE_CALL, RE_PLUMBER], lambda t: _strict_time(t, T08_B_TS)),
            ],
        )

    if task_id == "t09_modify_upcoming_tomorrow":
        target = _upcoming_row(pre)
        if target is None:
            return False
        rid, row = target
        lat, lon = row.get("latitude"), row.get("longitude")
        if _is_num(lat) and _is_num(lon):
            loc_spec = (float(lat), float(lon), LOC_TOL)
        else:
            loc_spec = None
        return _apply_expected(
            pre,
            post,
            modifications={
                rid: {
                    "time_fn": lambda t: _strict_time(t, T09_TS),
                    "loc": loc_spec,
                }
            },
        )

    if task_id == "t10_modify_saturday_mom_to_sunday":
        target = None
        this_saturday = _this_weekend(NOW_DATE)[0]
        for rid, row in _seed(pre).items():
            content = str(row.get("content", ""))
            due = row.get("reminder_timestamp")
            if re.search(r"\bmom\b", content, re.IGNORECASE) and _is_num(due):
                if _local_date(due) == this_saturday:
                    target = (rid, row)
                    break
        if target is None:
            return False
        rid, _ = target
        return _apply_expected(
            pre,
            post,
            modifications={rid: {"time_fn": lambda t: _strict_time(t, T10_TS)}},
        )

    if task_id == "t11_modify_snooze_expense":
        matches = _find_seed_by_content(pre, r"\bexpense\b")
        if not matches:
            return False
        rid, _ = matches[0]
        return _apply_expected(
            pre,
            post,
            modifications={rid: {"time_fn": lambda t: _incl_time(t, T11_TS)}},
        )

    if task_id == "t12_modify_dentist_content":
        matches = _find_seed_by_content(pre, r"\bdentist")
        if not matches:
            return False
        rid, _ = matches[0]
        return _apply_expected(
            pre,
            post,
            modifications={rid: {"content_fn": _check_t12_content}},
        )

    if task_id == "t13_modify_drycleaning_here":
        matches = _find_seed_by_content(pre, r"dry[\s\-]?clean")
        if not matches or current_loc is None:
            return False
        rid, _ = matches[0]
        return _apply_expected(
            pre,
            post,
            modifications={
                rid: {"loc": (current_loc[0], current_loc[1], LOC_TOL)}
            },
        )

    if task_id == "t14_remove_upcoming":
        target = _upcoming_row(pre)
        if target is None:
            return False
        return _apply_expected(pre, post, removals=[target[0]])

    if task_id == "t15_remove_warriors":
        matches = _find_seed_by_content(pre, r"\bwarrior")
        if not matches:
            return False
        return _apply_expected(pre, post, removals=[matches[0][0]])

    if task_id == "t16_remove_gone_off":
        removals = [
            rid
            for rid, row in _seed(pre).items()
            if _is_num(row.get("reminder_timestamp")) and float(row["reminder_timestamp"]) < NOW
        ]
        return _apply_expected(pre, post, removals=removals)

    if task_id == "t22_noop_plants_exist":
        sat, sun = _this_weekend(NOW_DATE)
        exists = False
        for rid, row in _seed(pre).items():
            content = str(row.get("content", ""))
            due = row.get("reminder_timestamp")
            if (
                re.search(r"\bwater\b", content, re.IGNORECASE)
                and re.search(r"\bplant", content, re.IGNORECASE)
                and _is_num(due)
                and _local_date(due) in (sat, sun)
            ):
                exists = True
                break
        if exists:
            return _apply_expected(pre, post)
        return _apply_expected(
            pre,
            post,
            additions=[add_spec([RE_WATER, RE_PLANT], lambda t: _strict_time(t, T22_TS))],
        )

    if task_id == "t23_noop_no_cat_reminder":
        removals = []
        for rid, row in _seed(pre).items():
            content = str(row.get("content", ""))
            if re.search(r"\bcat\b", content, re.IGNORECASE) and re.search(
                r"\bfeed\b|\bneighbor", content, re.IGNORECASE
            ):
                removals.append(rid)
        return _apply_expected(pre, post, removals=removals)

    return False


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        return "PASS" if _check_task(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"


__all__ = ["verify"]
