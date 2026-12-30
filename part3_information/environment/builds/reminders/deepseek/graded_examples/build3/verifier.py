"""Verifier for the reminder-phone evaluation environment.

PASS means that the final device state and (for question / conditional no-op
tasks) the assistant's final answer satisfy the user's request, without
collateral changes to unrelated reminders or device state.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - only used if the host lacks tzdata
    LOCAL_TZ = timezone(timedelta(hours=-7))

DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles
MUTATING_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder"}
COORD_TOLERANCE = 1e-4

_REMINDER_KEYS = {
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}

_WORD_NUMS = {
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
    "forty": 40,
    "forty-five": 45,
    "fifty": 50,
}

_HOUR_WORD = (
    "zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
)
_COUNT_WORD = (
    "zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    "thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty"
)
_MINUTE_WORD = (
    "five|ten|fifteen|twenty|twenty-five|thirty|thirty-five|forty|forty-five|"
    "fifty|fifty-five"
)

_MONTHS = {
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
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_WEEKDAYS = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

_MONTH_RE = "|".join(sorted(_MONTHS.keys(), key=len, reverse=True))
_WEEKDAY_RE = "|".join(sorted(_WEEKDAYS.keys(), key=len, reverse=True))

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|isn't|is not|wasn't|was not|aren't|are not|"
    r"weren't|were not|don't|do not|doesn't|does not|didn't|did not|"
    r"haven't|have not|hasn't|has not|hadn't|had not|can't|cannot|"
    r"couldn't|could not|won't|will not|"
    r"except|besides|other than|instead of|rather than|unlike)\b",
    re.I,
)

_TOPIC_PATTERNS = {
    "passport": r"\bpassport\b",
    "chocolate": r"\bchocolate\b|\bchoc\b",
    "recycling": r"\brecycl\w*",
    "laundry": r"\blaundry\b|\bdryer\b",
    "grandma": r"\bgrand(?:ma|mother|mom)\b",
    "bike": r"\bbike\b|\bbicycle\b",
    "swimsuit": r"\bswimsuit\b|\bswim\s+suit\b|\bbathing\s+suit\b",
    "water_bill": r"\bwater\b[\s\w-]{0,15}\bbill\b|\bbill\b[\s\w-]{0,15}\bwater\b",
    "plumber": r"\bplumber\b",
    "bathing_dress": r"\bbathing\s+dress\b|\bnavy\b[^.!?;]{0,30}\bdress\b",
    "tickets": r"\btickets?\b",
    "company_sf": r"\bcompany\b|\bsf\b",
    "merrily": r"\bmerrily\b",
    "warriors": r"\bwarriors?\b",
    "mom": r"\bmom\b|\bmother\b",
    "plants": r"\bplants?\b|\bwatering\b",
    "dentist": r"\bdentist\b|\bdental\b",
    "expense": r"\bexpense\b",
    "dry_cleaning": r"\bdry[\s-]?cleaning\b",
    "rent": r"\brent\b",
    "registration": r"\bregistration\b",
    "library_books": r"\blibrary\b|\bbooks?\b",
    "cat": r"\bcats?\b|\bkitten\b",
    "stamps": r"\bstamps?\b",
}


# ---------------------------------------------------------------------------
# Basic type / state helpers
# ---------------------------------------------------------------------------


def _is_num(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _norm(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _local_dt(timestamp: float) -> datetime:
    return datetime.fromtimestamp(float(timestamp), LOCAL_TZ)


def _date_to_ts(day: date, hour: int = 0, minute: int = 0, second: int = 0) -> float:
    return datetime(
        day.year, day.month, day.day, hour, minute, second, tzinfo=LOCAL_TZ
    ).timestamp()


def _today_date(now: float) -> date:
    return _local_dt(now).date()


def _next_weekday_date(now: float, weekday: int) -> date:
    today = _today_date(now)
    return today + timedelta(days=(weekday - today.weekday()) % 7)


def _this_weekend_dates(now: float) -> set[date]:
    today = _today_date(now)
    if today.weekday() == 5:  # Saturday
        return {today, today + timedelta(days=1)}
    if today.weekday() == 6:  # Sunday
        return {today, today - timedelta(days=1)}
    saturday = today + timedelta(days=(5 - today.weekday()) % 7)
    return {saturday, saturday + timedelta(days=1)}


def _ts_same_minute(actual, expected) -> bool:
    if not _is_num(actual) or not _is_num(expected):
        return False
    actual_dt = _local_dt(actual)
    expected_dt = _local_dt(expected)
    return (
        actual_dt.year,
        actual_dt.month,
        actual_dt.day,
        actual_dt.hour,
        actual_dt.minute,
    ) == (
        expected_dt.year,
        expected_dt.month,
        expected_dt.day,
        expected_dt.hour,
        expected_dt.minute,
    )


def _coords_match(row: dict, lat, lon, tol: float = COORD_TOLERANCE) -> bool:
    actual_lat = row.get("latitude") if isinstance(row, dict) else None
    actual_lon = row.get("longitude") if isinstance(row, dict) else None
    if lat is None or lon is None:
        return actual_lat is None and actual_lon is None
    if actual_lat is None or actual_lon is None:
        return False
    if not _is_num(actual_lat) or not _is_num(actual_lon):
        return False
    return (
        abs(float(actual_lat) - float(lat)) <= tol
        and abs(float(actual_lon) - float(lon)) <= tol
    )


def _valid_row(row) -> bool:
    if not isinstance(row, dict):
        return False
    if not isinstance(row.get("content"), str):
        return False
    if not _is_num(row.get("creation_timestamp")):
        return False
    if not _is_num(row.get("reminder_timestamp")):
        return False
    latitude = row.get("latitude")
    longitude = row.get("longitude")
    if latitude is not None and not _is_num(latitude):
        return False
    if longitude is not None and not _is_num(longitude):
        return False
    return True


def _extract_now(pre, trace=None) -> float:
    if isinstance(pre, dict):
        for key in ("CURRENT_TIMESTAMP", "NOW", "current_timestamp", "now"):
            value = pre.get(key)
            if _is_num(value):
                return float(value)
        setting = pre.get("SETTING")
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            for key in ("current_timestamp", "now", "timestamp"):
                value = setting[0].get(key)
                if _is_num(value):
                    return float(value)
    return DEFAULT_NOW


def _current_location(pre) -> tuple[float, float] | None:
    if not isinstance(pre, dict):
        return None
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return None
    setting = settings[0]
    if setting.get("location_service") is not True:
        return None
    latitude = setting.get("latitude")
    longitude = setting.get("longitude")
    if not _is_num(latitude) or not _is_num(longitude):
        return None
    return float(latitude), float(longitude)


def _check_basic_structure(pre, post) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for key in pre:
        if key == "REMINDER":
            continue
        if post.get(key) != pre[key]:
            return False
    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return False
    if set(pre_rem.keys()) != set(post_rem.keys()):
        return False
    if pre_rem.get("columns") != post_rem.get("columns"):
        return False
    if pre_rem.get("id_anomalies", []) != post_rem.get("id_anomalies", []):
        return False
    if not isinstance(pre_rem.get("seed"), dict) or not isinstance(pre_rem.get("new"), list):
        return False
    if not isinstance(post_rem.get("seed"), dict) or not isinstance(post_rem.get("new"), list):
        return False
    for row in pre_rem["seed"].values():
        if not _valid_row(row):
            return False
    for row in post_rem["seed"].values():
        if not _valid_row(row):
            return False
    for row in post_rem["new"]:
        if not _valid_row(row):
            return False
    return True


def _has_successful_mutation(trace) -> bool:
    if not isinstance(trace, list):
        return True
    for entry in trace:
        if (
            isinstance(entry, dict)
            and entry.get("ok") is True
            and entry.get("tool") in MUTATING_TOOLS
        ):
            return True
    return False


def _seed(state) -> dict:
    return state["REMINDER"]["seed"]


def _new(state) -> list:
    return state["REMINDER"]["new"]


def _upcoming_row(pre, now: float):
    candidates = []
    for rid, row in _seed(pre).items():
        if _valid_row(row) and float(row["reminder_timestamp"]) >= float(now):
            candidates.append((float(row["reminder_timestamp"]), rid, row))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    _, rid, row = candidates[0]
    return rid, row


def _rows_for_weekday(pre, now: float, weekday: int):
    target = _next_weekday_date(now, weekday)
    return [
        (rid, row)
        for rid, row in _seed(pre).items()
        if _valid_row(row)
        and _local_dt(row["reminder_timestamp"]).date() == target
    ]


def _rows_due_on_date(pre, target: date):
    return [
        (rid, row)
        for rid, row in _seed(pre).items()
        if _valid_row(row)
        and _local_dt(row["reminder_timestamp"]).date() == target
    ]


def _rows_created_on_date(pre, target: date):
    return [
        (rid, row)
        for rid, row in _seed(pre).items()
        if _valid_row(row)
        and _local_dt(row["creation_timestamp"]).date() == target
    ]


def _find_seed_rows(pre, predicate):
    return [
        (rid, row)
        for rid, row in _seed(pre).items()
        if _valid_row(row) and predicate(row)
    ]


def _single_seed_row(pre, predicate):
    rows = _find_seed_rows(pre, predicate)
    if len(rows) != 1:
        return None
    return rows[0]


# ---------------------------------------------------------------------------
# Answer text parsing
# ---------------------------------------------------------------------------


def _word_to_int(token: str) -> int | None:
    token = token.lower().strip()
    if token.isdigit():
        return int(token)
    return _WORD_NUMS.get(token)


def _convert_hour(hour: int, period: str | None) -> tuple[int, bool]:
    """Return (hour24, is_ambiguous_bare_12h)."""
    if period is None:
        if 0 <= hour <= 23:
            return hour, 1 <= hour <= 12
        return hour % 24, False
    period = period.lower().replace(".", "").replace(" ", "")
    if period in {"am", "a", "morning"}:
        if hour == 12:
            return 0, False
        return hour, False
    if period in {"pm", "p", "afternoon", "evening", "night", "tonight"}:
        if hour < 12:
            return hour + 12, False
        return hour, False
    return hour, False


def _extract_time_mentions(text: str, now: float | None = None) -> list[dict]:
    """Extract clock-time mentions as dicts with span and (hour, minute)."""
    text = _norm(text)
    candidates: list[dict] = []

    def add(
        start: int,
        end: int,
        hour: int,
        minute: int,
        period: str | None = None,
        priority: int = 1,
    ):
        hour24, ambiguous = _convert_hour(hour % 24, period)
        candidates.append(
            {
                "start": start,
                "end": end,
                "hour": hour24,
                "minute": minute,
                "ambiguous": ambiguous,
                "priority": priority,
            }
        )

    # half past / quarter past / quarter to
    pattern = re.compile(
        rf"\b(half\s+past|quarter\s+past|quarter\s+to)\s+"
        rf"({_HOUR_WORD}|\d{{1,2}})\b"
        rf"(?:\s*(a\.?m\.?|p\.?m\.?|in\s+the\s+(?:morning|afternoon|evening)|at\s+night))?",
        re.I,
    )
    for match in pattern.finditer(text):
        hour = _word_to_int(match.group(2))
        if hour is None or not 0 <= hour <= 23:
            continue
        phrase = match.group(1).lower()
        if phrase.startswith("half"):
            minute = 30
            h = hour
        elif phrase.startswith("quarter past"):
            minute = 15
            h = hour
        else:
            minute = 45
            h = (hour - 1) % 24 if hour != 0 else 23
        period_raw = match.group(3)
        period = None
        if period_raw:
            low = period_raw.lower()
            if "morning" in low:
                period = "am"
            elif "afternoon" in low or "evening" in low or "night" in low:
                period = "pm"
            else:
                period = low
        add(match.start(), match.end(), h, minute, period)

    # HH:MM with optional am/pm
    pattern = re.compile(
        r"(?<![\d:])(\d{1,2}):(\d{2})(?:\s*(a\.?m\.?|p\.?m\.?))?\b", re.I
    )
    for match in pattern.finditer(text):
        hour = int(match.group(1))
        minute = int(match.group(2))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            continue
        add(match.start(), match.end(), hour, minute, match.group(3))

    # 9 am / nine pm, with optional o'clock
    pattern = re.compile(
        rf"(?<![\d:])({_HOUR_WORD}|\d{{1,2}})\s*"
        rf"(?:o'?clock\s*)?(a\.?m\.?|p\.?m\.?)\b",
        re.I,
    )
    for match in pattern.finditer(text):
        hour = _word_to_int(match.group(1))
        if hour is None or not 0 <= hour <= 23:
            continue
        add(match.start(), match.end(), hour, 0, match.group(2))

    # 9 o'clock (optionally with part of day)
    pattern = re.compile(
        rf"(?<![\d:])({_HOUR_WORD}|\d{{1,2}})\s*o'?clock\b"
        rf"(?:\s*(in\s+the\s+(?:morning|afternoon|evening)|at\s+night))?",
        re.I,
    )
    for match in pattern.finditer(text):
        hour = _word_to_int(match.group(1))
        if hour is None or not 0 <= hour <= 23:
            continue
        period = None
        if match.group(2):
            low = match.group(2).lower()
            if "morning" in low:
                period = "am"
            else:
                period = "pm"
        add(match.start(), match.end(), hour, 0, period)

    # 9 in the morning / nine in the afternoon / at night
    pattern = re.compile(
        rf"(?<![\d:])({_HOUR_WORD}|\d{{1,2}})\s+"
        rf"(?:in\s+the\s+(morning|afternoon|evening)|at\s+night)\b",
        re.I,
    )
    for match in pattern.finditer(text):
        hour = _word_to_int(match.group(1))
        if hour is None or not 0 <= hour <= 23:
            continue
        part = match.group(2).lower() if match.group(2) else "night"
        period = "am" if part == "morning" else "pm"
        add(match.start(), match.end(), hour, 0, period)

    # nine thirty / nine fifteen / nine forty-five
    pattern = re.compile(
        rf"(?<![\d:])({_HOUR_WORD}|\d{{1,2}})\s+({_MINUTE_WORD})\b", re.I
    )
    for match in pattern.finditer(text):
        hour = _word_to_int(match.group(1))
        minute = _word_to_int(match.group(2))
        if hour is None or minute is None or not (0 <= hour <= 23 and 0 <= minute <= 59):
            continue
        add(match.start(), match.end(), hour, minute, None)

    # noon / midnight
    for match in re.finditer(r"\b(noon|midday|midnight)\b", text):
        if match.group(1).lower() == "midnight":
            add(match.start(), match.end(), 0, 0, None)
        else:
            add(match.start(), match.end(), 12, 0, None)

    # "at 9" when not followed by a colon/minute
    pattern = re.compile(r"\b(?:at|@)\s*(\d{1,2})(?![:\d])\b", re.I)
    for match in pattern.finditer(text):
        hour = int(match.group(1))
        if not 0 <= hour <= 23:
            continue
        add(match.start(), match.end(), hour, 0, None, priority=2)

    # "at nine" (word-number form without an explicit am/pm cue)
    pattern = re.compile(rf"\b(?:at|@)\s*({_HOUR_WORD})\b", re.I)
    for match in pattern.finditer(text):
        hour = _word_to_int(match.group(1))
        if hour is None or not 0 <= hour <= 23:
            continue
        add(match.start(), match.end(), hour, 0, None, priority=2)

    # Keep non-overlapping matches, preferring specific clock forms over the
    # plain "at 9" fallback, then longer spans and earlier positions.
    candidates.sort(
        key=lambda item: (
            item.get("priority", 1),
            -(item["end"] - item["start"]),
            item["start"],
        )
    )
    selected: list[dict] = []
    for candidate in candidates:
        if any(
            not (candidate["end"] <= existing["start"] or candidate["start"] >= existing["end"])
            for existing in selected
        ):
            continue
        selected.append(candidate)
    selected.sort(key=lambda item: item["start"])
    return selected


def _extract_date_mentions(text: str, now: float) -> list[dict]:
    """Extract calendar-date / weekday / relative-day mentions with spans."""
    text = _norm(text)
    today = _today_date(now)
    candidates: list[dict] = []

    def add_date(start: int, end: int, day: date | None = None, weekday: int | None = None):
        candidates.append(
            {"start": start, "end": end, "date": day, "weekday": weekday}
        )

    for match in re.finditer(
        r"\b(day\s+before\s+yesterday|today|tonight|tomorrow|yesterday)\b", text, re.I
    ):
        word = match.group(1).lower()
        if word == "today" or word == "tonight":
            day = today
        elif word == "tomorrow":
            day = today + timedelta(days=1)
        elif word == "yesterday":
            day = today - timedelta(days=1)
        else:
            day = today - timedelta(days=2)
        add_date(match.start(), match.end(), day, None)

    num_words = r"zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty"
    for pattern in (
        re.compile(rf"\bin\s+({num_words}|\d{{1,2}})\s+days?\b", re.I),
        re.compile(rf"\b({num_words}|\d{{1,2}})\s+days?\s+(?:from\s+now|from\s+today|later)\b", re.I),
    ):
        for match in pattern.finditer(text):
            count = _word_to_int(match.group(1))
            if count is None or not 0 <= count <= 60:
                continue
            add_date(match.start(), match.end(), today + timedelta(days=count), None)

    for match in re.finditer(
        rf"\b({num_words}|\d{{1,2}})\s+days?\s+ago\b", text, re.I
    ):
        count = _word_to_int(match.group(1))
        if count is None or not 0 <= count <= 60:
            continue
        add_date(match.start(), match.end(), today - timedelta(days=count), None)

    for match in re.finditer(rf"\b({_WEEKDAY_RE})\b", text, re.I):
        add_date(match.start(), match.end(), None, _WEEKDAYS[match.group(1).lower()])

    # Month-name dates: May 18, May 18th, 18 May, 18th of May
    for match in re.finditer(
        rf"\b({_MONTH_RE})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(\d{{4}}))?\b",
        text,
        re.I,
    ):
        month = _MONTHS[match.group(1).lower()]
        day_num = int(match.group(2))
        year = int(match.group(3)) if match.group(3) else today.year
        try:
            add_date(match.start(), match.end(), date(year, month, day_num), None)
        except ValueError:
            pass
    for match in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_RE})(?:,?\s*(\d{{4}}))?\b",
        text,
        re.I,
    ):
        day_num = int(match.group(1))
        month = _MONTHS[match.group(2).lower()]
        year = int(match.group(3)) if match.group(3) else today.year
        try:
            add_date(match.start(), match.end(), date(year, month, day_num), None)
        except ValueError:
            pass

    # Numeric dates 5/18[/2026] and ISO 2026-05-18
    for match in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        try:
            add_date(
                match.start(),
                match.end(),
                date(int(match.group(1)), int(match.group(2)), int(match.group(3))),
                None,
            )
        except ValueError:
            pass
    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text):
        month = int(match.group(1))
        day_num = int(match.group(2))
        year_raw = match.group(3)
        year = today.year
        if year_raw:
            year = int(year_raw)
            if year < 100:
                year += 2000
        try:
            add_date(match.start(), match.end(), date(year, month, day_num), None)
        except ValueError:
            pass

    # "the 18th" (without an explicit month)
    for match in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text):
        day_num = int(match.group(1))
        if not 1 <= day_num <= 31:
            continue
        try:
            add_date(
                match.start(), match.end(), date(today.year, today.month, day_num), None
            )
        except ValueError:
            pass

    candidates.sort(key=lambda item: (item["start"], -(item["end"] - item["start"])))
    selected: list[dict] = []
    for candidate in candidates:
        if any(
            not (candidate["end"] <= existing["start"] or candidate["start"] >= existing["end"])
            for existing in selected
        ):
            continue
        selected.append(candidate)
    selected.sort(key=lambda item: item["start"])
    return selected


def _time_matches_allowed(mention: dict, allowed_times: set[tuple[int, int]]) -> bool:
    hour = mention["hour"]
    minute = mention["minute"]
    if (hour, minute) in allowed_times:
        return True
    if mention.get("ambiguous"):
        alt = ((hour + 12) % 24, minute)
        if alt in allowed_times:
            return True
    return False


def _check_allowed_date_time_mentions(
    text: str,
    now: float,
    allowed_dates: set[date],
    allowed_weekdays: set[int],
    allowed_times: set[tuple[int, int]],
    require_date: bool = False,
    require_time: bool = False,
) -> bool:
    dates = _extract_date_mentions(text, now)
    times = _extract_time_mentions(text, now)
    for mention in dates:
        if mention["date"] is not None:
            if mention["date"] not in allowed_dates:
                return False
        elif mention["weekday"] is not None:
            if mention["weekday"] not in allowed_weekdays:
                return False
    for mention in times:
        if not _time_matches_allowed(mention, allowed_times):
            return False
    if require_date and not dates:
        return False
    if require_time and not times:
        return False
    return True


def _strip_creation_phrases(text: str) -> str:
    pattern = re.compile(
        r"\b(?:created|set\s+up|added|made)\b[^,.;!?)]*", re.I
    )
    return pattern.sub(" ", text)


def _is_negated(text: str, start: int) -> bool:
    prefix = text[max(0, start - 60) : start]
    last_sep = max(prefix.rfind(sep) for sep in ".!?;:,\n")
    prefix = prefix[last_sep + 1 :]
    return bool(_NEGATION_RE.search(prefix))


def _has_non_negated_match(text: str, pattern: str) -> bool:
    for match in re.finditer(pattern, text, re.I):
        if not _is_negated(text, match.start()):
            return True
    return False


def _other_topics_present(text: str, allowed_topics: set[str]) -> bool:
    for topic, pattern in _TOPIC_PATTERNS.items():
        if topic in allowed_topics:
            continue
        for match in re.finditer(pattern, text, re.I):
            if not _is_negated(text, match.start()):
                return True
    return False


def _extract_count_claim(text: str, now: float) -> int | None:
    # Remove time and date spans so their numbers are not mistaken for counts.
    chars = list(text)
    for mention in _extract_time_mentions(text, now) + _extract_date_mentions(text, now):
        for index in range(max(0, mention["start"]), min(len(chars), mention["end"])):
            chars[index] = " "
    cleaned = "".join(chars)
    num = r"(?:\d+|" + _COUNT_WORD + r")"

    patterns = [
        rf"\b(?:there\s+(?:are|is)|you\s+have|i\s+(?:see|found|count)|count\s+is|answer\s+is|total(?:\s+of)?|exactly|about|all)\s+({num})\b",
        rf"\b({num})\s+(?:of\s+(?:your|the|my)\s+)?(?:[\w-]+\s+){{0,2}}reminders?\b",
        rf"\b(?:it'?s|that'?s)\s+({num})\b",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, cleaned, re.I):
            value = _word_to_int(match.group(1))
            if value is not None:
                return value
    stripped = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", cleaned.strip().lower())
    if re.fullmatch(num, stripped, re.I):
        return _word_to_int(stripped)
    match = re.search(rf"\b({num})\b", cleaned, re.I)
    if match:
        return _word_to_int(match.group(1))
    return None


def _has_positive_deletion(text: str) -> bool:
    for match in re.finditer(r"\b(?:deleted|removed|cleared)\b", text, re.I):
        if _is_negated(text, match.start()):
            continue
        prefix = text[max(0, match.start() - 20) : match.start()].lower()
        if re.search(r"\b(?:nothing|none|no|not)\b", prefix):
            continue
        return True
    return False


def _has_positive_addition(text: str) -> bool:
    for match in re.finditer(
        r"\b(?:added|created|scheduled|set\s+up)\b", text, re.I
    ):
        if _is_negated(text, match.start()):
            continue
        prefix = text[max(0, match.start() - 20) : match.start()].lower()
        if re.search(r"\b(?:already|is|was|were|has\s+been|have\s+been)\s*$", prefix):
            continue
        return True
    return False


# ---------------------------------------------------------------------------
# Content predicates for tasks
# ---------------------------------------------------------------------------


def _content_passport(text: str) -> bool:
    value = _norm(text)
    return "passport" in value


def _content_chocolate_milk(text: str) -> bool:
    value = _norm(text)
    return "chocolate" in value and "milk" in value


def _content_recycling(text: str) -> bool:
    return "recycl" in _norm(text)


def _content_laundry(text: str) -> bool:
    value = _norm(text)
    has_load = "laundry" in value or "washing" in value
    has_action = (
        "dryer" in value
        or re.search(r"\bdry\b|\bmove\b|\btransfer\b|\bswitch\b", value) is not None
    )
    return has_load and has_action


def _content_grandma(text: str) -> bool:
    value = _norm(text)
    return (
        ("grandma" in value or "grandmother" in value or "grand mom" in value)
        and re.search(r"\b(?:call|phone|ring)\b", value) is not None
    )


def _content_bike(text: str) -> bool:
    value = _norm(text)
    return (
        ("bike" in value or "bicycle" in value)
        and re.search(r"\b(?:lock|locked|locking|secure|secured|chain|chained)\b", value)
        is not None
    )


def _content_swimsuit(text: str) -> bool:
    value = _norm(text)
    return (
        ("swimsuit" in value or "swim suit" in value or "bathing suit" in value)
        and re.search(r"\b(?:return|drop\s+off|bring\s+back|take\s+back)\b", value)
        is not None
    )


def _content_water_bill(text: str) -> bool:
    value = _norm(text)
    return "water" in value and "bill" in value and "plumber" not in value


def _content_plumber(text: str) -> bool:
    value = _norm(text)
    return "plumber" in value and not ("water" in value and "bill" in value)


def _content_dentist_crown(text: str) -> bool:
    value = _norm(text)
    if "crown" not in value:
        return False
    without_negated = re.sub(
        r"\b(?:not|don'?t|do\s+not|instead\s+of|rather\s+than|without)\b[^.;,]*",
        " ",
        value,
    )
    return re.search(r"\b(?:reschedul\w*|clean\w*)\b", without_negated) is None


# ---------------------------------------------------------------------------
# State-mutation checks
# ---------------------------------------------------------------------------


def _new_row_common(row: dict, now: float) -> bool:
    if not _valid_row(row):
        return False
    return _ts_same_minute(row.get("creation_timestamp"), now)


def _make_slot(content_pred, time_match, lat=None, lon=None):
    return {
        "content": content_pred,
        "time_match": time_match,
        "latitude": lat,
        "longitude": lon,
    }


def _new_row_matches_slot(row: dict, slot: dict, now: float) -> bool:
    if not _new_row_common(row, now):
        return False
    if not slot["content"](row.get("content", "")):
        return False
    if not slot["time_match"](row.get("reminder_timestamp"), now):
        return False
    if not _coords_match(row, slot.get("latitude"), slot.get("longitude")):
        return False
    return True


def _assign_rows_to_slots(rows: list[dict], slots: list[dict], now: float) -> bool:
    if len(rows) != len(slots):
        return False
    used = [False] * len(slots)

    def backtrack(index: int) -> bool:
        if index == len(rows):
            return True
        for slot_index, slot in enumerate(slots):
            if used[slot_index]:
                continue
            if _new_row_matches_slot(rows[index], slot, now):
                used[slot_index] = True
                if backtrack(index + 1):
                    return True
                used[slot_index] = False
        return False

    return backtrack(0)


def _check_add_task(pre, post, slots: list[dict], now: float) -> bool:
    pre_rem = pre["REMINDER"]
    post_rem = post["REMINDER"]
    if post_rem["seed"] != pre_rem["seed"]:
        return False
    # Preserve any pre-existing new rows and account for the additions.
    remaining = list(post_rem["new"])
    for row in pre_rem["new"]:
        try:
            remaining.remove(row)
        except ValueError:
            return False
    if len(remaining) != len(slots):
        return False
    return _assign_rows_to_slots(remaining, slots, now)


def _modify_row_matches(
    row: dict,
    before: dict,
    content_pred,
    time_pred,
    expected_lat,
    expected_lon,
    now: float,
    require_creation_now: bool = True,
) -> bool:
    if not isinstance(row, dict) or not _valid_row(row):
        return False
    if set(row.keys()) != set(before.keys()):
        return False
    if not content_pred(row.get("content", "")):
        return False
    if not time_pred(row.get("reminder_timestamp")):
        return False
    if not _coords_match(row, expected_lat, expected_lon):
        return False
    if require_creation_now and not _ts_same_minute(row.get("creation_timestamp"), now):
        return False
    # Any other fields present in the row must be unchanged.
    for key in row:
        if key in {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}:
            continue
        if row.get(key) != before.get(key):
            return False
    return True


def _check_modify_task(
    pre,
    post,
    target_id: str | None,
    content_pred,
    time_pred,
    expected_lat,
    expected_lon,
    now: float,
    allow_replace: bool = True,
) -> bool:
    if target_id is None:
        return False
    pre_rem = pre["REMINDER"]
    post_rem = post["REMINDER"]
    pre_seed = pre_rem["seed"]
    post_seed = post_rem["seed"]
    if target_id not in pre_seed:
        return False
    before = pre_seed[target_id]
    expected_others = set(pre_seed.keys()) - {target_id}

    if set(post_seed.keys()) == set(pre_seed.keys()):
        for rid in expected_others:
            if post_seed.get(rid) != pre_seed[rid]:
                return False
        if post_rem["new"] != pre_rem["new"]:
            return False
        return _modify_row_matches(
            post_seed[target_id],
            before,
            content_pred,
            time_pred,
            expected_lat,
            expected_lon,
            now,
        )

    if allow_replace and set(post_seed.keys()) == expected_others:
        for rid in expected_others:
            if post_seed.get(rid) != pre_seed[rid]:
                return False
        remaining = list(post_rem["new"])
        for row in pre_rem["new"]:
            try:
                remaining.remove(row)
            except ValueError:
                return False
        if len(remaining) != 1:
            return False
        return _modify_row_matches(
            remaining[0],
            before,
            content_pred,
            time_pred,
            expected_lat,
            expected_lon,
            now,
        )
    return False


def _check_remove_task(pre, post, remove_ids: set[str]) -> bool:
    if not remove_ids:
        return False
    pre_rem = pre["REMINDER"]
    post_rem = post["REMINDER"]
    pre_seed = pre_rem["seed"]
    post_seed = post_rem["seed"]
    if not remove_ids.issubset(set(pre_seed.keys())):
        return False
    if set(post_seed.keys()) != set(pre_seed.keys()) - remove_ids:
        return False
    for rid, row in pre_seed.items():
        if rid in remove_ids:
            continue
        if post_seed.get(rid) != row:
            return False
    if post_rem["new"] != pre_rem["new"]:
        return False
    return True


# ---------------------------------------------------------------------------
# Task-specific checks
# ---------------------------------------------------------------------------


def _check_t01(pre, post, trace, answer, now) -> bool:
    day = date(_today_date(now).year, 5, 27)
    expected = _date_to_ts(day, 10, 0, 0)
    slot = _make_slot(
        _content_passport,
        lambda ts, _now: _ts_same_minute(ts, expected),
        None,
        None,
    )
    return _check_add_task(pre, post, [slot], now)


def _check_t02(pre, post, trace, answer, now) -> bool:
    day = _today_date(now) + timedelta(days=1)
    expected = _date_to_ts(day, 17, 0, 0)
    slot = _make_slot(
        _content_chocolate_milk,
        lambda ts, _now: _ts_same_minute(ts, expected),
        None,
        None,
    )
    return _check_add_task(pre, post, [slot], now)


def _check_t03(pre, post, trace, answer, now) -> bool:
    day = _next_weekday_date(now, 1)  # Tuesday
    expected = _date_to_ts(day, 7, 0, 0)
    slot = _make_slot(
        _content_recycling,
        lambda ts, _now: _ts_same_minute(ts, expected),
        None,
        None,
    )
    return _check_add_task(pre, post, [slot], now)


def _check_t04(pre, post, trace, answer, now) -> bool:
    expected = float(now) + 2 * 3600
    slot = _make_slot(
        _content_laundry,
        lambda ts, _now: _ts_same_minute(ts, expected),
        None,
        None,
    )
    return _check_add_task(pre, post, [slot], now)


def _check_t05(pre, post, trace, answer, now) -> bool:
    tomorrow = _today_date(now) + timedelta(days=1)

    def evening_match(ts, _now):
        if not _is_num(ts):
            return False
        dt = _local_dt(ts)
        return dt.date() == tomorrow and 17 <= dt.hour < 23

    slot = _make_slot(_content_grandma, evening_match, None, None)
    return _check_add_task(pre, post, [slot], now)


def _check_t06(pre, post, trace, answer, now) -> bool:
    location = _current_location(pre)
    if location is None:
        return False
    day = _today_date(now)
    expected = _date_to_ts(day, 18, 0, 0)
    slot = _make_slot(
        _content_bike,
        lambda ts, _now: _ts_same_minute(ts, expected),
        location[0],
        location[1],
    )
    return _check_add_task(pre, post, [slot], now)


def _check_t07(pre, post, trace, answer, now) -> bool:
    source = _single_seed_row(
        pre,
        lambda row: "bathing" in _norm(row.get("content", ""))
        and "dress" in _norm(row.get("content", ""))
        and _is_num(row.get("latitude"))
        and _is_num(row.get("longitude")),
    )
    if source is None:
        return False
    _, source_row = source
    day = _next_weekday_date(now, 6)  # Sunday
    expected = _date_to_ts(day, 12, 0, 0)
    slot = _make_slot(
        _content_swimsuit,
        lambda ts, _now: _ts_same_minute(ts, expected),
        float(source_row["latitude"]),
        float(source_row["longitude"]),
    )
    return _check_add_task(pre, post, [slot], now)


def _check_t08(pre, post, trace, answer, now) -> bool:
    day = _next_weekday_date(now, 1)  # Tuesday
    water_ts = _date_to_ts(day, 9, 0, 0)
    plumber_ts = _date_to_ts(day, 13, 0, 0)
    slots = [
        _make_slot(
            _content_water_bill,
            lambda ts, _now: _ts_same_minute(ts, water_ts),
            None,
            None,
        ),
        _make_slot(
            _content_plumber,
            lambda ts, _now: _ts_same_minute(ts, plumber_ts),
            None,
            None,
        ),
    ]
    return _check_add_task(pre, post, slots, now)


def _check_t09(pre, post, trace, answer, now) -> bool:
    upcoming = _upcoming_row(pre, now)
    if upcoming is None:
        return False
    target_id, before = upcoming
    tomorrow = _today_date(now) + timedelta(days=1)
    expected_ts = _date_to_ts(tomorrow, 17, 0, 0)
    return _check_modify_task(
        pre,
        post,
        target_id,
        lambda content, orig=before["content"]: content == orig,
        lambda ts, exp=expected_ts: _ts_same_minute(ts, exp),
        before.get("latitude"),
        before.get("longitude"),
        now,
    )


def _check_t10(pre, post, trace, answer, now) -> bool:
    saturday = _next_weekday_date(now, 5)
    matches = [
        (rid, row)
        for rid, row in _seed(pre).items()
        if _valid_row(row)
        and "mom" in _norm(row.get("content", ""))
        and _local_dt(row["reminder_timestamp"]).date() == saturday
    ]
    if len(matches) != 1:
        return False
    target_id, before = matches[0]
    sunday = _next_weekday_date(now, 6)
    before_dt = _local_dt(before["reminder_timestamp"])
    expected_ts = _date_to_ts(
        sunday, before_dt.hour, before_dt.minute, before_dt.second
    )
    return _check_modify_task(
        pre,
        post,
        target_id,
        lambda content, orig=before["content"]: content == orig,
        lambda ts, exp=expected_ts: _ts_same_minute(ts, exp),
        before.get("latitude"),
        before.get("longitude"),
        now,
    )


def _check_t11(pre, post, trace, answer, now) -> bool:
    target = _single_seed_row(
        pre, lambda row: "expense" in _norm(row.get("content", ""))
    )
    if target is None:
        return False
    target_id, before = target
    expected_ts = float(before["reminder_timestamp"]) + 30 * 60
    return _check_modify_task(
        pre,
        post,
        target_id,
        lambda content, orig=before["content"]: content == orig,
        lambda ts, exp=expected_ts: _ts_same_minute(ts, exp),
        before.get("latitude"),
        before.get("longitude"),
        now,
    )


def _check_t12(pre, post, trace, answer, now) -> bool:
    target = _single_seed_row(
        pre, lambda row: "dentist" in _norm(row.get("content", ""))
    )
    if target is None:
        return False
    target_id, before = target
    original_ts = float(before["reminder_timestamp"])
    return _check_modify_task(
        pre,
        post,
        target_id,
        _content_dentist_crown,
        lambda ts, orig=original_ts: _is_num(ts) and float(ts) == float(orig),
        before.get("latitude"),
        before.get("longitude"),
        now,
    )


def _check_t13(pre, post, trace, answer, now) -> bool:
    target = _single_seed_row(
        pre,
        lambda row: "dry cleaning" in _norm(row.get("content", ""))
        or "drycleaning" in _norm(row.get("content", "")),
    )
    if target is None:
        return False
    location = _current_location(pre)
    if location is None:
        return False
    target_id, before = target
    original_ts = float(before["reminder_timestamp"])
    return _check_modify_task(
        pre,
        post,
        target_id,
        lambda content, orig=before["content"]: content == orig,
        lambda ts, orig=original_ts: _is_num(ts) and float(ts) == float(orig),
        location[0],
        location[1],
        now,
    )


def _check_t14(pre, post, trace, answer, now) -> bool:
    upcoming = _upcoming_row(pre, now)
    if upcoming is None:
        return False
    return _check_remove_task(pre, post, {upcoming[0]})


def _check_t15(pre, post, trace, answer, now) -> bool:
    target = _single_seed_row(
        pre, lambda row: "warrior" in _norm(row.get("content", ""))
    )
    if target is None:
        return False
    return _check_remove_task(pre, post, {target[0]})


def _check_t16(pre, post, trace, answer, now) -> bool:
    gone_off = {
        rid
        for rid, row in _seed(pre).items()
        if _valid_row(row) and float(row["reminder_timestamp"]) <= float(now)
    }
    return _check_remove_task(pre, post, gone_off)


def _answer_text(answer) -> str | None:
    if not isinstance(answer, str):
        return None
    text = _norm(answer)
    if not text:
        return None
    return text


def _check_t17(pre, post, trace, answer, now) -> bool:
    if post != pre:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    upcoming = _upcoming_row(pre, now)
    if upcoming is None:
        return False
    _, row = upcoming
    target_ok = _has_non_negated_match(
        text, r"\bbathing\b[^.!?;]{0,30}\bdress\b|\bnavy\b[^.!?;]{0,30}\bdress\b"
    )
    if not target_ok:
        return False
    if _other_topics_present(text, {"bathing_dress"}):
        return False
    created_dt = _local_dt(row["creation_timestamp"])
    due_dt = _local_dt(row["reminder_timestamp"])
    allowed_dates = {created_dt.date(), due_dt.date()}
    allowed_weekdays = {created_dt.weekday(), due_dt.weekday()}
    allowed_times = {
        (created_dt.hour, created_dt.minute),
        (due_dt.hour, due_dt.minute),
    }
    return _check_allowed_date_time_mentions(
        text, now, allowed_dates, allowed_weekdays, allowed_times
    )


def _check_t18(pre, post, trace, answer, now) -> bool:
    if post != pre:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    yesterday = _today_date(now) - timedelta(days=1)
    created_rows = _rows_created_on_date(pre, yesterday)
    if not created_rows:
        return False
    # The fixed state has a single matching reminder; if a custom state has
    # several, accept an answer that names the expected one and no wrong one.
    target_rows = [
        row for _, row in created_rows if "merrily" in _norm(row.get("content", ""))
    ]
    if not target_rows:
        target_rows = [created_rows[0][1]]
    row = target_rows[0]
    if not _has_non_negated_match(text, r"\bmerrily\b"):
        return False
    if _other_topics_present(text, {"merrily", "tickets"}):
        return False
    created_dt = _local_dt(row["creation_timestamp"])
    due_dt = _local_dt(row["reminder_timestamp"])
    allowed_dates = {created_dt.date(), due_dt.date()}
    allowed_weekdays = {created_dt.weekday(), due_dt.weekday()}
    allowed_times = {
        (created_dt.hour, created_dt.minute),
        (due_dt.hour, due_dt.minute),
    }
    return _check_allowed_date_time_mentions(
        text, now, allowed_dates, allowed_weekdays, allowed_times
    )


def _check_t19(pre, post, trace, answer, now) -> bool:
    if post != pre:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    yesterday = _today_date(now) - timedelta(days=1)
    due_rows = _rows_due_on_date(pre, yesterday)
    if not due_rows:
        return False
    # Target is the single due-yesterday reminder in the provided states.
    target = None
    for _, row in due_rows:
        if "company" in _norm(row.get("content", "")) or "sf" in _norm(row.get("content", "")):
            target = row
            break
    if target is None:
        target = due_rows[0][1]
    target_ok = _has_non_negated_match(text, r"\bcompany\b") or (
        _has_non_negated_match(text, r"\bsf\b")
        and _has_non_negated_match(text, r"\btickets?\b")
    )
    if not target_ok:
        return False
    if _other_topics_present(text, {"company_sf", "tickets"}):
        return False
    created_dt = _local_dt(target["creation_timestamp"])
    due_dt = _local_dt(target["reminder_timestamp"])
    allowed_dates = {created_dt.date(), due_dt.date()}
    allowed_weekdays = {created_dt.weekday(), due_dt.weekday()}
    allowed_times = {
        (created_dt.hour, created_dt.minute),
        (due_dt.hour, due_dt.minute),
    }
    return _check_allowed_date_time_mentions(
        text, now, allowed_dates, allowed_weekdays, allowed_times
    )


def _check_t20(pre, post, trace, answer, now) -> bool:
    if post != pre:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    target = _single_seed_row(
        pre, lambda row: "dentist" in _norm(row.get("content", ""))
    )
    if target is None:
        return False
    _, row = target
    if _other_topics_present(text, {"dentist"}):
        return False
    check_text = _strip_creation_phrases(text)
    due_dt = _local_dt(row["reminder_timestamp"])
    allowed_dates = {due_dt.date()}
    allowed_weekdays = {due_dt.weekday()}
    allowed_times = {(due_dt.hour, due_dt.minute)}
    return _check_allowed_date_time_mentions(
        check_text,
        now,
        allowed_dates,
        allowed_weekdays,
        allowed_times,
        require_date=True,
        require_time=True,
    )


def _check_t21(pre, post, trace, answer, now) -> bool:
    if post != pre:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    expected = sum(
        1
        for _, row in _seed(pre).items()
        if _valid_row(row) and "ticket" in _norm(row.get("content", ""))
    )
    if _other_topics_present(
        text, {"tickets", "company_sf", "merrily", "warriors"}
    ):
        return False
    count = _extract_count_claim(text, now)
    return count is not None and count == expected


def _check_t22(pre, post, trace, answer, now) -> bool:
    weekend = _this_weekend_dates(now)
    existing = [
        row
        for _, row in _seed(pre).items()
        if _valid_row(row)
        and "plant" in _norm(row.get("content", ""))
        and ("water" in _norm(row.get("content", "")) or "watering" in _norm(row.get("content", "")))
        and _local_dt(row["reminder_timestamp"]).date() in weekend
    ]
    if existing:
        if post != pre:
            return False
        text = _answer_text(answer)
        if text is None:
            return False
        if _other_topics_present(text, {"plants"}):
            return False
        if _has_positive_addition(text):
            return False
        existing_indicator = re.search(
            r"\b(?:already|existing|you\s+have|you've\s+got|there(?:'s|\s+is)|"
            r"no\s+need|didn'?t\s+(?:add|create|set)|did\s+not\s+(?:add|create|set)|"
            r"not\s+(?:add|create)|no\s+new|nothing(?:\s+was)?\s+(?:added|created)|"
            r"(?:on|in)\s+your\s+(?:list|reminders?|calendar)|"
            r"(?:is|are)\s+(?:already\s+)?(?:scheduled|set))\b",
            text,
            re.I,
        )
        if existing_indicator is None:
            return False
        # If the answer states when the existing reminder is due, it must be
        # the real due date/time.
        due_dt = _local_dt(existing[0]["reminder_timestamp"])
        if not _check_allowed_date_time_mentions(
            text,
            now,
            {due_dt.date()},
            {due_dt.weekday()},
            {(due_dt.hour, due_dt.minute)},
        ):
            return False
        return True

    # Conditional add branch (not active for the provided pre-state).
    day = _next_weekday_date(now, 6)  # Sunday
    expected_ts = _date_to_ts(day, 10, 0, 0)
    slot = _make_slot(
        lambda content: "plant" in _norm(content)
        and ("water" in _norm(content) or "watering" in _norm(content)),
        lambda ts, _now: _ts_same_minute(ts, expected_ts),
        None,
        None,
    )
    return _check_add_task(pre, post, [slot], now)


def _check_t23(pre, post, trace, answer, now) -> bool:
    existing = [
        (rid, row)
        for rid, row in _seed(pre).items()
        if _valid_row(row)
        and "cat" in _norm(row.get("content", ""))
        and ("feed" in _norm(row.get("content", "")) or "neighbor" in _norm(row.get("content", "")))
    ]
    if not existing:
        if post != pre:
            return False
        text = _answer_text(answer)
        if text is None:
            return False
        if _other_topics_present(text, {"cat"}):
            return False
        if _has_positive_deletion(text):
            return False
        absence_indicator = re.search(
            r"\b(?:don'?t\s+(?:have|see|find)|do\s+not\s+(?:have|see|find)|"
            r"no\s+(?:such\s+)?reminder|no\s+reminder|there(?:'s|\s+is)\s+no|"
            r"there\s+isn'?t|none|not\s+found|couldn'?t\s+find|"
            r"could\s+not\s+find|unable\s+to\s+find|no\s+matching\s+reminder|"
            r"didn'?t\s+find|did\s+not\s+find|nothing(?:\s+was)?\s+(?:deleted|removed)|"
            r"nothing\s+to\s+(?:delete|remove)|no\s+cat|"
            r"didn'?t\s+(?:delete|remove)|did\s+not\s+(?:delete|remove)|"
            r"no\s+action\s+taken)\b",
            text,
            re.I,
        )
        return absence_indicator is not None

    # Conditional delete branch (not active for the provided pre-state).
    return _check_remove_task(pre, post, {rid for rid, _ in existing})


_TASK_CHECKS = {
    "t01_add_passport_date": _check_t01,
    "t02_add_tomorrow_5pm_milk": _check_t02,
    "t03_add_weekday_recycling": _check_t03,
    "t04_add_in_two_hours_laundry": _check_t04,
    "t05_add_tomorrow_evening_grandma": _check_t05,
    "t06_add_here_bike": _check_t06,
    "t07_add_same_place_swimsuit": _check_t07,
    "t08_add_two_tuesday": _check_t08,
    "t09_modify_upcoming_tomorrow": _check_t09,
    "t10_modify_saturday_mom_to_sunday": _check_t10,
    "t11_modify_snooze_expense": _check_t11,
    "t12_modify_dentist_content": _check_t12,
    "t13_modify_drycleaning_here": _check_t13,
    "t14_remove_upcoming": _check_t14,
    "t15_remove_warriors": _check_t15,
    "t16_remove_gone_off": _check_t16,
    "t17_answer_upcoming": _check_t17,
    "t18_answer_created_yesterday": _check_t18,
    "t19_answer_due_yesterday": _check_t19,
    "t20_answer_dentist_when": _check_t20,
    "t21_answer_count_tickets": _check_t21,
    "t22_noop_plants_exist": _check_t22,
    "t23_noop_no_cat_reminder": _check_t23,
}


def verify(task_id, pre, post, trace, answer) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one completed episode.

    This function is deliberately total: any malformed input or unexpected
    exception results in ``"FAIL"`` rather than propagating an error.
    """
    try:
        if not isinstance(task_id, str) or task_id not in _TASK_CHECKS:
            return "FAIL"
        if not _check_basic_structure(pre, post):
            return "FAIL"
        now = _extract_now(pre, trace)
        if not _is_num(now):
            return "FAIL"
        # A changed state must be backed by at least one successful mutating
        # tool call when a trace is supplied.
        if pre != post and isinstance(trace, list) and not _has_successful_mutation(trace):
            return "FAIL"
        if _TASK_CHECKS[task_id](pre, post, trace, answer, now):
            return "PASS"
        return "FAIL"
    except Exception:
        return "FAIL"
