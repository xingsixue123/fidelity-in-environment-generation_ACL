"""Fast, deterministic outcome verifier for the 23 reminder tasks."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo


_TZ = ZoneInfo("America/Los_Angeles")
_FIELDS = {
    "reminder_id",
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
}


def _now(pre: dict) -> float:
    return float(max(row["creation_timestamp"] for row in pre["REMINDER"]["seed"].values()) + 3600)


def _reminders(state: dict) -> dict[str, dict]:
    if not isinstance(state, dict) or not isinstance(state.get("REMINDER"), dict):
        raise ValueError("invalid state")
    container = state["REMINDER"]
    seed = container["seed"]
    new = container["new"]
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("invalid reminder storage")
    result: dict[str, dict] = {}
    rows = []
    for reminder_id, value in seed.items():
        if not isinstance(reminder_id, str) or not isinstance(value, dict):
            raise ValueError("invalid seeded reminder")
        if "reminder_id" in value and value["reminder_id"] != reminder_id:
            raise ValueError("conflicting reminder id")
        row = dict(value)
        row["reminder_id"] = reminder_id
        rows.append(row)
    rows.extend(new)
    for value in rows:
        if not isinstance(value, dict) or set(value) != _FIELDS:
            raise ValueError("invalid reminder fields")
        row = dict(value)
        reminder_id = row["reminder_id"]
        if not isinstance(reminder_id, str) or not reminder_id or reminder_id in result:
            raise ValueError("invalid or duplicate reminder id")
        result[reminder_id] = row
    return result


def _unchanged_context(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    pre_outer = {key: value for key, value in pre.items() if key != "REMINDER"}
    post_outer = {key: value for key, value in post.items() if key != "REMINDER"}
    if pre_outer != post_outer:
        return False
    pre_meta = {key: value for key, value in pre["REMINDER"].items() if key not in ("seed", "new")}
    post_meta = {key: value for key, value in post["REMINDER"].items() if key not in ("seed", "new")}
    return pre_meta == post_meta


def _additions(pre: dict, post: dict) -> tuple[dict[str, dict], dict[str, dict]] | None:
    if not _unchanged_context(pre, post):
        return None
    before = _reminders(pre)
    after = _reminders(post)
    if not set(before).issubset(after):
        return None
    if any(after[key] != value for key, value in before.items()):
        return None
    return before, {key: value for key, value in after.items() if key not in before}


def _content_has(content: Any, *required: str) -> bool:
    if not isinstance(content, str):
        return False
    words = set(re.findall(r"[a-z0-9]+", content.casefold()))
    return all(word in words for word in required)


def _passport(content: Any) -> bool:
    if not isinstance(content, str):
        return False
    words = set(re.findall(r"[a-z0-9]+", content.casefold()))
    return "passport" in words and bool(words & {"renew", "renewal", "renewing"})


def _recycling(content: Any) -> bool:
    if not isinstance(content, str):
        return False
    words = set(re.findall(r"[a-z0-9]+", content.casefold()))
    return bool(words & {"recycling", "recyclable", "recyclables"})


def _swimsuit(content: Any) -> bool:
    if not isinstance(content, str):
        return False
    text = re.sub(r"[^a-z0-9]+", " ", content.casefold())
    return "swimsuit" in text.split() or "swimwear" in text.split() or "bathing suit" in text or "swim suit" in text


def _matches_spec(row: dict, spec: dict, now: float) -> bool:
    if row["creation_timestamp"] != now:
        return False
    if not spec["content"](row["content"]):
        return False
    timestamp_rule = spec["timestamp"]
    if callable(timestamp_rule):
        if not timestamp_rule(row["reminder_timestamp"]):
            return False
    elif row["reminder_timestamp"] != timestamp_rule:
        return False
    return row["latitude"] == spec.get("latitude") and row["longitude"] == spec.get("longitude")


def _check_additions(pre: dict, post: dict, specs: list[dict], now: float) -> bool:
    difference = _additions(pre, post)
    if difference is None:
        return False
    _, added = difference
    if len(added) != len(specs):
        return False
    remaining = dict(added)
    for spec in specs:
        match = next((key for key, row in remaining.items() if _matches_spec(row, spec, now)), None)
        if match is None:
            return False
        del remaining[match]
    return not remaining


def _check_modified(
    pre: dict,
    post: dict,
    reminder_id: str,
    changes: dict,
    now: float,
    content_rule: Callable[[Any], bool] | None = None,
) -> bool:
    if not _unchanged_context(pre, post):
        return False
    before = _reminders(pre)
    after = _reminders(post)
    if reminder_id not in before or set(before) != set(after):
        return False
    if any(after[key] != row for key, row in before.items() if key != reminder_id):
        return False
    expected = dict(before[reminder_id])
    expected.update(changes)
    expected["creation_timestamp"] = now
    actual = after[reminder_id]
    if content_rule is not None:
        if not content_rule(actual["content"]):
            return False
        expected["content"] = actual["content"]
    return actual == expected


def _check_removed(pre: dict, post: dict, reminder_ids: set[str]) -> bool:
    if not _unchanged_context(pre, post):
        return False
    before = _reminders(pre)
    after = _reminders(post)
    if not reminder_ids.issubset(before):
        return False
    if set(after) != set(before) - reminder_ids:
        return False
    return all(after[key] == row for key, row in before.items() if key not in reminder_ids)


def _timestamp(year: int, month: int, day: int, hour: int, minute: int = 0) -> float:
    return datetime(year, month, day, hour, minute, tzinfo=_TZ).timestamp()


def _next_date(now: float, weekday: int) -> datetime:
    current = datetime.fromtimestamp(now, _TZ)
    days = (weekday - current.isoweekday()) % 7
    if days == 0:
        days = 7
    return current + timedelta(days=days)


def _at(date: datetime, hour: int, minute: int = 0) -> float:
    return datetime(date.year, date.month, date.day, hour, minute, tzinfo=_TZ).timestamp()


def _find_one(reminders: dict[str, dict], predicate: Callable[[dict], bool]) -> tuple[str, dict] | None:
    matches = [(key, row) for key, row in reminders.items() if predicate(row)]
    return matches[0] if len(matches) == 1 else None


def _upcoming(reminders: dict[str, dict], now: float) -> tuple[str, dict] | None:
    future = [(key, row) for key, row in reminders.items() if row["reminder_timestamp"] > now]
    if not future:
        return None
    return min(future, key=lambda item: (item[1]["reminder_timestamp"], item[0]))


def _crown_content(content: Any) -> bool:
    if not isinstance(content, str):
        return False
    words = set(re.findall(r"[a-z0-9]+", content.casefold()))
    return (
        "crown" in words
        and bool(words & {"call", "phone", "dentist"})
        and not words & {"reschedule", "rescheduling", "cleaning"}
    )


def _normalize(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold().replace("’", "'")))


_MONTHS = {name: index for index, name in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1
)}
_WEEKDAYS = {name: index for index, name in enumerate(
    ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"), 1
)}


def _date_status(answer: str, expected: datetime, now: datetime, required: bool) -> bool:
    text = answer.casefold().replace("’", "'")
    found = False
    correct = True

    def observe(value: bool) -> None:
        nonlocal found, correct
        found = True
        correct = correct and value

    for name, weekday in _WEEKDAYS.items():
        if re.search(rf"\b{name}\b", text):
            observe(weekday == expected.isoweekday())
    for name, month in _MONTHS.items():
        patterns = (
            (rf"\b{name}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}))?\b", False),
            (rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{name}(?:\s*,?\s*(\d{{4}}))?\b", True),
        )
        for pattern, day_first in patterns:
            for match in re.finditer(pattern, text):
                first, second = match.groups()
                day = int(first)
                year_text = second
                year = int(year_text) if year_text else expected.year
                try:
                    observe(datetime(year, month, day).date() == expected.date())
                except ValueError:
                    observe(False)
    for match in re.finditer(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b", text):
        year, month, day = map(int, match.groups())
        try:
            observe(datetime(year, month, day).date() == expected.date())
        except ValueError:
            observe(False)
    for match in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?!\d)", text):
        month, day, year = match.groups()
        try:
            observe(datetime(int(year) if year else expected.year, int(month), int(day)).date() == expected.date())
        except ValueError:
            observe(False)
    for word, delta in (("today", 0), ("tomorrow", 1), ("yesterday", -1)):
        if re.search(rf"\b{word}\b", text):
            observe((now + timedelta(days=delta)).date() == expected.date())
    for match in re.finditer(r"\bin\s+(\d+|one|two|three|four|five|six|seven)\s+days?\b", text):
        values = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
        raw = match.group(1)
        days = int(raw) if raw.isdigit() else values[raw]
        observe((now + timedelta(days=days)).date() == expected.date())
    for match in re.finditer(r"\bon\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", text):
        observe(int(match.group(1)) == expected.day)
    return (found and correct) if required else (not found or correct)


_CLOCK_RE = re.compile(
    r"(?<![\d:])(?:"
    r"(?P<h24>[01]?\d|2[0-3]):(?P<m24>[0-5]\d)(?::(?P<s24>[0-5]\d))?\s*(?P<ampm24>a\.?m\.?|p\.?m\.?)?"
    r"|(?P<h12>1[0-2]|0?\d)\s*(?P<ampm>a\.?m\.?|p\.?m\.?)"
    r"|(?P<hperiod>1[0-2]|0?\d)\s*(?:o'?clock(?:\s+in\s+the\s+)?|in\s+the\s+)(?P<period>morning|afternoon|evening|night)"
    r"|\bat\s+(?P<hat>1[0-2]|0?\d)(?![\d:])(?!\s*o'?clock\b)"
    r"|(?P<hword>one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(?:in\s+the\s+)(?P<wordperiod>morning|afternoon|evening|night)"
    r"|\bat\s+(?P<hatword>one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"|(?P<hclock>1[0-2]|0?\d)\s*o'?clock(?:\s+(?:in\s+the\s+|at\s+)(?P<clockperiod>morning|afternoon|evening|night))?"
    r")\b",
    re.IGNORECASE,
)


def _clock_seconds(answer: str) -> list[int]:
    values = []
    word_hours = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
    for match in _CLOCK_RE.finditer(answer.casefold()):
        group = match.groupdict()
        if group["h24"] is not None:
            hour = int(group["h24"])
            minute = int(group["m24"])
            second = int(group["s24"] or 0)
            suffix = (group["ampm24"] or "").replace(".", "")
            if suffix:
                if hour > 12:
                    values.append(-1)
                    continue
                hour = hour % 12 + (12 if suffix == "pm" else 0)
            values.append(hour * 3600 + minute * 60 + second)
            continue
        if group["h12"] is not None:
            hour = int(group["h12"]) % 12
            suffix = group["ampm"].replace(".", "")
            values.append((hour + (12 if suffix == "pm" else 0)) * 3600)
            continue
        if group["hperiod"] is not None:
            hour = int(group["hperiod"]) % 12
            period = group["period"]
            values.append((hour + (12 if period != "morning" else 0)) * 3600)
            continue
        if group["hat"] is not None:
            values.append(int(group["hat"]) * 3600)
            continue
        if group["hatword"] is not None:
            values.append(word_hours[group["hatword"]] * 3600)
            continue
        if group["hclock"] is not None:
            hour = int(group["hclock"]) % 12
            period = group["clockperiod"]
            values.append((hour + (12 if period is not None and period != "morning" else 0)) * 3600)
            continue
        hour = word_hours[group["hword"]] % 12
        values.append((hour + (12 if group["wordperiod"] != "morning" else 0)) * 3600)
    return values


_ISO_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?\b"
)


def _iso_status(answer: str, expected_timestamp: float) -> bool | None:
    matches = list(_ISO_RE.finditer(answer))
    if not matches:
        return None
    for match in matches:
        raw = match.group(0)
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=_TZ)
            if parsed.timestamp() != expected_timestamp:
                return False
        except ValueError:
            return False
    return True


def _time_status(answer: str, expected: datetime, required: bool) -> bool:
    times = _clock_seconds(answer)
    if not times:
        return not required
    target = expected.hour * 3600 + expected.minute * 60 + expected.second
    return all(value == target for value in times)


def _natural_time_answer(answer: str, expected_timestamp: float, now: float, date_required: bool, time_required: bool) -> bool:
    iso = _iso_status(answer, expected_timestamp)
    if iso is not None:
        return iso
    if time_required and re.search(rf"(?<![\d.]){expected_timestamp:.0f}(?![\d.])", answer):
        return True
    expected = datetime.fromtimestamp(expected_timestamp, _TZ)
    current = datetime.fromtimestamp(now, _TZ)
    if not _date_status(answer, expected, current, date_required):
        return False
    if not _time_status(answer, expected, time_required):
        return False
    if time_required:
        return bool(_clock_seconds(answer))
    return True


def _count_answer(answer: str, expected: int) -> bool:
    text = _normalize(answer)
    names = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
    correct_tokens = {str(expected), names.get(expected, "")}
    if not any(re.search(rf"\b{re.escape(token)}\b", text) for token in correct_tokens if token):
        return False
    number = r"(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
    contexts = []
    contexts.extend(re.findall(rf"(?:there are|you have|i found|count is|number is|^)\s*{number}", text))
    contexts.extend(re.findall(rf"\b{number}\s+(?:\w+\s+){{0,2}}reminders?\b", text))
    contexts.extend(re.findall(rf"\b{number}\s+(?:\w+\s+){{0,2}}ticket reminders?\b", text))
    if not contexts:
        return True
    return all(token in correct_tokens for token in contexts)


def _verify_action(task_id: str, pre: dict, post: dict, now: float) -> bool:
    reminders = _reminders(pre)
    current = datetime.fromtimestamp(now, _TZ)
    tomorrow = current + timedelta(days=1)
    none_location = {"latitude": None, "longitude": None}

    if task_id == "t01_add_passport_date":
        return _check_additions(pre, post, [{"content": _passport, "timestamp": _timestamp(current.year, 5, 27, 10), **none_location}], now)
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _check_additions(pre, post, [{"content": lambda c: _content_has(c, "chocolate", "milk"), "timestamp": _at(tomorrow, 17), **none_location}], now)
    if task_id == "t03_add_weekday_recycling":
        return _check_additions(pre, post, [{"content": _recycling, "timestamp": _at(_next_date(now, 2), 7), **none_location}], now)
    if task_id == "t04_add_in_two_hours_laundry":
        return _check_additions(pre, post, [{"content": lambda c: _content_has(c, "laundry", "dryer"), "timestamp": now + 7200, **none_location}], now)
    if task_id == "t05_add_tomorrow_evening_grandma":
        evening = lambda value: _at(tomorrow, 17) <= value < _at(tomorrow, 21)
        grandma = lambda c: isinstance(c, str) and ("grandma" in c.casefold() or "grandmother" in c.casefold())
        return _check_additions(pre, post, [{"content": grandma, "timestamp": evening, **none_location}], now)
    if task_id == "t06_add_here_bike":
        setting = pre["SETTING"][0]
        bike = lambda c: isinstance(c, str) and "lock" in c.casefold() and ("bike" in c.casefold() or "bicycle" in c.casefold())
        spec = {"content": bike, "timestamp": _at(current, 18), "latitude": setting["latitude"], "longitude": setting["longitude"]}
        return _check_additions(pre, post, [spec], now)
    if task_id == "t07_add_same_place_swimsuit":
        source = _find_one(reminders, lambda row: _content_has(row["content"], "bathing", "dress"))
        if source is None:
            return False
        spec = {"content": _swimsuit, "timestamp": _at(_next_date(now, 7), 12), "latitude": source[1]["latitude"], "longitude": source[1]["longitude"]}
        return _check_additions(pre, post, [spec], now)
    if task_id == "t08_add_two_tuesday":
        tuesday = _next_date(now, 2)
        specs = [
            {"content": lambda c: _content_has(c, "water", "bill"), "timestamp": _at(tuesday, 9), **none_location},
            {"content": lambda c: _content_has(c, "plumber"), "timestamp": _at(tuesday, 13), **none_location},
        ]
        return _check_additions(pre, post, specs, now)
    if task_id == "t09_modify_upcoming_tomorrow":
        target = _upcoming(reminders, now)
        return target is not None and _check_modified(pre, post, target[0], {"reminder_timestamp": _at(tomorrow, 17)}, now)
    if task_id == "t10_modify_saturday_mom_to_sunday":
        saturday = _next_date(now, 6).date()
        target = _find_one(reminders, lambda row: _content_has(row["content"], "call", "mom") and datetime.fromtimestamp(row["reminder_timestamp"], _TZ).date() == saturday)
        if target is None:
            return False
        original = datetime.fromtimestamp(target[1]["reminder_timestamp"], _TZ)
        sunday = original + timedelta(days=1)
        return _check_modified(pre, post, target[0], {"reminder_timestamp": _at(sunday, original.hour, original.minute)}, now)
    if task_id == "t11_modify_snooze_expense":
        target = _find_one(reminders, lambda row: _content_has(row["content"], "expense", "report"))
        return target is not None and _check_modified(pre, post, target[0], {"reminder_timestamp": target[1]["reminder_timestamp"] + 1800}, now)
    if task_id == "t12_modify_dentist_content":
        target = _find_one(reminders, lambda row: "dentist" in row["content"].casefold())
        return target is not None and _check_modified(pre, post, target[0], {}, now, _crown_content)
    if task_id == "t13_modify_drycleaning_here":
        target = _find_one(reminders, lambda row: _content_has(row["content"], "dry", "cleaning"))
        setting = pre["SETTING"][0]
        return target is not None and _check_modified(pre, post, target[0], {"latitude": setting["latitude"], "longitude": setting["longitude"]}, now)
    if task_id == "t14_remove_upcoming":
        target = _upcoming(reminders, now)
        return target is not None and _check_removed(pre, post, {target[0]})
    if task_id == "t15_remove_warriors":
        target = _find_one(reminders, lambda row: "warriors" in row["content"].casefold())
        return target is not None and _check_removed(pre, post, {target[0]})
    if task_id == "t16_remove_gone_off":
        expired = {key for key, row in reminders.items() if row["reminder_timestamp"] <= now}
        return _check_removed(pre, post, expired)
    if task_id == "t22_noop_plants_exist":
        saturday = _next_date(now, 6).date()
        sunday = _next_date(now, 7).date()
        exists = any(
            _content_has(row["content"], "water", "plants")
            and datetime.fromtimestamp(row["reminder_timestamp"], _TZ).date() in (saturday, sunday)
            for row in reminders.values()
        )
        if exists:
            return post == pre
        spec = {"content": lambda c: _content_has(c, "water", "plants"), "timestamp": _at(_next_date(now, 7), 10), **none_location}
        return _check_additions(pre, post, [spec], now)
    if task_id == "t23_noop_no_cat_reminder":
        cats = {
            key for key, row in reminders.items()
            if "cat" in row["content"].casefold() and ("feed" in row["content"].casefold() or "neighbor" in row["content"].casefold())
        }
        if not cats:
            return post == pre
        return _check_removed(pre, post, cats)
    return False


def _verify_answer(task_id: str, answer: Any, pre: dict, now: float) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _normalize(answer)
    reminders = _reminders(pre)
    current = datetime.fromtimestamp(now, _TZ)
    yesterday = current - timedelta(days=1)

    if task_id == "t17_answer_upcoming":
        target = _upcoming(reminders, now)
        if target is None:
            return False
        content = target[1]["content"].casefold()
        identified = ("bathing" in text and "dress" in text) or "swimsuit" in text or "swimwear" in text
        if "bathing" not in content:
            identified = _normalize(content) in text
        return identified and _natural_time_answer(answer, target[1]["reminder_timestamp"], now, False, False)

    if task_id == "t18_answer_created_yesterday":
        targets = [row for row in reminders.values() if datetime.fromtimestamp(row["creation_timestamp"], _TZ).date() == yesterday.date()]
        if len(targets) != 1:
            return False
        identified = "merrily" in text and "ticket" in text and "company" not in text
        timestamp = targets[0]["creation_timestamp"]
        return identified and _natural_time_answer(answer, timestamp, now, False, False)

    if task_id == "t19_answer_due_yesterday":
        targets = [row for row in reminders.values() if datetime.fromtimestamp(row["reminder_timestamp"], _TZ).date() == yesterday.date()]
        if len(targets) != 1:
            return False
        identified = "company" in text and "ticket" in text and "merrily" not in text
        return identified and _natural_time_answer(answer, targets[0]["reminder_timestamp"], now, False, False)

    if task_id == "t20_answer_dentist_when":
        target = _find_one(reminders, lambda row: "dentist" in row["content"].casefold())
        return target is not None and _natural_time_answer(answer, target[1]["reminder_timestamp"], now, True, True)

    if task_id == "t21_answer_count_tickets":
        count = sum("ticket" in row["content"].casefold() for row in reminders.values())
        return _count_answer(answer, count)
    return False


def verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL":
    try:
        if task_id not in {
            "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
            "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
            "t07_add_same_place_swimsuit", "t08_add_two_tuesday", "t09_modify_upcoming_tomorrow",
            "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content",
            "t13_modify_drycleaning_here", "t14_remove_upcoming", "t15_remove_warriors",
            "t16_remove_gone_off", "t17_answer_upcoming", "t18_answer_created_yesterday",
            "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets",
            "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
        }:
            return "FAIL"
        now = _now(pre)
        if task_id in {
            "t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
            "t20_answer_dentist_when", "t21_answer_count_tickets",
        }:
            if post != pre:
                return "FAIL"
            return "PASS" if _verify_answer(task_id, answer, pre, now) else "FAIL"
        return "PASS" if _verify_action(task_id, pre, post, now) else "FAIL"
    except Exception:
        return "FAIL"
