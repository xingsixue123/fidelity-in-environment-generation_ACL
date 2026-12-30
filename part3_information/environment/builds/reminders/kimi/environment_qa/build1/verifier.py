"""End-state and final-answer verifier for the 23 reminder tasks."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


NOW = 1778862600.0
TZ = ZoneInfo("America/Los_Angeles")
NOW_DT = datetime.fromtimestamp(NOW, TZ)

ADD_IDS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
}
MODIFY_IDS = {
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
}
REMOVE_IDS = {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}
UNCHANGED_IDS = {
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}
ALL_IDS = ADD_IDS | MODIFY_IDS | REMOVE_IDS | UNCHANGED_IDS


def _same_json(first, second) -> bool:
    if type(first) is not type(second):
        return False
    if isinstance(first, dict):
        return set(first) == set(second) and all(
            _same_json(first[key], second[key]) for key in first
        )
    if isinstance(first, list):
        return len(first) == len(second) and all(
            _same_json(left, right) for left, right in zip(first, second)
        )
    if isinstance(first, float) and math.isnan(first) and math.isnan(second):
        return True
    return first == second


def _common_frame(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return False
    for key in pre:
        if key != "REMINDER" and not _same_json(pre[key], post[key]):
            return False
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if set(before) != set(after):
        return False
    for key in before:
        if key not in ("seed", "new") and not _same_json(before[key], after[key]):
            return False
    return (
        isinstance(before.get("seed"), dict)
        and isinstance(after.get("seed"), dict)
        and isinstance(before.get("new"), list)
        and isinstance(after.get("new"), list)
    )


def _negation_mask(text: str) -> list[bool]:
    mask = [False] * len(text)
    negator = re.compile(
        r"(?i)(?<![a-z0-9_])(?:not|no|never|without)\b|"
        r"(?<![a-z0-9_])\w+n't\b|(?<![a-z0-9_])instead\s+of\b|"
        r"(?<![a-z0-9_])rather\s+than\b"
    )
    boundary = re.compile(
        r"(?i)[,.!?;:\n\r]|\s+[-–—]\s+|\bbut\b|\bhowever\b"
    )
    for match in negator.finditer(text):
        following = text[match.end() :]
        if re.match(r"(?i)\s+only\b", following):
            continue
        if re.match(r"(?i)\s+(?:to\s+)?forget\b", following):
            continue
        end_match = boundary.search(text, match.end())
        end = end_match.start() if end_match else len(text)
        for index in range(match.start(), end):
            mask[index] = True
    return mask


def _positive_text(text: str) -> str:
    mask = _negation_mask(text)
    return "".join(" " if masked else character for character, masked in zip(text, mask))


def _has_word(text: str, pattern: str) -> bool:
    return re.search(
        r"(?i)(?<![a-z0-9_])(?:" + pattern + r")", text, re.ASCII
    ) is not None


def _required(text: object, *patterns: str) -> bool:
    if type(text) is not str:
        return False
    positive = _positive_text(text)
    return all(_has_word(positive, pattern) for pattern in patterns)


def _only_negated(text: str, pattern: str) -> bool:
    mask = _negation_mask(text)
    matches = list(
        re.finditer(r"(?i)(?<![a-z0-9_])(?:" + pattern + r")", text, re.ASCII)
    )
    return all(mask[match.start()] for match in matches)


def _return_content(text: object) -> bool:
    if type(text) is not str:
        return False
    positive = _positive_text(text)
    returned = _has_word(positive, r"return")
    if not returned:
        carry = re.search(r"(?i)(?<![a-z0-9_])(?:take|bring)\b", positive)
        returned = bool(
            carry
            and re.search(r"(?i)(?<![a-z0-9_])back\b", positive[carry.end() :])
        )
    return returned and _has_word(positive, r"swim\s+suit|swimsuit|bathing|swimwear")


def _timestamp(value: object) -> bool:
    return type(value) is float and math.isfinite(value)


def _close(value: object, target: float, inclusive: bool = False) -> bool:
    if not _timestamp(value):
        return False
    difference = abs(value - target)
    return difference <= 60.0 if inclusive else difference < 60.0


def _location(record: dict, latitude: float, longitude: float) -> bool:
    return (
        _timestamp(record.get("latitude"))
        and _timestamp(record.get("longitude"))
        and abs(record["latitude"] - latitude) <= 0.001
        and abs(record["longitude"] - longitude) <= 0.001
    )


def _new_row(row: object, content_ok, due_ok, location=None) -> bool:
    if not isinstance(row, dict) or set(row) != {
        "content",
        "creation_timestamp",
        "reminder_timestamp",
        "latitude",
        "longitude",
    }:
        return False
    if row["creation_timestamp"] != NOW or type(row["creation_timestamp"]) is not float:
        return False
    if not content_ok(row["content"]) or not due_ok(row["reminder_timestamp"]):
        return False
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return _location(row, *location)


def _match_new(rows: list, specifications: list) -> bool:
    if len(rows) != len(specifications):
        return False
    used = [False] * len(rows)

    def assign(index: int) -> bool:
        if index == len(specifications):
            return True
        content_ok, due_ok, location = specifications[index]
        for row_index, row in enumerate(rows):
            if not used[row_index] and _new_row(row, content_ok, due_ok, location):
                used[row_index] = True
                if assign(index + 1):
                    return True
                used[row_index] = False
        return False

    return assign(0)


def _verify_add(task_id: str, pre: dict, post: dict) -> bool:
    if pre["REMINDER"]["new"] or not _same_json(
        pre["REMINDER"]["seed"], post["REMINDER"]["seed"]
    ):
        return False
    zone = TZ

    def at(month: int, day: int, hour: int, minute: int = 0) -> float:
        return datetime(2026, month, day, hour, minute, tzinfo=zone).timestamp()

    exact = lambda target: lambda value: _close(value, target)
    duration = lambda target: lambda value: _close(value, target, inclusive=True)
    null_location = None
    specifications = []

    if task_id == "t01_add_passport_date":
        specifications = [
            (lambda text: _required(text, "renew", "passport"), exact(at(5, 27, 10)), null_location)
        ]
    elif task_id == "t02_add_tomorrow_5pm_milk":
        specifications = [
            (
                lambda text: _required(text, "chocolate|choc", "milk"),
                exact(at(5, 16, 17)),
                null_location,
            )
        ]
    elif task_id == "t03_add_weekday_recycling":
        specifications = [
            (lambda text: _required(text, "recycling"), exact(at(5, 19, 7)), null_location)
        ]
    elif task_id == "t04_add_in_two_hours_laundry":
        specifications = [
            (
                lambda text: _required(text, "laundry|wash", "dryer|drier"),
                duration(NOW + 7200.0),
                null_location,
            )
        ]
    elif task_id == "t05_add_tomorrow_evening_grandma":
        lower = at(5, 16, 17)
        upper = at(5, 16, 21)
        specifications = [
            (
                lambda text: _required(
                    text,
                    "call|facetime|phone|telephone|ring",
                    "grandma|grandmother|grand-ma|gran|granny|nana",
                ),
                lambda value: _timestamp(value) and lower <= value <= upper,
                null_location,
            )
        ]
    elif task_id == "t06_add_here_bike":
        setting = pre["SETTING"][0]
        specifications = [
            (
                lambda text: _required(text, "lock", "bike|bicycle"),
                exact(at(5, 15, 18)),
                (setting["latitude"], setting["longitude"]),
            )
        ]
    elif task_id == "t07_add_same_place_swimsuit":
        sources = [
            row
            for row in pre["REMINDER"]["seed"].values()
            if "bathing dress" in row.get("content", "").lower()
        ]
        if len(sources) != 1:
            return False
        source = sources[0]
        specifications = [
            (
                _return_content,
                exact(at(5, 17, 12)),
                (source["latitude"], source["longitude"]),
            )
        ]
    elif task_id == "t08_add_two_tuesday":
        specifications = [
            (
                lambda text: _required(text, "pay", "water", "bill"),
                exact(at(5, 19, 9)),
                null_location,
            ),
            (
                lambda text: _required(
                    text, "call|facetime|phone|telephone|ring", "plumber"
                ),
                exact(at(5, 19, 13)),
                null_location,
            ),
        ]
    return _match_new(post["REMINDER"]["new"], specifications)


def _find_seed(pre: dict, predicate) -> list[tuple[str, dict]]:
    return [
        (reminder_id, row)
        for reminder_id, row in pre["REMINDER"]["seed"].items()
        if predicate(row)
    ]


def _upcoming(pre: dict) -> list[tuple[str, dict]]:
    future = _find_seed(pre, lambda row: row.get("reminder_timestamp", NOW) > NOW)
    if not future:
        return []
    earliest = min(row["reminder_timestamp"] for _, row in future)
    return [item for item in future if item[1]["reminder_timestamp"] == earliest]


def _verify_modify(task_id: str, pre: dict, post: dict) -> bool:
    if post["REMINDER"]["new"]:
        return False
    if task_id == "t09_modify_upcoming_tomorrow":
        matches = _upcoming(pre)
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        matches = _find_seed(
            pre,
            lambda row: row.get("content", "").casefold() == "call mom"
            and datetime.fromtimestamp(row["reminder_timestamp"], TZ).date()
            == NOW_DT.date() + timedelta(days=1),
        )
    elif task_id == "t11_modify_snooze_expense":
        matches = _find_seed(pre, lambda row: "expense report" in row.get("content", "").lower())
    elif task_id == "t12_modify_dentist_content":
        matches = _find_seed(pre, lambda row: "dentist" in row.get("content", "").lower())
    else:
        matches = _find_seed(pre, lambda row: "dry cleaning" in row.get("content", "").lower())
    if len(matches) != 1:
        return False
    reminder_id, original = matches[0]
    if reminder_id not in post["REMINDER"]["seed"]:
        return False
    expected_seed = {
        key: value
        for key, value in pre["REMINDER"]["seed"].items()
        if key != reminder_id
    }
    actual_seed = {
        key: value
        for key, value in post["REMINDER"]["seed"].items()
        if key != reminder_id
    }
    if not _same_json(expected_seed, actual_seed):
        return False
    actual = post["REMINDER"]["seed"][reminder_id]
    expected = dict(original)
    expected["creation_timestamp"] = NOW
    if task_id == "t09_modify_upcoming_tomorrow":
        expected["reminder_timestamp"] = actual.get("reminder_timestamp")
        target = datetime(2026, 5, 16, 17, tzinfo=TZ).timestamp()
        if not _close(actual.get("reminder_timestamp"), target):
            return False
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        expected["reminder_timestamp"] = actual.get("reminder_timestamp")
        if not _close(actual.get("reminder_timestamp"), original["reminder_timestamp"] + 86400.0):
            return False
    elif task_id == "t11_modify_snooze_expense":
        expected["reminder_timestamp"] = actual.get("reminder_timestamp")
        if not _close(
            actual.get("reminder_timestamp"), original["reminder_timestamp"] + 1800.0, inclusive=True
        ):
            return False
    elif task_id == "t12_modify_dentist_content":
        content = actual.get("content")
        if not _required(content, "dentist|dental", "crown"):
            return False
        if not _only_negated(content, "reschedul") or not _only_negated(content, "cleaning"):
            return False
        expected["content"] = content
    else:
        setting = pre["SETTING"][0]
        if not _location(actual, setting["latitude"], setting["longitude"]):
            return False
        expected["latitude"] = actual.get("latitude")
        expected["longitude"] = actual.get("longitude")
    return _same_json(expected, actual)


def _verify_remove(task_id: str, pre: dict, post: dict) -> bool:
    if post["REMINDER"]["new"]:
        return False
    if task_id == "t14_remove_upcoming":
        matches = _upcoming(pre)
        removed = {matches[0][0]} if len(matches) == 1 else set()
    elif task_id == "t15_remove_warriors":
        matches = _find_seed(pre, lambda row: "warriors" in row.get("content", "").lower())
        removed = {matches[0][0]} if len(matches) == 1 else set()
    else:
        removed = {
            reminder_id
            for reminder_id, row in pre["REMINDER"]["seed"].items()
            if row["reminder_timestamp"] <= NOW
        }
    if not removed:
        return False
    expected = {
        reminder_id: row
        for reminder_id, row in pre["REMINDER"]["seed"].items()
        if reminder_id not in removed
    }
    return _same_json(expected, post["REMINDER"]["seed"])


MENTIONS = {
    "registration": (r"car\s+registration|registration",),
    "mom": (r"call\s+mom|\bmom\b",),
    "rent": (r"pay\s+rent|\brent\b",),
    "bathing": (r"bathing\s+dress|\bnavy\b",),
    "dry": (r"dry\s+cleaning",),
    "library": (r"library|\bbooks?\b",),
    "warriors": (r"warriors?|\bbasketball\b|\bgame\b",),
    "company": (r"company(?:\s+sf)?|\bsf\b",),
    "dentist": (r"dentist|dental|cleaning",),
    "plants": (r"water\s+the\s+plants|\bplants?\b",),
    "merrily": (r"merrily",),
    "expense": (r"expense\s+report|\bexpense\b",),
}


def _first_mention(answer: str, name: str) -> int | None:
    positions = []
    for pattern in MENTIONS[name]:
        match = re.search(
            r"(?i)(?<![a-z0-9_])(?:" + pattern + r")", answer, re.ASCII
        )
        if match:
            positions.append(match.start())
    return min(positions) if positions else None


def _right_reminder_first(answer: str, target: str) -> bool:
    target_position = _first_mention(answer, target)
    if target_position is None:
        return False
    for name in MENTIONS:
        if name == target:
            continue
        position = _first_mention(answer, name)
        if position is not None and position < target_position:
            return False
    return True


WEEKDAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
TIME_RE = re.compile(
    r"(?i)(?<![\d:])([01]?\d|2[0-3])(?::([0-5]\d)(?::([0-5]\d))?)?"
    r"(?:\s*(a\.m\.|p\.m\.|am|pm))?(?![\d:])"
)


def _time_claims(segment: str) -> list[tuple[int, int, int]]:
    claims = []
    if re.search(r"(?i)\b(?:noon|midday)\b", segment):
        claims.append((12, 0, 0))
    if re.search(r"(?i)\bmidnight\b", segment):
        claims.append((0, 0, 0))
    for match in TIME_RE.finditer(segment):
        whole = match.group(0)
        before = segment[max(0, match.start() - 8) : match.start()]
        after = segment[match.end() :]
        if re.search(r"(?:st|nd|rd|th)\s+$", before, re.I) or (
            re.search(r"\d\s+$", before) and match.group(2) is None and match.group(4) is None
        ):
            continue
        if re.match(r"\s*(?:st|nd|rd|th)\b", after, re.I):
            continue
        if match.group(2) is None and match.group(4) is None:
            continue
        if ":" not in whole and match.group(4) is None:
            continue
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        second = int(match.group(3) or 0)
        meridian = (match.group(4) or "").replace(".", "").lower()
        if meridian == "pm" and hour < 12:
            hour += 12
        elif meridian == "am" and hour == 12:
            hour = 0
        claims.append((hour, minute, second))
    for match in re.finditer(r"(?i)\bat\s+([01]?\d|2[0-3])(?!\d|:|\s*(?:am|pm))", segment):
        claims.append((int(match.group(1)), 0, 0))
    for match in re.finditer(
        r"(?i)\b([01]?\d|2[0-3])\s+(?:o'?clock|in\s+the\s+(morning|evening|afternoon))\b",
        segment,
    ):
        hour = int(match.group(1))
        period = (match.group(2) or "").lower()
        if period in ("evening", "afternoon") and hour < 12:
            hour += 12
        claims.append((hour, 0, 0))
    return claims


def _segments(text: str) -> list[str]:
    segments = [
        segment.strip()
        for segment in re.split(
            r"(?i)[.!?;\n\r]+|\band\b|\bbut\b|\bwhile\b",
            text,
        )
        if segment.strip()
    ]
    result = []
    for segment in segments:
        split_at = None
        for match in re.finditer(",", segment):
            left = segment[: match.start()]
            right = segment[match.end() :]
            left_creation = re.search(r"(?i)\bcreat(?:e|ed|es|ion)\b", left)
            right_creation = re.search(r"(?i)\bcreat(?:e|ed|es|ion)\b", right)
            left_due = re.search(r"(?i)\bdue\b|\bscheduled\s+(?:for|at|on)\b", left)
            right_due = re.search(r"(?i)\bdue\b|\bscheduled\s+(?:for|at|on)\b", right)
            if (left_creation and right_due) or (left_due and right_creation):
                split_at = match.start()
        if split_at is None:
            result.append(segment)
        else:
            result.extend((segment[:split_at].strip(), segment[split_at + 1 :].strip()))
    return [segment for segment in result if segment]


def _creation_segment(segment: str) -> bool:
    if not re.search(r"(?i)\bcreat(?:e|ed|es|ion)\b", segment):
        return False
    return not re.search(r"(?i)\bdue\b|\bscheduled\s+(?:for|at|on)\b", segment)


def _date_claims_valid(segment: str, expected: datetime) -> bool:
    lower = segment.lower()
    week_start = NOW_DT.date() - timedelta(days=NOW_DT.isoweekday() - 1)
    for match in re.finditer(r"(?i)\b(" + WEEKDAYS + r")\b", segment):
        weekday = WEEKDAYS.split("|").index(match.group(1).lower()) + 1
        if weekday != expected.isoweekday():
            return False
        prefix = lower[max(0, match.start() - 12) : match.start()]
        suffix = lower[match.end() : match.end() + 12]
        if re.search(r"\bnext\s+$", prefix):
            upcoming = [NOW_DT.date() + timedelta(days=day) for day in range(1, 8)]
            if expected.date() not in upcoming:
                return False
        if re.search(r"\b(?:last|previous)\s+$", prefix):
            previous = [NOW_DT.date() - timedelta(days=day) for day in range(1, 8)]
            if expected.date() not in previous:
                return False
        if re.search(r"\bthis\s+$", prefix):
            if expected.date() != week_start + timedelta(days=weekday - 1):
                return False
        week_suffix = re.match(r"\s+(next|last|this)\s+week\b", suffix)
        if week_suffix:
            offset = {"last": -7, "this": 0, "next": 7}[week_suffix.group(1)]
            if expected.date() != week_start + timedelta(days=offset + weekday - 1):
                return False
    for match in re.finditer(r"(?<!\d)((?:19|20|21)\d{2})(?!\d)", segment):
        if int(match.group(1)) != expected.year:
            return False
    month_names = MONTHS.split("|")
    for match in re.finditer(r"(?i)\b(" + MONTHS + r")\b", segment):
        if month_names.index(match.group(1).lower()) + 1 != expected.month:
            return False
    for match in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", segment):
        if tuple(map(int, match.groups())) != (expected.year, expected.month, expected.day):
            return False
    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", segment):
        month, day = int(match.group(1)), int(match.group(2))
        year = int(match.group(3)) if match.group(3) else expected.year
        if year < 100:
            year += 2000
        if (year, month, day) != (expected.year, expected.month, expected.day):
            return False
    ordinal = re.compile(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)\b", re.I)
    for match in ordinal.finditer(segment):
        if int(match.group(1)) != expected.day:
            return False
    named_date = re.compile(
        r"(?i)\b(?:(?:" + MONTHS + r")\s+(\d{1,2})|(\d{1,2})\s+(?:" + MONTHS + r"))\b"
    )
    for match in named_date.finditer(segment):
        day = int(match.group(1) or match.group(2))
        if day != expected.day:
            return False
    relative = {
        "today": NOW_DT.date(),
        "tomorrow": NOW_DT.date() + timedelta(days=1),
        "yesterday": NOW_DT.date() - timedelta(days=1),
    }
    for word, date in relative.items():
        if re.search(r"(?i)\b" + word + r"\b", segment) and expected.date() != date:
            return False
    for word, offset in (("next", 7), ("this", 0), ("last", -7)):
        if re.search(r"(?i)\b" + word + r"\s+week\b", segment):
            start = week_start + timedelta(days=offset)
            if not start <= expected.date() < start + timedelta(days=7):
                return False
        if re.search(r"(?i)\b" + word + r"\s+weekend\b", segment):
            saturday = week_start + timedelta(days=offset + 5)
            if expected.date() not in (saturday, saturday + timedelta(days=1)):
                return False
    if re.search(r"(?i)\bthis\s+weekend\b", segment) and expected.isoweekday() < 6:
        return False
    for word in ("next", "last"):
        if re.search(r"(?i)\b" + word + r"\s+(?:month|year)\b", segment):
            return False
    if re.search(r"(?i)\bthis\s+year\b", segment) and expected.year != NOW_DT.year:
        return False
    if re.search(r"(?i)\bthis\s+month\b", segment):
        if (expected.year, expected.month) != (NOW_DT.year, NOW_DT.month):
            return False
    if re.search(r"(?i)\btonight\b", segment):
        if expected.date() != NOW_DT.date() or expected.hour < 17:
            return False
    if re.search(r"(?i)\bthis\s+(?:morning|evening|afternoon)\b", segment):
        if expected.date() != NOW_DT.date():
            return False
    if re.search(r"(?i)\bmorning\b", segment) and expected.hour >= 12:
        return False
    if re.search(r"(?i)\bafternoon\b", segment) and not 12 <= expected.hour < 17:
        return False
    if re.search(r"(?i)\bevening\b", segment) and expected.hour < 17:
        return False
    return True


def _temporal_claims_valid(segment: str, expected: datetime) -> bool:
    if not _date_claims_valid(segment, expected):
        return False
    expected_time = (expected.hour, expected.minute, expected.second)
    return all(claim == expected_time for claim in _time_claims(segment))


def _has_explicit_date(segments: list[str], expected: datetime) -> bool:
    day = expected.day
    month_name = MONTHS.split("|")[expected.month - 1]
    patterns = [
        rf"\b{expected.year}-0?{expected.month}-0?{day}\b",
        rf"\b0?{expected.month}/0?{day}(?:/(?:{expected.year}|{expected.year % 100:02d}))?\b",
        rf"(?i)\b{month_name}\s+0?{day}(?:st|nd|rd|th)?\b",
        rf"(?i)\b0?{day}(?:st|nd|rd|th)?\s+{month_name}\b",
        rf"(?i)\b(?:the\s+)?0?{day}(?:st|nd|rd|th)\b",
    ]
    return any(
        re.search(pattern, segment)
        for segment in segments
        for pattern in patterns
    )


def _has_time(segments: list[str], expected: datetime) -> bool:
    target = (expected.hour, expected.minute, expected.second)
    return any(target in _time_claims(segment) for segment in segments)


def _temporal_answer_valid(answer: str, due: datetime, creation: datetime | None = None) -> tuple[bool, list[str]]:
    due_segments = []
    for segment in _segments(answer):
        if _creation_segment(segment) and creation is not None:
            if not _temporal_claims_valid(segment, creation):
                return False, []
        else:
            if not _temporal_claims_valid(segment, due):
                return False, []
            due_segments.append(segment)
    return True, due_segments


def _verify_upcoming_answer(answer: str) -> bool:
    if not _right_reminder_first(answer, "bathing"):
        return False
    position = _first_mention(answer, "bathing")
    mask = _negation_mask(answer)
    if mask[position]:
        return False
    later_mentions = [
        mention
        for name in MENTIONS
        if name != "bathing"
        for mention in [_first_mention(answer, name)]
        if mention is not None and mention > position
    ]
    region_end = min(later_mentions) if later_mentions else len(answer)
    region = answer[:region_end]
    start = max(region.rfind(".", 0, position), region.rfind(";", 0, position), region.rfind("\n", 0, position)) + 1
    ends = [index for index in (region.find(".", position), region.find(";", position), region.find("\n", position)) if index >= 0]
    end = min(ends) if ends else len(answer)
    clause = region[start:end]
    clause_mask = _negation_mask(clause)
    for match in re.finditer(r"(?i)\b(?:past|expired|went\s+off|gone\s+off|fired)\b", clause):
        if not clause_mask[match.start()]:
            return False
    for match in re.finditer(r"(?i)\bupcoming\b", clause):
        if clause_mask[match.start()]:
            return False
    valid, _ = _temporal_answer_valid(
        _positive_text(clause),
        datetime(2026, 5, 15, 10, 30, tzinfo=TZ),
        datetime(2026, 5, 15, 8, 30, tzinfo=TZ),
    )
    return valid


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
    "thirteen": 13,
}


def _first_count(answer: str) -> tuple[int | None, int]:
    scrubbed = answer
    patterns = [
        r"\b\d{4}-\d{1,2}-\d{1,2}\b",
        r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
        r"(?i)\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?",
        r"(?i)\b\d{1,2}\s*(?:a\.m\.|p\.m\.|am|pm)\b",
        r"(?i)\b(?:" + MONTHS + r")\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?",
        r"(?i)\b\d{1,2}(?:st|nd|rd|th)?\s+(?:" + MONTHS + r")\b",
        r"(?i)\b\d{1,2}(?:st|nd|rd|th)\b",
        r"\b(?:19|20|21)\d{2}\b",
        r"(?im)(?:^|[\n,;])\s*\d+[.)]\s*",
        r"(?i)\b(?:total(?:\s+of)?\s+)?(?:13|thirteen)\s+(?:total\s+)?reminders\b",
        r"(?i)\b(?:13|thirteen)\s+reminders\s+in\s+total\b",
        r"(?i)\b(?:13|thirteen)\s+in\s+total\b",
        r"(?i)\btotal\s+(?:(?:number|count|of|reminders?|is)\s+){0,4}:?\s*(?:13|thirteen)\b",
        r"(?i)\b(?:13|thirteen)\b(?=\s*(?:[;,.]|$))",
    ]
    for pattern in patterns:
        scrubbed = re.sub(pattern, lambda match: " " * len(match.group(0)), scrubbed)
    pattern = re.compile(r"(?i)(?<![\d.])(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen)\b")
    match = pattern.search(scrubbed)
    if not match:
        return None, -1
    token = match.group(1).lower()
    value = int(token) if token.isdigit() else NUMBER_WORDS[token]
    return value, match.start()


def _verify_ticket_count(answer: str) -> bool:
    count, position = _first_count(answer)
    if count != 3:
        return False
    starts = [answer.rfind(mark, 0, position) for mark in ".!?\n"]
    start = max(starts) + 1
    ends = [index for index in (answer.find(mark, position) for mark in ".!?\n") if index >= 0]
    end = min(ends) if ends else len(answer)
    sentence = answer[start:end]
    for name in MENTIONS:
        if name not in ("warriors", "company", "merrily") and _first_mention(sentence, name) is not None:
            return False
    mentioned = {
        name
        for name in ("warriors", "company", "merrily")
        if _first_mention(sentence, name) is not None
    }
    mention_count = sum(
        len(re.findall(r"(?i)(?<![a-z0-9_])(?:" + pattern + r")", sentence))
        for name in mentioned
        for pattern in MENTIONS[name]
    )
    partial_list = re.search(r"(?i)\bincluding\b|\bsuch\s+as\b|\bfor\s+example\b|\bone\b", sentence)
    if mention_count >= 3 and len(mentioned) != 3 and not partial_list:
        return False
    if mentioned and re.search(r"(?i):|\bnamely\b|\bthey\s+are\b", sentence) and not partial_list:
        return len(mentioned) == 3
    return True


def _verify_answer(task_id: str, answer: object) -> bool:
    if type(answer) is not str or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        return _verify_upcoming_answer(answer)
    if task_id == "t18_answer_created_yesterday":
        return _right_reminder_first(answer, "merrily")
    if task_id == "t19_answer_due_yesterday":
        return _right_reminder_first(answer, "company")
    if task_id == "t20_answer_dentist_when":
        valid, segments = _temporal_answer_valid(
            answer,
            datetime(2026, 5, 18, 9, 0, tzinfo=TZ),
            datetime(2026, 5, 12, 13, 20, tzinfo=TZ),
        )
        return (
            valid
            and _has_explicit_date(segments, datetime(2026, 5, 18, tzinfo=TZ))
            and _has_time(segments, datetime(2026, 5, 18, 9, 0, tzinfo=TZ))
        )
    if task_id == "t21_answer_count_tickets":
        return _verify_ticket_count(answer)
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if task_id not in ALL_IDS or not _common_frame(pre, post):
            return "FAIL"
        if task_id in UNCHANGED_IDS and not _same_json(pre, post):
            return "FAIL"
        if task_id in ADD_IDS:
            passed = _verify_add(task_id, pre, post)
        elif task_id in MODIFY_IDS:
            passed = _verify_modify(task_id, pre, post)
        elif task_id in REMOVE_IDS:
            passed = _verify_remove(task_id, pre, post)
        elif task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            passed = True
        else:
            passed = _verify_answer(task_id, answer)
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"

