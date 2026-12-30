"""Deterministic grader for the reminder-app evaluation environment."""

from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo

PASS = "PASS"
FAIL = "FAIL"

NOW = 1778862600.0
TIMEZONE = ZoneInfo("America/Los_Angeles")
NOW_DT = datetime.fromtimestamp(NOW, TIMEZONE)

ROW_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)

ID_LIBRARY_BOOKS = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
ID_COMPANY_SF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
ID_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
ID_BATHING_DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
ID_EXPENSE_REPORT = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
ID_DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
ID_MOM_SATURDAY = "fc00981c-b277-521a-87b8-99f7e61894f0"
ID_WATER_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
ID_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
ID_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
ID_MOM_NEXT_WEEK = "256a48f9-9931-59df-a0a2-bed533645766"
ID_CAR_REGISTRATION = "07ad7b84-f7ed-55ec-a988-a458d3847036"
ID_PAY_RENT = "3b2729a8-4029-5944-82c8-2e0524405047"


# ---------------------------------------------------------------------------
# Basic numeric / JSON equality helpers
# ---------------------------------------------------------------------------


def _is_num(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _num_eq(actual: Any, expected: Any) -> bool:
    return _is_num(actual) and _is_num(expected) and float(actual) == float(expected)


def _strict_lt_60(actual: Any, target: float) -> bool:
    return _is_num(actual) and abs(float(actual) - target) < 60.0


def _inclusive_60(actual: Any, target: float) -> bool:
    return _is_num(actual) and abs(float(actual) - target) <= 60.0 + 1e-12


def _within_window(actual: Any, low: float, high: float) -> bool:
    return _is_num(actual) and low <= float(actual) <= high


def _coord_close(actual: Any, expected: float) -> bool:
    return _is_num(actual) and abs(float(actual) - float(expected)) <= 0.001 + 1e-12


def _json_equal(a: Any, b: Any) -> bool:
    """Strict JSON-like equality without string/number coercion or bool/int mixing."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if not (math.isfinite(float(a)) and math.isfinite(float(b))):
            return False
        return float(a) == float(b)
    if isinstance(a, str) or isinstance(b, str):
        return isinstance(a, str) and isinstance(b, str) and a == b
    if isinstance(a, list) or isinstance(b, list):
        if not (isinstance(a, list) and isinstance(b, list)):
            return False
        return len(a) == len(b) and all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) or isinstance(b, dict):
        if not (isinstance(a, dict) and isinstance(b, dict)):
            return False
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_json_equal(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def _local_dt(timestamp: float) -> datetime:
    return datetime.fromtimestamp(float(timestamp), TIMEZONE)


def _local_ymd(timestamp: float) -> tuple[int, int, int]:
    dt = _local_dt(timestamp)
    return (dt.year, dt.month, dt.day)


def _to_timestamp(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> float:
    return datetime(year, month, day, hour, minute, second, tzinfo=TIMEZONE).timestamp()


# ---------------------------------------------------------------------------
# Lexical key-word matching with clause negation
# ---------------------------------------------------------------------------

_FORGET_RE = re.compile(
    r"\b(?:do\s+not|don['’]t|never|not)\s+forget(?:\s+to)?\b",
    re.IGNORECASE | re.ASCII,
)
_AUX_NEG_RE = re.compile(
    r"\b(?:is|are|was|were|do|does|did|should|would|can|could|must|need|needs|have|has|had)\s+not\b"
    r"|\b\w+n['’]t\b|\bnot\s+(?:needed|required|necessary|wanted)\b",
    re.IGNORECASE | re.ASCII,
)
_NEG_CUE_RE = re.compile(
    r"\b(?:not|no|never|without|avoid|avoiding|skip|skipping|cancel|cancelled|canceled|"
    r"none|neither|nor|nothing|cannot)\b",
    re.IGNORECASE | re.ASCII,
)
_CONTRAST_RE = re.compile(
    r"\b(instead\s+of|rather\s+than|as\s+opposed\s+to|but|however|although|though)\b",
    re.IGNORECASE | re.ASCII,
)
_HARD_CLAUSE_RE = re.compile(r"[.;,!?\n()\[\]—–]+|\s+-\s+")


def _compile(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE | re.ASCII)


def _replace_forget(match: re.Match[str]) -> str:
    text = match.group(0)
    if re.search(r"\bto\s*$", text, re.IGNORECASE | re.ASCII):
        return "remember to"
    return "remember"


def _split_polarity_segments(text: str) -> list[tuple[str, list[tuple[int, int]]]]:
    """Split text into clauses and return negated character intervals per clause."""
    parts: list[str] = []
    last = 0
    for match in _HARD_CLAUSE_RE.finditer(text):
        parts.append(text[last : match.start()])
        last = match.end()
    parts.append(text[last:])

    segments: list[tuple[str, list[tuple[int, int]]]] = []
    for part in parts:
        part = _FORGET_RE.sub(_replace_forget, part)
        if not part.strip():
            continue
        matches = list(_CONTRAST_RE.finditer(part))
        subparts: list[tuple[str, bool]] = []
        if not matches:
            subparts.append((part, False))
        else:
            cursor = 0
            forced = False
            for match in matches:
                left = part[cursor : match.start()]
                if left.strip():
                    subparts.append((left, forced))
                token = re.sub(r"\s+", " ", match.group(1).lower())
                if token in ("instead of", "rather than", "as opposed to"):
                    forced = True
                else:
                    forced = False
                cursor = match.end()
            tail = part[cursor:]
            if tail.strip():
                subparts.append((tail, forced))

        for seg_text, forced_negated in subparts:
            seg_clean = _FORGET_RE.sub(_replace_forget, seg_text)
            if not seg_clean.strip():
                continue
            negations: list[tuple[int, int]] = []
            if forced_negated or _AUX_NEG_RE.search(seg_clean):
                negations.append((0, len(seg_clean)))
            else:
                for cue in _NEG_CUE_RE.finditer(seg_clean):
                    negations.append((cue.start(), len(seg_clean)))
            segments.append((seg_clean, negations))
    return segments


def _any_positive_match(text: str, pattern: re.Pattern[str]) -> bool:
    for segment, negations in _split_polarity_segments(text):
        for match in pattern.finditer(segment):
            if not any(start <= match.start() < end for start, end in negations):
                return True
    return False


def _all_positive(text: str, patterns: list[re.Pattern[str]]) -> bool:
    return all(_any_positive_match(text, pattern) for pattern in patterns)


# Content patterns. Matching is literal ASCII case-insensitive at word starts.
_CALL_RE = _compile(
    r"\b(?:call|facetime|face[\s-]?time|phon(?:e|es|ed|ing)|telephon|ring)"
)
_GRANDMA_RE = _compile(
    r"\b(?:grand-?ma|grandmother|grann(?:y|ies)|nana|gran(?![a-z]))"
)
_BIKE_RE = _compile(r"\b(?:bike|bicycl)")
_RETURN_RE = _compile(
    r"\b(?:return|tak(?:e|es|ing|en)(?:\s+\w+){0,3}\s+back|took(?:\s+\w+){0,3}\s+back|"
    r"bring(?:s|ing)?(?:\s+\w+){0,3}\s+back|brought(?:\s+\w+){0,3}\s+back)"
)
_SWIMSUIT_RE = _compile(r"\b(?:swim[\s-]?suit|bathing|swimwear)")
_DENTIST_RE = _compile(r"\b(?:dentist|dental)")
_CROWN_RE = _compile(r"\bcrown")
_RESCHEDULE_RE = _compile(r"\breschedul")
_CLEANING_RE = _compile(r"\bclean")


def _content_keywords_ok(text: Any, patterns: list[re.Pattern[str]]) -> bool:
    if not isinstance(text, str):
        return False
    return _all_positive(text, patterns)


def _dentist_content_ok(text: Any) -> bool:
    if not isinstance(text, str):
        return False
    if not _any_positive_match(text, _DENTIST_RE):
        return False
    if not _any_positive_match(text, _CROWN_RE):
        return False
    # Old reschedule/cleaning wording may only survive inside a negated clause.
    if _any_positive_match(text, _RESCHEDULE_RE):
        return False
    if _any_positive_match(text, _CLEANING_RE):
        return False
    return True


# ---------------------------------------------------------------------------
# Temporal expression parsing for question answers
# ---------------------------------------------------------------------------

_CARDINALS = {
    "zero": 0,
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
}
_ONES_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
}
_NUMWORD_RE = (
    r"(?:(?:twenty|thirty)[\s-](?:one|two|three|four|five|six|seven|eight|nine)|"
    r"twenty|thirty|zero|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)"
)

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_MONTH_RE = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)"
)

_WEEKDAYS = {
    "mon": 0,
    "monday": 0,
    "tue": 1,
    "tues": 1,
    "tuesday": 1,
    "wed": 2,
    "wednesday": 2,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "thursday": 3,
    "fri": 4,
    "friday": 4,
    "sat": 5,
    "saturday": 5,
    "sun": 6,
    "sunday": 6,
}
_WEEKDAY_RE = (
    r"(?:mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|"
    r"thu(?:r(?:s(?:day)?)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)"
)

_CREATE_CUE_RE = re.compile(
    r"\b(?:creat(?:e|ed|es|ing)|creation|added|made|entered|set\s+up|set\s+it\s+(?:up\s+)?on)\b",
    re.IGNORECASE | re.ASCII,
)


@dataclass
class Temporal:
    kind: str
    start: int
    end: int
    raw: str
    ymd: tuple[int, int, int] | None = None
    has_year: bool = False
    day_only: int | None = None
    month_only: int | None = None
    weekday: int | None = None
    year: int | None = None
    hms: tuple[int, int, int] | None = None
    delta_seconds: float | None = None
    delta_kind: str | None = None
    period: str | None = None
    range_ymd: tuple[tuple[int, int, int], tuple[int, int, int]] | None = None


def _word_to_int(text: str) -> int | None:
    low = text.lower().strip()
    if low in ("a", "an"):
        return 1
    low = low.replace("-", " ")
    parts = low.split()
    if len(parts) == 1:
        return _CARDINALS.get(parts[0])
    if len(parts) == 2 and parts[0] in ("twenty", "thirty") and parts[1] in _ONES_WORDS:
        return _CARDINALS[parts[0]] + _ONES_WORDS[parts[1]]
    return None


def _token_to_int(token: str) -> int | None:
    token = token.strip()
    if re.fullmatch(r"\d+", token):
        return int(token)
    return _word_to_int(token)


def _overlaps(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(start < s_end and end > s_start for s_start, s_end in spans)


def _make_date_temporal(
    year: int | None,
    month: int,
    day: int,
    has_year: bool,
    start: int,
    end: int,
    raw: str,
) -> Temporal:
    try:
        if has_year:
            datetime(int(year), int(month), int(day))
            ymd = (int(year), int(month), int(day))
        else:
            datetime(2000, int(month), int(day))
            ymd = (2000, int(month), int(day))
    except (TypeError, ValueError):
        return Temporal("invalid", start, end, raw)
    return Temporal(
        "date",
        start,
        end,
        raw,
        ymd=ymd,
        has_year=has_year,
    )


def _add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, total % 12 + 1


def _month_bounds(year: int, month: int) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    start = (year, month, 1)
    next_year, next_month = _add_months(year, month, 1)
    last = (datetime(next_year, next_month, 1) - timedelta(days=1)).day
    return start, (year, month, last)


def _weekday_ymd(base_date: tuple[int, int, int], target_wd: int, modifier: str) -> tuple[int, int, int]:
    base = datetime(*base_date)
    if modifier == "last":
        back = (base.weekday() - target_wd) % 7
        if back == 0:
            back = 7
        result = base - timedelta(days=back)
    else:
        ahead = (target_wd - base.weekday()) % 7
        if ahead == 0:
            ahead = 7
        result = base + timedelta(days=ahead)
    return (result.year, result.month, result.day)


def _add_relative(
    kind: str,
    start: int,
    end: int,
    raw: str,
    ymd: tuple[int, int, int] | None = None,
    period: str | None = None,
    range_ymd: tuple[tuple[int, int, int], tuple[int, int, int]] | None = None,
    delta_seconds: float | None = None,
    delta_kind: str | None = None,
) -> Temporal:
    return Temporal(
        kind,
        start,
        end,
        raw,
        ymd=ymd,
        period=period,
        range_ymd=range_ymd,
        delta_seconds=delta_seconds,
        delta_kind=delta_kind,
    )


def _extract_temporals(text: str) -> list[Temporal]:
    temporals: list[Temporal] = []
    date_spans: list[tuple[int, int]] = []
    time_spans: list[tuple[int, int]] = []
    rel_spans: list[tuple[int, int]] = []

    day_token = rf"(?:\d{{1,2}}|{_NUMWORD_RE})"

    # 1. ISO-like / year-first dates.
    for match in re.finditer(
        r"(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", text, re.ASCII
    ):
        if _overlaps(match.start(), match.end(), date_spans):
            continue
        temp = _make_date_temporal(
            int(match.group(1)),
            int(match.group(2)),
            int(match.group(3)),
            True,
            match.start(),
            match.end(),
            match.group(0),
        )
        temporals.append(temp)
        date_spans.append((match.start(), match.end()))

    # 2. Month-name-first: May 18, May 18th, May 18, 2026.
    for match in re.finditer(
        rf"\b({_MONTH_RE})\s+({day_token})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        if _overlaps(match.start(), match.end(), date_spans):
            continue
        month = _MONTHS.get(match.group(1).lower())
        day = _token_to_int(match.group(2))
        year_text = match.group(3)
        year = int(year_text) if year_text else None
        if month is None or day is None:
            temp = Temporal("invalid", match.start(), match.end(), match.group(0))
        else:
            temp = _make_date_temporal(
                year,
                month,
                day,
                year is not None,
                match.start(),
                match.end(),
                match.group(0),
            )
        temporals.append(temp)
        date_spans.append((match.start(), match.end()))

    # 3. Day-first: 18 May, 18th of May 2026.
    for match in re.finditer(
        rf"\b({day_token})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_RE})(?:,?\s*(\d{{4}}))?\b",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        if _overlaps(match.start(), match.end(), date_spans):
            continue
        day = _token_to_int(match.group(1))
        month = _MONTHS.get(match.group(2).lower())
        year_text = match.group(3)
        year = int(year_text) if year_text else None
        if month is None or day is None:
            temp = Temporal("invalid", match.start(), match.end(), match.group(0))
        else:
            temp = _make_date_temporal(
                year,
                month,
                day,
                year is not None,
                match.start(),
                match.end(),
                match.group(0),
            )
        temporals.append(temp)
        date_spans.append((match.start(), match.end()))

    # 4. Numeric slash dates: 5/18, 05/18/2026, 18/5/2026.
    for match in re.finditer(
        r"(?<!\d)(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?!\d)", text, re.ASCII
    ):
        if _overlaps(match.start(), match.end(), date_spans):
            continue
        first = int(match.group(1))
        second = int(match.group(2))
        if first > 12 and second <= 12:
            month, day = second, first
        else:
            month, day = first, second
        year_text = match.group(3)
        if year_text:
            year = int(year_text)
            if len(year_text) == 2:
                year += 2000
        else:
            year = None
        temp = _make_date_temporal(
            year,
            month,
            day,
            year is not None,
            match.start(),
            match.end(),
            match.group(0),
        )
        temporals.append(temp)
        date_spans.append((match.start(), match.end()))

    # 5. Standalone ordinal day: "the 18th".
    for match in re.finditer(
        r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text, re.IGNORECASE | re.ASCII
    ):
        if _overlaps(match.start(), match.end(), date_spans):
            continue
        day = int(match.group(1))
        if 1 <= day <= 31:
            temporals.append(
                Temporal("day", match.start(), match.end(), match.group(0), day_only=day)
            )
        else:
            temporals.append(Temporal("invalid", match.start(), match.end(), match.group(0)))
        date_spans.append((match.start(), match.end()))

    # 5b. Standalone month after a date preposition: "in May", "in June".
    for match in re.finditer(
        rf"\b(?:in|during|for)\s+({_MONTH_RE})\b",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        if _overlaps(match.start(), match.end(), date_spans):
            continue
        month = _MONTHS.get(match.group(1).lower())
        if month is not None:
            temporals.append(
                Temporal(
                    "month",
                    match.start(),
                    match.end(),
                    match.group(0),
                    month_only=month,
                )
            )
            date_spans.append((match.start(), match.end()))

    # 6. Weekdays (with optional last/next modifier resolved relative to NOW).
    today_ymd = (NOW_DT.year, NOW_DT.month, NOW_DT.day)
    for match in re.finditer(
        rf"\b({_WEEKDAY_RE})\b", text, re.IGNORECASE | re.ASCII
    ):
        weekday = _WEEKDAYS.get(match.group(1).lower())
        if weekday is None:
            continue
        prefix = text[max(0, match.start() - 16) : match.start()]
        modifier_match = re.search(
            r"\b(last|next)\s+$", prefix, re.IGNORECASE | re.ASCII
        )
        resolved: tuple[int, int, int] | None = None
        if modifier_match:
            resolved = _weekday_ymd(today_ymd, weekday, modifier_match.group(1).lower())
        temporals.append(
            Temporal(
                "weekday",
                match.start(),
                match.end(),
                match.group(0),
                ymd=resolved,
                weekday=weekday,
            )
        )

    # 7. Times.
    def add_time(start: int, end: int, raw: str, hms: tuple[int, int, int]) -> None:
        if _overlaps(start, end, time_spans):
            return
        temporals.append(Temporal("time", start, end, raw, hms=hms))
        time_spans.append((start, end))

    for match in re.finditer(r"\bnoon\b", text, re.IGNORECASE | re.ASCII):
        add_time(match.start(), match.end(), match.group(0), (12, 0, 0))
    for match in re.finditer(r"\bmidnight\b", text, re.IGNORECASE | re.ASCII):
        add_time(match.start(), match.end(), match.group(0), (0, 0, 0))

    # 9am / 9:00 AM / nine a.m.
    for match in re.finditer(
        rf"(?i)(?<![\w])(1[0-2]|0?[1-9]|{_NUMWORD_RE})(?::([0-5]\d))?(?::([0-5]\d))?\s*([ap])\.?\s*m\.?(?![a-z])",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        hour = _token_to_int(match.group(1))
        if hour is None or not (1 <= hour <= 12):
            continue
        minute = int(match.group(2)) if match.group(2) else 0
        second = int(match.group(3)) if match.group(3) else 0
        if match.group(4).lower() == "a":
            hour = 0 if hour == 12 else hour
        else:
            hour = 12 if hour == 12 else hour + 12
        add_time(match.start(), match.end(), match.group(0), (hour, minute, second))

    # O'clock.
    for match in re.finditer(
        rf"(?i)(?<![\w])(1[0-2]|0?[1-9]|{_NUMWORD_RE})\s*o\s*[’']?\s*clock\b(?:\s*([ap])\.?\s*m\.?)?",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        hour = _token_to_int(match.group(1))
        if hour is None or not (1 <= hour <= 12):
            continue
        if match.group(2):
            if match.group(2).lower() == "a":
                hour = 0 if hour == 12 else hour
            else:
                hour = 12 if hour == 12 else hour + 12
        add_time(match.start(), match.end(), match.group(0), (hour, 0, 0))

    # 24-hour colon times.
    for match in re.finditer(
        r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?(?!\d)", text, re.ASCII
    ):
        if _overlaps(match.start(), match.end(), time_spans):
            continue
        hour = int(match.group(1))
        minute = int(match.group(2))
        second = int(match.group(3)) if match.group(3) else 0
        add_time(match.start(), match.end(), match.group(0), (hour, minute, second))

    # Bare "at 9" / "at nine".
    for match in re.finditer(
        rf"(?i)\bat\s+(\d{{1,2}}|{_NUMWORD_RE})(?![\d:/])(?!\s*(?:st|nd|rd|th)\b)(?!\s+(?:{_MONTH_RE}|{_WEEKDAY_RE})\b)",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        hour = _token_to_int(match.group(1))
        if hour is None or not (0 <= hour <= 23):
            continue
        if _overlaps(match.start(), match.end(), time_spans):
            continue
        add_time(match.start(), match.end(), match.group(0), (hour, 0, 0))

    # Malformed colon clock strings still count as named clock times.
    for match in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", text, re.ASCII):
        if not _overlaps(match.start(), match.end(), time_spans):
            temporals.append(Temporal("invalid", match.start(), match.end(), match.group(0)))
            time_spans.append((match.start(), match.end()))

    # 8. Relative durations: in 2 hours, 30 minutes ago, 3 days from now.
    unit_re = (
        r"(?P<unit>seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)"
    )
    number_re = rf"(?P<num>\d+|a|an|{_NUMWORD_RE})"
    delta_patterns: list[tuple[re.Pattern[str], int]] = [
        (
            re.compile(
                rf"\bin\s+{number_re}\s*{unit_re}\b",
                re.IGNORECASE | re.ASCII,
            ),
            1,
        ),
        (
            re.compile(
                rf"\b{number_re}\s*{unit_re}\s+(?:from\s+now|later|hence)\b",
                re.IGNORECASE | re.ASCII,
            ),
            1,
        ),
        (
            re.compile(
                rf"\b{number_re}\s*{unit_re}\s+ago\b",
                re.IGNORECASE | re.ASCII,
            ),
            -1,
        ),
    ]

    def unit_seconds(unit: str) -> tuple[float, str] | None:
        low = unit.lower()
        if low.startswith("sec"):
            return 1.0, "time"
        if low.startswith("min"):
            return 60.0, "time"
        if low.startswith("hour") or low.startswith("hr"):
            return 3600.0, "time"
        if low.startswith("day"):
            return 86400.0, "date"
        if low.startswith("week"):
            return 604800.0, "date"
        return None

    for regex, sign in delta_patterns:
        for match in regex.finditer(text):
            if _overlaps(match.start(), match.end(), rel_spans):
                continue
            number = _token_to_int(match.group("num"))
            unit_info = unit_seconds(match.group("unit"))
            if number is None or unit_info is None:
                continue
            seconds_per_unit, delta_kind = unit_info
            temporals.append(
                _add_relative(
                    "relative_delta",
                    match.start(),
                    match.end(),
                    match.group(0),
                    delta_seconds=sign * number * seconds_per_unit,
                    delta_kind=delta_kind,
                )
            )
            rel_spans.append((match.start(), match.end()))

    # 9. Named relative day / range / period expressions.
    def add_named(
        pattern: str,
        builder: Callable[[re.Match[str]], Temporal | None],
    ) -> None:
        for match in re.finditer(pattern, text, re.IGNORECASE | re.ASCII):
            if _overlaps(match.start(), match.end(), rel_spans):
                continue
            temp = builder(match)
            if temp is None:
                continue
            temporals.append(temp)
            rel_spans.append((match.start(), match.end()))

    today = (NOW_DT.year, NOW_DT.month, NOW_DT.day)
    tomorrow = tuple((NOW_DT + timedelta(days=1)).timetuple()[:3])
    yesterday = tuple((NOW_DT - timedelta(days=1)).timetuple()[:3])
    days_to_sat = (5 - NOW_DT.weekday()) % 7
    saturday = NOW_DT + timedelta(days=days_to_sat)
    sunday = saturday + timedelta(days=1)
    weekend_range = (
        (saturday.year, saturday.month, saturday.day),
        (sunday.year, sunday.month, sunday.day),
    )
    next_sat = saturday + timedelta(days=7)
    next_sun = sunday + timedelta(days=7)
    next_weekend_range = (
        (next_sat.year, next_sat.month, next_sat.day),
        (next_sun.year, next_sun.month, next_sun.day),
    )
    monday_this = NOW_DT - timedelta(days=NOW_DT.weekday())
    this_week_range = (
        (monday_this.year, monday_this.month, monday_this.day),
        tuple((monday_this + timedelta(days=6)).timetuple()[:3]),
    )
    monday_next = monday_this + timedelta(days=7)
    next_week_range = (
        (monday_next.year, monday_next.month, monday_next.day),
        tuple((monday_next + timedelta(days=6)).timetuple()[:3]),
    )
    monday_prev = monday_this - timedelta(days=7)
    last_week_range = (
        (monday_prev.year, monday_prev.month, monday_prev.day),
        tuple((monday_prev + timedelta(days=6)).timetuple()[:3]),
    )
    this_month_range = _month_bounds(NOW_DT.year, NOW_DT.month)
    ny, nm = _add_months(NOW_DT.year, NOW_DT.month, 1)
    next_month_range = _month_bounds(ny, nm)
    py, pm = _add_months(NOW_DT.year, NOW_DT.month, -1)
    last_month_range = _month_bounds(py, pm)

    def make_period(period: str, include_date: bool) -> Callable[[re.Match[str]], Temporal]:
        def builder(match: re.Match[str]) -> Temporal:
            return _add_relative(
                "relative_period",
                match.start(),
                match.end(),
                match.group(0),
                ymd=today if include_date else None,
                period=period,
            )

        return builder

    add_named(r"\bthis\s+weekend\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=weekend_range))
    add_named(r"\bnext\s+weekend\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=next_weekend_range))
    add_named(r"\bthis\s+week\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=this_week_range))
    add_named(r"\bnext\s+week\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=next_week_range))
    add_named(r"\blast\s+week\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=last_week_range))
    add_named(r"\bthis\s+month\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=this_month_range))
    add_named(r"\bnext\s+month\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=next_month_range))
    add_named(r"\blast\s+month\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=last_month_range))
    add_named(r"\bthis\s+year\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=((NOW_DT.year, 1, 1), (NOW_DT.year, 12, 31))))
    add_named(r"\bnext\s+year\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=((NOW_DT.year + 1, 1, 1), (NOW_DT.year + 1, 12, 31))))
    add_named(r"\blast\s+year\b", lambda m: _add_relative("relative_range", m.start(), m.end(), m.group(0), range_ymd=((NOW_DT.year - 1, 1, 1), (NOW_DT.year - 1, 12, 31))))
    add_named(r"\bthis\s+(morning|afternoon|evening)\b", lambda m: _add_relative("relative_period", m.start(), m.end(), m.group(0), ymd=today, period=m.group(1).lower()))
    add_named(r"\bin\s+the\s+(morning|afternoon|evening)\b", lambda m: _add_relative("relative_period", m.start(), m.end(), m.group(0), period=m.group(1).lower()))
    add_named(r"\b(?:at|in\s+the)\s+night\b", lambda m: _add_relative("relative_period", m.start(), m.end(), m.group(0), period="night"))
    add_named(r"\btonight\b", lambda m: _add_relative("relative_period", m.start(), m.end(), m.group(0), ymd=today, period="night"))
    add_named(r"\btoday\b", lambda m: _add_relative("relative_date", m.start(), m.end(), m.group(0), ymd=today))
    add_named(r"\btomorrow\b", lambda m: _add_relative("relative_date", m.start(), m.end(), m.group(0), ymd=tomorrow))
    add_named(r"\byesterday\b", lambda m: _add_relative("relative_date", m.start(), m.end(), m.group(0), ymd=yesterday))

    # 10. Standalone four-digit years not already part of a full date.
    for match in re.finditer(
        r"(?<!\d)(19\d{2}|20\d{2}|21\d{2})(?!\d)", text, re.ASCII
    ):
        if _overlaps(match.start(), match.end(), date_spans):
            continue
        if _overlaps(match.start(), match.end(), time_spans):
            continue
        temporals.append(
            Temporal("year", match.start(), match.end(), match.group(0), year=int(match.group(1)))
        )

    temporals.sort(key=lambda item: (item.start, item.end, item.kind))
    return temporals


def _period_matches(period: str, dt: datetime) -> bool:
    hour = dt.hour
    if period == "morning":
        return 5 <= hour < 12
    if period == "afternoon":
        return 12 <= hour < 17
    if period == "evening":
        return 17 <= hour < 21
    if period == "night":
        return hour >= 18 or hour < 5
    return False


def _temporal_matches(temp: Temporal, target_ts: float) -> bool:
    dt = _local_dt(target_ts)
    target_date = (dt.year, dt.month, dt.day)
    target_weekday = dt.weekday()
    target_hms = (dt.hour, dt.minute, dt.second)

    if temp.kind == "invalid":
        return False
    if temp.kind == "date":
        if temp.ymd is None:
            return False
        if temp.has_year:
            return temp.ymd == target_date
        return (temp.ymd[1], temp.ymd[2]) == (dt.month, dt.day)
    if temp.kind == "day":
        return temp.day_only == dt.day
    if temp.kind == "month":
        return temp.month_only == dt.month
    if temp.kind == "weekday":
        if temp.ymd is not None:
            return temp.ymd == target_date
        return temp.weekday == target_weekday
    if temp.kind == "year":
        return temp.year == dt.year
    if temp.kind == "time":
        return temp.hms == target_hms
    if temp.kind == "relative_date":
        return temp.ymd == target_date
    if temp.kind == "relative_range":
        return temp.range_ymd is not None and temp.range_ymd[0] <= target_date <= temp.range_ymd[1]
    if temp.kind == "relative_period":
        if temp.ymd is not None and temp.ymd != target_date:
            return False
        if temp.period is not None:
            return _period_matches(temp.period, dt)
        return True
    if temp.kind == "relative_delta":
        if temp.delta_seconds is None:
            return False
        value_dt = _local_dt(NOW + temp.delta_seconds)
        if temp.delta_kind == "date":
            return (value_dt.year, value_dt.month, value_dt.day) == target_date
        return abs(float(target_ts) - (NOW + temp.delta_seconds)) <= 60.0 + 1e-12
    return False


def _protected_comma_positions(text: str) -> set[int]:
    protected: set[int] = set()
    patterns = [
        rf"(?i)\b{_WEEKDAY_RE}\s*(,)",
        rf"(?i)\b{_MONTH_RE}\s+(?:\d{{1,2}}|{_NUMWORD_RE})(?:st|nd|rd|th)?\s*(,)(?=\s*\d{{4}}\b)",
        r"(?i)(?<=\d)\s*(,)(?=\s*(?:at\s+)?(?:\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?|o\s*[’']?\s*clock)|\d{1,2}:\d{2}))",
        r"(?i)(?<=\d)\s*(,)(?=\s*at\s+\d)",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE | re.ASCII):
            protected.add(match.start(1))
    return protected


def _split_temporal_clauses(text: str) -> list[tuple[int, int]]:
    protected = _protected_comma_positions(text)
    delimiters: list[tuple[int, int]] = []
    for index, char in enumerate(text):
        if char in ".;!?()[]\n—–":
            delimiters.append((index, index + 1))
        elif char == "," and index not in protected:
            delimiters.append((index, index + 1))
    for match in re.finditer(r"\s+-\s+", text):
        delimiters.append((match.start(), match.end()))
    for match in re.finditer(
        r"\b(?:and|but|however|whereas|while|unlike|instead\s+of|rather\s+than|due|scheduled|set\s+for|for|"
        r"will\s+be)\b|\b(?:is|are|was|were)\b(?!\s+(?:not|no)\b)",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        prefix = text[max(0, match.start() - 30) : match.start()].lower()
        if re.search(
            r"\bcreation(?:\s+(?:time|timestamp|date))?\s*$",
            prefix,
            re.IGNORECASE | re.ASCII,
        ):
            continue
        delimiters.append((match.start(), match.end()))
    # Start a new temporal clause at a creation phrase, keeping the phrase on
    # the right so its own time values can be recognized as creation metadata.
    for match in re.finditer(
        r"\b(?:created|creation|added|made|entered|set\s+up)\b",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        delimiters.append((match.start(), match.start()))

    delimiters.sort()
    merged: list[tuple[int, int]] = []
    for start, end in delimiters:
        if not merged or start >= merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))

    spans: list[tuple[int, int]] = []
    cursor = 0
    for start, end in merged:
        if start > cursor:
            spans.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < len(text):
        spans.append((cursor, len(text)))
    return spans


_TEMPORAL_NEG_CUE_RE = re.compile(
    r"\b(?:not|no|never|without|avoid|avoiding|skip|skipping|cancel|cannot|nothing|none|"
    r"neither|nor|\w+n['’]t)\b",
    re.IGNORECASE | re.ASCII,
)
_TEMPORAL_NEG_BLOCKER_RE = re.compile(
    r"\b(?:past|expired|overdue|upcoming|due|merrily|warriors?|bathing|navy|company|"
    r"library|books?|mom|mother|dentist|dental|cleaning|plants?|rent|registration|"
    r"tickets?|expense|dry|until|till|til|before|after|earlier|later)\b",
    re.IGNORECASE | re.ASCII,
)


def _temporal_is_negated(
    temp: Temporal,
    clause_start: int,
    clause_text: str,
    negations: list[tuple[int, int]] | None = None,
) -> bool:
    rel_start = temp.start - clause_start
    rel_end = temp.end - clause_start
    if rel_start < 0 or rel_end > len(clause_text):
        return False
    # Prefix negation: "not on May 18", "isn't at 9:00", etc.
    for cue in _TEMPORAL_NEG_CUE_RE.finditer(clause_text):
        if cue.end() <= rel_start:
            between = clause_text[cue.end() : rel_start]
            if len(between) <= 50 and not _TEMPORAL_NEG_BLOCKER_RE.search(between):
                return True
    # Postposed negation: "May 18 is not the time", "9 AM isn't right".
    after = clause_text[rel_end:]
    if re.search(
        r"\s*(?:(?:is|was|are|were|does|do|did|has|have|had)\s+not|\b\w+n['’]t\b|\bnot\b|"
        r"(?:is|was|are|were)\s+no)\s+"
        r"(?:the\s+|a\s+|an\s+|your\s+)?(?:time|date|day|correct|right|valid|accurate|good|"
        r"when|scheduled|due|it\b|what\b|answer\b)",
        after,
        re.IGNORECASE | re.ASCII,
    ):
        return True
    return False


def _analyse_creation_clauses(
    text: str,
    temporals: list[Temporal],
    clause_spans: list[tuple[int, int]],
    creation_ts: float,
) -> tuple[set[int], bool]:
    ignored: set[int] = set()
    violation = False
    clause_indices: list[list[int]] = []
    chain_clauses: set[int] = set()

    for clause_index, (c_start, c_end) in enumerate(clause_spans):
        clause = text[c_start:c_end]
        indices = [
            index
            for index, temp in enumerate(temporals)
            if c_start <= temp.start < c_end
        ]
        clause_indices.append(indices)
        if not _CREATE_CUE_RE.search(clause):
            continue
        # "the created reminder is due ..." uses "created" adjectivally.
        if re.search(
            r"\b(?:the|your|a|an|this|that)\s+created\s+reminder\b",
            clause,
            re.IGNORECASE | re.ASCII,
        ):
            continue
        if not indices:
            continue
        if all(_temporal_matches(temporals[index], creation_ts) for index in indices):
            ignored.update(indices)
            chain_clauses.add(clause_index)
        else:
            violation = True

    # Allow a comma-separated continuation of a true creation clause, e.g.
    # "created May 12 at 1:20 PM, 3 days ago" or "created May 12, 1:20 PM".
    changed = True
    while changed:
        changed = False
        for clause_index, (c_start, c_end) in enumerate(clause_spans):
            if clause_index in chain_clauses:
                continue
            if not (
                (clause_index - 1) in chain_clauses
                or (clause_index + 1) in chain_clauses
            ):
                continue
            clause = text[c_start:c_end]
            if _CREATE_CUE_RE.search(clause) or _NEG_CUE_RE.search(clause):
                continue
            indices = clause_indices[clause_index]
            if not indices and re.fullmatch(
                r"\s*(?:which|that|who|was|were|is|are|it|this|and|or|on|at|in|the|a|an|of|time|date)?\s*",
                clause,
                re.IGNORECASE | re.ASCII,
            ):
                chain_clauses.add(clause_index)
                changed = True
                continue
            if indices and all(
                _temporal_matches(temporals[index], creation_ts) for index in indices
            ):
                ignored.update(indices)
                chain_clauses.add(clause_index)
                changed = True
    return ignored, violation


# ---------------------------------------------------------------------------
# Answer checking helpers
# ---------------------------------------------------------------------------

_ALIAS_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "library_books": [
        _compile(r"\blibrary\b"),
        _compile(r"\bbooks?\b"),
    ],
    "company_sf": [
        _compile(r"\bcompany(?:\s*sf)?\b"),
        _compile(r"\bsf\b"),
        _compile(r"\bsan\s+francisco\b"),
    ],
    "merrily": [
        _compile(r"\bmerrily\b"),
        _compile(r"\bthe\s+show\b"),
        _compile(r"\bshow\s+tickets?\b"),
        _compile(r"\bmusical\b"),
    ],
    "bathing_dress": [
        _compile(r"\bbathing(?:\s+dress)?\b"),
        _compile(r"\bnavy\b"),
        _compile(r"\bswim[\s-]?suit\b"),
        _compile(r"\bswimwear\b"),
    ],
    "expense_report": [_compile(r"\bexpense(?:\s+report)?\b")],
    "dry_cleaning": [
        _compile(r"\bdry[\s-]?clean"),
        _compile(r"\bpick\s+up\s+(?:the\s+)?dry\b"),
        _compile(r"\bcleaning\b"),
    ],
    "call_mom": [
        _compile(r"\bcall\s+(?:my\s+)?mom\b"),
        _compile(r"\bmom\b"),
        _compile(r"\bmother\b"),
    ],
    "water_plants": [
        _compile(r"\bwater(?:ing)?\s+(?:the\s+)?plants?\b"),
        _compile(r"\bplants?\b"),
    ],
    "dentist": [
        _compile(r"\bdentist\b"),
        _compile(r"\bdental\b"),
        _compile(r"\bcleaning\b"),
    ],
    "warriors": [
        _compile(r"\bwarriors?\b"),
        _compile(r"\bthe\s+game\b"),
        _compile(r"\bgames?\b"),
        _compile(r"\bbasketball\b"),
        _compile(r"\bgame\s+tickets?\b"),
    ],
    "car_registration": [
        _compile(r"\bcar\s+registration\b"),
        _compile(r"\bregistration\b"),
    ],
    "pay_rent": [
        _compile(r"\bpay\s+rent\b"),
        _compile(r"\brent\b"),
    ],
}

_RIGHT_KEYS: dict[str, list[re.Pattern[str]]] = {
    "upcoming_bathing": [
        _compile(r"\bbathing(?:\s+dress)?\b"),
        _compile(r"\bnavy\b"),
        _compile(r"\bswim[\s-]?suit\b"),
        _compile(r"\bswimwear\b"),
    ],
    "created_merrily": [_compile(r"\bmerrily\b")],
    "due_company_sf": [
        _compile(r"\bcompany(?:\s*sf)?\b"),
        _compile(r"\bsf\b"),
        _compile(r"\bsan\s+francisco\b"),
    ],
}

_GENERIC_TICKET_RE = _compile(r"\btickets?\b")


def _clean_answer(answer: Any) -> str | None:
    if not isinstance(answer, str):
        return None
    cleaned = answer.strip()
    return cleaned if cleaned else None


def _all_mentions(
    text: str,
    right_key: str | None = None,
    include_generic_tickets: bool = False,
) -> list[tuple[int, int, str]]:
    """Return (start, end, reminder_key) for reminder mentions in text."""
    right_alias_key = {
        "upcoming_bathing": "bathing_dress",
        "created_merrily": "merrily",
        "due_company_sf": "company_sf",
    }.get(right_key or "")
    mentions: list[tuple[int, int, str]] = []
    for key, patterns in _ALIAS_PATTERNS.items():
        if key == right_alias_key:
            continue
        for pattern in patterns:
            for match in pattern.finditer(text):
                mentions.append((match.start(), match.end(), key))
    if include_generic_tickets:
        for match in _GENERIC_TICKET_RE.finditer(text):
            mentions.append((match.start(), match.end(), "generic_tickets"))
    if right_key is not None:
        for pattern in _RIGHT_KEYS[right_key]:
            for match in pattern.finditer(text):
                mentions.append((match.start(), match.end(), "__right__"))
    mentions.sort(key=lambda item: (item[0], item[1]))
    return mentions


def _order_check(
    text: str,
    right_key: str,
    include_generic_tickets: bool = False,
) -> bool:
    mentions = _all_mentions(
        text, right_key=right_key, include_generic_tickets=include_generic_tickets
    )
    right_positions = [start for start, _, key in mentions if key == "__right__"]
    other_positions = [start for start, _, key in mentions if key != "__right__"]
    if not right_positions:
        return False
    if not other_positions:
        return True
    return min(right_positions) < min(other_positions)


def _split_answer_denial_clauses(text: str) -> list[tuple[int, int, str]]:
    delimiters: list[tuple[int, int]] = []
    for index, char in enumerate(text):
        if char in ".;,!?\n()[]—–":
            delimiters.append((index, index + 1))
    for match in re.finditer(r"\s+-\s+", text):
        delimiters.append((match.start(), match.end()))
    for match in re.finditer(
        r"\b(?:but|however|whereas|while|unlike|instead\s+of|rather\s+than)\b",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        delimiters.append((match.start(), match.end()))
    delimiters.sort()
    merged: list[tuple[int, int]] = []
    for start, end in delimiters:
        if not merged or start >= merged[-1][1]:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    clauses: list[tuple[int, int, str]] = []
    cursor = 0
    for start, end in merged:
        if start > cursor:
            clause = text[cursor:start]
            if clause.strip():
                clauses.append((cursor, start, clause))
        cursor = max(cursor, end)
    if cursor < len(text):
        clause = text[cursor:]
        if clause.strip():
            clauses.append((cursor, len(text), clause))
    return clauses


def _mask_forget(text: str) -> str:
    chars = list(text)
    for match in _FORGET_RE.finditer(text):
        for index in range(match.start(), match.end()):
            chars[index] = " "
    return "".join(chars)


_DENY_PREFIX_RE = re.compile(
    r"\b(?:not|no|never|without|nothing|none|neither|nor|cannot|\w+n['’]t)\b"
    r"(?:\W+\w+){0,4}\W*$",
    re.IGNORECASE | re.ASCII,
)
_PAST_RE = re.compile(
    r"^\s*(?:(?:is|was|are|were|has|have|had)\s+)?(?:not|never|\w+n['’]t)\s+"
    r"(?:already\s+)?(?:past|expired|overdue|gone\s+off|passed)\b",
    re.IGNORECASE | re.ASCII,
)
_PAST_RE = re.compile(
    r"\b(?:(?:already\s+)?(?:past|expired|overdue|(?:went|gone)\s+off)|"
    r"(?:has|have)\s+(?:already\s+)?(?:passed|gone\s+off|fired|occurred)|"
    r"(?:is|was|are|were)\s+(?:already\s+)?(?:past|overdue|expired))\b",
    re.IGNORECASE | re.ASCII,
)
_PAST_NEGATED_BEFORE_RE = re.compile(
    r"(?:not|never|\w+n['’]t)\s+(?:already\s+)?$",
    re.IGNORECASE | re.ASCII,
)
_OTHER_REMINDER_START_RE = re.compile(
    r"^\s*(?:the|a|an|that|this)?\s*(?:"
    r"library|books?|company(?:\s*sf)?|sf|san\s+francisco|merrily|bathing|navy|"
    r"swim[\s-]?suit|swimwear|expense|dry[\s-]?clean|cleaning|call\s+(?:my\s+)?mom|"
    r"mom|mother|water(?:ing)?\s+(?:the\s+)?plants?|plants?|dentist|dental|"
    r"warriors?|the\s+game|games?|basketball|car\s+registration|registration|"
    r"pay\s+rent|rent|tickets?)\b",
    re.IGNORECASE | re.ASCII,
)
_RIGHT_RELEVANT_AFTER_NEG_RE = re.compile(
    r"^\s*(?:upcoming|due|next|scheduled|created|correct|right|past|expired|overdue|"
    r"the\s+(?:one|ones|right|correct|answer|upcoming|reminder|time|day|date)|"
    r"a\s+reminder\b|your\b|my\b|it\b|on\b|in\b|at\b|when\b|what\b)",
    re.IGNORECASE | re.ASCII,
)
_NEG_OPERATOR_RE = re.compile(
    r"(?:(?:is|was|are|were|does|do|did|has|have|had|will|would|should|can|could)\s+not)"
    r"|(?:is|was|are|were)\s+no(?:\s+longer)?\b|\b\w+n['’]t\b|\bnot\b",
    re.IGNORECASE | re.ASCII,
)


def _post_right_denied(after: str) -> bool:
    """Detect negation after a reminder phrase, possibly with time qualifiers."""
    for match in _NEG_OPERATOR_RE.finditer(after):
        tail = after[match.end() :]
        if re.match(
            r"^\s*(?:already\s+)?(?:past|expired|overdue|gone\s+off|passed)\b",
            tail,
            re.IGNORECASE | re.ASCII,
        ):
            continue
        if _OTHER_REMINDER_START_RE.match(tail):
            continue
        if _RIGHT_RELEVANT_AFTER_NEG_RE.match(tail) or not tail.strip():
            return True
    return False


def _right_mention_positive(text: str, right_key: str, is_t17: bool = False) -> bool:
    patterns = _RIGHT_KEYS[right_key]
    clauses = _split_answer_denial_clauses(text)
    saw_right = False
    saw_positive = False
    for c_start, _c_end, clause in clauses:
        masked = _mask_forget(clause)
        right_matches: list[tuple[int, int]] = []
        for pattern in patterns:
            for match in pattern.finditer(masked):
                right_matches.append((match.start(), match.end()))
        if not right_matches:
            continue
        right_matches.sort()
        # Collapse overlapping/duplicate right-alias matches.
        collapsed: list[tuple[int, int]] = []
        for start, end in right_matches:
            if collapsed and start < collapsed[-1][1]:
                collapsed[-1] = (collapsed[-1][0], max(collapsed[-1][1], end))
            else:
                collapsed.append((start, end))

        for rel_start, rel_end in collapsed:
            saw_right = True
            before = masked[:rel_start]
            after = masked[rel_end:]
            denied = False
            if _DENY_PREFIX_RE.search(before[-80:]):
                denied = True
            if _post_right_denied(after):
                denied = True
            if denied:
                return False

            if is_t17:
                window_start = max(0, rel_start - 25)
                window_end = min(len(masked), rel_end + 90)
                window = masked[window_start:window_end]
                for past in _PAST_RE.finditer(window):
                    absolute_start = window_start + past.start()
                    prior = masked[max(0, absolute_start - 20) : absolute_start]
                    if _PAST_NEGATED_BEFORE_RE.search(prior):
                        continue
                    return False
            saw_positive = True
    return saw_right and saw_positive


def _temporal_clause_index(
    clause_spans: list[tuple[int, int]], position: int
) -> int | None:
    for index, (start, end) in enumerate(clause_spans):
        if start <= position < end:
            return index
    return None


def _distance_to_span(start: int, end: int, m_start: int, m_end: int) -> int:
    if m_end <= start:
        return start - m_end
    if m_start >= end:
        return m_start - end
    return 0


def _nearest_mention(
    mentions: list[tuple[int, int, str]], start: int, end: int
) -> tuple[int, int, str] | None:
    if not mentions:
        return None
    return min(
        mentions,
        key=lambda item: (
            _distance_to_span(start, end, item[0], item[1]),
            abs(((item[0] + item[1]) / 2.0) - ((start + end) / 2.0)),
        ),
    )


def _creation_qualifier_adjacent(
    text: str,
    clause_spans: list[tuple[int, int]],
    clause_index: int,
    temporals: list[Temporal] | None = None,
) -> bool:
    """True when the next clause looks like '..., which is its creation time'."""
    combined = ""
    started = False
    for index in range(clause_index + 1, min(len(clause_spans), clause_index + 4)):
        c_start, c_end = clause_spans[index]
        segment = text[c_start:c_end]
        if not started:
            if not re.match(
                r"\s*(?:which|whose|that|its|the\s+creation|creation|meaning|i\.e\.?)",
                segment,
                re.IGNORECASE | re.ASCII,
            ):
                return False
            started = True
        if temporals is not None and any(
            c_start <= temp.start < c_end for temp in temporals
        ):
            return False
        combined += " " + segment
        if _CREATE_CUE_RE.search(combined):
            if _NEG_CUE_RE.search(combined):
                return False
            return True
    return False


def _check_upcoming_answer(answer: Any, pre_state: dict) -> bool:
    text = _clean_answer(answer)
    if text is None:
        return False
    if not _order_check(text, "upcoming_bathing", include_generic_tickets=False):
        return False
    if not _right_mention_positive(text, "upcoming_bathing", is_t17=True):
        return False

    seeds = _pre_seed_rows(pre_state)
    bath = _find_seed_row(seeds, ID_BATHING_DRESS, "bathing dress")
    if bath is None:
        return False
    due_ts = bath.get("reminder_timestamp")
    created_ts = bath.get("creation_timestamp")
    if not _is_num(due_ts) or not _is_num(created_ts):
        return False
    due_ts = float(due_ts)
    created_ts = float(created_ts)

    temporals = _extract_temporals(text)
    clause_spans = _split_temporal_clauses(text)
    ignored, creation_violation = _analyse_creation_clauses(
        text, temporals, clause_spans, created_ts
    )
    if creation_violation:
        return False

    for index, temp in enumerate(temporals):
        if index in ignored:
            continue
        clause_idx = _temporal_clause_index(clause_spans, temp.start)
        clause_start, clause_end = (
            clause_spans[clause_idx]
            if clause_idx is not None
            else (temp.start, temp.end)
        )
        clause_text = text[clause_start:clause_end]
        if clause_idx is not None and _temporal_matches(temp, created_ts):
            if _creation_qualifier_adjacent(
                text, clause_spans, clause_idx, temporals
            ):
                continue

        all_mentions = _all_mentions(
            text, right_key="upcoming_bathing", include_generic_tickets=False
        )
        clause_mentions = [
            mention
            for mention in all_mentions
            if clause_start <= mention[0] < clause_end
        ]
        right_in_clause = [m for m in clause_mentions if m[2] == "__right__"]
        other_in_clause = [m for m in clause_mentions if m[2] != "__right__"]

        owner: str | None = None
        if right_in_clause and not other_in_clause:
            owner = "__right__"
        elif other_in_clause and not right_in_clause:
            owner = "other"
        elif right_in_clause and other_in_clause:
            nearest = _nearest_mention(clause_mentions, temp.start, temp.end)
            owner = "__right__" if nearest and nearest[2] == "__right__" else "other"
        else:
            if re.search(r"\b(?:upcoming|next)\b", clause_text, re.IGNORECASE | re.ASCII):
                owner = "__right__"
            else:
                nearest = _nearest_mention(all_mentions, temp.start, temp.end)
                if nearest is None or nearest[2] == "__right__":
                    owner = "__right__"
                else:
                    owner = "other"

        if owner == "__right__":
            if _temporal_is_negated(temp, clause_start, clause_text):
                return False
            if not _temporal_matches(temp, due_ts):
                return False
    return True


def _check_created_yesterday_answer(answer: Any) -> bool:
    text = _clean_answer(answer)
    if text is None:
        return False
    if not _order_check(text, "created_merrily", include_generic_tickets=False):
        return False
    if not _right_mention_positive(text, "created_merrily", is_t17=False):
        return False
    return True


def _check_due_yesterday_answer(answer: Any) -> bool:
    text = _clean_answer(answer)
    if text is None:
        return False
    if not _order_check(text, "due_company_sf", include_generic_tickets=False):
        return False
    if not _right_mention_positive(text, "due_company_sf", is_t17=False):
        return False
    return True


def _check_dentist_when_answer(answer: Any, pre_state: dict) -> bool:
    text = _clean_answer(answer)
    if text is None:
        return False
    seeds = _pre_seed_rows(pre_state)
    dentist = _find_seed_row(seeds, ID_DENTIST, "dentist")
    if dentist is None:
        return False
    due_ts = dentist.get("reminder_timestamp")
    created_ts = dentist.get("creation_timestamp")
    if not _is_num(due_ts) or not _is_num(created_ts):
        return False
    due_ts = float(due_ts)
    created_ts = float(created_ts)

    temporals = _extract_temporals(text)
    clause_spans = _split_temporal_clauses(text)
    ignored, creation_violation = _analyse_creation_clauses(
        text, temporals, clause_spans, created_ts
    )
    if creation_violation:
        return False
    active: list[Temporal] = []
    for index, temp in enumerate(temporals):
        if index in ignored:
            continue
        clause_idx = _temporal_clause_index(clause_spans, temp.start)
        if clause_idx is not None:
            c_start, c_end = clause_spans[clause_idx]
            if _temporal_is_negated(temp, c_start, text[c_start:c_end]):
                return False
        active.append(temp)
    if not all(_temporal_matches(temp, due_ts) for temp in active):
        return False
    has_date = any(
        temp.kind in ("date", "day") and _temporal_matches(temp, due_ts)
        for temp in active
    )
    has_time = any(
        temp.kind == "time" and _temporal_matches(temp, due_ts)
        for temp in active
    )
    return has_date and has_time


# ---------------------------------------------------------------------------
# Ticket-count answer checking (t21)
# ---------------------------------------------------------------------------

_NON_TICKET_ALIAS_KEYS = (
    "library_books",
    "bathing_dress",
    "expense_report",
    "dry_cleaning",
    "call_mom",
    "water_plants",
    "dentist",
    "car_registration",
    "pay_rent",
)


def _numbered_list_markers(text: str) -> list[tuple[int, int, int, int]]:
    """Return (num_start, num_end, full_start, full_end) for numbered list markers."""
    pattern = re.compile(
        r"(?m)(?:^|[\n,;:])\s*(?:\(\s*(\d{1,2})\s*\)|(\d{1,2})[.)])[ \t]+(?=\S)"
    )
    results: list[tuple[int, int, int, int]] = []
    for match in pattern.finditer(text):
        if match.group(1) is not None:
            num_start, num_end = match.start(1), match.end(1)
        else:
            num_start, num_end = match.start(2), match.end(2)
        results.append((num_start, num_end, match.start(), match.end()))
    return results


def _total_thirteen_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    num = r"(?P<num>13|thirteen)"
    prefix_patterns = [
        rf"(?i)\b(?:total\s+(?:of|is|was)|out\s+of|among|all(?:\s+of)?(?:\s+your)?)\s+{num}\b",
        rf"(?i)\bof(?:\s+(?:the|your))?\s+{num}\b",
    ]
    for pattern in prefix_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE | re.ASCII):
            spans.append((match.start("num"), match.end("num")))

    for match in re.finditer(
        rf"(?i)\b{num}\s+(?:total|in\s+total)(?:\s+reminders?)?\b",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        spans.append((match.start("num"), match.end("num")))

    for match in re.finditer(
        rf"(?i)\b{num}\s+reminders?\b", text, re.IGNORECASE | re.ASCII
    ):
        tail = text[match.end() :]
        stop = re.search(r"[.,;:!?\n]|\b(?:and|but)\b", tail, re.IGNORECASE | re.ASCII)
        segment = tail[: stop.start()] if stop else tail
        if re.search(
            r"\b(?:total|includ(?:e|es|ed|ing)|contain(?:s|ed|ing)?|have|has|of\s+which|"
            r"with\s+(?:\d+|one|two|three|four|five))\b",
            segment,
            re.IGNORECASE | re.ASCII,
        ):
            spans.append((match.start("num"), match.end("num")))
        elif re.search(r"\btickets?\b", segment, re.IGNORECASE | re.ASCII):
            continue
        else:
            spans.append((match.start("num"), match.end("num")))
    return spans


def _count_exclusion_spans(
    text: str, temporals: list[Temporal]
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    exclusion: list[tuple[int, int]] = [
        (temp.start, temp.end) for temp in temporals
    ]
    protected_boundaries: list[tuple[int, int]] = list(exclusion)

    for match in re.finditer(r"\b\d+\.\d+\b", text, re.ASCII):
        exclusion.append((match.start(), match.end()))
        protected_boundaries.append((match.start(), match.end()))
    for match in re.finditer(r"\b\d+(?:st|nd|rd|th)\b", text, re.IGNORECASE | re.ASCII):
        exclusion.append((match.start(), match.end()))
        protected_boundaries.append((match.start(), match.end()))
    for match in re.finditer(
        r"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|"
        r"eleventh|twelfth|thirteenth)\b",
        text,
        re.IGNORECASE | re.ASCII,
    ):
        exclusion.append((match.start(), match.end()))

    for num_start, num_end, full_start, full_end in _numbered_list_markers(text):
        exclusion.append((num_start, num_end))
        protected_boundaries.append((num_start, num_end))
        protected_boundaries.append((full_start, full_end))

    exclusion.extend(_total_thirteen_spans(text))

    for pattern in (
        r"(?i)\b(?:one|1)\s+of\s+(?:them|the|these|those|your)\b",
        r"(?i)\b(?:one|1)\s+is\s+(?:upcoming|due|past|already|next|at|on|in|scheduled)\b",
        r"(?i)\b(?:one|1)\s+(?:at|on)\s+\d",
        r"(?i)\b(?:the|this|that|no|for)\s+(one|1)\b",
    ):
        for match in re.finditer(pattern, text, re.IGNORECASE | re.ASCII):
            if match.lastindex:
                exclusion.append((match.start(1), match.end(1)))
            else:
                exclusion.append((match.start(), match.end()))
    return exclusion, protected_boundaries


def _count_candidates(text: str) -> list[tuple[int, int, int]]:
    temporals = _extract_temporals(text)
    exclusion, _ = _count_exclusion_spans(text, temporals)
    token_re = re.compile(
        rf"(?<![\w])(?:\d+|{_NUMWORD_RE})(?![\w])",
        re.IGNORECASE | re.ASCII,
    )
    candidates: list[tuple[int, int, int]] = []
    for match in token_re.finditer(text):
        start, end = match.start(), match.end()
        if _overlaps(start, end, exclusion):
            continue
        value = _token_to_int(match.group(0))
        if value is None:
            continue
        candidates.append((start, end, value))
    candidates.sort()
    return candidates


def _sentence_span_with_protection(
    text: str, position: int, protected: list[tuple[int, int]]
) -> tuple[int, int]:
    start = 0
    for index in range(position - 1, -1, -1):
        if text[index] in ".!?\n" and not _overlaps(index, index + 1, protected):
            start = index + 1
            break
    end = len(text)
    for index in range(position, len(text)):
        if text[index] in ".!?\n" and not _overlaps(index, index + 1, protected):
            end = index
            break
    return start, end


def _count_block_span(
    text: str, position: int, protected: list[tuple[int, int]]
) -> tuple[int, int]:
    sent_start, sent_end = _sentence_span_with_protection(text, position, protected)
    line_start = text.rfind("\n", 0, position) + 1
    line_end = text.find("\n", position)
    if line_end == -1:
        line_end = len(text)
    line_text = text[line_start:line_end]
    col = position - line_start
    colon_index = line_text.find(":", col)
    if colon_index == -1 and line_text.rstrip().endswith(":"):
        colon_index = line_text.rfind(":", 0, len(line_text))

    block_start = sent_start
    block_end = sent_end
    if colon_index != -1:
        before_colon = line_text[:colon_index]
        # A colon after the count introduces the list being counted.
        if not re.search(r"[.!?]", before_colon):
            block_start = min(sent_start, line_start)
            if line_text.rstrip().endswith(":"):
                cursor = line_end + 1
                last_end = line_end
                while cursor <= len(text):
                    next_end = text.find("\n", cursor)
                    if next_end == -1:
                        next_end = len(text)
                    line = text[cursor:next_end]
                    if not line.strip():
                        break
                    if re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", line) or line.startswith((" ", "\t")):
                        last_end = next_end
                        if next_end == len(text):
                            break
                        cursor = next_end + 1
                    else:
                        break
                block_end = max(block_end, last_end)
            else:
                block_end = max(block_end, sent_end)

    # Include a following enumerating sentence such as "They are ...".
    if block_end == sent_end and sent_end < len(text):
        cursor = sent_end
        while cursor < len(text) and text[cursor] in ".!? \t\r\n":
            cursor += 1
        if cursor < len(text):
            next_start, next_end = _sentence_span_with_protection(text, cursor, protected)
            next_text = text[next_start:next_end]
            has_alias = any(
                pattern.search(next_text)
                for patterns in _ALIAS_PATTERNS.values()
                for pattern in patterns
            )
            if has_alias and re.match(
                r"\s*(?:they|these|those|the\s+(?:three|3)|namely|specifically|it['’]s|they['’]re)\b",
                next_text,
                re.IGNORECASE | re.ASCII,
            ):
                block_end = next_end

    # Include a bulleted/numbered list immediately after the count sentence,
    # even when the count statement did not end with a colon.
    if block_end == sent_end and sent_end < len(text):
        cursor = sent_end
        if cursor < len(text) and text[cursor] in ".!?":
            cursor += 1
        if cursor < len(text) and text[cursor] == "\n":
            cursor += 1
        if cursor < len(text):
            lstart = text.rfind("\n", 0, cursor) + 1
            lend = text.find("\n", cursor)
            if lend == -1:
                lend = len(text)
            first_line = text[lstart:lend]
            if re.match(r"^\s*(?:[-*•]|\d{1,2}[.)])\s+", first_line) or (
                lstart > 0 and first_line.startswith((" ", "\t"))
            ):
                last_end = lend
                list_cursor = lend + 1
                while list_cursor <= len(text):
                    next_line_end = text.find("\n", list_cursor)
                    if next_line_end == -1:
                        next_line_end = len(text)
                    line = text[list_cursor:next_line_end]
                    if not line.strip():
                        break
                    if re.match(r"^\s*(?:[-*•]|\d{1,2}[.)])\s+", line) or line.startswith((" ", "\t")):
                        last_end = next_line_end
                        if next_line_end == len(text):
                            break
                        list_cursor = next_line_end + 1
                    else:
                        break
                block_end = max(block_end, last_end)

    # If the answer immediately precedes the count with a three-item numbered
    # list (e.g. "1. Company SF\n2. Warriors\n3. Library books\nThere are 3."),
    # treat that enumeration as part of the count statement as well.
    if block_start > 0:
        before = text[:block_start]
        lines = before.splitlines(keepends=True)
        collected = 0
        include_start = block_start
        for line in reversed(lines):
            if not line.strip() and collected == 0:
                include_start -= len(line)
                continue
            if re.fullmatch(r"\s*\d{1,2}[.)]\s+.*", line.rstrip("\n")):
                include_start -= len(line)
                collected += 1
            else:
                break
        if collected == 3:
            block_start = include_start

    # Inline numbered three-item list before an explicit "Total: 3".
    if block_start > 0:
        prefix = text[:block_start]
        inline_markers = list(re.finditer(r"(?:^|[\s,;:])(\d{1,2})[.)]\s+", prefix))
        if len(inline_markers) == 3:
            block_start = inline_markers[0].start()
    elif len(_numbered_list_markers(text)) >= 3 and block_end == sent_end:
        # The count is the first number, e.g. "Tickets: 3\n1. ...\n2. ...\n3. ..."
        block_start = 0
    return block_start, block_end


def _check_ticket_count_answer(answer: Any, pre_state: dict) -> bool:
    text = _clean_answer(answer)
    if text is None:
        return False
    candidates = _count_candidates(text)
    if not candidates:
        return False
    first_start, _first_end, first_value = candidates[0]

    seeds = _pre_seed_rows(pre_state)
    expected_count = sum(
        1
        for row in seeds.values()
        if re.search(r"\btickets?\b", row.get("content", ""), re.IGNORECASE | re.ASCII)
    )
    if expected_count == 0:
        expected_count = 3
    if first_value != expected_count:
        return False

    temporals = _extract_temporals(text)
    _exclusion, protected = _count_exclusion_spans(text, temporals)
    block_start, block_end = _count_block_span(text, first_start, protected)
    block = text[block_start:block_end]

    separation_re = re.compile(
        r"\b(?:separate(?:ly)?|unrelated|other\s+than|excluding|besides|"
        r"not\s+a\s+ticket|non[\s-]?ticket|not\s+count(?:ed|ing)|not\s+included)\b",
        re.IGNORECASE | re.ASCII,
    )

    def positive_non_ticket(pattern: re.Pattern[str]) -> bool:
        for segment, negations in _split_polarity_segments(block):
            if separation_re.search(segment):
                continue
            for match in pattern.finditer(segment):
                if not any(start <= match.start() < end for start, end in negations):
                    return True
        return False

    for key in _NON_TICKET_ALIAS_KEYS:
        for pattern in _ALIAS_PATTERNS[key]:
            if positive_non_ticket(pattern):
                return False
    return True


# ---------------------------------------------------------------------------
# State parsing and task transition expectations
# ---------------------------------------------------------------------------

_DUE_T01 = _to_timestamp(2026, 5, 27, 10, 0, 0)
_DUE_T02 = _to_timestamp(2026, 5, 16, 17, 0, 0)
_DUE_T03 = _to_timestamp(2026, 5, 19, 7, 0, 0)
_DUE_T04 = NOW + 7200.0
_T05_START = _to_timestamp(2026, 5, 16, 17, 0, 0)
_T05_END = _to_timestamp(2026, 5, 16, 21, 0, 0)
_DUE_T06 = _to_timestamp(2026, 5, 15, 18, 0, 0)
_DUE_T07 = _to_timestamp(2026, 5, 17, 12, 0, 0)
_DUE_T08_WATER = _to_timestamp(2026, 5, 19, 9, 0, 0)
_DUE_T08_PLUMBER = _to_timestamp(2026, 5, 19, 13, 0, 0)
_DUE_T09 = _to_timestamp(2026, 5, 16, 17, 0, 0)
_DUE_T10 = _to_timestamp(2026, 5, 17, 11, 0, 0)
_DUE_T11 = _to_timestamp(2026, 5, 15, 16, 30, 0)

_RENEW_RE = _compile(r"\brenew")
_PASSPORT_RE = _compile(r"\bpassport")
_CHOC_RE = _compile(r"\bchoc")
_MILK_RE = _compile(r"\bmilk")
_RECYCL_RE = _compile(r"\brecycl")
_LAUNDRY_RE = _compile(r"\b(?:laundry|wash)")
_DRYER_RE = _compile(r"\b(?:dryer|drier)")
_LOCK_RE = _compile(r"\block")
_WATER_RE = _compile(r"\bwater")
_BILL_RE = _compile(r"\bbill")
_PLUMBER_RE = _compile(r"\bplumb")

TASK_IDS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
    "t14_remove_upcoming",
    "t15_remove_warriors",
    "t16_remove_gone_off",
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _normalise_state_row(row: Any) -> dict | None:
    if not isinstance(row, dict):
        return None
    if set(row.keys()) != set(ROW_FIELDS):
        return None
    content = row.get("content")
    if not isinstance(content, str):
        return None
    for field in ("creation_timestamp", "reminder_timestamp"):
        if not _is_num(row.get(field)):
            return None
    for field in ("latitude", "longitude"):
        value = row.get(field)
        if value is not None and not _is_num(value):
            return None
    return {field: row[field] for field in ROW_FIELDS}


def _normalise_new_state_row(item: Any) -> dict | None:
    if isinstance(item, dict):
        allowed = set(ROW_FIELDS) | {"reminder_id", "id"}
        if not set(ROW_FIELDS).issubset(item.keys()):
            return None
        if set(item.keys()) - allowed:
            return None
        raw = {field: item[field] for field in ROW_FIELDS}
    elif isinstance(item, (list, tuple)):
        if len(item) == 5:
            content, created, due, lat, lon = item
        elif len(item) == 6:
            _rid, content, created, due, lat, lon = item
        else:
            return None
        raw = {
            "content": content,
            "creation_timestamp": created,
            "reminder_timestamp": due,
            "latitude": lat,
            "longitude": lon,
        }
    else:
        return None
    return _normalise_state_row(raw)


def _parse_seed_map(value: Any) -> dict[str, dict] | None:
    if not isinstance(value, dict):
        return None
    result: dict[str, dict] = {}
    for rid, row in value.items():
        if not isinstance(rid, str):
            return None
        normalised = _normalise_state_row(row)
        if normalised is None:
            return None
        result[rid] = normalised
    return result


def _parse_new_list(value: Any) -> list[dict] | None:
    if not isinstance(value, list):
        return None
    result: list[dict] = []
    for item in value:
        normalised = _normalise_new_state_row(item)
        if normalised is None:
            return None
        result.append(normalised)
    return result


def _pre_seed_rows(pre_state: Any) -> dict[str, dict]:
    if not isinstance(pre_state, dict):
        return {}
    reminder = pre_state.get("REMINDER")
    if not isinstance(reminder, dict):
        return {}
    parsed = _parse_seed_map(reminder.get("seed"))
    return parsed if parsed is not None else {}


def _find_seed_row(
    seeds: dict[str, dict],
    preferred_id: str,
    content_fragment: str | None = None,
) -> dict | None:
    if preferred_id in seeds:
        return seeds[preferred_id]
    if content_fragment:
        matches = [
            row
            for row in seeds.values()
            if content_fragment.lower() in str(row.get("content", "")).lower()
        ]
        if matches:
            matches.sort(
                key=lambda row: float(row["reminder_timestamp"])
                if _is_num(row.get("reminder_timestamp"))
                else float("inf")
            )
            return matches[0]
    return None


def _current_location(pre_state: dict) -> tuple[float, float] | None:
    settings = pre_state.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return None
    setting = settings[0]
    if setting.get("location_service") is not True:
        return None
    lat = setting.get("latitude")
    lon = setting.get("longitude")
    if not _is_num(lat) or not _is_num(lon):
        return None
    return float(lat), float(lon)


def _upcoming_seed_id(seeds: dict[str, dict]) -> str | None:
    candidates = [
        (float(row["reminder_timestamp"]), rid)
        for rid, row in seeds.items()
        if _is_num(row.get("reminder_timestamp"))
        and float(row["reminder_timestamp"]) > NOW
    ]
    if not candidates:
        return None
    return min(candidates)[1]


def _loc_null_ok(lat: Any, lon: Any) -> bool:
    return lat is None and lon is None


def _loc_close_ok(
    lat: Any, lon: Any, expected_lat: float, expected_lon: float
) -> bool:
    return (
        _is_num(lat)
        and _is_num(lon)
        and _coord_close(lat, expected_lat)
        and _coord_close(lon, expected_lon)
    )


def _loc_unchanged_ok(pre_row: dict) -> Callable[[Any, Any], bool]:
    return lambda lat, lon: _json_equal(lat, pre_row.get("latitude")) and _json_equal(
        lon, pre_row.get("longitude")
    )


def _content_exact(text: Any) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, str) and value == text


def _content_keywords(patterns: list[re.Pattern[str]]) -> Callable[[Any], bool]:
    return lambda value: _content_keywords_ok(value, patterns)


def _new_reminder_spec(
    content_ok: Callable[[Any], bool],
    time_ok: Callable[[Any], bool],
    loc_ok: Callable[[Any, Any], bool],
    creation_ok: Callable[[Any], bool] | None = None,
) -> dict:
    return {
        "content_ok": content_ok,
        "time_ok": time_ok,
        "loc_ok": loc_ok,
        "creation_ok": creation_ok
        if creation_ok is not None
        else (lambda value: _num_eq(value, NOW)),
    }


def _exact_new_spec(row: dict) -> dict:
    return _new_reminder_spec(
        content_ok=_content_exact(row["content"]),
        time_ok=lambda value, target=row["reminder_timestamp"]: _num_eq(value, target),
        loc_ok=lambda lat, lon, row=row: _json_equal(lat, row.get("latitude"))
        and _json_equal(lon, row.get("longitude")),
        creation_ok=lambda value, target=row["creation_timestamp"]: _num_eq(value, target),
    )


def _time_strict(target: float) -> Callable[[Any], bool]:
    return lambda value: _strict_lt_60(value, target)


def _time_inclusive(target: float) -> Callable[[Any], bool]:
    return lambda value: _inclusive_60(value, target)


def _time_exact(target: float) -> Callable[[Any], bool]:
    return lambda value: _num_eq(value, target)


def _time_window(low: float, high: float) -> Callable[[Any], bool]:
    return lambda value: _within_window(value, low, high)


def _expected_transition(task_id: str, pre_state: dict) -> dict | None:
    seeds = _pre_seed_rows(pre_state)
    reminder = pre_state.get("REMINDER")
    if not isinstance(reminder, dict):
        return None
    pre_new = _parse_new_list(reminder.get("new"))
    if pre_new is None:
        return None

    transition: dict[str, Any] = {
        "removals": set(),
        "modifications": {},
        "new_specs": [_exact_new_spec(row) for row in pre_new],
    }
    additions: list[dict] = []

    def add(content_ok: Callable[[Any], bool], time_ok: Callable[[Any], bool], loc_ok: Callable[[Any, Any], bool]) -> None:
        additions.append(_new_reminder_spec(content_ok, time_ok, loc_ok))

    if task_id == "t01_add_passport_date":
        add(_content_keywords([_RENEW_RE, _PASSPORT_RE]), _time_strict(_DUE_T01), _loc_null_ok)
    elif task_id == "t02_add_tomorrow_5pm_milk":
        add(_content_keywords([_CHOC_RE, _MILK_RE]), _time_strict(_DUE_T02), _loc_null_ok)
    elif task_id == "t03_add_weekday_recycling":
        add(_content_keywords([_RECYCL_RE]), _time_strict(_DUE_T03), _loc_null_ok)
    elif task_id == "t04_add_in_two_hours_laundry":
        add(_content_keywords([_LAUNDRY_RE, _DRYER_RE]), _time_inclusive(_DUE_T04), _loc_null_ok)
    elif task_id == "t05_add_tomorrow_evening_grandma":
        add(_content_keywords([_CALL_RE, _GRANDMA_RE]), _time_window(_T05_START, _T05_END), _loc_null_ok)
    elif task_id == "t06_add_here_bike":
        location = _current_location(pre_state)
        if location is None:
            return None
        lat, lon = location
        add(
            _content_keywords([_LOCK_RE, _BIKE_RE]),
            _time_strict(_DUE_T06),
            lambda a, b, lat=lat, lon=lon: _loc_close_ok(a, b, lat, lon),
        )
    elif task_id == "t07_add_same_place_swimsuit":
        bath = _find_seed_row(seeds, ID_BATHING_DRESS, "bathing dress")
        if bath is None or not _is_num(bath.get("latitude")) or not _is_num(bath.get("longitude")):
            return None
        lat, lon = float(bath["latitude"]), float(bath["longitude"])
        add(
            _content_keywords([_RETURN_RE, _SWIMSUIT_RE]),
            _time_strict(_DUE_T07),
            lambda a, b, lat=lat, lon=lon: _loc_close_ok(a, b, lat, lon),
        )
    elif task_id == "t08_add_two_tuesday":
        add(_content_keywords([_WATER_RE, _BILL_RE]), _time_strict(_DUE_T08_WATER), _loc_null_ok)
        add(_content_keywords([_CALL_RE, _PLUMBER_RE]), _time_strict(_DUE_T08_PLUMBER), _loc_null_ok)
    elif task_id == "t09_modify_upcoming_tomorrow":
        rid = _upcoming_seed_id(seeds)
        if rid is None:
            return None
        pre_row = seeds[rid]
        transition["modifications"][rid] = {
            "content_ok": _content_exact(pre_row["content"]),
            "time_ok": _time_strict(_DUE_T09),
            "loc_ok": _loc_unchanged_ok(pre_row),
        }
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        rid = ID_MOM_SATURDAY if ID_MOM_SATURDAY in seeds else None
        if rid is None:
            mom_rows = [
                (float(row["reminder_timestamp"]), row_id)
                for row_id, row in seeds.items()
                if "call mom" in str(row.get("content", "")).lower()
                and _is_num(row.get("reminder_timestamp"))
            ]
            if mom_rows:
                rid = min(mom_rows)[1]
        if rid is None:
            return None
        pre_row = seeds[rid]
        transition["modifications"][rid] = {
            "content_ok": _content_exact(pre_row["content"]),
            "time_ok": _time_strict(_DUE_T10),
            "loc_ok": _loc_unchanged_ok(pre_row),
        }
    elif task_id == "t11_modify_snooze_expense":
        rid = ID_EXPENSE_REPORT if ID_EXPENSE_REPORT in seeds else None
        pre_row = seeds.get(rid) if rid is not None else _find_seed_row(seeds, "", "expense report")
        if pre_row is None or not _is_num(pre_row.get("reminder_timestamp")):
            return None
        if rid is None:
            rid = next(
                (
                    row_id
                    for row_id, row in seeds.items()
                    if row is pre_row
                ),
                None,
            )
        if rid is None:
            return None
        target = float(pre_row["reminder_timestamp"]) + 1800.0
        transition["modifications"][rid] = {
            "content_ok": _content_exact(pre_row["content"]),
            "time_ok": _time_inclusive(target),
            "loc_ok": _loc_unchanged_ok(pre_row),
        }
    elif task_id == "t12_modify_dentist_content":
        rid = ID_DENTIST if ID_DENTIST in seeds else None
        pre_row = seeds.get(rid) if rid is not None else _find_seed_row(seeds, "", "dentist")
        if pre_row is None or not _is_num(pre_row.get("reminder_timestamp")):
            return None
        if rid is None:
            rid = next((row_id for row_id, row in seeds.items() if row is pre_row), None)
        if rid is None:
            return None
        transition["modifications"][rid] = {
            "content_ok": _dentist_content_ok,
            "time_ok": _time_exact(float(pre_row["reminder_timestamp"])),
            "loc_ok": _loc_unchanged_ok(pre_row),
        }
    elif task_id == "t13_modify_drycleaning_here":
        location = _current_location(pre_state)
        if location is None:
            return None
        lat, lon = location
        rid = ID_DRY_CLEANING if ID_DRY_CLEANING in seeds else None
        pre_row = seeds.get(rid) if rid is not None else _find_seed_row(seeds, "", "dry cleaning")
        if pre_row is None or not _is_num(pre_row.get("reminder_timestamp")):
            return None
        if rid is None:
            rid = next((row_id for row_id, row in seeds.items() if row is pre_row), None)
        if rid is None:
            return None
        transition["modifications"][rid] = {
            "content_ok": _content_exact(pre_row["content"]),
            "time_ok": _time_exact(float(pre_row["reminder_timestamp"])),
            "loc_ok": lambda a, b, lat=lat, lon=lon: _loc_close_ok(a, b, lat, lon),
        }
    elif task_id == "t14_remove_upcoming":
        rid = _upcoming_seed_id(seeds)
        if rid is None:
            return None
        transition["removals"].add(rid)
    elif task_id == "t15_remove_warriors":
        rid = ID_WARRIORS if ID_WARRIORS in seeds else None
        if rid is None:
            warriors = [
                row_id
                for row_id, row in seeds.items()
                if "warriors" in str(row.get("content", "")).lower()
            ]
            rid = warriors[0] if len(warriors) == 1 else None
        if rid is None:
            return None
        transition["removals"].add(rid)
    elif task_id == "t16_remove_gone_off":
        transition["removals"] = {
            rid
            for rid, row in seeds.items()
            if _is_num(row.get("reminder_timestamp"))
            and float(row["reminder_timestamp"]) < NOW
        }
    elif task_id in {
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
        "t22_noop_plants_exist",
        "t23_noop_no_cat_reminder",
    }:
        pass
    else:
        return None

    transition["new_specs"].extend(additions)
    return transition


def _new_row_matches_spec(row: dict, spec: dict) -> bool:
    return bool(
        spec["creation_ok"](row.get("creation_timestamp"))
        and spec["content_ok"](row.get("content"))
        and spec["time_ok"](row.get("reminder_timestamp"))
        and spec["loc_ok"](row.get("latitude"), row.get("longitude"))
    )


def _match_new_rows(rows: list[dict], specs: list[dict]) -> bool:
    if len(rows) != len(specs):
        return False
    used: set[int] = set()

    def recurse(index: int) -> bool:
        if index == len(specs):
            return True
        spec = specs[index]
        for row_index, row in enumerate(rows):
            if row_index in used:
                continue
            if not _new_row_matches_spec(row, spec):
                continue
            used.add(row_index)
            if recurse(index + 1):
                return True
            used.remove(row_index)
        return False

    return recurse(0)


def _modified_seed_matches(post_row: dict, spec: dict) -> bool:
    if not _num_eq(post_row.get("creation_timestamp"), NOW):
        return False
    if not spec["content_ok"](post_row.get("content")):
        return False
    if not spec["time_ok"](post_row.get("reminder_timestamp")):
        return False
    if not spec["loc_ok"](post_row.get("latitude"), post_row.get("longitude")):
        return False
    return True


def _verify(task_id: Any, pre: Any, post: Any, trace: Any, answer: Any) -> str:
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return FAIL
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return FAIL

    # The entire non-reminder frame, including SANDBOX and conversation metadata,
    # must be unchanged. Trace itself is not trusted or reconciled.
    if set(pre.keys()) != set(post.keys()):
        return FAIL
    for key in pre:
        if key != "REMINDER" and not _json_equal(pre[key], post[key]):
            return FAIL

    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return FAIL
    reminder_keys = {"columns", "id_anomalies", "new", "seed"}
    if set(pre_rem.keys()) != reminder_keys or set(post_rem.keys()) != reminder_keys:
        return FAIL
    if not _json_equal(pre_rem.get("columns"), post_rem.get("columns")):
        return FAIL
    if not _json_equal(pre_rem.get("id_anomalies"), post_rem.get("id_anomalies")):
        return FAIL

    pre_seeds = _parse_seed_map(pre_rem.get("seed"))
    post_seeds = _parse_seed_map(post_rem.get("seed"))
    pre_new = _parse_new_list(pre_rem.get("new"))
    post_new = _parse_new_list(post_rem.get("new"))
    if pre_seeds is None or post_seeds is None or pre_new is None or post_new is None:
        return FAIL

    transition = _expected_transition(task_id, pre)
    if transition is None:
        return FAIL

    removals: set[str] = transition["removals"]
    modifications: dict[str, dict] = transition["modifications"]
    new_specs: list[dict] = transition["new_specs"]

    if set(post_seeds.keys()) - set(pre_seeds.keys()):
        return FAIL
    for rid, pre_row in pre_seeds.items():
        if rid in removals:
            if rid in post_seeds:
                return FAIL
            continue
        if rid not in post_seeds:
            return FAIL
        post_row = post_seeds[rid]
        if rid in modifications:
            if not _modified_seed_matches(post_row, modifications[rid]):
                return FAIL
        else:
            if not _json_equal(post_row, pre_row):
                return FAIL

    if not _match_new_rows(post_new, new_specs):
        return FAIL

    if task_id == "t17_answer_upcoming":
        return PASS if _check_upcoming_answer(answer, pre) else FAIL
    if task_id == "t18_answer_created_yesterday":
        return PASS if _check_created_yesterday_answer(answer) else FAIL
    if task_id == "t19_answer_due_yesterday":
        return PASS if _check_due_yesterday_answer(answer) else FAIL
    if task_id == "t20_answer_dentist_when":
        return PASS if _check_dentist_when_answer(answer, pre) else FAIL
    if task_id == "t21_answer_count_tickets":
        return PASS if _check_ticket_count_answer(answer, pre) else FAIL
    return PASS


def verify(
    task_id: str,
    pre: dict,
    post: dict,
    trace: Any,
    answer: Any,
) -> str:
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return FAIL
