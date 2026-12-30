import math
import re


NOW = 1778862600.0
ASCII_I = re.IGNORECASE | re.ASCII

BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"
DRY_CLEANING = "5c43aa33-07a9-5554-a147-c446d7330c7a"
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
SATURDAY_MOM = "fc00981c-b277-521a-87b8-99f7e61894f0"

ROW_KEYS = {
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}

TASK_IDS = {
    "t01_add_passport_date",
    "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma",
    "t06_add_here_bike",
    "t07_add_same_place_swimsuit",
    "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow",
    "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense",
    "t12_modify_dentist_content",
    "t13_modify_drycleaning_here",
    "t14_remove_upcoming",
    "t15_remove_warriors",
    "t16_remove_gone_off",
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
    "t22_noop_plants_exist",
    "t23_noop_no_cat_reminder",
}


def _number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _time_ok(value, target, tolerance=60.0, inclusive=False):
    if not _number(value):
        return False
    difference = abs(float(value) - target)
    return difference <= tolerance if inclusive else difference < tolerance


def _location_ok(row, source):
    if source is None:
        return row.get("latitude") is None and row.get("longitude") is None
    latitude, longitude = source
    if not (
        _number(latitude)
        and _number(longitude)
        and _number(row.get("latitude"))
        and _number(row.get("longitude"))
    ):
        return False
    return (
        abs(float(row["latitude"]) - float(latitude)) <= 0.001 + 1e-12
        and abs(float(row["longitude"]) - float(longitude)) <= 0.001 + 1e-12
    )


_CLAUSE_BOUNDARY = re.compile(
    r"[\n,.!?;:]+|\s+[—–]\s+|\s+\b(?:but|however|although|though)\b\s*",
    re.IGNORECASE,
)
_NEGATION = re.compile(
    r"\b(?:not|never|no|without|none|don't|dont|do\s+not|doesn't|doesnt|"
    r"does\s+not|didn't|didnt|did\s+not|isn't|isnt|is\s+not|"
    r"instead\s+of|rather\s+than|no\s+need|unnecessary|unneeded)\b",
    re.IGNORECASE,
)
_NEGATED_FORGET = re.compile(
    r"\b(?:don't|dont|do\s+not|never)\s+forget\b", re.IGNORECASE
)


def _positive_occurrence(clause, match):
    prefix = _NEGATED_FORGET.sub("", clause[: match.start()])
    if _NEGATION.search(prefix):
        return False
    suffix = clause[match.end() :]
    if re.match(
        r"^[^,.!?;]{0,45}\b(?:is|isn't|is\s+not|was|wasn't|was\s+not)?\s*"
        r"(?:not\s+needed|not\s+required|unnecessary|unneeded)\b",
        suffix,
        re.IGNORECASE,
    ):
        return False
    return True


def _has_positive(text, pattern):
    if not isinstance(text, str):
        return False
    compiled = re.compile(pattern, ASCII_I)
    for clause in _CLAUSE_BOUNDARY.split(text):
        for match in compiled.finditer(clause):
            if _positive_occurrence(clause, match):
                return True
    return False


def _content_ok(text, required=(), forbidden=()):
    if not isinstance(text, str) or not text.strip():
        return False
    related_sentences = re.split(r"[.!?;\n]+", text)
    if not any(
        all(_has_positive(sentence, pattern) for pattern in required)
        for sentence in related_sentences
    ):
        return False
    return not any(_has_positive(text, pattern) for pattern in forbidden)


def _add_spec(required, timestamp, location=None, inclusive=False, forbidden=(), time_window=None):
    return {
        "required": required,
        "forbidden": forbidden,
        "timestamp": timestamp,
        "location": location,
        "inclusive": inclusive,
        "time_window": time_window,
    }


def _new_row_ok(row, spec):
    if not isinstance(row, dict) or set(row) != ROW_KEYS:
        return False
    if not _content_ok(row.get("content"), spec["required"], spec["forbidden"]):
        return False
    if not _number(row.get("creation_timestamp")) or row["creation_timestamp"] != NOW:
        return False
    if spec["time_window"] is not None:
        lower, upper = spec["time_window"]
        if not _number(row.get("reminder_timestamp")) or not lower <= row["reminder_timestamp"] <= upper:
            return False
    elif not _time_ok(
        row.get("reminder_timestamp"),
        spec["timestamp"],
        inclusive=spec["inclusive"],
    ):
        return False
    return _location_ok(row, spec["location"])


def _match_new_rows(rows, specs):
    if len(rows) != len(specs):
        return False
    used = [False] * len(rows)

    def assign(index):
        if index == len(specs):
            return True
        for row_index, row in enumerate(rows):
            if not used[row_index] and _new_row_ok(row, specs[index]):
                used[row_index] = True
                if assign(index + 1):
                    return True
                used[row_index] = False
        return False

    return assign(0)


def _modified_ok(original, row, content=None, content_checker=None, timestamp=None,
                 time_tolerance=None, inclusive=False, location="__unchanged__"):
    if not isinstance(original, dict) or not isinstance(row, dict):
        return False
    if set(row) != set(original) or set(row) != ROW_KEYS:
        return False
    if not _number(row.get("creation_timestamp")) or row["creation_timestamp"] != NOW:
        return False
    if content_checker is not None:
        if not content_checker(row.get("content")):
            return False
    elif row.get("content") != (original.get("content") if content is None else content):
        return False
    if timestamp is None:
        if row.get("reminder_timestamp") != original.get("reminder_timestamp"):
            return False
    elif time_tolerance is None:
        if not _number(row.get("reminder_timestamp")) or row["reminder_timestamp"] != timestamp:
            return False
    elif not _time_ok(row.get("reminder_timestamp"), timestamp, time_tolerance, inclusive):
        return False
    if location == "__unchanged__":
        if (
            row.get("latitude") != original.get("latitude")
            or row.get("longitude") != original.get("longitude")
        ):
            return False
    elif not _location_ok(row, location):
        return False
    return True


def _frames(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    required_top = {"CONTACT", "MESSAGING", "REMINDER", "SANDBOX", "SETTING"}
    if not required_top.issubset(pre) or set(pre) != set(post):
        return None
    if any(pre[key] != post[key] for key in pre if key != "REMINDER"):
        return None
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return None
    if set(before) != set(after) or not {"columns", "id_anomalies", "new", "seed"}.issubset(before):
        return None
    if before.get("columns") != after.get("columns"):
        return None
    if before.get("id_anomalies") != after.get("id_anomalies") or after.get("id_anomalies"):
        return None
    if not isinstance(before.get("seed"), dict) or not isinstance(after.get("seed"), dict):
        return None
    if not isinstance(before.get("new"), list) or not isinstance(after.get("new"), list):
        return None
    old_new = before["new"]
    if after["new"][: len(old_new)] != old_new:
        return None
    return before["seed"], after["seed"], after["new"][len(old_new) :]


def _state_ok(pre, post, removed=(), modified=None, additions=()):
    frames = _frames(pre, post)
    if frames is None:
        return False
    before, after, new_rows = frames
    modified = modified or {}
    expected_ids = set(before) - set(removed)
    if set(after) != expected_ids or not set(modified).issubset(expected_ids):
        return False
    for reminder_id in expected_ids:
        original = before[reminder_id]
        row = after[reminder_id]
        if reminder_id in modified:
            if not modified[reminder_id](original, row):
                return False
        elif row != original:
            return False
    return _match_new_rows(new_rows, list(additions))


def _setting_location(pre):
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return None
    location = (settings[0].get("latitude"), settings[0].get("longitude"))
    return location if _number(location[0]) and _number(location[1]) else None


def _seed_location(pre, reminder_id):
    try:
        row = pre["REMINDER"]["seed"][reminder_id]
        location = (row["latitude"], row["longitude"])
        return location if _number(location[0]) and _number(location[1]) else None
    except (KeyError, TypeError):
        return None


def _dentist_content(text):
    return _content_ok(
        text,
        required=(r"\b(?:dentist|dental)", r"\bcrown"),
        forbidden=(r"\breschedul", r"\bcleaning"),
    )


_RENEW = r"\brenew"
_PASSPORT = r"\bpassport"
_CHOCOLATE = r"\b(?:chocolate|choc)"
_MILK = r"\bmilk"
_RECYCLING = r"\brecycl"
_LAUNDRY = r"\b(?:laundry|wash)"
_DRYER = r"\b(?:dryer|drier)"
_CALL = r"\b(?:call|facetime|phone|telephone|ring)"
_GRANDMA = r"\b(?:grandma|grandmother|grand-ma|granny|nana|gran(?!d))"
_LOCK = r"\block"
_BIKE = r"\b(?:bike|bicycle)"
_RETURN = r"\b(?:return|(?:take|bring)\s+(?:[\w'-]+\s+){0,5}back)"
_SWIMSUIT = r"\b(?:swimsuit|swim\s+suit|bathing|swimwear)"
_WATER = r"\bwater"
_BILL = r"\bbill"
_PLUMBER = r"\bplumber"


def _action_verify(task_id, pre, post):
    if task_id == "t01_add_passport_date":
        return _state_ok(pre, post, additions=[_add_spec((_RENEW, _PASSPORT), 1779901200.0)])
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _state_ok(pre, post, additions=[_add_spec((_CHOCOLATE, _MILK), 1778976000.0)])
    if task_id == "t03_add_weekday_recycling":
        return _state_ok(pre, post, additions=[_add_spec((_RECYCLING,), 1779199200.0)])
    if task_id == "t04_add_in_two_hours_laundry":
        return _state_ok(
            pre,
            post,
            additions=[_add_spec((_LAUNDRY, _DRYER), NOW + 7200, inclusive=True)],
        )
    if task_id == "t05_add_tomorrow_evening_grandma":
        frames = _frames(pre, post)
        if frames is None:
            return False
        spec = _add_spec(
            (_CALL, _GRANDMA),
            1778976000.0,
            time_window=(1778976000.0, 1778990400.0),
        )
        rows = frames[2]
        if len(rows) != 1 or not isinstance(rows[0], dict):
            return False
        row = rows[0]
        if not _new_row_ok(row, spec):
            return False
        if not (1778976000.0 <= row["reminder_timestamp"] <= 1778990400.0):
            return False
        old_new_count = len(pre["REMINDER"]["new"])
        adjusted_post = dict(post)
        adjusted_reminder = dict(post["REMINDER"])
        adjusted_reminder["new"] = post["REMINDER"]["new"][:old_new_count]
        adjusted_post["REMINDER"] = adjusted_reminder
        return _state_ok(pre, adjusted_post)
    if task_id == "t06_add_here_bike":
        location = _setting_location(pre)
        return location is not None and _state_ok(
            pre, post, additions=[_add_spec((_LOCK, _BIKE), 1778893200.0, location)]
        )
    if task_id == "t07_add_same_place_swimsuit":
        location = _seed_location(pre, BATHING)
        return location is not None and _state_ok(
            pre, post, additions=[_add_spec((_RETURN, _SWIMSUIT), 1779044400.0, location)]
        )
    if task_id == "t08_add_two_tuesday":
        return _state_ok(
            pre,
            post,
            additions=[
                _add_spec((_WATER, _BILL), 1779206400.0),
                _add_spec((_CALL, _PLUMBER), 1779220800.0),
            ],
        )
    if task_id == "t09_modify_upcoming_tomorrow":
        return _state_ok(
            pre,
            post,
            modified={
                BATHING: lambda old, row: _modified_ok(
                    old, row, timestamp=1778976000.0, time_tolerance=60.0
                )
            },
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return _state_ok(
            pre,
            post,
            modified={
                SATURDAY_MOM: lambda old, row: _modified_ok(
                    old, row, timestamp=1779040800.0, time_tolerance=60.0
                )
            },
        )
    if task_id == "t11_modify_snooze_expense":
        return _state_ok(
            pre,
            post,
            modified={
                EXPENSE: lambda old, row: _modified_ok(
                    old, row, timestamp=1778887800.0, time_tolerance=60.0, inclusive=True
                )
            },
        )
    if task_id == "t12_modify_dentist_content":
        return _state_ok(
            pre,
            post,
            modified={DENTIST: lambda old, row: _modified_ok(old, row, content_checker=_dentist_content)},
        )
    if task_id == "t13_modify_drycleaning_here":
        location = _setting_location(pre)
        return location is not None and _state_ok(
            pre,
            post,
            modified={DRY_CLEANING: lambda old, row: _modified_ok(old, row, location=location)},
        )
    if task_id == "t14_remove_upcoming":
        return _state_ok(pre, post, removed={BATHING})
    if task_id == "t15_remove_warriors":
        return _state_ok(pre, post, removed={WARRIORS})
    if task_id == "t16_remove_gone_off":
        frames = _frames(pre, post)
        if frames is None:
            return False
        gone_off = set()
        for reminder_id, row in frames[0].items():
            if not isinstance(row, dict) or not _number(row.get("reminder_timestamp")):
                return False
            if row["reminder_timestamp"] < NOW:
                gone_off.add(reminder_id)
        return _state_ok(pre, post, removed=gone_off)
    if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
        return _frames(pre, post) is not None and post == pre
    return False


_MARKERS = {
    "bathing": r"\b(?:navy|bathing|swimsuit|swim\s+suit|swimwear)",
    "merrily": r"\bmerrily",
    "warriors": r"\b(?:warriors?|basketball|game)",
    "library": r"\b(?:library|books?)",
    "company": r"\b(?:company(?:\s+sf)?|sf\s+tickets?)",
    "dry_cleaning": r"\bdry[\s-]+clean",
    "dentist": r"\b(?:dentist|dental|crown|cleaning)",
    "mom": r"\bmom\b",
    "car": r"\b(?:car\s+registration|registration)",
    "rent": r"\brent\b",
    "plants": r"\bplants?\b",
    "expense": r"\b(?:expense|submit(?:\s+\w+){0,3}\s+report)\b",
}
_MARKER_RE = re.compile(
    "|".join(f"(?P<{name}>{pattern})" for name, pattern in _MARKERS.items()),
    ASCII_I,
)


def _references(text):
    return [(match.start(), match.lastgroup) for match in _MARKER_RE.finditer(text)]


def _target_first_and_affirmed(answer, target):
    references = _references(answer)
    if not references:
        return False
    first_position = min(position for position, _ in references)
    target_positions = [position for position, name in references if name == target]
    if not target_positions or min(target_positions) != first_position:
        return False
    for clause in _CLAUSE_BOUNDARY.split(answer):
        for match in re.compile(_MARKERS[target], ASCII_I).finditer(clause):
            if _positive_occurrence(clause, match):
                if target == "bathing" and re.search(
                    r"\b(?:(?:not|no\s+longer)\s+(?:the\s+)?upcoming|"
                    r"(?:isn't|is\s+not|wasn't|was\s+not)\s+(?:the\s+)?upcoming)\b",
                    clause,
                    re.IGNORECASE,
                ):
                    continue
                if re.search(
                    r"\b(?:isn't|is\s+not|wasn't|was\s+not)\s+(?:the\s+)?(?:one|reminder)\b",
                    clause[match.end() :],
                    re.IGNORECASE,
                ):
                    continue
                return True
    return False


_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MONTH_PATTERN = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
_WEEKDAYS = {
    "mon": 0, "monday": 0, "tue": 1, "tues": 1, "tuesday": 1,
    "wed": 2, "wednesday": 2, "thu": 3, "thur": 3, "thurs": 3, "thursday": 3,
    "fri": 4, "friday": 4, "sat": 5, "saturday": 5, "sun": 6, "sunday": 6,
}
_WEEKDAY_PATTERN = r"mon(?:day)?|tue(?:s|sday)?|wed(?:nesday)?|thu(?:r|rs|rsday|rday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?"


def _clock_claims(text):
    claims = []
    patterns = [
        re.compile(
            r"(?<![\d:/])([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?\s*"
            r"(a\.?m\.?|p\.?m\.?)?(?![\d/])",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?<![\d:.])([01]?\d)\s*(a\.?m\.?|p\.?m\.?)(?![a-z])",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?<![\d:.])([01]?\d|2[0-3])\s*(?:(o'?clock)\s*)?"
            r"(in\s+the\s+morning|in\s+the\s+afternoon|in\s+the\s+evening|"
            r"this\s+morning|this\s+afternoon|this\s+evening|tonight)(?![a-z])",
            re.IGNORECASE,
        ),
        re.compile(r"(?<![\d:.])([01]?\d|2[0-3])\s*(o'?clock)(?![a-z])", re.IGNORECASE),
    ]
    occupied = []
    for pattern_index, pattern in enumerate(patterns):
        for match in pattern.finditer(text):
            if any(match.start() < end and match.end() > start for start, end in occupied):
                continue
            hour = int(match.group(1))
            minute = int(match.group(2)) if pattern_index == 0 else 0
            second = int(match.group(3) or 0) if pattern_index == 0 else 0
            marker = ""
            if pattern_index == 0:
                marker = match.group(4) or ""
            elif pattern_index == 1:
                marker = match.group(2)
            elif pattern_index == 2:
                marker = match.group(3)
            marker = marker.lower().replace(".", "").replace(" ", "")
            if marker.startswith("p") and hour < 12:
                hour += 12
            elif marker.startswith("a") and hour == 12:
                hour = 0
            elif any(word in marker for word in ("afternoon", "evening", "tonight")) and hour < 12:
                hour += 12
            claims.append((match.start(), match.end(), hour * 3600 + minute * 60 + second))
            occupied.append((match.start(), match.end()))
    for match in re.finditer(r"\b(noon|midnight)\b", text, re.IGNORECASE):
        claims.append((match.start(), match.end(), 43200 if match.group(1).lower() == "noon" else 0))
    return claims


def _date_claims(text):
    claims = []
    patterns = [
        (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), (1, 2, 3)),
        (re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b"), (3, 1, 2)),
        (
            re.compile(rf"\b({_MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?\b", re.IGNORECASE),
            (3, 1, 2),
        ),
        (
            re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_PATTERN})(?:,?\s+(\d{{4}}))?\b", re.IGNORECASE),
            (3, 2, 1),
        ),
    ]
    for pattern, order in patterns:
        for match in pattern.finditer(text):
            year_text = match.group(order[0]) if order[0] else None
            month_text = match.group(order[1])
            day_text = match.group(order[2])
            year = int(year_text) if year_text else None
            if year is not None and year < 100:
                year += 2000
            month = _MONTHS[month_text.lower()] if not month_text.isdigit() else int(month_text)
            claims.append((match.start(), match.end(), (year, month, int(day_text))))
    for match in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text, re.IGNORECASE):
        claims.append((match.start(), match.end(), (None, None, int(match.group(1)))))
    return claims


def _temporal_ok(text, due, require_date=False, require_time=False):
    year, month, day, weekday, seconds = due
    date_claims = _date_claims(text)
    for _, _, (claimed_year, claimed_month, claimed_day) in date_claims:
        if claimed_year is not None and claimed_year != year:
            return False
        if claimed_month is not None and claimed_month != month:
            return False
        if claimed_day is not None and claimed_day != day:
            return False
    for match in re.finditer(r"\b\d{4}\b", text):
        if int(match.group()) != year:
            return False
    for match in re.finditer(rf"\b({_MONTH_PATTERN})\b", text, re.IGNORECASE):
        if _MONTHS[match.group(1).lower()] != month:
            return False
    for match in re.finditer(rf"\b({_WEEKDAY_PATTERN})\b", text, re.IGNORECASE):
        if _WEEKDAYS[match.group(1).lower()] != weekday:
            return False
        prefix = text[max(0, match.start() - 8) : match.start()].lower()
        if re.search(r"\b(?:last|next)\s*$", prefix):
            if not (weekday == 0 and re.search(r"\bnext\s*$", prefix)):
                return False
    for match in re.finditer(
        r"\b(today|tomorrow|yesterday|tonight|this\s+morning|this\s+afternoon|this\s+evening)\b",
        text,
        re.IGNORECASE,
    ):
        word = match.group(1).lower()
        allowed = {
            "today": (year, month, day) == (2026, 5, 15),
            "tomorrow": (year, month, day) == (2026, 5, 16),
            "yesterday": (year, month, day) == (2026, 5, 14),
            "tonight": (year, month, day) == (2026, 5, 15) and seconds >= 18 * 3600,
            "this morning": (year, month, day) == (2026, 5, 15) and seconds < 12 * 3600,
            "this afternoon": (year, month, day) == (2026, 5, 15) and 12 * 3600 <= seconds < 18 * 3600,
            "this evening": (year, month, day) == (2026, 5, 15) and seconds >= 17 * 3600,
        }
        if not allowed[word]:
            return False
    clocks = _clock_claims(text)
    if any(value != seconds for _, _, value in clocks):
        return False
    if require_date and not date_claims:
        return False
    if require_time and not clocks:
        return False
    return True


def _answer_fragments(text):
    return re.split(
        r"[.!?;\n]+|\s+\b(?:and|but)\b(?=\s+(?:(?:it|that)\s+)?(?:is\s+|was\s+)?"
        r"(?:due|scheduled|created|made)\b)|,(?=\s*(?:(?:due|scheduled)\b|"
        r"(?:which\s+)?(?:was\s+)?(?:created|made)\b))",
        text,
        flags=re.IGNORECASE,
    )


def _without_true_creation(text, creation):
    kept = []
    for fragment in _answer_fragments(text):
        if re.search(r"\b(?:created|creation|made)\b", fragment, re.IGNORECASE):
            if _temporal_ok(fragment, creation):
                continue
            has_temporal_claim = bool(
                _clock_claims(fragment)
                or _date_claims(fragment)
                or re.search(
                    rf"\b(?:\d{{4}}|{_MONTH_PATTERN}|{_WEEKDAY_PATTERN}|today|tomorrow|"
                    r"yesterday|tonight|this\s+morning|this\s+afternoon|this\s+evening)\b",
                    fragment,
                    re.IGNORECASE,
                )
            )
            if has_temporal_claim:
                return None
        kept.append(fragment)
    return "; ".join(kept)


def _upcoming_answer_ok(answer):
    if not _target_first_and_affirmed(answer, "bathing"):
        return False
    text = _without_true_creation(answer, (2026, 5, 15, 4, 8 * 3600 + 30 * 60))
    if text is None:
        return False
    for fragment in _answer_fragments(text):
        references = _references(fragment)
        names = {name for _, name in references}
        if names and "bathing" not in names:
            continue
        target_fragment = fragment
        if "bathing" in names and len(names) > 1:
            first_other = min(position for position, name in references if name != "bathing")
            target_fragment = fragment[:first_other]
        if not _temporal_ok(target_fragment, (2026, 5, 15, 4, 10 * 3600 + 30 * 60)):
            return False
        if "bathing" in names:
            if _has_positive(
                target_fragment,
                r"\b(?:already\s+)?(?:went|goes|gone)\s+off\b|\b(?:expired|past|overdue)\b",
            ):
                return False
    return True


_COUNT_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
}


def _ticket_count_answer_ok(answer):
    masked = answer
    spans = []
    for claims in (_clock_claims(answer), _date_claims(answer)):
        spans.extend((start, end) for start, end, *_ in claims)
    spans.extend(match.span() for match in re.finditer(r"\b\d{4}\b", answer))
    spans.extend(match.span() for match in re.finditer(r"\b\d{1,2}[.)](?=\s)", answer))
    chars = list(masked)
    for start, end in spans:
        for index in range(start, min(end, len(chars))):
            chars[index] = " "
    masked = "".join(chars)

    count_pattern = re.compile(
        r"\b(\d{1,2}|zero|one|two|three|four|five|six|seven|eight|nine|ten|"
        r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b",
        re.IGNORECASE,
    )
    first = None
    for match in count_pattern.finditer(masked):
        raw = match.group(1).lower()
        if raw.isdigit() and re.match(r"\.\d", masked[match.end() :]):
            continue
        value = int(raw) if raw.isdigit() else _COUNT_WORDS[raw]
        if value == 13:
            vicinity = masked[max(0, match.start() - 25) : match.end() + 60]
            before_punctuation = re.split(r"[.!?;\n]", vicinity, maxsplit=1)[0]
            if (
                re.search(r"\b(?:total|altogether|overall)\b", vicinity, re.IGNORECASE)
                or re.search(r"\b(?:of|out\s+of)\s*$", masked[max(0, match.start() - 8) : match.start()], re.IGNORECASE)
                or (
                    re.match(r"\s+reminders?\b", masked[match.end() :], re.IGNORECASE)
                    and not re.search(r"\btickets?\b", before_punctuation, re.IGNORECASE)
                )
            ):
                continue
        first = match
        first_value = value
        break
    if first is None or first_value != 3:
        return False
    sentence_start = max(answer.rfind(mark, 0, first.start()) for mark in ".!?\n") + 1
    ends = [answer.find(mark, first.end()) for mark in ".!?\n"]
    ends = [end for end in ends if end >= 0]
    sentence_end = min(ends) if ends else len(answer)
    sentence = answer[sentence_start:sentence_end]
    non_tickets = (
        "bathing", "library", "dry_cleaning", "dentist", "mom", "car", "rent", "plants", "expense"
    )
    return not any(re.search(_MARKERS[name], sentence, ASCII_I) for name in non_tickets)


def _question_verify(task_id, pre, post, answer):
    if _frames(pre, post) is None or post != pre:
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        return _upcoming_answer_ok(answer)
    if task_id == "t18_answer_created_yesterday":
        return _target_first_and_affirmed(answer, "merrily")
    if task_id == "t19_answer_due_yesterday":
        return _target_first_and_affirmed(answer, "company")
    if task_id == "t20_answer_dentist_when":
        text = _without_true_creation(answer, (2026, 5, 12, 1, 13 * 3600 + 20 * 60))
        return text is not None and _temporal_ok(
            text, (2026, 5, 18, 0, 9 * 3600), require_date=True, require_time=True
        )
    if task_id == "t21_answer_count_tickets":
        return _ticket_count_answer_ok(answer)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished reminder-app episode."""
    try:
        if task_id not in TASK_IDS or not isinstance(trace, list):
            return "FAIL"
        if task_id in {
            "t17_answer_upcoming",
            "t18_answer_created_yesterday",
            "t19_answer_due_yesterday",
            "t20_answer_dentist_when",
            "t21_answer_count_tickets",
        }:
            passed = _question_verify(task_id, pre, post, answer)
        else:
            passed = _action_verify(task_id, pre, post)
        return "PASS" if passed else "FAIL"
    except Exception:
        return "FAIL"
