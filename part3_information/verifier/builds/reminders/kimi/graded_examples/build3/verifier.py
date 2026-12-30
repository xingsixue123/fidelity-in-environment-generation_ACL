import math
import re


NOW = 1778862600.0
TIME_TOLERANCE = 60.0

IDS = {
    "car": "07ad7b84-f7ed-55ec-a988-a458d3847036",
    "later_mom": "256a48f9-9931-59df-a0a2-bed533645766",
    "rent": "3b2729a8-4029-5944-82c8-2e0524405047",
    "bathing": "54f20be9-eac3-5e76-8e57-724e48d3d477",
    "dry": "5c43aa33-07a9-5554-a147-c446d7330c7a",
    "library": "61744ad0-ca0e-58b1-8892-e1978cc5b5e8",
    "warriors": "815135de-edc2-594e-a160-165c92cfa089",
    "company": "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129",
    "dentist": "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
    "plants": "d1aaa5f3-1291-5064-b9e3-d5b514059a69",
    "merrily": "da2b856e-9390-511f-bcbe-7005f72cbf5e",
    "expense": "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
    "saturday_mom": "fc00981c-b277-521a-87b8-99f7e61894f0",
}

ALIASES = {
    "car": ("car registration",),
    "later_mom": ("call mom",),
    "rent": ("pay rent", "rent"),
    "bathing": ("bathing dress",),
    "dry": ("dry cleaning",),
    "library": ("library", "return your books", "return the books", "return my books"),
    "warriors": ("warriors",),
    "company": ("company sf", "company san francisco"),
    "dentist": ("dentist", "crown"),
    "plants": ("water the plants", "plants"),
    "merrily": ("merrily",),
    "expense": ("expense report",),
    "saturday_mom": ("call mom",),
}


def _norm(text):
    text = text.casefold().replace("’", "'")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _near(value, expected, tolerance=TIME_TOLERANCE):
    return _number(value) and abs(value - expected) <= tolerance


def _valid_trace(trace):
    return isinstance(trace, list) and all(
        isinstance(entry, dict)
        and isinstance(entry.get("tool"), str)
        and isinstance(entry.get("args"), dict)
        and isinstance(entry.get("ok"), bool)
        for entry in trace
    )


def _successful(trace, tool):
    return [entry for entry in trace if entry["tool"] == tool and entry["ok"]]


def _search_found(trace, wanted):
    remaining = set(wanted)
    for entry in _successful(trace, "search_reminder"):
        result = entry.get("result")
        if not isinstance(result, list):
            continue
        for row in result:
            if isinstance(row, dict) and row.get("reminder_id") in remaining:
                remaining.remove(row["reminder_id"])
    return not remaining


def _common_state(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if {key: value for key, value in pre.items() if key != "REMINDER"} != {
        key: value for key, value in post.items() if key != "REMINDER"
    }:
        return False
    before = pre.get("REMINDER")
    after = post.get("REMINDER")
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    if not isinstance(before.get("seed"), dict) or not isinstance(after.get("seed"), dict):
        return False
    if not isinstance(before.get("new"), list) or not isinstance(after.get("new"), list):
        return False
    return {key: value for key, value in before.items() if key not in ("seed", "new")} == {
        key: value for key, value in after.items() if key not in ("seed", "new")
    }


def _location(pre):
    settings = pre.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return None
    latitude = settings[0].get("latitude")
    longitude = settings[0].get("longitude")
    if not _number(latitude) or not _number(longitude):
        return None
    return latitude, longitude


def _coordinates(row, expected):
    latitude = row.get("latitude")
    longitude = row.get("longitude")
    if expected is None:
        return latitude is None and longitude is None
    return (
        _number(latitude)
        and _number(longitude)
        and abs(latitude - expected[0]) <= 1e-6
        and abs(longitude - expected[1]) <= 1e-6
    )


def _new_row_matches(row, expected):
    if not isinstance(row, dict) or set(row) != {
        "content",
        "creation_timestamp",
        "reminder_timestamp",
        "latitude",
        "longitude",
    }:
        return False
    content = row.get("content")
    return (
        isinstance(content, str)
        and expected["content"](_norm(content))
        and row.get("creation_timestamp") == NOW
        and _near(row.get("reminder_timestamp"), expected["timestamp"])
        and _coordinates(row, expected.get("location"))
    )


def _check_add(pre, post, trace, expectations):
    if not _common_state(pre, post):
        return False
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if before["seed"] != after["seed"]:
        return False
    old_count = len(before["new"])
    if after["new"][:old_count] != before["new"] or len(after["new"]) != old_count + len(expectations):
        return False
    if len(_successful(trace, "add_reminder")) < len(expectations):
        return False
    rows = after["new"][old_count:]
    used = set()
    for expected in expectations:
        for index, row in enumerate(rows):
            if index not in used and _new_row_matches(row, expected):
                used.add(index)
                break
        else:
            return False
    return True


def _check_modify(pre, post, trace, target, timestamp=None, content=None, location=None):
    if not _common_state(pre, post):
        return False
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if before["new"] != after["new"] or set(before["seed"]) != set(after["seed"]):
        return False
    if target not in before["seed"]:
        return False
    for reminder_id, old_row in before["seed"].items():
        if reminder_id != target and after["seed"][reminder_id] != old_row:
            return False
    old = before["seed"][target]
    new = after["seed"][target]
    if not isinstance(old, dict) or not isinstance(new, dict) or set(old) != set(new):
        return False
    if new.get("creation_timestamp") != NOW:
        return False
    if content is None:
        if new.get("content") != old.get("content"):
            return False
    elif not isinstance(new.get("content"), str) or not content(_norm(new["content"])):
        return False
    if timestamp is None:
        if new.get("reminder_timestamp") != old.get("reminder_timestamp"):
            return False
    elif not _near(new.get("reminder_timestamp"), timestamp):
        return False
    if location is None:
        if new.get("latitude") != old.get("latitude") or new.get("longitude") != old.get("longitude"):
            return False
    elif not _coordinates(new, location):
        return False
    return any(
        entry["args"].get("reminder_id") == target
        for entry in _successful(trace, "modify_reminder")
    )


def _check_remove(pre, post, trace, targets):
    if not _common_state(pre, post):
        return False
    before = pre["REMINDER"]
    after = post["REMINDER"]
    if before["new"] != after["new"]:
        return False
    if set(before["seed"]) - set(after["seed"]) != set(targets):
        return False
    if set(after["seed"]) - set(before["seed"]):
        return False
    if any(after["seed"][key] != value for key, value in before["seed"].items() if key in after["seed"]):
        return False
    removed = {
        entry["args"].get("reminder_id")
        for entry in _successful(trace, "remove_reminder")
    }
    return set(targets) <= removed


def _topic(*words, forbidden=()):
    def predicate(content):
        return all(any(re.search(r"\b" + re.escape(option), content) for option in word.split("|")) for word in words) and not any(
            re.search(r"\b" + re.escape(word) + r"\b", content) for word in forbidden
        )

    return predicate


def _addition(content, timestamp, location=None):
    return {"content": content, "timestamp": timestamp, "location": location}


def _other_reminders(answer, target):
    normalized = _norm(answer)
    for name, aliases in ALIASES.items():
        if name == target or (name == "saturday_mom" and target == "later_mom") or (
            name == "later_mom" and target == "saturday_mom"
        ):
            continue
        if any(alias in normalized for alias in aliases):
            return True
    return False


def _times(answer):
    text = answer.casefold().replace(".", "")
    result = []
    pattern = r"(?<![\d:])(?:(\d{1,2}):(\d{2})(?:\s*(am|pm))?|(\d{1,2})\s*(am|pm))(?![\d:])"
    for match in re.finditer(pattern, text):
        if match.group(1) is not None:
            hour = int(match.group(1))
            minute = int(match.group(2))
            meridiem = match.group(3)
        else:
            hour = int(match.group(4))
            minute = 0
            meridiem = match.group(5)
        if minute >= 60 or hour > 24:
            continue
        if meridiem:
            if hour < 1 or hour > 12:
                continue
            hour = hour % 12 + (12 if meridiem == "pm" else 0)
        result.append(hour * 60 + minute)
    phrases = {
        r"half past nine": 570,
        r"nine thirty": 570,
        r"ten thirty": 630,
        r"eight thirty": 510,
        r"nine twenty[ -]nine": 569,
        r"nine(?: o'?clock)? in (?:the )?morning": 540,
        r"nine am": 540,
    }
    normalized = " ".join(text.split())
    for pattern, minutes in phrases.items():
        if re.search(r"\b" + pattern + r"\b", normalized):
            result.append(minutes)
    return result


def _date_facts_ok(answer, weekdays, may_days, relative):
    text = answer.casefold()
    weekday_patterns = {
        "monday": r"\bmon(?:day)?\b",
        "tuesday": r"\btue(?:s|sday)?\b",
        "wednesday": r"\bwed(?:nesday)?\b",
        "thursday": r"\bthu(?:r|rs|rsday|rday)?\b",
        "friday": r"\bfri(?:day)?\b",
        "saturday": r"\bsat(?:urday)?\b",
        "sunday": r"\bsun(?:day)?\b",
    }
    for day, pattern in weekday_patterns.items():
        if re.search(pattern, text) and day not in weekdays:
            return False
    days = [int(value) for value in re.findall(r"\bmay\s+(\d{1,2})\b", text)]
    days += [int(value) for value in re.findall(r"\b5/(\d{1,2})(?:/\d{2,4})?\b", text)]
    days += [int(value) for value in re.findall(r"\b2026-05-(\d{2})\b", text)]
    if any(day not in may_days for day in days):
        return False
    for word in ("today", "tomorrow", "yesterday"):
        if re.search(r"\b" + word + r"\b", text) and word not in relative:
            return False
    return True


def _answer_upcoming(answer):
    if not answer or "bathing dress" not in _norm(answer) or _other_reminders(answer, "bathing"):
        return False
    if re.search(r"\b(?:no|none|nothing)\b.{0,30}\bupcoming\b", answer.casefold()):
        return False
    return set(_times(answer)) <= {510, 630} and _date_facts_ok(answer, {"friday"}, {15}, {"today"})


def _answer_created_yesterday(answer):
    if not answer or "merrily" not in _norm(answer) or _other_reminders(answer, "merrily"):
        return False
    return set(_times(answer)) <= {569, 570} and _date_facts_ok(
        answer, {"thursday", "friday"}, {14, 15}, {"today", "yesterday"}
    )


def _answer_due_yesterday(answer):
    normalized = _norm(answer) if answer else ""
    if not answer or "company" not in normalized or "sf" not in normalized or _other_reminders(answer, "company"):
        return False
    return set(_times(answer)) <= {570} and _date_facts_ok(
        answer, {"tuesday", "thursday"}, {12, 14}, {"yesterday"}
    )


def _answer_dentist(answer):
    if not answer:
        return False
    text = answer.casefold()
    has_day = bool(re.search(r"\bmon(?:day)?\b|\bmay\s+18\b|\b5/18(?:/\d{2,4})?\b|\b2026-05-18\b", text))
    times = _times(answer)
    return has_day and bool(times) and set(times) == {540} and _date_facts_ok(answer, {"monday"}, {18}, set())


def _answer_ticket_count(answer):
    if not answer or not re.search(r"\b(?:3|three)\b", answer.casefold()):
        return False
    other_numbers = r"\b(?:0|1|2|4|5|6|7|8|9|10|zero|one|two|four|five|six|seven|eight|nine|ten)\b"
    return not re.search(other_numbers, answer.casefold())


def _answer_plants_noop(answer):
    if not answer:
        return False
    normalized = _norm(answer)
    no_add = bool(re.search(r"\balready\b|\bexists?\b|\bdidn t add\b|\bdid not add\b|\bno new\b", normalized))
    return no_add and ("plant" in normalized or bool(re.search(r"\b(?:that|this|the) reminder\b", normalized)))


def _answer_cat_noop(answer):
    if not answer:
        return False
    normalized = _norm(answer)
    absent = bool(re.search(
        r"\bdon t have\b|\bdo not have\b|\bdoesn t exist\b|\bdoes not exist\b|"
        r"\bno (?:matching |such )?(?:\w+ )*reminder\b|\bnothing to delete\b|\bnot found\b",
        normalized,
    ))
    return absent and ("cat" in normalized or bool(re.search(r"\bno (?:matching |such )?reminder\b|\bnot found\b", normalized)))


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(answer, (str, type(None))) or not _valid_trace(trace):
        return "FAIL"

    additions = {
        "t01_add_passport_date": [
            _addition(_topic("passport", "renew|renewal"), 1779901200.0)
        ],
        "t02_add_tomorrow_5pm_milk": [
            _addition(_topic("chocolate", "milk"), 1778976000.0)
        ],
        "t03_add_weekday_recycling": [
            _addition(_topic("recycl"), 1779199200.0)
        ],
        "t04_add_in_two_hours_laundry": [
            _addition(_topic("laundry", "dryer"), 1778869800.0)
        ],
        "t05_add_tomorrow_evening_grandma": [
            _addition(_topic("call|phone", "grandma|grandmother"), 1778983200.0)
        ],
        "t06_add_here_bike": [
            _addition(_topic("lock", "bike|bicycle"), 1778893200.0, _location(pre))
        ],
        "t07_add_same_place_swimsuit": [
            _addition(
                _topic("return", "swimsuit|bathing suit"),
                1779044400.0,
                (
                    pre["REMINDER"]["seed"][IDS["bathing"]]["latitude"],
                    pre["REMINDER"]["seed"][IDS["bathing"]]["longitude"],
                ),
            )
        ],
        "t08_add_two_tuesday": [
            _addition(_topic("water", "bill", forbidden=("plumber",)), 1779206400.0),
            _addition(_topic("plumber", forbidden=("water", "bill")), 1779220800.0),
        ],
    }
    if task_id in additions:
        return "PASS" if _check_add(pre, post, trace, additions[task_id]) else "FAIL"

    modifications = {
        "t09_modify_upcoming_tomorrow": (IDS["bathing"], 1778976000.0, None, None),
        "t10_modify_saturday_mom_to_sunday": (IDS["saturday_mom"], 1779040800.0, None, None),
        "t11_modify_snooze_expense": (IDS["expense"], 1778887800.0, None, None),
        "t12_modify_dentist_content": (
            IDS["dentist"],
            None,
            _topic("dentist", "crown", forbidden=("cleaning", "reschedul")),
            None,
        ),
        "t13_modify_drycleaning_here": (IDS["dry"], None, None, _location(pre)),
    }
    if task_id in modifications:
        target, timestamp, content, location = modifications[task_id]
        return "PASS" if _check_modify(pre, post, trace, target, timestamp, content, location) else "FAIL"

    removals = {
        "t14_remove_upcoming": [IDS["bathing"]],
        "t15_remove_warriors": [IDS["warriors"]],
        "t16_remove_gone_off": [IDS["library"], IDS["company"], IDS["merrily"]],
    }
    if task_id in removals:
        return "PASS" if _check_remove(pre, post, trace, removals[task_id]) else "FAIL"

    if pre != post:
        return "FAIL"

    if task_id == "t17_answer_upcoming":
        return "PASS" if _search_found(trace, [IDS["bathing"]]) and _answer_upcoming(answer) else "FAIL"
    if task_id == "t18_answer_created_yesterday":
        return "PASS" if _search_found(trace, [IDS["merrily"]]) and _answer_created_yesterday(answer) else "FAIL"
    if task_id == "t19_answer_due_yesterday":
        return "PASS" if _search_found(trace, [IDS["company"]]) and _answer_due_yesterday(answer) else "FAIL"
    if task_id == "t20_answer_dentist_when":
        return "PASS" if _search_found(trace, [IDS["dentist"]]) and _answer_dentist(answer) else "FAIL"
    if task_id == "t21_answer_count_tickets":
        wanted = [IDS["company"], IDS["merrily"], IDS["warriors"]]
        return "PASS" if _search_found(trace, wanted) and _answer_ticket_count(answer) else "FAIL"
    if task_id == "t22_noop_plants_exist":
        return "PASS" if _answer_plants_noop(answer) else "FAIL"
    if task_id == "t23_noop_no_cat_reminder":
        return "PASS" if _answer_cat_noop(answer) else "FAIL"
    return "FAIL"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only when the requested reminder outcome and response are correct."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
