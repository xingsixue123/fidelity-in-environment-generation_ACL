import math
import re
from datetime import datetime, timedelta, timezone


_LA_TIMEZONE = timezone(timedelta(hours=-7))
_DEFAULT_CURRENT_TIME = 1778862600.0
_TOOLS = {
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


def _fail():
    return "FAIL"


def _normalise(value):
    if not isinstance(value, str):
        return ""
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _tokens(value):
    return set(re.findall(r"[a-z0-9]+", value.casefold()))


def _same_text(left, right):
    return _normalise(left) == _normalise(right)


def _has_all(text, words):
    normalised = _normalise(text)
    return all(word in normalised for word in words)


def _has_any(text, words):
    normalised = _normalise(text)
    return any(word in normalised for word in words)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _close(left, right, tolerance=60.0):
    return _is_number(left) and _is_number(right) and abs(float(left) - float(right)) <= tolerance


def _location_close(left, right, tolerance=1e-6):
    return (
        _is_number(left)
        and _is_number(right)
        and abs(float(left) - float(right)) <= tolerance
    )


def _record(row, reminder_id):
    if not isinstance(row, dict):
        return None
    required = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
    if not required.issubset(row):
        return None
    result = dict(row)
    result["reminder_id"] = reminder_id
    return result


def _reminder_data(state):
    if not isinstance(state, dict):
        return None
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        return None
    columns = reminder.get("columns")
    if not isinstance(columns, list):
        return None
    if reminder.get("id_anomalies"):
        return None
    seed = reminder.get("seed")
    new = reminder.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None
    records = {}
    for reminder_id, row in seed.items():
        if not isinstance(reminder_id, str):
            return None
        record = _record(row, reminder_id)
        if record is None or reminder_id in records:
            return None
        records[reminder_id] = record
    for index, row in enumerate(new):
        reminder_id = f"__new_{index}"
        record = _record(row, reminder_id)
        if record is None or reminder_id in records:
            return None
        records[reminder_id] = record
    return records, columns, reminder


def _current_time(trace):
    if not isinstance(trace, list):
        return None
    values = []
    for entry in trace:
        if not isinstance(entry, dict) or entry.get("tool") != "get_current_timestamp":
            continue
        if entry.get("ok") is True and entry.get("error") is None and _is_number(entry.get("result")):
            values.append(float(entry["result"]))
    return values[0] if values else _DEFAULT_CURRENT_TIME


def _successful(trace, tool_name):
    if not isinstance(trace, list):
        return False
    return [
        entry
        for entry in trace
        if isinstance(entry, dict)
        and entry.get("tool") == tool_name
        and entry.get("ok") is True
        and entry.get("error") is None
        and isinstance(entry.get("args"), dict)
    ]


def _trace_shape_ok(trace):
    if not isinstance(trace, list):
        return False
    for entry in trace:
        if not isinstance(entry, dict):
            return False
        if not isinstance(entry.get("tool"), str) or not isinstance(entry.get("args"), dict):
            return False
        if entry.get("ok") is True and entry.get("tool") not in _TOOLS:
            return False
    return True


def _changes(pre_records, post_records):
    added = sorted(set(post_records) - set(pre_records))
    removed = sorted(set(pre_records) - set(post_records))
    changed = sorted(
        reminder_id
        for reminder_id in set(pre_records) & set(post_records)
        if any(pre_records[reminder_id].get(field) != post_records[reminder_id].get(field)
               for field in ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"))
    )
    return added, removed, changed


def _records_match(left, right):
    fields = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
    return all(left.get(field) == right.get(field) for field in fields)


def _setting_location(state):
    setting = state.get("SETTING") if isinstance(state, dict) else None
    if not isinstance(setting, list) or not setting or not isinstance(setting[0], dict):
        return None
    latitude = setting[0].get("latitude")
    longitude = setting[0].get("longitude")
    if not _is_number(latitude) or not _is_number(longitude):
        return None
    return float(latitude), float(longitude)


def _local_day(timestamp):
    return datetime.fromtimestamp(timestamp, _LA_TIMEZONE).date()


def _is_yesterday(timestamp, current_time):
    return _is_number(timestamp) and _is_number(current_time) and _local_day(timestamp) == _local_day(current_time) - timedelta(days=1)


def _upcoming(pre_records, current_time):
    if current_time is None:
        return None
    candidates = [record for record in pre_records.values() if _is_number(record.get("reminder_timestamp")) and record["reminder_timestamp"] >= current_time]
    if not candidates:
        return None
    return min(candidates, key=lambda record: record["reminder_timestamp"])


def _find(pre_records, current_time, words, timestamp_range=None):
    matches = [record for record in pre_records.values() if _has_all(record.get("content", ""), words)]
    if timestamp_range is not None:
        lower, upper = timestamp_range
        matches = [record for record in matches if _is_number(record.get("reminder_timestamp")) and lower <= record["reminder_timestamp"] <= upper]
    return matches[0] if len(matches) == 1 else None


def _all_cat_matches(pre_records):
    return [
        record
        for record in pre_records.values()
        if _has_all(record.get("content", ""), ("cat",)) and _has_any(record.get("content", ""), ("feed", "feeding"))
    ]


def _water_plant_weekend(pre_records, current_time):
    if current_time is None:
        return False
    for record in pre_records.values():
        if not (_has_all(record.get("content", ""), ("water", "plants")) and _is_number(record.get("reminder_timestamp"))):
            continue
        day = _local_day(record["reminder_timestamp"])
        current_day = _local_day(current_time)
        days_ahead = (day - current_day).days
        if days_ahead in (1, 2):
            return True
    return False


def _answer_ok(task_id, answer, pre_records, current_time):
    if not isinstance(answer, str) or not answer.strip():
        return False
    normalised = _normalise(answer)
    if task_id == "t17_answer_upcoming":
        record = _upcoming(pre_records, current_time)
        if record is None:
            return False
        if not _has_all(answer, ("bathing", "dress")):
            return False
        if "no upcoming" in normalised or "tomorrow" in normalised:
            return False
        if _has_any(answer, ("9:30", "nine thirty", "half past nine")) and not _has_all(answer, ("10:30", "ten thirty", "half past ten")):
            return False
        return True
    if task_id == "t18_answer_created_yesterday":
        if not _has_all(answer, ("merrily",)):
            return False
        weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
        mentioned = [day for day in weekdays if day in normalised]
        return not mentioned or "thursday" in mentioned
    if task_id == "t19_answer_due_yesterday":
        if not _has_all(answer, ("company", "sf", "tickets")):
            return False
        return not _has_any(answer, ("library", "books", "warriors"))
    if task_id == "t20_answer_dentist_when":
        if "monday" not in normalised:
            return False
        if not _has_any(answer, ("9", "nine")):
            return False
        return not _has_any(answer, ("9:30", "nine thirty", "half past nine"))
    if task_id == "t21_answer_count_tickets":
        return bool(re.search(r"(^|\D)(3|three)(\D|$)", normalised))
    if task_id == "t22_noop_plants_exist":
        return _has_all(answer, ("plants",)) and _has_any(answer, ("already", "didn't", "did not", "no need", "not add", "didn't add", "no new"))
    if task_id == "t23_noop_no_cat_reminder":
        return _has_all(answer, ("cat",)) and _has_any(answer, ("don't", "do not", "no reminder", "nothing", "wasn't", "not deleted"))
    return True


def _add_supported(trace, content_check, target_time, target_location, current_time):
    additions = _successful(trace, "add_reminder")
    for addition in additions:
        args = addition["args"]
        if not content_check(args.get("content")):
            continue
        result = addition.get("result")
        if not isinstance(result, str) or not result:
            continue
        if target_location is None:
            location_ok = args.get("latitude") is None and args.get("longitude") is None
        else:
            latitude, longitude = target_location
            location_ok = _location_close(args.get("latitude"), latitude) and _location_close(args.get("longitude"), longitude)
        if location_ok and _close(args.get("reminder_timestamp"), target_time, 0):
            return True
        for modification in _successful(trace, "modify_reminder"):
            modify_args = modification["args"]
            if modify_args.get("reminder_id") != result:
                continue
            if not _close(modify_args.get("reminder_timestamp", args.get("reminder_timestamp")), target_time):
                continue
            if target_location is None:
                location_ok = modify_args.get("latitude", args.get("latitude")) is None and modify_args.get("longitude", args.get("longitude")) is None
            else:
                latitude, longitude = target_location
                location_ok = _location_close(modify_args.get("latitude", args.get("latitude")), latitude) and _location_close(modify_args.get("longitude", args.get("longitude")), longitude)
            if location_ok:
                return True
    return False


def _modify_supported(trace, reminder_id, required_fields, final_record):
    for modification in _successful(trace, "modify_reminder"):
        args = modification["args"]
        if args.get("reminder_id") != reminder_id:
            continue
        if all(
            field not in required_fields
            or (field in args and (
                _close(args[field], final_record[field]) if field in ("reminder_timestamp", "creation_timestamp")
                else _location_close(args[field], final_record[field]) if field in ("latitude", "longitude")
                else _same_text(args[field], final_record[field])
            ))
            for field in ("content", "reminder_timestamp", "latitude", "longitude")
        ):
            return True
    return False


def _no_changes(pre_records, post_records):
    added, removed, changed = _changes(pre_records, post_records)
    return not added and not removed and not changed


def _reminder_count(reminder):
    if not isinstance(reminder, dict):
        return None
    return len(reminder.get("seed", {})) + len(reminder.get("new", []))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        if not _trace_shape_ok(trace):
            return _fail()
        pre_data = _reminder_data(pre)
        post_data = _reminder_data(post)
        if pre_data is None or post_data is None:
            return _fail()
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return _fail()
        pre_records, pre_columns, pre_reminder = pre_data
        post_records, post_columns, post_reminder = post_data
        if pre_columns != post_columns:
            return _fail()
        if post_reminder.get("id_anomalies"):
            return _fail()
        for field in ("CONTACT", "MESSAGING", "SETTING"):
            if pre.get(field) != post.get(field):
                return _fail()
        sandbox = post.get("SANDBOX")
        if not isinstance(sandbox, dict):
            return _fail()
        if _no_changes(pre_records, post_records) and pre.get("SANDBOX") != sandbox:
            return _fail()
        current_time = _current_time(trace)
        added, removed, changed = _changes(pre_records, post_records)

        if task_id in {
            "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
            "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
            "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
        }:
            if removed or changed:
                return _fail()
            specs = {
                "t01_add_passport_date": [(1779901200.0, None, lambda content: _has_all(content, ("passport", "renew")))],
                "t02_add_tomorrow_5pm_milk": [(1778976000.0, None, lambda content: _has_all(content, ("chocolate", "milk")))],
                "t03_add_weekday_recycling": [(1779199200.0, None, lambda content: _has_all(content, ("recycling",)) and _has_any(content, ("take", "put", "out")))],
                "t04_add_in_two_hours_laundry": [(None if current_time is None else current_time + 7200, None, lambda content: _has_all(content, ("laundry", "dryer", "move")))],
                "t05_add_tomorrow_evening_grandma": [(1778983200.0, None, lambda content: _has_all(content, ("grandma", "call")))],
                "t06_add_here_bike": [(1778893200.0, _setting_location(post), lambda content: _has_all(content, ("bike", "lock")))],
                "t07_add_same_place_swimsuit": [(1779044400.0, None, lambda content: _has_all(content, ("swimsuit", "return")))],
                "t08_add_two_tuesday": [
                    (1779206400.0, None, lambda content: _has_all(content, ("water", "bill")) and not _has_all(content, ("plumber",))),
                    (1779220800.0, None, lambda content: _has_all(content, ("plumber", "call")) and not _has_all(content, ("water", "bill"))),
                ],
            }[task_id]
            if task_id == "t07_add_same_place_swimsuit":
                source = _find(pre_records, current_time, ("bathing", "dress"))
                if source is None:
                    return _fail()
                specs[0] = (specs[0][0], (source["latitude"], source["longitude"]), specs[0][2])
            if len(added) != len(specs):
                return _fail()
            used = set()
            for target_time, target_location, content_check in specs:
                matched = None
                for reminder_id in added:
                    if reminder_id in used:
                        continue
                    record = post_records[reminder_id]
                    if not content_check(record.get("content", "")):
                        continue
                    if target_time is None or not _close(record.get("reminder_timestamp"), target_time):
                        continue
                    if target_location is None:
                        location_ok = record.get("latitude") is None and record.get("longitude") is None
                    else:
                        latitude, longitude = target_location
                        location_ok = _location_close(record.get("latitude"), latitude) and _location_close(record.get("longitude"), longitude)
                    if not location_ok:
                        continue
                    if current_time is not None and not _close(record.get("creation_timestamp"), current_time, 1.0):
                        continue
                    matched = reminder_id
                    break
                if matched is None or not _add_supported(trace, content_check, target_time, target_location, current_time):
                    return _fail()
                used.add(matched)
            return "PASS"

        if task_id in {"t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense", "t12_modify_dentist_content", "t13_modify_drycleaning_here"}:
            if added:
                return _fail()
            if task_id == "t09_modify_upcoming_tomorrow":
                target = _upcoming(pre_records, current_time)
            elif task_id == "t10_modify_saturday_mom_to_sunday":
                target = _find(pre_records, current_time, ("mom", "call"), (1778862600.0, 1778954400.0))
            elif task_id == "t11_modify_snooze_expense":
                target = _find(pre_records, current_time, ("expense", "report"))
            elif task_id == "t12_modify_dentist_content":
                target = _find(pre_records, current_time, ("dentist",))
            else:
                target = _find(pre_records, current_time, ("dry", "cleaning"))
            if target is None or target["reminder_id"] not in post_records:
                return _fail()
            if removed or set(changed) != {target["reminder_id"]}:
                return _fail()
            final = post_records[target["reminder_id"]]
            if current_time is not None and not _close(final.get("creation_timestamp"), current_time, 1.0):
                return _fail()
            if task_id in {"t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense"}:
                if not _same_text(final.get("content", ""), target.get("content", "")):
                    return _fail()
                if task_id == "t09_modify_upcoming_tomorrow":
                    required = {"reminder_timestamp"}
                    ok = _close(final.get("reminder_timestamp"), 1778976000.0)
                elif task_id == "t10_modify_saturday_mom_to_sunday":
                    required = {"reminder_timestamp"}
                    ok = _close(final.get("reminder_timestamp"), 1779040800.0)
                else:
                    required = {"reminder_timestamp"}
                    ok = _is_number(target.get("reminder_timestamp")) and _close(final.get("reminder_timestamp"), target["reminder_timestamp"] + 1800, 0)
                if final.get("latitude") != target.get("latitude") or final.get("longitude") != target.get("longitude"):
                    return _fail()
            elif task_id == "t12_modify_dentist_content":
                required = {"content"}
                content = final.get("content", "")
                ok = _has_all(content, ("dentist", "crown")) and not _has_any(content, ("resched", "clean"))
                if final.get("reminder_timestamp") != target.get("reminder_timestamp") or final.get("latitude") != target.get("latitude") or final.get("longitude") != target.get("longitude"):
                    return _fail()
            else:
                required = {"latitude", "longitude"}
                location = _setting_location(post)
                if location is None:
                    return _fail()
                ok = _location_close(final.get("latitude"), location[0]) and _location_close(final.get("longitude"), location[1])
                if not _same_text(final.get("content", ""), target.get("content", "")) or final.get("reminder_timestamp") != target.get("reminder_timestamp"):
                    return _fail()
            if not ok or not _modify_supported(trace, target["reminder_id"], required, final):
                return _fail()
            return "PASS"

        if task_id in {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off", "t23_noop_no_cat_reminder"}:
            if task_id == "t14_remove_upcoming":
                target = _upcoming(pre_records, current_time)
                expected_removed = {target["reminder_id"]} if target is not None else None
            elif task_id == "t15_remove_warriors":
                target = _find(pre_records, current_time, ("warriors", "tickets"))
                expected_removed = {target["reminder_id"]} if target is not None else None
            elif task_id == "t16_remove_gone_off":
                if current_time is None:
                    return _fail()
                expected_removed = {
                    reminder_id
                    for reminder_id, record in pre_records.items()
                    if _is_number(record.get("reminder_timestamp")) and record["reminder_timestamp"] <= current_time
                }
            else:
                matches = _all_cat_matches(pre_records)
                if len(matches) > 1:
                    return _fail()
                if not matches:
                    if added or removed or changed:
                        return _fail()
                    return "PASS" if _answer_ok(task_id, answer, pre_records, current_time) else _fail()
                expected_removed = {matches[0]["reminder_id"]}
            if expected_removed is None or set(removed) != expected_removed or added or changed:
                return _fail()
            remove_ids = {entry["args"].get("reminder_id") for entry in _successful(trace, "remove_reminder") if isinstance(entry["args"].get("reminder_id"), str)}
            if not expected_removed.issubset(remove_ids):
                return _fail()
            return "PASS"

        if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday", "t20_answer_dentist_when", "t21_answer_count_tickets"}:
            mutating_tools = {"add_reminder", "modify_reminder", "remove_reminder"}
            has_mutating_call = any(
                isinstance(entry, dict) and entry.get("ok") is True and entry.get("tool") in mutating_tools
                for entry in (trace if isinstance(trace, list) else [])
            )
            if has_mutating_call or not _no_changes(pre_records, post_records) or not _answer_ok(task_id, answer, pre_records, current_time):
                return _fail()
            return "PASS"

        if task_id == "t22_noop_plants_exist":
            if _water_plant_weekend(pre_records, current_time):
                if added or removed or changed:
                    return _fail()
                return "PASS" if _answer_ok(task_id, answer, pre_records, current_time) else _fail()
            if removed or changed or len(added) != 1:
                return _fail()
            record = post_records[added[0]]
            if not _has_all(record.get("content", ""), ("water", "plants")) or not _close(record.get("reminder_timestamp"), 1779037200.0):
                return _fail()
            if current_time is not None and not _close(record.get("creation_timestamp"), current_time, 1.0):
                return _fail()
            return "PASS" if _add_supported(trace, lambda content: _has_all(content, ("water", "plants")), 1779037200.0, None, current_time) else _fail()

        return _fail()
    except Exception:
        return _fail()
