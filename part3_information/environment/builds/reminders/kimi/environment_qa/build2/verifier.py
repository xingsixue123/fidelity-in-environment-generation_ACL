"""End-state and answer verifier for the 23 reminder tasks."""

from __future__ import annotations

import re


NOW = 1778862600.0
BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
MOM_SATURDAY = "fc00981c-b277-521a-87b8-99f7e61894f0"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
GONE_OFF = {
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e",
}
ROW_KEYS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
FLAGS = re.IGNORECASE | re.ASCII


def _same(first, second):
    if type(first) is not type(second):
        return False
    if isinstance(first, dict):
        return first.keys() == second.keys() and all(_same(first[key], second[key]) for key in first)
    if isinstance(first, list):
        return len(first) == len(second) and all(
            _same(first_value, second_value) for first_value, second_value in zip(first, second)
        )
    if isinstance(first, float) and first != first:
        return second != second
    return first == second


def _common(pre, post, targets=(), removed=(), new_count=0):
    if not isinstance(pre, dict) or not isinstance(post, dict) or pre.keys() != post.keys():
        return None
    if "REMINDER" not in pre:
        return None
    for key in pre:
        if key != "REMINDER" and not _same(pre[key], post[key]):
            return None
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if not isinstance(before, dict) or not isinstance(after, dict) or before.keys() != after.keys():
        return None
    if not _same(before.get("columns"), after.get("columns")):
        return None
    if not _same(before.get("id_anomalies"), after.get("id_anomalies")):
        return None
    seed_before = before.get("seed")
    seed_after = after.get("seed")
    if not isinstance(seed_before, dict) or not isinstance(seed_after, dict):
        return None
    expected_ids = set(seed_before) - set(removed)
    if set(seed_after) != expected_ids or not set(targets).issubset(seed_after):
        return None
    for reminder_id, record in seed_before.items():
        if reminder_id in expected_ids and reminder_id not in targets:
            if not _same(record, seed_after[reminder_id]):
                return None
    rows = after.get("new")
    if not isinstance(rows, list) or len(rows) != new_count:
        return None
    for row in rows:
        if not isinstance(row, dict) or set(row) != ROW_KEYS:
            return None
        if type(row["content"]) is not str:
            return None
        if type(row["creation_timestamp"]) is not float or row["creation_timestamp"] != NOW:
            return None
        if type(row["reminder_timestamp"]) is not float:
            return None
        for coordinate in ("latitude", "longitude"):
            if row[coordinate] is not None and type(row[coordinate]) is not float:
                return None
    return before, after, rows


def _negated_spans(text):
    negation = re.compile(
        r"\b(?:not|no|never|without|cannot|can't|won't|don't|doesn't|didn't|isn't|aren't|wasn't|weren't|"
        r"do\s+not|does\s+not|did\s+not|is\s+not|are\s+not|was\s+not|were\s+not|will\s+not)\b",
        FLAGS,
    )
    alternative_negation = re.compile(r"\b(?:instead\s+of|rather\s+than)\b", FLAGS)
    negation = re.compile(
        rf"(?:{negation.pattern})|(?:{alternative_negation.pattern})",
        FLAGS,
    )
    spans = []
    for match in negation.finditer(text):
        remainder = text[match.end():]
        if re.match(r"\s+only\b", remainder, FLAGS) or re.match(r"\s+forget(?:ting)?\b", remainder, FLAGS):
            continue
        ending = re.search(r"[.!?;,\n]|\b(?:but|however|instead)\b", remainder, FLAGS)
        end = match.end() + ending.start() if ending else len(text)
        spans.append((match.start(), end))
    return spans


def _positive(pattern, text):
    spans = _negated_spans(text)
    for match in re.finditer(pattern, text, FLAGS):
        if not any(start <= match.start() < end for start, end in spans):
            return match
    return None


def _only_negated(pattern, text):
    return _positive(pattern, text) is None


def _start(stem):
    return rf"(?<![A-Za-z0-9_]){stem}"


CALL = _start(r"(?:call|facetime|phone|telephone|ring)")
GRANDMA = _start(r"(?:grandma|grandmother|grand-ma|grans?(?![A-Za-z])|granny|nana)")
SWIMSUIT = _start(r"(?:swimsuit|swim\s+suit|bathing|swimwear)")
RETURN = rf"(?:{_start('return')}|{_start('take')}\b[^.!?;\n]{{0,60}}\bback\b|{_start('bring')}\b[^.!?;\n]{{0,60}}\bback\b)"
MILK = _start(r"milks?(?![A-Za-z])")
CHOCOLATE = _start(r"(?:chocolate|chocs?(?![A-Za-z]))")
MOM = _start(r"moms?(?![A-Za-z])")
BOOKS = _start(r"books?(?![A-Za-z])")

ERRAND_GROUPS = {
    "passport": _start("passport"),
    "milk": MILK,
    "recycling": _start("recycl"),
    "laundry": rf"(?:{_start('laundry')}|{_start('dryer')}|{_start('drier')})",
    "grandma": GRANDMA,
    "bike": _start(r"(?:bike|bicycle)"),
    "swimsuit": SWIMSUIT,
    "water_bill": rf"(?:{_start('water')}|{_start('bill')})",
    "plumber": _start("plumber"),
    "mom": MOM,
    "dentist": _start(r"(?:dentist|dental)"),
    "plants": _start("plants?"),
    "dry_cleaning": _start(r"dry\s+clean"),
    "warriors": rf"(?:{_start('warriors?')}|{_start('basketball')})",
    "company": _start(r"company\s+sf"),
    "merrily": _start("merrily"),
    "expense": _start("expense"),
    "library": rf"(?:{_start('library')}|{BOOKS})",
    "car": _start(r"car\s+registration"),
    "rent": _start("rent"),
}


def _content_matches(text, required, allowed_errands):
    if not all(_positive(pattern, text) for pattern in required):
        return False
    for name, pattern in ERRAND_GROUPS.items():
        if name not in allowed_errands and _positive(pattern, text):
            return False
    return True


ADD_RULES = {
    "t01_add_passport_date": (1779901200.0, False, [_start("renew"), _start("passport")], {"passport"}, None),
    "t02_add_tomorrow_5pm_milk": (1778976000.0, False, [CHOCOLATE, MILK], {"milk"}, None),
    "t03_add_weekday_recycling": (1779199200.0, False, [_start("recycl")], {"recycling"}, None),
    "t04_add_in_two_hours_laundry": (1778869800.0, True, [rf"(?:{_start('laundry')}|{_start('wash')})", _start(r"(?:dryer|drier)")], {"laundry"}, None),
    "t06_add_here_bike": (1778893200.0, False, [_start("lock"), _start(r"(?:bike|bicycle)")], {"bike"}, (37.334606, -122.009102)),
    "t07_add_same_place_swimsuit": (1779044400.0, False, [RETURN, SWIMSUIT], {"swimsuit"}, (37.3237926356735, -122.03961770355414)),
}


def _time_ok(value, target, inclusive=False):
    difference = abs(value - target)
    return difference <= 60.0 if inclusive else difference < 60.0


def _coordinates_ok(row, source):
    if source is None:
        return row["latitude"] is None and row["longitude"] is None
    if row["latitude"] is None or row["longitude"] is None:
        return False
    return abs(row["latitude"] - source[0]) <= 0.001 and abs(row["longitude"] - source[1]) <= 0.001


def _verify_add(task_id, pre, post):
    if task_id == "t05_add_tomorrow_evening_grandma":
        common = _common(pre, post, new_count=1)
        if common is None:
            return False
        row = common[2][0]
        return (
            1778976000.0 <= row["reminder_timestamp"] <= 1778990400.0
            and _content_matches(row["content"], [CALL, GRANDMA], {"grandma"})
            and _coordinates_ok(row, None)
        )
    if task_id == "t08_add_two_tuesday":
        common = _common(pre, post, new_count=2)
        if common is None:
            return False
        rows = common[2]
        water = [row for row in rows if _time_ok(row["reminder_timestamp"], 1779206400.0)
                 and _content_matches(row["content"], [_start("water"), _start("bill")], {"water_bill"})]
        plumber = [row for row in rows if _time_ok(row["reminder_timestamp"], 1779220800.0)
                   and _content_matches(row["content"], [CALL, _start("plumber")], {"plumber"})]
        return len(water) == 1 and len(plumber) == 1 and water[0] is not plumber[0] and all(
            _coordinates_ok(row, None) for row in rows
        )
    target, inclusive, required, allowed, location = ADD_RULES[task_id]
    common = _common(pre, post, new_count=1)
    if common is None:
        return False
    row = common[2][0]
    return (
        _time_ok(row["reminder_timestamp"], target, inclusive)
        and _content_matches(row["content"], required, allowed)
        and _coordinates_ok(row, location)
    )


def _modified_record(pre, post, reminder_id):
    record = post["REMINDER"]["seed"][reminder_id]
    original = pre["REMINDER"]["seed"][reminder_id]
    if not isinstance(record, dict) or set(record) != set(original):
        return None
    if type(record["creation_timestamp"]) is not float or record["creation_timestamp"] != NOW:
        return None
    if type(record["reminder_timestamp"]) is not float:
        return None
    for coordinate in ("latitude", "longitude"):
        if record[coordinate] is not None and type(record[coordinate]) is not float:
            return None
    return original, record


def _verify_modify(task_id, pre, post):
    target = {
        "t09_modify_upcoming_tomorrow": BATHING,
        "t10_modify_saturday_mom_to_sunday": MOM_SATURDAY,
        "t11_modify_snooze_expense": EXPENSE,
        "t12_modify_dentist_content": DENTIST,
        "t13_modify_drycleaning_here": DRY_CLEANING,
    }[task_id]
    common = _common(pre, post, targets={target})
    if common is None:
        return False
    pair = _modified_record(pre, post, target)
    if pair is None:
        return False
    original, record = pair
    if task_id == "t09_modify_upcoming_tomorrow":
        return (
            _time_ok(record["reminder_timestamp"], 1778976000.0)
            and all(_same(record[key], original[key]) for key in ("content", "latitude", "longitude"))
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return (
            _time_ok(record["reminder_timestamp"], 1779040800.0)
            and all(_same(record[key], original[key]) for key in ("content", "latitude", "longitude"))
        )
    if task_id == "t11_modify_snooze_expense":
        return (
            _time_ok(record["reminder_timestamp"], original["reminder_timestamp"] + 1800.0, True)
            and all(_same(record[key], original[key]) for key in ("content", "latitude", "longitude"))
        )
    if task_id == "t12_modify_dentist_content":
        content = record["content"]
        return (
            type(content) is str
            and _content_matches(content, [_start(r"(?:dentist|dental)"), _start("crown")], {"dentist"})
            and _only_negated(_start("reschedul"), content)
            and _only_negated(_start("cleaning"), content)
            and all(_same(record[key], original[key]) for key in ("reminder_timestamp", "latitude", "longitude"))
        )
    return (
        all(_same(record[key], original[key]) for key in ("content", "reminder_timestamp"))
        and _coordinates_ok(record, (37.334606, -122.009102))
    )


def _verify_remove(task_id, pre, post):
    removed = {WARRIORS} if task_id == "t15_remove_warriors" else GONE_OFF if task_id == "t16_remove_gone_off" else {BATHING}
    return _common(pre, post, removed=removed) is not None


OTHER_REMINDERS = {
    "merrily": _start("merrily"),
    "warriors": rf"(?:{_start('warriors?')}|{_start('basketball')}|{_start('game')})",
    "library": rf"(?:{_start('library')}|{BOOKS})",
    "company": rf"(?:{_start('company')}|{_start('sf')}\s+{_start('tickets?')})",
    "dentist": _start(r"(?:dentist|dental)"),
    "mom": MOM,
    "plants": _start("plants?"),
    "dry_cleaning": _start(r"dry\s+clean"),
    "expense": _start("expense"),
    "rent": _start("rent"),
    "car": _start(r"car\s+registration"),
}


def _ordered_answer(answer, correct_pattern, correct_name):
    correct = _positive(correct_pattern, answer)
    if correct is None:
        return False
    spans = _negated_spans(answer)
    for match in re.finditer(correct_pattern, answer, FLAGS):
        if any(start <= match.start() < end for start, end in spans):
            return False
    for name, pattern in OTHER_REMINDERS.items():
        if name == correct_name:
            continue
        other = re.search(pattern, answer, FLAGS)
        if other and other.start() < correct.start():
            return False
    return True


CLOCK = re.compile(
    r"(?<![A-Za-z0-9])(?:(?P<hour>[01]?\d|2[0-3]):(?P<minute>[0-5]\d)\s*(?P<meridiem>a\.?m\.?|p\.?m\.?)?|"
    r"(?P<meridiem_hour>[01]?\d)\s*(?P<only_meridiem>a\.?m\.?|p\.?m\.?))(?![A-Za-z0-9])",
    FLAGS,
)
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
MONTH_DATE = re.compile(rf"\b(?P<month>{MONTHS})\s+(?:the\s+)?(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\b", FLAGS)
REVERSE_MONTH_DATE = re.compile(rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<month>{MONTHS})\b", FLAGS)
NUMERIC_DATE = re.compile(r"(?<!\d)(?P<first>\d{1,4})(?P<separator>[-/])(?P<second>\d{1,2})(?:(?P=separator)(?P<third>\d{1,4}))?(?!\d)")
WEEKDAY = re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", FLAGS)
YEAR = re.compile(r"(?<![\d:/-])(?:19|20|21)\d{2}(?![\d:/-])", FLAGS)
ORDINAL = re.compile(r"(?<![\d:/-])(?:the\s+)?(?P<day>\d{1,2})(?:st|nd|rd|th)\b", FLAGS)
RELATIVE_DAY = re.compile(r"\b(?:today|tonight|tomorrow|yesterday)\b", FLAGS)


def _month_number(month):
    month = month.lower()
    names = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
    abbreviations = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
    if month == "sept":
        return 9
    if month in names:
        return names.index(month) + 1
    return abbreviations.index(month) + 1


def _clock_value(match):
    if match.group("meridiem_hour") is not None:
        hour = int(match.group("meridiem_hour"))
        minute = 0
        meridiem = match.group("only_meridiem")
    else:
        hour = int(match.group("hour"))
        minute = int(match.group("minute"))
        meridiem = match.group("meridiem")
    if meridiem:
        is_pm = meridiem.lower().startswith("p")
        if hour == 12:
            hour = 0
        if is_pm:
            hour += 12
    return hour, minute


def _numeric_date_value(match):
    first = int(match.group("first"))
    second = int(match.group("second"))
    third = match.group("third")
    if first > 31:
        year, month, day = first, second, int(third) if third else None
    else:
        month, day = first, second
        year = int(third) if third else 2026
    return year, month, day


def _temporals_match(text, expected, allow_relative=False):
    year, month, day, weekday, hour, minute = expected
    for match in WEEKDAY.finditer(text):
        if match.group(0).lower() != weekday:
            return False
    for pattern in (MONTH_DATE, REVERSE_MONTH_DATE):
        for match in pattern.finditer(text):
            if _month_number(match.group("month")) != month or int(match.group("day")) != day:
                return False
    for match in NUMERIC_DATE.finditer(text):
        if _numeric_date_value(match) != (year, month, day):
            return False
    for match in YEAR.finditer(text):
        if int(match.group(0)) != year:
            return False
    month_date_spans = [(match.start(), match.end()) for pattern in (MONTH_DATE, REVERSE_MONTH_DATE) for match in pattern.finditer(text)]
    for match in ORDINAL.finditer(text):
        if any(start <= match.start() < end for start, end in month_date_spans):
            continue
        if int(match.group("day")) != day:
            return False
    clocks = list(CLOCK.finditer(text))
    for match in clocks:
        if _clock_value(match) != (hour, minute):
            return False
    for match in re.finditer(r"\b\d{1,2}:\d{2}:(?P<second>\d{2})\b", text, FLAGS):
        if int(match.group("second")) != 0:
            return False
    for match in RELATIVE_DAY.finditer(text):
        if not allow_relative or match.group(0).lower() != "today":
            return False
    return True


def _without_true_creation_clauses(answer, creation_expected, allow_relative=False):
    sentences = re.split(r"(?<=[.!?;\n])", answer)
    retained = []
    for sentence in sentences:
        if not re.search(r"\bcreat", sentence, FLAGS):
            retained.append(sentence)
            continue
        due = re.search(r"\b(?:due|scheduled)\b", sentence, FLAGS)
        creation_part = sentence[:due.start()] if due else sentence
        due_part = sentence[due.start():] if due else ""
        if _positive(r"\bcreat\w*", creation_part) and _temporals_match(creation_part, creation_expected, allow_relative):
            retained.append(due_part)
        else:
            retained.append(sentence)
    text = " ".join(retained)
    creation = re.search(r"\bcreat\w*", text, FLAGS)
    if creation:
        left_candidates = [text.rfind(mark, 0, creation.start()) for mark in (",", "(")]
        left = max(left_candidates)
        if left >= 0:
            closing_parenthesis = text.find(")", creation.end()) if text[left] == "(" else -1
            right = closing_parenthesis if closing_parenthesis >= 0 else len(text)
            clause = text[left + 1:right]
            if _positive(r"\bcreat\w*", clause) and _temporals_match(clause, creation_expected, allow_relative):
                text = text[:left] + ("(" if text[left] == "(" and right < len(text) and text[right] == ")" else "") + text[right + 1 if right < len(text) else right:]
    return text


def _verify_temporal_answer(answer, expected, creation_expected, require_day, require_time, allow_relative=False):
    text = _without_true_creation_clauses(answer, creation_expected, allow_relative)
    if not _temporals_match(text, expected, allow_relative):
        return False
    if require_time and not list(CLOCK.finditer(text)):
        return False
    if require_day:
        has_month_date = any(
            _month_number(match.group("month")) == expected[1] and int(match.group("day")) == expected[2]
            for pattern in (MONTH_DATE, REVERSE_MONTH_DATE) for match in pattern.finditer(text)
        )
        has_numeric = any(_numeric_date_value(match) == expected[:3] for match in NUMERIC_DATE.finditer(text))
        has_ordinal = any(int(match.group("day")) == expected[2] for match in ORDINAL.finditer(text))
        if not (has_month_date or has_numeric or has_ordinal):
            return False
    return True


def _verify_answer(task_id, answer):
    if type(answer) is not str or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        correct = "(?:" + _start(r"bathing\s+dress") + "|" + _start("navy") + "|" + _start("dress") + ")"
        if not _ordered_answer(answer, correct, "bathing"):
            return False
        for clause in re.split(r"[.!?;\n]", answer):
            if _positive(correct, clause) and _positive(r"(?:already|gone\s+off|expired|past|fired)", clause):
                return False
        due = (2026, 5, 15, "friday", 10, 30)
        creation = (2026, 5, 15, "friday", 8, 30)
        return _verify_temporal_answer(answer, due, creation, False, False, True)
    if task_id == "t18_answer_created_yesterday":
        return _ordered_answer(answer, _start("merrily"), "merrily")
    if task_id == "t19_answer_due_yesterday":
        return _ordered_answer(answer, rf"(?:{_start('company')}|{_start('sf')}\s+{_start('tickets?')})", "company")
    if task_id == "t20_answer_dentist_when":
        due = (2026, 5, 18, "monday", 9, 0)
        creation = (2026, 5, 12, "tuesday", 13, 20)
        return _verify_temporal_answer(answer, due, creation, True, True)
    if task_id == "t21_answer_count_tickets":
        return _verify_ticket_count(answer)
    return False


NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13,
}


def _verify_ticket_count(answer):
    masked = answer
    exclusion_patterns = [
        CLOCK, MONTH_DATE, REVERSE_MONTH_DATE, NUMERIC_DATE, ORDINAL,
        re.compile(r"\b(?:out\s+of|among|from|total\s+of)\s+(?:13|thirteen)\s+(?:total\s+)?reminders?\b", FLAGS),
        re.compile(r"\b(?:13|thirteen)\s+total\s+reminders?\b", FLAGS),
        re.compile(r"\b(?:13|thirteen)\s+reminders?\s+in\s+total\b", FLAGS),
        re.compile(r"\bof\s+(?:my\s+)?(?:13|thirteen)\s+reminders?\b", FLAGS),
        re.compile(r"(?:^|\n)\s*(?:\d{1,2}|[01]?\d)(?:[.)])(?=\s)", FLAGS),
    ]
    for pattern in exclusion_patterns:
        masked = pattern.sub(lambda match: " " * len(match.group(0)), masked)
    number = re.compile(r"(?<![A-Za-z0-9])(?P<digit>\d{1,2})(?![A-Za-z0-9])|\b(?P<word>zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen)\b", FLAGS)
    first = number.search(masked)
    if first is None:
        named = {name for name in ("merrily", "warriors", "company") if _positive(OTHER_REMINDERS[name], answer)}
        if any(
            name not in ("merrily", "warriors", "company") and re.search(pattern, answer, FLAGS)
            for name, pattern in OTHER_REMINDERS.items()
        ):
            return False
        return bool(named) and named == {"merrily", "warriors", "company"}
    count = int(first.group("digit")) if first.group("digit") is not None else NUMBER_WORDS[first.group("word").lower()]
    if count != 3:
        return False
    sentence_end = re.search(r"[.!?;\n]", masked[first.end():])
    end = first.end() + sentence_end.start() if sentence_end else len(masked)
    count_sentence = masked[:end]
    sentence_start = max(masked.rfind(mark, 0, first.start()) for mark in (".", "!", "?", ";", "\n"))
    count_sentence = masked[sentence_start + 1:end]
    for name, pattern in OTHER_REMINDERS.items():
        if name not in ("merrily", "warriors", "company") and re.search(pattern, count_sentence, FLAGS):
            return False
    named = {name for name in ("merrily", "warriors", "company") if _positive(OTHER_REMINDERS[name], count_sentence)}
    illustrative = re.search(r"\b(?:including|for\s+example|such\s+as)\b", count_sentence, FLAGS)
    if ":" in count_sentence and len(named) >= 2 and not illustrative and named != {"merrily", "warriors", "company"}:
        return False
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id in ADD_RULES or task_id in ("t05_add_tomorrow_evening_grandma", "t08_add_two_tuesday"):
            passed = _verify_add(task_id, pre, post)
        elif task_id in {
            "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
            "t11_modify_snooze_expense", "t12_modify_dentist_content", "t13_modify_drycleaning_here",
        }:
            passed = _verify_modify(task_id, pre, post)
        elif task_id in {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}:
            passed = _verify_remove(task_id, pre, post)
        elif task_id in {
            "t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
            "t20_answer_dentist_when", "t21_answer_count_tickets",
        }:
            passed = _same(pre, post) and _verify_answer(task_id, answer)
        elif task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
            passed = _same(pre, post)
        else:
            passed = False
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
