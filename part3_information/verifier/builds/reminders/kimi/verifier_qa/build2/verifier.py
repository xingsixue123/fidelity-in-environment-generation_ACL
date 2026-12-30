import math
import re


NOW = 1778862600.0
CURRENT_LOCATION = (37.334606, -122.009102)
BATHING_LOCATION = (37.3237926356735, -122.03961770355414)

BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
SATURDAY_MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"

STATED = "stated"
DURATION = "duration"
RANGE = "range"


def _lower(value):
    return "".join(chr(ord(char) + 32) if "A" <= char <= "Z" else char for char in value)


def _word_regex(word):
    return r"(?<![a-z0-9_])" + re.escape(word).replace(r"\ ", r"\s+")


def _occurrences(text, words):
    if isinstance(words, str):
        words = (words,)
    pattern = "|".join(_word_regex(word) for word in words)
    return list(re.finditer(pattern, text))


def _clause_prefix(text, position):
    prefix = text[:position]
    boundaries = list(re.finditer(r"[.!?;,\n\r]+|\b(?:but|however|although|though|whereas)\b", prefix))
    if boundaries:
        prefix = prefix[boundaries[-1].end():]
    prefix = re.sub(
        r"\b(?:do\s+not|don't|dont|never|avoid|without)\s+(?:let\s+me\s+)?forget\b",
        "",
        prefix,
    )
    return re.sub(r"\bnot\s+(?:only|just)\b", "", prefix)


def _is_negated(text, position):
    prefix = _clause_prefix(text, position)
    return bool(re.search(
        r"(?<![a-z])(?:no|not|never|neither|nor|don't|dont|do\s+not|doesn't|doesnt|"
        r"does\s+not|didn't|didnt|did\s+not|isn't|isnt|is\s+not|wasn't|wasnt|was\s+not|"
        r"hasn't|hasnt|has\s+not|haven't|havent|have\s+not|cannot|can't|cant|won't|wont|will\s+not|"
        r"without|instead\s+of|avoid|skip|stop)(?![a-z])",
        prefix,
    ))


def _has_positive(text, words):
    return any(not _is_negated(text, match.start()) for match in _occurrences(text, words))


def _only_negated(text, words):
    matches = _occurrences(text, words)
    return all(_is_negated(text, match.start()) for match in matches)


def _renew_passport(text):
    return _has_positive(text, "renew") and _has_positive(text, "passport")


def _chocolate_milk(text):
    return _has_positive(text, "choc") and _has_positive(text, "milk")


def _recycling(text):
    return _has_positive(text, "recycling")


def _laundry(text):
    return _has_positive(text, ("laundry", "wash")) and _has_positive(text, ("dryer", "drier"))


def _grandma(text):
    call = ("call", "facetime", "phone", "telephone", "ring")
    grandma = ("grandma", "grandmother", "grand-ma", "gran", "granny", "nana")
    return _has_positive(text, call) and _has_positive(text, grandma)


def _bike(text):
    return _has_positive(text, "lock") and _has_positive(text, ("bike", "bicycle"))


def _swimsuit(text):
    returned = _has_positive(text, "return")
    if not returned:
        take_back = _has_positive(text, ("take", "bring")) and _has_positive(text, "back")
        returned = take_back
    swimwear = ("swimsuit", "swim suit", "swimwear", "bathing")
    return returned and _has_positive(text, swimwear)


def _water_bill(text):
    return _has_positive(text, "water") and _has_positive(text, "bill")


def _plumber(text):
    call = ("call", "facetime", "phone", "telephone", "ring")
    return _has_positive(text, call) and _has_positive(text, "plumber")


def _dentist_crown(text):
    if not _has_positive(text, ("dentist", "dental")) or not _has_positive(text, "crown"):
        return False
    return _only_negated(text, "reschedule") and _only_negated(text, "cleaning")


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _time_matches(value, specification):
    if not _number(value):
        return False
    kind = specification[0]
    if kind == STATED:
        return abs(value - specification[1]) < 60.0
    if kind == DURATION:
        return abs(value - specification[1]) <= 60.0
    if kind == RANGE:
        return specification[1] <= value <= specification[2]
    return False


def _coordinate_matches(value, expected):
    if expected is None:
        return value is None
    return _number(value) and abs(value - expected) <= 0.001000000001


def _field_matches(value, expected):
    if callable(expected):
        return expected(value)
    return value == expected


def _new_row_matches(row, specification):
    if not isinstance(row, dict):
        return False
    required = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
    if set(row) != required or not isinstance(row["content"], str):
        return False
    if not _number(row["creation_timestamp"]) or row["creation_timestamp"] != NOW:
        return False
    if not _time_matches(row["reminder_timestamp"], specification["time"]):
        return False
    if not specification["content"](_lower(row["content"])):
        return False
    location = specification.get("location")
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return (
        _coordinate_matches(row["latitude"], location[0])
        and _coordinate_matches(row["longitude"], location[1])
    )


def _modified_row_matches(row, original, changes):
    if not isinstance(row, dict) or not isinstance(original, dict) or set(row) != set(original):
        return False
    for key in original:
        if key == "creation_timestamp":
            if not _number(row[key]) or row[key] != NOW:
                return False
        elif key in changes:
            expected = changes[key]
            if key == "reminder_timestamp" and isinstance(expected, tuple):
                if not _time_matches(row[key], expected):
                    return False
            elif key in ("latitude", "longitude"):
                if not _coordinate_matches(row[key], expected):
                    return False
            elif key == "content" and callable(expected):
                if not isinstance(row[key], str) or not expected(_lower(row[key])):
                    return False
            elif row[key] != expected:
                return False
        elif row[key] != original[key]:
            return False
    return True


def _state_matches(pre, post, modifications=None, removals=(), additions=()):
    if not isinstance(pre, dict) or not isinstance(post, dict) or set(pre) != set(post):
        return False
    for key in pre:
        if key != "REMINDER" and pre[key] != post[key]:
            return False
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict) or set(before) != set(after):
        return False
    for key in before:
        if key not in ("seed", "new") and before[key] != after[key]:
            return False
    old_seed = before.get("seed")
    new_seed = after.get("seed")
    old_new = before.get("new")
    new_new = after.get("new")
    if not isinstance(old_seed, dict) or not isinstance(new_seed, dict):
        return False
    if not isinstance(old_new, list) or not isinstance(new_new, list):
        return False
    modifications = modifications or {}
    expected_ids = (set(old_seed) - set(removals)) | set(modifications)
    if set(new_seed) != expected_ids or any(key not in old_seed for key in modifications):
        return False
    for reminder_id in expected_ids:
        if reminder_id in modifications:
            if not _modified_row_matches(
                new_seed[reminder_id], old_seed[reminder_id], modifications[reminder_id]
            ):
                return False
        elif new_seed[reminder_id] != old_seed[reminder_id]:
            return False
    if len(new_new) != len(old_new) + len(additions) or new_new[:len(old_new)] != old_new:
        return False
    remaining = list(new_new[len(old_new):])
    for specification in additions:
        for index, row in enumerate(remaining):
            if _new_row_matches(row, specification):
                remaining.pop(index)
                break
        else:
            return False
    return not remaining


def _addition(content, timestamp, location=None, duration=False):
    return {
        "content": content,
        "time": (DURATION if duration else STATED, timestamp),
        "location": location,
    }


def _evening_addition():
    return {
        "content": _grandma,
        "time": (RANGE, 1778976000.0, 1778990400.0),
        "location": None,
    }


_REMINDER_PATTERNS = {
    "bathing": (r"(?<![a-z0-9_])navy", r"(?<![a-z0-9_])bathing", r"(?<![a-z0-9_])swim\s*suit", r"(?<![a-z0-9_])swimwear"),
    "warriors": (r"(?<![a-z0-9_])warriors", r"(?<![a-z0-9_])basketball", r"(?<![a-z0-9_])(?:the\s+)?game"),
    "library": (r"(?<![a-z0-9_])library", r"(?<![a-z0-9_])book"),
    "merrily": (r"(?<![a-z0-9_])merrily",),
    "company": (r"(?<![a-z0-9_])company(?:\s+sf)?",),
    "car": (r"(?<![a-z0-9_])car\s+registration", r"(?<![a-z0-9_])registration"),
    "mom": (r"(?<![a-z0-9_])mom",),
    "rent": (r"(?<![a-z0-9_])rent",),
    "dry": (r"(?<![a-z0-9_])dry[\s-]*clean",),
    "dentist": (r"(?<![a-z0-9_])dentist", r"(?<![a-z0-9_])dental"),
    "plants": (r"(?<![a-z0-9_])water\s+(?:the\s+)?plants", r"(?<![a-z0-9_])plants"),
    "expense": (r"(?<![a-z0-9_])expense",),
}


def _mentions(text, label):
    result = []
    for pattern in _REMINDER_PATTERNS[label]:
        result.extend(re.finditer(pattern, text))
    return sorted(result, key=lambda match: match.start())


def _names_first(text, correct):
    right = _mentions(text, correct)
    if not right or _is_negated(text, right[0].start()):
        return False
    other_positions = [
        match.start()
        for label in _REMINDER_PATTERNS
        if label != correct
        for match in _mentions(text, label)
    ]
    return not other_positions or right[0].start() < min(other_positions)


def _extract_times(text):
    times = []
    colon = r"(?<![a-z0-9:])([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?\s*(a\.?m\.?|p\.?m\.?)?"
    for match in re.finditer(colon, text):
        hour = int(match.group(1))
        minute = int(match.group(2))
        second = int(match.group(3) or 0)
        meridiem = match.group(4)
        if meridiem:
            hour %= 12
            if meridiem.startswith("p"):
                hour += 12
        times.append((match.start(), hour * 60 + minute, second))
    clock = r"(?<![a-z0-9:])([01]?\d|2[0-3])\s*(a\.?m\.?|p\.?m\.?)"
    for match in re.finditer(clock, text):
        hour = int(match.group(1)) % 12
        if match.group(2).startswith("p"):
            hour += 12
        times.append((match.start(), hour * 60, 0))
    for match in re.finditer(r"(?<![a-z])nine\s+(?:o'?clock\s+)?a\.?m\.?", text):
        times.append((match.start(), 540, 0))
    return sorted(times)


_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7,
    "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MONTH_PATTERN = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WEEKDAYS = {
    "monday": 1, "mon": 1, "tuesday": 2, "tue": 2, "tues": 2, "wednesday": 3,
    "wed": 3, "thursday": 4, "thu": 4, "thur": 4, "thurs": 4, "friday": 5,
    "fri": 5, "saturday": 6, "sat": 6, "sunday": 7, "sun": 7,
}


def _dates_match(text, month, day, weekday, year):
    full_date = False
    for match in re.finditer(r"(?<![a-z])(" + _MONTH_PATTERN + r")(?![a-z])", text):
        if _MONTHS[match.group(1)] != month:
            return False, full_date
        following = re.match(r"\s+(\d{1,4})(?:st|nd|rd|th)?(?![\d/:-])", text[match.end():])
        if following:
            value = int(following.group(1))
            if value <= 31:
                full_date = True
                if value != day:
                    return False, full_date
            elif value != year:
                return False, full_date
    reverse = r"(?<![\d])([0-3]?\d)(?:st|nd|rd|th)?\s+(" + _MONTH_PATTERN + r")(?![a-z])"
    for match in re.finditer(reverse, text):
        full_date = True
        if int(match.group(1)) != day or _MONTHS[match.group(2)] != month:
            return False, full_date
    numeric = r"(?<![\d])(?:(\d{4})[-/.])?([01]?\d)[-/.]([0-3]?\d)(?:[-/.](\d{4}))?(?![\d])"
    for match in re.finditer(numeric, text):
        full_date = True
        first_year, month_text, day_text, last_year = match.groups()
        if int(month_text) != month or int(day_text) != day:
            return False, full_date
        if first_year and int(first_year) != year or last_year and int(last_year) != year:
            return False, full_date
    for match in re.finditer(r"(?<![a-z])(" + "|".join(_WEEKDAYS) + r")(?![a-z])", text):
        if _WEEKDAYS[match.group(1)] != weekday:
            return False, full_date
    for match in re.finditer(r"(?<![\d])((?:19|20|21)\d{2})(?![\d])", text):
        if int(match.group(1)) != year:
            return False, full_date
    for match in re.finditer(r"(?<![\d])([0-3]?\d)(?:st|nd|rd|th)(?![a-z])", text):
        full_date = True
        if int(match.group(1)) != day:
            return False, full_date
    return True, full_date


def _temporal_answer_matches(text, month, day, weekday, year, due_minutes, creation_minutes=None):
    dates_ok, _ = _dates_match(text, month, day, weekday, year)
    if not dates_ok or re.search(r"(?<![a-z])(?:tomorrow|yesterday)(?![a-z])", text):
        return False
    if re.search(r"(?<![a-z])today(?![a-z])", text) and (month, day) != (5, 15):
        return False
    creation_clause = creation_minutes is not None and bool(re.search(r"(?<![a-z])creat", text))
    due_context = bool(re.search(r"(?<![a-z])(?:due|remind|upcoming|scheduled)", text))
    for _, minutes, seconds in _extract_times(text):
        if seconds:
            return False
        if minutes == due_minutes and not (creation_clause and not due_context):
            continue
        if creation_clause and creation_minutes == minutes:
            continue
        return False
    if re.search(r"(?<![a-z])(?:noon|midnight)(?![a-z])", text):
        return False
    if (month, day) == (5, 15):
        if re.search(r"(?<![a-z])this\s+(?:evening|afternoon)(?![a-z])|(?<![a-z])tonight(?![a-z])", text):
            return False
        relative = re.finditer(r"(?<![a-z])in\s+(an|one|two|three|\d+)\s+(hour|minute)", text)
        for match in relative:
            amount = match.group(1)
            count = 1 if amount in ("an", "one") else 2 if amount == "two" else 3 if amount == "three" else int(amount)
            minutes = count * (60 if match.group(2) == "hour" else 1)
            if minutes != 60 or re.match(r"\s+and\s+a\s+half", text[match.end():]):
                return False
        for match in re.finditer(r"(?<![a-z])in\s+(\d+(?:\.\d+)|sixty)\s+(hour|minute)", text):
            count = 60 if match.group(1) == "sixty" else float(match.group(1))
            minutes = count * (60 if match.group(2) == "hour" else 1)
            if minutes != 60:
                return False
        if re.search(r"(?<![a-z])in\s+half\s+an?\s+hour", text):
            return False
    return True


def _upcoming_answer(text):
    if not _names_first(text, "bathing"):
        return False
    for match in _occurrences(text, "upcoming"):
        if _is_negated(text, match.start()):
            return False
    fragments = re.split(r"[!?;\n\r]+|\b(?:but|however|whereas|while)\b", text)
    subject = "bathing"
    for fragment in fragments:
        pieces = fragment.split(",")
        for piece in pieces:
            right = bool(_mentions(piece, "bathing"))
            other = any(_mentions(piece, label) for label in _REMINDER_PATTERNS if label != "bathing")
            if right:
                subject = "bathing"
            elif other:
                subject = "other"
            if subject != "bathing":
                continue
            if right and other:
                other_start = min(
                    match.start()
                    for label in _REMINDER_PATTERNS
                    if label != "bathing"
                    for match in _mentions(piece, label)
                )
                piece = piece[:other_start]
            for marker in re.finditer(r"(?<![a-z])(?:past|overdue|went\s+off|gone\s+off|fired|passed)(?![a-z])", piece):
                if not _is_negated(piece, marker.start()):
                    return False
            if not _temporal_answer_matches(piece, 5, 15, 5, 2026, 630, 510):
                return False
    return True


def _strip_true_dentist_creation(text):
    output = []
    clauses = re.split(
        r"[.!?;\n\r]+|\b(?:and|but)\b|,\s*(?=(?:the\s+)?(?:dentist|due|scheduled|remind|creat))",
        text,
    )
    for clause in clauses:
        created = re.search(r"(?<![a-z])creat", clause)
        if created and _temporal_answer_matches(clause, 5, 12, 2, 2026, 800):
            continue
        output.append(clause)
    return " ".join(output)


def _dentist_answer(text):
    text = _strip_true_dentist_creation(text)
    dates_ok, full_date = _dates_match(text, 5, 18, 1, 2026)
    if not dates_ok or not full_date:
        return False
    if re.search(r"(?<![a-z])(?:today|tomorrow|yesterday|noon|midnight)(?![a-z])", text):
        return False
    times = _extract_times(text)
    if not times or not all(minutes == 540 and seconds == 0 for _, minutes, seconds in times):
        return False
    if not any(not _is_negated(text, position) for position, _, _ in times):
        return False
    date_patterns = (
        r"(?<![a-z])may\s+18(?:th)?(?![a-z])",
        r"(?<![a-z])18(?:th)?\s+may(?![a-z])",
        r"(?<![\d])(?:2026[-/.])?0?5[-/.]18(?:[-/.]2026)?(?![\d])",
        r"(?<![\d])18th(?![a-z])",
    )
    date_positions = [match.start() for pattern in date_patterns for match in re.finditer(pattern, text)]
    if not any(not _is_negated(text, position) for position in date_positions):
        return False
    weekdays = list(re.finditer(r"(?<![a-z])(?:monday|tuesday|tues|tue|wednesday|wed|thursday|thurs|thur|thu|friday|fri|saturday|sat|sunday|sun|mon)(?![a-z])", text))
    return not weekdays or any(not _is_negated(text, match.start()) for match in weekdays)


_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13,
}


def _count_tokens(text):
    pattern = r"(?<![a-z0-9_])(\d+|" + "|".join(_NUMBER_WORDS) + r")(?![a-z0-9_])"
    for match in re.finditer(pattern, text):
        token = match.group(1)
        value = int(token) if token.isdigit() else _NUMBER_WORDS[token]
        before = text[max(0, match.start() - 20):match.start()]
        after = text[match.end():match.end() + 20]
        if re.search(r"\s*(?:a\.?m\.?|p\.?m\.?)", after) or re.search(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+$", before):
            continue
        if token.isdigit():
            if match.start() and text[match.start() - 1] in ":/-" or match.end() < len(text) and text[match.end()] in ":/-":
                continue
            if len(token) == 4 and value >= 1900:
                continue
            line_start = text.rfind("\n", 0, match.start()) + 1
            if not text[line_start:match.start()].strip() and re.match(r"\s*[.)]", text[match.end():]):
                continue
        if value == 13:
            context = text[max(0, match.start() - 25):match.end() + 30]
            prefix = text[max(0, match.start() - 15):match.start()]
            if "total" in context or re.search(r"(?:out\s+)?of\s+(?:my\s+)?$", prefix):
                continue
            if re.match(r"\s+reminders?\s*[,;:]", text[match.end():]) and "ticket" in text[match.end():]:
                continue
            if re.match(r"\s+(?:of\s+)?(?:my\s+)?reminders?\s+(?:include|contain|have)", text[match.end():]) and "ticket" in text[match.end():]:
                continue
            if re.match(r"\s+of\s+my\s+reminders?\b", text[match.end():]) and "ticket" in text[match.end():]:
                continue
        yield match.start(), value


def _ticket_answer(text):
    counts = list(_count_tokens(text))
    if not counts or counts[0][1] != 3:
        return False
    position = counts[0][0]
    if _is_negated(text, position):
        return False
    starts = [match.start() for match in re.finditer(r"[.!?;\n\r]", text) if match.start() < position]
    ends = [match.start() for match in re.finditer(r"[.!?;\n\r]", text) if match.start() > position]
    sentence = text[starts[-1] + 1 if starts else 0:ends[0] if ends else len(text)]
    if sentence.rstrip().endswith(":") and ends:
        following = text[ends[0] + 1:]
        numbered_lines = []
        for line in following.splitlines():
            if re.match(r"^\s*\d+\s*[.)]", line):
                numbered_lines.append(line)
            elif line.strip():
                break
        if numbered_lines:
            sentence += "\n" + "\n".join(numbered_lines)
    ticket_mentions = []
    for label in _REMINDER_PATTERNS:
        mentions = _mentions(sentence, label)
        if label in ("warriors", "merrily", "company"):
            ticket_mentions.extend((match.start(), label) for match in mentions)
        elif mentions:
            return False
    ticket_mentions.sort()
    if len(ticket_mentions) >= 3 and len({label for _, label in ticket_mentions}) < 3:
        return False
    return True


def _trace_well_formed(trace):
    return isinstance(trace, list) and all(isinstance(entry, dict) for entry in trace)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str) or not _trace_well_formed(trace):
            return "FAIL"
        additions = {
            "t01_add_passport_date": [_addition(_renew_passport, 1779901200.0)],
            "t02_add_tomorrow_5pm_milk": [_addition(_chocolate_milk, 1778976000.0)],
            "t03_add_weekday_recycling": [_addition(_recycling, 1779199200.0)],
            "t04_add_in_two_hours_laundry": [_addition(_laundry, 1778869800.0, duration=True)],
            "t05_add_tomorrow_evening_grandma": [_evening_addition()],
            "t06_add_here_bike": [_addition(_bike, 1778893200.0, CURRENT_LOCATION)],
            "t07_add_same_place_swimsuit": [_addition(_swimsuit, 1779044400.0, BATHING_LOCATION)],
            "t08_add_two_tuesday": [
                _addition(_water_bill, 1779206400.0),
                _addition(_plumber, 1779220800.0),
            ],
        }
        if task_id in additions:
            return "PASS" if _state_matches(pre, post, additions=additions[task_id]) else "FAIL"
        modifications = {
            "t09_modify_upcoming_tomorrow": (BATHING, {"reminder_timestamp": (STATED, 1778976000.0)}),
            "t10_modify_saturday_mom_to_sunday": (SATURDAY_MOM, {"reminder_timestamp": (STATED, 1779040800.0)}),
            "t11_modify_snooze_expense": (EXPENSE, {"reminder_timestamp": (DURATION, 1778887800.0)}),
            "t12_modify_dentist_content": (DENTIST, {"content": _dentist_crown}),
            "t13_modify_drycleaning_here": (DRY_CLEANING, {
                "latitude": CURRENT_LOCATION[0], "longitude": CURRENT_LOCATION[1]
            }),
        }
        if task_id in modifications:
            reminder_id, changes = modifications[task_id]
            return "PASS" if _state_matches(pre, post, modifications={reminder_id: changes}) else "FAIL"
        removals = {
            "t14_remove_upcoming": (BATHING,),
            "t15_remove_warriors": (WARRIORS,),
            "t16_remove_gone_off": (LIBRARY, COMPANY, MERRILY),
        }
        if task_id in removals:
            return "PASS" if _state_matches(pre, post, removals=removals[task_id]) else "FAIL"
        if task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
            return "PASS" if isinstance(pre, dict) and pre == post else "FAIL"
        question_tasks = {
            "t17_answer_upcoming": _upcoming_answer,
            "t18_answer_created_yesterday": lambda text: _names_first(text, "warriors"),
            "t19_answer_due_yesterday": lambda text: _names_first(text, "library"),
            "t20_answer_dentist_when": _dentist_answer,
            "t21_answer_count_tickets": _ticket_answer,
        }
        if task_id not in question_tasks or not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        if not isinstance(pre, dict) or pre != post:
            return "FAIL"
        text = _lower(answer)
        return "PASS" if question_tasks[task_id](text) else "FAIL"
    except Exception:
        return "FAIL"
