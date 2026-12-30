"""Verifier for the reminder-app tool-use tasks.

The verifier is pure, deterministic and standard-library only.  It judges the
final REMINDER table (and, for question / conditional tasks, the final answer)
against the user request.  See DECISIONS.md for the interpretation choices.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

# The device clock for this task set: Friday 2026-05-15 09:30:00
# America/Los_Angeles (PDT, UTC-7).  A successful get_current_timestamp call
# in the trace overrides this.
DEFAULT_NOW = 1778862600.0
TZ = timezone(timedelta(hours=-7))

DEFAULT_LAT = 37.334606
DEFAULT_LON = -122.009102

_FIELDS = (
    "content",
    "creation_timestamp",
    "reminder_timestamp",
    "latitude",
    "longitude",
)
_ID_KEYS = ("reminder_id", "id", "uuid")
_WRAPPER_KEYS = ("record", "row", "values", "value", "data")
_ADD_OPS = ("add", "adds", "create", "created", "insert", "inserts")
_UPDATE_OPS = ("update", "updates", "updated", "modify", "modifies", "modified", "change", "changes")
_DELETE_OPS = ("delete", "deletes", "deleted", "remove", "removes", "removed")
_MARKER_KEYS = (
    "deleted",
    "is_deleted",
    "_deleted",
    "__deleted",
    "removed",
    "is_removed",
    "_removed",
    "__removed",
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _num(value):
    """Best-effort numeric conversion; None when not numeric."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        if isinstance(value, (int, float)):
            number = float(value)
        elif isinstance(value, str):
            number = float(value.strip())
        else:
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _canon(text):
    if not isinstance(text, str):
        return ""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _tokens(text):
    c = _canon(text)
    return set(c.split()) if c else set()


def _has_prefix(tokens, prefixes):
    return any(tok.startswith(p) for tok in tokens for p in prefixes)


def _content_groups_ok(record, groups):
    toks = _tokens(record.get("content"))
    for choices in groups:
        if not _has_prefix(toks, choices):
            return False
    return True


def _answer_text(answer):
    if not isinstance(answer, str):
        return ""
    return (
        answer.lower()
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u00b4", "'")
    )


def _has_word(text, word):
    return re.search(r"\b" + re.escape(word) + r"\b", text) is not None


def _ts(record):
    return _num(record.get("reminder_timestamp"))


def _close_ts(actual, expected, tol=120.0):
    return actual is not None and abs(actual - expected) <= tol


def _loc_parts(record):
    return _num(record.get("latitude")), _num(record.get("longitude"))


def _loc_ok(record, lat, lon, tol=1e-4):
    alat, alon = _loc_parts(record)
    if lat is None or lon is None:
        return alat is None and alon is None
    if alat is None or alon is None:
        return False
    return abs(alat - lat) <= tol and abs(alon - lon) <= tol


def _sig(record):
    lat, lon = _loc_parts(record)
    ts = _ts(record)
    return (
        _canon(record.get("content")),
        None if ts is None else int(round(ts)),
        None if lat is None else round(lat, 4),
        None if lon is None else round(lon, 4),
    )


def _counter(records):
    return Counter(_sig(r) for r in records.values())


def _subset(small, big):
    return all(big.get(key, 0) >= count for key, count in small.items())


def _minus(base, items):
    result = Counter(base)
    for item in items:
        result[item] -= 1
        if result[item] < 0:
            return None
    return +result


def _records_for_sigs(records, keys):
    """Return a representative record for every requested signature."""
    found = {}
    for rec in records.values():
        s = _sig(rec)
        found.setdefault(s, rec)
    return [found[k] for k in keys]


# ---------------------------------------------------------------------------
# Environment time
# ---------------------------------------------------------------------------

def _detect_now(trace):
    for entry in trace if isinstance(trace, list) else []:
        if not isinstance(entry, dict) or entry.get("tool") != "get_current_timestamp":
            continue
        if entry.get("ok") is False:
            continue
        value = _num(entry.get("result"))
        if value is not None and value > 1_000_000_000:
            return value
    return DEFAULT_NOW


def _local_dt(timestamp):
    return datetime.fromtimestamp(timestamp, TZ)


def _local_ts(year, month, day, hour, minute, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=TZ).timestamp()


def _tomorrow(now, hour, minute=0):
    day = _local_dt(now).date() + timedelta(days=1)
    return _local_ts(day.year, day.month, day.day, hour, minute)


def _next_weekday(now, iso_weekday, hour, minute=0):
    base = _local_dt(now)
    for offset in range(0, 8):
        day = base.date() + timedelta(days=offset)
        if day.isoweekday() != iso_weekday:
            continue
        candidate = _local_ts(day.year, day.month, day.day, hour, minute)
        if candidate > now:
            return candidate
    return None


# ---------------------------------------------------------------------------
# State extraction
# ---------------------------------------------------------------------------

def _unwrap_entry(entry):
    if not isinstance(entry, dict):
        return entry
    for key in _WRAPPER_KEYS:
        nested = entry.get(key)
        if isinstance(nested, dict) and _single_record(nested):
            merged = dict(nested)
            for id_key in _ID_KEYS:
                if id_key in entry and id_key not in merged:
                    merged[id_key] = entry[id_key]
            return merged
    return entry


def _entry_id(entry):
    if not isinstance(entry, dict):
        return None
    for key in _ID_KEYS:
        if key in entry and entry[key] is not None:
            return str(entry[key])
    for wrapper in _WRAPPER_KEYS:
        nested = entry.get(wrapper)
        if isinstance(nested, dict):
            for key in _ID_KEYS:
                if key in nested and nested[key] is not None:
                    return str(nested[key])
    return None


def _single_record(entry):
    return isinstance(entry, dict) and any(
        key in entry
        for key in (
            "content",
            "reminder_timestamp",
            "creation_timestamp",
            "latitude",
            "longitude",
        )
    )


def _is_tombstone(entry, record_id):
    if not isinstance(entry, dict):
        return False
    if any(bool(entry.get(key)) for key in _MARKER_KEYS):
        return True
    for op_key in ("op", "operation", "action", "__op__"):
        op = entry.get(op_key)
        if isinstance(op, str) and op.strip().lower() in ("delete", "remove", "del"):
            return True
    content = entry.get("content")
    if isinstance(content, str) and content.strip().lower() in (
        "__deleted__",
        "<deleted>",
        "__removed__",
    ):
        return True
    data_keys = [k for k in entry if k not in _ID_KEYS]
    core_keys = [
        k for k in data_keys
        if k in ("content", "creation_timestamp", "reminder_timestamp")
    ]
    # A full row whose core fields are all empty is a deletion marker.  A
    # sparse update that only clears latitude/longitude is not.
    if core_keys and all(entry.get(k) is None for k in data_keys):
        return True
    if record_id is not None and not data_keys:
        return True
    return False


def _merge_record(records, record_id, entry, columns=None):
    if not isinstance(entry, dict):
        if isinstance(entry, (list, tuple)) and columns:
            entry = dict(zip(columns, entry))
        else:
            return
    entry = _unwrap_entry(entry)
    if record_id is None:
        record_id = _entry_id(entry)
    if record_id is None:
        # A row without any id: keep it under a synthetic key.  Conservation
        # checks use value signatures, not ids, so this is harmless.
        n = 0
        while f"__row_{n}" in records:
            n += 1
        record_id = f"__row_{n}"
    if _is_tombstone(entry, record_id if record_id in records else None):
        records.pop(record_id, None)
        return
    target = dict(records.get(record_id, {}))
    target["reminder_id"] = record_id
    for key, value in entry.items():
        if key in _ID_KEYS:
            continue
        if key == "id" and isinstance(value, str):
            continue
        if isinstance(value, str) and value.strip().upper() == "NOT_GIVEN":
            continue
        target[key] = value
    records[record_id] = target


def _apply_new(records, new, columns=None):
    if new is None:
        return
    if isinstance(new, dict):
        op_keys = set(new)
        if op_keys & set(_ADD_OPS + _UPDATE_OPS + _DELETE_OPS):
            for key, value in new.items():
                if key in _ADD_OPS or key in _UPDATE_OPS:
                    _apply_new(records, value, columns)
                elif key in _DELETE_OPS:
                    _remove_ids(records, value)
            return
        if _single_record(new):
            rid = _entry_id(new)
            if rid is not None and _is_tombstone(new, rid if rid in records else None):
                records.pop(rid, None)
            else:
                _merge_record(records, rid, new, columns)
            return
        # Mapping from id to a row (or to None for a deletion).
        for rid, value in new.items():
            rid = str(rid)
            if value is None:
                records.pop(rid, None)
            elif isinstance(value, dict):
                _merge_record(records, rid, value, columns)
            elif isinstance(value, (list, tuple)) and columns:
                _merge_record(records, rid, dict(zip(columns, value)), columns)
        return
    if isinstance(new, (list, tuple)):
        for entry in new:
            if isinstance(entry, (list, tuple)):
                if len(entry) == 2 and isinstance(entry[1], dict):
                    _merge_record(records, str(entry[0]), entry[1], columns)
                elif columns:
                    _merge_record(records, None, dict(zip(columns, entry)), columns)
                continue
            if isinstance(entry, dict):
                _merge_record(records, _entry_id(entry), entry, columns)
            elif entry is None:
                continue
        return


def _apply_seed(records, seed, columns=None):
    if seed is None:
        return
    if isinstance(seed, dict):
        if _single_record(seed):
            _merge_record(records, _entry_id(seed), seed, columns)
            return
        for rid, value in seed.items():
            if isinstance(value, dict):
                _merge_record(records, str(rid), value, columns)
            elif isinstance(value, (list, tuple)) and columns:
                _merge_record(records, str(rid), dict(zip(columns, value)), columns)
    elif isinstance(seed, (list, tuple)):
        _apply_new(records, seed, columns)


def _remove_ids(records, payload):
    if isinstance(payload, dict):
        iterable = payload.keys()
    elif isinstance(payload, (list, tuple, set)):
        iterable = payload
    else:
        return
    for item in iterable:
        if isinstance(item, dict):
            item = _entry_id(item)
        if item is not None:
            records.pop(str(item), None)


def _extract_records(state):
    """Return ``(records, structured)`` or ``(None, False)``.

    ``records`` maps reminder id -> row.  ``structured`` says the input really
    looked like an environment REMINDER table rather than something malformed.
    """
    if not isinstance(state, dict):
        return None, False
    reminder = state.get("REMINDER")
    if reminder is None:
        return None, False

    records = {}
    columns = None
    structured = False

    if isinstance(reminder, dict):
        if "columns" in reminder and isinstance(reminder.get("columns"), (list, tuple)):
            columns = list(reminder["columns"])
        if any(k in reminder for k in ("seed", "new", "columns", "id_anomalies")):
            structured = True
            _apply_seed(records, reminder.get("seed"), columns)
            _apply_new(records, reminder.get("new"), columns)
            for key in ("deleted", "deleted_ids", "removed", "removed_ids", "deleted_rows"):
                if key in reminder:
                    _remove_ids(records, reminder.get(key))
            for key in ("updated", "modified", "updates", "changes"):
                if key in reminder:
                    _apply_new(records, reminder.get(key), columns)
        else:
            structured = True
            _apply_new(records, reminder, columns)
    elif isinstance(reminder, (list, tuple)):
        structured = True
        _apply_new(records, reminder, columns)
    else:
        return None, False

    return records, structured


def _apply_patch(records, args):
    if not isinstance(args, dict):
        return
    rid = args.get("reminder_id", args.get("id"))
    if rid is None:
        return
    rid = str(rid)
    target = records.get(rid)
    if target is None:
        return
    for key in ("content", "reminder_timestamp", "latitude", "longitude"):
        if key not in args:
            continue
        value = args[key]
        if isinstance(value, str) and value.strip().upper() == "NOT_GIVEN":
            continue
        target[key] = value
    records[rid] = target


def _success(entry):
    if not isinstance(entry, dict):
        return False
    if "ok" in entry:
        value = entry.get("ok")
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            return value.strip().lower() in ("true", "1", "ok", "success", "passed")
        return bool(value)
    if entry.get("error"):
        return False
    return entry.get("result") is not None


def _valid_number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float))


def _valid_add_args(args):
    if not isinstance(args, dict):
        return False
    if not isinstance(args.get("content"), str):
        return False
    if not _valid_number(args.get("reminder_timestamp")):
        return False
    for key in ("latitude", "longitude"):
        if args.get(key) is not None and not _valid_number(args.get(key)):
            return False
    return True


def _record_from_args(args):
    rid = None
    if isinstance(args, dict):
        rid = args.get("reminder_id", args.get("id"))
        rid = str(rid) if rid is not None else None
    record = {"reminder_id": rid}
    if isinstance(args, dict):
        for key in _FIELDS:
            if key in args:
                record[key] = args[key]
    return record


def _replay_trace(pre_records, trace):
    """Fallback final state when the post snapshot cannot be parsed."""
    records = {rid: dict(rec) for rid, rec in pre_records.items()}
    for index, entry in enumerate(trace if isinstance(trace, list) else []):
        if not _success(entry):
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if tool == "add_reminder":
            if not _valid_add_args(args):
                continue
            result = entry.get("result")
            rid = str(result) if result is not None else f"__add_{index}"
            record = _record_from_args(args)
            record["reminder_id"] = rid
            records[rid] = record
        elif tool == "modify_reminder":
            _apply_patch(records, args)
        elif tool == "remove_reminder":
            if isinstance(args, dict) and args.get("reminder_id") is not None:
                records.pop(str(args["reminder_id"]), None)
    return records


def _replay_authoritative_trace(records, trace):
    """Apply successful modifications/removals to a parsed post snapshot.

    Additions are taken from the snapshot (so we never double-add a row); the
    replay exists to cope with snapshots that encode deletions/modifications
    in a less obvious way.
    """
    records = {rid: dict(rec) for rid, rec in records.items()}
    for entry in trace if isinstance(trace, list) else []:
        if not _success(entry):
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if tool == "modify_reminder":
            _apply_patch(records, args)
        elif tool == "remove_reminder":
            if isinstance(args, dict) and args.get("reminder_id") is not None:
                records.pop(str(args["reminder_id"]), None)
    return records


# ---------------------------------------------------------------------------
# Task predicates
# ---------------------------------------------------------------------------

def _find(records, predicate):
    matches = [rec for rec in records.values() if predicate(rec)]
    return matches[0] if len(matches) == 1 else None


def _current_location(pre):
    try:
        settings = pre.get("SETTING")
        if isinstance(settings, list) and settings and isinstance(settings[0], dict):
            lat = _num(settings[0].get("latitude"))
            lon = _num(settings[0].get("longitude"))
            if lat is not None and lon is not None:
                return lat, lon
    except Exception:
        pass
    return DEFAULT_LAT, DEFAULT_LON


def _added(records, pre_records, specs):
    """Check that exactly the expected rows were added and nothing else moved."""
    pre_c = _counter(pre_records)
    fin_c = _counter(records)
    if not _subset(pre_c, fin_c):
        return False
    residual = fin_c - pre_c
    leftover = list(residual.elements())
    if len(leftover) != len(specs):
        return False
    reps = _records_for_sigs(records, leftover)
    # Small matching problem; task specs are tiny.
    def assign(i, available):
        if i == len(specs):
            return True
        for j in range(len(available)):
            rec = reps[available[j]]
            if specs[i](rec) and assign(i + 1, available[:j] + available[j + 1:]):
                return True
        return False
    return assign(0, list(range(len(reps))))


def _modified(records, pre_records, target, predicate):
    """Replace exactly the target row; all other rows must be untouched."""
    target_sig = _sig(target)
    pre_c = _counter(pre_records)
    if pre_c.get(target_sig, 0) < 1:
        return False
    fin_c = _counter(records)
    others = _minus(pre_c, [target_sig])
    if others is None or not _subset(others, fin_c):
        return False
    residual = fin_c - others
    if sum(residual.values()) != 1:
        return False
    sig = next(iter(residual))
    rep = _records_for_sigs(records, [sig])[0]
    return predicate(rep)


def _unchanged(records, pre_records):
    return _counter(records) == _counter(pre_records)


def _add_spec(groups, expected_ts, location):
    def predicate(rec):
        if not _content_groups_ok(rec, groups):
            return False
        if not _close_ts(_ts(rec), expected_ts):
            return False
        return _loc_ok(rec, location[0], location[1])
    return predicate


# ---------------------------------------------------------------------------
# Public verifier
# ---------------------------------------------------------------------------

def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode.  Never raises."""
    try:
        if not isinstance(task_id, str) or not task_id:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"

        now = _detect_now(trace)
        pre_records, pre_ok = _extract_records(pre)
        post_records, post_ok = _extract_records(post)
        if not pre_ok or pre_records is None:
            return "FAIL"

        if not post_ok or post_records is None:
            if post_records is not None:
                records = _replay_trace(pre_records, trace)
            else:
                return "FAIL"
        elif post_records or not pre_records:
            records = _replay_authoritative_trace(post_records, trace)
        else:
            # A non-empty initial table becoming completely empty is possible
            # only if every row was removed; if the trace does not account for
            # that, treat the snapshot as unparsable and replay the trace.
            removed = sum(
                1
                for e in trace
                if isinstance(e, dict)
                and e.get("tool") == "remove_reminder"
                and _success(e)
            )
            if len(pre_records) > removed:
                records = _replay_trace(pre_records, trace)
            else:
                records = _replay_authoritative_trace(post_records, trace)

        current_lat, current_lon = _current_location(pre)
        tomorrow_5pm = _tomorrow(now, 17)
        tomorrow_evening_low = _tomorrow(now, 17)
        tomorrow_evening_high = _tomorrow(now, 21)
        next_tuesday_7 = _next_weekday(now, 2, 7)
        next_tuesday_9 = _next_weekday(now, 2, 9)
        next_tuesday_13 = _next_weekday(now, 2, 13)
        next_sunday_noon = _next_weekday(now, 7, 12)
        local_now = _local_dt(now)
        today_6pm = _local_ts(
            local_now.year, local_now.month, local_now.day, 18, 0
        )

        if next_tuesday_7 is None or next_sunday_noon is None:
            return "FAIL"

        # ---- Simple additions -------------------------------------------------
        if task_id == "t01_add_passport_date":
            year = _local_dt(now).year
            expected = _local_ts(year, 5, 27, 10, 0)
            if expected <= now:
                expected = _local_ts(year + 1, 5, 27, 10, 0)
            spec = _add_spec([("renew",), ("passport",)], expected, (None, None))
            return "PASS" if _added(records, pre_records, [spec]) else "FAIL"

        if task_id == "t02_add_tomorrow_5pm_milk":
            spec = _add_spec([("chocolate",), ("milk",)], tomorrow_5pm, (None, None))
            return "PASS" if _added(records, pre_records, [spec]) else "FAIL"

        if task_id == "t03_add_weekday_recycling":
            spec = _add_spec([("recycl",)], next_tuesday_7, (None, None))
            return "PASS" if _added(records, pre_records, [spec]) else "FAIL"

        if task_id == "t04_add_in_two_hours_laundry":
            spec = _add_spec([("laund",), ("dry",)], now + 7200, (None, None))
            return "PASS" if _added(records, pre_records, [spec]) else "FAIL"

        if task_id == "t05_add_tomorrow_evening_grandma":
            def spec(rec):
                if not _content_groups_ok(rec, [("call",), ("grandma", "grandmother")]):
                    return False
                ts = _ts(rec)
                return ts is not None and tomorrow_evening_low <= ts <= tomorrow_evening_high
            return "PASS" if _added(records, pre_records, [spec]) else "FAIL"

        if task_id == "t06_add_here_bike":
            spec = _add_spec(
                [("lock", "secure", "chain"), ("bike", "bicycle")],
                today_6pm,
                (current_lat, current_lon),
            )
            return "PASS" if _added(records, pre_records, [spec]) else "FAIL"

        if task_id == "t07_add_same_place_swimsuit":
            dress = _find(
                pre_records,
                lambda r: _content_groups_ok(r, [("bathing", "swim"), ("dress", "suit")]),
            )
            if dress is None:
                return "FAIL"
            dlat, dlon = _loc_parts(dress)
            if dlat is None or dlon is None:
                return "FAIL"

            def spec(rec):
                toks = _tokens(rec.get("content"))
                swimsuit = (
                    _has_prefix(toks, ("swimsuit",))
                    or ("swim" in toks and "suit" in toks)
                    or ("bathing" in toks and "suit" in toks)
                )
                return (
                    swimsuit
                    and _close_ts(_ts(rec), next_sunday_noon)
                    and _loc_ok(rec, dlat, dlon)
                )
            return "PASS" if _added(records, pre_records, [spec]) else "FAIL"

        if task_id == "t08_add_two_tuesday":
            spec1 = _add_spec(
                [("water",), ("bill",)], next_tuesday_9, (None, None)
            )
            spec2 = _add_spec([("plumb",)], next_tuesday_13, (None, None))
            return "PASS" if _added(records, pre_records, [spec1, spec2]) else "FAIL"

        # ---- Modifications ----------------------------------------------------
        if task_id == "t09_modify_upcoming_tomorrow":
            target = _find(
                pre_records,
                lambda r: _content_groups_ok(r, [("bathing", "swim"), ("dress", "suit")]),
            )
            if target is None:
                return "FAIL"
            content = _canon(target.get("content"))
            old_lat, old_lon = _loc_parts(target)

            def pred(rec):
                return (
                    _canon(rec.get("content")) == content
                    and _close_ts(_ts(rec), tomorrow_5pm)
                    and _loc_ok(rec, old_lat, old_lon)
                )
            return "PASS" if _modified(records, pre_records, target, pred) else "FAIL"

        if task_id == "t10_modify_saturday_mom_to_sunday":
            candidates = [
                r for r in pre_records.values()
                if _content_groups_ok(r, [("call",), ("mom", "mother")])
                and _ts(r) is not None
                and _ts(r) > now
            ]
            if not candidates:
                return "FAIL"
            target = min(candidates, key=lambda r: _ts(r))
            old_dt = _local_dt(_ts(target))
            new_day = old_dt.date() + timedelta(days=1)
            expected_ts = _local_ts(
                new_day.year, new_day.month, new_day.day,
                old_dt.hour, old_dt.minute, old_dt.second,
            )
            content = _canon(target.get("content"))
            old_lat, old_lon = _loc_parts(target)

            def pred(rec):
                return (
                    _canon(rec.get("content")) == content
                    and _close_ts(_ts(rec), expected_ts)
                    and _loc_ok(rec, old_lat, old_lon)
                )
            return "PASS" if _modified(records, pre_records, target, pred) else "FAIL"

        if task_id == "t11_modify_snooze_expense":
            target = _find(
                pre_records,
                lambda r: _content_groups_ok(r, [("expense",), ("report",)]),
            )
            if target is None or _ts(target) is None:
                return "FAIL"
            expected_ts = _ts(target) + 1800
            content = _canon(target.get("content"))
            old_lat, old_lon = _loc_parts(target)

            def pred(rec):
                return (
                    _canon(rec.get("content")) == content
                    and _close_ts(_ts(rec), expected_ts)
                    and _loc_ok(rec, old_lat, old_lon)
                )
            return "PASS" if _modified(records, pre_records, target, pred) else "FAIL"

        if task_id == "t12_modify_dentist_content":
            target = _find(
                pre_records,
                lambda r: _content_groups_ok(r, [("dentist",)]),
            )
            if target is None:
                return "FAIL"
            old_ts = _ts(target)
            old_lat, old_lon = _loc_parts(target)

            def pred(rec):
                toks = _tokens(rec.get("content"))
                return (
                    ("crown" in toks or _has_prefix(toks, ("crown",)))
                    and (
                        "dentist" in toks
                        or _has_prefix(toks, ("dentist", "call", "phone", "contact", "ask"))
                    )
                    and not _has_prefix(toks, ("reschedul", "clean"))
                    and _close_ts(_ts(rec), old_ts)
                    and _loc_ok(rec, old_lat, old_lon)
                )
            return "PASS" if _modified(records, pre_records, target, pred) else "FAIL"

        if task_id == "t13_modify_drycleaning_here":
            target = _find(
                pre_records,
                lambda r: _content_groups_ok(r, [("dry",), ("clean",)]),
            )
            if target is None:
                return "FAIL"
            old_ts = _ts(target)
            content = _canon(target.get("content"))

            def pred(rec):
                return (
                    _canon(rec.get("content")) == content
                    and _close_ts(_ts(rec), old_ts)
                    and _loc_ok(rec, current_lat, current_lon)
                )
            return "PASS" if _modified(records, pre_records, target, pred) else "FAIL"

        # ---- Removals ---------------------------------------------------------
        if task_id == "t14_remove_upcoming":
            candidates = [r for r in pre_records.values() if _ts(r) is not None and _ts(r) >= now]
            if not candidates:
                return "FAIL"
            target = min(candidates, key=lambda r: _ts(r))
            expected = _minus(_counter(pre_records), [_sig(target)])
            return "PASS" if expected is not None and _counter(records) == expected else "FAIL"

        if task_id == "t15_remove_warriors":
            target = _find(
                pre_records,
                lambda r: _content_groups_ok(r, [("warrior",)]),
            )
            if target is None:
                return "FAIL"
            expected = _minus(_counter(pre_records), [_sig(target)])
            return "PASS" if expected is not None and _counter(records) == expected else "FAIL"

        if task_id == "t16_remove_gone_off":
            targets = [
                r for r in pre_records.values()
                if _ts(r) is not None and _ts(r) < now
            ]
            if not targets:
                return "FAIL"
            expected = _minus(_counter(pre_records), [_sig(r) for r in targets])
            return "PASS" if expected is not None and _counter(records) == expected else "FAIL"

        # ---- Questions --------------------------------------------------------
        if task_id == "t17_answer_upcoming":
            if not _unchanged(records, pre_records):
                return "FAIL"
            toks = _tokens(_answer_text(answer))
            dress_ok = "dress" in toks and ("bathing" in toks or "navy" in toks)
            return "PASS" if dress_ok else "FAIL"

        if task_id == "t18_answer_created_yesterday":
            if not _unchanged(records, pre_records):
                return "FAIL"
            toks = _tokens(_answer_text(answer))
            return "PASS" if "merrily" in toks else "FAIL"

        if task_id == "t19_answer_due_yesterday":
            if not _unchanged(records, pre_records):
                return "FAIL"
            low = _answer_text(answer)
            toks = _tokens(low)
            sf_ok = "sf" in toks or ("san" in toks and "francisco" in toks)
            has_ticket = _has_prefix(toks, ("ticket",))
            return "PASS" if (has_ticket and sf_ok) else "FAIL"

        if task_id == "t20_answer_dentist_when":
            if not _unchanged(records, pre_records):
                return "FAIL"
            low = _answer_text(answer)
            date_ok = re.search(
                r"may\s*18|18\s*(?:th)?\s*(?:of\s*)?may|(?:^|\D)0?5[/\-.]18(?:\D|$)|"
                r"\bmonday\b|in\s+(?:three|3)\s+days|three\s+days\s+from\s+now",
                low,
            ) is not None
            wrong_meridiem = re.search(
                r"\b9(?::00)?\s*p\.?\s*m\.?", low
            ) is not None or re.search(r"\b21:00\b", low) is not None
            time_ok = (
                re.search(r"\b9(?::00)?\s*(?:a\.?\s*m\.?|o.?clock)\b", low) is not None
                or re.search(r"\b9:00\b", low) is not None
                or re.search(r"\bnine\s*(?:a\.?\s*m\.?)?\b", low) is not None
                or (date_ok and re.search(r"\b9\b(?!\s*[:.]\d)", low) is not None)
            )
            return "PASS" if (date_ok and time_ok and not wrong_meridiem) else "FAIL"

        if task_id == "t21_answer_count_tickets":
            if not _unchanged(records, pre_records):
                return "FAIL"
            low = _answer_text(answer)
            count_ok = _has_word(low, "3") or _has_word(low, "three")
            return "PASS" if count_ok else "FAIL"

        # ---- Conditional no-ops ----------------------------------------------
        if task_id == "t22_noop_plants_exist":
            if not _unchanged(records, pre_records):
                return "FAIL"
            low = _answer_text(answer)
            if not low.strip():
                return "PASS"
            toks = _tokens(low)
            plant_ok = _has_prefix(toks, ("plant",))
            indicates_existing = (
                re.search(r"(there is|there's|you have)\b.{0,40}\breminder", low) is not None
                or re.search(
                    r"(reminder|plant).{0,60}(is set|is scheduled|scheduled|on your list)",
                    low,
                ) is not None
            ) or any(
                phrase in low
                for phrase in (
                    "already",
                    "no new",
                    "existing",
                    "exists",
                    "have one",
                    "there is one",
                    "you have a reminder",
                    "there is a reminder",
                    "there's a reminder",
                    "left it",
                    "left as",
                    "as is",
                    "unchanged",
                    "don't need",
                    "do not need",
                    "didn't need",
                    "did not need",
                )
            )
            return "PASS" if (plant_ok and indicates_existing) else "FAIL"

        if task_id == "t23_noop_no_cat_reminder":
            if not _unchanged(records, pre_records):
                return "FAIL"
            low = _answer_text(answer)
            if not low.strip():
                return "PASS"
            toks = _tokens(low)
            cat_ok = "cat" in toks
            none_ok = (
                re.search(r"\bno\b.{0,60}\b(?:cat|reminder)", low) is not None
                or re.search(r"\bnot\b.{0,40}\b(?:have|exist|find|reminder|cat)", low) is not None
                or any(
                    phrase in low
                    for phrase in (
                    "no reminder",
                    "no cat",
                    "no such",
                    "no matching",
                    "don't have",
                    "do not have",
                    "didn't have",
                    "did not have",
                    "none",
                    "nothing to delete",
                    "nothing to remove",
                    "couldn't find",
                    "could not find",
                    "didn't find",
                    "did not find",
                    "not have",
                    "isn't",
                    "is not",
                    "wasn't",
                    "was not",
                    "never",
                        "does not exist",
                        "doesn't exist",
                    )
                )
            )
            return "PASS" if (cat_ok and none_ok) else "FAIL"

        return "FAIL"
    except Exception:
        return "FAIL"
