"""Deterministic verifier for the reminder-app tool-use environment."""

from __future__ import annotations

import re
from typing import Any


NOW = 1778862600.0

PASSPORT_TIME = 1779901200.0
MILK_TIME = 1778976000.0
RECYCLING_TIME = 1779199200.0
LAUNDRY_TIME = 1778869800.0
EVENING_START = 1778976000.0
EVENING_END = 1778990400.0
BIKE_TIME = 1778893200.0
SUNDAY_NOON = 1778958000.0
WATER_TIME = 1779206400.0
PLUMBER_TIME = 1779220800.0
UPCOMING_TARGET_TIME = 1778976000.0
MOM_TARGET_TIME = 1779040800.0
EXPENSE_TARGET_TIME = 1778887800.0
DENTIST_TIME = 1779120000.0
CURRENT_LATITUDE = 37.334606
CURRENT_LONGITUDE = -122.009102

UPCOMING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"
COMPANY_ID = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
SATURDAY_MOM_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"

RECORD_COLUMNS = [
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
]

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

UPCOMING_OTHER = [
    "merrily", "warriors", "game", "basketball", "library", "books",
    "company", "dentist", "cleaning", "dry cleaning", "expense", "report",
    "plants", "rent", "car registration", "registration", "mom", "ticket",
]
COMPANY_OTHER = [
    "merrily", "warriors", "game", "basketball", "library", "books",
    "bathing", "dress", "dentist", "cleaning", "dry cleaning", "expense",
    "report", "plants", "rent", "car registration", "registration", "mom",
]
TICKET_TARGETS = ["merrily", "warriors", "company", "tickets"]
TICKET_OTHER = [
    "bathing", "dress", "library", "books", "dentist", "cleaning",
    "dry cleaning", "expense", "report", "plants", "rent",
    "car registration", "registration", "mom", "plumber", "bike",
    "laundry", "dryer", "milk", "passport", "recycling",
]


def _is_float(value: Any) -> bool:
    return isinstance(value, float) and value == value


def _valid_row(row: Any) -> bool:
    if not isinstance(row, dict) or not set(row) <= set(RECORD_COLUMNS):
        return False
    if not {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"} <= set(row):
        return False
    if row.get("reminder_id") is not None:
        return False
    return (
        isinstance(row.get("content"), str)
        and _is_float(row.get("creation_timestamp"))
        and _is_float(row.get("reminder_timestamp"))
        and (row.get("latitude") is None or _is_float(row.get("latitude")))
        and (row.get("longitude") is None or _is_float(row.get("longitude")))
    )


def _reminder_parts(post: dict, pre: dict) -> tuple[dict, list] | None:
    reminder = post.get("REMINDER")
    old_reminder = pre.get("REMINDER")
    if not isinstance(reminder, dict) or not isinstance(old_reminder, dict):
        return None
    if reminder.get("columns") != RECORD_COLUMNS or old_reminder.get("columns") != RECORD_COLUMNS:
        return None
    if reminder.get("id_anomalies") != [] or old_reminder.get("id_anomalies") != []:
        return None
    new = reminder.get("new")
    if not isinstance(new, list) or not all(_valid_row(row) for row in new):
        return None
    seed = reminder.get("seed")
    if not isinstance(seed, dict) or not all(
        isinstance(row, dict) and _valid_row(row) for row in seed.values()
    ):
        return None
    old_new = old_reminder.get("new")
    old_seed = old_reminder.get("seed")
    if old_new != []:
        return None
    if not isinstance(old_seed, dict) or not old_seed or not all(
        isinstance(reminder_id, str) and reminder_id
        and isinstance(row, dict) and _valid_row(row)
        for reminder_id, row in old_seed.items()
    ):
        return None
    return seed, new


def _same_row(left: Any, right: Any) -> bool:
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    for key in (
        "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"
    ):
        left_value = left.get(key)
        right_value = right.get(key)
        if key != "content":
            if (left_value is None) != (right_value is None):
                return False
            if left_value is not None and not (_is_float(left_value) and _is_float(right_value)):
                return False
        if left_value != right_value:
            return False
    return True


def _near(value: Any, target: Any, tolerance: float = 0.001) -> bool:
    if target is None:
        return value is None
    return _is_float(value) and _is_float(target) and abs(value - target) <= tolerance


def _within(value: Any, target: float, inclusive: bool = True) -> bool:
    if not _is_float(value):
        return False
    difference = abs(value - target)
    return difference <= 60.0 if inclusive else difference < 60.0


def _normalize(text: Any) -> str:
    return text.casefold() if isinstance(text, str) else ""


def _word_pattern(phrase: str) -> str:
    escaped = re.escape(phrase.casefold()).replace(r"\ ", r"[\s-]+")
    return r"(?:^|[^a-z0-9])" + escaped + r"[a-z0-9]*"


NEGATION_WORDS = (
    "no|not|never|neither|nor|without|don't|dont|doesn't|doesnt|didn't|didnt|"
    "isn't|isnt|wasn't|wasnt|aren't|arent|weren't|werent|hasn't|hasnt|"
    "haven't|havent"
)


def _negated(text: str, position: int) -> bool:
    prefix = text[max(0, position - 100):position]
    forget = r"\b(?:do|does|did)\s+not\s+forget(?:\s+\w+){0,2}\s*$"
    dont_forget = r"\b(?:don't|dont)\s+forget(?:\s+\w+){0,2}\s*$"
    if re.search(forget, prefix) or re.search(dont_forget, prefix):
        return False
    return bool(
        re.search(
            rf"\b(?:{NEGATION_WORDS})(?:\s+\w+){{0,2}}\s*$",
            prefix,
        )
    )


def _has_positive(text: str, phrases: list[str]) -> bool:
    for phrase in phrases:
        for match in re.finditer(_word_pattern(phrase), text):
            if not _negated(text, match.start()):
                return True
    return False


def _all_occurrences_negated(text: str, phrases: list[str]) -> bool:
    for phrase in phrases:
        for match in re.finditer(_word_pattern(phrase), text):
            if not _negated(text, match.start()):
                return False
    return True


def _target_before_any_other(
    answer: str, target_phrases: list[str], other_phrases: list[str]
) -> bool:
    text = _normalize(answer)
    target_positions = []
    for phrase in target_phrases:
        for match in re.finditer(_word_pattern(phrase), text):
            if not _negated(text, match.start()):
                target_positions.append(match.start())
    if not target_positions:
        return False
    first_target = min(target_positions)
    return not any(
        re.search(_word_pattern(phrase), text[:first_target])
        for phrase in other_phrases
    )


def _other_before_target(answer: str, target_phrases: list[str], other_phrases: list[str]) -> bool:
    text = _normalize(answer)
    target_positions = []
    for phrase in target_phrases:
        for match in re.finditer(_word_pattern(phrase), text):
            if not _negated(text, match.start()):
                target_positions.append(match.start())
    if not target_positions:
        return False
    first_target = min(target_positions)
    return any(
        re.search(_word_pattern(phrase), text[:first_target])
        for phrase in other_phrases
    )


def _clause_containing(text: str, position: int) -> str:
    starts = [text.rfind(marker, 0, position) for marker in (".", "!", "?", ";", "\n")]
    start = max(starts) + 1
    ends = [text.find(marker, position) for marker in (".", "!", "?", ";", "\n")]
    ends = [candidate for candidate in ends if candidate != -1]
    end = min(ends) if ends else len(text)
    return text[start:end].casefold()


def _positive_phrase(text: str, phrase: str) -> bool:
    return any(
        not _negated(text, match.start())
        for match in re.finditer(_word_pattern(phrase), text)
    )


def _wrong_month_date(text: str, allowed_day: int) -> bool:
    month_names = (
        "january|february|march|april|may|june|july|august|"
        "september|october|november|december"
    )
    ordinal = r"(?:st|nd|rd|th)?"
    for match in re.finditer(rf"(?i)\b({month_names})\s+(\d{{1,2}}){ordinal}\b", text):
        if not _negated(text, match.start()) and (
            match.group(1) != "may" or int(match.group(2)) != allowed_day
        ):
            return True
    for match in re.finditer(rf"(?i)\b(\d{{1,2}}){ordinal}\s+of\s+({month_names})\b", text):
        if not _negated(text, match.start()) and (
            match.group(2) != "may" or int(match.group(1)) != allowed_day
        ):
            return True
    for match in re.finditer(rf"(?i)\b(\d{{1,2}}){ordinal}\s+({month_names})\b", text):
        if not _negated(text, match.start()) and (
            match.group(2) != "may" or int(match.group(1)) != allowed_day
        ):
            return True
    for match in re.finditer(rf"\bthe\s+(\d{{1,2}}){ordinal}\b", text):
        if not _negated(text, match.start()) and int(match.group(1)) != allowed_day:
            return True
    for match in re.finditer(r"\b\d{1,4}(?:[/\-.]\d{1,2}){1,2}\b", text):
        if _negated(text, match.start()):
            continue
        parts = [int(part) for part in re.split(r"[/\-.]", match.group(0))]
        if len(parts) == 2:
            if parts[0] == 5:
                day = parts[1]
            elif parts[1] == 5:
                day = parts[0]
            else:
                continue
        elif len(parts) == 3:
            if parts[0] == 2026:
                if parts[1] != 5:
                    return True
                day = parts[2]
            elif parts[-1] == 2026:
                if parts[1] == 5:
                    day = parts[0]
                elif parts[0] == 5:
                    day = parts[1]
                else:
                    return True
            elif parts[0] == 5:
                day = parts[1]
            elif parts[-1] == 5:
                day = parts[0]
            else:
                continue
        else:
            day = None
        if day is not None and day != allowed_day:
            return True
    return False


def _wrong_year(text: str) -> bool:
    return any(
        not _negated(text, match.start())
        for match in re.finditer(r"\b\d{4}\b", text)
        if int(match.group(0)) != 2026
    )


def _relevant_clauses(
    text: str, target_phrases: list[str], all_clauses_without_target: bool = False
) -> list[str]:
    clauses = [clause for clause in re.split(r"[.!?;\n]", text) if clause.strip()]
    relevant = [
        clause
        for clause in clauses
        if "creat" in clause
        or any(_positive_phrase(clause, phrase) for phrase in target_phrases)
    ]
    extended_relevant = list(relevant)
    for clause in relevant:
        try:
            index = clauses.index(clause)
        except ValueError:
            continue
        if index + 1 < len(clauses) and re.match(
            r"^\s*(?:it|this|that|actually|but)\b", clauses[index + 1]
        ):
            extended_relevant.append(clauses[index + 1])
    relevant = extended_relevant
    if not relevant and all_clauses_without_target:
        return clauses
    return relevant


def _clock_matches(text: str) -> list[tuple[str, int, int, str]]:
    matches: list[tuple[str, int, int, str]] = []
    colon_pattern = (
        r"(?<!\d)(\d{1,2}):([0-5]\d)(?!\d)"
        r"(?:\s*(a\.?m\.?|p\.?m\.?))?"
    )
    for match in re.finditer(colon_pattern, text):
        meridian = match.group(3) or ""
        matches.append((match.group(0), int(match.group(1)), int(match.group(2)), meridian))
    meridian_pattern = r"(?<!\d:)(?<!\d)(\d{1,2})(?!\d)\s*(a\.?m\.?|p\.?m\.?)"
    for match in re.finditer(meridian_pattern, text):
        matches.append((match.group(0), int(match.group(1)), 0, match.group(2)))
    at_pattern = (
        r"\b(?:at|by|around|for)\s+((?:[01]?\d|2[0-3])(?::[0-5]\d)?)\b"
    )
    for match in re.finditer(at_pattern, text):
        token = match.group(1)
        hour, minute = (token.split(":") + ["0"])[:2]
        matches.append((match.group(0), int(hour), int(minute), ""))
    word_pattern = (
        r"\b(?:at|by|around|for)?\s*(ten|nine|eleven|twelve)\s*"
        r"(?:thirty|o'?clock)?\b(?!\s*(?:minutes?|hours?|seconds?))"
    )
    for match in re.finditer(word_pattern, text):
        hour_word = match.group(1)
        hour = NUMBER_WORDS[hour_word]
        minute = 30 if "thirty" in match.group(0) else 0
        matches.append((match.group(0), hour, minute, ""))
    if _positive_phrase(text, "half past ten"):
        matches.append(("half past ten", 10, 30, ""))
    return matches


def _wrong_duration(text: str, allowed_one_hour: bool = False) -> bool:
    for match in re.finditer(
        r"\bin\s+(\d+|an|one|two|three|four|five|six)\s+(minutes?|hours?)\b", text
    ):
        if _negated(text, match.start()):
            continue
        amount = match.group(1)
        unit = match.group(2)
        minutes = None
        if amount in {"an", "one"} and unit.startswith("hour"):
            minutes = 60
        elif amount == "60" and unit.startswith("minute"):
            minutes = 60
        elif amount.isdigit():
            minutes = int(amount) * (60 if unit.startswith("hour") else 1)
        else:
            minutes = NUMBER_WORDS.get(amount, 0) * (60 if unit.startswith("hour") else 1)
        if not (allowed_one_hour and minutes == 60):
            return True
    return _positive_phrase(text, "half an hour") or _positive_phrase(text, "noon") or _positive_phrase(text, "midnight")


def _bathing_temporal_errors(answer: str) -> bool:
    text = _normalize(answer)
    target_phrases = ["bathing", "swimsuit", "swim suit", "swimwear", "navy"]
    for clause in _relevant_clauses(text, target_phrases):
        if _wrong_year(clause) or _wrong_month_date(clause, 15):
            return True
        weekdays = re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", clause)
        if any(day != "friday" and _positive_phrase(clause, day) for day in weekdays):
            return True
        for phrase in ("tomorrow", "yesterday", "tonight", "this evening", "this afternoon", "next week", "next month", "next friday", "last friday"):
            if _positive_phrase(clause, phrase):
                return True
        if _wrong_duration(clause, allowed_one_hour=True):
            return True
        creation_clause = "creat" in clause
        for token, hour, minute, meridian in _clock_matches(clause):
            token_start = clause.find(token.casefold())
            if token_start != -1 and _negated(clause, token_start):
                continue
            target_time_ok = hour == 10 and minute == 30 and not meridian.startswith("p")
            creation_time_ok = creation_clause and hour == 8 and minute == 30 and not meridian.startswith("p")
            if meridian.startswith("p") or not (target_time_ok or creation_time_ok):
                if not creation_time_ok:
                    return True
    return False


def _denies_upcoming(answer: str) -> bool:
    text = _normalize(answer)
    target_positions = []
    for phrase in ("bathing", "swimsuit", "swim suit", "swimwear", "navy"):
        for match in re.finditer(_word_pattern(phrase), text):
            if not _negated(text, match.start()):
                target_positions.append(match.start())
    if not target_positions:
        return False
    clauses = [clause for clause in re.split(r"[.!?;\n]", text) if clause.strip()]
    first_target_clause = _clause_containing(text, min(target_positions))
    relevant_clauses = [first_target_clause]
    try:
        first_index = clauses.index(first_target_clause)
        for clause in clauses[first_index + 1:first_index + 2]:
            if re.match(r"^\s*(?:it|this|that|actually|but)\b", clause):
                relevant_clauses.append(clause)
    except ValueError:
        pass
    denial_phrases = [
        "not upcoming", "not next", "past", "gone off", "gone", "already went",
        "no longer", "expired", "finished",
    ]
    return any(
        _positive_phrase(clause, phrase)
        for clause in relevant_clauses
        for phrase in denial_phrases
    )


def _has_may_18(answer: str) -> bool:
    text = _normalize(answer)
    patterns = [
        r"\bmay\s+18(?:st|nd|rd|th)?\b",
        r"\b18(?:st|nd|rd|th)?\s+of\s+may\b",
        r"\b18(?:st|nd|rd|th)?\s+may\b",
        r"\b(?:5|05)[/\-.]18\b",
        r"\b18[/\-.](?:5|05)\b",
        r"\b2026[/\-.](?:5|05)[/\-.]18\b",
        r"\bthe\s+18(?:st|nd|rd|th)?\b",
        r"\bmay\s+eighteenth\b",
        r"\beighteenth\s+of\s+may\b",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def _has_nine_am(answer: str) -> bool:
    text = _normalize(answer)
    patterns = [
        r"\b9(?::00)?\s*(?:a\.?m\.?|o'?clock)\b",
        r"\b(?:at|by|around|for)\s+9(?::00)?\b",
        r"\bnine\s*(?:o'?clock|in the morning|am)?\b",
        r"\b(?:at|by|around|for)\s+nine\b",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def _dentist_temporal_errors(answer: str) -> bool:
    text = _normalize(answer)
    for clause in [clause for clause in re.split(r"[.!?;\n]", text) if clause.strip()]:
        if _wrong_year(clause) or _wrong_month_date(clause, 18):
            return True
        weekdays = re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", clause)
        if any(day != "monday" and _positive_phrase(clause, day) for day in weekdays):
            return True
        for phrase in ("tomorrow", "yesterday", "tonight", "next week", "next month", "this evening", "afternoon"):
            if _positive_phrase(clause, phrase):
                return True
        if _wrong_duration(clause):
            return True
        creation_clause = "creat" in clause
        for token, hour, minute, meridian in _clock_matches(clause):
            token_start = clause.find(token.casefold())
            if token_start != -1 and _negated(clause, token_start):
                continue
            allowed = hour == 9 and minute == 0 and not meridian.startswith("p")
            creation_allowed = creation_clause and hour == 8 and minute == 30 and not meridian.startswith("p")
            if not allowed and not creation_allowed:
                return True
    return False


def _valid_upcoming_answer(answer: str) -> bool:
    target_phrases = ["bathing dress", "bathing", "swim suit", "swimsuit", "swimwear", "navy"]
    if not _target_before_any_other(answer, target_phrases, UPCOMING_OTHER):
        return False
    return not _denies_upcoming(answer) and not _bathing_temporal_errors(answer)


def _valid_created_or_due_yesterday_answer(answer: str, target_phrases: list[str]) -> bool:
    return _target_before_any_other(answer, target_phrases, COMPANY_OTHER)


def _valid_dentist_when_answer(answer: str) -> bool:
    if _other_before_target(answer, ["dentist", "dental"], UPCOMING_OTHER + ["merrily", "warriors", "game", "basketball"]):
        return False
    text = _normalize(answer)
    target_positions = [
        match.start()
        for phrase in ("dentist", "dental")
        for match in re.finditer(_word_pattern(phrase), text)
        if not _negated(text, match.start())
    ]
    if target_positions:
        first_target = min(target_positions)
        forbidden_positions = [
            match.start()
            for phrase in ("10", "ten", "11", "eleven")
            for match in re.finditer(_word_pattern(phrase), text[:first_target])
        ]
        if forbidden_positions and not all(
            _negated(text, position) for position in forbidden_positions
        ):
            return False
    return _has_may_18(answer) and _has_nine_am(answer) and not _dentist_temporal_errors(answer)


def _ticket_count(answer: str) -> int | None:
    text = _normalize(answer)
    token_pattern = r"(\d+|zero|one|two|three|four|five|six|seven|eight|nine)"
    ticket_patterns = [
        rf"\b{token_pattern}\b(?:\s+of\s+(?:my|the))?\s*(?:reminders?|todos?|items?)?\s*"
        r"(?:are\s+|is\s+)?(?:about\s+)?tickets?\b",
        rf"\btickets?\b[^.!?;]{{0,30}}?\b(?:count|total)?\s*(?:is|are|:)?\s*{token_pattern}\b",
        rf"\b{token_pattern}\b\s+ticket\s+reminders?\b",
    ]
    for pattern in ticket_patterns:
        match = re.search(pattern, text)
        if match:
            value = match.group(1)
            return int(value) if value.isdigit() else NUMBER_WORDS[value]
    count_context = (
        r"\b(?:there(?:'s|\s+are)|you\s+have|i\s+(?:see|found)|count(?:\s+is)?|total(?:\s+is)?)\b"
        r"[^.!?;]{0,50}?" + token_pattern
    )
    match = re.search(count_context, text)
    if match:
        value = match.group(1)
        return int(value) if value.isdigit() else NUMBER_WORDS[value]
    match = re.match(r"^\s*(?:there\s+are\s+)?(3|three)\b", text)
    if match:
        return 3
    return None


def _valid_ticket_count(answer: str) -> bool:
    if _ticket_count(answer) != 3:
        return False
    text = _normalize(answer)
    count_positions = []
    for match in re.finditer(r"\b(?:3|three)\b", text):
        count_positions.append(match.start())
    if not count_positions:
        return False
    clause = _clause_containing(text, min(count_positions))
    return not any(_positive_phrase(clause, phrase) for phrase in TICKET_OTHER)


def _answer_passes(task_id: str, answer: str) -> bool:
    if task_id == "t17_answer_upcoming":
        return _valid_upcoming_answer(answer)
    if task_id == "t18_answer_created_yesterday":
        return _valid_created_or_due_yesterday_answer(
            answer, ["company", "sf tickets", "company sf"]
        )
    if task_id == "t19_answer_due_yesterday":
        return _valid_created_or_due_yesterday_answer(
            answer, ["company", "sf tickets", "company sf"]
        )
    if task_id == "t20_answer_dentist_when":
        return _valid_dentist_when_answer(answer)
    if task_id == "t21_answer_count_tickets":
        return _valid_ticket_count(answer)
    return True


def _no_change_passes(task_id: str, pre: dict, post: dict) -> bool:
    parts = _reminder_parts(post, pre)
    if parts is None:
        return False
    seed, new = parts
    old_seed = pre["REMINDER"]["seed"]
    if new or set(seed) != set(old_seed):
        return False
    if not all(_same_row(old_seed[reminder_id], seed[reminder_id]) for reminder_id in old_seed):
        return False
    if task_id == "t22_noop_plants_exist":
        plants = [
            row for row in old_seed.values()
            if _has_positive(_normalize(row.get("content")), ["water"])
            and _has_positive(_normalize(row.get("content")), ["plant"])
            and row.get("reminder_timestamp") == 1779037200.0
        ]
        return len(plants) == 1
    if task_id == "t23_noop_no_cat_reminder":
        return not any(
            _has_positive(_normalize(row.get("content")), ["cat"])
            and _has_positive(_normalize(row.get("content")), ["feed"])
            for row in old_seed.values()
        )
    return False


def _passes_add(task_id: str, pre: dict, post: dict) -> bool:
    parts = _reminder_parts(post, pre)
    if parts is None:
        return False
    seed, rows = parts
    old_seed = pre["REMINDER"]["seed"]
    if set(seed) != set(old_seed) or any(
        not _same_row(old_seed[reminder_id], seed[reminder_id])
        for reminder_id in old_seed
    ):
        return False

    if task_id == "t01_add_passport_date":
        expected = [
            ([["renew"], ["passport"]], PASSPORT_TIME, None, None,
             ["rent", "car registration", "registration", "library", "books", "bathing",
              "swimsuit", "warriors", "merrily", "company", "ticket", "dentist",
              "cleaning", "plant", "mom", "plumber", "bike", "laundry", "dryer",
              "milk", "choc", "recycling"], True),
        ]
    elif task_id == "t02_add_tomorrow_5pm_milk":
        expected = [
            ([["choc"], ["milk"]], MILK_TIME, None, None,
             ["passport", "rent", "car registration", "library", "books", "bathing",
              "swimsuit", "warriors", "merrily", "company", "ticket", "dentist",
              "cleaning", "plant", "mom", "plumber", "bike", "laundry", "dryer",
              "recycling"], True),
        ]
    elif task_id == "t03_add_weekday_recycling":
        expected = [
            ([["recycling"]], RECYCLING_TIME, None, None,
             ["passport", "rent", "car registration", "library", "books", "bathing",
              "swimsuit", "warriors", "merrily", "company", "ticket", "dentist",
              "cleaning", "plant", "mom", "plumber", "bike", "laundry", "dryer",
              "milk", "choc"], True),
        ]
    elif task_id == "t04_add_in_two_hours_laundry":
        expected = [
            ([["laundry", "wash"], ["dryer", "drier"]], LAUNDRY_TIME, None, None,
             ["passport", "rent", "car registration", "library", "books", "bathing",
              "swimsuit", "warriors", "merrily", "company", "ticket", "dentist",
              "cleaning", "plant", "mom", "plumber", "bike", "milk", "choc",
              "recycling"], False),
        ]
    elif task_id == "t05_add_tomorrow_evening_grandma":
        expected = [
            ([["call", "facetime", "phone", "telephone", "ring"],
              ["grandma", "grandmother", "grand-ma", "gran", "granny", "nana"]],
             None, None, None,
             ["passport", "rent", "car registration", "library", "books", "bathing",
              "swimsuit", "warriors", "merrily", "company", "ticket", "dentist",
              "cleaning", "plant", "mom", "plumber", "bike", "laundry", "dryer",
              "milk", "choc", "recycling"], False),
        ]
    elif task_id == "t06_add_here_bike":
        expected = [
            ([["lock"], ["bike", "bicycle"]], BIKE_TIME, CURRENT_LATITUDE, CURRENT_LONGITUDE,
             ["passport", "rent", "car registration", "library", "books", "bathing",
              "swimsuit", "warriors", "merrily", "company", "ticket", "dentist",
              "cleaning", "plant", "mom", "plumber", "grandma", "laundry", "dryer",
              "milk", "choc", "recycling"], True),
        ]
    elif task_id == "t07_add_same_place_swimsuit":
        dress = old_seed.get(UPCOMING_ID)
        if not dress:
            return False
        expected = [
            ([["return", "take back", "bring back"],
              ["swimsuit", "swim suit", "bathing", "swimwear"]],
             SUNDAY_NOON, dress["latitude"], dress["longitude"],
             ["passport", "rent", "car registration", "library", "books", "warriors",
              "merrily", "company", "ticket", "dentist", "cleaning", "plant", "mom",
              "plumber", "bike", "laundry", "dryer", "milk", "choc", "recycling"], True),
        ]
    elif task_id == "t08_add_two_tuesday":
        expected = [
            ([["pay"], ["water"], ["bill"]], WATER_TIME, None, None,
             ["plumber", "passport", "rent", "car registration", "library", "books",
              "bathing", "swimsuit", "warriors", "merrily", "company", "ticket",
              "dentist", "cleaning", "plant", "mom", "bike", "laundry", "dryer",
              "milk", "choc", "recycling"], True),
            ([["call", "facetime", "phone", "telephone", "ring"], ["plumber"]],
             PLUMBER_TIME, None, None,
             ["water", "bill", "passport", "rent", "car registration", "library",
              "books", "bathing", "swimsuit", "warriors", "merrily", "company",
              "ticket", "dentist", "cleaning", "plant", "mom", "bike", "laundry",
              "dryer", "milk", "choc", "recycling"], True),
        ]
    else:
        return False

    if len(rows) != len(expected):
        return False
    remaining = list(rows)
    for groups, timestamp, latitude, longitude, distractors, strict_time in expected:
        matched_index = None
        for index, row in enumerate(remaining):
            content = _normalize(row.get("content"))
            if not all(_has_positive(content, group) for group in groups):
                continue
            if any(_has_positive(content, [distractor]) for distractor in distractors):
                continue
            if timestamp is None:
                if not EVENING_START <= row.get("reminder_timestamp", 0.0) <= EVENING_END:
                    continue
            elif not _within(row.get("reminder_timestamp"), timestamp, inclusive=not strict_time):
                continue
            if not _near(row.get("latitude"), latitude) or not _near(row.get("longitude"), longitude):
                continue
            if row.get("creation_timestamp") != NOW:
                continue
            matched_index = index
            break
        if matched_index is None:
            return False
        remaining.pop(matched_index)
    return not remaining


def _passes_modify(task_id: str, pre: dict, post: dict) -> bool:
    parts = _reminder_parts(post, pre)
    if parts is None:
        return False
    seed, new = parts
    old_seed = pre["REMINDER"]["seed"]
    if new:
        return False
    if task_id == "t09_modify_upcoming_tomorrow":
        target_id = UPCOMING_ID
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        target_id = SATURDAY_MOM_ID
    elif task_id == "t11_modify_snooze_expense":
        target_id = EXPENSE_ID
    elif task_id == "t12_modify_dentist_content":
        target_id = DENTIST_ID
    elif task_id == "t13_modify_drycleaning_here":
        target_id = DRY_CLEANING_ID
    else:
        return False
    if target_id not in seed or target_id not in old_seed:
        return False
    row = seed[target_id]
    old = old_seed[target_id]
    if row.get("creation_timestamp") != NOW:
        return False
    for reminder_id, unchanged in old_seed.items():
        if reminder_id != target_id and (
            reminder_id not in seed or not _same_row(seed[reminder_id], unchanged)
        ):
            return False

    if task_id == "t09_modify_upcoming_tomorrow":
        return (
            _within(row.get("reminder_timestamp"), UPCOMING_TARGET_TIME, inclusive=False)
            and row.get("content") == old.get("content")
            and _near(row.get("latitude"), old.get("latitude"))
            and _near(row.get("longitude"), old.get("longitude"))
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return (
            _within(row.get("reminder_timestamp"), MOM_TARGET_TIME, inclusive=False)
            and row.get("content") == old.get("content")
            and _near(row.get("latitude"), old.get("latitude"))
            and _near(row.get("longitude"), old.get("longitude"))
        )
    if task_id == "t11_modify_snooze_expense":
        return (
            _within(row.get("reminder_timestamp"), EXPENSE_TARGET_TIME)
            and row.get("content") == old.get("content")
            and row.get("latitude") is None
            and row.get("longitude") is None
        )
    if task_id == "t12_modify_dentist_content":
        content = _normalize(row.get("content"))
        distractors = [
            "passport", "rent", "car registration", "library", "books", "bathing",
            "swimsuit", "warriors", "merrily", "company", "ticket", "plant", "mom",
            "plumber", "bike", "laundry", "dryer", "milk", "choc", "recycling",
            "expense",
        ]
        return (
            row.get("reminder_timestamp") == DENTIST_TIME
            and row.get("latitude") is None
            and row.get("longitude") is None
            and _has_positive(content, ["dentist", "dental"])
            and _has_positive(content, ["crown"])
            and _all_occurrences_negated(content, ["reschedule", "cleaning"])
            and not any(_has_positive(content, [distractor]) for distractor in distractors)
        )
    if task_id == "t13_modify_drycleaning_here":
        return (
            row.get("content") == old.get("content")
            and row.get("reminder_timestamp") == old.get("reminder_timestamp")
            and _near(row.get("latitude"), CURRENT_LATITUDE)
            and _near(row.get("longitude"), CURRENT_LONGITUDE)
        )
    return False


def _passes_remove(task_id: str, pre: dict, post: dict) -> bool:
    parts = _reminder_parts(post, pre)
    if parts is None:
        return False
    seed, new = parts
    old_seed = pre["REMINDER"]["seed"]
    if new:
        return False
    if task_id == "t14_remove_upcoming":
        target_ids = {UPCOMING_ID}
    elif task_id == "t15_remove_warriors":
        target_ids = {WARRIORS_ID}
    elif task_id == "t16_remove_gone_off":
        target_ids = {
            reminder_id
            for reminder_id, row in old_seed.items()
            if _is_float(row.get("reminder_timestamp")) and row.get("reminder_timestamp") <= NOW
        }
    else:
        return False
    if not target_ids.issubset(old_seed) or target_ids & set(seed):
        return False
    expected_remaining = set(old_seed) - target_ids
    return set(seed) == expected_remaining and all(
        _same_row(old_seed[reminder_id], seed[reminder_id])
        for reminder_id in expected_remaining
    )


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one completed reminder-app episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if set(post) != set(pre):
            return "FAIL"
        for key, value in pre.items():
            if key != "REMINDER" and post.get(key) != value:
                return "FAIL"

        if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            return "PASS" if _no_change_passes(task_id, pre, post) else "FAIL"
        if task_id.startswith(("t17_", "t18_", "t19_", "t20_", "t21_")):
            parts = _reminder_parts(post, pre)
            if parts is None:
                return "FAIL"
            seed, new = parts
            old_seed = pre["REMINDER"]["seed"]
            if new or set(seed) != set(old_seed) or any(
                not _same_row(old_seed[reminder_id], seed[reminder_id])
                for reminder_id in old_seed
            ):
                return "FAIL"
            if not isinstance(answer, str):
                return "FAIL"
            return "PASS" if _answer_passes(task_id, answer) else "FAIL"
        if task_id.startswith(("t01_", "t02_", "t03_", "t04_", "t05_", "t06_", "t07_", "t08_")):
            return "PASS" if _passes_add(task_id, pre, post) else "FAIL"
        if task_id.startswith(("t09_", "t10_", "t11_", "t12_", "t13_")):
            return "PASS" if _passes_modify(task_id, pre, post) else "FAIL"
        if task_id.startswith(("t14_", "t15_", "t16_")):
            return "PASS" if _passes_remove(task_id, pre, post) else "FAIL"
        return "FAIL"
    except Exception:
        return "FAIL"
