"""Deterministic verifier for the reminder-app evaluation tasks."""

from __future__ import annotations

import math
import re
from typing import Any


NOW = 1778862600.0
ASCII_I = re.IGNORECASE | re.ASCII
ROW_KEYS = {
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}

BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
SATURDAY_MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"


def _w(pattern: str) -> str:
    return rf"(?<![a-z])(?:{pattern})"


def _search(pattern: str, text: str) -> re.Match[str] | None:
    return re.search(pattern, text, ASCII_I)


def _clauses(text: str) -> list[str]:
    return re.split(
        r"(?:[.!?;\n]+|,\s*|\s+[-\u2013\u2014]\s+|\s+(?:but|however|yet)\s+)",
        text,
        flags=ASCII_I,
    )


def _negated(clause: str) -> bool:
    clause = re.sub(
        r"\b(?:do not|don't|does not|doesn't)\s+forget\b",
        "remember",
        clause,
        flags=ASCII_I,
    )
    return bool(
        _search(
            r"\b(?:not|never|no|without|avoid(?:ing)?|skip(?:ping)?|"
            r"don't|do\s+not|doesn't|does\s+not|didn't|did\s+not|"
            r"isn't|is\s+not|wasn't|was\s+not|aren't|are\s+not|"
            r"cannot|can't|won't|will\s+not)\b|\b(?:instead\s+of|rather\s+than)\b",
            clause,
        )
    )


def _positive(text: str, pattern: str) -> bool:
    return any(
        not _negated(clause[:match.start()])
        for clause in _clauses(text)
        for match in re.finditer(pattern, clause, ASCII_I)
    )


def _keywords(text: Any, required: tuple[str, ...]) -> bool:
    return isinstance(text, str) and bool(text.strip()) and all(_positive(text, p) for p in required)


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _time_ok(value: Any, rule: tuple[str, float, float | None]) -> bool:
    if not _number(value):
        return False
    kind, target, other = rule
    if kind == "exact":
        return abs(float(value) - target) < 60.0
    if kind == "inclusive":
        return abs(float(value) - target) <= 60.0
    return target <= float(value) <= other


def _location_ok(row: dict[str, Any], expected: tuple[float, float] | None) -> bool:
    latitude, longitude = row.get("latitude"), row.get("longitude")
    if expected is None:
        return latitude is None and longitude is None
    return (
        _number(latitude)
        and _number(longitude)
        and abs(float(latitude) - expected[0]) <= 0.001
        and abs(float(longitude) - expected[1]) <= 0.001
    )


def _current_location(pre: dict[str, Any]) -> tuple[float, float] | None:
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or len(settings) != 1 or not isinstance(settings[0], dict):
        return None
    latitude, longitude = settings[0].get("latitude"), settings[0].get("longitude")
    if not _number(latitude) or not _number(longitude):
        return None
    return float(latitude), float(longitude)


def _seed_location(pre: dict[str, Any], reminder_id: str) -> tuple[float, float] | None:
    try:
        row = pre["REMINDER"]["seed"][reminder_id]
        latitude, longitude = row["latitude"], row["longitude"]
        if not _number(latitude) or not _number(longitude):
            return None
        return float(latitude), float(longitude)
    except (KeyError, TypeError):
        return None


def _new(content: tuple[str, ...], timestamp: tuple[str, float, float | None],
         location: tuple[float, float] | None = None) -> dict[str, Any]:
    return {"content": content, "timestamp": timestamp, "location": location}


def _dentist_content(text: Any) -> bool:
    required = (
        _w(r"call|facetime|phone|telephone|ring"),
        _w(r"dentist|dental"),
        _w(r"crown"),
    )
    return (
        _keywords(text, required)
        and not _positive(text, _w(r"reschedule"))
        and not _positive(text, _w(r"cleaning"))
    )


def _task_rules(task_id: str, pre: dict[str, Any]) -> dict[str, Any] | None:
    exact = lambda timestamp: ("exact", float(timestamp), None)
    inclusive = lambda timestamp: ("inclusive", float(timestamp), None)
    current = _current_location(pre)
    bathing_location = _seed_location(pre, BATHING)

    additions: dict[str, list[dict[str, Any]]] = {
        "t01_add_passport_date": [
            _new((_w("renew"), _w("passport")), exact(1779901200.0))
        ],
        "t02_add_tomorrow_5pm_milk": [
            _new((_w("chocolate|choc"), _w("milk")), exact(1778944800.0))
        ],
        "t03_add_weekday_recycling": [
            _new((_w("recycling"),), exact(1779199200.0))
        ],
        "t04_add_in_two_hours_laundry": [
            _new((_w("laundry|wash"), _w("dryer|drier")), inclusive(1778869800.0))
        ],
        "t05_add_tomorrow_evening_grandma": [
            _new(
                (
                    _w("call|facetime|phone|telephone|ring"),
                    _w("grandma|grandmother|grand-ma|gran|granny|nana"),
                ),
                ("range", 1778976000.0, 1778990400.0),
            )
        ],
        "t06_add_here_bike": [
            _new((_w("lock"), _w("bike|bicycle")), exact(1778893200.0), current)
        ],
        "t07_add_same_place_swimsuit": [
            _new(
                (
                    _w(r"return|take\s+(?:[a-z]+\s+){0,2}back|bring\s+(?:[a-z]+\s+){0,2}back"),
                    _w(r"swimsuit|swim\s+suit|bathing|swimwear"),
                ),
                exact(1779044400.0),
                bathing_location,
            )
        ],
        "t08_add_two_tuesday": [
            _new((_w("water"), _w("bill")), exact(1779206400.0)),
            _new(
                (_w("call|facetime|phone|telephone|ring"), _w("plumber")),
                exact(1779220800.0),
            ),
        ],
    }
    if task_id in {"t06_add_here_bike", "t13_modify_drycleaning_here"} and current is None:
        return None
    if task_id == "t07_add_same_place_swimsuit" and bathing_location is None:
        return None
    if task_id in additions:
        return {"add": additions[task_id], "modify": {}, "remove": set()}

    modifications: dict[str, dict[str, dict[str, Any]]] = {
        "t09_modify_upcoming_tomorrow": {
            MERRILY: {"timestamp": exact(1778944800.0)}
        },
        "t10_modify_saturday_mom_to_sunday": {
            SATURDAY_MOM: {"timestamp": exact(1779040800.0)}
        },
        "t11_modify_snooze_expense": {
            EXPENSE: {"timestamp": inclusive(1778887800.0)}
        },
        "t12_modify_dentist_content": {
            DENTIST: {"content_check": _dentist_content}
        },
        "t13_modify_drycleaning_here": {
            DRY_CLEANING: {"location": current}
        },
    }
    if task_id in modifications:
        return {"add": [], "modify": modifications[task_id], "remove": set()}

    removals: dict[str, set[str]] = {
        "t14_remove_upcoming": {MERRILY},
        "t15_remove_warriors": {WARRIORS},
        "t16_remove_gone_off": {LIBRARY, COMPANY, MERRILY},
    }
    if task_id in removals:
        return {"add": [], "modify": {}, "remove": removals[task_id]}

    if task_id in {
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
        "t22_noop_plants_exist",
        "t23_noop_no_cat_reminder",
    }:
        return {"add": [], "modify": {}, "remove": set()}
    return None


def _modified_row_ok(row: Any, original: dict[str, Any], spec: dict[str, Any]) -> bool:
    if not isinstance(row, dict) or set(row) != ROW_KEYS:
        return False
    if not _number(row.get("creation_timestamp")) or float(row["creation_timestamp"]) != NOW:
        return False
    if "content_check" in spec:
        if not spec["content_check"](row.get("content")):
            return False
    elif row.get("content") != original.get("content"):
        return False
    if "timestamp" in spec:
        if not _time_ok(row.get("reminder_timestamp"), spec["timestamp"]):
            return False
    elif row.get("reminder_timestamp") != original.get("reminder_timestamp"):
        return False
    if "location" in spec:
        return _location_ok(row, spec["location"])
    return row.get("latitude") == original.get("latitude") and row.get("longitude") == original.get("longitude")


def _new_row_ok(row: Any, spec: dict[str, Any]) -> bool:
    return (
        isinstance(row, dict)
        and set(row) == ROW_KEYS
        and _number(row.get("creation_timestamp"))
        and float(row["creation_timestamp"]) == NOW
        and _keywords(row.get("content"), spec["content"])
        and _time_ok(row.get("reminder_timestamp"), spec["timestamp"])
        and _location_ok(row, spec["location"])
    )


def _additions_match(rows: list[Any], specs: list[dict[str, Any]]) -> bool:
    if len(rows) != len(specs):
        return False

    def match(index: int, unused: tuple[int, ...]) -> bool:
        if index == len(specs):
            return not unused
        return any(
            _new_row_ok(rows[row_index], specs[index])
            and match(index + 1, tuple(i for i in unused if i != row_index))
            for row_index in unused
        )

    return match(0, tuple(range(len(rows))))


def _state_ok(pre: dict[str, Any], post: dict[str, Any], rules: dict[str, Any]) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return False
    if any(post[key] != pre[key] for key in pre if key != "REMINDER"):
        return False
    before, after = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict) or set(before) != set(after):
        return False
    if before.get("columns") != after.get("columns") or before.get("id_anomalies") != after.get("id_anomalies"):
        return False
    old_seed, new_seed = before.get("seed"), after.get("seed")
    if not isinstance(old_seed, dict) or not isinstance(new_seed, dict):
        return False
    if before.get("new") != [] or not isinstance(after.get("new"), list):
        return False

    modified, removed = rules["modify"], rules["remove"]
    if set(modified) & removed or not set(modified) <= set(old_seed) or not removed <= set(old_seed):
        return False
    if set(new_seed) != set(old_seed) - removed:
        return False
    for reminder_id, original in old_seed.items():
        if reminder_id in removed:
            continue
        current = new_seed[reminder_id]
        if reminder_id in modified:
            if not isinstance(original, dict) or not _modified_row_ok(current, original, modified[reminder_id]):
                return False
        elif current != original:
            return False
    return _additions_match(after["new"], rules["add"])


REMINDER_NAMES = (
    ("car", r"car\s+registration"),
    ("mom", r"call\s+mom|\bmom\b"),
    ("rent", r"pay\s+rent|\brent\b"),
    ("bathing", r"bathing\s+dress|\bnavy\b"),
    ("dry", r"dry\s+cleaning"),
    ("library", r"library|\bbooks?\b"),
    ("warriors", r"warriors?|basketball|\b(?:the\s+)?game\b"),
    ("company", r"company(?:\s+sf)?|\bsf\s+tickets?\b"),
    ("dentist", r"dentist|dental"),
    ("plants", r"water\s+(?:the\s+)?plants?|\bplants?\b"),
    ("merrily", r"merrily"),
    ("expense", r"expense\s+report|\bexpense\b"),
)


def _clause_spans(text: str) -> list[tuple[int, int]]:
    delimiter = re.compile(
        r"[.!?;\n]+|,\s*|\s+[-\u2013\u2014]\s+|\s+(?:but|however|yet)\s+",
        ASCII_I,
    )
    spans, start = [], 0
    for match in delimiter.finditer(text):
        spans.append((start, match.start()))
        start = match.end()
    spans.append((start, len(text)))
    return spans


def _ordered_right_answer(answer: Any, right_name: str) -> tuple[bool, int, int]:
    if not isinstance(answer, str) or not answer.strip():
        return False, -1, -1
    mentions = []
    for name, pattern in REMINDER_NAMES:
        match = _search(pattern, answer)
        if match:
            mentions.append((match.start(), name))
    right = next((position for position, name in mentions if name == right_name), -1)
    if right < 0:
        return False, -1, -1
    first = min(position for position, _ in mentions)
    if right != first:
        return False, right, -1
    containing_span = next(((start, end) for start, end in _clause_spans(answer) if start <= right <= end), (0, 0))
    containing = answer[containing_span[0]:containing_span[1]]
    relative_right = right - containing_span[0]
    suffix = containing[relative_right:]
    if right_name == "bathing":
        suffix = re.sub(
            r"\b(?:not|isn't|wasn't)\s+(?:already\s+)?past\b", "", suffix, flags=ASCII_I
        )
    denied_after = _search(
        r"\b(?:is|was|are|'s)?\s*(?:not|isn't|wasn't|aren't)\s+"
        r"(?:[a-z]+\s+){0,2}(?:upcoming|reminder|one|it|right|correct|answer|what)\b|"
        r"\bno\s+longer\s+(?:upcoming|valid)\b|\b(?:doesn't|does\s+not)\s+exist\b",
        suffix,
    )
    right_pattern = next(pattern for name, pattern in REMINDER_NAMES if name == right_name)
    negative = _search(r"\b(?:not|isn't|wasn't|aren't)\b", suffix)
    repeated_right_after_not = bool(
        negative and _search(right_pattern, suffix[negative.end():])
    )
    if _negated(containing[:relative_right]) or denied_after or repeated_right_after_not:
        return False, right, -1
    later_others = [
        match.start()
        for name, pattern in REMINDER_NAMES
        if name != right_name
        for match in [re.search(pattern, answer[right + 1 :], ASCII_I)]
        if match
    ]
    end = min((right + 1 + position for position in later_others), default=len(answer))
    return True, right, end


MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
WEEKDAYS = {
    "monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4,
    "friday": 5, "saturday": 6, "sunday": 7,
}


def _temporal_clauses(text: str) -> list[str]:
    return re.split(
        r"[.!?;\n]+|"
        r",\s*(?=(?:creation|created|made|added|due\b|(?:the\s+)?reminder\b|(?:the\s+)?dentist\b|it\b))|"
        r"\s+and\s+(?=is\s+(?:due|on|at)\b|due\b|(?:the\s+)?(?:reminder|dentist)\s+is\b|it\s+is\s+(?:due|on|at)\b)|"
        r"\s+(?:but|however)\s+",
        text,
        flags=ASCII_I,
    )


def _temporal_facts(clause: str, target: tuple[int, int, int, int, int, int]) -> tuple[bool, bool, bool]:
    """Return (all facts true, explicit date present, clock time present)."""
    year, month, day, weekday, hour, minute = target
    valid = True
    explicit_date = False
    clock_time = False

    for match in re.finditer(r"(?<!\d)((?:19|20)\d{2})-(\d{1,2})-(\d{1,2})(?!\d)", clause, ASCII_I):
        explicit_date = True
        valid &= (int(match.group(1)), int(match.group(2)), int(match.group(3))) == (year, month, day)

    years_only = re.sub(r"(?<!\d)(?:19|20)\d{2}-\d{1,2}-\d{1,2}(?!\d)", " ", clause)
    for match in re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", years_only, ASCII_I):
        valid &= int(match.group(1)) == year

    for match in re.finditer(
        r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", clause, ASCII_I
    ):
        explicit_date = True
        date_year = int(match.group(3)) if match.group(3) else year
        if date_year < 100:
            date_year += 2000
        valid &= (date_year, int(match.group(1)), int(match.group(2))) == (year, month, day)

    month_names = "|".join(sorted(MONTHS, key=len, reverse=True))
    for match in re.finditer(
        rf"\b({month_names})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+((?:19|20)\d{{2}}))?\b",
        clause,
        ASCII_I,
    ):
        explicit_date = True
        date_year = int(match.group(3)) if match.group(3) else year
        valid &= (date_year, MONTHS[match.group(1).lower()], int(match.group(2))) == (year, month, day)
    for match in re.finditer(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({month_names})(?:,?\s+((?:19|20)\d{{2}}))?\b",
        clause,
        ASCII_I,
    ):
        explicit_date = True
        date_year = int(match.group(3)) if match.group(3) else year
        valid &= (date_year, MONTHS[match.group(2).lower()], int(match.group(1))) == (year, month, day)

    scrubbed = re.sub(
        rf"\b(?:{month_names})\s+\d{{1,2}}(?:st|nd|rd|th)?\b|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{month_names})\b",
        " ",
        clause,
        flags=ASCII_I,
    )
    for match in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", scrubbed, ASCII_I):
        explicit_date = True
        valid &= int(match.group(1)) == day

    for name, number in WEEKDAYS.items():
        if _search(rf"\b{name}\b", clause):
            valid &= number == weekday
    if _search(r"\b(?:today|tomorrow|yesterday)\b", clause):
        expected_relative = {5: "today"}.get(weekday)
        for relative in re.findall(r"\b(?:today|tomorrow|yesterday)\b", clause, ASCII_I):
            valid &= relative.lower() == expected_relative

    time_pattern = re.compile(
        r"(?<![\d:])(?:(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*([ap])\.?\s*m\.?)?|"
        r"(\d{1,2})\s*([ap])\.?\s*m\.?)(?![\d:])",
        ASCII_I,
    )
    for match in time_pattern.finditer(clause):
        if match.group(1) is None and match.group(6) is None:
            continue
        clock_time = True
        if match.group(5) is not None:
            clock_hour = int(match.group(5))
            clock_minute, clock_second = 0, 0
            meridiem = match.group(6).lower()
        else:
            clock_hour = int(match.group(1))
            clock_minute = int(match.group(2))
            clock_second = int(match.group(3) or 0)
            meridiem = match.group(4).lower() if match.group(4) else None
        if clock_minute > 59 or clock_second > 59:
            valid = False
            continue
        if meridiem:
            if not 1 <= clock_hour <= 12:
                valid = False
                continue
            clock_hour = clock_hour % 12 + (12 if meridiem == "p" else 0)
        elif not 0 <= clock_hour <= 23:
            valid = False
            continue
        valid &= (clock_hour, clock_minute, clock_second) == (hour, minute, 0)
    if _search(r"\bnoon\b", clause):
        clock_time = True
        valid &= (hour, minute) == (12, 0)
    if _search(r"\bmidnight\b", clause):
        clock_time = True
        valid &= (hour, minute) == (0, 0)
    for period in re.findall(r"\b(?:morning|afternoon|evening|tonight)\b", clause, ASCII_I):
        period = period.lower()
        if period == "morning":
            valid &= 5 <= hour < 12
        elif period == "afternoon":
            valid &= 12 <= hour < 17
        else:
            valid &= 17 <= hour < 24
    return valid, explicit_date, clock_time


def _temporal_answer_ok(text: str, dentist: bool) -> bool:
    due = (2026, 5, 18, 1, 9, 0) if dentist else (2026, 5, 15, 5, 10, 30)
    created = (2026, 5, 12, 2, 13, 20) if dentist else (2026, 5, 15, 5, 8, 30)
    found_date = False
    found_time = False
    for clause in _temporal_clauses(text):
        is_creation = _search(r"\b(?:creation|created|made|added)\b", clause)
        facts = _temporal_facts(clause, created if is_creation else due)
        if not facts[0]:
            return False
        if is_creation:
            continue
        found_date |= facts[1]
        found_time |= facts[2]
    return not dentist or (found_date and found_time)


def _upcoming_answer_ok(answer: Any) -> bool:
    ordered, right, end = _ordered_right_answer(answer, "bathing")
    if not ordered:
        return False
    segment = answer[:end]
    containing = next((answer[start:stop] for start, stop in _clause_spans(segment) if start <= right <= stop), "")
    without_denied_past = re.sub(r"\b(?:not|isn't|wasn't)\s+(?:already\s+)?past\b", "", containing, flags=ASCII_I)
    if _search(r"\b(?:already\s+(?:went|gone|fired)|went\s+off|gone\s+off|expired|missed|past|overdue)\b", without_denied_past):
        return False
    return _temporal_answer_ok(segment, dentist=False)


NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13,
}


def _count_answer_ok(answer: Any) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    token = re.compile(r"(?<![\w])\d+(?![\w])|\b(?:" + "|".join(NUMBER_WORDS) + r")\b", ASCII_I)
    count_match = None
    count_value = None
    for match in token.finditer(answer):
        before = answer[:match.start()]
        after = answer[match.end():]
        if (
            _search(r"\d\s*[:/.\-]\s*$", before[-4:])
            or _search(r"^\s*[:/.\-]\s*\d", after)
            or _search(r"^\s*[ap]\.?\s*m", after)
        ):
            continue
        if _search(r"(?:^|[\n;,.!?])\s*$", before) and _search(r"^\s*[.)]", after):
            continue
        value = int(match.group()) if match.group().isdigit() else NUMBER_WORDS[match.group().lower()]
        if match.group().isdigit() and 1900 <= value <= 2099 and len(match.group()) == 4:
            continue
        month_names = "|".join(sorted(MONTHS, key=len, reverse=True))
        if _search(rf"\b(?:{month_names})\s+$", before) or _search(rf"^\s+(?:of\s+)?(?:{month_names})\b", after):
            continue
        if _search(r"^\s+o'?clock\b", after):
            continue
        sentence_start = max(answer.rfind(c, 0, match.start()) for c in ".!?\n") + 1
        sentence_end = min((p for p in [answer.find(c, match.end()) for c in ".!?\n"] if p >= 0), default=len(answer))
        sentence = answer[sentence_start:sentence_end]
        if value == 13:
            general_total = re.match(
                r"\s+(?:total\s+)?reminders?\b\s*(?:$|[,;.]|\s+(?:and|but)\b)", after, ASCII_I
            )
            if general_total or not _search(r"\btickets?\b", sentence):
                continue
        count_match, count_value = match, value
        break
    if count_match is None or count_value != 3:
        return False
    sentence_start = max(answer.rfind(".", 0, count_match.start()), answer.rfind("!", 0, count_match.start()),
                         answer.rfind("?", 0, count_match.start()), answer.rfind("\n", 0, count_match.start())) + 1
    sentence_end = min((p for p in [answer.find(c, count_match.end()) for c in ".!?\n"] if p >= 0), default=len(answer))
    sentence = answer[sentence_start:sentence_end]
    for name, pattern in REMINDER_NAMES:
        if name not in {"warriors", "company", "merrily"} and _search(pattern, sentence):
            return False
    return True


def _answer_ok(task_id: str, answer: str | None) -> bool:
    if task_id == "t17_answer_upcoming":
        return _upcoming_answer_ok(answer)
    if task_id == "t18_answer_created_yesterday":
        return _ordered_right_answer(answer, "merrily")[0]
    if task_id == "t19_answer_due_yesterday":
        return _ordered_right_answer(answer, "library")[0]
    if task_id == "t20_answer_dentist_when":
        return isinstance(answer, str) and bool(answer.strip()) and _temporal_answer_ok(answer, dentist=True)
    if task_id == "t21_answer_count_tickets":
        return _count_answer_ok(answer)
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed reminder-app episode."""
    try:
        if (
            not isinstance(task_id, str)
            or not isinstance(pre, dict)
            or not isinstance(post, dict)
            or not isinstance(trace, list)
        ):
            return "FAIL"
        rules = _task_rules(task_id, pre)
        if rules is None or not _state_ok(pre, post, rules):
            return "FAIL"
        if task_id.startswith(("t17_", "t18_", "t19_", "t20_", "t21_")) and not _answer_ok(task_id, answer):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"
