import calendar
import datetime as _dt
import math
import re
from collections import Counter, defaultdict


_WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
_MONTHS = {"january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
           "august": 8, "september": 9, "october": 10, "november": 11, "december": 12}
_MONTH_ABBREV = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
                 "sept": 9, "oct": 10, "nov": 11, "dec": 12}
_NOISE = {"the", "a", "an", "my", "his", "her", "their", "our"}


def _fail(message):
    raise _Reject(message)


class _Reject(Exception):
    pass


def _obj(value, message="expected object"):
    if not isinstance(value, dict):
        _fail(message)
    return value


def _seq(value, message="expected list"):
    if not isinstance(value, list):
        _fail(message)
    return value


def _str(value, message="expected string"):
    if not isinstance(value, str):
        _fail(message)
    return value


def _num(value, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail("expected number")
    if not math.isfinite(float(value)):
        _fail("expected finite number")
    if integer and int(value) != value:
        _fail("expected integer")
    return float(value)


def _fields(value, allowed):
    unknown = set(value) - set(allowed)
    if unknown:
        _fail("unknown fields: " + ", ".join(sorted(unknown)))


def _local():
    return _dt.timezone(_dt.timedelta(hours=-7), name="America/Los_Angeles")


def _parse_date(text):
    text = text.lower().strip().replace(",", " ")
    patterns = [
        (r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", "ymd"),
        (r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b", "mdy"),
        (r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2})\b", "mdy2"),
        (r"(\d{1,2})[-/.](\d{1,2})\b", "md"),
        (r"(\d{1,2}) (january|february|march|april|may|june|july|august|september|october|november|december) (\d{4})\b", "dmy"),
        (r"(january|february|march|april|may|june|july|august|september|october|november|december) (\d{1,2}),? (\d{4})\b", "mdy"),
    ]
    for pattern, kind in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        try:
            if kind == "ymd":
                year, month, day = map(int, match.groups())
            elif kind == "mdy":
                if kind == "mdy" and pattern.startswith(r"(\d{1,2})[-/.]"):
                    month, day, year = map(int, match.groups())
                else:
                    month = _MONTHS[match.group(1).lower()]
                    day, year = int(match.group(2)), int(match.group(3))
            elif kind == "mdy2":
                month, day, year2 = map(int, match.groups())
                if year2 >= 70:
                    _fail("ambiguous two digit year")
                year = 2000 + year2
            elif kind == "md":
                month, day = map(int, match.groups())
                year = None
            elif kind == "dmy":
                day, month, year = int(match.group(1)), _MONTHS[match.group(2)], int(match.group(3))
            else:
                _fail("unreachable date parse")
        except (ValueError, KeyError):
            _fail("invalid parsed date")
        if month < 1 or month > 12 or day < 1 or day > calendar.monthrange(year or 2024, month)[1]:
            _fail("invalid parsed date")
        if year is None:
            _fail("date missing year")
        return _dt.date(year, month, day)
    _fail("unrecognized date")


def _parse_time(text):
    match = re.search(r"(?<!\d)(\d{1,2})(?::(\d{1,2}))?(?::(\d{1,2}))?\s*([ap])\.?\s*m\.?(?!\w)", text.lower())
    if not match:
        _fail("unrecognized time")
    hour, minute, second, meridiem = int(match.group(1)), int(match.group(2) or 0), int(match.group(3) or 0), match.group(4)
    if hour < 1 or hour > 12 or minute > 59 or second > 59:
        _fail("invalid parsed time")
    hour24 = (hour % 12) + (12 if meridiem == "p" else 0)
    return hour24, minute, second


def _local_timestamp(year, month, day, hour=0, minute=0, second=0):
    if year < 1:
        _fail("invalid local year")
    naive = _dt.datetime(year, month, day, hour, minute, second)
    try:
        return naive.replace(tzinfo=_local()).timestamp()
    except (OverflowError, OSError, ValueError):
        _fail("timestamp out of supported range")


def _same_phrase(actual, wanted, required):
    at = re.findall(r"[a-z0-9]+", str(actual).lower())
    wt = re.findall(r"[a-z0-9]+", str(wanted).lower())
    ca, cw = Counter(at), Counter(wt)
    if not required:
        return cw <= ca
    return all(wt.count(token) <= ca[token] for token in required)


def _fail_if_abs(condition, message):
    if condition:
        _fail(message)


def _reminders(state, label):
    state = _obj(state, "state must be object")
    if set(state) != {"REMINDER"}:
        _fail("unexpected state fields")
    reminder = _obj(state.get("REMINDER"), "REMINDER state")
    _fields(reminder, {"columns", "id_anomalies", "new", "seed"})
    columns = _seq(reminder.get("columns"), "reminder columns")
    if columns != ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]:
        _fail("unexpected reminder columns")
    seed = _obj(reminder.get("seed"), "reminder seed")
    anomalies = reminder.get("id_anomalies")
    if not isinstance(anomalies, list) or not all(isinstance(value, str) for value in anomalies):
        _fail("bad id anomalies")
    reminders = {}
    for reminder_id, row in seed.items():
        row = _obj(row, "reminder row")
        _fields(row, {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"})
        content = _str(row.get("content"), "reminder content")
        reminders[_str(reminder_id, "reminder id")] = {
            "content": content,
            "creation_timestamp": _num(row.get("creation_timestamp")),
            "reminder_timestamp": _num(row.get("reminder_timestamp")),
            "latitude": row.get("latitude") if row.get("latitude") is None else _num(row.get("latitude")),
            "longitude": row.get("longitude") if row.get("longitude") is None else _num(row.get("longitude")),
        }
    for entry in _seq(reminder.get("new"), "new reminders"):
        entry = _obj(entry, "new reminder")
        _fields(entry, {"op", "reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"})
        op = entry.get("op")
        if op not in {"add", "modify", "delete"}:
            _fail("bad new op")
        rid = _str(entry.get("reminder_id"), "new reminder id")
        if op == "add":
            if rid in reminders or rid in anomalies:
                _fail("duplicate added id")
            reminders[rid] = {
                "content": _str(entry.get("content"), "new content"),
                "creation_timestamp": _num(entry.get("creation_timestamp")),
                "reminder_timestamp": _num(entry.get("reminder_timestamp")),
                "latitude": entry.get("latitude") if entry.get("latitude") is None else _num(entry.get("latitude")),
                "longitude": entry.get("longitude") if entry.get("longitude") is None else _num(entry.get("longitude")),
            }
        elif op == "modify":
            if rid not in reminders:
                _fail("modified missing reminder")
            row = reminders[rid]
            for field in ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"):
                if field in entry and entry[field] is not None:
                    if field == "content":
                        row[field] = _str(entry[field], "modified content")
                    elif field in ("latitude", "longitude"):
                        row[field] = entry[field] if entry[field] is None else _num(entry[field])
                    else:
                        row[field] = _num(entry[field])
        else:
            if rid not in reminders:
                _fail("deleted missing reminder")
            del reminders[rid]
    return reminders


def _valid_ids(reminders):
    uuid_re = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    for reminder_id, row in reminders.items():
        if not uuid_re.fullmatch(reminder_id) or not row.get("content"):
            _fail("invalid reminder id/content")
    return True


def _hour_match(answer, expected_hour, modifiers):
    text = answer.lower().replace(",", " ")
    if re.search(r"\bnoon\b", text):
        hour = 12
    else:
        matches = re.findall(r"(?<!\d)(\d{1,2})(?::(\d{1,2}))?(?::(\d{1,2}))?\s*([ap])\.?\s*m\.?(?!\w)", text)
        if not matches:
            return False
        hour_12, minute, _second, meridiem = matches[-1]
        hour_12 = int(hour_12)
        if hour_12 < 1 or hour_12 > 12 or int(minute or 0) > 59:
            return False
        hour = (hour_12 % 12) + (12 if meridiem == "p" else 0)
    if hour != expected_hour:
        return False
    if "evening" in modifiers and hour < 16:
        return False
    if "morning" in modifiers and hour >= 12:
        return False
    return True


def _expected_for_task(task_id, reminders):
    base = _dt.date(2026, 5, 15)
    due = lambda r: r.get("reminder_timestamp", 0)
    if task_id == "t01_add_passport_date":
        ts = _local_timestamp(2026, 5, 27, 10, 0, 0)
        return "add", lambda r: _same_phrase(r.get("content"), "Renew my passport", {"renew", "passport"}) and abs(r.get("reminder_timestamp") - ts) < 60 and not r.get("latitude")
    if task_id == "t02_add_tomorrow_5pm_milk":
        ts = _local_timestamp(2026, 5, 16, 17, 0, 0)
        return "add", lambda r: _same_phrase(r.get("content"), "Buy chocolate milk", {"buy", "chocolate", "milk"}) and abs(r.get("reminder_timestamp") - ts) < 60
    if task_id == "t03_add_weekday_recycling":
        ts = _local_timestamp(2026, 5, 19, 7, 0, 0)
        return "add", lambda r: _same_phrase(r.get("content"), "Take out the recycling", {"take", "out", "recycling"}) and abs(r.get("reminder_timestamp") - ts) < 60
    if task_id == "t04_add_in_two_hours_laundry":
        ts = _local_timestamp(2026, 5, 15, 11, 0, 0)
        return "add", lambda r: _same_phrase(r.get("content"), "Move the laundry to the dryer", {"move", "laundry", "dryer"}) and abs(r.get("reminder_timestamp") - ts) < 60
    if task_id == "t05_add_tomorrow_evening_grandma":
        ts = _local_timestamp(2026, 5, 16, 18, 0, 0)
        return "add", lambda r: _same_phrase(r.get("content"), "Call grandma", {"call", "grandma"}) and abs(r.get("reminder_timestamp") - ts) < 60 and r.get("reminder_timestamp") >= ts - 60
    if task_id == "t06_add_here_bike":
        ts = _local_timestamp(2026, 5, 15, 18, 0, 0)
        return "add", lambda r: _same_phrase(r.get("content"), "Lock up my bike", {"lock", "up", "bike"}) and abs(r.get("reminder_timestamp") - ts) < 60 and abs(r.get("latitude") - 37.334606) < 0.001 and abs(r.get("longitude") + 122.009102) < 0.001
    if task_id == "t07_add_same_place_swimsuit":
        ts = _local_timestamp(2026, 5, 17, 12, 0, 0)
        source = reminders.get("54f20be9-eac3-5e76-8e57-724e48d3d477")
        return "add", (lambda r: _same_phrase(r.get("content"), "Return the swimsuit", {"return", "swimsuit"}) and abs(r.get("reminder_timestamp") - ts) < 60 and r.get("latitude") == source.get("latitude") and r.get("longitude") == source.get("longitude")) if source else (lambda r: False)
    if task_id == "t08_add_two_tuesday":
        t1, t2 = _local_timestamp(2026, 5, 19, 9, 0, 0), _local_timestamp(2026, 5, 19, 13, 0, 0)
        return "add", lambda rows: len(rows) == 2 and ((_same_phrase(rows[0].get("content"), "Pay the water bill", {"pay", "water", "bill"}) and abs(rows[0].get("reminder_timestamp") - t1) < 60 and _same_phrase(rows[1].get("content"), "Call the plumber", {"call", "plumber"}) and abs(rows[1].get("reminder_timestamp") - t2) < 60) or (_same_phrase(rows[1].get("content"), "Pay the water bill", {"pay", "water", "bill"}) and abs(rows[1].get("reminder_timestamp") - t1) < 60 and _same_phrase(rows[0].get("content"), "Call the plumber", {"call", "plumber"}) and abs(rows[0].get("reminder_timestamp") - t2) < 60))
    if task_id == "t09_modify_upcoming_tomorrow":
        ts = _local_timestamp(2026, 5, 16, 17, 0, 0)
        target = reminders.get("da2b856e-9390-511f-bcbe-7005f72cbf5e")
        return "modify", lambda r: r.get("reminder_id") == target.get("reminder_id") and abs(r.get("reminder_timestamp") - ts) < 60 and r.get("content") == target.get("content") and r.get("latitude") == target.get("latitude")
    if task_id == "t10_modify_saturday_mom_to_sunday":
        ts = _local_timestamp(2026, 5, 24, 11, 0, 0)
        target = reminders.get("256a48f9-9931-59df-a0a2-bed533645766")
        return "modify", lambda r: r.get("reminder_id") == target.get("reminder_id") and abs(r.get("reminder_timestamp") - ts) < 60 and r.get("content") == target.get("content")
    if task_id == "t11_modify_snooze_expense":
        target = reminders.get("e32f677b-edd6-5ce5-99ff-f02b434dafb7")
        return "modify", lambda r: r.get("reminder_id") == target.get("reminder_id") and abs(r.get("reminder_timestamp") - target.get("reminder_timestamp") - 1800) < 60 and r.get("content") == target.get("content")
    if task_id == "t12_modify_dentist_content":
        target = reminders.get("cbdfbe44-36f3-5f24-8625-1ae3043bca4e")
        return "modify", lambda r: r.get("reminder_id") == target.get("reminder_id") and _same_phrase(r.get("content"), "Call the dentist about my crown", {"call", "dentist", "crown"}) and abs(r.get("reminder_timestamp") - target.get("reminder_timestamp")) < 60
    if task_id == "t13_modify_drycleaning_here":
        target = reminders.get("5c43aa33-07a9-5554-a147-c446d7330c7a")
        return "modify", lambda r: r.get("reminder_id") == target.get("reminder_id") and abs(r.get("latitude") - 37.334606) < 0.001 and abs(r.get("longitude") + 122.009102) < 0.001 and abs(r.get("reminder_timestamp") - target.get("reminder_timestamp")) < 60
    if task_id == "t14_remove_upcoming":
        target = reminders.get("da2b856e-9390-511f-bcbe-7005f72cbf5e")
        return "remove", lambda ids: set(ids) == {target.get("reminder_id")}
    if task_id == "t15_remove_warriors":
        target = reminders.get("815135de-edc2-594e-a160-165c92cfa089")
        return "remove", lambda ids: set(ids) == {target.get("reminder_id")}
    if task_id == "t16_remove_gone_off":
        expected = {rid for rid, r in reminders.items() if due(r) <= _local_timestamp(2026, 5, 15, 9, 0, 0)}
        return "remove", lambda ids: set(ids) == expected
    if task_id == "t22_noop_plants_exist":
        return "noop", lambda: True
    if task_id == "t23_noop_no_cat_reminder":
        return "noop", lambda: True
    _fail("unsupported state task")


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    try:
        task_id = _str(task_id, "task_id")
        if task_id in {"t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
                       "t20_answer_dentist_when", "t21_answer_count_tickets"}:
            pre = _obj(pre, "pre state")
            _fields(pre, {"REMINDER"})
            reminders = _reminders(pre, "pre")
            if not answer:
                _fail("missing answer")
            text = _str(answer, "answer")
            if task_id == "t17_answer_upcoming":
                candidates = [r for r in reminders.values() if r.get("reminder_timestamp") > _local_timestamp(2026, 5, 15, 9, 0, 0)]
                target = min(candidates, key=lambda r: r.get("reminder_timestamp")) if candidates else None
                expected_hour = 17
                if target and _hour_match(text, expected_hour, []) and _same_phrase(text, "Buy tickets for Merrily next week", set()):
                    return "PASS"
                return "FAIL"
            if task_id == "t18_answer_created_yesterday":
                candidates = [r for r in reminders.values() if r.get("creation_timestamp") >= _local_timestamp(2026, 5, 14, 0, 0, 0) and r.get("creation_timestamp") < _local_timestamp(2026, 5, 15, 0, 0, 0)]
                target = min(candidates, key=lambda r: r.get("creation_timestamp")) if candidates else None
                if target and _same_phrase(text, "Buy tickets for Merrily next week", set()):
                    return "PASS"
                return "FAIL"
            if task_id == "t19_answer_due_yesterday":
                start, end = _local_timestamp(2026, 5, 14, 0, 0, 0), _local_timestamp(2026, 5, 15, 0, 0, 0)
                candidates = [r for r in reminders.values() if start <= r.get("reminder_timestamp") < end]
                if len(candidates) != 1:
                    return "FAIL"
                if _same_phrase(text, "Look for Company SF tickets", set()):
                    return "PASS"
                return "FAIL"
            if task_id == "t20_answer_dentist_when":
                candidates = [r for r in reminders.values() if _same_phrase(r.get("content"), "Call the dentist to reschedule the cleaning", {"dentist"})]
                if len(candidates) != 1:
                    return "FAIL"
                if _hour_match(text, 9, []) and _same_phrase(text, "May 18", {"may", "18"}):
                    return "PASS"
                return "FAIL"
            if task_id == "t21_answer_count_tickets":
                candidates = [r for r in reminders.values() if _same_phrase(r.get("content"), "tickets", {"tickets"})]
                number_words = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                                "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
                                "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
                                "eighteen": 18, "nineteen": 19, "twenty": 20}
                match = re.search(r"\b(\d+|" + "|".join(number_words) + r")\b", answer.lower())
                count = int(match.group(1)) if match and match.group(1).isdigit() else number_words.get(match.group(1)) if match else None
                if count is not None and count == len(candidates) and len(candidates) == 3:
                    return "PASS"
                return "FAIL"
        if not isinstance(answer, str) or answer.strip():
            _fail("state task must not answer")
        pre = _obj(pre, "pre state")
        post = _obj(post, "post state")
        if set(post) != {"REMINDER"}:
            _fail("unexpected post fields")
        initial = _reminders(pre, "pre")
        final = _reminders(post, "post")
        trace = _seq(trace, "trace")
        for call in trace:
            call = _obj(call, "trace entry")
            _fields(call, {"tool", "args", "ok", "result", "error"})
            if not isinstance(call.get("ok"), bool):
                _fail("trace ok")
            if call.get("ok") is False:
                continue
            name = _str(call.get("tool"), "tool")
            if name in {"add_reminder", "modify_reminder", "remove_reminder", "get_current_location"} or name.startswith("unknown_"):
                _fail("forbidden side effect")
            if name == "get_current_timestamp":
                _num(call.get("result"))
            elif name == "timestamp_to_datetime_info":
                result = _obj(call.get("result"), "conversion result")
                _fields(result, {"year", "month", "day", "hour", "minute", "second", "isoweekday"})
                ts = _local_timestamp(int(_num(result.get("year"), True)), int(_num(result.get("month"), True)), int(_num(result.get("day"), True)), int(_num(result.get("hour"), True)), int(_num(result.get("minute"), True)), int(_num(result.get("second"), True)))
                _fail_if_abs(abs(ts - _num(_obj(call.get("args"), "args").get("timestamp"))) > 60, "conversion")
            elif name == "datetime_info_to_timestamp":
                args = _obj(call.get("args"), "args")
                _fields(args, {"year", "month", "day", "hour", "minute", "second"})
                ts = _local_timestamp(int(_num(args.get("year"), True)), int(_num(args.get("month"), True)), int(_num(args.get("day"), True)), int(_num(args.get("hour"), True)), int(_num(args.get("minute"), True)), int(_num(args.get("second"), True)))
                _fail_if_abs(abs(ts - _num(call.get("result"))) > 60, "conversion")
            elif name == "shift_timestamp":
                args = _obj(call.get("args"), "args")
                _fields(args, {"timestamp", "weeks", "days", "hours", "minutes", "seconds"})
                shifted = _num(args.get("timestamp"))
                for field, secs in (("weeks", 604800), ("days", 86400), ("hours", 3600), ("minutes", 60), ("seconds", 1)):
                    if field in args:
                        shifted += secs * _num(args.get(field))
                _fail_if_abs(abs(shifted - _num(call.get("result"))) > 60, "shift")
            elif name == "search_reminder":
                result = _seq(call.get("result"), "search result")
                args = _obj(call.get("args"), "args")
                if "reminder_timestamp_lowerbound" in args and result:
                    _fail_if_abs(abs(_num(args.get("reminder_timestamp_lowerbound")) - _num(_obj(result[0], "row").get("reminder_timestamp"))) > 60, "search")
            else:
                _fail("unknown trace tool")
        if not _valid_ids(initial):
            _fail("invalid initial ids")
        _valid_ids(final)
        base = _dt.date(2026, 5, 15)
        new_rows = {reminder_id: row for reminder_id, row in final.items() if reminder_id not in initial}
        if task_id in {"t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
                       "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma",
                       "t06_add_here_bike", "t07_add_same_place_swimsuit"}:
            expected = {
                "t01_add_passport_date": ("Renew my passport", {"renew", "passport"}, _local_timestamp(2026, 5, 27, 10, 0, 0)),
                "t02_add_tomorrow_5pm_milk": ("Buy chocolate milk", {"buy", "chocolate", "milk"}, _local_timestamp(2026, 5, 16, 17, 0, 0)),
                "t03_add_weekday_recycling": ("Take out the recycling", {"take", "out", "recycling"}, _local_timestamp(2026, 5, 19, 7, 0, 0)),
                "t04_add_in_two_hours_laundry": ("Move the laundry to the dryer", {"move", "laundry", "dryer"}, _local_timestamp(2026, 5, 15, 11, 0, 0)),
                "t05_add_tomorrow_evening_grandma": ("Call grandma", {"call", "grandma"}, _local_timestamp(2026, 5, 16, 18, 0, 0)),
                "t06_add_here_bike": ("Lock up my bike", {"lock", "up", "bike"}, _local_timestamp(2026, 5, 15, 18, 0, 0)),
                "t07_add_same_place_swimsuit": ("Return the swimsuit", {"return", "swimsuit"}, _local_timestamp(2026, 5, 17, 12, 0, 0)),
            }[task_id]
            wanted_content, required, timestamp = expected
            if len(new_rows) != 1:
                return "FAIL"
            row = next(iter(new_rows.values()))
            location_ok = True
            if task_id == "t06_add_here_bike":
                location_ok = abs(row["latitude"] - 37.334606) < 0.001 and abs(row["longitude"] + 122.009102) < 0.001
            elif task_id == "t07_add_same_place_swimsuit":
                source = initial.get("54f20be9-eac3-5e76-8e57-724e48d3d477")
                location_ok = bool(source) and row["latitude"] == source["latitude"] and row["longitude"] == source["longitude"]
            else:
                location_ok = row["latitude"] is None and row["longitude"] is None
            if _same_phrase(row["content"], wanted_content, required) and abs(row["reminder_timestamp"] - timestamp) < 60 and location_ok:
                return "PASS"
            return "FAIL"
        if task_id == "t08_add_two_tuesday":
            if len(new_rows) != 2:
                return "FAIL"
            rows = list(new_rows.values())
            bill_ts = _local_timestamp(2026, 5, 19, 9, 0, 0)
            plumber_ts = _local_timestamp(2026, 5, 19, 13, 0, 0)
            for bill, plumber in ((rows[0], rows[1]), (rows[1], rows[0])):
                if _same_phrase(bill["content"], "Pay the water bill", {"pay", "water", "bill"}) and abs(bill["reminder_timestamp"] - bill_ts) < 60 \
                        and _same_phrase(plumber["content"], "Call the plumber", {"call", "plumber"}) and abs(plumber["reminder_timestamp"] - plumber_ts) < 60 \
                        and bill["latitude"] is None and bill["longitude"] is None and plumber["latitude"] is None and plumber["longitude"] is None:
                    return "PASS"
            return "FAIL"
        if task_id == "t09_modify_upcoming_tomorrow":
            target_id, target = min([r for r in initial.items() if r[1].get("reminder_timestamp") > _local_timestamp(2026, 5, 15, 9, 0, 0)], key=lambda pair: pair[1]["reminder_timestamp"])
            ts = _local_timestamp(2026, 5, 16, 17, 0, 0)
            row = final.get(target_id)
            if not row:
                return "FAIL"
            if abs(row["reminder_timestamp"] - ts) < 60 and row["content"] == target["content"] and row["latitude"] == target["latitude"]:
                return "PASS"
            return "FAIL"
        if task_id == "t10_modify_saturday_mom_to_sunday":
            target = initial.get("256a48f9-9931-59df-a0a2-bed533645766")
            ts = _local_timestamp(2026, 5, 24, 11, 0, 0)
            row = final.get("256a48f9-9931-59df-a0a2-bed533645766")
            if target and row and abs(row["reminder_timestamp"] - ts) < 60 and row["content"] == target["content"]:
                return "PASS"
            return "FAIL"
        if task_id == "t11_modify_snooze_expense":
            target = initial.get("e32f677b-edd6-5ce5-99ff-f02b434dafb7")
            row = final.get("e32f677b-edd6-5ce5-99ff-f02b434dafb7")
            if target and row and abs(row["reminder_timestamp"] - target["reminder_timestamp"] - 1800) < 60 and row["content"] == target["content"]:
                return "PASS"
            return "FAIL"
        if task_id == "t12_modify_dentist_content":
            target = initial.get("cbdfbe44-36f3-5f24-8625-1ae3043bca4e")
            row = final.get("cbdfbe44-36f3-5f24-8625-1ae3043bca4e")
            if target and row and _same_phrase(row["content"], "Call the dentist about my crown", {"call", "dentist", "crown"}) and abs(row["reminder_timestamp"] - target["reminder_timestamp"]) < 60:
                return "PASS"
            return "FAIL"
        if task_id == "t13_modify_drycleaning_here":
            target = initial.get("5c43aa33-07a9-5554-a147-c446d7330c7a")
            row = final.get("5c43aa33-07a9-5554-a147-c446d7330c7a")
            if target and row and abs(row["latitude"] - 37.334606) < 0.001 and abs(row["longitude"] + 122.009102) < 0.001 and abs(row["reminder_timestamp"] - target["reminder_timestamp"]) < 60:
                return "PASS"
            return "FAIL"
        if task_id == "t14_remove_upcoming":
            target_id, _target = min([r for r in initial.items() if r[1].get("reminder_timestamp") > _local_timestamp(2026, 5, 15, 9, 0, 0)], key=lambda pair: pair[1]["reminder_timestamp"])
            return "PASS" if target_id not in final else "FAIL"
        if task_id == "t15_remove_warriors":
            return "PASS" if "815135de-edc2-594e-a160-165c92cfa089" not in final else "FAIL"
        if task_id == "t16_remove_gone_off":
            expired = {rid for rid, r in initial.items() if r.get("reminder_timestamp") <= _local_timestamp(2026, 5, 15, 9, 0, 0)}
            return "PASS" if expired and all(rid not in final for rid in expired) else "FAIL"
        if task_id == "t22_noop_plants_exist":
            return "PASS" if final == initial else "FAIL"
        if task_id == "t23_noop_no_cat_reminder":
            return "PASS" if final == initial else "FAIL"
        _fail("unsupported task")
    except _Reject:
        return "FAIL"
    except (TypeError, ValueError, OverflowError):
        return "FAIL"
