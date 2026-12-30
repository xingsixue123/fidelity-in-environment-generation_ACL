import math
import re
import unicodedata


NOW = 1778862600.0
TIME_TOLERANCE = 60.0
LOCATION_TOLERANCE = 0.000001
TOOLS = {
    "add_reminder",
    "modify_reminder",
    "search_reminder",
    "remove_reminder",
    "get_current_timestamp",
    "timestamp_to_datetime_info",
    "datetime_info_to_timestamp",
    "shift_timestamp",
    "get_current_location",
}


def _norm(value):
    if not isinstance(value, str):
        return ""
    value = unicodedata.normalize("NFKC", value).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


def _answer_text(value):
    value = unicodedata.normalize("NFKC", value).lower()
    value = value.replace("a.m.", "am").replace("p.m.", "pm")
    return value.replace("’", "'")


def _close(actual, expected, tolerance=TIME_TOLERANCE):
    return (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and math.isfinite(actual)
        and abs(actual - expected) <= tolerance
    )


def _location_close(actual, expected):
    if actual is None or expected is None:
        return actual is None and expected is None
    return _close(actual, expected, LOCATION_TOLERANCE)


def _has(content, *groups, forbidden=()):
    text = _norm(content)
    return bool(text) and all(
        any(term in text for term in group) for group in groups
    ) and not any(term in text for term in forbidden)


def _addition(content, timestamp, latitude=None, longitude=None):
    return {
        "content": content,
        "creation_timestamp": NOW,
        "reminder_timestamp": timestamp,
        "latitude": latitude,
        "longitude": longitude,
    }


def _record_matches(actual, expected, added=False):
    if not isinstance(actual, dict):
        return False
    if added:
        allowed_keys = set(expected) | {"reminder_id"}
        if not set(actual).issubset(allowed_keys):
            return False
    elif set(actual) != set(expected):
        return False
    for key, wanted in expected.items():
        value = actual.get(key)
        if callable(wanted):
            if not wanted(value):
                return False
        elif key in {"creation_timestamp", "reminder_timestamp"}:
            if not _close(value, wanted):
                return False
        elif key in {"latitude", "longitude"}:
            if not _location_close(value, wanted):
                return False
        elif value != wanted:
            return False
    return True


def _additions_match(actual, expected):
    if len(actual) != len(expected):
        return False

    def match(index, remaining):
        if index == len(expected):
            return not remaining
        for position, record in enumerate(remaining):
            if _record_matches(record, expected[index], added=True):
                if match(index + 1, remaining[:position] + remaining[position + 1:]):
                    return True
        return False

    return match(0, list(actual))


def _state_ok(pre, post, removed=(), changed=None, added=()):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre) != set(post):
        return False
    if any(pre[key] != post[key] for key in pre if key != "REMINDER"):
        return False
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if set(before) != set(after):
        return False
    if any(before[key] != after[key] for key in before if key not in {"seed", "new"}):
        return False
    seed_before = before.get("seed")
    seed_after = after.get("seed")
    new_before = before.get("new")
    new_after = after.get("new")
    if not isinstance(seed_before, dict) or not isinstance(seed_after, dict):
        return False
    if not isinstance(new_before, list) or not isinstance(new_after, list) or new_before:
        return False
    removed = set(removed)
    changed = changed or {}
    if set(seed_after) != set(seed_before) - removed:
        return False
    if removed & set(changed):
        return False
    for reminder_id, old_record in seed_before.items():
        if reminder_id in removed:
            continue
        expected = dict(old_record)
        if reminder_id in changed:
            expected.update(changed[reminder_id])
        if not _record_matches(seed_after.get(reminder_id), expected):
            return False
    return _additions_match(new_after, list(added))


def _valid_trace(trace):
    if not isinstance(trace, list):
        return False
    for call in trace:
        if not isinstance(call, dict):
            return False
        if not isinstance(call.get("tool"), str) or not isinstance(call.get("args"), dict):
            return False
        if not isinstance(call.get("ok"), bool):
            return False
        if call["ok"] and call["tool"] not in TOOLS:
            return False
    return True


def _calls(trace, tool, reminder_id=None):
    result = []
    for call in trace:
        if call["tool"] != tool or not call["ok"]:
            continue
        if reminder_id is not None and call["args"].get("reminder_id") != reminder_id:
            continue
        result.append(call)
    return result


def _find_ids(pre, *terms):
    seed = pre["REMINDER"]["seed"]
    return [
        reminder_id
        for reminder_id, record in seed.items()
        if all(term in _norm(record.get("content")) for term in terms)
    ]


def _one_id(pre, *terms, timestamp=None):
    ids = _find_ids(pre, *terms)
    if timestamp is not None:
        ids = [
            reminder_id
            for reminder_id in ids
            if _close(pre["REMINDER"]["seed"][reminder_id].get("reminder_timestamp"), timestamp)
        ]
    return ids[0] if len(ids) == 1 else None


def _upcoming_id(pre):
    seed = pre["REMINDER"]["seed"]
    future = [
        (record.get("reminder_timestamp"), reminder_id)
        for reminder_id, record in seed.items()
        if isinstance(record.get("reminder_timestamp"), (int, float))
        and record["reminder_timestamp"] >= NOW
    ]
    return min(future)[1] if future else None


def _action(pre, post, trace, removed=(), changed=None, added=()):
    if len(_calls(trace, "add_reminder")) < len(added):
        return False
    for reminder_id in changed or {}:
        if not _calls(trace, "modify_reminder", reminder_id):
            return False
    for reminder_id in removed:
        if not _calls(trace, "remove_reminder", reminder_id):
            return False
    return _state_ok(pre, post, removed, changed, added)


def _time_mentions(answer):
    text = _answer_text(answer)
    times = []
    for match in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2})(?::\d{2})?\s*(am|pm)?", text):
        hour = int(match.group(1))
        minute = int(match.group(2))
        suffix = match.group(3)
        if suffix == "pm" and hour < 12:
            hour += 12
        elif suffix == "am" and hour == 12:
            hour = 0
        times.append((hour, minute))
    for match in re.finditer(r"(?<![:\d])(\d{1,2})\s*(am|pm)\b", text):
        hour = int(match.group(1))
        if match.group(2) == "pm" and hour < 12:
            hour += 12
        elif match.group(2) == "am" and hour == 12:
            hour = 0
        times.append((hour, 0))
    return times


def _time_if_mentioned(answer, hour, minute):
    times = _time_mentions(answer)
    if not times:
        return True
    if any(time not in {(hour, minute), (8, 30)} for time in times):
        return False
    return (hour, minute) in times or "creat" in _norm(answer) or "set up" in _norm(answer)


OTHER_CONTENT = {
    "bathing": ("bathing dress",),
    "merrily": ("merrily",),
    "company": ("company sf",),
    "expense": ("expense report",),
    "dry": ("dry cleaning",),
    "mom": ("call mom",),
    "plants": ("water the plants",),
    "dentist": ("dentist",),
    "warriors": ("warriors",),
    "rent": ("pay rent",),
    "registration": ("car registration",),
    "library": ("library", "return your books", "return the books"),
}


def _no_other_content(answer, allowed):
    text = _norm(answer)
    return not any(
        marker in text
        for name, markers in OTHER_CONTENT.items()
        if name != allowed
        for marker in markers
    )


def _created_day_not_contradicted(answer):
    text = _norm(answer)
    for match in re.finditer(r"\b(?:created|made|set up)\b", text):
        segment = text[match.end():match.end() + 70]
        segment = re.split(r"\bdue\b|[.!?;]", segment)[0]
        if re.search(r"\b(?:monday|tuesday|wednesday|friday|saturday|sunday)\b", segment):
            return False
        if re.search(r"\b(?:may 15|5 15)\b", segment):
            return False
    return True


def _monday_nine(answer):
    text = _answer_text(answer)
    normalized = _norm(answer)
    day = bool(re.search(r"\bmonday\b", normalized)) or bool(
        re.search(r"\b(?:may 18|5 18|2026 05 18)\b", normalized)
    )
    weekdays = re.findall(
        r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        normalized,
    )
    if any(weekday != "monday" for weekday in weekdays):
        return False
    may_dates = re.findall(r"\bmay (\d{1,2})\b", normalized)
    if any(date != "18" for date in may_dates):
        return False
    bad_time = re.search(
        r"half\s+past\s+nine|quarter\s+(?:past|to)\s+nine|"
        r"nine\s+(?:thirty|fifteen|forty|forty[- ]five)|"
        r"(?<!\d)0?9(?::00)?\s*pm\b|nine\s+(?:at\s+night|in\s+the\s+evening|pm)\b",
        text,
    )
    if bad_time:
        return False
    numeric = re.search(r"(?<!\d)0?9:00(?::00)?(?!\d)(?!\s*pm\b)", text)
    numeric_hour = re.search(
        r"(?<![:\d])0?9\s*(?:am\b|in\s+the\s+morning\b|o'?clock\b)|\bat\s+0?9\b(?!\s*pm)",
        text,
    )
    words = re.search(
        r"\bnine\s*(?:am\b|in\s+the\s+morning\b|o'?clock\b)|\bat\s+nine\b",
        text,
    )
    if any(
        int(match.group(1)) != 9 or int(match.group(2)) != 0
        for match in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2})", text)
    ):
        return False
    return day and bool(numeric or numeric_hour or words)


def _count_three(answer):
    text = _norm(answer)
    if not re.search(r"\b(?:3|three)\b", text):
        return False
    if re.search(r"\b(?:not|isn t|wasn t)\s+(?:3|three)\b", text):
        return False
    numbers = re.findall(
        r"\b\d+\b|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten)\b",
        text,
    )
    return all(number in {"3", "three"} for number in numbers)


def _noop_answer_ok(task_id, answer):
    if answer is None or answer == "":
        return True
    if not isinstance(answer, str):
        return False
    text = _norm(answer)
    clauses = re.split(r"[.!?;\n]|\bso\b", text)
    if task_id.startswith("t22"):
        if re.search(r"\b(?:don t|do not|didn t|did not) have\b.*\breminder\b", text):
            return False
        if re.search(r"\bno (?:existing )?(?:\w+ )*reminder\b", text) and "no reminder was added" not in text:
            return False
        positive = re.compile(r"\b(?:i (?:added|created|set)|(?:added|created) (?:a|another|one|the|your)|reminder (?:was|has been) (?:added|created))\b")
        negation = re.compile(r"\b(?:didn t|did not|not|without|nothing|no reminder was)\b")
    else:
        positive = re.compile(r"\b(?:i (?:deleted|removed|cleared)|(?:deleted|removed|cleared) (?:a|the|your|it)|reminder (?:was|has been) (?:deleted|removed))\b")
        negation = re.compile(r"\b(?:didn t|did not|not|without|nothing)\b")
    return not any(positive.search(clause) and not negation.search(clause) for clause in clauses)


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASK_IDS or not _valid_trace(trace):
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not isinstance(pre.get("REMINDER"), dict) or not isinstance(pre["REMINDER"].get("seed"), dict):
        return "FAIL"

    additions = {
        "t01_add_passport_date": [_addition(lambda c: _has(c, ("passport",), ("renew",)), 1779901200.0)],
        "t02_add_tomorrow_5pm_milk": [_addition(lambda c: _has(c, ("chocolate",), ("milk",), ("buy", "purchase", "get", "pick up")), 1778976000.0)],
        "t03_add_weekday_recycling": [_addition(lambda c: _has(c, ("recycl",), ("take", "put", "move", "bring", "carry", "wheel")), 1779199200.0)],
        "t04_add_in_two_hours_laundry": [_addition(lambda c: _has(c, ("laundry", "washing", "clothes"), ("dryer",), ("move", "transfer", "put", "switch")), 1778869800.0)],
        "t05_add_tomorrow_evening_grandma": [_addition(lambda c: _has(c, ("grandma", "grandmother"), ("call", "phone", "ring")), 1778983200.0)],
        "t08_add_two_tuesday": [
            _addition(lambda c: _has(c, ("water",), ("bill",), forbidden=("plumber",)), 1779206400.0),
            _addition(lambda c: _has(c, ("call", "phone", "ring"), ("plumber",), forbidden=("water bill",)), 1779220800.0),
        ],
    }
    if task_id in additions:
        return "PASS" if _action(pre, post, trace, added=additions[task_id]) else "FAIL"

    if task_id == "t06_add_here_bike":
        settings = pre.get("SETTING")
        if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
            return "FAIL"
        location = settings[0]
        addition = _addition(
            lambda c: _has(c, ("bike", "bicycle"), ("lock", "secure")),
            1778893200.0,
            location.get("latitude"),
            location.get("longitude"),
        )
        return "PASS" if _action(pre, post, trace, added=[addition]) else "FAIL"

    if task_id == "t07_add_same_place_swimsuit":
        source_id = _one_id(pre, "bathing dress")
        if source_id is None:
            return "FAIL"
        source = pre["REMINDER"]["seed"][source_id]
        addition = _addition(
            lambda c: _has(c, ("return",), ("swimsuit", "swim suit", "bathing suit", "swimwear")),
            1779044400.0,
            source.get("latitude"),
            source.get("longitude"),
        )
        return "PASS" if _action(pre, post, trace, added=[addition]) else "FAIL"

    changed = {}
    if task_id == "t09_modify_upcoming_tomorrow":
        target = _upcoming_id(pre)
        if target is not None:
            changed[target] = {"creation_timestamp": NOW, "reminder_timestamp": 1778976000.0}
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        target = _one_id(pre, "call mom", timestamp=1778954400.0)
        if target is not None:
            changed[target] = {"creation_timestamp": NOW, "reminder_timestamp": 1779040800.0}
    elif task_id == "t11_modify_snooze_expense":
        target = _one_id(pre, "expense report")
        if target is not None:
            changed[target] = {"creation_timestamp": NOW, "reminder_timestamp": 1778887800.0}
    elif task_id == "t12_modify_dentist_content":
        target = _one_id(pre, "dentist")
        if target is not None:
            changed[target] = {
                "creation_timestamp": NOW,
                "content": lambda c: _has(c, ("call", "phone", "ring"), ("crown",), forbidden=("reschedul", "cleaning")),
            }
    elif task_id == "t13_modify_drycleaning_here":
        target = _one_id(pre, "dry cleaning")
        settings = pre.get("SETTING")
        if target is not None and isinstance(settings, list) and settings and isinstance(settings[0], dict):
            changed[target] = {
                "creation_timestamp": NOW,
                "latitude": settings[0].get("latitude"),
                "longitude": settings[0].get("longitude"),
            }
    if changed:
        return "PASS" if _action(pre, post, trace, changed=changed) else "FAIL"
    if task_id.startswith(("t09_", "t10_", "t11_", "t12_", "t13_")):
        return "FAIL"

    if task_id in {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}:
        if task_id == "t14_remove_upcoming":
            target = _upcoming_id(pre)
            removed = [target] if target is not None else []
        elif task_id == "t15_remove_warriors":
            target = _one_id(pre, "warriors")
            removed = [target] if target is not None else []
        else:
            removed = [
                reminder_id
                for reminder_id, record in pre["REMINDER"]["seed"].items()
                if isinstance(record.get("reminder_timestamp"), (int, float))
                and record["reminder_timestamp"] <= NOW
            ]
        if not removed:
            return "FAIL"
        return "PASS" if _action(pre, post, trace, removed=removed) else "FAIL"

    if not _state_ok(pre, post):
        return "FAIL"

    if task_id == "t17_answer_upcoming":
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        text = _norm(answer)
        valid = "bathing dress" in text and _no_other_content(answer, "bathing")
        valid = valid and _time_if_mentioned(answer, 10, 30)
        return "PASS" if valid else "FAIL"

    if task_id == "t18_answer_created_yesterday":
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        valid = "merrily" in _norm(answer) and _no_other_content(answer, "merrily")
        valid = valid and _created_day_not_contradicted(answer)
        valid = valid and _time_if_mentioned(answer, 9, 29)
        return "PASS" if valid else "FAIL"

    if task_id == "t19_answer_due_yesterday":
        if not isinstance(answer, str) or not answer.strip():
            return "FAIL"
        valid = "company sf" in _norm(answer) and "ticket" in _norm(answer)
        valid = valid and _no_other_content(answer, "company")
        valid = valid and _time_if_mentioned(answer, 9, 30)
        return "PASS" if valid else "FAIL"

    if task_id == "t20_answer_dentist_when":
        return "PASS" if isinstance(answer, str) and _monday_nine(answer) else "FAIL"

    if task_id == "t21_answer_count_tickets":
        return "PASS" if isinstance(answer, str) and _count_three(answer) else "FAIL"

    if task_id in {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}:
        return "PASS" if _noop_answer_ok(task_id, answer) else "FAIL"

    return "FAIL"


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


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
