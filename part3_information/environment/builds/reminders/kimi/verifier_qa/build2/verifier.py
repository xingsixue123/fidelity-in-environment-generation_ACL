from __future__ import annotations

import math
import re
from typing import Any, Iterable

from common import (
    ADD_TASKS,
    BATHING_ID,
    COMPANY_ID,
    DENTIST_ID,
    DRY_CLEANING_ID,
    EXPENSE_ID,
    LIBRARY_ID,
    MERRILY_ID,
    NOW,
    SATURDAY_MOM_ID,
    TASK_IDS,
    WARRIORS_ID,
)

ASCII_I = re.IGNORECASE | re.ASCII
ROW_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
CALL_WORDS = ("call", "facetime", "phone", "telephone", "ring")
GRANDMA_WORDS = ("grandma", "grandmother", "grand-ma", "gran", "granny", "nana")
NEGATION_RE = re.compile(
    r"(?:^|[^a-z])(?:no|not|never|without|don't|dont|do not|doesn't|doesnt|does not|"
    r"didn't|didnt|did not|isn't|isnt|is not|aren't|arent|are not|no need|instead of|rather than)"
    r"(?:[^a-z]|$)",
    ASCII_I,
)


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    if keyword in {"take back", "bring back"}:
        verb = keyword.split()[0]
        body = rf"{verb}(?:\s+[a-z]+){{0,5}}\s+back"
    else:
        body = re.escape(keyword).replace(r"\ ", r"\s+").replace(r"\-", r"\s*-\s*")
    return re.compile(rf"(?<!\w)(?a:{body})", re.IGNORECASE)


def _keyword_matches(text: str, keyword: str) -> Iterable[re.Match[str]]:
    return _keyword_pattern(keyword).finditer(text)


def _is_negated(text: str, start: int) -> bool:
    line_start = max(text.rfind("\n", 0, start), text.rfind(".", 0, start), text.rfind("!", 0, start), text.rfind("?", 0, start), text.rfind(";", 0, start)) + 1
    prefix = text[line_start:start]
    conjunction = list(re.finditer(r"\b(?:and|but|yet)\b|[,;:]", prefix, ASCII_I))
    if conjunction:
        prefix = prefix[conjunction[-1].end():]
    prefix = re.sub(r"\b(?:don't|dont|do not|never|not)\s+(?:to\s+)?forget\b", "", prefix, flags=ASCII_I)
    return bool(NEGATION_RE.search(prefix))


def _positive_keyword(text: str, keyword: str) -> bool:
    return any(not _is_negated(text, match.start()) for match in _keyword_matches(text, keyword))


def _has_groups(text: Any, groups: Iterable[Iterable[str]]) -> bool:
    if not isinstance(text, str):
        return False
    return all(any(_positive_keyword(text, word) for word in alternatives) for alternatives in groups)


def _only_negated(text: str, keywords: Iterable[str]) -> bool:
    for keyword in keywords:
        for match in _keyword_matches(text, keyword):
            if not _is_negated(text, match.start()):
                return False
    return True


def _time_matches(actual: Any, expected: float, tolerance: float, inclusive: bool) -> bool:
    if not _number(actual):
        return False
    difference = abs(float(actual) - expected)
    return difference <= tolerance if inclusive else difference < tolerance


def _location_matches(row: dict[str, Any], latitude: float, longitude: float) -> bool:
    actual_latitude = row.get("latitude")
    actual_longitude = row.get("longitude")
    return (
        _number(actual_latitude)
        and _number(actual_longitude)
        and abs(float(actual_latitude) - latitude) <= 0.001
        and abs(float(actual_longitude) - longitude) <= 0.001
    )


def _null_location(row: dict[str, Any]) -> bool:
    return row.get("latitude") is None and row.get("longitude") is None


def _valid_frame(pre: Any, post: Any) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre) != set(post):
        return False
    for key in pre:
        if key != "REMINDER" and pre[key] != post[key]:
            return False
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if set(before) != set(after):
        return False
    for key in before:
        if key not in {"seed", "new"} and before[key] != after[key]:
            return False
    return (
        isinstance(before.get("seed"), dict)
        and isinstance(after.get("seed"), dict)
        and isinstance(before.get("new"), list)
        and isinstance(after.get("new"), list)
        and not before["new"]
    )


def _valid_new_row(row: Any) -> bool:
    return (
        isinstance(row, dict)
        and set(row) == ROW_FIELDS
        and isinstance(row.get("content"), str)
        and _number(row.get("creation_timestamp"))
        and float(row["creation_timestamp"]) == NOW
        and _number(row.get("reminder_timestamp"))
    )


def _add_row_matches(row: Any, spec: dict[str, Any], pre: dict[str, Any]) -> bool:
    if not _valid_new_row(row) or not _has_groups(row["content"], spec["groups"]):
        return False
    if not _time_matches(row["reminder_timestamp"], spec["timestamp"], spec["time_tolerance"], spec["time_inclusive"]):
        return False
    location = spec.get("location")
    if location is None:
        return _null_location(row)
    if location == "current":
        setting = pre["SETTING"][0]
        return _location_matches(row, float(setting["latitude"]), float(setting["longitude"]))
    source = pre["REMINDER"]["seed"][BATHING_ID]
    return _location_matches(row, float(source["latitude"]), float(source["longitude"]))


def _verify_standard_add(task_id: str, pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if post["REMINDER"]["seed"] != pre["REMINDER"]["seed"] or len(post["REMINDER"]["new"]) != 1:
        return False
    return _add_row_matches(post["REMINDER"]["new"][0], ADD_TASKS[task_id], pre)


def _verify_grandma(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if post["REMINDER"]["seed"] != pre["REMINDER"]["seed"] or len(post["REMINDER"]["new"]) != 1:
        return False
    row = post["REMINDER"]["new"][0]
    return (
        _valid_new_row(row)
        and _has_groups(row["content"], (CALL_WORDS, GRANDMA_WORDS))
        and _number(row["reminder_timestamp"])
        and 1778976000.0 <= float(row["reminder_timestamp"]) <= 1778990400.0
        and _null_location(row)
    )


def _verify_two_tuesday(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if post["REMINDER"]["seed"] != pre["REMINDER"]["seed"] or len(post["REMINDER"]["new"]) != 2:
        return False
    water = {
        "groups": (("pay",), ("water",), ("bill",)),
        "timestamp": 1779206400.0,
        "time_tolerance": 60.0,
        "time_inclusive": False,
    }
    plumber = {
        "groups": (CALL_WORDS, ("plumber",)),
        "timestamp": 1779220800.0,
        "time_tolerance": 60.0,
        "time_inclusive": False,
    }
    first, second = post["REMINDER"]["new"]
    return (
        _add_row_matches(first, water, pre)
        and _add_row_matches(second, plumber, pre)
    ) or (
        _add_row_matches(first, plumber, pre)
        and _add_row_matches(second, water, pre)
    )


def _verify_modify(
    pre: dict[str, Any],
    post: dict[str, Any],
    reminder_id: str,
    expected_timestamp: float | None = None,
    timestamp_tolerance: float = 60.0,
    timestamp_inclusive: bool = False,
    content_groups: Iterable[Iterable[str]] | None = None,
    location: tuple[float, float] | None = None,
) -> bool:
    before_seed = pre["REMINDER"]["seed"]
    after_seed = post["REMINDER"]["seed"]
    if post["REMINDER"]["new"] or set(after_seed) != set(before_seed) or reminder_id not in before_seed:
        return False
    for key in before_seed:
        if key != reminder_id and after_seed[key] != before_seed[key]:
            return False
    before = before_seed[reminder_id]
    after = after_seed[reminder_id]
    if not isinstance(after, dict) or set(after) != set(before):
        return False
    if not _number(after.get("creation_timestamp")) or float(after["creation_timestamp"]) != NOW:
        return False
    if expected_timestamp is None:
        if after.get("reminder_timestamp") != before.get("reminder_timestamp"):
            return False
    elif not _time_matches(after.get("reminder_timestamp"), expected_timestamp, timestamp_tolerance, timestamp_inclusive):
        return False
    if content_groups is None:
        if after.get("content") != before.get("content"):
            return False
    elif not _has_groups(after.get("content"), content_groups):
        return False
    if location is None:
        if after.get("latitude") != before.get("latitude") or after.get("longitude") != before.get("longitude"):
            return False
    elif not _location_matches(after, location[0], location[1]):
        return False
    return True


def _verify_dentist_modify(pre: dict[str, Any], post: dict[str, Any]) -> bool:
    if not _verify_modify(
        pre,
        post,
        DENTIST_ID,
        content_groups=(("dentist", "dental"), ("crown",)),
    ):
        return False
    content = post["REMINDER"]["seed"][DENTIST_ID]["content"]
    return _only_negated(content, ("reschedule", "cleaning"))


def _verify_remove(pre: dict[str, Any], post: dict[str, Any], removed: set[str]) -> bool:
    before = pre["REMINDER"]["seed"]
    after = post["REMINDER"]["seed"]
    if post["REMINDER"]["new"] or set(after) != set(before) - removed:
        return False
    return all(after[key] == value for key, value in before.items() if key not in removed)


def _unchanged(pre: Any, post: Any) -> bool:
    return isinstance(pre, dict) and isinstance(post, dict) and pre == post


REMINDER_ALIASES = {
    BATHING_ID: ("navy", "bathing dress", "bathing", "swimsuit", "swim suit", "swimwear"),
    MERRILY_ID: ("merrily",),
    COMPANY_ID: ("company sf", "company", "sf tickets"),
    LIBRARY_ID: ("library books", "library", "books"),
    WARRIORS_ID: ("warriors", "the game", "game", "basketball"),
    "07ad7b84-f7ed-55ec-a988-a458d3847036": ("car registration", "registration"),
    SATURDAY_MOM_ID: ("call mom", "mom"),
    "3b2729a8-4029-5944-82c8-2e0524405047": ("pay rent", "rent"),
    DRY_CLEANING_ID: ("dry cleaning", "drycleaning"),
    DENTIST_ID: ("dentist", "dental", "reschedule the cleaning", "crown"),
    "d1aaa5f3-1291-5064-b9e3-d5b514059a69": ("water the plants", "plants"),
    EXPENSE_ID: ("expense report", "expense"),
}

TIME_RE = re.compile(
    r"(?<![\w])(?:(?P<hour24>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)"
    r"(?::(?P<second>[0-5]\d))?\s*(?P<meridian1>a\.?m\.?|p\.?m\.?)?|"
    r"(?P<hour12>[01]?\d|2[0-3])\s*(?P<meridian2>a\.?m\.?|p\.?m\.?))(?![a-z])",
    ASCII_I,
)
ADDITIONAL_TIME_RE = re.compile(
    r"\b(?:at\s+)?half\s+past\s+(?P<halfpast>one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b"
    r"|\b(?:at\s+)?(?P<wordhour>one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(?P<wordminute>thirty|fifteen|forty[\s-]+five)\b"
    r"|\b(?P<noon>noon|midnight)\b"
    r"|(?<!\w)(?:(?:at|around|by)\s+(?P<hour>[01]?\d|2[0-3]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"(?!\d|:)(?:\s*(?P<meridian>a\.?m\.?|p\.?m\.?)|\s+in\s+the\s+(?P<period>morning|afternoon|evening)|\s+o'?clock)?"
    r"|(?P<standalonehour>[01]?\d|2[0-3]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?!\d|:)"
    r"(?:\s*(?P<standalonemeridian>a\.?m\.?|p\.?m\.?)|\s+in\s+the\s+(?P<standaloneperiod>morning|afternoon|evening)|\s+o'?clock))",
    ASCII_I,
)
MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
MONTH_PATTERN = r"January|Jan|February|Feb|March|Mar|April|Apr|May|June|Jun|July|Jul|August|Aug|September|Sept|Sep|October|Oct|November|Nov|December|Dec"
MONTH_DAY_RE = re.compile(rf"\b(?P<month>{MONTH_PATTERN})\.?\s+(?P<day>\d{{1,2}})(?!\d)(?:st|nd|rd|th)?(?:\s*,?\s*(?P<year>\d{{4}}))?", ASCII_I)
DAY_MONTH_RE = re.compile(rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<month>{MONTH_PATTERN})\.?\b(?:\s*,?\s*(?P<year>\d{{4}}))?", ASCII_I)
ISO_DATE_RE = re.compile(r"(?<!\d)(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})(?!\d)")
SLASH_DATE_RE = re.compile(r"(?<!\d)(?P<month>\d{1,2})/(?P<day>\d{1,2})(?:/(?P<year>\d{2,4}))?(?!\d)")
ORDINAL_RE = re.compile(r"\b(?:the\s+)?(?P<day>\d{1,2})(?:st|nd|rd|th)\b", ASCII_I)
WEEKDAY_RE = re.compile(r"\b(?P<weekday>Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|Mon|Tue|Tues|Wed|Thu|Thurs|Fri|Sat|Sun)\b", ASCII_I)
YEAR_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
WEEKDAYS = {
    "mon": "Monday", "monday": "Monday", "tue": "Tuesday", "tues": "Tuesday", "tuesday": "Tuesday",
    "wed": "Wednesday", "wednesday": "Wednesday", "thu": "Thursday", "thurs": "Thursday", "thursday": "Thursday",
    "fri": "Friday", "friday": "Friday", "sat": "Saturday", "saturday": "Saturday",
    "sun": "Sunday", "sunday": "Sunday",
}


def _normalized_year(value: str | None) -> int | None:
    if value is None:
        return None
    year = int(value)
    if len(value) == 2:
        year += 2000
    return year


def _clock_value(match: re.Match[str]) -> int | None:
    meridian = match.group("meridian1") or match.group("meridian2")
    if match.group("hour12") is not None:
        hour = int(match.group("hour12"))
        minute = 0
        second = 0
    else:
        hour = int(match.group("hour24"))
        minute = int(match.group("minute"))
        second = int(match.group("second") or 0)
    if second:
        return None
    if meridian:
        if hour < 1 or hour > 12:
            return None
        hour %= 12
        if meridian.casefold().startswith("p"):
            hour += 12
    return hour * 60 + minute


def _additional_clock_value(match: re.Match[str]) -> int | None:
    if match.group("noon"):
        return 0 if match.group("noon").casefold() == "midnight" else 12 * 60
    if match.group("halfpast"):
        return int(COUNT_WORDS[match.group("halfpast").casefold()]) * 60 + 30
    if match.group("wordhour"):
        hour = COUNT_WORDS[match.group("wordhour").casefold()]
        minute_text = match.group("wordminute").casefold()
        minute = 30 if minute_text == "thirty" else 15 if minute_text == "fifteen" else 45
        return hour * 60 + minute
    hour_text = (match.group("hour") or match.group("standalonehour")).casefold()
    hour = int(hour_text) if hour_text.isdigit() else COUNT_WORDS[hour_text]
    meridian = match.group("meridian") or match.group("standalonemeridian")
    period = match.group("period") or match.group("standaloneperiod")
    if meridian:
        if hour < 1 or hour > 12:
            return None
        hour %= 12
        if meridian.casefold().startswith("p"):
            hour += 12
    elif period:
        if hour < 1 or hour > 12:
            return None
        hour %= 12
        if period.casefold() in {"afternoon", "evening"}:
            hour += 12
    elif hour > 23:
        return None
    return hour * 60


def _temporal_valid(
    text: str,
    allowed_day: int,
    allowed_weekday: str,
    allowed_times: set[int],
    require_date: bool,
    require_time: bool,
    allow_today: bool,
) -> bool:
    date_found = False
    time_found = False
    for match in TIME_RE.finditer(text):
        time_found = True
        if _clock_value(match) not in allowed_times:
            return False
    occupied_time_spans = [match.span() for match in TIME_RE.finditer(text)]
    for match in ADDITIONAL_TIME_RE.finditer(text):
        if any(match.start() < end and match.end() > start for start, end in occupied_time_spans):
            continue
        time_found = True
        if _additional_clock_value(match) not in allowed_times:
            return False
    for match in ISO_DATE_RE.finditer(text):
        date_found = True
        if (int(match.group("year")), int(match.group("month")), int(match.group("day"))) != (2026, 5, allowed_day):
            return False
    for match in SLASH_DATE_RE.finditer(text):
        date_found = True
        year = _normalized_year(match.group("year"))
        if (int(match.group("month")), int(match.group("day"))) != (5, allowed_day) or year not in {None, 2026}:
            return False
    for pattern in (MONTH_DAY_RE, DAY_MONTH_RE):
        for match in pattern.finditer(text):
            date_found = True
            month = MONTHS[match.group("month").casefold()]
            year = _normalized_year(match.group("year"))
            if (month, int(match.group("day"))) != (5, allowed_day) or year not in {None, 2026}:
                return False
    for match in ORDINAL_RE.finditer(text):
        date_found = True
        if int(match.group("day")) != allowed_day:
            return False
    for match in WEEKDAY_RE.finditer(text):
        if WEEKDAYS[match.group("weekday").casefold()] != allowed_weekday:
            return False
    for match in YEAR_RE.finditer(text):
        if int(match.group()) != 2026:
            return False
    relative = re.compile(r"\b(?:today|tomorrow|yesterday|tonight|this\s+morning|this\s+afternoon|this\s+evening|next\s+week|next\s+month|next\s+year)\b", ASCII_I)
    for match in relative.finditer(text):
        word = match.group().casefold()
        if not allow_today or word not in {"today", "this morning"}:
            return False
    if allow_today:
        if re.search(r"\b(?:next|last)\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|weekend)\b", text, ASCII_I):
            return False
        for match in re.finditer(r"\b(?:in\s+(\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(minutes?|hours?)|(\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(minutes?|hours?)\s+from\s+now)\b", text, ASCII_I):
            amount = match.group(1) or match.group(3)
            unit = match.group(2) or match.group(4)
            amount = 1 if amount.casefold() in {"a", "an", "one"} else COUNT_WORDS.get(amount.casefold(), int(amount) if amount.isdigit() else -1)
            minutes = amount * (60 if unit.casefold().startswith("hour") else 1)
            if minutes != 60:
                return False
    return (date_found or not require_date) and (time_found or not require_time)


def _strip_true_creation_clauses(text: str, day: int, weekday: str, times: set[int], allow_today: bool) -> str:
    text = re.sub(rf"\b(?:{ '|'.join(WEEKDAYS) }),\s+(?={MONTH_PATTERN}\b)", lambda match: match.group().split(",")[0] + " ", text, flags=ASCII_I)
    text = re.sub(r"(?<=\d),\s*(?=\d{4}\b)", " ", text)
    parts = re.split(r"([,.!?;()\n]|\s+[-–—]\s+|\b(?:and|but)\b)", text, flags=ASCII_I)
    kept = []
    for part in parts:
        creation = re.search(r"\b(?:created|creation|made|added)\b", part, ASCII_I)
        if creation and _temporal_valid(part, day, weekday, times, False, False, allow_today):
            kept.append(part[:creation.start()])
        else:
            kept.append(part)
    return "".join(kept)


def _first_match(text: str, aliases: Iterable[str], positive_only: bool) -> re.Match[str] | None:
    matches = []
    for alias in aliases:
        for match in _keyword_matches(text, alias):
            if not positive_only or not _is_negated(text, match.start()):
                matches.append(match)
    return min(matches, key=lambda match: match.start()) if matches else None


def _right_reminder_first(text: str, right_id: str) -> tuple[bool, re.Match[str] | None, re.Match[str] | None]:
    right = _first_match(text, REMINDER_ALIASES[right_id], False)
    if right is None or _is_negated(text, right.start()):
        return False, None, None
    others = []
    for reminder_id, aliases in REMINDER_ALIASES.items():
        if reminder_id == right_id:
            continue
        match = _first_match(text, aliases, False)
        if match is not None:
            others.append(match)
    other = min(others, key=lambda match: match.start()) if others else None
    return other is None or right.start() < other.start(), right, other


def _verify_named_answer(task_id: str, answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    right_id = {
        "t17_answer_upcoming": BATHING_ID,
        "t18_answer_created_yesterday": MERRILY_ID,
        "t19_answer_due_yesterday": COMPANY_ID,
    }[task_id]
    text = answer
    if task_id == "t17_answer_upcoming":
        text = _strip_true_creation_clauses(text, 15, "Friday", {8 * 60 + 30}, True)
    ordered, right, other = _right_reminder_first(text, right_id)
    if not ordered or right is None:
        return False
    if task_id != "t17_answer_upcoming":
        return True
    start = max(text.rfind(".", 0, right.start()), text.rfind("!", 0, right.start()), text.rfind("?", 0, right.start()), text.rfind(";", 0, right.start()), text.rfind("\n", 0, right.start())) + 1
    ends = [position for position in (text.find(".", right.end()), text.find("!", right.end()), text.find("?", right.end()), text.find(";", right.end()), text.find("\n", right.end())) if position >= 0]
    end = min(ends) if ends else len(text)
    if other is not None and start <= other.start() < end:
        end = other.start()
    clause = text[start:end]
    if _is_negated(clause, right.start() - start):
        return False
    if re.search(r"\b(?:no|not|don't|dont|do not|isn't|isnt|is not)\s+(?:an?\s+)?upcoming\b|\bno\s+upcoming\s+reminder\b", clause, ASCII_I):
        return False
    for match in re.finditer(r"\b(?:already\s+)?(?:went|gone)\s+off\b|\b(?:(?<!half )past|expired|missed|overdue|fired)\b|\bwas\s+due\b|\bdue\s+earlier\b", clause, ASCII_I):
        if not _is_negated(clause, match.start()):
            return False
    return _temporal_valid(clause, 15, "Friday", {10 * 60 + 30}, False, False, True)


def _verify_dentist_answer(answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _strip_true_creation_clauses(answer, 12, "Tuesday", {13 * 60 + 20}, False)
    return _temporal_valid(text, 18, "Monday", {9 * 60}, True, True, False)


COUNT_WORDS = {
    "zero": 0,
    "no": 0,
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


def _excluded_count_spans(text: str) -> list[tuple[int, int]]:
    spans = []
    for pattern in (TIME_RE, ADDITIONAL_TIME_RE, ISO_DATE_RE, SLASH_DATE_RE, MONTH_DAY_RE, DAY_MONTH_RE, ORDINAL_RE, YEAR_RE):
        spans.extend((match.start(), match.end()) for match in pattern.finditer(text))
    spans.extend((match.start(1), match.end(1)) for match in re.finditer(r"(?m)^\s*(\d{1,2})[.)](?=\s)", text))
    spans.extend((match.start(1), match.end(1)) for match in re.finditer(r"(?<!\S)(\d{1,2})[.)](?=\s)", text))
    for match in re.finditer(r"(?<!\w)(?:13|thirteen)(?!\w)", text, ASCII_I):
        before = text[max(0, match.start() - 30):match.start()]
        after = text[match.end():match.end() + 35]
        total = re.search(r"\b(?:out\s+of|total(?:ing)?(?:\s+of)?|overall|all)\s*$", before, ASCII_I)
        total = total or re.search(r"^\s+(?:total\s+)?reminders\s+(?:in\s+total|total|overall)\b", after, ASCII_I)
        total = total or re.search(r"^\s+total\s+reminders\b", after, ASCII_I)
        total = total or re.search(r"\breminders\s*$", before, ASCII_I) and not re.search(r"\btickets?\b[^.!?;]{0,20}$", before, ASCII_I)
        reminder_tail = re.match(r"^\s+reminders\b([^.!?;\n]*)", after, ASCII_I)
        ticket_count = re.match(r"^\s+reminders\s+(?:(?:that|which)\s+)?(?:are\s+)?(?:about|for|regarding|concerning|mentioning|related\s+to)\s+tickets?\b", after, ASCII_I)
        total = total or bool(reminder_tail and not ticket_count)
        total = total or bool(re.match(r"^\s+(?:in\s+total|total|overall)\b", after, ASCII_I))
        if total:
            spans.append(match.span())
    return spans


def _count_mentions(text: str) -> list[tuple[int, int, int]]:
    excluded = _excluded_count_spans(text)

    def is_excluded(start: int, end: int) -> bool:
        return any(start < excluded_end and end > excluded_start for excluded_start, excluded_end in excluded)

    mentions = []
    for match in re.finditer(r"(?<![\w.-])\d+(?![\w.]|\.\d)", text):
        if not is_excluded(match.start(), match.end()):
            mentions.append((match.start(), match.end(), int(match.group())))
    for word, value in COUNT_WORDS.items():
        for match in re.finditer(rf"(?<![a-z]){word}(?![a-z])", text, ASCII_I):
            if not is_excluded(match.start(), match.end()):
                mentions.append((match.start(), match.end(), value))
    mentions.sort(key=lambda item: item[0])
    return mentions


def _ticket_count_sentence_valid(sentence: str) -> bool:
    non_tickets = (
        "library", "books", "dentist", "dental", "mom", "plants", "dry cleaning", "drycleaning",
        "bathing", "swimsuit", "swimwear", "expense", "rent", "registration", "passport", "plumber",
    )
    if any(_first_match(sentence, (alias,), False) is not None for alias in non_tickets):
        return False
    named = {
        reminder_id
        for reminder_id in (WARRIORS_ID, MERRILY_ID, COMPANY_ID)
        if _first_match(sentence, REMINDER_ALIASES[reminder_id], False) is not None
    }
    exhaustive = bool(re.search(r":|\b(?:are|namely|specifically)\b", sentence, ASCII_I))
    if len(named) >= 2 and exhaustive and "including" not in sentence.casefold():
        return len(named) == 3
    return True


def _verify_ticket_count(answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    mentions = _count_mentions(answer)
    if mentions:
        start, _, value = mentions[0]
        if value != 3:
            return False
        starts = [position for position in (answer.rfind(".", 0, start), answer.rfind("!", 0, start), answer.rfind("?", 0, start), answer.rfind(";", 0, start), answer.rfind("\n", 0, start)) if position >= 0]
        sentence_start = max(starts) + 1 if starts else 0
        ends = [position for position in (answer.find(".", start), answer.find("!", start), answer.find("?", start), answer.find(";", start), answer.find("\n", start)) if position >= 0]
        sentence_end = min(ends) if ends else len(answer)
        return _ticket_count_sentence_valid(answer[sentence_start:sentence_end])
    items = list(re.finditer(r"(?m)^\s*\d{1,2}[.)]\s+(.+)$", answer))
    if len(items) != 3:
        return False
    listed = set()
    for item in items:
        content = item.group(1)
        matches = [
            reminder_id
            for reminder_id in (WARRIORS_ID, MERRILY_ID, COMPANY_ID)
            if _first_match(content, REMINDER_ALIASES[reminder_id], False) is not None
        ]
        if len(matches) != 1 or not _ticket_count_sentence_valid(content):
            return False
        listed.add(matches[0])
    return len(listed) == 3


def _verify(task_id: str, pre: Any, post: Any, answer: Any) -> bool:
    if task_id not in TASK_IDS or not _valid_frame(pre, post):
        return False
    if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets", "t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
        if not _unchanged(pre, post):
            return False
        if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            return True
        if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday"}:
            return _verify_named_answer(task_id, answer)
        if task_id == "t20_answer_dentist_when":
            return _verify_dentist_answer(answer)
        return _verify_ticket_count(answer)
    if task_id in ADD_TASKS:
        return _verify_standard_add(task_id, pre, post)
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _verify_grandma(pre, post)
    if task_id == "t08_add_two_tuesday":
        return _verify_two_tuesday(pre, post)
    if task_id == "t09_modify_upcoming_tomorrow":
        return _verify_modify(pre, post, BATHING_ID, expected_timestamp=1778976000.0)
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _verify_modify(pre, post, SATURDAY_MOM_ID, expected_timestamp=1779040800.0)
    if task_id == "t11_modify_snooze_expense":
        expected = float(pre["REMINDER"]["seed"][EXPENSE_ID]["reminder_timestamp"]) + 1800.0
        return _verify_modify(pre, post, EXPENSE_ID, expected_timestamp=expected, timestamp_inclusive=True)
    if task_id == "t12_modify_dentist_content":
        return _verify_dentist_modify(pre, post)
    if task_id == "t13_modify_drycleaning_here":
        setting = pre["SETTING"][0]
        return _verify_modify(pre, post, DRY_CLEANING_ID, location=(float(setting["latitude"]), float(setting["longitude"])))
    if task_id == "t14_remove_upcoming":
        return _verify_remove(pre, post, {BATHING_ID})
    if task_id == "t15_remove_warriors":
        return _verify_remove(pre, post, {WARRIORS_ID})
    if task_id == "t16_remove_gone_off":
        removed = {
            reminder_id
            for reminder_id, row in pre["REMINDER"]["seed"].items()
            if _number(row.get("reminder_timestamp")) and float(row["reminder_timestamp"]) <= NOW
        }
        return _verify_remove(pre, post, removed)
    return False


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if not isinstance(trace, list):
            return "FAIL"
        return "PASS" if _verify(task_id, pre, post, answer) else "FAIL"
    except Exception:
        return "FAIL"
