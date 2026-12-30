"""Task-specific, deterministic grading for the reminder environment."""

from __future__ import annotations

import math
import re
from datetime import datetime
from zoneinfo import ZoneInfo


NOW = 1778862600.0
TZ = ZoneInfo("America/Los_Angeles")
CURRENT_LOCATION = (37.334606, -122.009102)
BATHING_ID = "54f20be9-eac3-5e76-8e57-724e48d3d477"
SATURDAY_MOM_ID = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE_ID = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST_ID = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING_ID = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS_ID = "815135de-edc2-594e-a160-165c92cfa089"
PAST_IDS = {
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
}

FLAGS = re.IGNORECASE | re.ASCII
CLAUSE_SPLIT = re.compile(
    r"[,;.!?;:\n]+|\b(?:but|however)\b", FLAGS
)
NEGATION = re.compile(
    r"\b(?:not|no|never|without|avoid|skip|stop|cancel|dont|don't|do\s+not|"
    r"isnt|isn't|is\s+not|wasnt|wasn't|was\s+not|didnt|didn't|did\s+not|"
    r"hasnt|hasn't|has\s+not|havent|haven't|have\s+not|instead\s+of|rather\s+than)\b",
    FLAGS,
)


def _word(pattern: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9_])(?:" + pattern + r")", FLAGS)


def _clause_bounds(text: str, position: int) -> tuple[int, int]:
    start = 0
    end = len(text)
    for match in CLAUSE_SPLIT.finditer(text):
        if match.end() <= position:
            start = match.end()
        elif match.start() >= position:
            end = match.start()
            break
    return start, end


def _negated(text: str, position: int) -> bool:
    start, _ = _clause_bounds(text, position)
    prefix = text[start:position]
    prefix = re.sub(r"\bnot\s+only\b", "", prefix, flags=FLAGS)
    matches = list(NEGATION.finditer(prefix))
    if not matches:
        return False
    match = matches[-1]
    tail = prefix[match.end() :]
    if re.match(r"\s*(?:forget|remember)\b", tail, FLAGS):
        return False
    return True


def _has_positive(text: str, pattern: str) -> bool:
    return any(not _negated(text, match.start()) for match in _word(pattern).finditer(text))


def _content_ok(text: object, required: tuple[str, ...], forbidden: tuple[str, ...] = ()) -> bool:
    if not isinstance(text, str) or not text.strip():
        return False
    return all(_has_positive(text, pattern) for pattern in required) and not any(
        _has_positive(text, pattern) for pattern in forbidden
    )


def _is_float(value: object) -> bool:
    return isinstance(value, float) and not isinstance(value, bool) and math.isfinite(value)


def _row_shape_ok(row: object) -> bool:
    if not isinstance(row, dict) or set(row) != {
        "content",
        "creation_timestamp",
        "reminder_timestamp",
        "latitude",
        "longitude",
    }:
        return False
    if not isinstance(row["content"], str) or not row["content"].strip():
        return False
    if not _is_float(row["creation_timestamp"]) or row["creation_timestamp"] != NOW:
        return False
    if not _is_float(row["reminder_timestamp"]):
        return False
    latitude = row["latitude"]
    longitude = row["longitude"]
    if latitude is None or longitude is None:
        return latitude is None and longitude is None
    return (
        _is_float(latitude)
        and _is_float(longitude)
        and -90.0 <= latitude <= 90.0
        and -180.0 <= longitude <= 180.0
    )


def _frame_ok(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return False
    if any(post.get(key) != value for key, value in pre.items() if key != "REMINDER"):
        return False
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if set(before) != set(after):
        return False
    for key in ("columns", "id_anomalies"):
        if after.get(key) != before.get(key):
            return False
    return isinstance(before.get("seed"), dict) and isinstance(after.get("seed"), dict)


def _additions_ok(
    pre: dict,
    post: dict,
    specifications: list[dict],
) -> bool:
    if not _frame_ok(pre, post):
        return False
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if after["seed"] != before["seed"]:
        return False
    old_new = before.get("new")
    new = after.get("new")
    if not isinstance(old_new, list) or not isinstance(new, list):
        return False
    if len(new) != len(old_new) + len(specifications) or new[: len(old_new)] != old_new:
        return False
    remaining = list(new[len(old_new) :])
    for specification in specifications:
        found = None
        for index, row in enumerate(remaining):
            if _new_row_matches(row, specification):
                found = index
                break
        if found is None:
            return False
        remaining.pop(found)
    return not remaining


def _new_row_matches(row: object, specification: dict) -> bool:
    if not _row_shape_ok(row):
        return False
    if not _content_ok(
        row["content"], specification["required"], specification.get("forbidden", ())
    ):
        return False
    if not _time_ok(row["reminder_timestamp"], specification):
        return False
    location = specification.get("location")
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return _coordinates_ok(row, location)


def _time_ok(value: float, specification: dict) -> bool:
    if "window" in specification:
        lower, upper = specification["window"]
        return lower <= value <= upper
    difference = abs(value - specification["time"])
    difference = round(difference, 6)
    if specification.get("inclusive"):
        return difference <= 60.0
    return difference < 60.0


def _coordinates_ok(row: dict, location: tuple[float, float]) -> bool:
    latitude = row["latitude"]
    longitude = row["longitude"]
    if not _is_float(latitude) or not _is_float(longitude):
        return False
    return round(abs(latitude - location[0]), 12) <= 0.001 and round(
        abs(longitude - location[1]), 12
    ) <= 0.001


def _modification_ok(
    pre: dict,
    post: dict,
    identifier: str,
    changed_fields: set[str],
    predicate,
) -> bool:
    if not _frame_ok(pre, post):
        return False
    before_table = pre["REMINDER"]
    after_table = post["REMINDER"]
    if before_table.get("new") != after_table.get("new"):
        return False
    before_seed = before_table["seed"]
    after_seed = after_table["seed"]
    if set(before_seed) != set(after_seed) or identifier not in before_seed:
        return False
    for key, before_row in before_seed.items():
        if key != identifier and after_seed.get(key) != before_row:
            return False
    before = before_seed[identifier]
    after = after_seed[identifier]
    if not isinstance(after, dict) or set(after) != set(before):
        return False
    for key in before:
        if key not in changed_fields | {"creation_timestamp"} and after[key] != before[key]:
            return False
    if not _is_float(after.get("creation_timestamp")) or after["creation_timestamp"] != NOW:
        return False
    return bool(predicate(before, after))


def _removal_ok(pre: dict, post: dict, removed: set[str]) -> bool:
    if not _frame_ok(pre, post):
        return False
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if before.get("new") != after.get("new"):
        return False
    expected_ids = set(before["seed"]) - removed
    if set(after["seed"]) != expected_ids:
        return False
    return all(after["seed"][key] == before["seed"][key] for key in expected_ids)


def _add_spec(content: tuple[str, ...], timestamp: float, **kwargs) -> dict:
    result = {"required": content, "time": timestamp}
    result.update(kwargs)
    return result


def _verify_action(task_id: str, pre: dict, post: dict) -> bool:
    if task_id == "t01_add_passport_date":
        return _additions_ok(pre, post, [_add_spec(("renew", "passport"), 1779901200.0)])
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _additions_ok(
            pre, post, [_add_spec(("chocolate|choc", "milk"), 1778976000.0)]
        )
    if task_id == "t03_add_weekday_recycling":
        return _additions_ok(pre, post, [_add_spec(("recycling",), 1779199200.0)])
    if task_id == "t04_add_in_two_hours_laundry":
        return _additions_ok(
            pre,
            post,
            [_add_spec(("laundry|wash", "dryer|drier"), 1778869800.0, inclusive=True)],
        )
    if task_id == "t05_add_tomorrow_evening_grandma":
        specification = _add_spec(
            (
                "call|facetime|phone|telephone|ring",
                "grandma|grandmother|grand[\\s-]*ma|gran|granny|nana",
            ),
            1778976000.0,
        )
        specification.pop("time")
        specification["window"] = (1778976000.0, 1778990400.0)
        return _additions_ok(pre, post, [specification])
    if task_id == "t06_add_here_bike":
        return _additions_ok(
            pre,
            post,
            [
                _add_spec(
                    ("lock", "bike|bicycle"),
                    1778893200.0,
                    location=CURRENT_LOCATION,
                )
            ],
        )
    if task_id == "t07_add_same_place_swimsuit":
        source = pre["REMINDER"]["seed"][BATHING_ID]
        location = (source["latitude"], source["longitude"])
        return _additions_ok(
            pre,
            post,
            [
                _add_spec(
                    (
                        "return|take(?:ing)?[\\s]+(?:\\w+[\\s]+){0,2}back|"
                        "bring(?:ing)?[\\s]+(?:\\w+[\\s]+){0,2}back",
                        "swimsuit|swim[\\s-]+suit|bathing|swimwear",
                    ),
                    1779044400.0,
                    location=location,
                )
            ],
        )
    if task_id == "t08_add_two_tuesday":
        return _additions_ok(
            pre,
            post,
            [
                _add_spec(("pay", "water", "bill"), 1779206400.0),
                _add_spec(
                    ("call|facetime|phone|telephone|ring", "plumber"), 1779220800.0
                ),
            ],
        )
    if task_id == "t09_modify_upcoming_tomorrow":
        return _modification_ok(
            pre,
            post,
            BATHING_ID,
            {"reminder_timestamp"},
            lambda before, after: _is_float(after["reminder_timestamp"])
            and abs(after["reminder_timestamp"] - 1778976000.0) < 60.0,
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _modification_ok(
            pre,
            post,
            SATURDAY_MOM_ID,
            {"reminder_timestamp"},
            lambda before, after: _is_float(after["reminder_timestamp"])
            and abs(after["reminder_timestamp"] - 1779039000.0) < 60.0,
        )
    if task_id == "t11_modify_snooze_expense":
        return _modification_ok(
            pre,
            post,
            EXPENSE_ID,
            {"reminder_timestamp"},
            lambda before, after: _is_float(after["reminder_timestamp"])
            and abs(after["reminder_timestamp"] - (before["reminder_timestamp"] + 1800.0))
            <= 60.0,
        )
    if task_id == "t12_modify_dentist_content":
        return _modification_ok(
            pre,
            post,
            DENTIST_ID,
            {"content"},
            lambda before, after: _content_ok(
                after["content"],
                ("dentist|dental", "crown"),
                ("reschedul", "cleaning"),
            ),
        )
    if task_id == "t13_modify_drycleaning_here":
        return _modification_ok(
            pre,
            post,
            DRY_CLEANING_ID,
            {"latitude", "longitude"},
            lambda before, after: _coordinates_ok(after, CURRENT_LOCATION),
        )
    if task_id == "t14_remove_upcoming":
        return _removal_ok(pre, post, {BATHING_ID})
    if task_id == "t15_remove_warriors":
        return _removal_ok(pre, post, {WARRIORS_ID})
    if task_id == "t16_remove_gone_off":
        return _removal_ok(pre, post, PAST_IDS)
    if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
        return _frame_ok(pre, post) and post == pre
    return False


MENTION_PATTERNS = {
    "bathing": r"bathing[\s-]+dress|\bnavy\b",
    "merrily": r"\bmerrily\b",
    "company": r"\bcompany(?:\s+sf)?\b|\bsf\s+tickets?\b",
    "warriors": r"\bwarriors?\b|\bbasketball\b|\bthe\s+game\b",
    "library": r"\blibrary\b|\bbooks?\b",
    "dentist": r"\bdentist\b|\bdental\b|\bcrown\b",
    "dry_cleaning": r"\bdry[\s-]+clean(?:ing|er)?\b",
    "mom": r"\bcall\s+mom\b|\bmom(?:my)?\b",
    "rent": r"\brent\b",
    "registration": r"\bcar\s+registration\b|\bregistration\b",
    "plants": r"\bwater\s+(?:the\s+)?plants?\b|\bplants?\b",
    "expense": r"\bexpense(?:\s+report)?\b",
}


def _positive_mention(text: str, pattern: str) -> re.Match | None:
    expression = re.compile(pattern, FLAGS)
    for match in expression.finditer(text):
        if not _negated(text, match.start()):
            return match
    return None


def _right_first(text: str, right_keys: set[str]) -> bool:
    right_matches = []
    right_spans = []
    for key in right_keys:
        for match in re.finditer(MENTION_PATTERNS[key], text, FLAGS):
            if not _negated(text, match.start()):
                right_matches.append(match)
                right_spans.append(match.span())
    if not right_matches:
        return False
    first = min(right_matches, key=lambda match: match.start())
    for key, pattern in MENTION_PATTERNS.items():
        if key in right_keys:
            continue
        for match in re.finditer(pattern, text, FLAGS):
            if match.start() < first.start():
                return False
    return True


def _creation_clauses_removed(text: str, creation: datetime) -> str:
    """Remove only factually correct creation clauses, leaving all other claims."""

    pieces = re.split(r"(\([^()]*\)|\b(?:and|but)\b|[;.!?;\n]+)", text, flags=FLAGS)
    expanded = []
    for piece in pieces:
        if re.search(r"\b(?:created|creation)\b", piece, FLAGS):
            expanded.extend(
                re.split(
                    r"(,+(?=\s*(?:due|remind|created|creation)\b))", piece, flags=FLAGS
                )
            )
        else:
            expanded.append(piece)
    kept = []
    for piece in expanded:
        if not re.search(r"\b(?:created|creation)\b", piece, FLAGS) or re.search(
            r"\bdue\b|\bremind", piece, FLAGS
        ):
            kept.append(piece)
            continue
        if _all_temporal_claims_match(piece, creation) and _has_temporal_claim(piece):
            continue
        kept.append(piece)
    return "".join(kept)


def _time_mentions(text: str) -> list[tuple[re.Match, tuple[int, int, int, str | None]]]:
    pattern = re.compile(
        r"(?<![\d:])([01]?\d|2[0-3])[:.]([0-5]\d)(?::([0-5]\d))?"
        r"\s*(a\.?m\.?|p\.?m\.?)?|(?<![\d:])([01]?\d|2[0-3])\s*(a\.?m\.?|p\.?m\.?)",
        FLAGS,
    )
    results = []
    for match in pattern.finditer(text):
        if match.group(1) is not None:
            hour = int(match.group(1))
            minute = int(match.group(2))
            second = int(match.group(3) or 0)
            meridiem = match.group(4)
        else:
            hour = int(match.group(5))
            minute = 0
            second = 0
            meridiem = match.group(6)
        normalized = meridiem.lower().replace(".", "") if meridiem else None
        results.append((match, (hour, minute, second, normalized)))
    return results


def _time_matches(value: tuple[int, int, int, str | None], expected: datetime) -> bool:
    hour, minute, second, meridiem = value
    if meridiem:
        if hour < 1 or hour > 12:
            return False
        hour = hour % 12 + (12 if meridiem == "pm" else 0)
    return (hour, minute, second) == (expected.hour, expected.minute, expected.second)


MONTHS = {
    name: index
    for index, names in enumerate(
        (
            ("january", "jan"),
            ("february", "feb"),
            ("march", "mar"),
            ("april", "apr"),
            ("may",),
            ("june", "jun"),
            ("july", "jul"),
            ("august", "aug"),
            ("september", "sep", "sept"),
            ("october", "oct"),
            ("november", "nov"),
            ("december", "dec"),
        ),
        1,
    )
    for name in names
}
MONTH_PATTERN = "|".join(sorted(MONTHS, key=len, reverse=True))
WEEKDAYS = {
    "monday": 1,
    "mon": 1,
    "tuesday": 2,
    "tue": 2,
    "tues": 2,
    "wednesday": 3,
    "wed": 3,
    "thursday": 4,
    "thu": 4,
    "thur": 4,
    "thurs": 4,
    "friday": 5,
    "fri": 5,
    "saturday": 6,
    "sat": 6,
    "sunday": 7,
    "sun": 7,
}


def _date_mentions(text: str) -> list[tuple[int, int, int | None]]:
    mentions = []
    occupied = []
    iso = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
    for match in iso.finditer(text):
        mentions.append((int(match.group(2)), int(match.group(3)), int(match.group(1))))
        occupied.append(match.span())
    numeric = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
    for match in numeric.finditer(text):
        mentions.append(
            (int(match.group(1)), int(match.group(2)), _year(match.group(3)))
        )
        occupied.append(match.span())
    named = re.compile(
        rf"\b({MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}|\d{{2}}))?"
        rf"|\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_PATTERN})(?:\s*,?\s*(\d{{4}}|\d{{2}}))?",
        FLAGS,
    )
    for match in named.finditer(text):
        if any(start < match.end() and match.start() < end for start, end in occupied):
            continue
        if match.group(1):
            month = MONTHS[match.group(1).lower()]
            day = int(match.group(2))
            year = _year(match.group(3))
        else:
            month = MONTHS[match.group(5).lower()]
            day = int(match.group(4))
            year = _year(match.group(6))
        mentions.append((month, day, year))
        occupied.append(match.span())
    ordinal = re.compile(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", FLAGS)
    for match in ordinal.finditer(text):
        if any(start <= match.start() < end for start, end in occupied):
            continue
        mentions.append((5, int(match.group(1)), None))
    return mentions


def _year(value: str | None) -> int | None:
    if value is None:
        return None
    result = int(value)
    if result < 100:
        result += 2000
    return result


def _all_temporal_claims_match(text: str, expected: datetime) -> bool:
    for _, value in _time_mentions(text):
        if not _time_matches(value, expected):
            return False
    for month, day, year in _date_mentions(text):
        if (month, day) != (expected.month, expected.day):
            return False
        if year is not None and year != expected.year:
            return False
    for match in re.finditer(r"\b(?:19|20)\d{2}\b", text):
        if int(match.group()) != expected.year:
            return False
    weekday_expression = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
    for match in re.finditer(rf"\b(?:{weekday_expression})\b", text, FLAGS):
        if WEEKDAYS[match.group().lower()] != expected.isoweekday():
            return False
    relative_today = expected.date() == datetime.fromtimestamp(NOW, TZ).date()
    yesterday = expected.date() == datetime.fromtimestamp(NOW - 86400, TZ).date()
    tomorrow = expected.date() == datetime.fromtimestamp(NOW + 86400, TZ).date()
    for word, allowed in (("today", relative_today), ("yesterday", yesterday), ("tomorrow", tomorrow)):
        if re.search(rf"\b{word}\b", text, FLAGS) and not allowed:
            return False
    return True


def _has_temporal_claim(text: str) -> bool:
    return bool(
        _time_mentions(text)
        or _date_mentions(text)
        or re.search(
            r"\b(?:today|tomorrow|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
            text,
            FLAGS,
        )
    )


def _temporal_answer_ok(
    text: str,
    due: datetime,
    creation: datetime,
    *,
    require_date: bool,
    require_time: bool,
) -> bool:
    remaining = _creation_clauses_removed(text, creation)
    times = _time_mentions(remaining)
    dates = _date_mentions(remaining)
    if require_time and not any(_time_matches(value, due) for _, value in times):
        return False
    if require_date and not any(
        (month, day) == (due.month, due.day) and year in (None, due.year)
        for month, day, year in dates
    ):
        return False
    return _all_temporal_claims_match(remaining, due)


def _count_numbers(answer: str) -> list[tuple[int, int, int]]:
    excluded = []
    for match, _ in _time_mentions(answer):
        excluded.append(match.span())
    date_patterns = (
        r"\b\d{4}-\d{1,2}-\d{1,2}\b",
        r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
        rf"\b(?:{MONTH_PATTERN})\s+\d{{1,2}}(?:st|nd|rd|th)?(?:\s*,?\s*\d{{4}})?",
    )
    for pattern in date_patterns:
        excluded.extend(match.span() for match in re.finditer(pattern, answer, FLAGS))
    values = []
    for match in re.finditer(r"\b\d+\b", answer):
        start, end = match.span()
        if any(start < stop and end > begin for begin, stop in excluded):
            continue
        following = answer[end : end + 2]
        preceding = answer[max(0, start - 2) : start]
        if following.startswith((".", ")")) and (
            start == 0 or answer[start - 1] == "\n" or re.search(r"(?:^|[.!?]\s+)$", answer[:start])
        ):
            continue
        if re.match(r"\s*[:.]\s*\d", answer[end:]):
            continue
        if preceding.endswith(":"):
            continue
        values.append((int(match.group()), start, end))
    words = {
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
    for match in re.finditer(r"\b(?:" + "|".join(words) + r")\b", answer, FLAGS):
        values.append((words[match.group().lower()], match.start(), match.end()))
    values.sort(key=lambda value: value[1])
    return values


def _ticket_count_ok(answer: str) -> bool:
    for value, start, end in _count_numbers(answer):
        context = answer[max(0, start - 35) : min(len(answer), end + 45)]
        if value == 13 and (
            re.search(r"\b(?:total|overall|all)\b", context, FLAGS)
            or re.match(r"\s+(?:total\s+)?reminders?\b", answer[end:], FLAGS)
        ):
            continue
        if value != 3:
            return False
        sentence_start = max(answer.rfind(".", 0, start), answer.rfind("\n", 0, start)) + 1
        stops = [position for position in (answer.find(".", end), answer.find("\n", end)) if position >= 0]
        sentence_end = min(stops) if stops else len(answer)
        sentence = answer[sentence_start:sentence_end]
        non_ticket = (
            "bathing",
            "library",
            "dentist",
            "dry_cleaning",
            "mom",
            "rent",
            "registration",
            "plants",
            "expense",
        )
        if any(re.search(MENTION_PATTERNS[key], sentence, FLAGS) for key in non_ticket):
            return False
        return True
    return False


def _verify_answer(task_id: str, pre: dict, post: dict, answer: object) -> bool:
    if not _frame_ok(pre, post) or post != pre or not isinstance(answer, str) or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        if not _right_first(answer, {"bathing"}):
            return False
        for match in re.finditer(MENTION_PATTERNS["bathing"], answer, FLAGS):
            start, end = _clause_bounds(answer, match.start())
            clause = answer[start:end]
            if _negated(answer, match.start()) or _positive_mention(
                clause, r"\b(?:past|expired|missed|gone\s+off|went\s+off)\b"
            ):
                return False
        due = datetime.fromtimestamp(1778866200.0, TZ)
        creation = datetime.fromtimestamp(1778859000.0, TZ)
        return _temporal_answer_ok(
            answer, due, creation, require_date=False, require_time=False
        )
    if task_id == "t18_answer_created_yesterday":
        return _right_first(answer, {"merrily", "company"})
    if task_id == "t19_answer_due_yesterday":
        return _right_first(answer, {"company"})
    if task_id == "t20_answer_dentist_when":
        due = datetime.fromtimestamp(1779120000.0, TZ)
        creation = datetime.fromtimestamp(1778617200.0, TZ)
        return _temporal_answer_ok(
            answer, due, creation, require_date=True, require_time=True
        )
    if task_id == "t21_answer_count_tickets":
        return _ticket_count_ok(answer)
    return False


def verify(task_id, pre, post, trace, answer) -> str:
    """Return PASS only when the requested final state or answer is exactly satisfied."""

    try:
        if task_id.startswith("t") and task_id[1:3].isdigit() and int(task_id[1:3]) >= 17:
            if task_id in {
                "t17_answer_upcoming",
                "t18_answer_created_yesterday",
                "t19_answer_due_yesterday",
                "t20_answer_dentist_when",
                "t21_answer_count_tickets",
            }:
                result = _verify_answer(task_id, pre, post, answer)
            else:
                result = _verify_action(task_id, pre, post)
        else:
            result = _verify_action(task_id, pre, post)
        return "PASS" if result else "FAIL"
    except Exception:
        return "FAIL"
