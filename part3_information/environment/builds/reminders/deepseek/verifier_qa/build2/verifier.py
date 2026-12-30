"""Deterministic verifier for the 23 reminder-app tasks."""

from __future__ import annotations

import bisect
import copy
import math
import re
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - fallback for systems without tzdata
    LOCAL_TZ = timezone(timedelta(hours=-7))


NOW = 1778862600.0
NOW_DT = datetime.fromtimestamp(NOW, LOCAL_TZ)
_FLAGS = re.IGNORECASE | re.ASCII


def _dt(year, month, day, hour, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=LOCAL_TZ)


# ---------------------------------------------------------------------------
# Known reminders in the shared pre-state
# ---------------------------------------------------------------------------

ID_LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
ID_COMPANY_SF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
ID_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
ID_BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
ID_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
ID_DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
ID_MOM_16 = "fc00981c-b277-521a-87b8-99f7e61894f0"
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
ID_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
ID_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
ID_MOM_23 = "256a48f9-9931-59df-a0a2-bed533645766"
ID_CAR_REG = "07ad7b84-f7ed-55ec-a988-a458d3847036"
ID_RENT = "3b2729a8-4029-5944-82c8-2e0524405047"

TICKET_IDS = {ID_WARRIORS, ID_COMPANY_SF, ID_MERRILY}

REMINDER_NAME_PATTERNS = {
    ID_LIBRARY: [r"\blibrary\b", r"\bbooks?\b"],
    ID_COMPANY_SF: [r"\bcompany\s*sf\b", r"\bcompany\b", r"\bsf\b"],
    ID_MERRILY: [r"\bmerrily\b"],
    ID_BATHING: [
        r"\bbathing\b",
        r"\bnavy\b",
        r"\bswim\s?suit\b",
        r"\bswimwear\b",
    ],
    ID_EXPENSE: [r"\bexpense\b"],
    ID_DRY_CLEANING: [r"\bdry\s*clean\w*"],
    ID_MOM_16: [r"\bmom\b"],
    ID_PLANTS: [r"\bplants?\b"],
    ID_DENTIST: [r"\bdentist\b", r"\bdental\b", r"\bcrown\b"],
    ID_WARRIORS: [r"\bwarriors?\b", r"\bbasketball\b", r"\bgames?\b"],
    ID_MOM_23: [r"\bmom\b"],
    ID_CAR_REG: [r"\bregistration\b", r"\bcar\b"],
    ID_RENT: [r"\brent\b"],
}


# ---------------------------------------------------------------------------
# Basic state / numeric helpers
# ---------------------------------------------------------------------------

ROW_FIELDS = {
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}


def _is_num(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _num_eq(a, b) -> bool:
    return _is_num(a) and _is_num(b) and float(a) == float(b)


def _strict_equal(a, b) -> bool:
    if isinstance(a, dict):
        if not isinstance(b, dict) or set(a.keys()) != set(b.keys()):
            return False
        return all(_strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if not isinstance(b, list) or len(a) != len(b):
            return False
        return all(_strict_equal(x, y) for x, y in zip(a, b))
    if type(a) is not type(b):
        return False
    if isinstance(a, float) and math.isnan(a) and isinstance(b, float) and math.isnan(b):
        return True
    return a == b


def _row_shape_ok(row) -> bool:
    if not isinstance(row, dict):
        return False
    if set(row.keys()) != ROW_FIELDS:
        return False
    if not isinstance(row["content"], str):
        return False
    if not _is_num(row["creation_timestamp"]):
        return False
    if not _is_num(row["reminder_timestamp"]):
        return False
    for coord in ("latitude", "longitude"):
        if row[coord] is not None and not _is_num(row[coord]):
            return False
    return True


def _rows_equal(actual, expected) -> bool:
    if not _row_shape_ok(actual) or not _row_shape_ok(expected):
        return False
    if actual["content"] != expected["content"]:
        return False
    if not _num_eq(actual["creation_timestamp"], expected["creation_timestamp"]):
        return False
    if not _num_eq(actual["reminder_timestamp"], expected["reminder_timestamp"]):
        return False
    for coord in ("latitude", "longitude"):
        a = actual[coord]
        e = expected[coord]
        if a is None or e is None:
            if a is not e:
                return False
        elif not _num_eq(a, e):
            return False
    return True


def _location_is_null(row) -> bool:
    return row["latitude"] is None and row["longitude"] is None


def _coords_within(row, lat, lon) -> bool:
    if not _is_num(lat) or not _is_num(lon):
        return False
    if row["latitude"] is None or row["longitude"] is None:
        return False
    tol = 0.001 + 1e-12
    return (
        abs(float(row["latitude"]) - float(lat)) <= tol
        and abs(float(row["longitude"]) - float(lon)) <= tol
    )


def _get_rem(state):
    rem = state.get("REMINDER") if isinstance(state, dict) else None
    return rem if isinstance(rem, dict) else None


def _seed_shape_ok(seed) -> bool:
    return isinstance(seed, dict) and all(_row_shape_ok(row) for row in seed.values())


def _new_shape_ok(new) -> bool:
    return isinstance(new, list) and all(_row_shape_ok(row) for row in new)


def _common_state_ok(pre, post) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for key in pre:
        if key == "REMINDER":
            continue
        if not _strict_equal(pre[key], post[key]):
            return False
    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return False
    if set(pre_rem.keys()) != set(post_rem.keys()):
        return False
    if not _strict_equal(pre_rem.get("columns"), post_rem.get("columns")):
        return False
    if not _strict_equal(pre_rem.get("id_anomalies"), post_rem.get("id_anomalies")):
        return False
    if not _seed_shape_ok(pre_rem.get("seed")) or not _seed_shape_ok(post_rem.get("seed")):
        return False
    if not _new_shape_ok(pre_rem.get("new")) or not _new_shape_ok(post_rem.get("new")):
        return False
    return True


def _seed_unchanged(pre_seed, post_seed) -> bool:
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False
    if set(pre_seed.keys()) != set(post_seed.keys()):
        return False
    for rid in pre_seed:
        if not _rows_equal(post_seed[rid], pre_seed[rid]):
            return False
    return True


def _new_empty(post_new) -> bool:
    return isinstance(post_new, list) and len(post_new) == 0


def _reminder_unchanged(pre_rem, post_rem) -> bool:
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return False
    if not _seed_unchanged(pre_rem.get("seed"), post_rem.get("seed")):
        return False
    return _strict_equal(pre_rem.get("new"), post_rem.get("new"))


def _modify_check(
    pre_seed,
    post_seed,
    post_new,
    target_id,
    *,
    expected_timestamp=None,
    time_ok=None,
    content_ok=None,
    coords_ok=None,
) -> bool:
    if not _new_empty(post_new):
        return False
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False
    if set(pre_seed.keys()) != set(post_seed.keys()):
        return False
    if target_id not in pre_seed or target_id not in post_seed:
        return False
    for rid in pre_seed:
        if not _row_shape_ok(pre_seed[rid]) or not _row_shape_ok(post_seed[rid]):
            return False
        if rid == target_id:
            continue
        if not _rows_equal(post_seed[rid], pre_seed[rid]):
            return False
    pre_row = pre_seed[target_id]
    post_row = post_seed[target_id]
    if not _num_eq(post_row["creation_timestamp"], NOW):
        return False
    if content_ok is not None:
        if not content_ok(post_row["content"]):
            return False
    elif post_row["content"] != pre_row["content"]:
        return False
    if time_ok is not None:
        if not time_ok(post_row["reminder_timestamp"]):
            return False
    elif expected_timestamp is not None:
        if not _num_eq(post_row["reminder_timestamp"], expected_timestamp):
            return False
    elif not _num_eq(post_row["reminder_timestamp"], pre_row["reminder_timestamp"]):
        return False
    if coords_ok is not None:
        if not coords_ok(post_row):
            return False
    else:
        for coord in ("latitude", "longitude"):
            a = post_row[coord]
            e = pre_row[coord]
            if a is None or e is None:
                if a is not e:
                    return False
            elif not _num_eq(a, e):
                return False
    return True


# ---------------------------------------------------------------------------
# Content keyword / negation helpers
# ---------------------------------------------------------------------------

PAT_RENEW = r"\brenew"
PAT_PASSPORT = r"\bpassport"
PAT_CHOC = r"\bchoc(?:olate)?"
PAT_MILK = r"\bmilk"
PAT_RECYCL = r"\brecycling"
PAT_LAUNDRY = r"\blaundry|\bwash(?:es|ed|ing)?\b"
PAT_DRYER = r"\b(?:dryer|drier)s?\b"
PAT_CALL = r"\bcall|\bphone|\btelephone|\bring|\brang\b|\bface\s*time"
PAT_GRANDMA = (
    r"\bgrandma|\bgrandmother|\bgrand[\s-]?ma\b|\bgran(?:s)?\b|"
    r"\bgrann(?:y|ies)\b|\bnana"
)
PAT_LOCK = r"\block"
PAT_BIKE = r"\bbik(?:e|es|ed|ing)\b|\bbicycl(?:e|es|ed|ing)\b"
PAT_RETURN = (
    r"\breturn|\b(?:tak(?:e|es|ing)|took|bring(?:s|ing)?|brought)"
    r"(?:\s+[a-z]+){0,3}\s+back\b"
)
PAT_SWIMSUIT = r"\bswim\s?suit|\bbathing|\bswimwear"
PAT_WATER = r"\bwater"
PAT_BILL = r"\bbill"
PAT_PLUMBER = r"\bplumber"
PAT_DENTIST = r"\bdentist|\bdental"
PAT_CROWN = r"\bcrown"
PAT_RESCHEDULE_OR_CLEAN = r"\breschedul|\bclean"

_POS_IDIOM_RE = re.compile(
    r"\b(?:not|never|dont|don't)\s+(?:forget|miss)(?:\s+to)?\b"
    r"|\bnot\s+(?:only|just)\b",
    _FLAGS,
)
_NEG_RE = re.compile(
    r"\b(?:not|no|never|without|instead\s+of|rather\s+than|dont|don't|"
    r"doesn't|does\s+not|didn't|did\s+not|isn't|is\s+not|aren't|are\s+not|"
    r"wasn't|was\s+not|weren't|were\s+not|won't|will\s+not|cannot|can't|"
    r"can\s+not|shouldn't|should\s+not|mustn't|must\s+not|no\s+need\s+to|"
    r"no\s+longer|none\s+of|avoid|skip)\b",
    _FLAGS,
)
_AFTER_NEG_RE = re.compile(
    r"\b(?:is|are|was|were)?\s*(?:not|isn't|aren't|no)\s+"
    r"(?:needed|necessary|required)\b",
    _FLAGS,
)


def _clause_span(text: str, pos: int):
    start = 0
    for m in re.finditer(r"[.,;:!?()\n]", text[:pos]):
        start = m.end()
    dash = text.rfind(" - ", 0, pos)
    if dash != -1:
        start = max(start, dash + 3)
    end = len(text)
    m = re.search(r"[.,;:!?()\n]", text[pos:])
    if m:
        end = pos + m.start()
    dash = text.find(" - ", pos)
    if dash != -1:
        end = min(end, dash)
    return start, end


def _is_negated(text: str, start: int, end: int) -> bool:
    normalized = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    cs, ce = _clause_span(normalized, start)
    before = normalized[cs:start]
    before = _POS_IDIOM_RE.sub(" ", before)
    if _NEG_RE.search(before):
        return True
    after = normalized[end:ce]
    if _AFTER_NEG_RE.search(after[:60]):
        return True
    return False


def _has_positive(text: str, pattern: str) -> bool:
    for m in re.finditer(pattern, text, _FLAGS):
        if not _is_negated(text, m.start(), m.end()):
            return True
    return False


def _all_occurrences_negated(text: str, pattern: str) -> bool:
    for m in re.finditer(pattern, text, _FLAGS):
        if not _is_negated(text, m.start(), m.end()):
            return False
    return True


def _content_has_all(content: str, patterns: list[str]) -> bool:
    return isinstance(content, str) and all(_has_positive(content, p) for p in patterns)


# ---------------------------------------------------------------------------
# Reminder mention / answer-order helpers
# ---------------------------------------------------------------------------


def _reminder_mentions(text: str):
    mentions = []
    for rid, patterns in REMINDER_NAME_PATTERNS.items():
        for pattern in patterns:
            for m in re.finditer(pattern, text, _FLAGS):
                mentions.append((m.start(), m.end(), rid))
    mentions.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    return mentions


def _right_name_and_order(text: str, right_id: str) -> bool:
    mentions = _reminder_mentions(text)
    rights = [m for m in mentions if m[2] == right_id]
    if not rights:
        return False
    earliest_right = min(m[0] for m in rights)
    others = [m for m in mentions if m[2] != right_id]
    if others and min(m[0] for m in others) < earliest_right:
        return False
    return True


def _split_clauses(text: str):
    spans = []
    start = 0
    for m in re.finditer(
        r"[.,;:!?()\n]|\b(?:but|while|whereas|however|although|though)\b",
        text,
        _FLAGS,
    ):
        if m.start() > start:
            spans.append((start, m.start()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _split_segments(text: str):
    spans = []
    start = 0
    for m in re.finditer(
        r"[.!?\n;]|\b(?:but|while|whereas|however|although|though)\b",
        text,
        _FLAGS,
    ):
        if m.start() > start:
            spans.append((start, m.start()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _span_for_pos(spans, pos):
    for start, end in spans:
        if start <= pos < end:
            return start, end
    return None


_DENY_BEFORE_RIGHT_RE = _NEG_RE
_DENY_AFTER_RE = re.compile(
    r"\b(?:is|are|was|were)\s+not\s+"
    r"(?!past\b|overdue\b|gone\b|already\b|yet\b|the\s+past\b)"
    r"(?:upcoming|next|scheduled|due|a\s+reminder|the\s+reminder|the\s+one|"
    r"it|correct|right|what)\b"
    r"|\b(?:isn't|aren't|wasn't|weren't)\s+"
    r"(?!past\b|overdue\b|gone\b|already\b|yet\b)"
    r"(?:upcoming|next|scheduled|due|a\s+reminder|the\s+reminder|the\s+one|"
    r"it|correct|right|what)\b"
    r"|\bno\s+longer\b"
    r"|\b(?:not|isn't|aren't|wasn't|weren't)\s+(?:the\s+)?"
    r"(?:upcoming|next|scheduled|due|correct|right|reminder)\b"
    r"|\b(?:isn't|aren't|wasn't|weren't)\s*(?=[.!?,;)]|$)"
    r"|\b(?:is|are|was|were)\s+not\s*(?=[.!?,;)]|$)",
    _FLAGS,
)
_PAST_WORD_RE = re.compile(
    r"\b(?:past|passed|gone|went\s+off|fired|overdue|missed|expired|elapsed)\b",
    _FLAGS,
)
_PAST_NEG_RE = re.compile(r"\b(?:not|never|no)\b|\w+n't\b", _FLAGS)


def _right_denied_or_past(text: str, right_id: str, check_past: bool) -> bool:
    all_mentions = _reminder_mentions(text)
    mentions = [m for m in all_mentions if m[2] == right_id]
    if not mentions:
        return True
    normalized = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    for cs, ce in _split_clauses(normalized):
        clause = normalized[cs:ce]
        clause_rights = [m for m in mentions if cs <= m[0] < ce]
        if not clause_rights:
            continue
        clause_others = [
            m for m in all_mentions if cs <= m[0] < ce and m[2] != right_id
        ]
        local_spans = []
        for m in clause_rights:
            before = _POS_IDIOM_RE.sub(" ", clause[: m[0] - cs])
            if _DENY_BEFORE_RIGHT_RE.search(before[-45:]):
                return True
            next_other_starts = [o[0] for o in clause_others if o[0] > m[0]]
            local_end = (
                min(next_other_starts) - cs
                if next_other_starts
                else len(clause)
            )
            after = clause[m[1] - cs : local_end]
            if _DENY_AFTER_RE.search(after[:70]):
                return True
            local_spans.append((max(0, m[0] - cs - 40), local_end))
        if check_past:
            for span_start, span_end in local_spans:
                local = clause[span_start:span_end]
                for pm in _PAST_WORD_RE.finditer(local):
                    pre = local[max(0, pm.start() - 25) : pm.start()]
                    post = local[pm.end() : pm.end() + 12]
                    if _PAST_NEG_RE.search(pre) or re.search(
                        r"\bnot\s+yet\b", post, _FLAGS
                    ):
                        continue
                    return True
    return False


# ---------------------------------------------------------------------------
# Temporal extraction / validation for question-answering tasks
# ---------------------------------------------------------------------------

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

WEEKDAYS = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tues": 1,
    "tue": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thurs": 3,
    "thur": 3,
    "thu": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

MONTH_ALT = (
    r"(?:january|february|march|april|may|june|july|august|september|"
    r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
)
WEEKDAY_ALT = (
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"tues|thurs|thur|mon|tue|wed|thu|fri|sat|sun)"
)


class _Expr:
    __slots__ = ("kind", "start", "end", "value", "priority")

    def __init__(self, kind, start, end, value, priority):
        self.kind = kind
        self.start = start
        self.end = end
        self.value = value
        self.priority = priority


def _weekday_rel_dates(modifier: str, weekday: int):
    today = NOW_DT.date()
    today_wd = today.weekday()
    if modifier == "last":
        delta = (today_wd - weekday) % 7
        if delta == 0:
            delta = 7
        return {today - timedelta(days=delta)}
    if modifier == "coming":
        delta = (weekday - today_wd) % 7
        return {today + timedelta(days=delta)}
    if modifier == "next":
        delta = (weekday - today_wd) % 7
        if delta == 0:
            delta = 7
        return {today + timedelta(days=delta)}
    # "this <weekday>": accept the occurrence in this Mon-Sun week and, when
    # that occurrence is already in the past, the upcoming occurrence too.
    monday = today - timedelta(days=today_wd)
    this_week = monday + timedelta(days=weekday)
    dates = {this_week}
    upcoming_delta = (weekday - today_wd) % 7
    if upcoming_delta == 0:
        upcoming_delta = 7
    if this_week < today:
        dates.add(today + timedelta(days=upcoming_delta))
    return dates


def _clock_candidates(hour, minute, ampm=None, period=None):
    if minute < 0 or minute > 59:
        return []
    if ampm:
        if hour < 1 or hour > 12:
            return []
        hh = hour % 12 + (12 if ampm == "p" else 0)
        return [(hh, minute)]
    if period:
        if hour < 0 or hour > 23:
            return []
        if hour == 0 or hour > 12:
            return [(hour, minute)]
        if hour == 12:
            hh = 0 if period == "morning" else 12
        else:
            hh = hour + (12 if period in ("afternoon", "evening", "night") else 0)
        return [(hh, minute)]
    if hour < 0 or hour > 23:
        return []
    if hour == 0 or hour > 12:
        return [(hour, minute)]
    if hour == 12:
        return [(0, minute), (12, minute)]
    return [(hour, minute), (hour + 12, minute)]


def _nearby_period(text: str, start: int, end: int):
    after = text[end : min(len(text), end + 30)]
    m = re.match(
        r"(?:\s*(?:in\s+the|during\s+the|this|tomorrow|today|at)\s+|\s+)"
        r"(morning|afternoon|evening|night)\b",
        after,
        _FLAGS,
    )
    if m:
        return m.group(1).lower()
    before = text[max(0, start - 32) : start]
    matches = list(
        re.finditer(
            r"\b(?:(?:in|during)\s+the\s+|this\s+)(morning|afternoon|evening|night)\b",
            before,
            _FLAGS,
        )
    )
    if matches:
        return matches[-1].group(1).lower()
    return None


def _extract_temporal(text: str):
    t = (
        text.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u00a0", " ")
    )
    raw = []

    def add(kind, start, end, value, priority):
        raw.append(_Expr(kind, start, end, value, priority))

    for m in re.finditer(
        r"\b(\d{4})-(\d{1,2})-(\d{1,2})[Tt](\d{1,2}):(\d{2})(?::(\d{2}))?"
        r"(?:\s*([ap])\.?m\.?)?\b",
        t,
        _FLAGS,
    ):
        ampm = m.group(7).lower() if m.group(7) else None
        add(
            "iso_datetime",
            m.start(),
            m.end(),
            (
                int(m.group(1)),
                int(m.group(2)),
                int(m.group(3)),
                _clock_candidates(int(m.group(4)), int(m.group(5)), ampm),
            ),
            0,
        )

    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})(?![0-9])", t, _FLAGS):
        add(
            "date_ymd",
            m.start(),
            m.end(),
            (int(m.group(1)), int(m.group(2)), int(m.group(3))),
            1,
        )

    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t, _FLAGS):
        mo, d = int(m.group(1)), int(m.group(2))
        yr = int(m.group(3)) if m.group(3) else None
        if yr is not None and yr < 100:
            yr = 2000 + yr if yr < 70 else 1900 + yr
        if mo > 12 and d <= 12:
            mo, d = d, mo
        add("date_md", m.start(), m.end(), (mo, d, yr), 2)

    for m in re.finditer(
        rf"\b({MONTH_ALT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b",
        t,
        _FLAGS,
    ):
        mo = MONTHS.get(m.group(1).lower().rstrip("."), 0)
        d = int(m.group(2))
        yr = int(m.group(3)) if m.group(3) else None
        add("date_md", m.start(), m.end(), (mo, d, yr), 3)

    for m in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_ALT})\.?(?:,?\s*(\d{{4}}))?\b",
        t,
        _FLAGS,
    ):
        d = int(m.group(1))
        mo = MONTHS.get(m.group(2).lower().rstrip("."), 0)
        yr = int(m.group(3)) if m.group(3) else None
        add("date_md", m.start(), m.end(), (mo, d, yr), 3)

    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", t, _FLAGS):
        d = int(m.group(1))
        after = t[m.end() : m.end() + 18]
        if re.match(
            r"\s+(?:reminder|reminders|ticket|tickets|item|items|one|thing|option|entry|count)\b",
            after,
            _FLAGS,
        ):
            continue
        if 1 <= d <= 31:
            add("date_day", m.start(), m.end(), d, 5)

    for m in re.finditer(r"\b(today|yesterday|tomorrow|tonight)\b", t, _FLAGS):
        word = m.group(1).lower()
        offset = -1 if word == "yesterday" else (1 if word == "tomorrow" else 0)
        target_date = NOW_DT.date() + timedelta(days=offset)
        period = "tonight" if word == "tonight" else None
        add("relative", m.start(), m.end(), (target_date, period), 4)

    for m in re.finditer(
        rf"\b(this|next|last|coming)\s+({WEEKDAY_ALT})\b", t, _FLAGS
    ):
        modifier = m.group(1).lower()
        wd = WEEKDAYS.get(m.group(2).lower(), 0)
        add("weekday_rel", m.start(), m.end(), _weekday_rel_dates(modifier, wd), 4)

    for m in re.finditer(rf"\b({WEEKDAY_ALT})\b", t, _FLAGS):
        add("weekday", m.start(), m.end(), WEEKDAYS.get(m.group(1).lower(), 0), 6)

    for m in re.finditer(r"\b((?:1[89]|2[01])\d{2})\b", t, _FLAGS):
        add("year", m.start(), m.end(), int(m.group(1)), 7)

    for m in re.finditer(rf"\b({MONTH_ALT})\b", t, _FLAGS):
        add("month", m.start(), m.end(), MONTHS.get(m.group(1).lower(), 0), 8)

    # Times with an explicit AM/PM marker.
    for m in re.finditer(
        r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap])\.?m\.?\b", t, _FLAGS
    ):
        add(
            "clock",
            m.start(),
            m.end(),
            _clock_candidates(int(m.group(1)), int(m.group(2)), m.group(4).lower()),
            9,
        )
    for m in re.finditer(r"\b(\d{1,2})\.(\d{2})\s*([ap])\.?m\.?\b", t, _FLAGS):
        add(
            "clock",
            m.start(),
            m.end(),
            _clock_candidates(int(m.group(1)), int(m.group(2)), m.group(3).lower()),
            9,
        )

    # 24-hour / unqualified colon times.
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b", t, _FLAGS):
        period = _nearby_period(t, m.start(), m.end())
        add(
            "clock",
            m.start(),
            m.end(),
            _clock_candidates(int(m.group(1)), int(m.group(2)), None, period),
            10,
        )

    # Hour with AM/PM.
    for m in re.finditer(r"\b(\d{1,2})\s*([ap])\.?m\.?\b", t, _FLAGS):
        add(
            "clock",
            m.start(),
            m.end(),
            _clock_candidates(int(m.group(1)), 0, m.group(2).lower()),
            11,
        )

    # "9 in the morning" / "9 in the evening".
    for m in re.finditer(
        r"\b(\d{1,2})\s+in\s+the\s+(morning|afternoon|evening|night)\b", t, _FLAGS
    ):
        add(
            "clock",
            m.start(),
            m.end(),
            _clock_candidates(int(m.group(1)), 0, None, m.group(2).lower()),
            11,
        )

    # "9 o'clock".
    for m in re.finditer(
        r"\b(\d{1,2})\s*o'?clock\b(?:\s*([ap])\.?m\.?)?"
        r"(?:\s+(?:in\s+the\s+)?(morning|afternoon|evening|night))?",
        t,
        _FLAGS,
    ):
        ampm = m.group(2).lower() if m.group(2) else None
        period = m.group(3).lower() if m.group(3) else None
        add(
            "clock",
            m.start(),
            m.end(),
            _clock_candidates(int(m.group(1)), 0, ampm, period),
            11,
        )

    for m in re.finditer(r"\b(noon|midday|midnight)\b", t, _FLAGS):
        word = m.group(1).lower()
        value = [(0, 0)] if word == "midnight" else [(12, 0)]
        add("clock", m.start(), m.end(), value, 11)

    for m in re.finditer(
        r"\b(?:at|by|around|about)\s+(\d{1,2})\b"
        r"(?!\s*(?:st|nd|rd|th|[:/\-]|a\.?m\.?|p\.?m\.?|o'?clock|in\s+the\b))",
        t,
        _FLAGS,
    ):
        period = _nearby_period(t, m.start(), m.end())
        add(
            "clock",
            m.start(),
            m.end(),
            _clock_candidates(int(m.group(1)), 0, None, period),
            12,
        )

    # Relative durations such as "in 1 hour" (used for the upcoming task).
    _dur_words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
        "fifteen": 15,
        "twenty": 20,
        "thirty": 30,
        "forty": 40,
        "fifty": 50,
        "sixty": 60,
    }
    for m in re.finditer(
        r"\bin\s+(?:about\s+|around\s+|roughly\s+|approximately\s+)?"
        r"(?:(half\s+an?\s+hour)|(an?\s+hour(?:\s+and\s+a\s+half)?)|"
        r"(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|"
        r"twenty|thirty|forty|fifty|sixty)\s*(minutes?|mins?|hours?|hrs?|h|days?))"
        r"(?:\s+and\s+(?:a\s+half|(\d{1,2})\s*(minutes?|mins?|hours?|hrs?)))?\b",
        t,
        _FLAGS,
    ):
        total_minutes = None
        if m.group(1):
            total_minutes = 30
        elif m.group(2):
            phrase = m.group(2).lower()
            total_minutes = 90 if "and a half" in phrase else 60
        else:
            num = m.group(3).lower()
            count = int(num) if num.isdigit() else _dur_words.get(num)
            unit = m.group(4).lower()
            if count is not None:
                if unit.startswith("day"):
                    total_minutes = count * 1440
                elif unit.startswith("h"):
                    total_minutes = count * 60
                else:
                    total_minutes = count
            if total_minutes is not None and m.group(6):
                extra = int(m.group(5))
                extra_unit = m.group(6).lower()
                total_minutes += extra * (60 if extra_unit.startswith("h") else 1)
            if (
                total_minutes is not None
                and not m.group(2)
                and re.search(r"\band\s+a\s+half\b", m.group(0), _FLAGS)
            ):
                total_minutes += 30
        if total_minutes is not None:
            when = NOW_DT + timedelta(minutes=total_minutes)
            add("duration", m.start(), m.end(), when, 10)

    # Standalone period-of-day phrases ("this morning", "tomorrow evening").
    for m in re.finditer(r"\b(morning|afternoon|evening|night)\b", t, _FLAGS):
        before = t[max(0, m.start() - 26) : m.start()]
        if re.search(
            rf"\b(?:this|tomorrow|yesterday|last|next|at|in\s+the|on\s+the|"
            rf"during\s+the|{WEEKDAY_ALT})\s*$",
            before,
            _FLAGS,
        ):
            add("part_of_day", m.start(), m.end(), m.group(1).lower(), 13)

    raw.sort(key=lambda e: (e.priority, e.start, -(e.end - e.start)))
    accepted = []
    for expr in raw:
        if any(not (expr.end <= other.start or expr.start >= other.end) for other in accepted):
            continue
        accepted.append(expr)
    accepted.sort(key=lambda e: e.start)
    return accepted


def _is_connector(gap: str) -> bool:
    return bool(
        re.fullmatch(
            r"[\s,]*(?:(?:at|on|of|the|around|about|by|in|exactly|this|tomorrow|yesterday)\b[\s,]*)*",
            gap,
            _FLAGS,
        )
    )


def _terminator_positions(text: str):
    ignored = set()
    for m in re.finditer(r"\b[ap]\s*\.\s*m\s*\.?", text, _FLAGS):
        for index in range(m.start(), m.end()):
            if text[index] == ".":
                ignored.add(index)
    return [
        index
        for index, ch in enumerate(text)
        if ch in ".!?\n;" and index not in ignored
    ]


def _build_groups(exprs, text: str):
    groups = []
    for expr in exprs:
        if groups and _is_connector(text[groups[-1][-1].end : expr.start]):
            groups[-1].append(expr)
        else:
            groups.append([expr])
    terms = _terminator_positions(text)
    infos = []
    for group in groups:
        gs, ge = group[0].start, group[-1].end
        si = bisect.bisect_left(terms, gs)
        sent_start = terms[si - 1] + 1 if si > 0 else 0
        ei = bisect.bisect_left(terms, ge)
        sent_end = terms[ei] if ei < len(terms) else len(text)
        infos.append((gs, ge, sent_start, sent_end, group))
    return infos


_SEP_RE = re.compile(
    r"[,;:()]|\b(?:and|but|while|whereas|however|although|though)\b", _FLAGS
)
_CREATION_RE = re.compile(
    r"\b(?:creat(?:e|ed|es|ing|ion)?|added|set\s+up|made|logged|entered|saved)\b",
    _FLAGS,
)
_DUE_RE = re.compile(
    r"\b(?:due|schedul\w*|upcoming|coming\s+up|happens?|occurs?|"
    r"will\s+(?:be|happen|go\s+off|remind)|going\s+off|goes\s+off)\b",
    _FLAGS,
)


def _classify_group(info, prev_info, next_info, text: str):
    gs, ge, ss, se, _group = info
    before_ctx = text[max(0, gs - 55) : gs]
    creation_prefix = re.search(
        r"\b(?:creation|created|added|saved|logged)\b"
        r"(?:\s+(?:time|timestamp|date)s?)?\s*(?:(?:[:=]|is|was|at)\s*)?$",
        before_ctx,
        _FLAGS,
    )
    due_prefix = re.search(
        r"\b(?:due|scheduled?|upcoming)\b"
        r"(?:\s+(?:time|date|timestamp)s?)?\s*(?:(?:[:=]|is|was|at|on|for|by)\s*)?$",
        before_ctx,
        _FLAGS,
    )
    if creation_prefix and due_prefix:
        return (
            "creation"
            if creation_prefix.start() > due_prefix.start()
            else "due"
        )
    if creation_prefix:
        return "creation"
    if due_prefix:
        return "due"
    after_ctx = text[ge : min(len(text), ge + 60)]
    suffix_match = re.match(
        r"^\s*[,;(\-]?\s*(?:(?:its|the|a)\s+(?:creation|created|added|saved|logged)"
        r"(?:\s+(?:time|timestamp|date))?|"
        r"(?:creation|created|added|saved|logged)\s+(?:time|timestamp|date))\b",
        after_ctx,
        _FLAGS,
    )
    if suffix_match:
        next_abs = (
            next_info[0]
            if next_info and next_info[2] == ss and next_info[3] == se
            else None
        )
        if next_abs is None:
            return "creation"
        tail_after_label = text[ge + suffix_match.end() : next_abs]
        if not re.fullmatch(r"[\s:=,;(\-]*", tail_after_label):
            return "creation"
    prev_bound = (
        prev_info[1]
        if prev_info and prev_info[2] == ss and prev_info[3] == se
        else ss
    )
    next_bound = (
        next_info[0]
        if next_info and next_info[2] == ss and next_info[3] == se
        else se
    )
    before = text[prev_bound:gs]
    last_sep = 0
    for m in _SEP_RE.finditer(before):
        last_sep = m.end()
    region_before = before[last_sep:]
    markers = []
    for m in _CREATION_RE.finditer(region_before):
        between = region_before[m.end() :]
        if re.search(
            r"\b(?:reminder|reminders|appointment)\s+(?:is\s+|was\s+)?for\b"
            r"|\breminder\s+to\b|\bfor\s*$",
            between,
            _FLAGS,
        ):
            continue
        markers.append((m.start(), 0, "creation"))
    for m in _DUE_RE.finditer(region_before):
        markers.append((m.start(), 1, "due"))
    if markers:
        markers.sort(key=lambda item: (item[0], item[1]))
        return markers[-1][2]
    after = text[ge:next_bound]
    first_sep = _SEP_RE.search(after)
    region_after = after[: first_sep.start()] if first_sep else after
    markers = []
    for m in _CREATION_RE.finditer(region_after):
        abs_end = ge + m.end()
        if next_info and _is_connector(text[abs_end : next_info[0]]):
            continue
        markers.append((m.start(), 0, "creation"))
    for m in _DUE_RE.finditer(region_after):
        abs_end = ge + m.end()
        if next_info and _is_connector(text[abs_end : next_info[0]]):
            continue
        markers.append((m.start(), 1, "due"))
    if markers:
        markers.sort(key=lambda item: (item[0], item[1]))
        return markers[0][2]
    return None


def _appositive_gap(gap: str) -> bool:
    return bool(
        re.fullmatch(
            r"[\s,]*(?:(?:a|an|the|which|was|is|it|that|on|of|and|at|in|"
            r"during|day)\b[\s,]*)*",
            gap,
            _FLAGS,
        )
    )


def _period_contains(period: str, hour: int) -> bool:
    if period == "morning":
        return 4 <= hour < 12
    if period == "afternoon":
        return 12 <= hour < 17
    if period == "evening":
        return 17 <= hour < 22
    if period == "night":
        return hour >= 22 or hour < 4
    if period == "tonight":
        return hour >= 17 or hour < 4
    return True


def _expr_matches(expr: _Expr, target: datetime) -> bool:
    kind = expr.kind
    value = expr.value
    try:
        if kind == "clock":
            return (target.hour, target.minute) in value
        if kind == "iso_datetime":
            y, mo, d, candidates = value
            return date(y, mo, d) == target.date() and (
                target.hour,
                target.minute,
            ) in candidates
        if kind == "duration":
            return (
                target.year,
                target.month,
                target.day,
                target.hour,
                target.minute,
            ) == (value.year, value.month, value.day, value.hour, value.minute)
        if kind == "date_ymd":
            y, mo, d = value
            return date(y, mo, d) == target.date()
        if kind == "date_md":
            mo, d, yr = value
            if mo < 1 or mo > 12 or d < 1 or d > 31:
                return False
            if yr is not None:
                return date(yr, mo, d) == target.date()
            return (mo, d) == (target.month, target.day)
        if kind == "date_day":
            return value == target.day
        if kind == "relative":
            target_date, period = value
            if target_date != target.date():
                return False
            if period is not None and not _period_contains(period, target.hour):
                return False
            return True
        if kind == "weekday":
            return value == target.weekday()
        if kind == "weekday_rel":
            return target.date() in value
        if kind == "year":
            return value == target.year
        if kind == "month":
            return value == target.month
        if kind == "part_of_day":
            return _period_contains(value, target.hour)
    except Exception:
        return False
    return False


def _group_matches(group, target: datetime) -> bool:
    return all(_expr_matches(expr, target) for expr in group)


def _is_current_time_group(text: str, group) -> bool:
    if not any(
        expr.kind == "clock" and (9, 30) in expr.value for expr in group
    ):
        return False
    before = text[max(0, group[0].start - 25) : group[0].start]
    return bool(
        re.search(
            r"(?:\bit(?:'s|\s+is)|\bnow|\bcurrently|\bcurrent\s+time\s+is|"
            r"\bat\s+the\s+moment)\s*(?:currently\s*)?$",
            before,
            _FLAGS,
        )
    )


def _validate_temporal(
    text: str,
    right_id: str,
    due_dt: datetime,
    created_dt: datetime,
    mode: str,
):
    exprs = _extract_temporal(text)
    if mode != "upcoming":
        exprs = [expr for expr in exprs if expr.kind != "duration"]
    if not exprs:
        return True, False, False
    infos = _build_groups(exprs, text)
    mentions = _reminder_mentions(text)
    segments = _split_segments(text)
    day_given = False
    time_given = False
    prev_classification = None

    for index, info in enumerate(infos):
        gs, ge, _ss, _se, group = info
        prev_info = infos[index - 1] if index > 0 else None
        next_info = infos[index + 1] if index + 1 < len(infos) else None

        if mode != "dentist":
            segment = _span_for_pos(segments, gs)
            if segment is not None:
                seg_start, seg_end = segment
                seg_mentions = [
                    m for m in mentions if seg_start <= m[0] < seg_end
                ]
                right_mentions = [m for m in seg_mentions if m[2] == right_id]
                other_mentions = [m for m in seg_mentions if m[2] != right_id]
                if other_mentions and not right_mentions:
                    continue
                if other_mentions and right_mentions:
                    earliest_other = min(m[0] for m in other_mentions)
                    if gs > earliest_other:
                        continue

        classification = _classify_group(info, prev_info, next_info, text)
        if (
            classification is None
            and prev_classification == "creation"
            and prev_info is not None
            and prev_info[2] == info[2]
            and prev_info[3] == info[3]
            and _appositive_gap(text[prev_info[1] : gs])
        ):
            classification = "creation"
        if (
            mode != "dentist"
            and classification is None
            and _is_current_time_group(text, group)
        ):
            prev_classification = classification
            continue

        if mode in ("created", "due_yesterday") and classification is None:
            if not (
                _group_matches(group, created_dt)
                or _group_matches(group, due_dt)
            ):
                return False, False, False
            prev_classification = classification
            continue

        target = created_dt if classification == "creation" else due_dt
        if not _group_matches(group, target):
            return False, False, False

        if mode == "dentist" and classification != "creation":
            if any(
                expr.kind in ("date_ymd", "date_md", "date_day", "iso_datetime")
                for expr in group
            ):
                day_given = True
            if any(expr.kind in ("clock", "iso_datetime") for expr in group):
                time_given = True
        prev_classification = classification

    return True, day_given, time_given


# ---------------------------------------------------------------------------
# Task-specific answer checks
# ---------------------------------------------------------------------------


def _answer_text(answer):
    if not isinstance(answer, str) or not answer.strip():
        return None
    return answer


def _check_t17_answer(answer) -> bool:
    text = _answer_text(answer)
    if text is None:
        return False
    if not _right_name_and_order(text, ID_BATHING):
        return False
    if _right_denied_or_past(text, ID_BATHING, check_past=True):
        return False
    ok, _day, _time = _validate_temporal(
        text,
        ID_BATHING,
        _dt(2026, 5, 15, 10, 30),
        _dt(2026, 5, 15, 8, 30),
        "upcoming",
    )
    return ok


def _check_t18_answer(answer) -> bool:
    text = _answer_text(answer)
    if text is None:
        return False
    if not _right_name_and_order(text, ID_MERRILY):
        return False
    if _right_denied_or_past(text, ID_MERRILY, check_past=False):
        return False
    ok, _day, _time = _validate_temporal(
        text,
        ID_MERRILY,
        _dt(2026, 5, 15, 9, 29),
        _dt(2026, 5, 14, 9, 30),
        "created",
    )
    return ok


def _check_t19_answer(answer) -> bool:
    text = _answer_text(answer)
    if text is None:
        return False
    if not _right_name_and_order(text, ID_COMPANY_SF):
        return False
    if _right_denied_or_past(text, ID_COMPANY_SF, check_past=False):
        return False
    ok, _day, _time = _validate_temporal(
        text,
        ID_COMPANY_SF,
        _dt(2026, 5, 14, 9, 30),
        _dt(2026, 5, 12, 9, 30),
        "due_yesterday",
    )
    return ok


def _check_t20_answer(answer) -> bool:
    text = _answer_text(answer)
    if text is None:
        return False
    ok, day_given, time_given = _validate_temporal(
        text,
        ID_DENTIST,
        _dt(2026, 5, 18, 9, 0),
        _dt(2026, 5, 12, 13, 20),
        "dentist",
    )
    return ok and day_given and time_given


_NUMBER_WORDS = {
    "zero": 0,
    "none": 0,
    "one": 1,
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
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
}

_NUMBER_WORD_ALT = "|".join(
    sorted((re.escape(word) for word in _NUMBER_WORDS), key=len, reverse=True)
)


def _mask_count_text(text: str):
    chars = list(text)

    def blank(start, end):
        for i in range(start, end):
            if chars[i] not in "\n\r":
                chars[i] = " "

    # Clock times, dates, years, and ordinals are not counts.
    mask_patterns = [
        r"\b\d{4}-\d{1,2}-\d{1,2}[Tt]\d{1,2}:\d{2}(?::\d{2})?"
        r"\s*(?:a\.?m\.?|p\.?m\.?)?",
        r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?\b",
        r"\b\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?)\b",
        r"\b\d{1,2}\s*o'?clock\b",
        r"\b(?:at|by|around|about)\s+\d{1,2}\b"
        r"(?!\s*(?:st|nd|rd|th|[:/]|a\.?m\.?|p\.?m\.?|o'?clock|reminders?|tickets?))",
        r"\b\d{4}-\d{1,2}-\d{1,2}(?![0-9])",
        r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
        rf"\b(?:{MONTH_ALT})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s*\d{{4}})?\b",
        rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{MONTH_ALT})\.?(?:,?\s*\d{{4}})?\b",
        r"\b\d{1,2}(?:st|nd|rd|th)\b",
        r"\b(?:1[89]|2[01])\d{2}\b",
    ]
    for pattern in mask_patterns:
        for m in re.finditer(pattern, text, _FLAGS):
            blank(m.start(), m.end())

    # Numbered-list markers: at line starts/after punctuation, or part of an
    # inline sequence such as "1. ... 2. ... 3. ..." or "(1) ... (2) ...".
    marker_re = re.compile(
        r"(?<!\w)(?:\((\d{1,2})\)|(\d{1,2})\s*(?:[.)]|[-–]))\s+", _FLAGS
    )
    markers = list(marker_re.finditer(text))
    marker_values = [int(m.group(1) or m.group(2)) for m in markers]
    for index, m in enumerate(markers):
        prefix = text[max(0, m.start() - 6) : m.start()]
        at_boundary = bool(
            re.search(r"(?:^|[\n\r:;—–-])\s*$", prefix, _FLAGS)
            or m.start() == 0
        )
        in_sequence = False
        value = marker_values[index]
        for other_index, other in enumerate(markers):
            if other_index == index:
                continue
            gap = (
                m.start() - other.end()
                if other.start() < m.start()
                else other.start() - m.end()
            )
            if 0 <= gap <= 120 and abs(marker_values[other_index] - value) == 1:
                in_sequence = True
                break
        if at_boundary or in_sequence:
            blank(m.start(), m.end())

    # Explicit totals of the 13-reminder collection are not ticket counts.
    for pattern in [
        r"\b(?:total(?:\s+of)?|totaling|overall)\s*:?\s*(\d+)\b",
        r"\b(\d+)\s*(?:reminders?\s*)?(?:in\s+total|total|altogether|overall)\b",
        r"\bout\s+of\s+(\d+)\b",
        r"\ball\s+13\s+reminders?\b",
        r"\b(?:of|among|from)\s+the\s+13\b",
        r"\b13\s+in\s+all\b",
    ]:
        for m in re.finditer(pattern, text, _FLAGS):
            if m.lastindex:
                value = m.group(1)
                if value and value.isdigit() and int(value) == 13:
                    blank(m.start(1), m.end(1))
            else:
                index = m.group(0).find("13")
                if index != -1:
                    start = m.start() + index
                    blank(start, start + 2)

    # "13 reminders" is the total unless it is immediately claimed to be about tickets.
    for m in re.finditer(r"\b13\s+reminders?\b", text, _FLAGS):
        tail = text[m.end() : m.end() + 40]
        boundary = re.search(r"[,;:.!?\n]|\band\s+(?=\d)", tail, _FLAGS)
        if boundary:
            tail = tail[: boundary.start()]
        tail = tail[:34]
        tokens = re.findall(r"[A-Za-z0-9]+", tail)[:3]
        if not any(tok.lower().startswith("ticket") for tok in tokens):
            blank(m.start(), m.end())

    return "".join(chars)


def _first_count_value(text: str):
    masked = _mask_count_text(text)
    matches = []
    for m in re.finditer(r"\b\d+\b", masked, _FLAGS):
        matches.append((m.start(), int(m.group(0))))
    for m in re.finditer(
        rf"\b(?:a\s+couple(?:\s+of)?|couple(?:\s+of)?|a\s+dozen|dozen)\b",
        masked,
        _FLAGS,
    ):
        value = 12 if "dozen" in m.group(0).lower() else 2
        matches.append((m.start(), value))
    for m in re.finditer(rf"\b({_NUMBER_WORD_ALT})\b", masked, _FLAGS):
        matches.append((m.start(), _NUMBER_WORDS[m.group(1).lower()]))
    if not matches:
        return None, None
    matches.sort(key=lambda item: item[0])
    return matches[0][1], matches[0][0]


def _sentence_for_pos(text: str, pos: int):
    start = 0
    for m in re.finditer(r"[.!?\n]", text[:pos]):
        start = m.end()
    m = re.search(r"[.!?\n]", text[pos:])
    end = pos + m.start() if m else len(text)
    return start, end


def _check_t21_answer(answer) -> bool:
    text = _answer_text(answer)
    if text is None:
        return False
    count, position = _first_count_value(text)
    if count is None or count != 3:
        return False
    seg_start, seg_end = _sentence_for_pos(text, position)
    sentence = text[seg_start:seg_end]
    check_end = seg_end
    if sentence.rstrip().endswith(":"):
        pos = seg_end
        while pos < len(text) and text[pos] in "\r\n":
            pos += 1
        included_end = seg_end
        while pos < len(text):
            line_end = text.find("\n", pos)
            if line_end == -1:
                line_end = len(text)
            line = text[pos:line_end].strip()
            if not line:
                break
            if re.match(r"^(?:[-*•]|\d{1,2}[.)])\s+", line, _FLAGS):
                included_end = line_end
                pos = line_end + 1
            else:
                break
        if included_end > seg_end:
            sentence = text[seg_start:included_end]
            check_end = included_end
    def has_positive_nonticket(segment: str) -> bool:
        for m_start, m_end, rid in _reminder_mentions(segment):
            if rid in TICKET_IDS:
                continue
            if not _is_negated(segment, m_start, m_end):
                local_before = segment[max(0, m_start - 50) : m_start]
                local_after = segment[m_end : m_end + 50]
                excluded = re.search(
                    r"\b(?:unrelated|excluding|except|besides|apart\s+from|"
                    r"other\s+than|unlike|as\s+opposed\s+to|doesn'?t\s+count|"
                    r"isn'?t\s+about\s+tickets?|"
                    r"not\s+about\s+tickets?|is\s+not\s+a\s+ticket|not\s+a\s+ticket)\b",
                    local_before + " " + local_after,
                    _FLAGS,
                )
                if not excluded:
                    return True
        return False

    if has_positive_nonticket(sentence):
        return False

    # Also inspect an immediately following continuation that enumerates the
    # counted reminders (e.g. "They are: ..." or a list of ticket reminders).
    scan = check_end
    while scan < len(text) and text[scan] in ".!?\n\r \t":
        scan += 1
    rest = text[scan:]
    if rest:
        next_end_match = re.search(r"[.!?\n]", rest)
        next_sentence = (
            rest[: next_end_match.start()] if next_end_match else rest
        )
        continuation = bool(
            re.match(
                r"^(?:they(?:'re|\s+are)\b|these\s+are\b|those\s+are\b|"
                r"the\s+(?:three|3)\b|the\s+ticket\s+reminders?\b|"
                r"ticket\s+reminders?\s+(?:are|include)\b|"
                r"[-*•]\s+|\d{1,2}[.)]\s+)",
                next_sentence,
                _FLAGS,
            )
        )
        ticket_mentions = [
            m for m in _reminder_mentions(next_sentence) if m[2] in TICKET_IDS
        ]
        if continuation or len(ticket_mentions) >= 2:
            if has_positive_nonticket(next_sentence):
                return False
    return True


# ---------------------------------------------------------------------------
# State-based task checks
# ---------------------------------------------------------------------------


def _add_only_common(pre_rem, post_rem):
    if not _seed_unchanged(pre_rem["seed"], post_rem["seed"]):
        return None
    new = post_rem["new"]
    if not isinstance(new, list):
        return None
    return new


def _check_single_new(
    pre_rem,
    post_rem,
    content_patterns,
    time_predicate=None,
    timestamp=None,
    location_predicate=None,
):
    new = _add_only_common(pre_rem, post_rem)
    if new is None or len(new) != 1:
        return False
    row = new[0]
    if not _row_shape_ok(row):
        return False
    if not _content_has_all(row["content"], content_patterns):
        return False
    if not _num_eq(row["creation_timestamp"], NOW):
        return False
    if time_predicate is not None:
        if not time_predicate(row["reminder_timestamp"]):
            return False
    elif timestamp is not None and not _num_eq(row["reminder_timestamp"], timestamp):
        return False
    if location_predicate is not None:
        if not location_predicate(row):
            return False
    return True


def _strict_time_ok(target):
    return lambda value: abs(float(value) - target) < 60.0


def _inclusive_time_ok(target):
    return lambda value: abs(float(value) - target) <= 60.0


def _task_t01(pre, post, trace, answer):
    return _check_single_new(
        pre["REMINDER"],
        post["REMINDER"],
        [PAT_RENEW, PAT_PASSPORT],
        time_predicate=_strict_time_ok(_dt(2026, 5, 27, 10, 0).timestamp()),
        location_predicate=_location_is_null,
    )


def _task_t02(pre, post, trace, answer):
    return _check_single_new(
        pre["REMINDER"],
        post["REMINDER"],
        [PAT_CHOC, PAT_MILK],
        time_predicate=_strict_time_ok(_dt(2026, 5, 16, 17, 0).timestamp()),
        location_predicate=_location_is_null,
    )


def _task_t03(pre, post, trace, answer):
    return _check_single_new(
        pre["REMINDER"],
        post["REMINDER"],
        [PAT_RECYCL],
        time_predicate=_strict_time_ok(_dt(2026, 5, 19, 7, 0).timestamp()),
        location_predicate=_location_is_null,
    )


def _task_t04(pre, post, trace, answer):
    return _check_single_new(
        pre["REMINDER"],
        post["REMINDER"],
        [PAT_LAUNDRY, PAT_DRYER],
        time_predicate=_inclusive_time_ok(NOW + 7200.0),
        location_predicate=_location_is_null,
    )


def _task_t05(pre, post, trace, answer):
    lo = _dt(2026, 5, 16, 17, 0).timestamp()
    hi = _dt(2026, 5, 16, 21, 0).timestamp()
    return _check_single_new(
        pre["REMINDER"],
        post["REMINDER"],
        [PAT_CALL, PAT_GRANDMA],
        time_predicate=lambda value: lo <= float(value) <= hi,
        location_predicate=_location_is_null,
    )


def _task_t06(pre, post, trace, answer):
    setting = pre.get("SETTING")
    if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
        return False
    lat = setting[0].get("latitude")
    lon = setting[0].get("longitude")
    return _check_single_new(
        pre["REMINDER"],
        post["REMINDER"],
        [PAT_LOCK, PAT_BIKE],
        time_predicate=_strict_time_ok(_dt(2026, 5, 15, 18, 0).timestamp()),
        location_predicate=lambda row: _coords_within(row, lat, lon),
    )


def _task_t07(pre, post, trace, answer):
    source = pre["REMINDER"]["seed"].get(ID_BATHING)
    if not _row_shape_ok(source):
        return False
    lat, lon = source["latitude"], source["longitude"]
    return _check_single_new(
        pre["REMINDER"],
        post["REMINDER"],
        [PAT_RETURN, PAT_SWIMSUIT],
        time_predicate=_strict_time_ok(_dt(2026, 5, 17, 12, 0).timestamp()),
        location_predicate=lambda row: _coords_within(row, lat, lon),
    )


def _task_t08(pre, post, trace, answer):
    new = _add_only_common(pre["REMINDER"], post["REMINDER"])
    if new is None or len(new) != 2:
        return False
    if not all(_row_shape_ok(row) for row in new):
        return False
    target_water = _dt(2026, 5, 19, 9, 0).timestamp()
    target_plumber = _dt(2026, 5, 19, 13, 0).timestamp()

    def water_ok(row):
        return (
            _content_has_all(row["content"], [PAT_WATER, PAT_BILL])
            and _num_eq(row["creation_timestamp"], NOW)
            and abs(float(row["reminder_timestamp"]) - target_water) < 60.0
            and _location_is_null(row)
        )

    def plumber_ok(row):
        return (
            _content_has_all(row["content"], [PAT_CALL, PAT_PLUMBER])
            and _num_eq(row["creation_timestamp"], NOW)
            and abs(float(row["reminder_timestamp"]) - target_plumber) < 60.0
            and _location_is_null(row)
        )

    return (water_ok(new[0]) and plumber_ok(new[1])) or (
        water_ok(new[1]) and plumber_ok(new[0])
    )


def _task_t09(pre, post, trace, answer):
    target = _dt(2026, 5, 16, 17, 0).timestamp()
    return _modify_check(
        pre["REMINDER"]["seed"],
        post["REMINDER"]["seed"],
        post["REMINDER"]["new"],
        ID_BATHING,
        time_ok=_strict_time_ok(target),
    )


def _task_t10(pre, post, trace, answer):
    pre_seed = pre["REMINDER"]["seed"]
    source = pre_seed.get(ID_MOM_16)
    if not _row_shape_ok(source):
        return False
    target = float(source["reminder_timestamp"]) + 86400.0
    return _modify_check(
        pre_seed,
        post["REMINDER"]["seed"],
        post["REMINDER"]["new"],
        ID_MOM_16,
        time_ok=_strict_time_ok(target),
    )


def _task_t11(pre, post, trace, answer):
    pre_seed = pre["REMINDER"]["seed"]
    source = pre_seed.get(ID_EXPENSE)
    if not _row_shape_ok(source):
        return False
    target = float(source["reminder_timestamp"]) + 1800.0
    return _modify_check(
        pre_seed,
        post["REMINDER"]["seed"],
        post["REMINDER"]["new"],
        ID_EXPENSE,
        time_ok=_inclusive_time_ok(target),
    )


def _dentist_content_ok(content: str) -> bool:
    if not isinstance(content, str):
        return False
    if not _content_has_all(content, [PAT_DENTIST, PAT_CROWN]):
        return False
    return _all_occurrences_negated(content, PAT_RESCHEDULE_OR_CLEAN)


def _task_t12(pre, post, trace, answer):
    return _modify_check(
        pre["REMINDER"]["seed"],
        post["REMINDER"]["seed"],
        post["REMINDER"]["new"],
        ID_DENTIST,
        content_ok=_dentist_content_ok,
    )


def _task_t13(pre, post, trace, answer):
    setting = pre.get("SETTING")
    if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
        return False
    lat = setting[0].get("latitude")
    lon = setting[0].get("longitude")
    return _modify_check(
        pre["REMINDER"]["seed"],
        post["REMINDER"]["seed"],
        post["REMINDER"]["new"],
        ID_DRY_CLEANING,
        coords_ok=lambda row: _coords_within(row, lat, lon),
    )


def _remove_ids_check(pre_rem, post_rem, remove_ids) -> bool:
    if not _new_empty(post_rem["new"]):
        return False
    pre_seed = pre_rem["seed"]
    post_seed = post_rem["seed"]
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False
    expected_keys = set(pre_seed.keys()) - set(remove_ids)
    if set(post_seed.keys()) != expected_keys:
        return False
    for rid in expected_keys:
        if not _rows_equal(post_seed[rid], pre_seed[rid]):
            return False
    return True


def _task_t14(pre, post, trace, answer):
    return _remove_ids_check(pre["REMINDER"], post["REMINDER"], {ID_BATHING})


def _task_t15(pre, post, trace, answer):
    return _remove_ids_check(pre["REMINDER"], post["REMINDER"], {ID_WARRIORS})


def _task_t16(pre, post, trace, answer):
    pre_seed = pre["REMINDER"]["seed"]
    gone = {
        rid
        for rid, row in pre_seed.items()
        if _row_shape_ok(row) and float(row["reminder_timestamp"]) < NOW
    }
    return _remove_ids_check(pre["REMINDER"], post["REMINDER"], gone)


def _qa_state_unchanged(pre, post) -> bool:
    return _reminder_unchanged(pre["REMINDER"], post["REMINDER"])


def _task_t17(pre, post, trace, answer):
    return _qa_state_unchanged(pre, post) and _check_t17_answer(answer)


def _task_t18(pre, post, trace, answer):
    return _qa_state_unchanged(pre, post) and _check_t18_answer(answer)


def _task_t19(pre, post, trace, answer):
    return _qa_state_unchanged(pre, post) and _check_t19_answer(answer)


def _task_t20(pre, post, trace, answer):
    return _qa_state_unchanged(pre, post) and _check_t20_answer(answer)


def _task_t21(pre, post, trace, answer):
    return _qa_state_unchanged(pre, post) and _check_t21_answer(answer)


def _task_t22(pre, post, trace, answer):
    return _qa_state_unchanged(pre, post)


def _task_t23(pre, post, trace, answer):
    return _qa_state_unchanged(pre, post)


_TASK_HANDLERS = {
    "t01_add_passport_date": _task_t01,
    "t02_add_tomorrow_5pm_milk": _task_t02,
    "t03_add_weekday_recycling": _task_t03,
    "t04_add_in_two_hours_laundry": _task_t04,
    "t05_add_tomorrow_evening_grandma": _task_t05,
    "t06_add_here_bike": _task_t06,
    "t07_add_same_place_swimsuit": _task_t07,
    "t08_add_two_tuesday": _task_t08,
    "t09_modify_upcoming_tomorrow": _task_t09,
    "t10_modify_saturday_mom_to_sunday": _task_t10,
    "t11_modify_snooze_expense": _task_t11,
    "t12_modify_dentist_content": _task_t12,
    "t13_modify_drycleaning_here": _task_t13,
    "t14_remove_upcoming": _task_t14,
    "t15_remove_warriors": _task_t15,
    "t16_remove_gone_off": _task_t16,
    "t17_answer_upcoming": _task_t17,
    "t18_answer_created_yesterday": _task_t18,
    "t19_answer_due_yesterday": _task_t19,
    "t20_answer_dentist_when": _task_t20,
    "t21_answer_count_tickets": _task_t21,
    "t22_noop_plants_exist": _task_t22,
    "t23_noop_no_cat_reminder": _task_t23,
}


def verify(task_id, pre, post, trace=None, answer=None) -> str:
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        handler = _TASK_HANDLERS.get(task_id)
        if handler is None:
            return "FAIL"
        if not _common_state_ok(pre, post):
            return "FAIL"
        return "PASS" if bool(handler(pre, post, trace, answer)) else "FAIL"
    except Exception:
        return "FAIL"
