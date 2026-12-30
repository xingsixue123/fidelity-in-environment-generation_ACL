from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    try:
        _LOCAL_TZ = ZoneInfo("America/Los_Angeles")
    except Exception:
        _LOCAL_TZ = timezone(timedelta(hours=-7))
except Exception:
    _LOCAL_TZ = timezone(timedelta(hours=-7))

NOW = 1778862600.0
_ASCII_CI = re.IGNORECASE | re.ASCII

T01 = "t01_add_passport_date"
T02 = "t02_add_tomorrow_5pm_milk"
T03 = "t03_add_weekday_recycling"
T04 = "t04_add_in_two_hours_laundry"
T05 = "t05_add_tomorrow_evening_grandma"
T06 = "t06_add_here_bike"
T07 = "t07_add_same_place_swimsuit"
T08 = "t08_add_two_tuesday"
T09 = "t09_modify_upcoming_tomorrow"
T10 = "t10_modify_saturday_mom_to_sunday"
T11 = "t11_modify_snooze_expense"
T12 = "t12_modify_dentist_content"
T13 = "t13_modify_drycleaning_here"
T14 = "t14_remove_upcoming"
T15 = "t15_remove_warriors"
T16 = "t16_remove_gone_off"
T17 = "t17_answer_upcoming"
T18 = "t18_answer_created_yesterday"
T19 = "t19_answer_due_yesterday"
T20 = "t20_answer_dentist_when"
T21 = "t21_answer_count_tickets"
T22 = "t22_noop_plants_exist"
T23 = "t23_noop_no_cat_reminder"

ALL_TASKS = {
    T01, T02, T03, T04, T05, T06, T07, T08, T09, T10, T11, T12, T13,
    T14, T15, T16, T17, T18, T19, T20, T21, T22, T23,
}

_REMINDER_FIELDS = {
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _is_num(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_nan(value) -> bool:
    return isinstance(value, float) and math.isnan(value)


def _val_equal(a, b) -> bool:
    if _is_num(a) and _is_num(b):
        if _is_nan(a) or _is_nan(b):
            return _is_nan(a) and _is_nan(b)
        return float(a) == float(b)
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, str) or isinstance(b, str):
        return isinstance(a, str) and isinstance(b, str) and a == b
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_val_equal(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return False
        return all(_val_equal(x, y) for x, y in zip(a, b))
    return a == b


def _multiset_equal(a, b) -> bool:
    if not isinstance(a, list) or not isinstance(b, list):
        return False
    if len(a) != len(b):
        return False
    remaining = list(b)
    for item in a:
        found = False
        for idx, other in enumerate(remaining):
            if _val_equal(item, other):
                remaining.pop(idx)
                found = True
                break
        if not found:
            return False
    return True


def _now_local() -> datetime:
    return datetime.fromtimestamp(NOW, tz=_LOCAL_TZ)


def _local_dt(ts) -> datetime:
    return datetime.fromtimestamp(float(ts), tz=_LOCAL_TZ)


def _ts_from_local(y, m, d, hh, mm, ss=0) -> float:
    return float(datetime(y, m, d, hh, mm, ss, tzinfo=_LOCAL_TZ).timestamp())


def _ts_from_datetime(dt: datetime) -> float:
    return float(dt.timestamp())


# ---------------------------------------------------------------------------
# State structure validation
# ---------------------------------------------------------------------------

def _check_common_state(pre, post) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for key in ("CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"):
        if key not in pre or key not in post:
            return False
    for key in pre:
        if key == "REMINDER":
            continue
        if key in ("CONTACT", "MESSAGING", "SETTING"):
            if not _multiset_equal(pre.get(key), post.get(key)):
                return False
        elif key == "SANDBOX":
            if not _val_equal(pre.get(key), post.get(key)):
                return False
        else:
            if not _val_equal(pre.get(key), post.get(key)):
                return False
    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return False
    if set(pre_rem.keys()) != set(post_rem.keys()):
        return False
    if not _val_equal(pre_rem.get("columns"), post_rem.get("columns")):
        return False
    pre_anom = pre_rem.get("id_anomalies")
    post_anom = post_rem.get("id_anomalies")
    if not isinstance(pre_anom, list) or not isinstance(post_anom, list):
        return False
    if post_anom:
        return False
    if not _val_equal(pre_anom, post_anom):
        return False
    if not isinstance(pre_rem.get("seed"), dict) or not isinstance(post_rem.get("seed"), dict):
        return False
    if not isinstance(pre_rem.get("new"), list) or not isinstance(post_rem.get("new"), list):
        return False
    # Validate structure/types of post reminder rows.
    for rid, rec in post_rem["seed"].items():
        if not isinstance(rid, str) or not isinstance(rec, dict):
            return False
        if set(rec.keys()) != _REMINDER_FIELDS:
            return False
        if not _valid_reminder_record(rec):
            return False
    for rec in post_rem["new"]:
        if not isinstance(rec, dict):
            return False
        if set(rec.keys()) != _REMINDER_FIELDS:
            return False
        if not _valid_reminder_record(rec):
            return False
    return True


def _valid_reminder_record(rec: dict) -> bool:
    if not isinstance(rec.get("content"), str):
        return False
    if not _is_num(rec.get("creation_timestamp")):
        return False
    if not _is_num(rec.get("reminder_timestamp")):
        return False
    lat = rec.get("latitude")
    lon = rec.get("longitude")
    if lat is not None and not _is_num(lat):
        return False
    if lon is not None and not _is_num(lon):
        return False
    return True


def _state_equal(pre, post) -> bool:
    if not _check_common_state(pre, post):
        return False
    pre_rem = pre["REMINDER"]
    post_rem = post["REMINDER"]
    if not _val_equal(pre_rem.get("columns"), post_rem.get("columns")):
        return False
    if not _val_equal(pre_rem.get("id_anomalies"), post_rem.get("id_anomalies")):
        return False
    if not _val_equal(pre_rem.get("seed"), post_rem.get("seed")):
        return False
    if not _val_equal(pre_rem.get("new"), post_rem.get("new")):
        return False
    return True


# ---------------------------------------------------------------------------
# Content and answer text helpers
# ---------------------------------------------------------------------------

def _word_pat(pattern: str) -> str:
    return r"(?<![A-Za-z0-9_])(?:" + pattern + r")"


_CALL_PAT = _word_pat(r"call|facetime|phone|telephone|ring")
_GRANDMA_PAT = _word_pat(
    r"grandmother|grand[\s-]?ma|granny|nana|gran(?![A-Za-z])"
)
_RETURN_PAT = _word_pat(
    r"return|(?:take|bring)(?:\s+[A-Za-z0-9_']+){0,3}\s+back(?![A-Za-z])"
)
_SWIMSUIT_PAT = _word_pat(r"swim\s*suit|swimwear|bathing")
_LAUNDRY_PAT = _word_pat(r"laundry|wash")
_DRYER_PAT = _word_pat(r"dryer|drier")
_BIKE_PAT = _word_pat(r"bike|bicycle")

_REQUIRED_CONTENT = {
    T01: [_word_pat("renew"), _word_pat("passport")],
    T02: [_word_pat("choc"), _word_pat("milk")],
    T03: [_word_pat("recycling")],
    T04: [_LAUNDRY_PAT, _DRYER_PAT],
    T05: [_CALL_PAT, _GRANDMA_PAT],
    T06: [_word_pat("lock"), _BIKE_PAT],
    T07: [_RETURN_PAT, _SWIMSUIT_PAT],
}

_T08_WATER_BILL = [_word_pat("water"), _word_pat("bill")]
_T08_PLUMBER = [_CALL_PAT, _word_pat("plumber")]

_T12_REQUIRED = [_word_pat("dentist|dental"), _word_pat("crown")]
_T12_FORBIDDEN = [_word_pat("reschedule"), _word_pat("cleaning")]

_CLAUSE_SEP_RE = re.compile(
    r"[,;:.!?()\[\]\n]|\s+[-–—]\s+|\b(?:but|however|while|whereas)\b",
    _ASCII_CI,
)

_NEG_POSITIVE_IDIOMS = [
    re.compile(
        r"\b(?:do\s+not|don['’]t|never)\s+(?:\w+\s+){0,3}(?:forget|miss)\b",
        _ASCII_CI,
    ),
    re.compile(r"\bnot\s+only\b", _ASCII_CI),
    re.compile(
        r"\bno\s+(?:later|earlier|more|less|fewer|sooner)\s+than\b",
        _ASCII_CI,
    ),
    re.compile(r"\bno\s+doubt\b", _ASCII_CI),
    re.compile(r"\bwithout\s+fail\b", _ASCII_CI),
    re.compile(r"\bnot\s+to\s+mention\b", _ASCII_CI),
]

_NEG_CUE_RE = re.compile(
    r"\b(?:not|never|without|no|none|nothing|neither|nor)\b"
    r"|\b(?:instead\s+of|rather\s+than|in\s+place\s+of|as\s+opposed\s+to)\b"
    r"|\b(?:exclud(?:ing|ed)|except(?:ing)?|other\s+than|apart\s+from)\b"
    r"|\b(?:avoid|skip|stop|cancel|delete|remove|omit)\w*\b"
    r"|\b[A-Za-z]+n['’]t\b"
    r"|\b(?:dont|doesnt|didnt|isnt|arent|wasnt|werent|wont|wouldnt|"
    r"cant|couldnt|shouldnt|neednt)\b",
    _ASCII_CI,
)


def _clause_bounds(text: str, pos: int):
    start = 0
    end = len(text)
    for m in _CLAUSE_SEP_RE.finditer(text):
        if m.end() <= pos:
            start = m.end()
        elif m.start() >= pos:
            end = m.start()
            break
    return start, end


def _prefix_negated(prefix: str) -> bool:
    cleaned = prefix
    for pat in _NEG_POSITIVE_IDIOMS:
        cleaned = pat.sub(" ", cleaned)
    return _NEG_CUE_RE.search(cleaned) is not None


def _occurrence_negated(text: str, start: int, end: int) -> bool:
    cstart, cend = _clause_bounds(text, start)
    prefix = text[cstart:start]
    if _prefix_negated(prefix):
        return True
    suffix = text[end:cend]
    if re.search(
        r"\b(?:isn['’]t|aren['’]t|wasn['’]t|weren['’]t)\s+"
        r"(?:needed|necessary|required|wanted|unnecessary)\b"
        r"|\b(?:is\s+|are\s+|was\s+|were\s+)?(?:not|never)\s+"
        r"(?:needed|necessary|required|wanted|unnecessary)\b"
        r"|\b(?:is|are|was|were)\s+unnecessary\b"
        r"|\bno\s+(?:need|longer\s+needed)\b"
        r"|\bno\s+longer\s+(?:needed|necessary|required)\b",
        suffix,
        _ASCII_CI,
    ):
        return True
    if re.search(
        r"^\s*(?:[A-Za-z]+\s+){0,3}(?:doesn['’]?t|does\s+not|doesnt)\s+count\b"
        r"|^\s*(?:[A-Za-z]+\s+){0,3}(?:isn['’]t|is\s+not|aren['’]t|are\s+not)\s+"
        r"(?:a\s+)?(?:ticket|included|relevant|about\s+tickets?|"
        r"one\s+of\s+(?:them|the\s+three))\b"
        r"|^\s*(?:not\s+included|excluded)\b",
        suffix,
        _ASCII_CI,
    ):
        return True
    return False


def _group_present(text: str, pattern: str) -> bool:
    for m in re.finditer(pattern, text, _ASCII_CI):
        if not _occurrence_negated(text, m.start(), m.end()):
            return True
    return False


def _groups_present(text: str, patterns) -> bool:
    if not isinstance(text, str):
        return False
    return all(_group_present(text, pat) for pat in patterns)


def _forbidden_only_negated(text: str, patterns) -> bool:
    for pat in patterns:
        for m in re.finditer(pat, text, _ASCII_CI):
            if not _occurrence_negated(text, m.start(), m.end()):
                return False
    return True


# ---------------------------------------------------------------------------
# Seed / reminder lookup helpers
# ---------------------------------------------------------------------------

def _pre_seed(pre: dict) -> dict:
    return pre["REMINDER"]["seed"]


def _find_seed_rows(pre: dict, predicate):
    rows = []
    for rid, rec in _pre_seed(pre).items():
        if predicate(rec):
            rows.append((rid, rec))
    return rows


def _content_word_present(content: str, word_pattern: str) -> bool:
    return bool(re.search(word_pattern, content, _ASCII_CI))


def _reminder_patterns(content: str):
    c = content.lower().strip()
    pats = []
    if "warriors" in c:
        pats += [
            _word_pat("warriors"),
            _word_pat("basketball"),
            _word_pat(r"games?(?![A-Za-z])"),
        ]
    if "company" in c and "sf" in c:
        pats += [
            _word_pat(r"company\s+sf"),
            _word_pat("company"),
            _word_pat(r"sf(?![A-Za-z])"),
            _word_pat(r"look\s+for\s+company"),
        ]
    if "merrily" in c:
        pats += [
            _word_pat("merrily"),
            _word_pat(r"next\s+week"),
            _word_pat(
                r"(?:shows?(?![A-Za-z])|musical|plays?(?![A-Za-z])|"
                r"theater|theatre)"
            ),
        ]
    if "car registration" in c or "registration" in c:
        pats += [
            _word_pat(r"car\s+registration"),
            _word_pat("registration"),
            _word_pat(r"renew\s+(?:my\s+|the\s+)?car"),
        ]
    if "rent" in c and "pay" in c:
        pats += [_word_pat(r"pay\s+rent"), _word_pat("rent")]
    if "bathing" in c or "navy" in c:
        pats += [
            _word_pat(r"bathing\s+dress"),
            _word_pat("bathing"),
            _word_pat("navy"),
            _word_pat("dress"),
            _word_pat(r"swim\s*suit|swimwear"),
        ]
    if "dry cleaning" in c:
        pats += [
            _word_pat(r"dry\s*clean(?:ing)?"),
            _word_pat(r"dryclean(?:ing)?"),
        ]
    if "library" in c or "books" in c:
        pats += [
            _word_pat(r"library\s+books?"),
            _word_pat("library"),
            _word_pat(r"books?(?![A-Za-z])"),
        ]
    if "dentist" in c or "dental" in c:
        pats += [
            _word_pat("dentist"),
            _word_pat("dental"),
            _word_pat("crown"),
            _word_pat("cleaning"),
        ]
    if "water" in c and "plants" in c:
        pats += [
            _word_pat(r"water(?:ing)?\s+(?:the\s+)?plants?"),
            _word_pat("plants?"),
            _word_pat(r"water(?:ing)?\s+plants?"),
        ]
    if "expense" in c or "report" in c:
        pats += [
            _word_pat(r"expense\s+report"),
            _word_pat("expense"),
            _word_pat(r"reports?(?![A-Za-z])"),
        ]
    if "call mom" in c:
        pats += [
            _word_pat(r"call\s+(?:mom|mother)(?![A-Za-z])"),
            _word_pat(r"(?:mom|mother)(?![A-Za-z])"),
        ]
    if "tickets" in c and not pats:
        pats += [_word_pat("tickets?")]
    if not pats:
        words = [w for w in re.findall(r"[a-z0-9]+", c) if len(w) >= 4]
        if words:
            pats.append(_word_pat("|".join(re.escape(w) for w in words)))
        else:
            pats.append(_word_pat(re.escape(c)))
    return pats


def _first_mention(text: str, patterns):
    best = None
    for pat in patterns:
        m = re.search(pat, text, _ASCII_CI)
        if m is not None and (best is None or m.start() < best):
            best = m.start()
    return best


def _all_other_mention_positions(text: str, pre: dict, correct_id: str):
    positions = []
    for rid, rec in _pre_seed(pre).items():
        if rid == correct_id:
            continue
        pos = _first_mention(text, _reminder_patterns(rec.get("content", "")))
        if pos is not None:
            positions.append((pos, rid))
    return sorted(positions)


# ---------------------------------------------------------------------------
# Temporal claim extraction (for answer checks)
# ---------------------------------------------------------------------------

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7,
    "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
_MONTH_ALT = (
    r"(?:january|february|march|april|may|june|july|august|september|"
    r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|"
    r"oct|nov|dec)"
)
_WEEKDAYS = {
    "monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4,
    "friday": 5, "saturday": 6, "sunday": 7,
    "mon": 1, "tue": 2, "tues": 2, "wed": 3, "thu": 4, "thur": 4,
    "thurs": 4, "fri": 5, "sat": 6, "sun": 7,
}
_WEEKDAY_ALT = (
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)"
)
_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
}

_ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", _ASCII_CI)
_DASH_MDY_RE = re.compile(
    r"(?<!\d)(\d{1,2})-(\d{1,2})-(\d{4})(?!\d)", _ASCII_CI
)
_SLASH_DATE_RE = re.compile(
    r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", _ASCII_CI
)
_MONTH_DAY_RE = re.compile(
    r"\b(" + _MONTH_ALT + r")\s+(\d{1,2})(?:st|nd|rd|th)?"
    r"(?:\s*,?\s*(\d{4}))?\b",
    _ASCII_CI,
)
_DAY_MONTH_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_ALT + r")"
    r"(?:\s*,?\s*(\d{4}))?\b",
    _ASCII_CI,
)
_ORDINAL_DAY_RE = re.compile(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", _ASCII_CI)
_WEEKDAY_RE = re.compile(r"\b(" + _WEEKDAY_ALT + r")\b", _ASCII_CI)
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2}|21\d{2})\b", _ASCII_CI)

_TIME_RE = re.compile(
    r"(?<!\d)(?P<h1>\d{1,2}):(?P<m1>\d{2})(?::(?P<s1>\d{2}))?"
    r"(?:\s*(?P<ap1>a\.?m\.?|p\.?m\.?))?(?![A-Za-z])"
    r"|(?<!\d)(?P<h2>\d{1,2})\s*(?P<ap2>a\.?m\.?|p\.?m\.?)(?![A-Za-z])"
    r"|(?<!\d)(?P<h3>\d{1,2})\s*o['’]?clock(?:\s*(?P<ap3>a\.?m\.?|p\.?m\.?))?(?![A-Za-z])"
    r"|(?<!\d)(?P<h4>\d{1,2})\s+in\s+the\s+"
    r"(?P<part4>morning|afternoon|evening|a\.?m\.?|p\.?m\.?)(?![A-Za-z])"
    r"|\b(?P<noon>noon)\b"
    r"|\b(?P<midnight>midnight)\b",
    _ASCII_CI,
)


_CREATION_MARKER_RE = re.compile(
    r"\b(?:created|creation)\b"
    r"|\b(?:added|entered|logged)\b(?=\s*(?:on|at|in|by|last|yesterday|today|"
    r"this|back|\d|" + _MONTH_ALT + r")\b)"
    r"|\b(?:was|is|been)\s+(?:added|entered|logged)\b",
    _ASCII_CI,
)


def _overlaps(span, spans) -> bool:
    s, e = span
    for a, b in spans:
        if s < b and a < e:
            return True
    return False


def _norm_ampm(hour: int, ap):
    if ap:
        ap = ap.lower().replace(".", "")
        if hour < 1 or hour > 12:
            return None
        if ap == "am":
            return 0 if hour == 12 else hour
        if ap == "pm":
            return 12 if hour == 12 else hour + 12
    if 0 <= hour <= 23:
        return hour
    return None


def _extract_temporal_claims(text: str):
    claims = []
    occupied = []

    def add_claim(claim, span):
        if _overlaps(span, occupied):
            return
        claims.append(claim)
        occupied.append(span)

    # ISO dates
    for m in _ISO_DATE_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        claims.append({
            "kind": "date",
            "year": int(m.group(1)),
            "month": int(m.group(2)),
            "day": int(m.group(3)),
            "span": span,
        })
        occupied.append(span)
    # M-D-YYYY dates
    for m in _DASH_MDY_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        claims.append({
            "kind": "date",
            "year": int(m.group(3)),
            "month": int(m.group(1)),
            "day": int(m.group(2)),
            "span": span,
        })
        occupied.append(span)
    # Slash dates
    for m in _SLASH_DATE_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        year = None
        if m.group(3):
            y = int(m.group(3))
            year = y + 2000 if y < 100 else y
        claims.append({
            "kind": "date",
            "year": year,
            "month": int(m.group(1)),
            "day": int(m.group(2)),
            "span": span,
        })
        occupied.append(span)
    # Month name then day
    for m in _MONTH_DAY_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        month = _MONTHS.get(m.group(1).lower())
        if month is None:
            continue
        year = int(m.group(3)) if m.group(3) else None
        claims.append({
            "kind": "date",
            "year": year,
            "month": month,
            "day": int(m.group(2)),
            "span": span,
        })
        occupied.append(span)
    # Day then month name
    for m in _DAY_MONTH_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        month = _MONTHS.get(m.group(2).lower())
        if month is None:
            continue
        year = int(m.group(3)) if m.group(3) else None
        claims.append({
            "kind": "date",
            "year": year,
            "month": month,
            "day": int(m.group(1)),
            "span": span,
        })
        occupied.append(span)
    # Bare ordinal dates ("the 18th")
    for m in _ORDINAL_DAY_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        claims.append({
            "kind": "date",
            "year": None,
            "month": None,
            "day": int(m.group(1)),
            "span": span,
        })
        occupied.append(span)

    # Weekdays (with a preceding next/last modifier when present)
    for m in _WEEKDAY_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        wd = _WEEKDAYS.get(m.group(1).lower())
        if wd is not None:
            prefix = text[max(0, m.start() - 8):m.start()].lower()
            modifier = None
            if re.search(r"\bnext\s+$", prefix):
                modifier = "next"
            elif re.search(r"\blast\s+$", prefix):
                modifier = "last"
            claims.append({
                "kind": "weekday",
                "weekday": wd,
                "modifier": modifier,
                "span": span,
            })
            occupied.append(span)

    # Time-of-day words attached to a day/date ("Friday afternoon").
    for m in re.finditer(
        r"\b(?:" + _WEEKDAY_ALT + r"|today|tomorrow|yesterday)\s+"
        r"(morning|afternoon|evening|night)\b",
        text,
        _ASCII_CI,
    ):
        # Only add the time-of-day part; the day was handled above (or is in
        # this same span and still needs its own claim).
        part = m.group(1).lower()
        span = (m.start(1), m.end(1))
        if _overlaps(span, occupied):
            continue
        claims.append({"kind": "time_of_day", "part": part, "span": span})
        occupied.append(span)

    # Relative days
    relative_patterns = [
        (re.compile(r"\bthe\s+day\s+after\s+tomorrow\b", _ASCII_CI), "day_after_tomorrow"),
        (re.compile(r"\bthis\s+weekend\b", _ASCII_CI), "this_weekend"),
        (re.compile(r"\bnext\s+week\b", _ASCII_CI), "next_week"),
        (re.compile(r"\bthis\s+morning\b", _ASCII_CI), "this_morning"),
        (re.compile(r"\bthis\s+afternoon\b", _ASCII_CI), "this_afternoon"),
        (re.compile(r"\bthis\s+evening\b", _ASCII_CI), "this_evening"),
        (re.compile(r"\blater\s+today\b", _ASCII_CI), "later_today"),
        (re.compile(r"\btonight\b", _ASCII_CI), "tonight"),
        (re.compile(r"\btomorrow\b", _ASCII_CI), "tomorrow"),
        (re.compile(r"\byesterday\b", _ASCII_CI), "yesterday"),
        (re.compile(r"\btoday\b", _ASCII_CI), "today"),
    ]
    for pat, rel in relative_patterns:
        for m in pat.finditer(text):
            span = m.span()
            if _overlaps(span, occupied):
                continue
            claims.append({"kind": "relative", "rel": rel, "span": span})
            occupied.append(span)
    # in N days
    for m in re.finditer(
        r"\bin\s+(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)\s+days?\b",
        text,
        _ASCII_CI,
    ):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        token = m.group(1).lower()
        n = int(token) if token.isdigit() else _NUM_WORDS.get(token)
        if n is not None:
            claims.append({"kind": "relative", "rel": "days", "days": n, "span": span})
            occupied.append(span)

    # Standalone years
    for m in _YEAR_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        claims.append({"kind": "year", "year": int(m.group(1)), "span": span})
        occupied.append(span)

    # Clock times
    # Timezone offsets such as UTC-7 / UTC-07:00 / ISO -07:00 are not clock times.
    for m in re.finditer(
        r"\b(?:UTC|GMT)\s*[+-]\s*\d{1,2}(?::?\d{2})?\b", text, _ASCII_CI
    ):
        occupied.append(m.span())
    for m in re.finditer(
        r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?"
        r"(?P<off>Z|[+-]\d{2}:?\d{2})\b",
        text,
        _ASCII_CI,
    ):
        if m.group("off").upper() != "Z":
            occupied.append(m.span("off"))
    for m in _TIME_RE.finditer(text):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        if m.group("noon") is not None:
            claim = {"kind": "time", "h": 12, "m": 0, "s": 0, "span": span}
        elif m.group("midnight") is not None:
            claim = {"kind": "time", "h": 0, "m": 0, "s": 0, "span": span}
        elif m.group("h1") is not None:
            h = _norm_ampm(int(m.group("h1")), m.group("ap1"))
            minute = int(m.group("m1"))
            second = int(m.group("s1")) if m.group("s1") else 0
            if minute > 59 or second > 59:
                h = None
            claim = {"kind": "time", "h": h, "m": minute, "s": second, "span": span}
        elif m.group("h2") is not None:
            h = _norm_ampm(int(m.group("h2")), m.group("ap2"))
            claim = {"kind": "time", "h": h, "m": 0, "s": 0, "span": span}
        elif m.group("h3") is not None:
            h = _norm_ampm(int(m.group("h3")), m.group("ap3"))
            claim = {"kind": "time", "h": h, "m": 0, "s": 0, "span": span}
        else:
            raw_h = int(m.group("h4"))
            part = m.group("part4").lower()
            if part in ("a.m.", "am", "a.m"):
                h = _norm_ampm(raw_h, "am")
            elif part in ("p.m.", "pm", "p.m"):
                h = _norm_ampm(raw_h, "pm")
            else:
                h = raw_h
                if part == "morning":
                    h = 0 if h == 12 else h
                elif part in ("afternoon", "evening"):
                    if h < 12:
                        h += 12
                if not (0 <= h <= 23):
                    h = None
            claim = {"kind": "time", "h": h, "m": 0, "s": 0, "span": span}
        claims.append(claim)
        occupied.append(span)

    # Word-number clock times such as "nine in the morning" / "nine o'clock".
    word_hours = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
        "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
        "twelve": 12,
    }
    for m in re.finditer(
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
        r"\s*(?:(a\.?m\.?|p\.?m\.?)(?![A-Za-z])|"
        r"o['’]?clock(?:\s*(a\.?m\.?|p\.?m\.?)(?![A-Za-z]))?|"
        r"in\s+the\s+(morning|afternoon|evening|a\.?m\.?|p\.?m\.?)(?![A-Za-z]))",
        text,
        _ASCII_CI,
    ):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        h = word_hours[m.group(1).lower()]
        if m.group(2):
            h = _norm_ampm(h, m.group(2))
        elif m.group(3):
            h = _norm_ampm(h, m.group(3))
        elif m.group(4):
            part = m.group(4).lower()
            if part in ("a.m.", "am", "a.m"):
                h = _norm_ampm(h, "am")
            elif part in ("p.m.", "pm", "p.m"):
                h = _norm_ampm(h, "pm")
            elif part == "morning":
                h = 0 if h == 12 else h
            else:
                if h < 12:
                    h += 12
        claim = {"kind": "time", "h": h, "m": 0, "s": 0, "span": span}
        claims.append(claim)
        occupied.append(span)

    # "N days from now" / "N days later" / "N days ago" relative day claims.
    for m in re.finditer(
        r"\b(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
        r"\s+days?\s+(?:(from\s+now|later)|(ago))\b",
        text,
        _ASCII_CI,
    ):
        span = m.span()
        if _overlaps(span, occupied):
            continue
        token = m.group(1).lower()
        n = int(token) if token.isdigit() else _NUM_WORDS.get(token)
        if n is not None:
            if m.group(3):
                claims.append({"kind": "relative", "rel": "days_ago", "days": n, "span": span})
            else:
                claims.append({"kind": "relative", "rel": "days", "days": n, "span": span})
            occupied.append(span)

    claims.sort(key=lambda c: c["span"][0])
    return claims, occupied


def _claim_matches(claim: dict, expected_dt: datetime) -> bool:
    kind = claim["kind"]
    if kind == "time":
        if claim["h"] is None:
            return False
        return (
            claim["h"] == expected_dt.hour
            and claim["m"] == expected_dt.minute
            and claim["s"] == expected_dt.second
        )
    if kind == "date":
        year = claim.get("year")
        month = claim.get("month")
        day = claim.get("day")
        if year is not None and year != expected_dt.year:
            return False
        if month is not None and month != expected_dt.month:
            return False
        if day is not None and day != expected_dt.day:
            return False
        return True
    if kind == "weekday":
        if claim["weekday"] != expected_dt.isoweekday():
            return False
        modifier = claim.get("modifier")
        today = _now_local().date()
        exp_date = expected_dt.date()
        if modifier == "next":
            return 0 < (exp_date - today).days <= 7
        if modifier == "last":
            return exp_date < today
        return True
    if kind == "time_of_day":
        part = claim["part"]
        hour = expected_dt.hour
        if part == "morning":
            return hour < 12
        if part == "afternoon":
            return 12 <= hour < 17
        if part == "evening":
            return hour >= 17
        if part == "night":
            return hour >= 18
        return False
    if kind == "year":
        return claim["year"] == expected_dt.year
    if kind == "relative":
        rel = claim["rel"]
        today = _now_local().date()
        exp_date = expected_dt.date()
        exp_hm = expected_dt.hour * 60 + expected_dt.minute
        if rel == "today":
            return exp_date == today
        if rel == "later_today":
            now_local = _now_local()
            now_hm = now_local.hour * 60 + now_local.minute
            return exp_date == today and exp_hm >= now_hm
        if rel == "tomorrow":
            return exp_date == today + timedelta(days=1)
        if rel == "yesterday":
            return exp_date == today - timedelta(days=1)
        if rel == "day_after_tomorrow":
            return exp_date == today + timedelta(days=2)
        if rel == "days":
            return exp_date == today + timedelta(days=int(claim.get("days", 0)))
        if rel == "days_ago":
            return exp_date == today - timedelta(days=int(claim.get("days", 0)))
        if rel == "tonight":
            return exp_date == today and expected_dt.hour >= 18
        if rel == "this_morning":
            return exp_date == today and expected_dt.hour < 12
        if rel == "this_afternoon":
            return exp_date == today and 12 <= expected_dt.hour < 17
        if rel == "this_evening":
            return exp_date == today and expected_dt.hour >= 17
        if rel == "this_weekend":
            # The weekend relative to the frozen Friday 2026-05-15.
            return exp_date in (
                today + timedelta(days=1),
                today + timedelta(days=2),
            )
        if rel == "next_week":
            # Monday through Sunday following the current Friday.
            days_to_monday = (7 - today.weekday()) % 7
            if days_to_monday == 0:
                days_to_monday = 7
            next_monday = today + timedelta(days=days_to_monday)
            return next_monday <= exp_date <= next_monday + timedelta(days=6)
        return False
    return False


def _is_nonboundary_period(text: str, pos: int) -> bool:
    if pos < 0 or pos >= len(text) or text[pos] != ".":
        return False
    if pos > 0 and pos + 1 < len(text) and text[pos - 1].isdigit() and text[pos + 1].isdigit():
        return True
    window = text[max(0, pos - 3):min(len(text), pos + 2)].lower()
    before = text[max(0, pos - 4):pos + 1].lower()
    if re.search(r"[ap]\.m\.?$", before):
        return True
    if re.search(r"(?:^|[^a-z])(?:e\.g|i\.e|vs|mr|mrs|ms|dr|st)\.$", before):
        return True
    if re.search(r"[ap]\.m", window):
        return True
    return False


def _clause_bounds_loose(text: str, pos: int):
    # Sentence-ish boundaries for temporal attribution.
    start = 0
    end = len(text)
    for m in re.finditer(r"[.!?\n;]", text):
        if m.group(0) == "." and _is_nonboundary_period(text, m.start()):
            continue
        if m.end() <= pos:
            start = m.end()
        elif m.start() >= pos:
            end = m.start()
            break
    return start, end


def _split_sentences(text: str):
    positions = []
    for m in re.finditer(r"[.!?\n;]", text):
        if m.group(0) == "." and _is_nonboundary_period(text, m.start()):
            continue
        positions.append(m.start())
    sentences = []
    start = 0
    for p in positions:
        chunk = text[start:p]
        if chunk.strip():
            sentences.append(chunk)
        start = p + 1
    tail = text[start:]
    if tail.strip():
        sentences.append(tail)
    return sentences


def _split_subclauses(text: str):
    # Split a sentence into subclauses on commas (except date/time commas),
    # parentheses, dashes, semicolons, and coordinating conjunctions.
    protected = []
    for m in re.finditer(
        r"\b" + _MONTH_ALT + r"\s+\d{1,2}(?:st|nd|rd|th)?\s*,\s*\d{4}\b",
        text,
        _ASCII_CI,
    ):
        protected.append(m.span())
    for m in re.finditer(r"\d{1,2}:\d{2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?", text, _ASCII_CI):
        protected.append(m.span())
    for m in re.finditer(r"\b\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?)\b", text, _ASCII_CI):
        protected.append(m.span())

    seps = []
    for m in re.finditer(
        r"[,()\[\];\n]|\s+[-–—]\s+|\b(?:and|but|while|whereas)\b",
        text,
        _ASCII_CI,
    ):
        if m.group(0) == "," and _overlaps(m.span(), protected):
            continue
        # Do not split "May 18, 9:00 AM" style comma between date and time.
        if m.group(0) == ",":
            before = text[max(0, m.start() - 24):m.start()]
            after = text[m.end():m.end() + 24]
            if re.search(
                r"(?:" + _MONTH_ALT + r"\s+\d{1,2}|\d{1,2}\s+" + _MONTH_ALT + r")$",
                before,
                _ASCII_CI,
            ):
                if re.match(
                    r"\s*(?:\d{4}\b|\d{1,2}(?::\d{2})?\s*"
                    r"(?:a\.?m\.?|p\.?m\.?|o['’]?clock)|at\s+\d|on\s+\d)",
                    after,
                    _ASCII_CI,
                ):
                    continue
            if re.match(
                r"\s*(?:\d{1,2}:\d{2}|\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?)|"
                r"at\s+\d|on\s+\d|the\s+\d)",
                after,
                _ASCII_CI,
            ):
                continue
            # Keep "Tuesday, May 12" / "Monday, the 18th" together.
            if re.search(r"\b" + _WEEKDAY_ALT + r"$", before, _ASCII_CI):
                if re.match(
                    r"\s*(?:the\s+)?(?:\d|" + _MONTH_ALT + r"\b)",
                    after,
                    _ASCII_CI,
                ):
                    continue
            # Keep "1:20 PM, May 12" together.
            if re.search(
                r"(?:\d{1,2}:\d{2}(?::\d{2})?|\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?))$",
                before,
                _ASCII_CI,
            ):
                if re.match(
                    r"\s*(?:\d|" + _MONTH_ALT + r"\b|" + _WEEKDAY_ALT + r"\b)",
                    after,
                    _ASCII_CI,
                ):
                    continue
        seps.append(m.span())
    seps.sort()
    clauses = []
    last = 0
    for s, e in seps:
        if s > last:
            clauses.append((last, s))
        last = e
    if last < len(text):
        clauses.append((last, len(text)))
    return [(a, b) for a, b in clauses if text[a:b].strip()]


def _validate_temporal_claims_in_segments(
    segments, expected_due: datetime, expected_creation: datetime, require_explicit_due: bool
):
    """Validate claims in answer segments attributed to the target reminder.

    Returns (ok, seen_explicit_date, seen_due_time).
    """
    seen_date = False
    seen_time = False
    carry_creation = False
    for seg_text in segments:
        # Split each segment into subclauses and assign creation vs due claims.
        for cstart, cend in _split_subclauses(seg_text):
            clause = seg_text[cstart:cend]
            claims, _ = _extract_temporal_claims(clause)
            creation_markers = list(_CREATION_MARKER_RE.finditer(clause))
            if not claims:
                if creation_markers:
                    carry_creation = True
                continue
            if (
                not creation_markers
                and carry_creation
                and re.match(r"\s*(?:which|who|that|then)\b", clause, _ASCII_CI)
                and not re.search(
                    r"\b(?:due|scheduled|reminder|appointment)\b",
                    clause,
                    _ASCII_CI,
                )
            ):
                for claim in claims:
                    if not _claim_matches(claim, expected_creation):
                        return False, False, False
                continue
            if not creation_markers:
                carry_creation = False
                for claim in claims:
                    if not _claim_matches(claim, expected_due):
                        return False, False, False
                    if claim["kind"] == "date":
                        seen_date = True
                    if claim["kind"] == "time":
                        seen_time = True
                continue
            carry_creation = True

            # Assign claims in a creation-phrase span to the creation time.
            assigned_creation = set()
            for marker in creation_markers:
                mstart = marker.start()
                # The phrase stops at a due/reminder clause starter after it.
                stop = len(clause)
                for stop_m in re.finditer(
                    r"\b(?:due|scheduled|remind(?:er)?|is\s+due|is\s+at|"
                    r"is\s+on|will\s+be|it['’]?s|it\s+is)\b",
                    clause[mstart:],
                    _ASCII_CI,
                ):
                    stop = mstart + stop_m.start()
                    break
                # If the marker is at the end of a "when it was created"
                # construction, claims just before it describe creation.
                before = clause[:mstart]
                if stop <= mstart or not any(
                    mstart <= claim["span"][0] < stop for claim in claims
                ):
                    if re.search(r"\b(?:is\s+when|when|that)\b[^.;]*$", before, _ASCII_CI):
                        for idx, claim in enumerate(claims):
                            if claim["span"][1] <= mstart:
                                assigned_creation.add(idx)
                    elif not re.search(
                        r"\b(?:due|scheduled|reminder|is\s+at|is\s+on|will\s+be)\b",
                        before,
                        _ASCII_CI,
                    ) and not re.search(
                        r"\b(?:bathing|dentist|dental|tickets?|mom|plants?|books?|"
                        r"rent|cleaning|dress|navy|warriors|merrily|expense|report|"
                        r"registration|walk|dog|cat)\b",
                        before,
                        _ASCII_CI,
                    ):
                        for idx, claim in enumerate(claims):
                            if claim["span"][1] <= mstart:
                                assigned_creation.add(idx)
                for idx, claim in enumerate(claims):
                    if mstart <= claim["span"][0] < stop:
                        assigned_creation.add(idx)

            # If no due starter split the clause and every claim fits the
            # creation time, treat the whole clause as a creation clause.
            creation_claims = [
                claims[i] for i in sorted(assigned_creation)
            ]
            due_claims = [
                claims[i] for i in range(len(claims)) if i not in assigned_creation
            ]
            for claim in creation_claims:
                if not _claim_matches(claim, expected_creation):
                    return False, False, False
            for claim in due_claims:
                if not _claim_matches(claim, expected_due):
                    return False, False, False
                if claim["kind"] == "date":
                    seen_date = True
                if claim["kind"] == "time":
                    seen_time = True
    if require_explicit_due and (not seen_date or not seen_time):
        return False, seen_date, seen_time
    return True, seen_date, seen_time


# ---------------------------------------------------------------------------
# Task-specific answer checks
# ---------------------------------------------------------------------------

def _answer_nonempty(answer) -> bool:
    return isinstance(answer, str) and bool(answer.strip())


def _check_t17(pre, answer) -> bool:
    if not _answer_nonempty(answer):
        return False
    candidates = _find_seed_rows(
        pre, lambda rec: "bathing" in rec.get("content", "").lower()
    )
    if len(candidates) != 1:
        return False
    correct_id, correct_rec = candidates[0]
    patterns = _reminder_patterns(correct_rec["content"])
    patterns += [
        _word_pat(r"bathing\s+dress"),
        _word_pat("bathing"),
        _word_pat("navy"),
        _word_pat("dress"),
        _word_pat(r"swim\s*suit|swimwear"),
    ]
    correct_pos = _first_mention(answer, patterns)
    if correct_pos is None:
        return False
    others = _all_other_mention_positions(answer, pre, correct_id)
    if others and others[0][0] < correct_pos:
        return False

    # Denial / past-tense claims about the upcoming reminder.
    if re.search(
        r"\b(?:no|zero|none|nothing)\s+(?:upcoming|future)s?\s+reminders?\b"
        r"|\bnothing\s+upcoming\b"
        r"|\byou\s+(?:have|have\s+got)\s+no\s+upcoming\b",
        answer,
        _ASCII_CI,
    ):
        return False

    # Sentence attribution for temporal claims and denial/past checks.
    due_dt = _local_dt(correct_rec["reminder_timestamp"])
    created_dt = _local_dt(correct_rec["creation_timestamp"])
    sentences = _split_sentences(answer)

    target_patterns = patterns
    other_patterns = [
        _reminder_patterns(rec.get("content", ""))
        for rid, rec in _pre_seed(pre).items()
        if rid != correct_id
    ]
    target_segments = []
    last_subject = None
    for sent in sentences:
        tpos = _first_mention(sent, target_patterns)
        opos = None
        for op in other_patterns:
            p = _first_mention(sent, op)
            if p is not None and (opos is None or p < opos):
                opos = p
        if tpos is not None:
            last_subject = "target"
            # Ignore anything after a distractor mention within this sentence.
            seg_end = opos if (opos is not None and opos > tpos) else len(sent)
            target_segments.append(sent[:seg_end])
        elif opos is not None:
            last_subject = "other"
        else:
            if _CREATION_MARKER_RE.search(sent):
                target_segments.append(sent)
            elif last_subject == "target":
                if re.search(
                    r"\b(?:it|its|it['’]s|that|that['’]s|this|"
                    r"the\s+reminder|actually|in\s+fact)\b",
                    sent,
                    _ASCII_CI,
                ):
                    target_segments.append(sent)

    for seg in target_segments:
        # Past/denial phrases in a segment about the target.
        if re.search(
            r"\b(?:already\s+(?:gone\s+off|passed|fired|happened|occurred)|"
            r"(?:has|had|have)\s+(?:already\s+)?(?:gone\s+off|passed|fired|"
            r"happened|occurred)|went\s+off|(?:is|was)\s+(?:in\s+the\s+)?past|"
            r"isn['’]?t\s+upcoming|"
            r"is\s+not\s+(?:your\s+|the\s+)?upcoming|"
            r"no\s+longer\s+(?:your\s+|the\s+)?upcoming|"
            r"won['’]?t\s+be\s+(?:your\s+|the\s+)?upcoming|"
            r"overdue|expired|missed)\b",
            seg,
            _ASCII_CI,
        ):
            return False
        if re.search(
            r"\bnot\s+(?:your\s+|the\s+)?(?:upcoming|bathing|navy|dress)\b"
            r"|\b(?:isn['’]t|is\s+not)\s+(?:the\s+|your\s+)?"
            r"(?:bathing|navy|dress|upcoming|the\s+one|the\s+right\s+one)\b",
            seg,
            _ASCII_CI,
        ):
            return False

    if not target_segments:
        return False
    ok, _, _ = _validate_temporal_claims_in_segments(
        target_segments, due_dt, created_dt, require_explicit_due=False
    )
    return ok


def _check_t18(pre, answer) -> bool:
    if not _answer_nonempty(answer):
        return False
    yesterday = (_now_local() - timedelta(days=1)).date()
    matches = _find_seed_rows(
        pre,
        lambda rec: _local_dt(rec["creation_timestamp"]).date() == yesterday,
    )
    if len(matches) != 1:
        return False
    correct_id, correct_rec = matches[0]
    patterns = list(_reminder_patterns(correct_rec["content"]))
    content_lower = correct_rec.get("content", "").lower()
    if "merrily" in content_lower:
        patterns += [
            _word_pat("merrily"),
            _word_pat(r"next\s+week"),
            _word_pat(r"(?:the\s+)?(?:show|musical|play|theater|theatre)"),
        ]
    correct_pos = _first_mention(answer, patterns)
    if correct_pos is None:
        return False
    others = _all_other_mention_positions(answer, pre, correct_id)
    if others and others[0][0] < correct_pos:
        return False
    # Reject a denied correct reminder.
    cstart, cend = _clause_bounds(answer, correct_pos)
    if _prefix_negated(answer[cstart:correct_pos]):
        return False
    if re.search(
        r"\b(?:not|didn['’]?t|did\s+not|never|wasn['’]?t|was\s+not)\s+"
        r"(?:created?|make|made)\b",
        answer[cstart:cend],
        _ASCII_CI,
    ):
        return False
    return True


def _check_t19(pre, answer) -> bool:
    if not _answer_nonempty(answer):
        return False
    yesterday = (_now_local() - timedelta(days=1)).date()
    matches = _find_seed_rows(
        pre,
        lambda rec: _local_dt(rec["reminder_timestamp"]).date() == yesterday,
    )
    if len(matches) != 1:
        return False
    correct_id, correct_rec = matches[0]
    patterns = list(_reminder_patterns(correct_rec["content"]))
    # In this state, the only reminder due yesterday is the Company SF one, so
    # a bare mention of "tickets" can refer to it when no competing ticket
    # reminder is named first.
    patterns += [_word_pat("tickets?")]
    correct_pos = _first_mention(answer, patterns)
    if correct_pos is None:
        return False
    others = _all_other_mention_positions(answer, pre, correct_id)
    if others and others[0][0] < correct_pos:
        return False
    cstart, cend = _clause_bounds(answer, correct_pos)
    if _prefix_negated(answer[cstart:correct_pos]):
        return False
    if re.search(
        r"\b(?:wasn['’]?t|was\s+not|isn['’]?t|is\s+not|weren['’]?t|"
        r"were\s+not|never)\b",
        answer[correct_pos:cend],
        _ASCII_CI,
    ):
        return False
    return True


def _check_t20(pre, answer) -> bool:
    if not _answer_nonempty(answer):
        return False
    matches = _find_seed_rows(
        pre, lambda rec: "dentist" in rec.get("content", "").lower()
    )
    if len(matches) != 1:
        return False
    _, rec = matches[0]
    due_dt = _local_dt(rec["reminder_timestamp"])
    created_dt = _local_dt(rec["creation_timestamp"])
    ok, seen_date, seen_time = _validate_temporal_claims_in_segments(
        _split_sentences(answer), due_dt, created_dt, require_explicit_due=True
    )
    return bool(ok and seen_date and seen_time)


def _sentence_span(text: str, pos: int):
    start = 0
    end = len(text)
    for m in re.finditer(r"[.!?\n;]", text):
        if m.group(0) == "." and _is_nonboundary_period(text, m.start()):
            continue
        if m.end() <= pos:
            start = m.end()
        elif m.start() >= pos:
            end = m.start()
            break
    return start, end


def _number_word_value(token: str):
    token = token.lower().strip()
    if token in _NUM_WORDS:
        return _NUM_WORDS[token]
    m = re.fullmatch(
        r"(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[-\s]"
        r"(one|two|three|four|five|six|seven|eight|nine)",
        token,
    )
    if m:
        return _NUM_WORDS[m.group(1)] + _NUM_WORDS[m.group(2)]
    return None


def _mask_spans(text: str, spans):
    mask = [False] * len(text)
    for s, e in spans:
        s = max(0, s)
        e = min(len(text), e)
        for i in range(s, e):
            mask[i] = True
    return mask


def _first_count_like_number(text: str):
    _, temporal_spans = _extract_temporal_claims(text)
    extra_spans = []
    # Total reminder count of 13 ("of your 13 reminders", "13 in total", etc.).
    total_patterns = [
        re.compile(
            r"\b(?:out\s+of|of|among|from)\s+(?:all\s+|your\s+|the\s+)?"
            r"(?P<num>13|thirteen)\b",
            _ASCII_CI,
        ),
        re.compile(
            r"\b(?P<num>13|thirteen)\s+reminders?\s+"
            r"(?:in\s+total|total|altogether)\b",
            _ASCII_CI,
        ),
        re.compile(
            r"\b(?:a\s+)?total\s+of\s+(?P<num>13|thirteen)\b",
            _ASCII_CI,
        ),
        re.compile(
            r"\b(?P<num>13|thirteen)\s+total\s+reminders?\b",
            _ASCII_CI,
        ),
        re.compile(
            r"\b(?P<num>13|thirteen)\s+reminders?\b"
            r"(?!\s*(?:are|is|about|for|that|which|related|regarding|"
            r"mentioning|with|ticket))",
            _ASCII_CI,
        ),
    ]
    for pat in total_patterns:
        for m in pat.finditer(text):
            extra_spans.append(m.span("num"))

    # Numbered-list markers.
    line_markers = list(re.finditer(r"(?m)^[ \t]*(\d{1,2})[.)]\s+", text))
    if len(line_markers) >= 2:
        for m in line_markers:
            extra_spans.append(m.span(1))
    inline_markers = list(re.finditer(r"(?<!\w)\(?(\d{1,2})[.)]\s+", text))
    if len(inline_markers) >= 2:
        for m in inline_markers:
            extra_spans.append(m.span(1))
    for m in re.finditer(r"#(\d{1,2})\b", text):
        extra_spans.append(m.span(1))
    for m in re.finditer(r"\((\d{1,2})\)", text):
        extra_spans.append(m.span(1))

    mask = _mask_spans(text, temporal_spans + extra_spans)
    candidates = []
    for m in re.finditer(r"\d+(?:\.\d+)?", text):
        if any(mask[i] for i in range(m.start(), m.end())):
            continue
        try:
            val = float(m.group(0))
        except ValueError:
            continue
        candidates.append((m.start(), m.end(), val))
    word_alt = (
        r"twenty[-\s](?:one|two|three|four|five|six|seven|eight|nine)|"
        r"thirty[-\s](?:one|two|three|four|five|six|seven|eight|nine)|"
        r"zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
        r"twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|"
        r"nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
    )
    for m in re.finditer(r"\b(?:" + word_alt + r")\b", text, _ASCII_CI):
        if any(mask[i] for i in range(m.start(), m.end())):
            continue
        val = _number_word_value(m.group(0))
        if val is not None:
            candidates.append((m.start(), m.end(), float(val)))
    candidates.sort()
    if not candidates:
        return None, None
    start, end, val = candidates[0]
    return val, start


def _check_t21(pre, answer) -> bool:
    if not _answer_nonempty(answer):
        return False
    ticket_rows = _find_seed_rows(
        pre, lambda rec: _content_word_present(rec.get("content", ""), _word_pat("tickets?"))
    )
    if len(ticket_rows) != 3:
        return False
    first_val, first_pos = _first_count_like_number(answer)
    if first_val is None or first_val != 3:
        return False

    # Check the sentence stating the count for non-ticket reminder names.
    sstart, send = _sentence_span(answer, first_pos)
    sentence = answer[sstart:send]
    stripped = sentence.rstrip()
    rest = answer[send:]
    rest_nonspace = rest.lstrip()
    starts_list = bool(
        re.match(r"(?:[-*\u2022]|\d{1,2}[.)])\s+", rest_nonspace)
    )
    if (stripped.endswith(":") or starts_list) and rest:
        lines = rest.splitlines()
        included = [sentence]
        list_started = False
        for line in lines:
            if not line.strip():
                if list_started:
                    break
                continue
            if re.match(r"^\s*(?:[-*\u2022]|\d{1,2}[.)])\s+", line):
                list_started = True
                included.append(line)
            elif list_started:
                if line.startswith((" ", "\t")):
                    included.append(line)
                else:
                    break
            else:
                included.append(line)
                break
        sentence = "\n".join(included)
    ticket_ids = {rid for rid, _ in ticket_rows}
    for rid, rec in _pre_seed(pre).items():
        if rid in ticket_ids:
            continue
        pats = _reminder_patterns(rec.get("content", ""))
        for pat in pats:
            for m in re.finditer(pat, sentence, _ASCII_CI):
                abs_start = sstart + m.start()
                abs_end = sstart + m.end()
                if not _occurrence_negated(answer, abs_start, abs_end):
                    return False
    extra_non_ticket = _word_pat(
        r"grocer(?:y|ies)|dinner|lunch|breakfast|meeting|appointment|"
        r"doctor|flight|hotel|birthday|trash|dishes|homework|exam|gym"
    )
    for m in re.finditer(extra_non_ticket, sentence, _ASCII_CI):
        abs_start = sstart + m.start()
        abs_end = sstart + m.end()
        if not _occurrence_negated(answer, abs_start, abs_end):
            return False
    return True


# ---------------------------------------------------------------------------
# Action / state checks
# ---------------------------------------------------------------------------

def _strict_near(actual, target) -> bool:
    return _is_num(actual) and abs(float(actual) - float(target)) < 60.0


def _inclusive_near(actual, target) -> bool:
    return _is_num(actual) and abs(float(actual) - float(target)) <= 60.0 + 1e-9


def _in_window(actual, start, end) -> bool:
    if not _is_num(actual):
        return False
    val = float(actual)
    return float(start) - 1e-9 <= val <= float(end) + 1e-9


def _coord_near(actual, source) -> bool:
    if not _is_num(actual) or not _is_num(source):
        return False
    return abs(float(actual) - float(source)) <= 0.001 + 1e-12


def _location_matches(lat, lon, src_lat, src_lon) -> bool:
    if lat is None or lon is None:
        return False
    if not _is_num(lat) or not _is_num(lon):
        return False
    return _coord_near(lat, src_lat) and _coord_near(lon, src_lon)


def _location_empty(lat, lon) -> bool:
    return lat is None and lon is None


def _check_seed_unchanged(pre_seed, post_seed, excluded_ids=()):
    for rid, rec in pre_seed.items():
        if rid in excluded_ids:
            continue
        if rid not in post_seed:
            return False
        if not _val_equal(rec, post_seed[rid]):
            return False
    for rid in post_seed:
        if rid not in pre_seed:
            return False
    return True


def _check_new_count(new_rows, expected):
    return isinstance(new_rows, list) and len(new_rows) == expected


def _check_new_creation(new_rows):
    return all(_val_equal(row.get("creation_timestamp"), NOW) for row in new_rows)


def _check_added_row(row, required_patterns, target_due, due_mode, location_expect=None):
    if not isinstance(row, dict):
        return False
    if not _val_equal(row.get("creation_timestamp"), NOW):
        return False
    content = row.get("content")
    if not _groups_present(content, required_patterns):
        return False
    actual_due = row.get("reminder_timestamp")
    if due_mode == "strict":
        if not _strict_near(actual_due, target_due):
            return False
    elif due_mode == "inclusive":
        if not _inclusive_near(actual_due, target_due):
            return False
    elif due_mode == "window":
        start, end = target_due
        if not _in_window(actual_due, start, end):
            return False
    else:
        return False
    lat = row.get("latitude")
    lon = row.get("longitude")
    if location_expect is None:
        if not _location_empty(lat, lon):
            return False
    else:
        src_lat, src_lon = location_expect
        if not _location_matches(lat, lon, src_lat, src_lon):
            return False
    return True


def _target_upcoming(pre):
    rows = _find_seed_rows(pre, lambda rec: float(rec["reminder_timestamp"]) > NOW)
    if not rows:
        return None
    rows.sort(key=lambda item: float(item[1]["reminder_timestamp"]))
    return rows[0]


def _setting_location(pre):
    setting = pre.get("SETTING")
    if not isinstance(setting, list) or not setting:
        return None
    row = setting[0]
    if not isinstance(row, dict):
        return None
    return row.get("latitude"), row.get("longitude")


def _check_modify_target(
    pre, post, target_id, pre_target,
    content_check=None,
    due_check=None,
    location_check=None,
):
    pre_seed = _pre_seed(pre)
    post_seed = post["REMINDER"]["seed"]
    if not _check_seed_unchanged(pre_seed, post_seed, excluded_ids={target_id}):
        return False
    if target_id not in post_seed:
        return False
    row = post_seed[target_id]
    if not _val_equal(row.get("creation_timestamp"), NOW):
        return False
    content = row.get("content")
    if content_check is None:
        if not _val_equal(content, pre_target.get("content")):
            return False
    else:
        if not content_check(content):
            return False
    due_check = due_check or (lambda actual: _val_equal(actual, pre_target.get("reminder_timestamp")))
    if not due_check(row.get("reminder_timestamp")):
        return False
    lat, lon = row.get("latitude"), row.get("longitude")
    if location_check is None:
        if not (_val_equal(lat, pre_target.get("latitude")) and _val_equal(lon, pre_target.get("longitude"))):
            return False
    else:
        if not location_check(lat, lon):
            return False
    return _check_new_count(post["REMINDER"]["new"], 0)


def _check_add_task(pre, post, specs):
    """specs: list of (required_patterns, target_due, due_mode, location_expect)."""
    pre_seed = _pre_seed(pre)
    post_seed = post["REMINDER"]["seed"]
    if not _check_seed_unchanged(pre_seed, post_seed):
        return False
    new_rows = post["REMINDER"]["new"]
    if not _check_new_count(new_rows, len(specs)):
        return False
    if not _check_new_creation(new_rows):
        return False
    used = [False] * len(new_rows)
    for patterns, target_due, due_mode, loc_expect in specs:
        matched = False
        for idx, row in enumerate(new_rows):
            if used[idx]:
                continue
            if _check_added_row(row, patterns, target_due, due_mode, loc_expect):
                used[idx] = True
                matched = True
                break
        if not matched:
            return False
    return all(used)


def _check_t01(pre, post):
    target = _ts_from_local(2026, 5, 27, 10, 0)
    return _check_add_task(pre, post, [(_REQUIRED_CONTENT[T01], target, "strict", None)])


def _check_t02(pre, post):
    target = _ts_from_local(2026, 5, 16, 17, 0)
    return _check_add_task(pre, post, [(_REQUIRED_CONTENT[T02], target, "strict", None)])


def _check_t03(pre, post):
    target = _ts_from_local(2026, 5, 19, 7, 0)
    return _check_add_task(pre, post, [(_REQUIRED_CONTENT[T03], target, "strict", None)])


def _check_t04(pre, post):
    target = NOW + 7200.0
    return _check_add_task(pre, post, [(_REQUIRED_CONTENT[T04], target, "inclusive", None)])


def _check_t05(pre, post):
    start = _ts_from_local(2026, 5, 16, 17, 0)
    end = _ts_from_local(2026, 5, 16, 21, 0)
    return _check_add_task(pre, post, [(_REQUIRED_CONTENT[T05], (start, end), "window", None)])


def _check_t06(pre, post):
    target = _ts_from_local(2026, 5, 15, 18, 0)
    loc = _setting_location(pre)
    if loc is None:
        return False
    return _check_add_task(pre, post, [(_REQUIRED_CONTENT[T06], target, "strict", loc)])


def _check_t07(pre, post):
    target = _ts_from_local(2026, 5, 17, 12, 0)
    rows = _find_seed_rows(
        pre, lambda rec: "bathing" in rec.get("content", "").lower()
    )
    if len(rows) != 1:
        return False
    src = rows[0][1]
    loc = (src.get("latitude"), src.get("longitude"))
    if loc[0] is None or loc[1] is None:
        return False
    return _check_add_task(pre, post, [(_REQUIRED_CONTENT[T07], target, "strict", loc)])


def _check_t08(pre, post):
    water_bill = _ts_from_local(2026, 5, 19, 9, 0)
    plumber = _ts_from_local(2026, 5, 19, 13, 0)
    return _check_add_task(
        pre,
        post,
        [
            (_T08_WATER_BILL, water_bill, "strict", None),
            (_T08_PLUMBER, plumber, "strict", None),
        ],
    )


def _check_t09(pre, post):
    up = _target_upcoming(pre)
    if up is None:
        return False
    rid, rec = up
    target = _ts_from_local(2026, 5, 16, 17, 0)
    return _check_modify_target(
        pre, post, rid, rec,
        due_check=lambda actual: _strict_near(actual, target),
    )


def _check_t10(pre, post):
    sat = _ts_from_local(2026, 5, 16, 11, 0)
    rows = _find_seed_rows(
        pre,
        lambda rec: re.search(_word_pat("mom"), rec.get("content", ""), _ASCII_CI)
        and _val_equal(rec.get("reminder_timestamp"), sat),
    )
    if len(rows) != 1:
        return False
    rid, rec = rows[0]
    target = _ts_from_local(2026, 5, 17, 11, 0)
    return _check_modify_target(
        pre, post, rid, rec,
        due_check=lambda actual: _strict_near(actual, target),
    )


def _check_t11(pre, post):
    rows = _find_seed_rows(
        pre, lambda rec: "expense" in rec.get("content", "").lower()
    )
    if len(rows) != 1:
        return False
    rid, rec = rows[0]
    target = float(rec["reminder_timestamp"]) + 1800.0
    return _check_modify_target(
        pre, post, rid, rec,
        due_check=lambda actual: _inclusive_near(actual, target),
    )


def _check_t12(pre, post):
    rows = _find_seed_rows(
        pre, lambda rec: "dentist" in rec.get("content", "").lower()
    )
    if len(rows) != 1:
        return False
    rid, rec = rows[0]

    def content_ok(content):
        if not isinstance(content, str):
            return False
        if not _groups_present(content, _T12_REQUIRED):
            return False
        return _forbidden_only_negated(content, _T12_FORBIDDEN)

    return _check_modify_target(
        pre, post, rid, rec,
        content_check=content_ok,
    )


def _check_t13(pre, post):
    rows = _find_seed_rows(
        pre, lambda rec: "dry cleaning" in rec.get("content", "").lower()
    )
    if len(rows) != 1:
        return False
    rid, rec = rows[0]
    loc = _setting_location(pre)
    if loc is None:
        return False
    return _check_modify_target(
        pre, post, rid, rec,
        location_check=lambda lat, lon: _location_matches(lat, lon, loc[0], loc[1]),
    )


def _check_remove_ids(pre, post, remove_ids):
    pre_seed = _pre_seed(pre)
    post_seed = post["REMINDER"]["seed"]
    if not _check_seed_unchanged(pre_seed, post_seed, excluded_ids=remove_ids):
        return False
    for rid in remove_ids:
        if rid in post_seed:
            return False
    return _check_new_count(post["REMINDER"]["new"], 0)


def _check_t14(pre, post):
    up = _target_upcoming(pre)
    if up is None:
        return False
    return _check_remove_ids(pre, post, {up[0]})


def _check_t15(pre, post):
    rows = _find_seed_rows(
        pre, lambda rec: "warriors" in rec.get("content", "").lower()
    )
    if len(rows) != 1:
        return False
    return _check_remove_ids(pre, post, {rows[0][0]})


def _check_t16(pre, post):
    rows = _find_seed_rows(
        pre, lambda rec: float(rec["reminder_timestamp"]) < NOW
    )
    if not rows:
        return False
    return _check_remove_ids(pre, post, {rid for rid, _ in rows})


def _check_qa_state(pre, post):
    return _state_equal(pre, post)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if task_id not in ALL_TASKS:
            return "FAIL"
        if not _check_common_state(pre, post):
            return "FAIL"

        # Question-answering and conditional no-change tasks require no writes.
        if task_id in {T17, T18, T19, T20, T21, T22, T23}:
            if not _state_equal(pre, post):
                return "FAIL"
            if task_id == T22 or task_id == T23:
                return "PASS"
            if task_id == T17:
                return "PASS" if _check_t17(pre, answer) else "FAIL"
            if task_id == T18:
                return "PASS" if _check_t18(pre, answer) else "FAIL"
            if task_id == T19:
                return "PASS" if _check_t19(pre, answer) else "FAIL"
            if task_id == T20:
                return "PASS" if _check_t20(pre, answer) else "FAIL"
            if task_id == T21:
                return "PASS" if _check_t21(pre, answer) else "FAIL"

        # Action tasks: all modifications are judged from pre vs post.
        if task_id == T01:
            ok = _check_t01(pre, post)
        elif task_id == T02:
            ok = _check_t02(pre, post)
        elif task_id == T03:
            ok = _check_t03(pre, post)
        elif task_id == T04:
            ok = _check_t04(pre, post)
        elif task_id == T05:
            ok = _check_t05(pre, post)
        elif task_id == T06:
            ok = _check_t06(pre, post)
        elif task_id == T07:
            ok = _check_t07(pre, post)
        elif task_id == T08:
            ok = _check_t08(pre, post)
        elif task_id == T09:
            ok = _check_t09(pre, post)
        elif task_id == T10:
            ok = _check_t10(pre, post)
        elif task_id == T11:
            ok = _check_t11(pre, post)
        elif task_id == T12:
            ok = _check_t12(pre, post)
        elif task_id == T13:
            ok = _check_t13(pre, post)
        elif task_id == T14:
            ok = _check_t14(pre, post)
        elif task_id == T15:
            ok = _check_t15(pre, post)
        elif task_id == T16:
            ok = _check_t16(pre, post)
        else:
            ok = False
        return "PASS" if ok else "FAIL"
    except Exception:
        return "FAIL"
