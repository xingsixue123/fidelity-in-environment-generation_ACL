"""Fast end-state and final-answer verifier for the 23 reminder tasks."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime
from zoneinfo import ZoneInfo


NOW = 1778862600.0
TZ = ZoneInfo("America/Los_Angeles")

BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
MOM_SATURDAY = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"

CURRENT_LATITUDE = 37.334606
CURRENT_LONGITUDE = -122.009102
BATHING_LATITUDE = 37.3237926356735
BATHING_LONGITUDE = -122.03961770355414
_ASCII_LOWER = {codepoint: codepoint + 32 for codepoint in range(ord("A"), ord("Z") + 1)}


def _literal_lower(text):
    return text.translate(_ASCII_LOWER)


def _timestamp(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=TZ).timestamp()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _multiset_equal(first, second):
    if type(first) is not list or type(second) is not list:
        return False
    return sorted(_canonical(item) for item in first) == sorted(
        _canonical(item) for item in second
    )


def _frame_ok(pre, post):
    if type(pre) is not dict or type(post) is not dict or set(pre) != set(post):
        return False
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if not _multiset_equal(pre.get(key), post.get(key)):
            return False
    if pre.get("SANDBOX") != post.get("SANDBOX"):
        return False
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if type(before) is not dict or type(after) is not dict or set(before) != set(after):
        return False
    if before.get("columns") != after.get("columns"):
        return False
    if before.get("id_anomalies") != after.get("id_anomalies"):
        return False
    for key in set(before) - {"columns", "id_anomalies", "seed", "new"}:
        if before[key] != after[key]:
            return False
    return type(before.get("seed")) is dict and type(after.get("seed")) is dict and type(
        before.get("new")
    ) is list and type(after.get("new")) is list


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _exact_time(value, target, inclusive=False):
    if not _number(value):
        return False
    difference = abs(float(value) - target)
    return difference <= 60.0 if inclusive else difference < 60.0


def _coordinates_ok(latitude, longitude, expected_latitude, expected_longitude):
    return (
        _number(latitude)
        and _number(longitude)
        and abs(float(latitude) - expected_latitude) <= 0.001 + 1e-12
        and abs(float(longitude) - expected_longitude) <= 0.001 + 1e-12
    )


def _creation_ok(value):
    return _number(value) and float(value) == NOW


_SPLIT_CLAUSE = re.compile(
    r"[.!?;,\n]+|\s+[—–]\s+|\s+-\s+|\b(?:but|however)\b",
    re.IGNORECASE,
)
_NEGATION = re.compile(
    r"\b(?:not|never|no|without|avoid|skip|cancel|stop)\b|\binstead\s+of\b|"
    r"\b(?:do|does|did|don|doesn|didn|needn|isn|aren|wasn|weren|hasn|haven|hadn)\s*['’]?\s*t\b|"
    r"\b(?:don't|doesn't|didn't|can't|cannot|won't|hasn't|haven't|hadn't)\b",
    re.IGNORECASE,
)


def _negated(text, position):
    start = 0
    for match in _SPLIT_CLAUSE.finditer(text, 0, position):
        start = match.end()
    if _NEGATION.search(text, start, position) is not None:
        return True
    end = len(text)
    following = _SPLIT_CLAUSE.search(text, position)
    if following:
        end = following.start()
    return re.search(
        r"\b(?:is|are|was|were|isn't|aren't|wasn't|weren't)\s+"
        r"(?:not\s+(?:needed|required|necessary)|unneeded|unnecessary)\b|"
        r"\b(?:isn't|aren't|wasn't|weren't)\s+(?:needed|required|necessary)\b",
        text[position:end],
        re.IGNORECASE,
    ) is not None


def _positive(text, pattern):
    text = _literal_lower(text)
    expression = re.compile(pattern)
    return any(not _negated(text, match.start()) for match in expression.finditer(text))


def _content_keywords_ok(task_id, content):
    if type(content) is not str:
        return False
    text = _literal_lower(content)
    if task_id == "t01_add_passport_date":
        return _positive(text, r"\brenew") and _positive(text, r"\bpassport")
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _positive(text, r"\b(?:chocolate|choc)") and _positive(text, r"\bmilk")
    if task_id == "t03_add_weekday_recycling":
        return _positive(text, r"\brecycling")
    if task_id == "t04_add_in_two_hours_laundry":
        return _positive(text, r"\b(?:laundry|wash)") and _positive(
            text, r"\b(?:dryer|drier)"
        )
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _positive(text, r"\b(?:call|facetime|phone|telephone|ring)") and _positive(
            text, r"\b(?:grandma|grandmother|grand-ma|granny|nana|gran(?:s)?\b)"
        )
    if task_id == "t06_add_here_bike":
        return _positive(text, r"\block") and _positive(text, r"\b(?:bike|bicycle)")
    if task_id == "t07_add_same_place_swimsuit":
        object_ok = _positive(text, r"\b(?:swimsuit|swim\s+suit|bathing|swimwear)")
        action_ok = _positive(text, r"\breturn") or (
            _positive(text, r"\b(?:take|bring)") and _positive(text, r"\bback\b")
        )
        return object_ok and action_ok
    if task_id == "t08_add_two_tuesday":
        return _positive(text, r"\bwater") and _positive(text, r"\bbill")
    return False


def _errand_present(key, text):
    if key == "passport":
        return _positive(text, r"\brenew") and _positive(text, r"\bpassport")
    if key == "milk":
        return _positive(text, r"\b(?:chocolate|choc)") and _positive(text, r"\bmilk")
    if key == "recycling":
        return _positive(text, r"\brecycling")
    if key == "laundry":
        return _positive(text, r"\b(?:laundry|wash)") and _positive(text, r"\b(?:dryer|drier)")
    if key == "grandma":
        return _positive(text, r"\b(?:call|facetime|phone|telephone|ring)") and _positive(
            text, r"\b(?:grandma|grandmother|grand-ma|granny|nana|gran(?:s)?\b)"
        )
    if key == "bike":
        return _positive(text, r"\block") and _positive(text, r"\b(?:bike|bicycle)")
    if key == "swimsuit":
        return _positive(text, r"\b(?:swimsuit|swim\s+suit|bathing|swimwear)") and (
            _positive(text, r"\breturn")
            or (_positive(text, r"\b(?:take|bring)") and _positive(text, r"\bback\b"))
        )
    if key == "water":
        return _positive(text, r"\bwater") and _positive(text, r"\bbill")
    if key == "plumber":
        return _positive(text, r"\b(?:call|facetime|phone|telephone|ring)") and _positive(
            text, r"\bplumber"
        )
    if key == "car":
        return _positive(text, r"\brenew") and _positive(text, r"\b(?:car|registration)")
    if key == "mom":
        return _positive(text, r"\b(?:call|facetime|phone|telephone|ring)") and _positive(
            text, r"\b(?:mom|mother)\b"
        )
    if key == "rent":
        return _positive(text, r"\bpay") and _positive(text, r"\brent")
    if key == "bathing_dress":
        return _positive(text, r"\bbuy") and _positive(text, r"\b(?:bathing|dress|navy)")
    if key == "dry_cleaning":
        return _positive(text, r"\bpick") and _positive(text, r"\bdry\s*clean")
    if key == "library":
        return _positive(text, r"\breturn") and _positive(text, r"\b(?:library|book)")
    if key == "warriors":
        return _positive(text, r"\bbuy") and _positive(text, r"\b(?:warriors?|game|basketball)")
    if key == "company":
        return _positive(text, r"\blook") and _positive(text, r"\bcompany")
    if key == "dentist":
        return _positive(text, r"\b(?:call|facetime|phone|telephone|ring)") and _positive(
            text, r"\b(?:dentist|dental)"
        )
    if key == "plants":
        return _positive(text, r"\bwater") and _positive(text, r"\bplants?")
    if key == "merrily":
        return _positive(text, r"\bbuy") and _positive(text, r"\bmerrily")
    if key == "expense":
        return _positive(text, r"\bsubmit") and _positive(text, r"\bexpense")
    return False


def _content_ok(task_id, content):
    if not _content_keywords_ok(task_id, content):
        return False
    own = {
        "t01_add_passport_date": "passport",
        "t02_add_tomorrow_5pm_milk": "milk",
        "t03_add_weekday_recycling": "recycling",
        "t04_add_in_two_hours_laundry": "laundry",
        "t05_add_tomorrow_evening_grandma": "grandma",
        "t06_add_here_bike": "bike",
        "t07_add_same_place_swimsuit": "swimsuit",
        "t08_add_two_tuesday": "water",
    }[task_id]
    text = _literal_lower(content)
    if not _coordinated_errands(text):
        return True
    return not any(
        _errand_present(key, text)
        for key in (
            "passport milk recycling laundry grandma bike swimsuit water plumber car mom rent "
            "bathing_dress dry_cleaning library warriors company dentist plants merrily expense"
        ).split()
        if key != own
    )


def _coordinated_errands(text):
    return re.search(
        r"\b(?:and|also|plus|then)\b|;|\n|"
        r",\s*(?:renew|call|facetime|phone|telephone|ring|lock|return|pay|buy|move|take|bring|pick|look|water|submit)\b",
        text,
    ) is not None


def _plumber_content_ok(content):
    return (
        type(content) is str
        and _positive(content, r"\b(?:call|facetime|phone|telephone|ring)")
        and _positive(content, r"\bplumber")
        and (
            not _coordinated_errands(_literal_lower(content))
            or not any(
                _errand_present(key, _literal_lower(content))
                for key in (
                    "passport milk recycling laundry grandma bike swimsuit water car mom rent "
                    "bathing_dress dry_cleaning library warriors company dentist plants merrily expense"
                ).split()
            )
        )
    )


def _only_dentist_errand(content):
    text = _literal_lower(content)
    return not _coordinated_errands(text) or not any(
        _errand_present(key, text)
        for key in (
            "passport milk recycling laundry grandma bike swimsuit water plumber car mom rent "
            "bathing_dress dry_cleaning library warriors company plants merrily expense"
        ).split()
    )


def _dentist_content_ok(content):
    if type(content) is not str:
        return False
    text = _literal_lower(content)
    return (
        _positive(text, r"\b(?:dentist|dental)")
        and _positive(text, r"\bcrown")
        and not _positive(text, r"\breschedul")
        and not _positive(text, r"\bcleaning")
        and _only_dentist_errand(content)
    )


def _new_record_ok(record, content_checker, time_checker, coordinates=None):
    if type(record) is not dict or set(record) != {
        "content",
        "creation_timestamp",
        "reminder_timestamp",
        "latitude",
        "longitude",
    }:
        return False
    if not content_checker(record["content"]) or not _creation_ok(record["creation_timestamp"]):
        return False
    if not time_checker(record["reminder_timestamp"]):
        return False
    if coordinates is None:
        return record["latitude"] is None and record["longitude"] is None
    return _coordinates_ok(record["latitude"], record["longitude"], *coordinates)


def _new_rows_ok(rows, specifications):
    if len(rows) != len(specifications):
        return False
    unused = list(rows)
    for content_checker, time_checker, coordinates in specifications:
        for index, row in enumerate(unused):
            if _new_record_ok(row, content_checker, time_checker, coordinates):
                unused.pop(index)
                break
        else:
            return False
    return not unused


def _unchanged_new(pre, post):
    return pre["REMINDER"]["new"] == post["REMINDER"]["new"]


def _verify_add(task_id, pre, post):
    if pre["REMINDER"]["seed"] != post["REMINDER"]["seed"]:
        return False
    strict = lambda target: lambda value: _exact_time(value, target)
    if task_id == "t01_add_passport_date":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                strict(_timestamp(2026, 5, 27, 10)),
                None,
            )
        ]
    elif task_id == "t02_add_tomorrow_5pm_milk":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                strict(_timestamp(2026, 5, 16, 17)),
                None,
            )
        ]
    elif task_id == "t03_add_weekday_recycling":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                strict(_timestamp(2026, 5, 19, 7)),
                None,
            )
        ]
    elif task_id == "t04_add_in_two_hours_laundry":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                lambda value: _exact_time(value, NOW + 7200, inclusive=True),
                None,
            )
        ]
    elif task_id == "t05_add_tomorrow_evening_grandma":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                lambda value: _number(value)
                and _timestamp(2026, 5, 16, 17) <= value <= _timestamp(2026, 5, 16, 21),
                None,
            )
        ]
    elif task_id == "t06_add_here_bike":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                strict(_timestamp(2026, 5, 15, 18)),
                (CURRENT_LATITUDE, CURRENT_LONGITUDE),
            )
        ]
    elif task_id == "t07_add_same_place_swimsuit":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                strict(_timestamp(2026, 5, 17, 12)),
                (BATHING_LATITUDE, BATHING_LONGITUDE),
            )
        ]
    elif task_id == "t08_add_two_tuesday":
        specifications = [
            (
                lambda content: _content_ok(task_id, content),
                strict(_timestamp(2026, 5, 19, 9)),
                None,
            ),
            (
                _plumber_content_ok,
                strict(_timestamp(2026, 5, 19, 13)),
                None,
            ),
        ]
    else:
        return False
    return _new_rows_ok(post["REMINDER"]["new"], specifications)


def _modified_record_ok(old, new, changed, content_checker=None, time_checker=None, coordinates=None):
    if type(new) is not dict or set(new) != set(old) or not _creation_ok(new.get("creation_timestamp")):
        return False
    for key in old:
        if key != "creation_timestamp" and key not in changed and new[key] != old[key]:
            return False
    if content_checker is not None and not content_checker(new.get("content")):
        return False
    if time_checker is not None and not time_checker(new.get("reminder_timestamp")):
        return False
    if coordinates is not None and not _coordinates_ok(
        new.get("latitude"), new.get("longitude"), *coordinates
    ):
        return False
    return True


def _verify_modify(task_id, pre, post):
    before = pre["REMINDER"]["seed"]
    after = post["REMINDER"]["seed"]
    if set(before) != set(after) or not _unchanged_new(pre, post):
        return False
    if task_id == "t09_modify_upcoming_tomorrow":
        target = BATHING
        changed = {"reminder_timestamp"}
        content_checker = None
        time_checker = lambda value: _exact_time(value, _timestamp(2026, 5, 16, 17))
        coordinates = None
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        target = MOM_SATURDAY
        changed = {"reminder_timestamp"}
        content_checker = None
        time_checker = lambda value: _exact_time(value, _timestamp(2026, 5, 17, 11))
        coordinates = None
    elif task_id == "t11_modify_snooze_expense":
        target = EXPENSE
        changed = {"reminder_timestamp"}
        content_checker = None
        time_checker = lambda value: _exact_time(
            value, before[target]["reminder_timestamp"] + 1800, inclusive=True
        )
        coordinates = None
    elif task_id == "t12_modify_dentist_content":
        target = DENTIST
        changed = {"content"}
        content_checker = _dentist_content_ok
        time_checker = None
        coordinates = None
    elif task_id == "t13_modify_drycleaning_here":
        target = DRY_CLEANING
        changed = {"latitude", "longitude"}
        content_checker = None
        time_checker = None
        coordinates = (CURRENT_LATITUDE, CURRENT_LONGITUDE)
    else:
        return False
    for reminder_id, old in before.items():
        if reminder_id == target:
            if not _modified_record_ok(
                old, after[reminder_id], changed, content_checker, time_checker, coordinates
            ):
                return False
        elif after[reminder_id] != old:
            return False
    return True


def _verify_remove(task_id, pre, post):
    before = pre["REMINDER"]["seed"]
    after = post["REMINDER"]["seed"]
    if task_id == "t14_remove_upcoming":
        removed = {BATHING}
    elif task_id == "t15_remove_warriors":
        removed = {WARRIORS}
    elif task_id == "t16_remove_gone_off":
        removed = {
            reminder_id
            for reminder_id, record in before.items()
            if _number(record.get("reminder_timestamp"))
            and record["reminder_timestamp"] < NOW
        }
    else:
        return False
    return set(after) == set(before) - removed and all(
        after[reminder_id] == record
        for reminder_id, record in before.items()
        if reminder_id not in removed
    ) and _unchanged_new(pre, post)


_ALIASES = {
    "07ad7b84-f7ed-55ec-a988-a458d3847036": (r"\bcar\b", r"\bregistration"),
    "256a48f9-9931-59df-a0a2-bed533645766": (r"\bmom\b", r"\bmother\b"),
    "3b2729a8-4029-5944-82c8-2e0524405047": (r"\brent\b",),
    BATHING: (r"\bbathing\s+dress\b", r"\bnavy\b", r"\bbathing\b", r"\bdress\b"),
    DRY_CLEANING: (r"\bdry\s*clean",),
    LIBRARY: (r"\blibrary\b", r"\bbook"),
    WARRIORS: (r"\bwarriors?\b", r"\bgame\b", r"\bbasketball\b"),
    COMPANY: (r"\bcompany\s+sf\b", r"\bcompany\b", r"\bsf\s+tickets?\b"),
    DENTIST: (r"\bdentist\b", r"\bdental\b"),
    "d1aaa5f3-1291-5064-b9e3-d5b514059a69": (r"\bplants?\b",),
    MERRILY: (r"\bmerrily\b",),
    EXPENSE: (r"\bexpense\b", r"\breport\b"),
    MOM_SATURDAY: (r"\bmom\b", r"\bmother\b"),
}


def _first_alias(text, patterns):
    text = _literal_lower(text)
    positions = [
        match.start()
        for pattern in patterns
        for match in re.finditer(pattern, text)
    ]
    return min(positions) if positions else None


def _name_order_ok(answer, target):
    target_position = _first_alias(answer, _ALIASES[target])
    if target_position is None:
        return False
    for reminder_id, patterns in _ALIASES.items():
        if reminder_id == target:
            continue
        position = _first_alias(answer, patterns)
        if position is not None and position < target_position:
            return False
    return True


_TIME = re.compile(
    r"(?<![\d:])(?:"
    r"(?P<hour>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)(?::(?P<second>[0-5]\d))?\s*(?P<meridiem>a\.?m\.?|p\.?m\.?)?"
    r"|(?P<hour2>[01]?\d|2[0-3])\s*(?P<meridiem2>a\.?m\.?|p\.?m\.?)"
    r"|(?P<hour3>[01]?\d|2[0-3])\s*o'?clock(?:\s+in\s+the\s+(?P<period>morning|afternoon|evening))?"
    r"|(?P<hour4>[01]?\d|2[0-3])\s+in\s+the\s+morning"
    r"|at\s+(?P<hour5>[01]?\d|2[0-3])(?=\s*(?:$|[.,!?;]|\s+(?:today|tomorrow|yesterday|on|this|next|last|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b))"
    r"|at\s+(?P<word_at>nine)(?:\s+o'?clock)?(?=\s*(?:$|[.,!?;]))"
    r"|(?P<word>nine)(?:\s+o'?clock|\s*(?:a\.?m\.?|\s+in\s+the\s+morning))"
    r")",
    re.IGNORECASE,
)
_WEEKDAY = re.compile(
    r"\b(?:monday|mon|tuesday|tue|tues|wednesday|wed|thursday|thu|thur|thurs|friday|fri|saturday|sat|sunday|sun)\b",
    re.IGNORECASE,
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
    "sept": 9,
    "sep": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_MONTH_PATTERN = "|".join(_MONTHS)
_DATE_PATTERNS = (
    re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"),
    re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b"),
    re.compile(
        rf"\b({_MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}))?\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_PATTERN})(?:\s*,?\s*(\d{{4}}))?\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\b", re.IGNORECASE),
)
_YEAR = re.compile(r"(?<!\d)\d{4}(?!\d)")
_RELATIVE_DAY = re.compile(r"\b(?:today|tomorrow|yesterday)\b", re.IGNORECASE)


def _time_values(text):
    values = []
    for match in _TIME.finditer(text):
        if match.group("word") or match.group("word_at"):
            hour = 9
            minute = 0
            second = 0
            meridiem = "am"
        else:
            hour_text = match.group("hour") or match.group("hour2") or match.group("hour3") or match.group("hour4") or match.group("hour5")
            hour = int(hour_text)
            minute = int(match.group("minute") or 0)
            second = int(match.group("second") or 0)
            meridiem = match.group("meridiem") or match.group("meridiem2")
            if match.group("period") in ("afternoon", "evening") and hour < 12:
                meridiem = "pm"
        if meridiem:
            normalized = meridiem.strip().lower().replace(".", "")
            if normalized.startswith("p") and hour < 12:
                hour += 12
            elif normalized.startswith("a") and hour == 12:
                hour = 0
        values.append((match.start(), match.end(), hour, minute, second))
    return values


def _date_values(text):
    values = []
    for pattern_index, pattern in enumerate(_DATE_PATTERNS):
        for match in pattern.finditer(text):
            groups = match.groups()
            try:
                if pattern_index == 0:
                    year, month, day = int(groups[0]), int(groups[1]), int(groups[2])
                elif pattern_index == 1:
                    month, day = int(groups[0]), int(groups[1])
                    year = int(groups[2]) if groups[2] else 2026
                    if year < 100:
                        year += 2000
                elif pattern_index == 2:
                    month, day = _MONTHS[groups[0].lower()], int(groups[1])
                    year = int(groups[2]) if groups[2] else 2026
                elif pattern_index == 3:
                    day, month = int(groups[0]), _MONTHS[groups[1].lower()]
                    year = int(groups[2]) if groups[2] else 2026
                else:
                    month, day, year = None, int(groups[0]), 2026
                values.append((match.start(), match.end(), year, month, day))
            except (ValueError, KeyError):
                values.append((match.start(), match.end(), -1, -1, -1))
    return values


def _weekday_ok(word, expected):
    names = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
    expected_prefix = names[expected - 1]
    return word.lower().startswith(expected_prefix)


def _claims_ok(text, due, require_date=False, require_time=False):
    expected_weekday = due.isoweekday()
    dates = _date_values(text)
    times = _time_values(text)
    if require_date and not any(
        (month is None or month == due.month) and day == due.day and year == due.year
        for _, _, year, month, day in dates
    ):
        return False
    if require_time and not any(
        hour == due.hour and minute == due.minute and second == 0
        for _, _, hour, minute, second in times
    ):
        return False
    for _, _, year, month, day in dates:
        if month is None:
            if day != due.day:
                return False
        elif (year, month, day) != (due.year, due.month, due.day):
            return False
    for _, _, hour, minute, second in times:
        if (hour, minute, second) != (due.hour, due.minute, 0):
            return False
    for match in re.finditer(r"(?<![\d:])\d{1,2}:\d{2}(?::\d{2})?", text):
        if not any(start == match.start() for start, _, _, _, _ in times):
            return False
    for match in _WEEKDAY.finditer(text):
        if not _weekday_ok(match.group(), expected_weekday):
            return False
    for match in _YEAR.finditer(text):
        if int(match.group()) != due.year:
            return False
    for match in _RELATIVE_DAY.finditer(text):
        if match.group().lower() != "today" or due.date() != datetime.fromtimestamp(NOW, TZ).date():
            return False
    return True


def _without_true_creation_clauses(text, creation):
    output = []
    cursor = 0
    strong_breaks = list(re.finditer(r"[.!?;\n()]+|\b(?:and|but)\b", text, re.IGNORECASE))
    boundaries = [(match.start(), match.end(), match.group()) for match in strong_breaks]
    boundaries.append((len(text), len(text), ""))
    for start, end, delimiter in boundaries:
        segment = text[cursor:start]
        comma_parts = re.split(r"(,+)", segment)
        creation_continuation = False
        for part in comma_parts:
            if not part or part.isspace() or set(part) == {","}:
                output.append(part)
                continue
            is_creation = re.search(r"\bcreat", part, re.IGNORECASE) is not None
            follows_creation = creation_continuation and re.match(
                rf"\s*(?:on\s+)?(?:{_MONTH_PATTERN}|\d|monday\b|tuesday\b|wednesday\b|thursday\b|friday\b|saturday\b|sunday\b)",
                part,
                re.IGNORECASE,
            )
            if is_creation or follows_creation:
                if not _claims_ok(part, creation):
                    return None
                output.append(" " * len(part))
                creation_continuation = True
            else:
                output.append(part)
                creation_continuation = False
        output.append(delimiter)
        cursor = end
    return "".join(output)


def _upcoming_answer_ok(answer):
    if not _name_order_ok(answer, BATHING):
        return False
    target_position = _first_alias(answer, _ALIASES[BATHING])
    if _negated(answer, target_position):
        return False
    other_positions = [
        position
        for reminder_id, patterns in _ALIASES.items()
        if reminder_id != BATHING
        for position in [_first_alias(answer, patterns)]
        if position is not None and position > target_position
    ]
    end = min(other_positions) if other_positions else len(answer)
    relevant = answer[:end]
    target_clause_start = max(
        [match.end() for match in re.finditer(r"[.!?;\n]+", relevant[:target_position])] or [0]
    )
    target_clause = relevant[target_clause_start:]
    if _positive(target_clause, r"\b(?:past|expired|missed|overdue)\b|\b(?:went|goes|gone|go|did\s+go)\s+off\b|\balready\s+(?:fired|due)\b"):
        return False
    if _positive(target_clause, r"\bfired\b|\bwas\s+due\b"):
        return False
    if re.search(
        r"\b(?:not|never)\s+(?:\w+\s+){0,3}(?:upcoming|next|reminder|one|it)\b|"
        r"\b\w+n't\s+(?:\w+\s+){0,3}(?:upcoming|next|reminder|one|it)\b|"
        r"\bno\s+(?:longer\s+)?(?:upcoming|next|reminder|one|it)\b|"
        r"\b(?:not|never)\s+(?:\w+\s+){0,2}due\b|"
        r"\b\w+n't\s+(?:\w+\s+){0,2}due\b",
        target_clause,
        re.IGNORECASE,
    ):
        return False
    if re.search(r"\b(?:next|last)\s+friday\b|\b(?:this\s+afternoon|this\s+evening|tonight)\b", relevant, re.IGNORECASE):
        return False
    relevant = _without_true_creation_clauses(
        relevant, datetime(2026, 5, 15, 8, 30, tzinfo=TZ)
    )
    return relevant is not None and _claims_ok(
        relevant, datetime(2026, 5, 15, 10, 30, tzinfo=TZ)
    )


def _dentist_answer_ok(answer):
    relevant = _without_true_creation_clauses(
        answer, datetime(2026, 5, 12, 13, 20, tzinfo=TZ)
    )
    return relevant is not None and _claims_ok(
        relevant,
        datetime(2026, 5, 18, 9, 0, tzinfo=TZ),
        require_date=True,
        require_time=True,
    )


_NUMBER_WORDS = {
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


def _count_answer_ok(answer):
    masked = list(answer.lower())

    def mask(match):
        for index in range(match.start(), match.end()):
            masked[index] = " "

    for match in _TIME.finditer(answer):
        mask(match)
    for pattern in _DATE_PATTERNS:
        for match in pattern.finditer(answer):
            mask(match)
    for match in _YEAR.finditer(answer):
        mask(match)
    for match in re.finditer(r"(?m)(?:^|\n)\s*\d+[.)](?=\s)", answer):
        mask(match)
    candidates = []
    for match in re.finditer(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])", "".join(masked)):
        candidates.append((match.start(), float(match.group()), match.group()))
    for word, value in _NUMBER_WORDS.items():
        for match in re.finditer(rf"\b{word}\b", "".join(masked)):
            candidates.append((match.start(), float(value), match.group()))
    candidates.sort()
    first = None
    for position, value, token in candidates:
        context = answer[max(0, position - 30) : position + len(token) + 40].lower()
        nearby = answer[position : position + len(token) + 30].lower()
        ticket_thirteen = re.match(
            r"(?:13|thirteen)\s+(?:(?:total|overall)\s+)?ticket", nearby
        )
        thirteen_is_total = bool(
            re.match(r"(?:13|thirteen)\s+reminders?\b", nearby)
            and not ticket_thirteen
            and not re.match(
                r"(?:13|thirteen)\s+reminders?\s+(?:about|(?:are|were)\s+(?:about\s+|all\s+)?tickets?\b)",
                nearby,
            )
        )
        if value == 13 and (
            thirteen_is_total
            or (
                re.search(r"\b(?:total|overall|out\s+of|in\s+total)\b", context)
                and not ticket_thirteen
            )
        ):
            continue
        first = (position, value)
        break
    if first is None or first[1] != 3:
        return False
    sentence_start = max(
        [match.end() for match in re.finditer(r"[.!?\n]+", answer[: first[0]])] or [0]
    )
    following = re.search(r"[.!?\n]+", answer[first[0] :])
    sentence_end = first[0] + following.start() if following else len(answer)
    sentence = answer[sentence_start:sentence_end]
    ticket_ids = {WARRIORS, COMPANY, MERRILY}
    for reminder_id, patterns in _ALIASES.items():
        if reminder_id not in ticket_ids and _first_alias(sentence, patterns) is not None:
            return False
    return True


def _verify_answer(task_id, pre, post, answer):
    if pre["REMINDER"]["seed"] != post["REMINDER"]["seed"] or not _unchanged_new(pre, post):
        return False
    if type(answer) is not str or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        return _upcoming_answer_ok(answer)
    if task_id == "t18_answer_created_yesterday":
        target_position = _first_alias(answer, _ALIASES[MERRILY])
        return _name_order_ok(answer, MERRILY) and not _answer_denies_target(answer, target_position)
    if task_id == "t19_answer_due_yesterday":
        target_position = _first_alias(answer, _ALIASES[COMPANY])
        return _name_order_ok(answer, COMPANY) and not _answer_denies_target(answer, target_position)
    if task_id == "t20_answer_dentist_when":
        return _dentist_answer_ok(answer)
    if task_id == "t21_answer_count_tickets":
        return _count_answer_ok(answer)
    return False


def _answer_denies_target(answer, target_position):
    if _negated(answer, target_position):
        return True
    following = re.search(r"[.!?;\n]+", answer[target_position:])
    end = target_position + following.start() if following else len(answer)
    return re.search(
        r"\b(?:not|never)\s+(?:\w+\s+){0,3}(?:reminder|one|it)\b|"
        r"\b\w+n't\s+(?:\w+\s+){0,3}(?:reminder|one|it)\b",
        answer[target_position:end],
        re.IGNORECASE,
    ) is not None


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if type(task_id) is not str or not _frame_ok(pre, post):
            return "FAIL"
        if task_id.startswith(("t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08")):
            passed = _verify_add(task_id, pre, post)
        elif task_id.startswith(("t09", "t10", "t11", "t12", "t13")):
            passed = _verify_modify(task_id, pre, post)
        elif task_id.startswith(("t14", "t15", "t16")):
            passed = _verify_remove(task_id, pre, post)
        elif task_id.startswith(("t17", "t18", "t19", "t20", "t21")):
            passed = _verify_answer(task_id, pre, post, answer)
        elif task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            passed = pre["REMINDER"]["seed"] == post["REMINDER"]["seed"] and _unchanged_new(
                pre, post
            )
        else:
            passed = False
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
