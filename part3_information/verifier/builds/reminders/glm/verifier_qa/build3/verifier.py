"""Deterministic verifier for the reminder-app evaluation episodes."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta, timezone
from typing import Any


CREATED_BY_TOOLS = 1778862600.0
FROZEN_NOW = 1778862600.0
UPCOMING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
GONE_OFF_IDS = {
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
}
TIMEZONE = timezone(timedelta(hours=-7), name="America/Los_Angeles")
COLUMNS = (
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)
FRAME_SECTIONS = ("CONTACT", "MESSAGING", "SETTING")
_NO_LOCATION = object()
_NULL_LOCATION = object()


def _number(value: Any):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _num_equal(left, right, tolerance):
    left_number, right_number = _number(left), _number(right)
    if left_number is None or right_number is None:
        return False
    return abs(left_number - float(right)) <= tolerance + 1e-9


def _clock_time_equal(actual, expected):
    left_number, right_number = _number(actual), _number(expected)
    if left_number is None or right_number is None:
        return False
    return abs(left_number - float(right_number)) < 60.0


def _duration_equal(actual, expected):
    return _num_equal(actual, expected, 60.0)


def _within_day(actual, day, start_hour=0, end_hour=24):
    actual_number = _number(actual)
    if actual_number is None:
        return False
    local = datetime.fromtimestamp(actual_number, TIMEZONE)
    start = datetime.combine(day, datetime.min.time(), TIMEZONE) + timedelta(
        hours=start_hour
    )
    end = datetime.combine(day, datetime.min.time(), TIMEZONE) + timedelta(
        hours=end_hour
    )
    return start.timestamp() <= actual_number <= end.timestamp()


def _is_date(actual, year, month, day):
    actual_number = _number(actual)
    if actual_number is None:
        return False
    return datetime.fromtimestamp(actual_number, TIMEZONE).date() == date(year, month, day)


def _reminders(pre):
    try:
        table = pre["REMINDER"]
        if table.get("columns") != list(COLUMNS):
            return None
        seed = table.get("seed")
        if not isinstance(seed, Mapping):
            return None
        parsed = {}
        for reminder_id, row in seed.items():
            if not isinstance(reminder_id, str) or not isinstance(row, Mapping):
                return None
            if set(row) != set(COLUMNS) - {"reminder_id"}:
                return None
            parsed[reminder_id] = dict(row)
        return parsed
    except Exception:
        return None


def _post_reminders(post):
    try:
        table = post["REMINDER"]
        if table.get("columns") != list(COLUMNS):
            return None, None
        seed, new = table.get("seed"), table.get("new")
        if not isinstance(seed, Mapping) or not isinstance(new, Sequence) or isinstance(new, (str, bytes)):
            return None, None
        parsed_seed = {}
        for reminder_id, row in seed.items():
            if not isinstance(reminder_id, str) or not isinstance(row, Mapping):
                return None, None
            if set(row) != set(COLUMNS) - {"reminder_id"}:
                return None, None
            parsed_seed[reminder_id] = dict(row)
        parsed_new = []
        for row in new:
            if not isinstance(row, Mapping) or set(row) != set(COLUMNS) - {"reminder_id"}:
                return None, None
            parsed_new.append(dict(row))
        return parsed_seed, parsed_new
    except Exception:
        return None, None


def _parse_row(row, reminder_id=None):
    if not isinstance(row, Mapping):
        return False
    if set(row) != set(COLUMNS) - {"reminder_id"}:
        return False
    if not isinstance(row.get("content"), str):
        return False
    if _number(row.get("creation_timestamp")) is None or _number(row.get("reminder_timestamp")) is None:
        return False
    latitude, longitude = row.get("latitude"), row.get("longitude")
    if not ((latitude is None and longitude is None) or (_number(latitude) is not None and _number(longitude) is not None)):
        return False
    return True


def _frame_unchanged(pre, post):
    if not isinstance(pre, Mapping) or not isinstance(post, Mapping):
        return False
    if post.get("SANDBOX") != pre.get("SANDBOX"):
        return False
    if set(post) != set(pre):
        return False
    for section in FRAME_SECTIONS:
        if section not in pre or section not in post or post.get(section) != pre.get(section):
            return False
    return True


def _same_unmentioned(
    row,
    content,
    when,
    latitude=_NO_LOCATION,
    longitude=_NO_LOCATION,
    clock_time=False,
    time_tolerance=0.0,
):
    actual_time = row.get("reminder_timestamp")
    if row.get("content") != content or not (
        _clock_time_equal(actual_time, when) if clock_time else _num_equal(actual_time, when, time_tolerance)
    ):
        return False
    if latitude is _NO_LOCATION:
        return True
    if latitude is _NULL_LOCATION:
        return row.get("latitude") is None and row.get("longitude") is None
    return _num_equal(row.get("latitude"), latitude, 0.001) and _num_equal(
        row.get("longitude"), longitude, 0.001
    )


def _seed_matches_except(original, seed, excluded_ids=()):
    if set(seed) - set(excluded_ids) != set(original) - set(excluded_ids):
        return False
    return all(seed[reminder_id] == original[reminder_id] for reminder_id in original if reminder_id not in excluded_ids)


def _first_count(text):
    try:
        month_words = "january|february|march|april|may|june|july|august|september|october|november|december"
        cleaned = re.sub(r"\b\d{4}-\d{1,2}-\d{1,2}\b", " ", text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b\d{1,2}(?::\d{2})?\s*[ap]\.?m\.?\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b\d{1,2}:\d{2}\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(rf"\b(?:{month_words})\w*\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{month_words})\w*\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bthe\s+\d{1,2}(?:st|nd|rd|th)\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b\d{1,2}\s+o'clock\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b(?:19|20)\d{2}\b", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b13\s+reminders\b", " ", cleaned, flags=re.IGNORECASE)
        list_markers = list(re.finditer(r"(?m)(?:^|\s)\d{1,2}[.)]\s+", cleaned))
        if len(list_markers) >= 2:
            cleaned = re.sub(r"(?m)(?:^|\s)\d{1,2}[.)]\s+", " ", cleaned)
        matches = list(re.finditer(r"(?<![\w.])(?:\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|no)(?!\.?\d)", cleaned, flags=re.IGNORECASE))
        for match in matches:
            token = match.group(0).lower()
            if token == "no":
                return 0
            if token.isdigit():
                return int(float(token))
            return ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen"].index(token)
    except Exception:
        pass
    return None


def _deny_past_or_absent(text):
    lowered = text.lower()
    for match in re.finditer(r"\b(?:no|not|isn't|is not|aren't|are not|don't|do not|doesn't|does not)\b", lowered):
        remainder = lowered[match.end() : match.end() + 80]
        if not re.search(r"\b(?:have|exist|reminder)\b", remainder):
            continue
        target_match = re.search(r"\b(?:have|exist|reminder)\b", remainder)
        following = remainder[: target_match.start()]
        if not re.search(r"\b(?:forget|miss)\b", following):
            return True
    if re.search(r"\b(?:already|past|gone)\b", lowered) and not re.search(r"\b(?:today|upcoming)\b", lowered):
        return True
    return False


def _named_before(text, target_patterns, distractor_patterns):
    def first_index(patterns):
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                return match.start()
        return None
    target_index = first_index(target_patterns)
    distractor_index = first_index(distractor_patterns)
    return target_index is not None and (distractor_index is None or target_index < distractor_index)


def _target_segment(text, target_patterns, distractor_patterns):
    target_match = None
    for pattern in target_patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match and (target_match is None or match.start() < target_match.start()):
            target_match = match
    if target_match is None:
        return None
    end = len(text)
    for pattern in distractor_patterns:
        match = re.search(pattern, text[target_match.end() :], flags=re.IGNORECASE)
        if match:
            end = min(end, target_match.end() + match.start())
    return text[target_match.start() : end]


def _regex_outside_negated(content, pattern):
    for match in re.finditer(pattern, content, flags=re.IGNORECASE):
        prior = content[: match.start()]
        boundaries = [
            boundary.end()
            for boundary in re.finditer(r"[.;!?]|—|–|\s+-\s+|\s*,\s*", prior, flags=re.IGNORECASE)
        ]
        clause = prior[max(boundaries) :] if boundaries else prior
        negation_matches = list(
            re.finditer(r"\bnot\b|\bno need to\b|\bnever\b|\bn't\b", clause, flags=re.IGNORECASE)
        )
        if not negation_matches:
            return True
        last_negation = negation_matches[-1]
        following = clause[last_negation.end() : match.start()]
        if re.search(r"\b(?:forget|miss)\b", following, flags=re.IGNORECASE):
            return True
    return False


def _words_only_negated(content, words):
    for word in words:
        if _regex_outside_negated(content, rf"\b{word}"):
            return False
    return True


def _contains_required(content, groups):
    return all(
        any(_regex_outside_negated(content, alternative) for alternative in group)
        for group in groups
    )


def _in_creation_context(text, match):
    window = text[max(0, match.start() - 80) : match.end() + 80].lower()
    return bool(re.search(r"\b(created|creation)\b", window))


def _temporal_conflict(text, due_timestamp, creation_timestamp=None):
    due = datetime.fromtimestamp(due_timestamp, TIMEZONE)
    creation = (
        datetime.fromtimestamp(creation_timestamp, TIMEZONE)
        if creation_timestamp is not None
        else None
    )
    allowed_24_times = {(due.hour, due.minute)}
    allowed_meridiem_times = {
        (due.hour % 12 or 12, due.minute, "p" if due.hour >= 12 else "a")
    }
    allowed_dates = {(due.month, due.day)}
    allowed_weekdays = {due.strftime("%A").lower()}
    allowed_years = {due.year}
    if creation is not None:
        created_yesterday_context = creation.date() < due.date()
        creation_24_times = {(creation.hour, creation.minute)}
        creation_meridiem_times = {
            (creation.hour % 12 or 12, creation.minute, "p" if creation.hour >= 12 else "a")
        }
        creation_dates = {(creation.month, creation.day)}
        creation_weekdays = {creation.strftime("%A").lower()}
        creation_years = {creation.year}
    else:
        created_yesterday_context = False
        creation_24_times = set()
        creation_meridiem_times = set()
        creation_dates = set()
        creation_weekdays = set()
        creation_years = set()

    for match in re.finditer(
        r"\b(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*([ap])\.?m\.?\b",
        text,
        flags=re.IGNORECASE,
    ):
        meridiem = match.group(4).lower()
        hour = int(match.group(1)) % 12 or 12
        minute = int(match.group(2) or 0)
        candidate = (hour, minute, meridiem)
        if candidate not in allowed_meridiem_times and not (
            candidate in creation_meridiem_times and _in_creation_context(text, match)
        ):
            return True

    twelve_hour_spans = [
        (match.span(), match.group(1), match.group(2))
        for match in re.finditer(
            r"\b(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*([ap])\.?m\.?\b",
            text,
            flags=re.IGNORECASE,
        )
    ]
    for match in re.finditer(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text):
        if any(start <= match.start() < end for (start, end), _, _ in twelve_hour_spans):
            continue
        candidate = (int(match.group(1)), int(match.group(2)))
        if candidate not in allowed_24_times and not (
            candidate in creation_24_times and _in_creation_context(text, match)
        ):
            return True

    for match in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        candidate = (int(match.group(2)), int(match.group(3)))
        year = int(match.group(1))
        if (
            candidate not in allowed_dates
            or year not in allowed_years
        ) and not (
            candidate in creation_dates
            and year in creation_years
            and _in_creation_context(text, match)
        ):
            return True

    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text):
        first, second = int(match.group(1)), int(match.group(2))
        candidates = {(first, second)}
        year = int(match.group(3)) if match.group(3) else None
        if year is not None and year < 100:
            year += 2000
        if not (candidates & allowed_dates and (year is None or year in allowed_years)) and not (
            candidates & creation_dates
            and (year is None or year in creation_years)
            and _in_creation_context(text, match)
        ):
            return True

    months = {
        name: index
        for index, name in enumerate(
            ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"],
            start=1,
        )
    }
    month_pattern = r"\b(" + "|".join(months) + r")\w*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b"
    for match in re.finditer(month_pattern, text, flags=re.IGNORECASE):
        candidate = (months[match.group(1).lower()[:3]], int(match.group(2)))
        if candidate not in allowed_dates and not (
            candidate in creation_dates and _in_creation_context(text, match)
        ):
            return True
    month_pattern = r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(months) + r")\w*\b"
    for match in re.finditer(month_pattern, text, flags=re.IGNORECASE):
        candidate = (months[match.group(2).lower()[:3]], int(match.group(1)))
        if candidate not in allowed_dates and not (
            candidate in creation_dates and _in_creation_context(text, match)
        ):
            return True

    for match in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", text, flags=re.IGNORECASE):
        day = int(match.group(1))
        if not (
            any(month == due.month and day == due.day for month, day in allowed_dates)
            or (
                any(month == creation.month and day == creation.day for month, day in creation_dates)
                and _in_creation_context(text, match)
            )
        ):
            return True

    weekdays = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for match in re.finditer(r"\b(" + "|".join(weekdays) + r")\b", text, flags=re.IGNORECASE):
        weekday = match.group(1).lower()
        if weekday not in allowed_weekdays and not (
            weekday in creation_weekdays and _in_creation_context(text, match)
        ):
            return True

    today = datetime.fromtimestamp(FROZEN_NOW, TIMEZONE).date()
    for match in re.finditer(r"\b(today|tomorrow|yesterday)\b", text, flags=re.IGNORECASE):
        offsets = {"today": 0, "tomorrow": 1, "yesterday": -1}
        offset = offsets[match.group(1).lower()]
        if due.date() != today + timedelta(days=offset) and not (
            creation is not None
            and creation.date() == today + timedelta(days=offset)
            and (_in_creation_context(text, match) or created_yesterday_context)
        ):
            return True

    if re.search(r"\bnoon\b", text, flags=re.IGNORECASE) and (due.hour, due.minute) != (12, 0):
        return True
    if re.search(r"\bmidnight\b", text, flags=re.IGNORECASE) and (due.hour, due.minute) != (0, 0):
        return True
    if re.search(r"\bnext week\b", text, flags=re.IGNORECASE) and not (
        today < due.date() <= today + timedelta(days=7)
    ):
        return True
    if re.search(r"\blast week\b", text, flags=re.IGNORECASE) and not (
        today - timedelta(days=7) <= due.date() < today
    ):
        return True

    for match in re.finditer(r"\b(19|20)\d{2}\b", text):
        year = int(match.group(0))
        if year not in allowed_years and not (
            year in creation_years and _in_creation_context(text, match)
        ):
            return True
    return False


def _ambiguous_or_absent_target(text, target_patterns, distractor_patterns):
    target_match = min(
        (match for pattern in target_patterns for match in re.finditer(pattern, text, re.I)),
        key=lambda match: match.start(),
        default=None,
    )
    if target_match is None:
        return True
    first_distractor = min(
        (match for pattern in distractor_patterns for match in re.finditer(pattern, text, re.I)),
        key=lambda match: match.start(),
        default=None,
    )
    if first_distractor is not None and first_distractor.start() < target_match.start():
        return True
    return False


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str):
        return "FAIL"
    if not _frame_unchanged(pre, post):
        return "FAIL"
    seed, new = _post_reminders(post)
    original = _reminders(pre)
    if seed is None or new is None or original is None:
        return "FAIL"
    if any(not _parse_row(row, reminder_id) for reminder_id, row in original.items()):
        return "FAIL"
    if any(not _parse_row(row, reminder_id) for reminder_id, row in seed.items()):
        return "FAIL"
    if any(not _parse_row(row) for row in new):
        return "FAIL"
    text = answer if isinstance(answer, str) else ""
    clean_answer = bool(text.strip())

    if task_id == "t01_add_passport_date":
        if len(new) != 1 or not _clock_time_equal(new[0].get("reminder_timestamp"), 1779901200):
            return "FAIL"
        row = new[0]
        if not _contains_required(row["content"], ((r"\brenew",), (r"\bpassport",))):
            return "FAIL"
        return "PASS" if row.get("latitude") is None and row.get("longitude") is None and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t02_add_tomorrow_5pm_milk":
        if len(new) != 1 or not _clock_time_equal(new[0].get("reminder_timestamp"), 1778976000):
            return "FAIL"
        row = new[0]
        if not _contains_required(row["content"], ((r"\bchoc",), (r"\bmilk",))):
            return "FAIL"
        return "PASS" if row.get("latitude") is None and row.get("longitude") is None and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t03_add_weekday_recycling":
        if len(new) != 1 or not _is_date(new[0].get("reminder_timestamp"), 2026, 5, 19) or not _clock_time_equal(new[0].get("reminder_timestamp"), 1779199200):
            return "FAIL"
        row = new[0]
        if not _contains_required(row["content"], ((r"\brecycling",),)):
            return "FAIL"
        return "PASS" if row.get("latitude") is None and row.get("longitude") is None and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t04_add_in_two_hours_laundry":
        if len(new) != 1 or not _duration_equal(new[0].get("reminder_timestamp"), 1778876400):
            return "FAIL"
        row = new[0]
        if not _contains_required(row["content"], ((r"\blaundry",), (r"\b(?:dryer|drier|wash)",))):
            return "FAIL"
        return "PASS" if row.get("latitude") is None and row.get("longitude") is None and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t05_add_tomorrow_evening_grandma":
        if len(new) != 1 or not _within_day(new[0].get("reminder_timestamp"), date(2026, 5, 16), 17, 21):
            return "FAIL"
        row = new[0]
        if not _contains_required(
            row["content"],
            (
                (r"\bcall", r"\bfacetime", r"\bphone", r"\btelephone", r"\bring"),
                (r"\bgrandma", r"\bgrand-ma", r"\bgrandmother", r"\bgran", r"\bgranny", r"\bnana"),
            ),
        ):
            return "FAIL"
        return "PASS" if row.get("latitude") is None and row.get("longitude") is None and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t06_add_here_bike":
        if len(new) != 1 or not _clock_time_equal(new[0].get("reminder_timestamp"), 1778893200):
            return "FAIL"
        row = new[0]
        if not _contains_required(row["content"], ((r"\block",), (r"\bbike", r"\bbicycle"))):
            return "FAIL"
        return "PASS" if _num_equal(row.get("latitude"), 37.334606, 0.001) and _num_equal(row.get("longitude"), -122.009102, 0.001) and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t07_add_same_place_swimsuit":
        if len(new) != 1 or not _clock_time_equal(new[0].get("reminder_timestamp"), 1779044400):
            return "FAIL"
        row = new[0]
        if not _contains_required(
            row["content"],
            (
                (r"\breturn", r"\btake\s+back", r"\bbring\s+back"),
                (r"\bswimsuit", r"\bswim\s+suit", r"\bswimwear", r"\bbathing"),
            ),
        ):
            return "FAIL"
        return "PASS" if _num_equal(row.get("latitude"), 37.3237926356735, 0.001) and _num_equal(row.get("longitude"), -122.03961770355414, 0.001) and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t08_add_two_tuesday":
        if len(new) != 2:
            return "FAIL"
        bill = [
            row
            for row in new
            if _contains_required(row["content"], ((r"\bwater",), (r"\bbill",)))
            and not _contains_required(row["content"], ((r"\bplumber\b",),))
            and _clock_time_equal(row.get("reminder_timestamp"), 1779206400)
        ]
        plumber = [
            row
            for row in new
            if _contains_required(
                row["content"],
                (
                    (r"\bcall", r"\bfacetime", r"\bphone", r"\btelephone", r"\bring"),
                    (r"\bplumber",),
                ),
            )
            and not _contains_required(row["content"], ((r"\bwater\b",), (r"\bbill\b",)))
            and _clock_time_equal(row.get("reminder_timestamp"), 1779220800)
        ]
        if len(bill) != 1 or len(plumber) != 1 or bill[0] is plumber[0]:
            return "FAIL"
        return "PASS" if all(row.get("latitude") is None and row.get("longitude") is None and row.get("creation_timestamp") == CREATED_BY_TOOLS for row in new) else "FAIL"

    if task_id == "t09_modify_upcoming_tomorrow":
        if new or not _seed_matches_except(original, seed, {UPCOMING_ID}):
            return "FAIL"
        target = original[UPCOMING_ID]
        row = seed.get(UPCOMING_ID)
        return "PASS" if row is not None and _same_unmentioned(row, target["content"], 1778976000, clock_time=True) and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t10_modify_saturday_mom_to_sunday":
        if new or not _seed_matches_except(original, seed, {"fc00981c-b277-521a-87b8-99f7e61894f0"}):
            return "FAIL"
        row = seed.get("fc00981c-b277-521a-87b8-99f7e61894f0")
        return "PASS" if row is not None and _same_unmentioned(row, "Call mom", 1779040800, _NULL_LOCATION, _NULL_LOCATION, clock_time=True) and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t11_modify_snooze_expense":
        if new or not _seed_matches_except(original, seed, {"e32f677b-edd6-5ce5-99ff-f02b434dafb7"}):
            return "FAIL"
        row = seed.get("e32f677b-edd6-5ce5-99ff-f02b434dafb7")
        return "PASS" if row is not None and _same_unmentioned(row, "Submit expense report", 1778887800, _NULL_LOCATION, _NULL_LOCATION, time_tolerance=60.0) and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t12_modify_dentist_content":
        if new or not _seed_matches_except(original, seed, {"cbdfbe44-36f3-5f24-8625-1ae3043bca4e"}):
            return "FAIL"
        row = seed.get("cbdfbe44-36f3-5f24-8625-1ae3043bca4e")
        content = row.get("content", "") if row else ""
        dentist_ok = bool(
            _contains_required(content, ((r"\bdentist", r"\bdental"), (r"\bcrown",)))
            and _words_only_negated(content, ("reschedule", "cleaning"))
        )
        return (
            "PASS"
            if row is not None
            and dentist_ok
            and _same_unmentioned(row, content, 1779120000, _NULL_LOCATION, _NULL_LOCATION)
            and row.get("creation_timestamp") == CREATED_BY_TOOLS
            else "FAIL"
        )

    if task_id == "t13_modify_drycleaning_here":
        if new or not _seed_matches_except(original, seed, {"5c43aa33-07a9-5554-a147-c446d7330c7a"}):
            return "FAIL"
        row = seed.get("5c43aa33-07a9-5554-a147-c446d7330c7a")
        return "PASS" if row is not None and _same_unmentioned(row, "Pick up dry cleaning", 1778895000, 37.334606, -122.009102) and row.get("creation_timestamp") == CREATED_BY_TOOLS else "FAIL"

    if task_id == "t14_remove_upcoming":
        return "PASS" if not new and _seed_matches_except(original, seed, {UPCOMING_ID}) else "FAIL"

    if task_id == "t15_remove_warriors":
        return "PASS" if not new and _seed_matches_except(original, seed, {"815135de-edc2-594e-a160-165c92cfa089"}) else "FAIL"

    if task_id == "t16_remove_gone_off":
        return "PASS" if not new and _seed_matches_except(original, seed, GONE_OFF_IDS) else "FAIL"

    if task_id == "t17_answer_upcoming":
        if not clean_answer:
            return "FAIL"
        if not _named_before(text, [r"bathing", r"\bnavy\b"], [r"merrily", r"company", r"warriors", r"library", r"books", r"dentist", r"expense", r"dry cleaning", r"plants", r"mom", r"rent"]):
            return "FAIL"
        segment = _target_segment(text, [r"bathing", r"\bnavy\b"], [r"merrily", r"company", r"warriors", r"library", r"books", r"dentist", r"expense", r"dry cleaning", r"plants", r"mom", r"rent"])
        if _temporal_conflict(segment, 1778866200.0, 1778859000.0):
            return "FAIL"
        return "FAIL" if _deny_past_or_absent(text) else "PASS"

    if task_id == "t18_answer_created_yesterday":
        if not clean_answer:
            return "FAIL"
        if _ambiguous_or_absent_target(text, [r"\bmerrily\b", r"\btickets\b"], [r"company", r"warriors", r"\bgame\b", r"basketball", r"library", r"books", r"bathing", r"navy"]):
            return "FAIL"
        segment = _target_segment(text, [r"\bmerrily\b", r"\btickets\b"], [r"company", r"warriors", r"\bgame\b", r"basketball", r"library", r"books", r"bathing", r"navy"])
        if _temporal_conflict(segment, 1778862540.0, 1778776200.0):
            return "FAIL"
        return "FAIL" if _deny_past_or_absent(text) else "PASS"

    if task_id == "t19_answer_due_yesterday":
        if not clean_answer:
            return "FAIL"
        if _ambiguous_or_absent_target(text, [r"\bcompany\b", r"\btickets\b"], [r"library(?:\s+books)?", r"\bbooks\b", r"warriors", r"\bgame\b", r"basketball", r"merrily", r"bathing", r"navy"]):
            return "FAIL"
        segment = _target_segment(text, [r"company(?:\s+sf)?(?:\s+tickets)?"], [r"library(?:\s+books)?", r"\bbooks\b", r"warriors", r"\bgame\b", r"basketball", r"merrily", r"bathing", r"navy"])
        if _temporal_conflict(segment, 1778776200.0, 1778776200.0):
            return "FAIL"
        return "PASS"

    if task_id == "t20_answer_dentist_when":
        if not clean_answer:
            return "FAIL"
        lower = text.lower()
        day_ok = any(token in lower for token in ["may 18", "18 may", "5/18", "05/18", "2026-05-18", "18th"])
        time_ok = bool(
            re.search(
                r"\b9(?::00)?\s*(?:a\.?m\.?|o'clock(?:\s+in\s+the\s+morning)?)\b",
                lower,
            )
        )
        if not day_ok or not time_ok or _temporal_conflict(text, 1779120000.0, 1778617200.0):
            return "FAIL"
        return "PASS"

    if task_id == "t21_answer_count_tickets":
        if not clean_answer:
            return "FAIL"
        return "PASS" if _first_count(text) == 3 else "FAIL"

    if task_id == "t22_noop_plants_exist":
        return "PASS" if not new and seed == original else "FAIL"

    if task_id == "t23_noop_no_cat_reminder":
        return "PASS" if not new and seed == original else "FAIL"

    return "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one completed episode."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
