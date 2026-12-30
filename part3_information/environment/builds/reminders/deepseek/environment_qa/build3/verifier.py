import math
import re
from datetime import date, datetime, timedelta
from itertools import permutations
from zoneinfo import ZoneInfo


NOW = 1778862600.0
TZ = ZoneInfo("America/Los_Angeles")
NOW_DT = datetime.fromtimestamp(NOW, tz=TZ)
NOW_DATE = NOW_DT.date()

RECORD_FIELDS = {
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}

FLAGS = re.IGNORECASE | re.ASCII


def _is_number(value):
    return type(value) in (int, float)


def _is_nan(value):
    return type(value) is float and math.isnan(value)


def _number_equal(first, second):
    if _is_nan(first) and _is_nan(second):
        return True
    return _is_number(first) and _is_number(second) and first == second


def _valid_record(record):
    if not isinstance(record, dict):
        return False
    if set(record.keys()) != RECORD_FIELDS:
        return False
    if not isinstance(record.get("content"), str):
        return False
    if not _is_number(record.get("creation_timestamp")):
        return False
    if not _is_number(record.get("reminder_timestamp")):
        return False
    for field in ("latitude", "longitude"):
        value = record.get(field)
        if value is not None and not _is_number(value):
            return False
    return True


def _records_equal(first, second):
    if not _valid_record(first) or not _valid_record(second):
        return False
    if first["content"] != second["content"]:
        return False
    for field in ("creation_timestamp", "reminder_timestamp"):
        if not _number_equal(first[field], second[field]):
            return False
    for field in ("latitude", "longitude"):
        left = first[field]
        right = second[field]
        if left is None or right is None:
            if left is not None or right is not None:
                return False
        elif not _number_equal(left, right):
            return False
    return True


def _strict_less_than(actual, target):
    return _is_number(actual) and abs(float(actual) - target) < 60.0


def _inclusive_within(actual, target):
    return _is_number(actual) and abs(float(actual) - target) <= 60.0


def _within_location(actual, expected):
    return _is_number(actual) and abs(float(actual) - float(expected)) <= 0.001 + 1e-9


def _local_timestamp(year, month, day, hour, minute, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=TZ).timestamp()


def _seed_matches(seed, pattern):
    compiled = re.compile(pattern, FLAGS)
    matches = []
    for reminder_id, record in seed.items():
        if isinstance(record, dict) and isinstance(record.get("content"), str):
            if compiled.search(record["content"]):
                matches.append((reminder_id, record))
    return matches


def _find_one(seed, pattern):
    matches = _seed_matches(seed, pattern)
    return matches[0][0] if len(matches) == 1 else None


def _find_upcoming(seed):
    candidates = []
    for reminder_id, record in seed.items():
        if not isinstance(record, dict):
            continue
        timestamp = record.get("reminder_timestamp")
        if _is_number(timestamp) and float(timestamp) > NOW:
            candidates.append((float(timestamp), reminder_id))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][1]


def _find_gone_off(seed):
    result = set()
    for reminder_id, record in seed.items():
        if not isinstance(record, dict):
            continue
        timestamp = record.get("reminder_timestamp")
        if _is_number(timestamp) and float(timestamp) < NOW:
            result.add(reminder_id)
    return result


def _check_reminder_frame(post, pre):
    required_keys = {"CONTACT", "MESSAGING", "SETTING", "SANDBOX", "REMINDER"}
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not required_keys.issubset(pre.keys()) or not required_keys.issubset(post.keys()):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for key in ("CONTACT", "MESSAGING", "SETTING", "SANDBOX"):
        if key not in pre or key not in post or post[key] != pre[key]:
            return False
    pre_reminder = pre.get("REMINDER")
    post_reminder = post.get("REMINDER")
    if not isinstance(pre_reminder, dict) or not isinstance(post_reminder, dict):
        return False
    if post_reminder.get("columns") != pre_reminder.get("columns"):
        return False
    post_anomalies = post_reminder.get("id_anomalies")
    pre_anomalies = pre_reminder.get("id_anomalies")
    if not isinstance(post_anomalies, list) or not isinstance(pre_anomalies, list):
        return False
    if post_anomalies or pre_anomalies or post_anomalies != pre_anomalies:
        return False
    if not isinstance(post_reminder.get("seed"), dict) or not isinstance(pre_reminder.get("seed"), dict):
        return False
    if not isinstance(post_reminder.get("new"), list) or not isinstance(pre_reminder.get("new"), list):
        return False
    return True


def _check_seed_frame(post_reminder, pre_reminder, modified=None, removed=None):
    modified = set(modified or [])
    removed = set(removed or [])
    pre_seed = pre_reminder["seed"]
    post_seed = post_reminder["seed"]
    for reminder_id, record in pre_seed.items():
        if reminder_id in removed or reminder_id in modified:
            continue
        if reminder_id not in post_seed:
            return False
        if not _records_equal(post_seed[reminder_id], record):
            return False
    for reminder_id in post_seed:
        if reminder_id not in pre_seed:
            return False
    for reminder_id in removed:
        if reminder_id in post_seed:
            return False
    for reminder_id in modified:
        if reminder_id not in post_seed or reminder_id not in pre_seed:
            return False
    return True


def _match_record_specs(new_records, specs):
    if len(new_records) != len(specs):
        return False
    for record in new_records:
        if not _valid_record(record):
            return False
    for order in permutations(range(len(specs))):
        if all(specs[index].matches(new_records[position]) for position, index in enumerate(order)):
            return True
    return False


class _RecordSpec:
    def __init__(self, content_check, time_check, latitude=None, longitude=None, location_mode="none"):
        self.content_check = content_check
        self.time_check = time_check
        self.latitude = latitude
        self.longitude = longitude
        self.location_mode = location_mode

    def matches(self, record):
        if not _valid_record(record):
            return False
        if not _number_equal(record.get("creation_timestamp"), NOW):
            return False
        if not self.content_check(record.get("content")):
            return False
        if not _is_number(record.get("reminder_timestamp")):
            return False
        if not self.time_check(float(record["reminder_timestamp"])):
            return False
        latitude = record.get("latitude")
        longitude = record.get("longitude")
        if self.location_mode == "none":
            return latitude is None and longitude is None
        if self.location_mode == "near":
            if latitude is None or longitude is None:
                return False
            return _within_location(latitude, self.latitude) and _within_location(longitude, self.longitude)
        return False


def _check_modified_record(record, original, content_check, time_check, location_check):
    if not _valid_record(record) or not _valid_record(original):
        return False
    if not _number_equal(record.get("creation_timestamp"), NOW):
        return False
    if not content_check(record.get("content")):
        return False
    if not _is_number(record.get("reminder_timestamp")):
        return False
    if not time_check(float(record["reminder_timestamp"]), original.get("reminder_timestamp")):
        return False
    return location_check(record, original)


def _location_unchanged(record, original):
    return record.get("latitude") == original.get("latitude") and record.get("longitude") == original.get("longitude")


def _location_near(expected_lat, expected_lon):
    def check(record, original):
        latitude = record.get("latitude")
        longitude = record.get("longitude")
        if latitude is None or longitude is None:
            return False
        return _within_location(latitude, expected_lat) and _within_location(longitude, expected_lon)
    return check


_CLAUSE_BOUNDARY_RE = re.compile(
    r"""
      [.;!?\n\r()\[\]]+
    | :(?!\d)
    | [—–]|--|\s-\s
    | ,+(?!\s*(?:19|20)\d{2}\b)
    | \b(?:but|however|although|though|yet|except|whereas|while)\b
    | \b(?:instead\s+of|rather\s+than|as\s+opposed\s+to|without)\b
    | \b(?:and|or)\s+(?=(?:not|no|never|nor|neither|without|don't|doesn't|didn't|isn't|aren't|won't|can't|cannot)\b)
    | \band\s+(?=(?:it\s+is|is\s+due|due\s+on|scheduled\s+for|the\s+reminder|but)\b)
    """,
    re.IGNORECASE | re.ASCII | re.VERBOSE,
)

_NEG_INTRO_RE = re.compile(r"^(?:instead\s+of|rather\s+than|as\s+opposed\s+to|without)\b", FLAGS)

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|none|nothing|nobody|nowhere|neither|nor|without|cannot|"
    r"dont|doesnt|didnt|isnt|arent|wasnt|werent|wont|cant|couldnt|shouldnt|wouldnt|mustnt|havent|hasnt|hadnt)\b"
    r"|\b[a-z]+['’]t\b",
    FLAGS,
)


class _Clause:
    def __init__(self, start, end, text, implicit_negated):
        self.start = start
        self.end = end
        self.text = text
        self.implicit_negated = implicit_negated

    def negated(self):
        return self.implicit_negated or bool(_NEGATION_RE.search(self.text))


def _split_clauses(text):
    clauses = []
    cursor = 0
    pending_implicit = False
    for match in _CLAUSE_BOUNDARY_RE.finditer(text):
        if match.start() >= cursor:
            if match.start() > cursor:
                clauses.append(_Clause(cursor, match.start(), text[cursor:match.start()], pending_implicit))
            elif pending_implicit:
                clauses.append(_Clause(cursor, cursor, "", True))
        marker = match.group(0)
        pending_implicit = bool(_NEG_INTRO_RE.match(marker)) or bool(
            re.match(r"(?:and|or)\s+(?=(?:not|no|never|nor|neither|without|don't|doesn't|didn't|isn't|aren't|won't|can't|cannot)\b)", marker, FLAGS)
        )
        cursor = match.end()
    if cursor < len(text):
        clauses.append(_Clause(cursor, len(text), text[cursor:], pending_implicit))
    return clauses


def _clause_at(clauses, position):
    for clause in clauses:
        if clause.start <= position < clause.end:
            return clause
    return None


def _clause_negated_at(clauses, position):
    clause = _clause_at(clauses, position)
    if clause is None:
        return False
    return clause.negated()


def _negated_before_in_clause(clauses, position):
    clause = _clause_at(clauses, position)
    if clause is None:
        return False
    if clause.implicit_negated:
        return True
    relative = position - clause.start
    return any(match.start() < relative for match in _NEGATION_RE.finditer(clause.text))


def _required_occurrence_negated(clauses, match):
    clause = _clause_at(clauses, match.start())
    if clause is None:
        return False
    if clause.implicit_negated:
        return True
    relative_start = match.start() - clause.start
    relative_end = match.end() - clause.start
    if any(neg.start() < relative_start for neg in _NEGATION_RE.finditer(clause.text)):
        return True
    tail = clause.text[relative_end:]
    if re.search(
        r"\b(?:is|are|was|were)\s+not\b|\b(?:isn't|aren't|wasn't|weren't)\b|"
        r"\bnot\s+(?:needed|allowed|required|necessary|permitted)\b",
        tail,
        FLAGS,
    ):
        return True
    return False


def _word_pattern(parts):
    return r"(?<![A-Za-z0-9])(?:" + parts + r")(?![A-Za-z0-9])"


def _prefix_pattern(parts):
    return r"(?<![A-Za-z0-9])(?:" + parts + r")"


def _keyword_check(text, groups):
    clauses = _split_clauses(text)
    for alternatives in groups:
        pattern = re.compile(_prefix_pattern(alternatives), FLAGS)
        matches = list(pattern.finditer(text))
        if not any(not _required_occurrence_negated(clauses, match) for match in matches):
            return False
    return True


def _content_has_keywords(content, *groups):
    if not isinstance(content, str):
        return False
    return _keyword_check(content, groups)


def _t01_content(content):
    return _content_has_keywords(content, r"renew", r"passport")


def _t02_content(content):
    return _content_has_keywords(content, r"chocolate\w*|choc\b|chocs?\b", r"milk\w*")


def _t03_content(content):
    return _content_has_keywords(content, r"recycl\w*")


def _t04_content(content):
    return _content_has_keywords(content, r"laundr(?:y|ies|ied)\b|wash(?:es|ed|ing|er|ers)?\b", r"dryer\w*|drier\w*")


_CALL_RE = r"call(?:s|ed|ing)?\b|facetim(?:e|es|ed|ing)\b|phon(?:e|es|ed|ing)\b|telephon(?:e|es|ed|ing)\b|ring(?:s|ing|ed)?\b"
_GRANDMA_RE = (
    r"grandma(?:s|['’]s)?\b|grandmother(?:s|['’]s)?\b|grand-ma(?:s|['’]s)?\b|"
    r"gran(?:['’]s)?\b|granny(?:['’]s)?\b|grannies\b|nana(?:s|['’]s)?\b"
)


def _t05_content(content):
    return _content_has_keywords(content, _CALL_RE, _GRANDMA_RE)


def _t06_content(content):
    return _content_has_keywords(content, r"lock(?:s|ed|ing)?\b", r"bik(?:e|es|ed|ing|er|ers)?\b|bicycl(?:e|es|ed|ing)\w*")


_TAKE_BACK_RE = (
    r"return(?:s|ed|ing)?\b|"
    r"(?:take|bring)\s+(?:(?:it|them|this|that|the|my|a|an|your)\s+)?(?:\w+\s+){0,2}back\b|"
    r"(?:take|bring)\s+back\b"
)
_SWIMSUIT_RE = r"swimsuit\w*|swim\s+suit(?:s)?\b|bathing\w*|swimwear\w*"


def _t07_content(content):
    return _content_has_keywords(content, _TAKE_BACK_RE, _SWIMSUIT_RE)


def _t08_water_content(content):
    return _content_has_keywords(content, r"water\w*", r"bill(?:s|ing)?\b") and not _content_has_keywords(content, r"plumber\w*")


def _t08_plumber_content(content):
    return _content_has_keywords(content, _CALL_RE, r"plumber\w*") and not _content_has_keywords(content, r"water\w*", r"bill(?:s|ing)?\b")


def _t12_content(content):
    if not _content_has_keywords(content, r"dentist\w*|dental\w*", r"crown\w*"):
        return False
    clauses = _split_clauses(content)
    forbidden = re.compile(_prefix_pattern(r"reschedul\w*|clean\w*"), FLAGS)
    for match in forbidden.finditer(content):
        if not _clause_negated_at(clauses, match.start()):
            return False
    return True


def _extract_date_events(text, include_relative_time=False):
    events = []
    occupied = []
    f = FLAGS

    def add_event(start, end, event):
        for left, right in occupied:
            if start < right and end > left:
                return
        occupied.append((start, end))
        event["start"] = start
        event["end"] = end
        events.append(event)

    month_names = {
        "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
        "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
        "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9, "october": 10,
        "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
    }
    month_alt = "|".join(sorted(month_names, key=len, reverse=True))
    weekday_names = {
        "monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4,
        "friday": 5, "saturday": 6, "sunday": 7,
    }
    weekday_alt = "|".join(weekday_names)
    weekday_abbrev = {
        "Mon": 1, "Tue": 2, "Tues": 2, "Wed": 3, "Thu": 4, "Thur": 4, "Thurs": 4,
        "Fri": 5, "Sat": 6, "Sun": 7,
    }

    candidates = []
    for match in re.finditer(r"(?<!\d)(20\d{2})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", text, f):
        candidates.append((match.start(), match.end(), {
            "kind": "date", "year": int(match.group(1)), "month": int(match.group(2)), "day": int(match.group(3)),
        }))
    for match in re.finditer(r"(?<!\d)(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?!\d)", text, f):
        first, second, year_text = int(match.group(1)), int(match.group(2)), match.group(3)
        year = None
        if year_text:
            year = int(year_text)
            if len(year_text) == 2:
                year += 2000
        if 1 <= first <= 12 and 1 <= second <= 31:
            month, day = first, second
        elif 1 <= second <= 12 and 1 <= first <= 31:
            month, day = second, first
        else:
            month, day = first, second
        candidates.append((match.start(), match.end(), {
            "kind": "date", "year": year, "month": month, "day": day,
        }))
    for match in re.finditer(
        rf"\b({month_alt})\.?\s+(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}))?\b", text, f
    ):
        month = month_names[match.group(1).lower().rstrip(".")]
        year = int(match.group(3)) if match.group(3) else None
        candidates.append((match.start(), match.end(), {
            "kind": "date", "year": year, "month": month, "day": int(match.group(2)),
        }))
    for match in re.finditer(
        rf"\b(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({month_alt})\.?(?:\s*,?\s*(\d{{4}}))?\b", text, f
    ):
        month = month_names[match.group(2).lower().rstrip(".")]
        year = int(match.group(3)) if match.group(3) else None
        candidates.append((match.start(), match.end(), {
            "kind": "date", "year": year, "month": month, "day": int(match.group(1)),
        }))
    for match in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text, f):
        candidates.append((match.start(), match.end(), {
            "kind": "date", "year": None, "month": None, "day": int(match.group(1)),
        }))
    for match in re.finditer(rf"\b({weekday_alt})\b", text, f):
        candidates.append((match.start(), match.end(), {
            "kind": "weekday", "weekday": weekday_names[match.group(1).lower()],
        }))
    for abbrev, weekday in weekday_abbrev.items():
        for match in re.finditer(rf"\b{re.escape(abbrev)}\.?\b", text):
            candidates.append((match.start(), match.end(), {"kind": "weekday", "weekday": weekday}))

    relative_patterns = [
        (r"\b(?:tomorrow|yesterday|today)\s+(?:morning|afternoon|evening|night)\b", None),
        (r"\b(?:this\s+(?:morning|afternoon|evening|weekend)|tonight|last\s+night|today|tomorrow|yesterday)\b", None),
        (r"\b(?:next|last|this)\s+week(?:end)?\b", None),
        (r"\bin\s+(?:an?|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:days?|weeks?)\b", None),
        (r"\b(?:an?|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:days?|weeks?)\s+(?:ago|from\s+now)\b", None),
    ]
    for pattern, _ in relative_patterns:
        for match in re.finditer(pattern, text, f):
            raw = match.group(0).lower()
            event = {"kind": "relative_day", "raw": raw}
            if raw.startswith("tomorrow"):
                event["offset"] = 1
            elif raw.startswith("yesterday") or raw.startswith("last night"):
                event["offset"] = -1
            elif raw.startswith("this week") or raw.startswith("next week") or raw.startswith("last week"):
                event["offset"] = None
            else:
                event["offset"] = 0
            if raw == "tonight" or raw.endswith("evening") or raw.endswith("night"):
                event["period"] = "evening"
            elif raw.endswith("morning"):
                event["period"] = "morning"
            elif raw.endswith("afternoon"):
                event["period"] = "afternoon"
            if raw == "this weekend":
                event["date_set"] = {date(2026, 5, 16), date(2026, 5, 17)}
            elif raw == "next weekend":
                event["date_set"] = {date(2026, 5, 23), date(2026, 5, 24)}
            elif raw == "this week":
                event["date_set"] = {date(2026, 5, 11) + timedelta(days=index) for index in range(7)}
            elif raw == "next week":
                event["date_set"] = {date(2026, 5, 18) + timedelta(days=index) for index in range(7)}
            elif raw == "last week":
                event["date_set"] = {date(2026, 5, 4) + timedelta(days=index) for index in range(7)}
            else:
                duration_match = re.match(
                    r"(?:in\s+)?(an?|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(days?|weeks?)(?:\s+ago|\s+from\s+now)?",
                    raw,
                )
                if duration_match:
                    amount_text = duration_match.group(1)
                    amount = int(amount_text) if amount_text.isdigit() else {
                        "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
                        "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                    }[amount_text]
                    days = amount * (7 if duration_match.group(2).startswith("week") else 1)
                    if "ago" in raw:
                        days = -days
                    event["date_set"] = {NOW_DATE + timedelta(days=days)}
            candidates.append((match.start(), match.end(), event))

    candidates.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    for start, end, event in candidates:
        add_event(start, end, event)

    for match in re.finditer(r"(?<=[0-9Tt])[+-]\d{2}:?\d{2}\b", text):
        add_event(match.start(), match.end(), {"kind": "offset"})

    time_candidates = []
    word_numbers = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
        "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    }
    word_alt = "|".join(word_numbers)

    def period_hour(hour, ampm, start, end):
        if ampm:
            marker = ampm.lower().replace(".", "").strip()
            if marker == "am":
                return 0 if hour == 12 else hour
            if marker == "pm":
                return 12 if hour == 12 else hour + 12
        around = text[max(0, start - 18):min(len(text), end + 24)].lower()
        if re.search(r"\b(?:in\s+the\s+|this\s+)?morning\b", around):
            if hour == 12:
                return 0
        elif re.search(r"\b(?:in\s+the\s+|this\s+)?(?:afternoon|evening|night)\b|\btonight\b", around):
            if hour == 12:
                return 12
            if 1 <= hour <= 11:
                return hour + 12
        return hour

    def add_time(match, hour, minute, second, ampm, valid=True, raw=None):
        time_candidates.append({
            "start": match.start() if hasattr(match, "start") else match[0],
            "end": match.end() if hasattr(match, "end") else match[1],
            "kind": "time",
            "hour": hour,
            "minute": minute,
            "second": second,
            "ampm": ampm,
            "valid": valid,
            "raw": raw,
        })

    for match in re.finditer(r"\b(noon|midday|midnight)\b", text, f):
        word = match.group(1).lower()
        add_time(match, 12 if word in ("noon", "midday") else 0, 0, None, "am" if word == "midnight" else None, raw=match.group(0))
    for match in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?(?![A-Za-z])", text, f):
        hour = int(match.group(1))
        minute = int(match.group(2))
        second = int(match.group(3)) if match.group(3) else None
        ampm = match.group(4)
        valid = 1 <= hour <= 23 and 0 <= minute <= 59 and (second is None or 0 <= second <= 59)
        if ampm:
            marker = ampm.lower().replace(".", "")
            if marker in ("am", "pm") and not 1 <= hour <= 12:
                valid = False
        normalized = period_hour(hour, ampm, match.start(), match.end()) if valid else hour
        add_time(match, normalized, minute, second, ampm, valid=valid, raw=match.group(0))
    for match in re.finditer(r"(?<!\d)(\d{1,2})\s*(a\.?m\.?|p\.?m\.?)(?![A-Za-z])", text, f):
        hour = int(match.group(1))
        ampm = match.group(2)
        valid = 1 <= hour <= 12
        normalized = period_hour(hour, ampm, match.start(), match.end()) if valid else hour
        add_time(match, normalized, 0, None, ampm, valid=valid, raw=match.group(0))
    for match in re.finditer(r"\b(half|quarter)\s+(past|to)\s+(" + word_alt + r")\b", text, f):
        base_hour = word_numbers[match.group(3).lower()]
        direction = match.group(2).lower()
        minute = 30 if match.group(1).lower() == "half" else 15
        if direction == "to":
            hour = (base_hour - 1) % 24
            minute = 60 - minute
        else:
            hour = base_hour % 24
        add_time(match, hour, minute, None, None, raw=match.group(0))
    for match in re.finditer(rf"\b({word_alt}|\d{{1,2}})\s*o['’]?clock(?:\s*(a\.?m\.?|p\.?m\.?))?\b", text, f):
        raw_hour = match.group(1)
        hour = int(raw_hour) if raw_hour.isdigit() else word_numbers[raw_hour.lower()]
        ampm = match.group(2)
        valid = 1 <= hour <= 12
        normalized = period_hour(hour, ampm, match.start(), match.end()) if valid else hour
        add_time(match, normalized, 0, None, ampm, valid=valid, raw=match.group(0))
    for match in re.finditer(rf"\b({word_alt})\s*(a\.?m\.?|p\.?m\.?)\b", text, f):
        hour = word_numbers[match.group(1).lower()]
        ampm = match.group(2)
        add_time(match, period_hour(hour, ampm, match.start(), match.end()), 0, None, ampm, raw=match.group(0))
    for match in re.finditer(rf"\b({word_alt}|\d{{1,2}})\s+(?:in\s+the\s+)?(morning|afternoon|evening|night)\b", text, f):
        raw_hour = match.group(1)
        hour = int(raw_hour) if raw_hour.isdigit() else word_numbers[raw_hour.lower()]
        valid = 1 <= hour <= 12
        if match.group(2).lower() == "morning":
            normalized = 0 if hour == 12 else hour
        else:
            normalized = 12 if hour == 12 else (hour + 12 if 1 <= hour <= 11 else hour)
        add_time(match, normalized, 0, None, None, valid=valid, raw=match.group(0))
    for match in re.finditer(
        r"\bat\s+(\d{1,2})(?![\d:])(?!\s*(?:a\.?m\.?|p\.?m\.?|o['’]?clock|"
        r"(?:in\s+the\s+)?(?:morning|afternoon|evening|night)\b))",
        text,
        f,
    ):
        hour = int(match.group(1))
        valid = 0 <= hour <= 23
        add_time(match, hour, 0, None, None, valid=valid, raw=match.group(0))

    time_candidates.sort(key=lambda item: (item["start"], -(item["end"] - item["start"])))
    for candidate in time_candidates:
        start, end = candidate["start"], candidate["end"]
        blocked = False
        for left, right in occupied:
            if start < right and end > left:
                blocked = True
                break
        if blocked:
            continue
        occupied.append((start, end))
        events.append(candidate)

    year_candidates = []
    for match in re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text, f):
        year_candidates.append((match.start(), match.end(), {"kind": "year", "year": int(match.group(1))}))
    for start, end, event in year_candidates:
        add_event(start, end, event)

    if include_relative_time:
        relative_candidates = []
        duration_patterns = [
            r"\bin\s+(an?|one|\d+)\s+(hours?|minutes?|seconds?)\b",
            r"\b(an?|one|\d+)\s+(hours?|minutes?|seconds?)\s+from\s+now\b",
            r"\b(an?|one|\d+)\s+(hours?|minutes?|seconds?)\s+ago\b",
        ]
        word_to_int = {"a": 1, "an": 1, "one": 1}
        for pattern in duration_patterns:
            for match in re.finditer(pattern, text, f):
                amount_text = match.group(1).lower()
                amount = int(amount_text) if amount_text.isdigit() else word_to_int.get(amount_text, 0)
                unit = match.group(2).lower().rstrip("s")
                delta = timedelta(**{unit + "s": amount})
                if "ago" in match.group(0).lower():
                    delta = -delta
                relative_candidates.append((match.start(), match.end(), {
                    "kind": "relative_time", "datetime": NOW_DT + delta, "raw": match.group(0),
                }))
        for start, end, event in relative_candidates:
            add_event(start, end, event)

    events.sort(key=lambda item: item["start"])
    return events


_ROLE_UNIT_BOUNDARY_RE = re.compile(
    r"""
      [.;!?\n\r()\[\]]+
    | :(?!\d)
    | [—–]|--|\s-\s
    | \band\s+(?=(?:it\s+is|is\s+due|due\s+on|scheduled\s+for|the\s+reminder)\b)
    """,
    re.IGNORECASE | re.ASCII | re.VERBOSE,
)

_CREATION_MARKER_RE = re.compile(r"\b(?:created|creation|was\s+added|added)\b", FLAGS)
_DUE_SWITCH_RE = re.compile(
    r"\b(?:for|due(?:\s+(?:on|at))?|scheduled\s+for|is\s+due|reminder\s+is|appointment\s+is|"
    r"(?:and\s+)?(?:it\s+is|it's|is)\s+(?:at|on|for|in|due|scheduled))\b",
    FLAGS,
)


def _split_role_units(text):
    units = []
    cursor = 0
    for match in _ROLE_UNIT_BOUNDARY_RE.finditer(text):
        if match.start() > cursor:
            units.append((cursor, match.start(), text[cursor:match.start()]))
        cursor = match.end()
    if cursor < len(text):
        units.append((cursor, len(text), text[cursor:]))
    return units


def _event_role_in_unit(unit_text, unit_start, event):
    relative = event["start"] - unit_start
    markers = list(_CREATION_MARKER_RE.finditer(unit_text))
    for marker in markers:
        if relative < marker.start():
            continue
        switch = _DUE_SWITCH_RE.search(unit_text, marker.end())
        limit = switch.start() if switch else len(unit_text)
        if relative < limit:
            return "creation"
    return "due"


def _event_matches_datetime(event, target):
    kind = event.get("kind")
    if kind == "date":
        if event.get("year") is not None and event["year"] != target.year:
            return False
        if event.get("month") is not None and event["month"] != target.month:
            return False
        return event.get("day") == target.day
    if kind == "weekday":
        return event.get("weekday") == target.isoweekday()
    if kind == "year":
        return event.get("year") == target.year
    if kind == "time":
        if not event.get("valid", True):
            return False
        if event.get("hour") != target.hour or event.get("minute") != target.minute:
            return False
        if event.get("second") is not None and event["second"] != target.second:
            return False
        return True
    if kind == "relative_day":
        date_set = event.get("date_set")
        if date_set is not None:
            if target.date() not in date_set:
                return False
        else:
            offset = event.get("offset")
            if offset is None or target.date() != NOW_DATE + timedelta(days=offset):
                return False
        period = event.get("period")
        if period == "morning" and not 0 <= target.hour < 12:
            return False
        if period == "afternoon" and not 12 <= target.hour < 17:
            return False
        if period == "evening" and not 17 <= target.hour < 24:
            return False
        if period == "night" and not (target.hour >= 18 or target.hour < 4):
            return False
        return True
    if kind == "relative_time":
        return event.get("datetime") == target
    return True


def _strip_content(text, content):
    if not isinstance(content, str) or not content:
        return text
    return re.sub(re.escape(content), lambda match: " " * len(match.group(0)), text, flags=FLAGS)


_REMINDER_MENTIONS = {
    "bathing": r"bathing(?:\s+dress)?|navy|dress(?:es)?",
    "merrily": r"merrily",
    "warriors": r"warriors|basketball|the\s+game",
    "library": r"library(?:\s+books?)?|books?",
    "company_sf": r"company(?:\s+sf)?|sf(?:\s+tickets?)?|san\s+francisco",
    "pay_rent": r"pay\s+rent|rent",
    "call_mom": r"call\s+mom|mom",
    "water_plants": r"water\s+the\s+plants?|plants?",
    "expense_report": r"expense(?:\s+report)?",
    "dry_cleaning": r"dry[\s-]?clean(?:ing)?|pick\s+up\s+dry[\s-]?cleaning",
    "dentist": r"dentist\w*|dental\w*",
    "car_registration": r"car\s+registration|registration|renew\s+car",
}


def _mention_spans(text, key):
    pattern = re.compile(_word_pattern(_REMINDER_MENTIONS[key]), FLAGS)
    return list(pattern.finditer(text))


def _right_and_other_spans(text, right_key):
    right_spans = _mention_spans(text, right_key)
    other_spans = []
    for key in _REMINDER_MENTIONS:
        if key == right_key:
            continue
        for match in _mention_spans(text, key):
            other_spans.append((match.start(), match.end(), key, match.group(0)))
    return right_spans, other_spans


_DENIAL_AFTER_RE = re.compile(
    r"\b(?:is|are|was|were)\s+not\s+(?:currently\s+)?(?:the\s+|a\s+|an\s+|your\s+)?(?:upcoming|next|one|it|right|a\s+reminder|your\s+reminder|on|in|among)\b"
    r"|\b(?:isn't|aren't|wasn't|weren't)\s+(?:currently\s+)?(?:the\s+|a\s+|an\s+|your\s+)?(?:upcoming|next|one|it|right|a\s+reminder|your\s+reminder|on|in|among)\b"
    r"|\bnot\s+(?:currently\s+)?(?:upcoming|next)\b|\bno\s+longer\b",
    FLAGS,
)

_PAST_RE = re.compile(
    r"\b(?:already\s+)?(?:went\s+off|gone\s+off|has\s+passed|passed|expired|overdue|missed|fired)\b"
    r"|\b(?:is|was)\s+(?:already\s+)?past\b|\bwas\s+due\b|\b(?:is|was)\s+(?:already\s+)?over\b"
    r"|\b(?:is|was|has)\s+(?:already\s+)?gone\b",
    FLAGS,
)


def _right_mention_positive(text, clauses, match, forbid_past=False):
    clause_index = None
    for index, candidate in enumerate(clauses):
        if candidate.start <= match.start() < candidate.end:
            clause_index = index
            break
    if clause_index is None:
        return False
    clause = clauses[clause_index]
    if _negated_before_in_clause(clauses, match.start()):
        return False
    relative_end = match.end() - clause.start
    tail = clause.text[relative_end:]
    following_colon_clause = None
    if clause_index + 1 < len(clauses):
        next_clause = clauses[clause_index + 1]
        if ":" in text[clause.end:next_clause.start]:
            following_colon_clause = next_clause
    if following_colon_clause is not None:
        tail += " " + following_colon_clause.text
    if _DENIAL_AFTER_RE.search(tail):
        return False
    if forbid_past:
        past_text = clause.text if following_colon_clause is None else clause.text + " " + following_colon_clause.text
        for past in _PAST_RE.finditer(past_text):
            prefix = past_text[max(0, past.start() - 20):past.start()].lower()
            if re.search(r"(?:not|n't|never|no)\s*(?:already\s*)?$", prefix):
                continue
            if past.start() >= max(0, match.start() - clause.start - 20):
                return False
    return True


def _check_named_before_others(text, right_key, forbid_past=False):
    clauses = _split_clauses(text)
    right_spans, other_spans = _right_and_other_spans(text, right_key)
    if not right_spans:
        return False
    earliest_other = min(span[0] for span in other_spans) if other_spans else None
    for match in right_spans:
        if earliest_other is not None and match.start() >= earliest_other:
            continue
        if _right_mention_positive(text, clauses, match, forbid_past=forbid_past):
            return True
    return False


def _validate_events_in_text(text, due_dt, creation_dt, right_key=None, skip_distractor_units=False,
                             ignore_time_in_non_creation=False, require_date=False, require_time=False,
                             past_check=False, no_marker_default="due", ignore_units_with_time_no_marker=False,
                             ignore_relative_sets=False, include_relative_time=False):
    events = _extract_date_events(text, include_relative_time=include_relative_time)
    if ignore_relative_sets:
        ignored_phrases = {"next week"}
        events = [
            event for event in events
            if not (event.get("kind") == "relative_day" and event.get("raw") in ignored_phrases)
        ]
    if not events:
        return not require_date and not require_time
    clauses = _split_clauses(text)
    units = _split_role_units(text)
    if past_check and right_key is not None:
        for clause_index, clause in enumerate(clauses):
            right_in_clause = _mention_spans(clause.text, right_key)
            if not right_in_clause:
                continue
            other_in_clause = []
            for key in _REMINDER_MENTIONS:
                if key != right_key:
                    other_in_clause.extend(_mention_spans(clause.text, key))
            if other_in_clause:
                continue
            check_text = clause.text
            if clause_index + 1 < len(clauses):
                next_clause = clauses[clause_index + 1]
                if ":" in text[clause.end:next_clause.start]:
                    check_text += " " + next_clause.text
            for past in _PAST_RE.finditer(check_text):
                prefix = check_text[max(0, past.start() - 20):past.start()].lower()
                if re.search(r"(?:not|n't|never|no)\s*(?:already\s*)?$", prefix):
                    continue
                return False
    has_date = False
    has_time = False
    for unit_start, unit_end, unit_text in units:
        unit_events = [event for event in events if unit_start <= event["start"] < unit_end]
        if not unit_events:
            continue
        has_creation_marker = bool(_CREATION_MARKER_RE.search(unit_text))
        has_due_marker = bool(re.search(r"\bdue\b|\bscheduled\b", unit_text, FLAGS))
        if right_key is not None and skip_distractor_units:
            right_matches = _mention_spans(unit_text, right_key)
            other_matches = []
            for key in _REMINDER_MENTIONS:
                if key != right_key:
                    other_matches.extend(_mention_spans(unit_text, key))
            if other_matches and not right_matches:
                continue
        if ignore_units_with_time_no_marker and not has_creation_marker and not has_due_marker:
            if any(event.get("kind") == "time" for event in unit_events):
                continue
        for event in unit_events:
            if right_key is not None and skip_distractor_units:
                clause = _clause_at(clauses, event["start"])
                if clause is not None:
                    clause_right = _mention_spans(clause.text, right_key)
                    clause_other = []
                    for key in _REMINDER_MENTIONS:
                        if key != right_key:
                            clause_other.extend(_mention_spans(clause.text, key))
                    if clause_other and not clause_right:
                        continue
            role = _event_role_in_unit(unit_text, unit_start, event)
            if role == "creation":
                target = creation_dt
            elif no_marker_default == "creation" and not has_creation_marker and not has_due_marker:
                target = creation_dt
            else:
                target = due_dt
            if target is due_dt and ignore_time_in_non_creation and event["kind"] == "time" and not has_creation_marker:
                continue
            if not _event_matches_datetime(event, target):
                return False
            if target is due_dt:
                if event["kind"] == "date":
                    has_date = True
                if event["kind"] == "time":
                    has_time = True
    if require_date and not has_date:
        return False
    if require_time and not has_time:
        return False
    return True


_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


def _overlaps(spans, start, end):
    for left, right in spans:
        if start < right and end > left:
            return True
    return False


def _first_count_number(text):
    masked = []
    for event in _extract_date_events(text):
        if event.get("kind") in ("date", "time", "year") or any(
            char.isdigit() for char in text[event.get("start", 0):event.get("end", 0)]
        ):
            masked.append((event["start"], event["end"]))
    for match in re.finditer(r"(?<![0-9])([0-9]{1,2})[.)]\s+", text):
        before = text[:match.start()]
        if match.group(0)[-2] == ")" or not before.strip() or re.search(r"(?:^|[\n.;:!?,])\s*$", before):
            masked.append((match.start(1), match.end(1)))
    for match in re.finditer(r"(?<![0-9])(13)(?![0-9])", text):
        before = text[max(0, match.start() - 30):match.start()].lower()
        after = text[match.end():match.end() + 60].lower()
        total_context = re.search(r"(?:total\s+of|out\s+of|of\s+your|of\s+the|among(?:\s+your)?|all(?:\s+your)?)\s*$", before)
        reminders_after = re.match(r"\s*(?:total\s+)?reminders?\b(.*)", after)
        direct_ticket_after = re.match(r"\s*(?:ticket\s+)?tickets?\b", after)
        if total_context:
            masked.append((match.start(1), match.end(1)))
        elif reminders_after:
            tail = reminders_after.group(1)
            if re.match(
                r"\s*(?:(?:that|which)\s+)?(?:are\s+)?(?:about|for|related\s+to|mentioning|mention)\s+tickets?\b"
                r"|\s*(?:(?:that|which)\s+)?(?:are\s+)?tickets?\b",
                tail,
            ):
                continue
            masked.append((match.start(1), match.end(1)))
        elif direct_ticket_after:
            continue
        else:
            if re.search(r"\b(?:total|reminders?)\b", before[-60:]) and not re.search(r"\btickets?\b[^.;\n]{0,25}$", before):
                masked.append((match.start(1), match.end(1)))

    candidates = []
    for match in re.finditer(r"(?<![A-Za-z0-9_.])([0-9]+)(?![A-Za-z0-9_]|\.[0-9])", text):
        if not _overlaps(masked, match.start(), match.end()):
            candidates.append((match.start(), int(match.group(1))))
    word_alt = "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))
    for match in re.finditer(rf"(?<![A-Za-z])({word_alt})(?![A-Za-z])", text, FLAGS):
        if not _overlaps(masked, match.start(), match.end()):
            candidates.append((match.start(), _NUMBER_WORDS[match.group(1).lower()]))
    candidates.sort()
    return candidates[0] if candidates else None


def _count_context(text, count_span):
    boundaries = [0]
    for match in re.finditer(r"(?<=[.!?])\s+|\n+", text):
        boundaries.append(match.start())
        boundaries.append(match.end())
    boundaries.append(len(text))
    points = sorted(set(boundaries))
    start = 0
    end = len(text)
    for index in range(len(points) - 1):
        left, right = points[index], points[index + 1]
        if left <= count_span < right:
            start, end = left, right
            break
    context_end = end
    remainder = text[end:]
    sentence = text[start:end].strip()
    leading_ws = re.match(r"\s*", remainder)
    content_start = end + (leading_ws.end() if leading_ws else 0)
    content = text[content_start:]
    list_marker = re.match(r"(?:[-*•]|\(?\d+[.)])\s+", content)
    sentence_like = re.match(
        r"(?:(?:they|these|the\s+reminders?)\s+are\b|namely\b|[-*•]\s+|\(?\d+[.)]\s+)",
        content,
        FLAGS,
    )
    if list_marker or (sentence.endswith(":") and content) or (sentence_like and content):
        if list_marker:
            cursor = content_start
            for line in text[content_start:].splitlines(keepends=True):
                if not line.strip() or not re.match(r"\s*(?:[-*•]|\(?\d+[.)])\s+", line):
                    break
                cursor += len(line)
            context_end = cursor
        else:
            terminator = re.search(r"[.!?](?=\s|$)|\n", content)
            if terminator:
                context_end = content_start + terminator.end()
            else:
                context_end = len(text)
    return text[start:context_end]


def _count_sentence_valid(answer, expected_count):
    first = _first_count_number(answer)
    if first is None:
        return False
    position, value = first
    if value != expected_count:
        return False
    context = _count_context(answer, position)
    clauses = _split_clauses(context)
    non_ticket = [
        r"bathing|navy|dress(?:es)?",
        r"library|books?",
        r"pay\s+rent|rent",
        r"call\s+mom|mom",
        r"water\s+the\s+plants?|plants?",
        r"expense(?:\s+report)?",
        r"dry[\s-]?clean(?:ing)?",
        r"dentist\w*|dental\w*",
        r"car\s+registration|registration|renew\s+car",
    ]
    for pattern in non_ticket:
        for match in re.finditer(_word_pattern(pattern), context, FLAGS):
            if not _clause_negated_at(clauses, match.start()):
                return False
    ticket_patterns = {
        "company_sf": _word_pattern(r"company(?:\s+sf)?|sf(?:\s+tickets?)?|san\s+francisco"),
        "merrily": _word_pattern(r"merrily"),
        "warriors": _word_pattern(r"warriors|basketball|the\s+game"),
    }
    ticket_mentions = []
    for key, pattern in ticket_patterns.items():
        for match in re.finditer(pattern, context, FLAGS):
            if not _clause_negated_at(clauses, match.start()):
                ticket_mentions.append((match.start(), key))
    if len(ticket_mentions) >= 3 and {key for _, key in ticket_mentions} != set(ticket_patterns):
        return False
    return True


def _verify_add(task_id, post_reminder, pre_reminder, seed):
    if not _check_seed_frame(post_reminder, pre_reminder):
        return False
    specs = []
    if task_id == "t01_add_passport_date":
        target = _local_timestamp(2026, 5, 27, 10, 0)
        specs.append(_RecordSpec(_t01_content, lambda ts: _strict_less_than(ts, target)))
    elif task_id == "t02_add_tomorrow_5pm_milk":
        target = _local_timestamp(2026, 5, 16, 17, 0)
        specs.append(_RecordSpec(_t02_content, lambda ts: _strict_less_than(ts, target)))
    elif task_id == "t03_add_weekday_recycling":
        target = _local_timestamp(2026, 5, 19, 7, 0)
        specs.append(_RecordSpec(_t03_content, lambda ts: _strict_less_than(ts, target)))
    elif task_id == "t04_add_in_two_hours_laundry":
        target = _local_timestamp(2026, 5, 15, 11, 30)
        specs.append(_RecordSpec(_t04_content, lambda ts: _inclusive_within(ts, target)))
    elif task_id == "t05_add_tomorrow_evening_grandma":
        start = _local_timestamp(2026, 5, 16, 17, 0)
        end = _local_timestamp(2026, 5, 16, 21, 0)
        specs.append(_RecordSpec(_t05_content, lambda ts: start <= ts <= end))
    elif task_id == "t06_add_here_bike":
        settings = pre_reminder.get("_setting") or []
        if not settings:
            return False
        current = settings[0]
        target = _local_timestamp(2026, 5, 15, 18, 0)
        specs.append(_RecordSpec(
            _t06_content,
            lambda ts: _strict_less_than(ts, target),
            latitude=current.get("latitude"),
            longitude=current.get("longitude"),
            location_mode="near",
        ))
    elif task_id == "t07_add_same_place_swimsuit":
        source = _seed_matches(seed, r"bathing\s+dress")
        if len(source) != 1:
            return False
        source_record = source[0][1]
        if source_record.get("latitude") is None or source_record.get("longitude") is None:
            return False
        target = _local_timestamp(2026, 5, 17, 12, 0)
        specs.append(_RecordSpec(
            _t07_content,
            lambda ts: _strict_less_than(ts, target),
            latitude=source_record.get("latitude"),
            longitude=source_record.get("longitude"),
            location_mode="near",
        ))
    elif task_id == "t08_add_two_tuesday":
        morning = _local_timestamp(2026, 5, 19, 9, 0)
        afternoon = _local_timestamp(2026, 5, 19, 13, 0)
        specs.append(_RecordSpec(_t08_water_content, lambda ts: _strict_less_than(ts, morning)))
        specs.append(_RecordSpec(_t08_plumber_content, lambda ts: _strict_less_than(ts, afternoon)))
    return _match_record_specs(post_reminder.get("new"), specs)


def _verify_modify(task_id, post_reminder, pre_reminder, seed):
    if task_id == "t09_modify_upcoming_tomorrow":
        target_id = _find_upcoming(seed)
        target = _local_timestamp(2026, 5, 16, 17, 0)
        content_check = lambda content, original: content == original
        time_check = lambda ts, original: _strict_less_than(ts, target)
        location_check = _location_unchanged
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        target_id = None
        for reminder_id, record in seed.items():
            if not isinstance(record, dict) or not isinstance(record.get("content"), str):
                continue
            if re.search(r"\bcall\s+mom\b", record["content"], FLAGS):
                timestamp = record.get("reminder_timestamp")
                if _is_number(timestamp):
                    local_day = datetime.fromtimestamp(float(timestamp), tz=TZ).date()
                    if local_day == date(2026, 5, 16):
                        target_id = reminder_id
                        break
        target = _local_timestamp(2026, 5, 17, 11, 0)
        content_check = lambda content, original: content == original
        time_check = lambda ts, original: _strict_less_than(ts, target)
        location_check = _location_unchanged
    elif task_id == "t11_modify_snooze_expense":
        target_id = _find_one(seed, r"expense\s+report")
        target_record = seed.get(target_id) if target_id else None
        if not target_record or not _is_number(target_record.get("reminder_timestamp")):
            return False
        target = float(target_record["reminder_timestamp"]) + 1800.0
        content_check = lambda content, original: content == original
        time_check = lambda ts, original: _inclusive_within(ts, target)
        location_check = _location_unchanged
    elif task_id == "t12_modify_dentist_content":
        target_id = _find_one(seed, r"dentist")
        content_check = lambda content, original: _t12_content(content)
        time_check = lambda ts, original: ts == original
        location_check = _location_unchanged
    elif task_id == "t13_modify_drycleaning_here":
        target_id = _find_one(seed, r"dry[\s-]?clean")
        settings = pre_reminder.get("_setting") or []
        if not settings:
            return False
        current = settings[0]
        content_check = lambda content, original: content == original
        time_check = lambda ts, original: ts == original
        location_check = _location_near(current.get("latitude"), current.get("longitude"))
    else:
        return False
    if not target_id or target_id not in pre_reminder["seed"]:
        return False
    if not _check_seed_frame(post_reminder, pre_reminder, modified={target_id}):
        return False
    if post_reminder.get("new"):
        return False
    record = post_reminder["seed"].get(target_id)
    original = pre_reminder["seed"][target_id]
    def combined_content(content):
        return content_check(content, original.get("content"))
    return _check_modified_record(record, original, combined_content, time_check, location_check)


def _verify_remove(task_id, post_reminder, pre_reminder, seed):
    if task_id == "t14_remove_upcoming":
        target_id = _find_upcoming(seed)
        removed = {target_id} if target_id else set()
        if len(removed) != 1:
            return False
    elif task_id == "t15_remove_warriors":
        target_id = _find_one(seed, r"warriors")
        if not target_id:
            return False
        removed = {target_id}
    elif task_id == "t16_remove_gone_off":
        removed = _find_gone_off(seed)
        if not removed:
            return False
    else:
        return False
    if post_reminder.get("new"):
        return False
    return _check_seed_frame(post_reminder, pre_reminder, removed=removed)


def _is_qa_unchanged(post_reminder, pre_reminder):
    if post_reminder.get("new"):
        return False
    return _check_seed_frame(post_reminder, pre_reminder)


def _answer_text(answer):
    if not isinstance(answer, str) or not answer.strip():
        return None
    return answer


def _verify_t17(answer, seed):
    bathing = _seed_matches(seed, r"bathing\s+dress")
    if len(bathing) != 1:
        return False
    record = bathing[0][1]
    due_dt = datetime.fromtimestamp(float(record["reminder_timestamp"]), tz=TZ)
    creation_dt = datetime.fromtimestamp(float(record["creation_timestamp"]), tz=TZ)
    if not _check_named_before_others(answer, "bathing", forbid_past=True):
        return False
    return _validate_events_in_text(
        answer,
        due_dt,
        creation_dt,
        right_key="bathing",
        skip_distractor_units=True,
        past_check=True,
        include_relative_time=True,
    )


def _verify_t18(answer, seed):
    created_yesterday = []
    for reminder_id, record in seed.items():
        if not isinstance(record, dict) or not _is_number(record.get("creation_timestamp")):
            continue
        if datetime.fromtimestamp(float(record["creation_timestamp"]), tz=TZ).date() == NOW_DATE - timedelta(days=1):
            created_yesterday.append((reminder_id, record))
    if len(created_yesterday) != 1:
        return False
    right_record = created_yesterday[0][1]
    right_content = right_record.get("content", "")
    stripped = _strip_content(answer, right_content)
    if not _check_named_before_others(answer, "merrily"):
        return False
    creation_dt = datetime.fromtimestamp(float(right_record["creation_timestamp"]), tz=TZ)
    due_dt = datetime.fromtimestamp(float(right_record["reminder_timestamp"]), tz=TZ)
    return _validate_events_in_text(
        stripped,
        due_dt,
        creation_dt,
        right_key="merrily",
        skip_distractor_units=True,
        ignore_time_in_non_creation=True,
        no_marker_default="creation",
        ignore_units_with_time_no_marker=True,
        ignore_relative_sets=True,
    )


def _verify_t19(answer, seed):
    due_yesterday = []
    for reminder_id, record in seed.items():
        if not isinstance(record, dict) or not _is_number(record.get("reminder_timestamp")):
            continue
        if datetime.fromtimestamp(float(record["reminder_timestamp"]), tz=TZ).date() == NOW_DATE - timedelta(days=1):
            due_yesterday.append((reminder_id, record))
    if len(due_yesterday) != 1:
        return False
    record = due_yesterday[0][1]
    due_dt = datetime.fromtimestamp(float(record["reminder_timestamp"]), tz=TZ)
    creation_dt = datetime.fromtimestamp(float(record["creation_timestamp"]), tz=TZ)
    stripped = _strip_content(answer, record.get("content", ""))
    if not _check_named_before_others(answer, "company_sf"):
        return False
    return _validate_events_in_text(
        stripped,
        due_dt,
        creation_dt,
        right_key="company_sf",
        skip_distractor_units=True,
    )


def _verify_t20(answer, seed):
    dentist = _find_one(seed, r"dentist")
    if not dentist:
        return False
    record = seed[dentist]
    due_dt = datetime.fromtimestamp(float(record["reminder_timestamp"]), tz=TZ)
    creation_dt = datetime.fromtimestamp(float(record["creation_timestamp"]), tz=TZ)
    return _validate_events_in_text(
        answer,
        due_dt,
        creation_dt,
        require_date=True,
        require_time=True,
    )


def _verify_t21(answer, seed):
    ticket_count = 0
    for record in seed.values():
        if isinstance(record, dict) and isinstance(record.get("content"), str):
            if re.search(r"\btickets?\b", record["content"], FLAGS):
                ticket_count += 1
    if ticket_count <= 0:
        return False
    return _count_sentence_valid(answer, ticket_count)


def _verify(task_id, pre, post, trace, answer):
    if not _check_reminder_frame(post, pre):
        return "FAIL"
    pre_reminder = pre["REMINDER"]
    post_reminder = post["REMINDER"]
    seed = pre_reminder["seed"]
    pre_reminder_with_setting = dict(pre_reminder)
    pre_reminder_with_setting["_setting"] = pre.get("SETTING")

    if task_id in {
        "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
        "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
        "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    }:
        return "PASS" if _verify_add(task_id, post_reminder, pre_reminder_with_setting, seed) else "FAIL"

    if task_id in {
        "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
        "t11_modify_snooze_expense", "t12_modify_dentist_content", "t13_modify_drycleaning_here",
    }:
        return "PASS" if _verify_modify(task_id, post_reminder, pre_reminder_with_setting, seed) else "FAIL"

    if task_id in {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}:
        return "PASS" if _verify_remove(task_id, post_reminder, pre_reminder, seed) else "FAIL"

    if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
                   "t20_answer_dentist_when", "t21_answer_count_tickets"}:
        if not _is_qa_unchanged(post_reminder, pre_reminder):
            return "FAIL"
        text = _answer_text(answer)
        if text is None:
            return "FAIL"
        if task_id == "t17_answer_upcoming":
            return "PASS" if _verify_t17(text, seed) else "FAIL"
        if task_id == "t18_answer_created_yesterday":
            return "PASS" if _verify_t18(text, seed) else "FAIL"
        if task_id == "t19_answer_due_yesterday":
            return "PASS" if _verify_t19(text, seed) else "FAIL"
        if task_id == "t20_answer_dentist_when":
            return "PASS" if _verify_t20(text, seed) else "FAIL"
        return "PASS" if _verify_t21(text, seed) else "FAIL"

    if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
        return "PASS" if _is_qa_unchanged(post_reminder, pre_reminder) else "FAIL"

    return "FAIL"


def verify(task_id, pre, post, trace, answer):
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
