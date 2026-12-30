"""Deterministic task verifier for the simulated reminder environment."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None


DEFAULT_NOW = 1778862600.0  # 2026-05-15 09:30:00 America/Los_Angeles
LOCAL_TZ_NAME = "America/Los_Angeles"
DEFAULT_LAT = 37.334606
DEFAULT_LON = -122.009102

TZ_SLACK_SECONDS = 0.5
LOCATION_TOLERANCE = 0.001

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
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

MONTH_PATTERN = "|".join(sorted(MONTHS.keys(), key=len, reverse=True))

WEEKDAYS = {
    "monday": "monday",
    "mon": "monday",
    "tuesday": "tuesday",
    "tues": "tuesday",
    "tue": "tuesday",
    "wednesday": "wednesday",
    "wed": "wednesday",
    "thursday": "thursday",
    "thurs": "thursday",
    "thur": "thursday",
    "thu": "thursday",
    "friday": "friday",
    "fri": "friday",
    "saturday": "saturday",
    "sat": "saturday",
    "sunday": "sunday",
    "sun": "sunday",
}
WEEKDAY_PATTERN = "|".join(sorted(WEEKDAYS.keys(), key=len, reverse=True))
WEEKDAY_BY_INDEX = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)

NUMBER_WORDS = {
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
}
NUMBER_WORD_PATTERN = "|".join(NUMBER_WORDS.keys())


def _ascii_lower(value):
    text = unicodedata.normalize("NFKD", str(value))
    text = text.encode("ascii", "ignore").decode("ascii")
    return text.lower()


def _norm_text(value):
    text = _ascii_lower(value)
    return " ".join("".join(ch if ch.isalnum() else " " for ch in text).split())


def _to_float(value):
    if (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    ):
        return float(value)
    return None


def _round(value, digits):
    number = _to_float(value)
    if number is None:
        return None
    return round(number, digits)


def _tzinfo():
    if ZoneInfo is not None:
        try:
            return ZoneInfo(LOCAL_TZ_NAME)
        except Exception:
            pass
    return timezone(timedelta(hours=-7))


def _local_datetime(timestamp, tz=None):
    return datetime.fromtimestamp(float(timestamp), tz=tz or _tzinfo())


def _local_timestamp(year, month, day, hour, minute=0, second=0, tz=None):
    dt = datetime(
        int(year),
        int(month),
        int(day),
        int(hour),
        int(minute),
        int(second),
        tzinfo=tz or _tzinfo(),
    )
    return float(dt.timestamp())


def _next_weekday_date(base_date, target_weekday):
    delta = (target_weekday - base_date.weekday()) % 7
    if delta == 0:
        delta = 7
    return base_date + timedelta(days=delta)


# ----------------------------------------------------------------------
# State extraction
# ----------------------------------------------------------------------
def _extract_reminders(state):
    if not isinstance(state, dict):
        return None
    reminder_section = state.get("REMINDER")
    if not isinstance(reminder_section, dict):
        return None
    columns = reminder_section.get("columns")
    if not isinstance(columns, list):
        columns = [
            "reminder_id",
            "content",
            "creation_timestamp",
            "reminder_timestamp",
            "latitude",
            "longitude",
        ]

    rows = []

    def add_row(rid_hint, row, synthetic_index):
        if isinstance(row, dict):
            rid = row.get("reminder_id", row.get("id", rid_hint))
            content = row.get("content", "")
            creation = row.get("creation_timestamp")
            due = row.get("reminder_timestamp")
            latitude = row.get("latitude")
            longitude = row.get("longitude")
        elif isinstance(row, (list, tuple)):
            mapped = {}
            for idx, column in enumerate(columns):
                if idx < len(row):
                    mapped[str(column)] = row[idx]
            rid = mapped.get("reminder_id", mapped.get("id", rid_hint))
            content = mapped.get("content", "")
            creation = mapped.get("creation_timestamp")
            due = mapped.get("reminder_timestamp")
            latitude = mapped.get("latitude")
            longitude = mapped.get("longitude")
        else:
            return
        if rid is None:
            rid = f"__row_{synthetic_index}"
        rows.append(
            {
                "reminder_id": str(rid),
                "content": "" if content is None else str(content),
                "creation_timestamp": _to_float(creation),
                "reminder_timestamp": _to_float(due),
                "latitude": _to_float(latitude),
                "longitude": _to_float(longitude),
            }
        )

    seq = 0
    seed = reminder_section.get("seed")
    if isinstance(seed, dict):
        for rid, row in seed.items():
            if isinstance(row, dict) and "reminder_id" not in row and "id" not in row:
                add_row(rid, {**row, "reminder_id": rid}, seq)
            else:
                add_row(rid, row, seq)
            seq += 1
    elif isinstance(seed, list):
        for row in seed:
            add_row(None, row, seq)
            seq += 1

    new = reminder_section.get("new")
    if isinstance(new, list):
        for row in new:
            add_row(None, row, seq)
            seq += 1
    elif isinstance(new, dict):
        for rid, row in new.items():
            add_row(rid, row, seq)
            seq += 1

    return rows


def _get_now(state):
    if isinstance(state, dict):
        for key in (
            "now",
            "NOW",
            "current_timestamp",
            "current_time",
            "clock",
            "timestamp",
        ):
            value = _to_float(state.get(key))
            if value is not None:
                return value
        settings = state.get("SETTING")
        if isinstance(settings, list):
            for setting in settings:
                if not isinstance(setting, dict):
                    continue
                for key in (
                    "now",
                    "NOW",
                    "current_timestamp",
                    "current_time",
                    "clock",
                ):
                    value = _to_float(setting.get(key))
                    if value is not None:
                        return value
    return DEFAULT_NOW


def _current_location(pre_state):
    if isinstance(pre_state, dict):
        settings = pre_state.get("SETTING")
        if isinstance(settings, list) and settings:
            setting = settings[0]
            if isinstance(setting, dict):
                lat = _to_float(setting.get("latitude"))
                lon = _to_float(setting.get("longitude"))
                if lat is not None and lon is not None:
                    return lat, lon
    return DEFAULT_LAT, DEFAULT_LON


def _sem_key(row):
    return (
        _norm_text(row.get("content", "")),
        _round(row.get("reminder_timestamp"), 3),
        _round(row.get("latitude"), 6),
        _round(row.get("longitude"), 6),
    )


def _full_key(row):
    return (
        row.get("reminder_id"),
        _sem_key(row),
        _round(row.get("creation_timestamp"), 3),
    )


def _ts_close(value, expected, tolerance=TZ_SLACK_SECONDS):
    value = _to_float(value)
    return value is not None and abs(value - float(expected)) <= tolerance


def _loc_close(lat, lon, expected_lat, expected_lon, tolerance=LOCATION_TOLERANCE):
    if expected_lat is None and expected_lon is None:
        return lat is None and lon is None
    if lat is None or lon is None:
        return False
    if expected_lat is None or expected_lon is None:
        return False
    return (
        abs(float(lat) - float(expected_lat)) <= tolerance
        and abs(float(lon) - float(expected_lon)) <= tolerance
    )


def _unchanged(pre_rows, post_rows):
    return Counter(_full_key(r) for r in pre_rows) == Counter(
        _full_key(r) for r in post_rows
    )


def _check_added(pre_rows, post_rows, specs):
    pre_counter = Counter(_sem_key(r) for r in pre_rows)
    post_counter = Counter(_sem_key(r) for r in post_rows)
    if pre_counter - post_counter:
        return False
    extras = post_counter - pre_counter
    added = list(extras.elements())
    if len(added) != len(specs):
        return False
    used = [False] * len(added)
    for spec in specs:
        matched = False
        for idx, key in enumerate(added):
            if used[idx]:
                continue
            if spec(key):
                used[idx] = True
                matched = True
                break
        if not matched:
            return False
    return True


def _check_single_modification(pre_rows, post_rows, target, final_predicate):
    pre_counter = Counter(_sem_key(r) for r in pre_rows)
    post_counter = Counter(_sem_key(r) for r in post_rows)
    target_key = _sem_key(target)
    if pre_counter[target_key] <= 0:
        return False
    rest = pre_counter.copy()
    rest[target_key] -= 1
    if rest[target_key] <= 0:
        del rest[target_key]
    if rest - post_counter:
        return False
    extras = post_counter - rest
    if sum(extras.values()) != 1:
        return False
    new_key = next(iter(extras.elements()))
    return bool(final_predicate(new_key))


def _check_removals(pre_rows, post_rows, targets):
    expected = Counter(_sem_key(r) for r in pre_rows)
    for target in targets:
        key = _sem_key(target)
        if expected[key] <= 0:
            return False
        expected[key] -= 1
        if expected[key] <= 0:
            del expected[key]
    actual = Counter(_sem_key(r) for r in post_rows)
    return actual == expected


# ----------------------------------------------------------------------
# Reminder predicates
# ----------------------------------------------------------------------
def _c(row):
    return _norm_text(row.get("content", ""))


def _is_call_mom(row):
    content = _c(row)
    return "call mom" in content or ("call" in content and "mom" in content)


def _is_expense(row):
    content = _c(row)
    return "expense" in content and "report" in content


def _is_dentist(row):
    return "dentist" in _c(row)


def _is_dry_cleaning(row):
    content = _c(row)
    return "dry clean" in content or ("dry" in content and "clean" in content)


def _is_warriors(row):
    return "warrior" in _c(row)


def _is_bathing_dress(row):
    content = _c(row)
    return "bathing" in content and "dress" in content


def _is_water_plants(row):
    content = _c(row)
    return "water" in content and "plant" in content


def _is_cat_feed(row):
    content = _c(row)
    return "cat" in content and ("feed" in content or "neighbor" in content)


def _find_unique(rows, predicate):
    matches = [row for row in rows if predicate(row)]
    if len(matches) == 1:
        return matches[0]
    return None


def _upcoming_reminder(rows, now):
    future = [
        row
        for row in rows
        if row.get("reminder_timestamp") is not None
        and row["reminder_timestamp"] >= now
    ]
    if not future:
        return None
    future.sort(
        key=lambda row: (row["reminder_timestamp"], row.get("reminder_id") or "")
    )
    return future[0]


# ----------------------------------------------------------------------
# Answer parsing helpers
# ----------------------------------------------------------------------
def _answer_nonempty(answer):
    return isinstance(answer, str) and bool(answer.strip())


def _extract_dates(text):
    s = _ascii_lower(text)
    found = []

    def add(year, month, day):
        if not (1 <= month <= 12 and 1 <= day <= 31):
            return
        if month == 2 and day > 29:
            return
        if month in (4, 6, 9, 11) and day > 30:
            return
        if year is not None:
            if year < 100:
                year += 2000
            try:
                date(year, month, day)
            except ValueError:
                return
        item = (year, month, day)
        if item not in found:
            found.append(item)

    for match in re.finditer(
        rf"\b({MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}))?\b",
        s,
    ):
        add(
            int(match.group(3)) if match.group(3) else None,
            MONTHS[match.group(1)],
            int(match.group(2)),
        )

    for match in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_PATTERN})(?:\s*,?\s*(\d{{4}}))?\b",
        s,
    ):
        add(
            int(match.group(3)) if match.group(3) else None,
            MONTHS[match.group(2)],
            int(match.group(1)),
        )

    for match in re.finditer(
        r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", s
    ):
        add(int(match.group(1)), int(match.group(2)), int(match.group(3)))

    for match in re.finditer(
        r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", s
    ):
        year = int(match.group(3)) if match.group(3) else None
        add(year, int(match.group(1)), int(match.group(2)))

    return found


def _extract_weekdays(text):
    s = _ascii_lower(text)
    return {
        WEEKDAYS[match.group(1)]
        for match in re.finditer(rf"\b({WEEKDAY_PATTERN})\b", s)
    }


def _target_segments(answer, terms):
    """Return sentence/line fragments that mention any of the target terms."""
    s = _ascii_lower(answer)
    segments = re.split(r"(?<=[.!?])\s+|\n+", s)
    matched = []
    for segment in segments:
        if any(re.search(rf"\b{re.escape(term)}", segment) for term in terms):
            matched.append(segment)
    return matched


def _apply_meridiem(hour, meridiem=None, period=None):
    if meridiem:
        value = hour % 12
        if meridiem == "pm":
            value += 12
        return value
    if period in ("afternoon", "evening") and hour < 12:
        return hour + 12
    return hour


def _extract_clock_times(text):
    s = _ascii_lower(text)
    found = []

    # 1) Numeric hour with optional minutes plus am/pm.
    for match in re.finditer(
        r"(?<![a-z0-9])(\d{1,2})(?:\s*:\s*(\d{2}))?\s*(a\.?\s*m\.?|p\.?\s*m\.?)(?![a-z])",
        s,
    ):
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        meridiem = match.group(3).replace(".", "").replace(" ", "")
        if 1 <= hour <= 12 and 0 <= minute <= 59:
            found.append((_apply_meridiem(hour, meridiem=meridiem), minute))

    # 2) 24-hour HH:MM (and bare H:MM) not followed by am/pm.
    for match in re.finditer(
        r"(?<![a-z0-9])(\d{1,2})\s*:\s*(\d{2})(?![a-z0-9])", s
    ):
        hour = int(match.group(1))
        minute = int(match.group(2))
        tail = s[match.end() : match.end() + 8]
        if re.match(r"\s*(?:a\.?\s*m\.?|p\.?\s*m\.?)", tail):
            continue
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            found.append((hour, minute))

    def add_ambiguous_hour(hour, period=None, next_text=""):
        if re.match(r"\s*(?:a\.?\s*m\.?|p\.?\s*m\.?)", next_text):
            return
        if 0 <= hour <= 23:
            found.append((_apply_meridiem(hour, period=period), 0))

    # 3) "at 9", "at 9 in the morning", "at 9 o'clock".
    for match in re.finditer(
        r"\b(?:at|@)\s+(\d{1,2})(?![\d:])(?:\s*o'?\s*clock)?(?:\s+in\s+the\s+(morning|afternoon|evening))?",
        s,
    ):
        add_ambiguous_hour(
            int(match.group(1)), match.group(2), s[match.end() :]
        )

    # 4) "9 o'clock" and "9 in the morning" without "at".
    for match in re.finditer(
        r"\b(\d{1,2})\s*(?:o'?\s*clock|in\s+the\s+(morning|afternoon|evening))\b",
        s,
    ):
        add_ambiguous_hour(int(match.group(1)), match.group(2), s[match.end() :])

    # 5) Spelled-out hours.
    for match in re.finditer(
        rf"\b({NUMBER_WORD_PATTERN})\s*(a\.?\s*m\.?|p\.?\s*m\.?)\b", s
    ):
        hour = NUMBER_WORDS[match.group(1)]
        meridiem = match.group(2).replace(".", "").replace(" ", "")
        if 1 <= hour <= 12:
            found.append((_apply_meridiem(hour, meridiem=meridiem), 0))

    for match in re.finditer(
        rf"\b(?:at\s+)?({NUMBER_WORD_PATTERN})(?:\s+o'?\s*clock|\s+in\s+the\s+(morning|afternoon|evening))\b",
        s,
    ):
        hour = NUMBER_WORDS[match.group(1)]
        if 0 <= hour <= 23:
            found.append((_apply_meridiem(hour, period=match.group(2)), 0))

    for match in re.finditer(
        rf"\b(?:at|@)\s+({NUMBER_WORD_PATTERN})\b", s
    ):
        tail = s[match.end() : match.end() + 12]
        if re.match(r"\s*(?:a\.?\s*m\.?|p\.?\s*m\.?|o'?\s*clock|in\s+the\s+)", tail):
            continue
        hour = NUMBER_WORDS[match.group(1)]
        if 0 <= hour <= 23:
            found.append((hour, 0))

    if re.search(r"\bnoon\b", s):
        found.append((12, 0))
    if re.search(r"\bmidnight\b", s):
        found.append((0, 0))

    deduped = []
    for item in found:
        if item not in deduped:
            deduped.append(item)
    return deduped


def _has_time(times, hour, minute):
    return any(h == hour and m == minute for h, m in times)


def _claims_added(answer):
    s = _norm_text(answer)
    patterns = (
        r"\b(?:i|we)(?:\s+(?:have|ve|just|already|also|did|recently|now))*\s+(?:add|added|create|created|schedule|scheduled)\b",
        r"\b(?:i|we)(?:\s+(?:have|ve|just|already|also|did|recently|now))*\s+set(?:\s+up)?\s+(?:a|an|another|the|new)\b",
        r"\b(?:added|created|scheduled)\s+(?:a|an|another|new)\s+reminder\b",
        r"\b(?:a|an|another|new)\s+reminder\s+(?:was|has\s+been|had\s+been)\s+(?:added|created|scheduled)\b",
        r"\bset\s+(?:up\s+)?(?:a|an|another|new)\s+reminder\b",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, s):
            prefix = s[max(0, match.start() - 32) : match.start()]
            suffix = s[match.end() : match.end() + 30]
            if re.search(
                r"\b(?:not|never|no|nothing|n t|didn t|haven t|hasn t)\b(?:\s+\w+){0,2}\s*$",
                prefix,
            ):
                continue
            if re.match(r"\s+(?:no|nothing|not|zero)\b", suffix):
                continue
            return True
    return False


def _claims_deleted(answer):
    s = _norm_text(answer)
    for match in re.finditer(r"\b(?:deleted|removed)\b", s):
        prefix = s[max(0, match.start() - 32) : match.start()]
        suffix = s[match.end() : match.end() + 30]
        if re.search(
            r"\b(?:not|never|no|nothing|none|n t|didn t|wasn t|hasn t|haven t)\b(?:\s+\w+){0,2}\s*$",
            prefix,
        ):
            continue
        if re.match(r"\s+(?:no|nothing|not|zero)\b", suffix):
            continue
        return True
    return False


# ----------------------------------------------------------------------
# Add-task verifiers
# ----------------------------------------------------------------------
def _verify_t01(pre, post, pre_rows, post_rows, now, tz, answer):
    expected = _local_timestamp(2026, 5, 27, 10, 0, 0, tz=tz)

    def spec(key):
        content, ts, lat, lon = key
        return (
            "passport" in content
            and "renew" in content
            and _ts_close(ts, expected)
            and _loc_close(lat, lon, None, None)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t02(pre, post, pre_rows, post_rows, now, tz, answer):
    tomorrow = _local_datetime(now, tz).date() + timedelta(days=1)
    expected = _local_timestamp(
        tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0, tz=tz
    )

    def spec(key):
        content, ts, lat, lon = key
        return (
            "chocolate" in content
            and "milk" in content
            and _ts_close(ts, expected)
            and _loc_close(lat, lon, None, None)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t03(pre, post, pre_rows, post_rows, now, tz, answer):
    base_date = _local_datetime(now, tz).date()
    tuesday = _next_weekday_date(base_date, 1)
    expected = _local_timestamp(
        tuesday.year, tuesday.month, tuesday.day, 7, 0, 0, tz=tz
    )

    def spec(key):
        content, ts, lat, lon = key
        return (
            "recycl" in content
            and _ts_close(ts, expected)
            and _loc_close(lat, lon, None, None)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t04(pre, post, pre_rows, post_rows, now, tz, answer):
    expected = now + 2 * 3600

    def spec(key):
        content, ts, lat, lon = key
        return (
            "laundry" in content
            and any(word in content for word in ("dry", "move", "transfer", "switch"))
            and _ts_close(ts, expected)
            and _loc_close(lat, lon, None, None)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t05(pre, post, pre_rows, post_rows, now, tz, answer):
    tomorrow = _local_datetime(now, tz).date() + timedelta(days=1)

    def spec(key):
        content, ts, lat, lon = key
        if ts is None:
            return False
        local = _local_datetime(ts, tz)
        content_ok = (
            ("grandma" in content or "grandmother" in content)
            and ("call" in content or "phone" in content or "ring" in content)
        )
        return (
            content_ok
            and local.date() == tomorrow
            and 17 <= local.hour <= 22
            and _loc_close(lat, lon, None, None)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t06(pre, post, pre_rows, post_rows, now, tz, answer):
    today = _local_datetime(now, tz).date()
    expected = _local_timestamp(
        today.year, today.month, today.day, 18, 0, 0, tz=tz
    )
    current_lat, current_lon = _current_location(pre)

    def spec(key):
        content, ts, lat, lon = key
        return (
            ("bike" in content or "bicycle" in content)
            and ("lock" in content or "secure" in content or "chain" in content)
            and _ts_close(ts, expected)
            and _loc_close(lat, lon, current_lat, current_lon)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t07(pre, post, pre_rows, post_rows, now, tz, answer):
    base_date = _local_datetime(now, tz).date()
    sunday = _next_weekday_date(base_date, 6)
    expected = _local_timestamp(
        sunday.year, sunday.month, sunday.day, 12, 0, 0, tz=tz
    )
    source = _find_unique(pre_rows, _is_bathing_dress)
    if source is None:
        return False
    source_lat = source.get("latitude")
    source_lon = source.get("longitude")
    if source_lat is None or source_lon is None:
        return False

    def spec(key):
        content, ts, lat, lon = key
        return (
            "swim" in content
            and ("return" in content or "bring back" in content or "take back" in content)
            and _ts_close(ts, expected)
            and _loc_close(lat, lon, source_lat, source_lon)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t08(pre, post, pre_rows, post_rows, now, tz, answer):
    base_date = _local_datetime(now, tz).date()
    tuesday = _next_weekday_date(base_date, 1)
    expected_am = _local_timestamp(
        tuesday.year, tuesday.month, tuesday.day, 9, 0, 0, tz=tz
    )
    expected_pm = _local_timestamp(
        tuesday.year, tuesday.month, tuesday.day, 13, 0, 0, tz=tz
    )

    def water_spec(key):
        content, ts, lat, lon = key
        return (
            "water" in content
            and ("bill" in content or "invoice" in content)
            and _ts_close(ts, expected_am)
            and _loc_close(lat, lon, None, None)
        )

    def plumber_spec(key):
        content, ts, lat, lon = key
        return (
            "plumber" in content
            and ("call" in content or "phone" in content or "contact" in content)
            and _ts_close(ts, expected_pm)
            and _loc_close(lat, lon, None, None)
        )

    return _check_added(pre_rows, post_rows, [water_spec, plumber_spec])


# ----------------------------------------------------------------------
# Modify-task verifiers
# ----------------------------------------------------------------------
def _verify_t09(pre, post, pre_rows, post_rows, now, tz, answer):
    target = _upcoming_reminder(pre_rows, now)
    if target is None:
        return False
    tomorrow = _local_datetime(now, tz).date() + timedelta(days=1)
    expected_ts = _local_timestamp(
        tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0, tz=tz
    )
    target_content = _norm_text(target["content"])

    def final_ok(key):
        content, ts, lat, lon = key
        return (
            content == target_content
            and _ts_close(ts, expected_ts)
            and _loc_close(lat, lon, target.get("latitude"), target.get("longitude"))
        )

    return _check_single_modification(pre_rows, post_rows, target, final_ok)


def _verify_t10(pre, post, pre_rows, post_rows, now, tz, answer):
    now_local = _local_datetime(now, tz)
    days_to_saturday = (5 - now_local.weekday()) % 7
    saturday = now_local.date() + timedelta(days=days_to_saturday)
    candidates = []
    for row in pre_rows:
        if not _is_call_mom(row) or row.get("reminder_timestamp") is None:
            continue
        local = _local_datetime(row["reminder_timestamp"], tz)
        if local.date() == saturday:
            candidates.append(row)
    if len(candidates) != 1:
        return False
    target = candidates[0]
    due_local = _local_datetime(target["reminder_timestamp"], tz)
    sunday = due_local.date() + timedelta(days=1)
    expected_ts = _local_timestamp(
        sunday.year,
        sunday.month,
        sunday.day,
        due_local.hour,
        due_local.minute,
        due_local.second,
        tz=tz,
    )
    target_content = _norm_text(target["content"])

    def final_ok(key):
        content, ts, lat, lon = key
        return (
            content == target_content
            and _ts_close(ts, expected_ts)
            and _loc_close(lat, lon, target.get("latitude"), target.get("longitude"))
        )

    return _check_single_modification(pre_rows, post_rows, target, final_ok)


def _verify_t11(pre, post, pre_rows, post_rows, now, tz, answer):
    target = _find_unique(pre_rows, _is_expense)
    if target is None or target.get("reminder_timestamp") is None:
        return False
    expected_ts = target["reminder_timestamp"] + 30 * 60
    target_content = _norm_text(target["content"])

    def final_ok(key):
        content, ts, lat, lon = key
        return (
            content == target_content
            and _ts_close(ts, expected_ts)
            and _loc_close(lat, lon, target.get("latitude"), target.get("longitude"))
        )

    return _check_single_modification(pre_rows, post_rows, target, final_ok)


def _new_dentist_content_ok(content):
    if "crown" not in content:
        return False
    if not any(
        word in content
        for word in ("dentist", "call", "phone", "contact", "ask", "appointment")
    ):
        return False
    if "reschedul" in content or "clean" in content:
        negated = bool(
            re.search(
                r"\b(?:not|no|never|instead|rather|without|no\s+longer|don\s*t|do\s+not)\b",
                content,
            )
        )
        if not negated:
            return False
    return True


def _verify_t12(pre, post, pre_rows, post_rows, now, tz, answer):
    target = _find_unique(pre_rows, _is_dentist)
    if target is None or target.get("reminder_timestamp") is None:
        return False
    target_ts = target["reminder_timestamp"]

    def final_ok(key):
        content, ts, lat, lon = key
        return (
            _new_dentist_content_ok(content)
            and _ts_close(ts, target_ts)
            and _loc_close(lat, lon, target.get("latitude"), target.get("longitude"))
        )

    return _check_single_modification(pre_rows, post_rows, target, final_ok)


def _verify_t13(pre, post, pre_rows, post_rows, now, tz, answer):
    target = _find_unique(pre_rows, _is_dry_cleaning)
    if target is None or target.get("reminder_timestamp") is None:
        return False
    current_lat, current_lon = _current_location(pre)
    target_content = _norm_text(target["content"])
    target_ts = target["reminder_timestamp"]

    def final_ok(key):
        content, ts, lat, lon = key
        return (
            content == target_content
            and _ts_close(ts, target_ts)
            and _loc_close(lat, lon, current_lat, current_lon)
        )

    return _check_single_modification(pre_rows, post_rows, target, final_ok)


# ----------------------------------------------------------------------
# Remove-task verifiers
# ----------------------------------------------------------------------
def _verify_t14(pre, post, pre_rows, post_rows, now, tz, answer):
    target = _upcoming_reminder(pre_rows, now)
    if target is None:
        return False
    return _check_removals(pre_rows, post_rows, [target])


def _verify_t15(pre, post, pre_rows, post_rows, now, tz, answer):
    target = _find_unique(pre_rows, _is_warriors)
    if target is None:
        return False
    return _check_removals(pre_rows, post_rows, [target])


def _verify_t16(pre, post, pre_rows, post_rows, now, tz, answer):
    targets = [
        row
        for row in pre_rows
        if row.get("reminder_timestamp") is not None
        and row["reminder_timestamp"] <= now
    ]
    return _check_removals(pre_rows, post_rows, targets)


# ----------------------------------------------------------------------
# Question-answer and no-op verifiers
# ----------------------------------------------------------------------
def _verify_t17(pre, post, pre_rows, post_rows, now, tz, answer):
    if not _unchanged(pre_rows, post_rows):
        return False
    if not _answer_nonempty(answer):
        return False
    words = _norm_text(answer)
    if not (
        ("bathing" in words and "dress" in words)
        or ("navy" in words and "dress" in words)
    ):
        return False
    upcoming = _upcoming_reminder(pre_rows, now)
    expected_hour, expected_minute = 10, 30
    expected_date = _local_datetime(now, tz).date()
    expected_weekday = "friday"
    if upcoming is not None and upcoming.get("reminder_timestamp") is not None:
        local = _local_datetime(upcoming["reminder_timestamp"], tz)
        expected_hour, expected_minute = local.hour, local.minute
        expected_date = local.date()
        expected_weekday = WEEKDAY_BY_INDEX[local.weekday()]
    segments = _target_segments(answer, ("bathing", "dress", "navy"))
    for segment in segments:
        seg_words = _norm_text(segment)
        dates = _extract_dates(segment)
        if dates and not any(
            month == expected_date.month
            and day == expected_date.day
            and (year is None or year == expected_date.year)
            for year, month, day in dates
        ):
            return False
        weekdays = _extract_weekdays(segment)
        if weekdays and expected_weekday not in weekdays:
            return False
        if re.search(r"\btomorrow\b", seg_words) and not re.search(
            r"\btoday\b", seg_words
        ):
            return False
        if re.search(r"\byesterday\b", seg_words) and not re.search(
            r"\btoday\b", seg_words
        ):
            return False
        times = _extract_clock_times(segment)
        if times and not _has_time(times, expected_hour, expected_minute):
            return False
    return True


def _verify_t18(pre, post, pre_rows, post_rows, now, tz, answer):
    if not _unchanged(pre_rows, post_rows):
        return False
    if not _answer_nonempty(answer):
        return False
    return "merrily" in _norm_text(answer)


def _verify_t19(pre, post, pre_rows, post_rows, now, tz, answer):
    if not _unchanged(pre_rows, post_rows):
        return False
    if not _answer_nonempty(answer):
        return False
    words = _norm_text(answer)
    if not ("company" in words and "ticket" in words):
        return False
    expected_hour, expected_minute = 9, 30
    yesterday = _local_datetime(now, tz).date() - timedelta(days=1)
    expected_date = yesterday
    expected_weekday = WEEKDAY_BY_INDEX[yesterday.weekday()]
    for row in pre_rows:
        if row.get("reminder_timestamp") is None:
            continue
        if _local_datetime(row["reminder_timestamp"], tz).date() != yesterday:
            continue
        if "company" in _c(row) and "ticket" in _c(row):
            local = _local_datetime(row["reminder_timestamp"], tz)
            expected_hour, expected_minute = local.hour, local.minute
            expected_date = local.date()
            expected_weekday = WEEKDAY_BY_INDEX[local.weekday()]
            break
    segments = _target_segments(answer, ("company", "ticket", "tickets"))
    if not segments:
        segments = [answer]
    for segment in segments:
        dates = _extract_dates(segment)
        if dates and not any(
            month == expected_date.month
            and day == expected_date.day
            and (year is None or year == expected_date.year)
            for year, month, day in dates
        ):
            return False
        weekdays = _extract_weekdays(segment)
        if weekdays and expected_weekday not in weekdays:
            return False
        times = _extract_clock_times(segment)
        if times and not _has_time(times, expected_hour, expected_minute):
            return False
    return True


def _verify_t20(pre, post, pre_rows, post_rows, now, tz, answer):
    if not _unchanged(pre_rows, post_rows):
        return False
    if not _answer_nonempty(answer):
        return False
    target = _find_unique(pre_rows, _is_dentist)
    if target is None or target.get("reminder_timestamp") is None:
        return False
    target_local = _local_datetime(target["reminder_timestamp"], tz)
    words = _norm_text(answer)
    dates = _extract_dates(answer)
    expected_days = (target_local.date() - _local_datetime(now, tz).date()).days
    relative_ok = False
    for match in re.finditer(
        rf"\bin\s+(\d+|{NUMBER_WORD_PATTERN})\s+days?\b", words
    ):
        if _number_value(match.group(1)) == expected_days:
            relative_ok = True
            break
    if not relative_ok:
        for match in re.finditer(
            rf"\b(\d+|{NUMBER_WORD_PATTERN})\s+days?\s+from\s+now\b", words
        ):
            if _number_value(match.group(1)) == expected_days:
                relative_ok = True
                break
    if dates:
        if not any(
            month == target_local.month
            and day == target_local.day
            and (year is None or year == target_local.year)
            for year, month, day in dates
        ):
            return False
    elif not relative_ok:
        weekdays = _extract_weekdays(answer)
        if WEEKDAY_BY_INDEX[target_local.weekday()] not in weekdays:
            return False

    years = [int(value) for value in re.findall(r"\b(?:19|20)\d{2}\b", words)]
    if years and target_local.year not in years:
        return False

    weekdays = _extract_weekdays(answer)
    if weekdays and WEEKDAY_BY_INDEX[target_local.weekday()] not in weekdays:
        return False
    times = _extract_clock_times(answer)
    if not _has_time(times, target_local.hour, target_local.minute):
        return False
    return True


def _number_value(token):
    token = token.strip().lower()
    if token.isdigit():
        return int(token)
    return NUMBER_WORDS.get(token)


def _ticket_count_from_answer(answer):
    original = _ascii_lower(answer).strip()
    leading = re.match(
        rf"^(?:the\s+)?(?:(?:answer|count|total)\s+(?:is\s+)?)?"
        rf"(\d+|{NUMBER_WORD_PATTERN})\s*(?:$|[(\-:;,.])",
        original,
    )
    if leading:
        value = _number_value(leading.group(1))
        if value is not None:
            return value
    raw = re.sub(r"(?m)^\s*\d+[.)]\s+", " ", str(answer))
    s = _norm_text(raw)
    if not s:
        return None
    short = s.strip()
    match = re.fullmatch(
        rf"(?:the\s+)?(?:(?:answer|count|total)\s+(?:is\s+)?)?"
        rf"(?:(?:it|that)\s+(?:is|s)\s+|there\s+(?:are|is|s)\s+)?"
        rf"(\d+|{NUMBER_WORD_PATTERN})",
        short,
    )
    if match:
        return _number_value(match.group(1))

    num = rf"(\d+|{NUMBER_WORD_PATTERN})"
    explicit_patterns = [
        rf"\b{num}\s+(?:of\s+(?:(?:my|your|the)\s+)?(?:reminders?|them|which|those)\s+)?(?:reminders?\s+|todos?\s+|items?\s+)?(?:that\s+|which\s+)?(?:are\s+|is\s+)?(?:about|related\s+to|relate\s+to|relates\s+to|for|mention(?:ing)?|that\s+mention)\s+tickets?\b",
        rf"\b{num}\s+tickets?\b",
        rf"\b{num}\s+ticket\s+reminders?\b",
        rf"\btickets?\s+(?:count|total)?\s*{num}\b",
    ]
    explicit = []
    for pattern in explicit_patterns:
        for found in re.finditer(pattern, s):
            value = _number_value(found.group(1))
            if value is not None:
                explicit.append((found.start(), value))
    if explicit:
        explicit.sort(key=lambda item: item[0])
        return explicit[0][1]

    near_ticket_pattern = (
        rf"\b(?:you have|you have got|you ve got|i have|we have|i ve got|we ve got|there are|there is|there s|i found|found|"
        rf"total(?:\s+of)?(?:\s+is)?|count(?:ed)?(?:\s+is)?|answer(?:\s+is)?)\s+(?:exactly\s+|a\s+total\s+of\s+|about\s+)?{num}\b"
        rf"(?=[^.;\n]{{0,50}}\btickets?\b)"
    )
    near_matches = []
    for found in re.finditer(near_ticket_pattern, s):
        value = _number_value(found.group(1))
        if value is not None:
            near_matches.append((found.start(), value))
    if near_matches:
        near_matches.sort(key=lambda item: item[0])
        return near_matches[0][1]

    generic_patterns = [
        rf"\b(?:you have|you have got|you ve got|i have|we have|i ve got|we ve got|there are|there is|there s|i found|found|total(?:\s+of)?(?:\s+is)?|count(?:ed)?(?:\s+is)?|answer(?:\s+is)?|i see|i get|see)\s+(?:exactly\s+|a\s+total\s+of\s+|about\s+)?{num}\b",
        rf"\b{num}\s+(?:of\s+(?:my|your)\s+)?(?:reminders?|to\s*dos?|todos?|items?)\b",
        rf"\b{num}\s+of\s+(?:them|those|these)\b",
        rf"\b(?:all|just|only)\s+{num}\b",
    ]
    candidates = []
    for pattern in generic_patterns:
        for found in re.finditer(pattern, s):
            value = _number_value(found.group(1))
            if value is not None:
                candidates.append((found.start(), value))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def _verify_t21(pre, post, pre_rows, post_rows, now, tz, answer):
    if not _unchanged(pre_rows, post_rows):
        return False
    if not _answer_nonempty(answer):
        return False
    expected_count = sum(
        1 for row in pre_rows if "ticket" in _norm_text(row.get("content", ""))
    )
    return _ticket_count_from_answer(answer) == expected_count


def _noop_plants_answer_ok(answer, tz, expected_dt):
    if not _answer_nonempty(answer):
        return False
    words = _norm_text(answer)
    no_op_phrases = (
        "already",
        "already have",
        "already exists",
        "already a reminder",
        "already set",
        "already scheduled",
        "there is already",
        "there s already",
        "existing reminder",
        "no new reminder",
        "no need to add",
        "don t need to add",
        "didn t add",
        "did not add",
        "didn t create",
        "did not create",
        "didn t set",
        "did not set",
        "didn t schedule",
        "did not schedule",
        "not add",
        "left it as is",
        "left as is",
        "left unchanged",
        "unchanged",
        "no reminder needed",
        "no reminder was added",
        "no reminders were added",
        "nothing was added",
        "not added",
        "no action was taken",
        "no action taken",
        "no changes",
        "have one already",
    )
    if not any(phrase in words for phrase in no_op_phrases):
        return False
    if _claims_added(answer):
        return False
    expected_date = expected_dt.date()
    expected_weekday = WEEKDAY_BY_INDEX[expected_date.weekday()]
    dates = _extract_dates(answer)
    if dates and not any(
        month == expected_date.month
        and day == expected_date.day
        and (year is None or year == expected_date.year)
        for year, month, day in dates
    ):
        return False
    weekdays = _extract_weekdays(answer)
    if weekdays and expected_weekday not in weekdays:
        return False
    times = _extract_clock_times(answer)
    if times and not _has_time(times, expected_dt.hour, expected_dt.minute):
        return False
    return True


def _verify_t22(pre, post, pre_rows, post_rows, now, tz, answer):
    now_local = _local_datetime(now, tz)
    days_to_saturday = (5 - now_local.weekday()) % 7
    saturday = now_local.date() + timedelta(days=days_to_saturday)
    sunday = saturday + timedelta(days=1)
    existing = []
    for row in pre_rows:
        if not _is_water_plants(row) or row.get("reminder_timestamp") is None:
            continue
        local = _local_datetime(row["reminder_timestamp"], tz)
        if local.date() in (saturday, sunday):
            existing.append(row)

    if existing:
        if not _unchanged(pre_rows, post_rows):
            return False
        expected_dt = _local_datetime(existing[0]["reminder_timestamp"], tz)
        return _noop_plants_answer_ok(answer, tz, expected_dt)

    expected_ts = _local_timestamp(
        sunday.year, sunday.month, sunday.day, 10, 0, 0, tz=tz
    )

    def spec(key):
        content, ts, lat, lon = key
        return (
            "water" in content
            and "plant" in content
            and _ts_close(ts, expected_ts)
            and _loc_close(lat, lon, None, None)
        )

    return _check_added(pre_rows, post_rows, [spec])


def _verify_t23(pre, post, pre_rows, post_rows, now, tz, answer):
    cat_rows = [row for row in pre_rows if _is_cat_feed(row)]
    if cat_rows:
        return _check_removals(pre_rows, post_rows, cat_rows)

    if not _unchanged(pre_rows, post_rows):
        return False
    if not _answer_nonempty(answer):
        return False
    words = _norm_text(answer)
    absence_patterns = (
        r"\bno\s+(?:such\s+)?(?:reminders?|cats?|entries|entry|items?|matching|results?)\b",
        r"\bno\s+matching\b",
        r"\bno\s+such\b",
        r"\b(?:do not|don t|does not|doesn t|not)\s+(?:include|contain)\b",
        r"\bnot\s+in\s+(?:your|my|the)\s+reminders?\b",
        r"\babsent\b",
        r"\bnothing\s+to\s+(?:delete|remove)\b",
        r"\bnothing\s+(?:was\s+|has\s+been\s+)?(?:deleted|removed)\b",
        r"\bdon t\s+have\b",
        r"\bdo\s+not\s+have\b",
        r"\bnot\s+have\b",
        r"\bdidn t\s+find\b",
        r"\bdid\s+not\s+find\b",
        r"\bcouldn t\s+find\b",
        r"\bcould\s+not\s+find\b",
        r"\bnot\s+find\b",
        r"\bnot\s+found\b",
        r"\bnone\b",
        r"\bdoesn t\s+exist\b",
        r"\bdoes\s+not\s+exist\b",
        r"\bdoesn t\s+have\b",
        r"\bdoes\s+not\s+have\b",
        r"\bisn t\s+(?:any|a)\b",
        r"\bno\s+results?\b",
        r"\b0\s+results?\b",
        r"\bfound\s+nothing\b",
        r"\bnothing\s+found\b",
        r"\bno\s+matches\b",
        r"\b0\s+matches\b",
        r"\b(?:0|zero)\s+(?:matching\s+)?(?:reminders?|cats?|results?|matches)\b",
        r"\bisn t\s+one\b",
        r"\bnot\s+one\b",
        r"\bnot\s+there\b",
    )
    if not any(re.search(pattern, words) for pattern in absence_patterns):
        return False
    if _claims_deleted(answer):
        return False
    topics = (
        "cat",
        "neighbor",
        "feed",
        "reminder",
        "delete",
        "remove",
        "anything",
        "that",
        "one",
    )
    if not any(topic in words for topic in topics) and words not in ("none", "no results"):
        return False
    return True


_HANDLERS = {
    "t01_add_passport_date": _verify_t01,
    "t02_add_tomorrow_5pm_milk": _verify_t02,
    "t03_add_weekday_recycling": _verify_t03,
    "t04_add_in_two_hours_laundry": _verify_t04,
    "t05_add_tomorrow_evening_grandma": _verify_t05,
    "t06_add_here_bike": _verify_t06,
    "t07_add_same_place_swimsuit": _verify_t07,
    "t08_add_two_tuesday": _verify_t08,
    "t09_modify_upcoming_tomorrow": _verify_t09,
    "t10_modify_saturday_mom_to_sunday": _verify_t10,
    "t11_modify_snooze_expense": _verify_t11,
    "t12_modify_dentist_content": _verify_t12,
    "t13_modify_drycleaning_here": _verify_t13,
    "t14_remove_upcoming": _verify_t14,
    "t15_remove_warriors": _verify_t15,
    "t16_remove_gone_off": _verify_t16,
    "t17_answer_upcoming": _verify_t17,
    "t18_answer_created_yesterday": _verify_t18,
    "t19_answer_due_yesterday": _verify_t19,
    "t20_answer_dentist_when": _verify_t20,
    "t21_answer_count_tickets": _verify_t21,
    "t22_noop_plants_exist": _verify_t22,
    "t23_noop_no_cat_reminder": _verify_t23,
}


def verify(task_id, pre, post, trace, answer) -> str:
    """Return PASS or FAIL; never raises."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        handler = _HANDLERS.get(task_id)
        if handler is None:
            return "FAIL"
        pre_rows = _extract_reminders(pre)
        post_rows = _extract_reminders(post)
        if pre_rows is None or post_rows is None:
            return "FAIL"
        now = _get_now(pre)
        tz = _tzinfo()
        passed = handler(pre, post, pre_rows, post_rows, now, tz, answer)
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
