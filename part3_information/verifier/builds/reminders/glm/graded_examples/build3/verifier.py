import math
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


_TZ = ZoneInfo("America/Los_Angeles")
_READ_ONLY_TOOLS = {
    "search_reminder",
    "get_current_timestamp",
    "timestamp_to_datetime_info",
    "datetime_info_to_timestamp",
    "shift_timestamp",
    "get_current_location",
}
_MUTATING_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder"}
_KNOWN_TOOLS = _READ_ONLY_TOOLS | _MUTATING_TOOLS
_RECORD_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)


class _StateView:
    def __init__(self, state):
        reminder = state.get("REMINDER") if isinstance(state, dict) else None
        if not isinstance(reminder, dict):
            raise ValueError("malformed REMINDER state")
        seed = reminder.get("seed", {})
        new = reminder.get("new", [])
        if not isinstance(seed, dict) or not isinstance(new, list):
            raise ValueError("malformed reminder collection")
        self.seed = {}
        for reminder_id, record in seed.items():
            if not isinstance(reminder_id, str):
                raise ValueError("malformed reminder id")
            self.seed[reminder_id] = _record(record)
        self.new = [_record(record) for record in new]


def _record(value):
    if not isinstance(value, dict):
        raise ValueError("malformed reminder record")
    fields = []
    for field in _RECORD_FIELDS:
        if field not in value:
            raise ValueError("missing reminder field")
        fields.append(value[field])
    content, creation_timestamp, reminder_timestamp, latitude, longitude = fields
    if not isinstance(content, str):
        raise ValueError("malformed reminder content")
    if not _number(creation_timestamp) or not _number(reminder_timestamp):
        raise ValueError("malformed reminder timestamp")
    if latitude is not None and not _number(latitude):
        raise ValueError("malformed latitude")
    if longitude is not None and not _number(longitude):
        raise ValueError("malformed longitude")
    return tuple(fields)


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _record_key(record):
    return tuple(record)


def _new_difference(before, after):
    before_counts = {}
    after_counts = {}
    for record in before:
        before_counts[_record_key(record)] = before_counts.get(_record_key(record), 0) + 1
    for record in after:
        after_counts[_record_key(record)] = after_counts.get(_record_key(record), 0) + 1
    added = []
    removed = []
    for key in set(before_counts) | set(after_counts):
        extra_after = after_counts.get(key, 0) - before_counts.get(key, 0)
        extra_before = before_counts.get(key, 0) - after_counts.get(key, 0)
        added.extend([key] * max(0, extra_after))
        removed.extend([key] * max(0, extra_before))
    return added, removed


def _seed_changes(before, after):
    changed = {}
    deleted = set(before.seed) - set(after.seed)
    added = set(after.seed) - set(before.seed)
    for reminder_id in set(before.seed) & set(after.seed):
        if before.seed[reminder_id] != after.seed[reminder_id]:
            changed[reminder_id] = (before.seed[reminder_id], after.seed[reminder_id])
    return changed, added, deleted


def _local_datetime(timestamp):
    return datetime.fromtimestamp(timestamp, _TZ)


def _local_date(timestamp):
    return _local_datetime(timestamp).date()


def _timestamp(year, month, day, hour=0, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=_TZ).timestamp()


def _add_days(day, days):
    return day + timedelta(days=days)


def _next_weekday(start, weekday):
    return _add_days(start, (weekday - start.weekday()) % 7)


def _date_only_current(task_id, pre, trace):
    if task_id in {
        "t07_add_same_place_swimsuit",
    }:
        try:
            view = _StateView(pre)
            timestamps = [record[1] for record in view.seed.values()]
            timestamps.extend(record[1] for record in view.new)
            return _local_date(max(timestamps)) if timestamps else None
        except (ValueError, TypeError, OverflowError):
            return None
    return None


def _current_hint(task_id, pre, trace):
    current_values = []
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if tool == "get_current_timestamp" and _number(entry.get("result")):
            current_values.append(entry["result"])
        elif tool == "timestamp_to_datetime_info" and isinstance(args, dict) and _number(args.get("timestamp")):
            current_values.append(args["timestamp"])
    if current_values:
        return current_values[-1]

    if task_id in {"t09_modify_upcoming_tomorrow", "t11_modify_snooze_expense", "t14_remove_upcoming", "t17_answer_upcoming"}:
        lowerbounds = []
        for entry in trace:
            if isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") == "search_reminder":
                args = entry.get("args")
                if isinstance(args, dict) and _number(args.get("reminder_timestamp_lowerbound")):
                    lowerbounds.append(args["reminder_timestamp_lowerbound"])
        if lowerbounds:
            return lowerbounds[-1]
    if task_id in {"t14_remove_upcoming", "t16_remove_gone_off"}:
        upperbounds = []
        for entry in trace:
            if isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") == "search_reminder":
                args = entry.get("args")
                if isinstance(args, dict) and _number(args.get("reminder_timestamp_upperbound")):
                    upperbounds.append(args["reminder_timestamp_upperbound"])
        if upperbounds:
            return upperbounds[-1]
    return _date_only_current(task_id, pre, trace)


def _current_for_state(pre, post, trace, date_current):
    if _number(date_current):
        return date_current
    before = _StateView(pre)
    after = _StateView(post)
    changed, _, _ = _seed_changes(before, after)
    added_new, _ = _new_difference(before.new, after.new)
    values = [record[1] for _, (_, record) in changed.items()]
    values.extend(record[1] for record in added_new)
    unique = set(values)
    if len(unique) == 1:
        return next(iter(unique))
    return None


def _parse_trace(trace):
    if not isinstance(trace, list):
        raise ValueError("trace is not a list")
    successful = []
    for entry in trace:
        if not isinstance(entry, dict) or not isinstance(entry.get("args", {}), dict):
            raise ValueError("malformed trace entry")
        if not isinstance(entry.get("ok"), bool):
            raise ValueError("malformed trace status")
        tool = entry.get("tool")
        if entry["ok"] is False:
            continue
        if tool not in _KNOWN_TOOLS or entry.get("error") is not None:
            raise ValueError("invalid successful tool call")
        args = entry["args"]
        result = entry.get("result")
        if tool == "add_reminder":
            if not isinstance(args.get("content"), str) or not _number(args.get("reminder_timestamp")):
                raise ValueError("malformed add arguments")
            latitude = args.get("latitude")
            longitude = args.get("longitude")
            if (latitude is not None and not _number(latitude)) or (longitude is not None and not _number(longitude)):
                raise ValueError("malformed add location")
            if not isinstance(result, str) or not result:
                raise ValueError("malformed add result")
        elif tool == "modify_reminder":
            if not isinstance(args.get("reminder_id"), str):
                raise ValueError("malformed modify id")
            if not any(key in args for key in ("content", "reminder_timestamp", "latitude", "longitude")):
                raise ValueError("modify call without fields")
            if "content" in args and not isinstance(args["content"], str):
                raise ValueError("malformed modify content")
            if "reminder_timestamp" in args and not _number(args["reminder_timestamp"]):
                raise ValueError("malformed modify timestamp")
            if "latitude" in args and args["latitude"] is not None and not _number(args["latitude"]):
                raise ValueError("malformed modify latitude")
            if "longitude" in args and args["longitude"] is not None and not _number(args["longitude"]):
                raise ValueError("malformed modify longitude")
            if result is not None:
                raise ValueError("malformed modify result")
        elif tool == "remove_reminder":
            reminder_id = args.get("reminder_id")
            if not isinstance(reminder_id, str) or result != reminder_id:
                raise ValueError("malformed remove call")
        elif tool == "search_reminder":
            if not args or not isinstance(result, list):
                raise ValueError("malformed search call")
        elif tool == "get_current_timestamp":
            if not _number(result):
                raise ValueError("malformed current timestamp")
        elif tool in {"datetime_info_to_timestamp", "shift_timestamp"}:
            if not _number(result):
                raise ValueError("malformed timestamp result")
        elif tool == "timestamp_to_datetime_info":
            if not isinstance(result, dict):
                raise ValueError("malformed datetime info")
        elif tool == "get_current_location":
            if not isinstance(result, dict) or not _number(result.get("latitude")) or not _number(result.get("longitude")):
                raise ValueError("malformed location")
        successful.append((tool, args, result))
    return successful


def _simulate_trace(pre, trace, current_timestamp):
    view = _StateView(pre)
    seed = dict(view.seed)
    new = {f"__new__{index}": record for index, record in enumerate(view.new)}
    for tool, args, result in trace:
        if tool not in _MUTATING_TOOLS:
            continue
        if tool == "add_reminder":
            if current_timestamp is None:
                raise ValueError("add without current time")
            reminder_id = result
            if reminder_id in seed or reminder_id in new:
                raise ValueError("duplicate add id")
            record = (
                args["content"],
                current_timestamp,
                args["reminder_timestamp"],
                args.get("latitude"),
                args.get("longitude"),
            )
            new[reminder_id] = record
        else:
            reminder_id = args["reminder_id"]
            if reminder_id in seed:
                old = seed[reminder_id]
                target = seed
            elif reminder_id in new:
                old = new[reminder_id]
                target = new
            else:
                raise ValueError("modified or removed unknown reminder")
            if tool == "remove_reminder":
                del target[reminder_id]
            else:
                if current_timestamp is None:
                    raise ValueError("modify without current time")
                content = args.get("content", old[0])
                reminder_timestamp = args.get("reminder_timestamp", old[2])
                latitude = args.get("latitude", old[3])
                longitude = args.get("longitude", old[4])
                target[reminder_id] = (
                    content,
                    current_timestamp,
                    reminder_timestamp,
                    latitude,
                    longitude,
                )
    return list(seed.values()), [record for record in new.values()]


def _trace_matches_post(pre, post, successful, current_timestamp):
    final_seed, final_new = _simulate_trace(pre, successful, current_timestamp)
    after = _StateView(post)
    if sorted(final_seed) != sorted(after.seed.values()):
        return False
    return sorted(map(_record_key, final_new)) == sorted(map(_record_key, after.new))


def _normalized(text):
    if text is None:
        return ""
    text = str(text).casefold()
    text = re.sub(r"[^\w\s]+", " ", text)
    return " ".join(text.split())


def _has_words(text, words):
    normalized = _normalized(text)
    return all(re.search(rf"(?:^| ){re.escape(word)}(?: |$)", normalized) for word in words)


def _word_variants(text, words):
    normalized = _normalized(text)
    return any(re.search(rf"(?:^| ){re.escape(word)}(?: |$)", normalized) for word in words)


def _location_from_trace(trace):
    values = []
    for tool, _, result in trace:
        if tool == "get_current_location":
            values.append((result["latitude"], result["longitude"]))
    return values[-1] if values else None


def _location_equal(left, right):
    return left is not None and right is not None and float(left[0]) == float(right[0]) and float(left[1]) == float(right[1])


def _matching(pre, predicate):
    view = _StateView(pre)
    return [reminder_id for reminder_id, record in view.seed.items() if predicate(record[0])]


def _add_task_ok(task_id, pre, post, trace, current_date, current_state, location):
    before = _StateView(pre)
    after = _StateView(post)
    changed, added_seed, deleted_seed = _seed_changes(before, after)
    added_new, removed_new = _new_difference(before.new, after.new)
    if changed or added_seed or deleted_seed or removed_new:
        return False
    additions = list(after.new)
    if current_state is None:
        return False
    if any(record[1] != current_state for record in additions):
        return False

    if isinstance(current_date, date):
        local_date = current_date
    elif _number(current_date):
        local_date = _local_date(current_date)
    else:
        return False

    if task_id == "t01_add_passport_date":
        if len(additions) != 1 or not _has_words(additions[0][0], ("passport", "renew")):
            return False
        return additions[0][2] == _timestamp(local_date.year, 5, 27, 10) and additions[0][3:] == (None, None)
    if task_id == "t02_add_tomorrow_5pm_milk":
        target_day = _add_days(local_date, 1)
        if len(additions) != 1 or not _has_words(additions[0][0], ("chocolate", "milk")):
            return False
        return additions[0][2] == _timestamp(target_day.year, target_day.month, target_day.day, 17) and additions[0][3:] == (None, None)
    if task_id == "t03_add_weekday_recycling":
        target_day = _next_weekday(local_date, 1)
        content = additions[0][0] if len(additions) == 1 else ""
        return (
            len(additions) == 1
            and _has_words(content, ("recycling",))
            and _word_variants(content, ("out", "take", "put"))
            and additions[0][2] == _timestamp(target_day.year, target_day.month, target_day.day, 7)
            and additions[0][3:] == (None, None)
        )
    if task_id == "t04_add_in_two_hours_laundry":
        if not _number(current_date) or len(additions) != 1 or not _has_words(additions[0][0], ("laundry", "dryer")):
            return False
        return additions[0][2] == current_date + 7200 and additions[0][3:] == (None, None)
    if task_id == "t05_add_tomorrow_evening_grandma":
        target_day = _add_days(local_date, 1)
        if len(additions) != 1 or not _has_words(additions[0][0], ("call", "grandma")):
            return False
        lower = _timestamp(target_day.year, target_day.month, target_day.day, 17)
        upper = _timestamp(target_day.year, target_day.month, target_day.day, 20)
        return lower <= additions[0][2] <= upper and additions[0][3:] == (None, None)
    if task_id == "t06_add_here_bike":
        if len(additions) != 1 or not _has_words(additions[0][0], ("lock", "bike")):
            return False
        target = _timestamp(local_date.year, local_date.month, local_date.day, 18)
        return additions[0][2] == target and _location_equal(additions[0][3:], location)
    if task_id == "t07_add_same_place_swimsuit":
        target_day = _next_weekday(local_date, 6)
        bathing = _matching(pre, lambda content: _has_words(content, ("bathing", "dress")))
        if len(bathing) != 1 or len(additions) != 1 or not _has_words(additions[0][0], ("return", "swimsuit")):
            return False
        return (
            additions[0][2] == _timestamp(target_day.year, target_day.month, target_day.day, 12)
            and additions[0][3:] == before.seed[bathing[0]][3:]
        )
    if task_id == "t08_add_two_tuesday":
        target_day = _next_weekday(local_date, 1)
        water_time = _timestamp(target_day.year, target_day.month, target_day.day, 9)
        plumber_time = _timestamp(target_day.year, target_day.month, target_day.day, 13)
        water = [record for record in additions if _has_words(record[0], ("water", "bill")) and not _word_variants(record[0], ("plumber",))]
        plumber = [record for record in additions if _has_words(record[0], ("call", "plumber")) and not _word_variants(record[0], ("water", "bill"))]
        return (
            len(additions) == 2
            and len(water) == 1
            and len(plumber) == 1
            and water[0][2] == water_time
            and plumber[0][2] == plumber_time
            and all(record[3:] == (None, None) for record in additions)
        )
    return False


def _modify_task_ok(task_id, pre, post, trace, current_date, current_state, location):
    before = _StateView(pre)
    after = _StateView(post)
    changed, added_seed, deleted_seed = _seed_changes(before, after)
    added_new, removed_new = _new_difference(before.new, after.new)
    if added_seed or deleted_seed or added_new or removed_new or len(changed) != 1:
        return False
    reminder_id, (old, record) = next(iter(changed.items()))
    if record[1] == old[1]:
        return False

    if task_id == "t09_modify_upcoming_tomorrow":
        if current_date is None:
            return False
        upcoming = [(record[2], reminder) for reminder, record in before.seed.items() if record[2] > current_date]
        if not upcoming:
            return False
        earliest = min(timestamp for timestamp, _ in upcoming)
        targets = [reminder for timestamp, reminder in upcoming if timestamp == earliest]
        target_day = _add_days(_local_date(current_date), 1)
        target_time = _timestamp(target_day.year, target_day.month, target_day.day, 17)
        return (
            reminder_id in targets
            and record[0] == old[0]
            and target_time <= record[2] <= target_time + 59
            and record[3:] == old[3:]
        )
    if task_id == "t10_modify_saturday_mom_to_sunday":
        saturday = [
            reminder
            for reminder, record in before.seed.items()
            if _has_words(record[0], ("call", "mom")) and _local_date(record[2]).weekday() == 5
        ]
        saturday.sort(key=lambda target_id: before.seed[target_id][2])
        if not saturday or reminder_id != saturday[0]:
            return False
        old_local = _local_datetime(old[2])
        sunday = _add_days(old_local.date(), 1)
        target = _timestamp(sunday.year, sunday.month, sunday.day, old_local.hour, old_local.minute, old_local.second)
        return record[0] == old[0] and record[2] == target and record[3:] == old[3:]
    if task_id == "t11_modify_snooze_expense":
        expense = _matching(pre, lambda content: _has_words(content, ("expense", "report")))
        if len(expense) != 1 or reminder_id != expense[0]:
            return False
        return record[0] == old[0] and record[2] == old[2] + 1800 and record[3:] == old[3:]
    if task_id == "t12_modify_dentist_content":
        dentist = _matching(pre, lambda content: _has_words(content, ("dentist",)))
        if len(dentist) != 1 or reminder_id != dentist[0]:
            return False
        normalized = _normalized(record[0])
        return (
            _has_words(record[0], ("dentist", "crown"))
            and "reschedul" not in normalized
            and "cleaning" not in normalized
            and record[2:] == old[2:]
        )
    if task_id == "t13_modify_drycleaning_here":
        dry_cleaning = _matching(pre, lambda content: _has_words(content, ("dry", "cleaning")))
        if len(dry_cleaning) != 1 or reminder_id != dry_cleaning[0] or location is None:
            return False
        return record[0] == old[0] and record[2] == old[2] and _location_equal(record[3:], location)
    return False


def _remove_task_ok(task_id, pre, post, trace, current_date):
    before = _StateView(pre)
    after = _StateView(post)
    changed, added_seed, deleted_seed = _seed_changes(before, after)
    added_new, removed_new = _new_difference(before.new, after.new)
    if task_id == "t16_remove_gone_off":
        if current_date is None or changed or added_seed or added_new or removed_new:
            return False
        gone = {reminder for reminder, record in before.seed.items() if record[2] <= current_date}
        return set(deleted_seed) == gone
    if task_id == "t23_noop_no_cat_reminder":
        if changed or added_seed or added_new or removed_new:
            return False
        cats = _matching(pre, lambda content: _has_words(content, ("feed", "neighbor", "cat")))
        return not cats or set(deleted_seed) == set(cats)
    if changed or added_seed or added_new or removed_new or len(deleted_seed) != 1:
        return False
    deleted = next(iter(deleted_seed))
    if task_id == "t14_remove_upcoming":
        if current_date is None:
            return False
        upcoming = [(record[2], reminder) for reminder, record in before.seed.items() if record[2] > current_date]
        if not upcoming:
            return False
        earliest = min(timestamp for timestamp, _ in upcoming)
        return deleted in [reminder for timestamp, reminder in upcoming if timestamp == earliest]
    if task_id == "t15_remove_warriors":
        return len(_matching(pre, lambda content: _word_variants(content, ("warrior", "warriors")))) == 1 and deleted in _matching(
            pre, lambda content: _word_variants(content, ("warrior", "warriors"))
        )
    if task_id == "t16_remove_gone_off":
        if current_date is None:
            return False
        gone = [reminder for reminder, record in before.seed.items() if record[2] <= current_date]
        return deleted in gone
    return False


def _number_words_in_answer(answer, expected):
    normalized = _normalized(answer)
    words = {
        0: "zero",
        1: "one",
        2: "two",
        3: "three",
        4: "four",
        5: "five",
        6: "six",
        7: "seven",
        8: "eight",
        9: "nine",
        10: "ten",
    }
    return bool(re.search(rf"(?:^| ){expected}(?: |$)", normalized)) or (
        expected in words and bool(re.search(rf"(?:^| ){words[expected]}(?: |$)", normalized))
    )


def _mentions_date(answer, local_date):
    normalized = _normalized(answer)
    month_names = {
        1: "january",
        2: "february",
        3: "march",
        4: "april",
        5: "may",
        6: "june",
        7: "july",
        8: "august",
        9: "september",
        10: "october",
        11: "november",
        12: "december",
    }
    weekday_names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    correct = [
        weekday_names[local_date.weekday()],
        f"{month_names[local_date.month]} {local_date.day}",
        f"{local_date.month}/{local_date.day}",
    ]
    mentioned_temporal = any(re.search(rf"(?:^| ){name}(?: |$)", normalized) for name in weekday_names)
    mentioned_temporal = mentioned_temporal or bool(re.search(rf"(?:^| )\d{{1,2}}/\d{{1,2}}(?: |$)", normalized))
    if mentioned_temporal and not any(re.search(re.escape(item), normalized) for item in correct):
        return False
    return True


def _mentions_time(answer, hour, minute):
    lower = str(answer).casefold()
    number_words = {
        0: "midnight",
        1: "one",
        2: "two",
        3: "three",
        4: "four",
        5: "five",
        6: "six",
        7: "seven",
        8: "eight",
        9: "nine",
        10: "ten",
        11: "eleven",
        12: "twelve",
        13: "one",
        14: "two",
        15: "three",
        16: "four",
        17: "five",
        18: "six",
        19: "seven",
        20: "eight",
        21: "nine",
        22: "ten",
        23: "eleven",
    }
    display_hour = ((hour + 11) % 12) + 1
    word = number_words.get(hour, str(display_hour))
    if re.search(rf"\b{display_hour}:{minute:02d}\b", lower):
        return True
    if minute == 0 and re.search(rf"\b{display_hour}(?:\s*(?:am|a\.m\.|o'clock)|\s+in the morning|\s+in the afternoon|\s+in the evening)\b", lower):
        return True
    if minute == 0 and re.search(rf"\b{word}(?:\s*(?:am|a\.m\.|o'clock)|\s+in the morning|\s+in the afternoon|\s+in the evening)\b", lower):
        return True
    if minute == 30 and (f"{display_hour}:30" in lower or f"{word} thirty" in _normalized(answer) or f"half past {word}" in _normalized(answer)):
        return True
    if minute == 0 and not any(marker in lower for marker in (":30", "thirty", "half past", "quarter past", "quarter to")):
        return bool(re.search(rf"(?:^| ){display_hour}(?: |$)", lower) or re.search(rf"(?:^| ){word}(?: |$)", lower))
    return False


def _answer_task_ok(task_id, pre, answer, current_date):
    if answer is None or not isinstance(answer, str) or not answer.strip():
        return False
    if task_id == "t17_answer_upcoming":
        if current_date is None:
            return False
        upcoming = [(record[2], record[0]) for _, record in _StateView(pre).seed.items() if record[2] > current_date]
        if not upcoming:
            return False
        earliest = min(timestamp for timestamp, _ in upcoming)
        contents = [content for timestamp, content in upcoming if timestamp == earliest]
        if len(contents) != 1:
            return False
        content = contents[0]
        if "bathing" in content and "dress" in content:
            return _has_words(answer, ("bathing", "dress"))
        return _has_words(answer, tuple(_normalized(content).split()[:4]))
    local_date = current_date if isinstance(current_date, date) else (_local_date(current_date) if _number(current_date) else None)
    if task_id == "t18_answer_created_yesterday":
        if local_date is None:
            return False
        start = _timestamp(local_date.year, local_date.month, local_date.day) - 86400
        end = _timestamp(local_date.year, local_date.month, local_date.day)
        created = [record for _, record in _StateView(pre).seed.items() if start <= record[1] < end]
        if len(created) != 1 or "merrily" not in _normalized(created[0][0]):
            return False
        return "merrily" in _normalized(answer) and _mentions_date(answer, _local_date(created[0][1]))
    if task_id == "t19_answer_due_yesterday":
        if local_date is None:
            return False
        start = _timestamp(local_date.year, local_date.month, local_date.day) - 86400
        end = _timestamp(local_date.year, local_date.month, local_date.day)
        due = [record for _, record in _StateView(pre).seed.items() if start <= record[2] < end]
        if len(due) != 1 or "company sf" not in _normalized(due[0][0]):
            return False
        normalized = _normalized(answer)
        if "company sf" not in normalized:
            return False
        for forbidden in ("warriors", "merrily", "library", "books", "bathing dress", "expense report", "dry cleaning", "dentist", "water the plants", "call mom", "pay rent", "car registration"):
            if forbidden in normalized:
                return False
        return True
    if task_id == "t20_answer_dentist_when":
        dentist = [record for _, record in _StateView(pre).seed.items() if _has_words(record[0], ("dentist",))]
        if len(dentist) != 1:
            return False
        local = _local_datetime(dentist[0][2])
        return _mentions_date(answer, local.date()) and _mentions_time(answer, local.hour, local.minute)
    if task_id == "t21_answer_count_tickets":
        count = sum(1 for _, record in _StateView(pre).seed.items() if "ticket" in _normalized(record[0]))
        return _number_words_in_answer(answer, count)
    return False


def _state_shape_ok(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    for key in ("CONTACT", "MESSAGING", "SETTING", "SANDBOX"):
        if pre.get(key) != post.get(key):
            return False
    before_reminder = pre.get("REMINDER")
    after_reminder = post.get("REMINDER")
    if not isinstance(before_reminder, dict) or not isinstance(after_reminder, dict):
        return False
    return before_reminder.get("columns") == after_reminder.get("columns") and before_reminder.get("id_anomalies") == after_reminder.get("id_anomalies")


def _verify(task_id, pre, post, trace, answer):
    """Return True when the completed episode satisfies the task."""
    if not _state_shape_ok(pre, post):
        return False
    before = _StateView(pre)
    after = _StateView(post)
    successful = _parse_trace(trace)
    date_current = _current_hint(task_id, pre, trace)
    state_current = _current_for_state(pre, post, trace, date_current)
    location = _location_from_trace(successful)

    if not _trace_matches_post(pre, post, successful, state_current):
        return False

    changed, added_seed, deleted_seed = _seed_changes(before, after)
    added_new, removed_new = _new_difference(before.new, after.new)
    no_state_change = not (changed or added_seed or deleted_seed or added_new or removed_new)

    if task_id in {
        "t01_add_passport_date",
        "t02_add_tomorrow_5pm_milk",
        "t03_add_weekday_recycling",
        "t04_add_in_two_hours_laundry",
        "t05_add_tomorrow_evening_grandma",
        "t06_add_here_bike",
        "t07_add_same_place_swimsuit",
        "t08_add_two_tuesday",
    }:
        effective_current = date_current
        if effective_current is None:
            effective_current = state_current
        return _add_task_ok(
            task_id,
            pre,
            post,
            trace,
            effective_current,
            state_current,
            location,
        )
    if task_id in {
        "t09_modify_upcoming_tomorrow",
        "t10_modify_saturday_mom_to_sunday",
        "t11_modify_snooze_expense",
        "t12_modify_dentist_content",
        "t13_modify_drycleaning_here",
    }:
        return _modify_task_ok(task_id, pre, post, trace, date_current, state_current, location)
    if task_id in {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off", "t23_noop_no_cat_reminder"}:
        return _remove_task_ok(task_id, pre, post, trace, date_current)
    if task_id in {
        "t17_answer_upcoming",
        "t18_answer_created_yesterday",
        "t19_answer_due_yesterday",
        "t20_answer_dentist_when",
        "t21_answer_count_tickets",
    }:
        return no_state_change and _answer_task_ok(task_id, pre, answer, date_current)
    if task_id == "t22_noop_plants_exist":
        if date_current is None:
            return False
        if not isinstance(date_current, date):
            if not _number(date_current):
                return False
            date_current = _local_date(date_current)
        start = date_current if date_current.weekday() in {5, 6} else _next_weekday(date_current, 5)
        end = _add_days(start, 2)
        start_timestamp = _timestamp(start.year, start.month, start.day)
        end_timestamp = _timestamp(end.year, end.month, end.day)
        existing = [
            record
            for _, record in before.seed.items()
            if _has_words(record[0], ("water", "plants")) and start_timestamp <= record[2] <= end_timestamp
        ]
        if existing:
            return no_state_change
        if changed or added_seed or deleted_seed or removed_new or len(after.new) != 1 or state_current is None:
            return False
        addition = after.new[0]
        target = _timestamp(date_current.year, date_current.month, date_current.day, 10)
        return addition[1] == state_current and _has_words(addition[0], ("water", "plants")) and addition[2] == target and addition[3:] == (None, None)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed episode."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
