"""Deterministic verifier for the reminder tool-use tasks."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


NOW = 1778862600.0
LOCAL_TZ = timezone(timedelta(hours=-7))

LOCATION_LAT = 37.334606
LOCATION_LON = -122.009102

T01 = 1779901200.0
T02 = 1778976000.0
T03 = 1779199200.0
T04_DELTA = 7200.0
T05_LO = 1778976000.0
T05_HI = 1778997600.0
T06 = 1778893200.0
T07 = 1779044400.0
T08_A = 1779206400.0
T08_B = 1779220800.0
T09 = 1778976000.0
T10 = 1779040800.0
T11 = 1778887800.0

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


def _safe_float(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        result = float(value)
        if result != result or result in (float("inf"), float("-inf")):
            return None
        return result
    if isinstance(value, str):
        text = value.strip()
        if not text or not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", text):
            return None
        try:
            result = float(text)
        except (TypeError, ValueError, OverflowError):
            return None
        if result != result or result in (float("inf"), float("-inf")):
            return None
        return result
    return None


def _text_norm(value):
    if value is None:
        return ""
    text = str(value).lower()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _has_word(text, stem):
    return any(word.startswith(stem) for word in text.split())


def _has_any_word(text, stems):
    return any(_has_word(text, stem) for stem in stems)


def _content_eq(left, right):
    return _text_norm(left) == _text_norm(right)


def _ts_eq(left, right, tolerance=1.0):
    lval = _safe_float(left)
    rval = _safe_float(right)
    if lval is None or rval is None:
        return False
    return abs(lval - rval) <= tolerance


def _ts_between(value, low, high):
    val = _safe_float(value)
    if val is None:
        return False
    return low <= val <= high


def _loc_eq(lat1, lon1, lat2, lon2, tolerance=0.0001):
    if lat1 is None and lon1 is None and lat2 is None and lon2 is None:
        return True
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return False
    try:
        return abs(float(lat1) - float(lat2)) <= tolerance and abs(float(lon1) - float(lon2)) <= tolerance
    except (TypeError, ValueError):
        return False


def _row_from_mapping(raw, row_id=None):
    if not isinstance(raw, dict):
        return None
    for key in ("reminder_id", "id", "reminderId", "uuid", "key"):
        if key in raw and raw[key] is not None:
            row_id = raw[key]
            break
    content = raw.get("content")
    if content is None:
        content = ""
    timestamp = raw.get("reminder_timestamp")
    if timestamp is None and "timestamp" in raw:
        timestamp = raw.get("timestamp")
    return {
        "_id": None if row_id is None else str(row_id),
        "content": content,
        "creation_timestamp": _safe_float(raw.get("creation_timestamp")),
        "reminder_timestamp": _safe_float(timestamp),
        "latitude": _safe_float(raw.get("latitude")),
        "longitude": _safe_float(raw.get("longitude")),
    }


def _row_from_sequence(raw, columns):
    if not isinstance(raw, (list, tuple)):
        return None
    mapping = {}
    if isinstance(columns, list):
        for index, name in enumerate(columns):
            if index < len(raw) and isinstance(name, str):
                mapping[name] = raw[index]
    return _row_from_mapping(mapping)


def _looks_like_row_map(obj):
    if not isinstance(obj, dict) or not obj:
        return False
    structural = {"columns", "seed", "new", "rows", "data", "records", "removed",
                  "deleted", "removals", "deleted_ids", "removed_ids", "ids",
                  "removed_id", "reason", "reasons", "type", "id_anomalies",
                  "added", "modified", "updated", "upserted", "inserted", "changed"}
    if any(key in obj for key in structural):
        return False
    for value in obj.values():
        if isinstance(value, (list, tuple)):
            continue
        if not isinstance(value, dict):
            return False
        if not any(field in value for field in ("content", "reminder_timestamp", "timestamp",
                                                 "latitude", "longitude", "creation_timestamp")):
            if not _is_removed_row(value):
                return False
    return True


def _is_removed_row(raw):
    if not isinstance(raw, dict):
        return False
    for key in ("deleted", "is_deleted", "_deleted", "removed", "is_removed"):
        if raw.get(key) is True:
            return True
    operation = raw.get("op", raw.get("operation", raw.get("action")))
    if isinstance(operation, str) and operation.strip().lower() in {
        "delete", "deleted", "remove", "removed"
    }:
        return True
    return False


def _id_from_any(value):
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, dict):
        for key in ("reminder_id", "id", "message_id", "key", "uuid"):
            if key in value and value[key] is not None:
                return str(value[key])
    return None


class _Collector:
    def __init__(self, columns=None):
        self.rows = {}
        self.removed = set()
        self.columns = columns
        self.anonymous = 0

    def remove_id(self, row_id):
        if row_id is None:
            return
        row_id = str(row_id)
        self.removed.add(row_id)
        self.rows.pop(row_id, None)

    def add_removed_hint(self, value):
        if value is None:
            return
        if isinstance(value, dict):
            if value and all(isinstance(item, bool) for item in value.values()):
                for key, flag in value.items():
                    if flag:
                        self.remove_id(key)
                return
            if _looks_like_row_map(value):
                for key in value:
                    self.remove_id(key)
                return
            row_id = _id_from_any(value)
            if row_id is not None:
                self.remove_id(row_id)
            for key in ("ids", "removed_ids", "deleted_ids"):
                nested = value.get(key)
                if isinstance(nested, (list, tuple, set)):
                    for item in nested:
                        self.add_removed_hint(item)
            return
        if isinstance(value, (list, tuple, set)):
            for item in value:
                self.add_removed_hint(item)
            return
        row_id = _id_from_any(value)
        if row_id is not None:
            self.remove_id(row_id)

    def add_row(self, raw, row_id_hint=None):
        if isinstance(raw, (list, tuple)):
            raw = _row_from_sequence(raw, self.columns)
        if not isinstance(raw, dict):
            return
        if _is_removed_row(raw):
            row_id = row_id_hint if row_id_hint is not None else _id_from_any(raw)
            self.remove_id(row_id)
            return
        row_id = _id_from_any(raw)
        if row_id is None:
            row_id = row_id_hint
        if (row_id is not None and str(row_id) in self.rows
                and not (set(raw) & {"content", "reminder_timestamp", "timestamp",
                                     "latitude", "longitude", "creation_timestamp"})):
            self.remove_id(row_id)
            return
        if row_id is not None and str(row_id) in self.rows:
            merged = dict(self.rows[str(row_id)])
            if "content" in raw:
                merged["content"] = raw.get("content") if raw.get("content") is not None else ""
            if "reminder_timestamp" in raw or "timestamp" in raw:
                timestamp = raw.get("reminder_timestamp", raw.get("timestamp"))
                merged["reminder_timestamp"] = _safe_float(timestamp)
            if "latitude" in raw:
                merged["latitude"] = _safe_float(raw.get("latitude"))
            if "longitude" in raw:
                merged["longitude"] = _safe_float(raw.get("longitude"))
            if "creation_timestamp" in raw:
                merged["creation_timestamp"] = _safe_float(raw.get("creation_timestamp"))
            self.rows[str(row_id)] = merged
            return
        row = _row_from_mapping(raw, row_id)
        if row is None:
            return
        if row["_id"] is None:
            self.anonymous += 1
            row["_id"] = "__anonymous_new_%d" % self.anonymous
        self.rows[row["_id"]] = row

    def add_container(self, container):
        if container is None:
            return
        if isinstance(container, dict):
            structural = {"columns", "seed", "new", "rows", "data", "records", "removed",
                          "deleted", "removals", "deleted_ids", "removed_ids", "ids",
                          "removed_id", "reason", "reasons", "type", "id_anomalies",
                          "added", "modified", "updated", "upserted", "inserted", "changed"}
            if (not any(key in container for key in structural)
                    and any(field in container for field in ("content", "reminder_timestamp", "timestamp"))):
                self.add_row(container)
                return
            if _looks_like_row_map(container):
                for key, value in container.items():
                    self.add_row(value, key)
                return
            for key in ("rows", "data", "records", "added", "modified", "updated", "upserted"):
                if key in container:
                    self.add_container(container[key])
            for key in ("removed", "deleted", "removals", "deleted_ids", "removed_ids"):
                if key in container:
                    self.add_removed_hint(container[key])
            for key, value in container.items():
                if key in ("rows", "data", "records", "added", "modified", "updated", "upserted",
                           "removed", "deleted", "removals", "deleted_ids", "removed_ids",
                           "columns", "id_anomalies"):
                    continue
                if isinstance(value, dict) and (any(
                    field in value for field in ("content", "reminder_timestamp", "timestamp",
                                                 "latitude", "longitude", "creation_timestamp",
                                                 "op", "operation")
                ) or _is_removed_row(value)):
                    self.add_row(value, key)
            return
        if isinstance(container, (list, tuple)):
            for item in container:
                self.add_row(item)


def _extract_reminders(state):
    if not isinstance(state, dict):
        return None
    table = state.get("REMINDER")
    if table is None:
        return None

    if isinstance(table, list):
        collector = _Collector()
        collector.add_container(table)
        return collector.rows

    if not isinstance(table, dict):
        return None

    if _looks_like_row_map(table):
        collector = _Collector()
        collector.add_container(table)
        return collector.rows

    columns = table.get("columns")
    collector = _Collector(columns if isinstance(columns, list) else None)

    seed = table.get("seed")
    if isinstance(seed, dict):
        for key, value in seed.items():
            collector.add_row(value, key)
    elif isinstance(seed, (list, tuple)):
        collector.add_container(seed)

    new = table.get("new")
    if new is not None:
        collector.add_container(new)

    for key in ("rows", "data", "records", "added", "modified", "updated",
                "upserted", "inserted", "changed"):
        if key in table:
            collector.add_container(table[key])

    for key in ("removed", "deleted", "removals", "deleted_ids", "removed_ids"):
        if key in table:
            collector.add_removed_hint(table[key])

    return collector.rows


def _trace_ok(entry):
    if not isinstance(entry, dict):
        return False
    ok = entry.get("ok")
    if isinstance(ok, bool):
        if not ok:
            return False
    elif isinstance(ok, str):
        if ok.strip().lower() in {"false", "0", "no"}:
            return False
    error = entry.get("error")
    if error not in (None, "", False):
        return False
    return True


def _final_rows(pre_rows, post, trace):
    if not isinstance(post, dict):
        return None
    return _extract_reminders(post)


def _field_same(field, left, right):
    if field == "content":
        return _content_eq(left.get("content"), right.get("content"))
    if field == "reminder_timestamp":
        return _ts_eq(left.get("reminder_timestamp"), right.get("reminder_timestamp"))
    if field in ("latitude", "longitude"):
        return _loc_eq(left.get("latitude"), left.get("longitude"),
                       right.get("latitude"), right.get("longitude"))
    if field == "creation_timestamp":
        return _ts_eq(left.get("creation_timestamp"), right.get("creation_timestamp"))
    return left.get(field) == right.get(field)


def _unchanged_except(pre_rows, final_rows, skip):
    for row_id, pre_row in pre_rows.items():
        if row_id in skip:
            continue
        if row_id not in final_rows:
            return False
        final_row = final_rows[row_id]
        for field in ("content", "reminder_timestamp", "latitude", "longitude"):
            if not _field_same(field, pre_row, final_row):
                return False
    return True


def _extras(pre_rows, final_rows):
    return {key: value for key, value in final_rows.items() if key not in pre_rows}


def _absent_or_negated(text, stem):
    if stem not in text:
        return True
    for match in re.finditer(re.escape(stem), text):
        window = text[max(0, match.start() - 40):min(len(text), match.end() + 40)]
        if re.search(r"\b(not|no|instead|rather|don t|do not|never)\b", window):
            continue
        return False
    return True


def _content_ok(task_id, content):
    text = _text_norm(content)
    if task_id == "t01_add_passport_date":
        return _has_word(text, "passport") and _has_word(text, "renew")
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _has_word(text, "chocolate") and _has_word(text, "milk")
    if task_id == "t03_add_weekday_recycling":
        return _has_any_word(text, ("recycl", "bin"))
    if task_id == "t04_add_in_two_hours_laundry":
        return (_has_any_word(text, ("laundry", "clothes", "washing"))
                and _has_word(text, "dry"))
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _has_word(text, "grand") and _has_any_word(text, ("call", "phone", "ring", "contact", "talk", "reach"))
    if task_id == "t06_add_here_bike":
        return _has_any_word(text, ("bike", "bicycle")) and _has_any_word(text, ("lock", "secure", "chain", "tie"))
    if task_id == "t07_add_same_place_swimsuit":
        swimsuit = _has_word(text, "swimsuit") or (_has_word(text, "swim") and _has_word(text, "suit"))
        returned = (_has_word(text, "return")
                    or (_has_word(text, "bring") and _has_word(text, "back"))
                    or (_has_word(text, "take") and _has_word(text, "back")))
        return swimsuit and returned
    if task_id == "t08_water":
        return _has_word(text, "water") and _has_word(text, "bill")
    if task_id == "t08_plumber":
        return _has_word(text, "plumber")
    if task_id == "t12_modify_dentist_content":
        if not _has_word(text, "crown"):
            return False
        if not _has_any_word(text, ("call", "phone", "contact", "talk", "reach")):
            return False
        return _absent_or_negated(text, "reschedul") and _absent_or_negated(text, "clean")
    return True


def _rows_with_content(rows, predicates):
    result = []
    for row_id, row in rows.items():
        text = _text_norm(row.get("content"))
        if all(predicate(text) for predicate in predicates):
            result.append((row_id, row))
    return result


def _nearest_upcoming(rows, now):
    candidates = []
    for row_id, row in rows.items():
        timestamp = row.get("reminder_timestamp")
        if timestamp is not None and timestamp >= now:
            candidates.append((row_id, row))
    if not candidates:
        return None
    return min(candidates, key=lambda item: (item[1]["reminder_timestamp"], item[0]))


def _target_bathing_dress(rows):
    found = _rows_with_content(rows, (lambda text: _has_word(text, "bathing"),
                                      lambda text: _has_word(text, "dress")))
    if not found:
        return None
    found.sort(key=lambda item: (item[1].get("reminder_timestamp") is None,
                                 item[1].get("reminder_timestamp") or 0.0))
    return found[0]


def _target_call_mom_saturday(rows):
    found = _rows_with_content(rows, (lambda text: _has_word(text, "call"),
                                      lambda text: _has_word(text, "mom")))
    if not found:
        return None
    found.sort(key=lambda item: (item[1].get("reminder_timestamp") is None,
                                 item[1].get("reminder_timestamp") or 0.0))
    return found[0]


def _target_expense(rows):
    found = _rows_with_content(rows, (lambda text: _has_word(text, "expense"),
                                      lambda text: _has_word(text, "report")))
    return found[0] if found else None


def _target_dentist(rows):
    found = _rows_with_content(rows, (lambda text: _has_word(text, "dentist"),))
    return found[0] if found else None


def _target_dry_cleaning(rows):
    found = _rows_with_content(rows, (lambda text: _has_word(text, "clean"),
                                      lambda text: _has_word(text, "dry")))
    return found[0] if found else None


def _target_warriors(rows):
    found = _rows_with_content(rows, (lambda text: _has_word(text, "warrior"),))
    return found[0] if found else None


def _location_from_pre(pre):
    settings = pre.get("SETTING") if isinstance(pre, dict) else None
    if isinstance(settings, list) and settings and isinstance(settings[0], dict):
        lat = _safe_float(settings[0].get("latitude"))
        lon = _safe_float(settings[0].get("longitude"))
        if lat is not None and lon is not None:
            return lat, lon
    return LOCATION_LAT, LOCATION_LON


def _now_from_trace(trace):
    if not isinstance(trace, list):
        return NOW
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("tool") != "get_current_timestamp":
            continue
        if not _trace_ok(entry):
            continue
        value = _safe_float(entry.get("result"))
        if value is not None and NOW - 5.0 <= value <= NOW + 3600.0:
            return value
    return NOW


def _check_add(task_id, pre_rows, final_rows, now, pre):
    extras = _extras(pre_rows, final_rows)
    if not _unchanged_except(pre_rows, final_rows, set()):
        return False

    if task_id == "t08_add_two_tuesday":
        if len(extras) != 2:
            return False
        rows = list(extras.values())
        water = [row for row in rows if _content_ok("t08_water", row.get("content"))]
        plumber = [row for row in rows if _content_ok("t08_plumber", row.get("content"))]
        if len(water) != 1 or len(plumber) != 1:
            return False
        water_row = water[0]
        plumber_row = plumber[0]
        if water_row is plumber_row:
            return False
        no_location = _loc_eq(water_row.get("latitude"), water_row.get("longitude"), None, None)
        if not no_location:
            return False
        if not _loc_eq(plumber_row.get("latitude"), plumber_row.get("longitude"), None, None):
            return False
        return (_ts_eq(water_row.get("reminder_timestamp"), T08_A)
                and _ts_eq(plumber_row.get("reminder_timestamp"), T08_B))

    if len(extras) != 1:
        return False
    row = next(iter(extras.values()))

    if not _content_ok(task_id, row.get("content")):
        return False

    if task_id == "t01_add_passport_date":
        return _ts_eq(row.get("reminder_timestamp"), T01) and _loc_eq(
            row.get("latitude"), row.get("longitude"), None, None)
    if task_id == "t02_add_tomorrow_5pm_milk":
        return _ts_eq(row.get("reminder_timestamp"), T02) and _loc_eq(
            row.get("latitude"), row.get("longitude"), None, None)
    if task_id == "t03_add_weekday_recycling":
        return _ts_eq(row.get("reminder_timestamp"), T03) and _loc_eq(
            row.get("latitude"), row.get("longitude"), None, None)
    if task_id == "t04_add_in_two_hours_laundry":
        return _ts_eq(row.get("reminder_timestamp"), now + T04_DELTA, tolerance=300.0) and _loc_eq(
            row.get("latitude"), row.get("longitude"), None, None)
    if task_id == "t05_add_tomorrow_evening_grandma":
        return _ts_between(row.get("reminder_timestamp"), T05_LO, T05_HI) and _loc_eq(
            row.get("latitude"), row.get("longitude"), None, None)
    if task_id == "t06_add_here_bike":
        lat, lon = _location_from_pre(pre)
        return (_ts_eq(row.get("reminder_timestamp"), T06)
                and _loc_eq(row.get("latitude"), row.get("longitude"), lat, lon))
    if task_id == "t07_add_same_place_swimsuit":
        source = _target_bathing_dress(pre_rows)
        if source is None:
            return False
        source_row = source[1]
        return (_ts_eq(row.get("reminder_timestamp"), T07)
                and _loc_eq(row.get("latitude"), row.get("longitude"),
                            source_row.get("latitude"), source_row.get("longitude")))
    return False


def _rows_semantically_equal(left_rows, right_rows):
    left = list(left_rows)
    right = list(right_rows)
    if len(left) != len(right):
        return False
    used = [False] * len(right)
    for left_row in left:
        for index, right_row in enumerate(right):
            if used[index]:
                continue
            if (_content_eq(left_row.get("content"), right_row.get("content"))
                    and _ts_eq(left_row.get("reminder_timestamp"), right_row.get("reminder_timestamp"))
                    and _loc_eq(left_row.get("latitude"), left_row.get("longitude"),
                                right_row.get("latitude"), right_row.get("longitude"))):
                used[index] = True
                break
        else:
            return False
    return True


def _pre_with_change(pre_rows, target_id, **changes):
    result = []
    for row_id, row in pre_rows.items():
        copy = dict(row)
        if row_id == target_id:
            copy.update(changes)
        result.append(copy)
    return result


def _check_modify(task_id, pre_rows, final_rows, now, pre):
    if task_id == "t09_modify_upcoming_tomorrow":
        target = _nearest_upcoming(pre_rows, now)
        if target is None:
            return False
        row_id, original = target
        expected = _pre_with_change(pre_rows, row_id, reminder_timestamp=T09)
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        target = _target_call_mom_saturday(pre_rows)
        if target is None:
            return False
        row_id, original = target
        expected = _pre_with_change(pre_rows, row_id, reminder_timestamp=T10)
    elif task_id == "t11_modify_snooze_expense":
        target = _target_expense(pre_rows)
        if target is None:
            return False
        row_id, original = target
        expected = _pre_with_change(pre_rows, row_id, reminder_timestamp=T11)
    elif task_id == "t12_modify_dentist_content":
        target = _target_dentist(pre_rows)
        if target is None:
            return False
        row_id, original = target
        expected = None
    elif task_id == "t13_modify_drycleaning_here":
        target = _target_dry_cleaning(pre_rows)
        if target is None:
            return False
        row_id, original = target
        lat, lon = _location_from_pre(pre)
        expected = _pre_with_change(pre_rows, row_id, latitude=lat, longitude=lon)
    else:
        return False

    if task_id != "t12_modify_dentist_content":
        if not set(final_rows) - set(pre_rows) and len(final_rows) == len(pre_rows):
            row = final_rows.get(row_id)
            if row is not None:
                fields_ok = True
                for field in ("content", "reminder_timestamp", "latitude", "longitude"):
                    expected_row = next(item for item in expected if item.get("_id") == row_id)
                    if not _field_same(field, expected_row, row):
                        fields_ok = False
                        break
                if fields_ok and _unchanged_except(pre_rows, final_rows, {row_id}):
                    return True
        return _rows_semantically_equal(final_rows.values(), expected)

    if not set(final_rows) - set(pre_rows) and len(final_rows) == len(pre_rows):
        row = final_rows.get(row_id)
        if row is not None:
            id_ok = (_content_ok(task_id, row.get("content"))
                     and _ts_eq(row.get("reminder_timestamp"), original.get("reminder_timestamp"))
                     and _loc_eq(row.get("latitude"), row.get("longitude"),
                                 original.get("latitude"), original.get("longitude"))
                     and _unchanged_except(pre_rows, final_rows, {row_id}))
            if id_ok:
                return True

    base = [dict(row) for row_key, row in pre_rows.items() if row_key != row_id]
    for candidate in final_rows.values():
        if not _content_ok(task_id, candidate.get("content")):
            continue
        if not _ts_eq(candidate.get("reminder_timestamp"), original.get("reminder_timestamp")):
            continue
        if not _loc_eq(candidate.get("latitude"), candidate.get("longitude"),
                       original.get("latitude"), original.get("longitude")):
            continue
        remaining = list(final_rows.values())
        remaining.remove(candidate)
        if _rows_semantically_equal(remaining, base):
            return True
    return False


def _check_remove(task_id, pre_rows, final_rows, now):
    if set(final_rows) - set(pre_rows):
        return False

    if task_id == "t14_remove_upcoming":
        target = _nearest_upcoming(pre_rows, now)
        if target is None:
            return False
        target_id = target[0]
    elif task_id == "t15_remove_warriors":
        target = _target_warriors(pre_rows)
        if target is None:
            return False
        target_id = target[0]
    elif task_id == "t16_remove_gone_off":
        target_ids = {
            row_id for row_id, row in pre_rows.items()
            if row.get("reminder_timestamp") is not None
            and row.get("reminder_timestamp") < now
        }
        if not target_ids:
            return False
        expected = set(pre_rows) - target_ids
        if set(final_rows) != expected:
            return False
        return _unchanged_except(pre_rows, final_rows, target_ids)
    else:
        return False

    if target_id in final_rows:
        return False
    expected = set(pre_rows) - {target_id}
    if set(final_rows) != expected:
        return False
    return _unchanged_except(pre_rows, final_rows, {target_id})


def _check_noop(pre_rows, final_rows):
    if set(final_rows) != set(pre_rows):
        return False
    return _unchanged_except(pre_rows, final_rows, set())


def _answer_norm(answer):
    if not isinstance(answer, str):
        return ""
    text = answer.lower()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"[^a-z0-9:/.'-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _local_parts(timestamp):
    if timestamp is None:
        return None
    try:
        return datetime.fromtimestamp(float(timestamp), LOCAL_TZ)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _local_date(timestamp):
    moment = _local_parts(timestamp)
    if moment is None:
        return None
    return moment.date()


def _number_word(value):
    words = {
        0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
        6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
        11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen",
        15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen",
        19: "nineteen", 20: "twenty", 30: "thirty", 40: "forty",
        50: "fifty",
    }
    return words.get(value)


def _minute_follows(text, index):
    tail = text[index:].lstrip(" :.-")
    match = re.match(r"([a-z]+|\d{1,2})\b", tail)
    if not match:
        return False
    token = match.group(1)
    if token.isdigit():
        return int(token) <= 59
    return token in {
        "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
        "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
        "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty",
    }


def _time_present(answer, hour, minute):
    text = _answer_norm(answer)
    if not text:
        return False
    hour_forms = {"%d" % hour, "%02d" % hour}
    for hour_form in hour_forms:
        for separator in (":", " ", "."):
            form = hour_form + separator + ("%02d" % minute)
            if re.search(r"(?<!\d)" + re.escape(form) + r"(?!\d)", text):
                return True
    military = "%02d%02d" % (hour, minute)
    if re.search(r"(?<!\d)" + re.escape(military) + r"(?!\d)", text):
        return True
    hour_word = _number_word(hour)
    minute_word = _number_word(minute)
    if minute == 0 and hour_word and re.search(r"\b%s\b" % re.escape(hour_word), text):
        if re.search(r"\b(?:am|a m|o clock|in the morning)\b|a\.m\.", text):
            return True
        match = re.search(r"\b(?:at|by|around)\s+%s\b" % re.escape(hour_word), text)
        if match and not _minute_follows(text, match.end()):
            return True
    if hour < 12 and re.search(
        r"(?<!\d)0?%d\s*(?:am|a\.m\.|o clock|in the morning)" % hour, text
    ):
        return True
    if minute == 0:
        match = re.search(r"\b(?:at|by|around)\s+0?%d(?!\d)" % hour, text)
        if match and not _minute_follows(text, match.end()):
            return True
    if hour_word and minute_word and hour_word in text and minute_word in text:
        return True
    if minute == 30 and hour_word and any(
        phrase in text for phrase in ("half past " + hour_word, hour_word + " thirty")
    ):
        return True
    return False


def _hours_from_now_phrase(answer, seconds):
    text = _answer_norm(answer)
    if seconds is None or abs(seconds - 3600.0) > 900.0:
        return False
    patterns = (
        r"\bin\s+(?:about\s+)?(?:an|one|1)\s+hours?\b(?!\s+and\b)",
        r"\b(?:about\s+)?(?:an|one|1)\s+hour\s+from\s+now\b(?!\s+and\b)",
        r"\babout\s+(?:an|one|1)\s+hour\b(?!\s+and\b)",
        r"\bin\s+(?:about\s+)?60\s+minutes\b(?!\s+(?:and|\d))",
        r"\b60\s+minutes\s+from\s+now\b(?!\s+(?:and|\d))",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _count_present(answer, number):
    text = _answer_norm(answer)
    if not text:
        return False
    word = _number_word(number)
    num = str(number)
    patterns = [
        r"\b(?:there (?:are|is)|you have|you ve got|total of|a total of|total is|count is|count(?:ed)?|number is|answer is|exactly|found)\s+(?:%s|%s)\b" % (num, word),
        r"\b(?:%s|%s)\s+(?:reminders?|tickets?|of (?:your )?reminders?|matching reminders?|such reminders?)\b" % (num, word),
    ]
    if text.strip() in {num, word}:
        return True
    if re.match(r"^(?:%s|%s)\b" % (num, word), text):
        return True
    return any(re.search(pattern, text) for pattern in patterns)


def _date_present(answer, moment):
    text = _answer_norm(answer)
    if not text or moment is None:
        return False
    month = moment.month
    day = moment.day
    month_names = {
        1: "january", 2: "february", 3: "march", 4: "april", 5: "may",
        6: "june", 7: "july", 8: "august", 9: "september", 10: "october",
        11: "november", 12: "december",
    }
    month_name = month_names[month]
    explicit = []
    for match in re.finditer(r"\b" + month_name + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", text):
        explicit.append((month, int(match.group(1))))
    for match in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + month_name + r"\b", text):
        explicit.append((month, int(match.group(1))))
    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b", text):
        first = int(match.group(1))
        second = int(match.group(2))
        explicit.append((first, second))
        explicit.append((second, first))
    for match in re.finditer(r"\b\d{4}-(\d{1,2})-(\d{1,2})\b", text):
        explicit.append((int(match.group(1)), int(match.group(2))))
    if explicit:
        return (month, day) in explicit
    ordinals = [int(match.group(1)) for match in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)\b", text)]
    if ordinals:
        return day in ordinals
    weekday = moment.strftime("%A").lower()
    if re.search(r"\b%s\b" % re.escape(weekday), text):
        return True
    short = moment.strftime("%a").lower()
    if re.search(r"\b%s\b" % re.escape(short), text):
        return True
    return bool(re.search(r"\b%d(?:st|nd|rd|th)?\b" % day, text))


def _wrong_part_of_day(answer, moment):
    text = _answer_norm(answer)
    if moment is None or not text:
        return False
    if moment.hour < 12:
        return bool(re.search(r"\b(?:evening|afternoon|night|tonight)\b", text))
    return bool(re.search(r"\bmorning\b", text))


def _wrong_meridiem(answer, hour, minute):
    text = _answer_norm(answer)
    if not text:
        return False
    hour_word = _number_word(hour)
    if hour_word and (re.search(
        r"\b%s\s*(?:pm|in the evening|at night)\b" % re.escape(hour_word), text
    ) or re.search(r"\b%s\s*p\.m\." % re.escape(hour_word), text)):
        return True
    hour_forms = {"%d" % hour, "%02d" % hour}
    for hour_form in hour_forms:
        for time_form in (hour_form + ":" + ("%02d" % minute), hour_form + " " + ("%02d" % minute)):
            if re.search(r"(?<!\d)" + re.escape(time_form) + r"\s*(pm|p\.m\.|in the evening|at night)", text):
                return True
    if hour < 12 and re.search(
        r"(?<!\d)0?%d\s*(?:pm|p\.m\.|in the evening|at night)" % hour, text
    ):
        return True
    if minute == 0 and hour < 12 and re.search(
        r"\b(?:at|by|around)\s+0?%d\s*(?:pm|p\.m\.|in the evening|at night)" % hour, text
    ):
        return True
    if hour < 12:
        alt_hour = hour + 12
        for alt_form in ("%d" % alt_hour, "%02d" % alt_hour):
            alt = alt_form + ":" + ("%02d" % minute)
            if re.search(r"(?<!\d)" + re.escape(alt) + r"(?!\d)", text):
                return True
    return False


def _relative_days_present(answer, days):
    text = _answer_norm(answer)
    if days == 0:
        return "today" in text
    if days == 1:
        return "tomorrow" in text
    if days == 2 and "day after tomorrow" in text:
        return True
    word = _number_word(days)
    num = str(days)
    if word is None:
        return False
    patterns = (
        r"\b(?:in|after)\s+(?:%s|%s)\s+days?\b" % (num, word),
        r"\b(?:%s|%s)\s+days?\s+from\s+now\b" % (num, word),
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _content_signature_ok(answer, content):
    text = _answer_norm(answer)
    normalized = _text_norm(content)
    if not text or not normalized:
        return False
    if _has_word(normalized, "merrily"):
        return _has_word(text, "merrily")
    if _has_word(normalized, "company") and _has_word(normalized, "ticket"):
        matched = sum((_has_word(text, "company"), _has_word(text, "sf"), _has_word(text, "ticket")))
        return matched >= 2
    if _has_word(normalized, "warrior"):
        return _has_word(text, "warrior")
    words = [word for word in normalized.split() if len(word) >= 4]
    return bool(words) and all(word in text for word in words)


def _answer_ok(task_id, answer, pre_rows, now):
    text = _answer_norm(answer)
    if not text:
        return False

    if task_id == "t17_answer_upcoming":
        target = _nearest_upcoming(pre_rows, now)
        if target is None:
            return False
        row = target[1]
        content = _text_norm(row.get("content"))
        content_ok = ((_has_word(content, "bathing") and _has_word(content, "dress"))
                      or (_has_word(content, "navy") and _has_word(content, "dress")))
        if not content_ok:
            return False
        if not ((_has_word(text, "bathing") and _has_word(text, "dress"))
                or (_has_word(text, "navy") and _has_word(text, "dress"))):
            return False
        moment = _local_parts(row.get("reminder_timestamp"))
        if moment is None:
            return False
        seconds_away = row.get("reminder_timestamp") - now
        time_ok = _time_present(answer, moment.hour, moment.minute)
        if not time_ok:
            time_ok = _hours_from_now_phrase(answer, seconds_away)
        has_clock_info = bool(re.search(
            r"\d{1,2}:\d{2}|\d{1,2}\s*(?:am|pm|a\.m\.|p\.m\.)|\b(?:at|by|around)\s+(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b|\b(?:hours?|minutes?|half past|o clock|noon|midnight)\b",
            text,
        ))
        if has_clock_info and not time_ok:
            return False
        if _wrong_part_of_day(answer, moment):
            return False
        if time_ok and _wrong_meridiem(answer, moment.hour, moment.minute):
            return False
        if "tomorrow" in text and "today" not in text:
            return False
        if "tonight" in text:
            return False
        if re.search(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|\b\d{1,2}(?:st|nd|rd|th)\b", text):
            if not _date_present(answer, moment):
                return False
        return True

    if task_id == "t18_answer_created_yesterday":
        yesterday = _local_date(now - 86400.0)
        expected = [row for row in pre_rows.values()
                    if _local_date(row.get("creation_timestamp")) == yesterday]
        if not expected:
            return False
        return all(_content_signature_ok(answer, row.get("content")) for row in expected)

    if task_id == "t19_answer_due_yesterday":
        yesterday = _local_date(now - 86400.0)
        expected = [row for row in pre_rows.values()
                    if _local_date(row.get("reminder_timestamp")) == yesterday]
        if not expected:
            return False
        return all(_content_signature_ok(answer, row.get("content")) for row in expected)

    if task_id == "t20_answer_dentist_when":
        target = _target_dentist(pre_rows)
        if target is None:
            return False
        moment = _local_parts(target[1].get("reminder_timestamp"))
        if moment is None:
            return False
        if not _date_present(answer, moment):
            days_ahead = (moment.date() - _local_date(now)).days
            if not _relative_days_present(answer, days_ahead):
                return False
        if not _time_present(answer, moment.hour, moment.minute):
            return False
        if _wrong_part_of_day(answer, moment):
            return False
        if _wrong_meridiem(answer, moment.hour, moment.minute):
            return False
        return True

    if task_id == "t21_answer_count_tickets":
        count = sum(1 for row in pre_rows.values()
                    if _has_word(_text_norm(row.get("content")), "ticket"))
        return _count_present(answer, count)

    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one completed reminder episode."""
    try:
        if task_id not in TASK_IDS:
            return "FAIL"
        if not isinstance(pre, dict):
            return "FAIL"

        pre_rows = _extract_reminders(pre)
        if pre_rows is None or not pre_rows:
            return "FAIL"

        trace_list = trace if isinstance(trace, list) else []
        now = _now_from_trace(trace_list)
        final_rows = _final_rows(pre_rows, post, trace_list)
        if final_rows is None:
            return "FAIL"

        if task_id in {
            "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
            "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
            "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
            "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
        }:
            return "PASS" if _check_add(task_id, pre_rows, final_rows, now, pre) else "FAIL"

        if task_id in {
            "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
            "t11_modify_snooze_expense", "t12_modify_dentist_content",
            "t13_modify_drycleaning_here",
        }:
            return "PASS" if _check_modify(task_id, pre_rows, final_rows, now, pre) else "FAIL"

        if task_id in {
            "t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off",
        }:
            return "PASS" if _check_remove(task_id, pre_rows, final_rows, now) else "FAIL"

        if task_id in {
            "t17_answer_upcoming", "t18_answer_created_yesterday",
            "t19_answer_due_yesterday", "t20_answer_dentist_when",
            "t21_answer_count_tickets", "t22_noop_plants_exist",
            "t23_noop_no_cat_reminder",
        }:
            if not _check_noop(pre_rows, final_rows):
                return "FAIL"
            if task_id in {
                "t17_answer_upcoming", "t18_answer_created_yesterday",
                "t19_answer_due_yesterday", "t20_answer_dentist_when",
                "t21_answer_count_tickets",
            }:
                return "PASS" if _answer_ok(task_id, answer, pre_rows, now) else "FAIL"
            return "PASS"

        return "FAIL"
    except Exception:
        return "FAIL"
