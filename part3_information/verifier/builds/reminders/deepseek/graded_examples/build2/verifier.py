"""Verifier for the reminder-app tool-use tasks.

The verifier judges the final environment state and the final user-facing
answer, and additionally checks that the recorded tool calls account for the
final reminder database.  It is deliberately self-contained: no I/O, no
non-stdlib imports.
"""

from __future__ import annotations

import datetime as _dt
import math
import re

# Fallback clock for episodes whose trace contains no clock-reading tool and
# whose new/modified records do not reveal the device time.  This is the
# device clock used by the supplied pre-state (2026-05-15 09:30 PDT).
_DEFAULT_NOW = 1778862600.0

_TS_TOL = 120.0          # tolerance for a requested wall-clock time
_TS_TOL_LOOSE = 300.0    # tolerance for "snooze/push to a named time"
_LOC_TOL = 1e-4
_CREATION_TOL = 600.0

_WEEKDAYS = [
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
]


# ---------------------------------------------------------------------------
# small utilities
# ---------------------------------------------------------------------------

def _num(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            f = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if math.isfinite(f):
            return f
    return None


def _norm(text):
    if not isinstance(text, str):
        return ""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _contains(text, needle):
    return needle in _norm(text)


def _is_dst(utc_naive):
    """US Pacific DST test for a naive UTC datetime."""
    year = utc_naive.year
    mar1 = _dt.datetime(year, 3, 1)
    first_sun_mar = 1 + (6 - mar1.weekday()) % 7
    second_sun_mar = first_sun_mar + 7
    nov1 = _dt.datetime(year, 11, 1)
    first_sun_nov = 1 + (6 - nov1.weekday()) % 7
    start = _dt.datetime(year, 3, second_sun_mar, 10, 0)   # 02:00 PST
    end = _dt.datetime(year, 11, first_sun_nov, 9, 0)      # 02:00 PDT
    return start <= utc_naive < end


def _utc_from_ts(ts):
    return _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=float(ts))


def _local_from_ts(ts):
    utc = _utc_from_ts(ts)
    offset = -7 * 3600 if _is_dst(utc) else -8 * 3600
    return utc + _dt.timedelta(seconds=offset)


def _ts_from_local(local_dt):
    offset = -8 * 3600
    for _ in range(3):
        utc_guess = local_dt - _dt.timedelta(seconds=offset)
        new_offset = -7 * 3600 if _is_dst(utc_guess) else -8 * 3600
        if new_offset == offset:
            break
        offset = new_offset
    utc = local_dt - _dt.timedelta(seconds=offset)
    return _epoch(utc)


def _epoch(naive_utc):
    return (naive_utc - _dt.datetime(1970, 1, 1)).total_seconds()


def _combine(date, hour=0, minute=0, second=0):
    return _dt.datetime(date.year, date.month, date.day, hour, minute, second)


def _next_weekday_date(base_date, weekday):
    """weekday: Monday=0 ... Sunday=6; strictly on/after base_date."""
    delta = (weekday - base_date.weekday()) % 7
    return base_date + _dt.timedelta(days=delta)


def _weekend_dates(now_local):
    d = now_local.date()
    wd = d.weekday()
    if wd == 5:
        sat = d
    elif wd == 6:
        sat = d - _dt.timedelta(days=1)
    else:
        sat = d + _dt.timedelta(days=5 - wd)
    return sat, sat + _dt.timedelta(days=1)


def _same_num(a, b, tol=1e-6):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def _entry_equal(a, b, ignore_creation=False):
    if a["content"] != b["content"]:
        return False
    if not ignore_creation:
        if not _same_num(a["creation_timestamp"], b["creation_timestamp"], 1e-3):
            return False
    if not _same_num(a["reminder_timestamp"], b["reminder_timestamp"], 1e-3):
        return False
    if not _same_num(a["latitude"], b["latitude"], _LOC_TOL):
        return False
    if not _same_num(a["longitude"], b["longitude"], _LOC_TOL):
        return False
    return True


# ---------------------------------------------------------------------------
# state parsing / validation
# ---------------------------------------------------------------------------

def _parse_entry(raw):
    if not isinstance(raw, dict):
        raise ValueError("reminder entry is not an object")
    content = raw.get("content")
    if not isinstance(content, str):
        raise ValueError("reminder content is not a string")
    ct = _num(raw.get("creation_timestamp"))
    rt = _num(raw.get("reminder_timestamp"))
    if ct is None or rt is None:
        raise ValueError("bad reminder timestamp")
    lat = raw.get("latitude")
    lon = raw.get("longitude")
    if lat is not None:
        lat = _num(lat)
        if lat is None:
            raise ValueError("bad latitude")
    if lon is not None:
        lon = _num(lon)
        if lon is None:
            raise ValueError("bad longitude")
    return {
        "content": content,
        "creation_timestamp": ct,
        "reminder_timestamp": rt,
        "latitude": lat,
        "longitude": lon,
    }


def _parse_state(state):
    if not isinstance(state, dict):
        raise ValueError("state is not an object")
    reminder = state.get("REMINDER")
    if not isinstance(reminder, dict):
        raise ValueError("missing REMINDER")
    seed_raw = reminder.get("seed")
    new_raw = reminder.get("new", [])
    if not isinstance(seed_raw, dict):
        raise ValueError("bad seed")
    if not isinstance(new_raw, list):
        raise ValueError("bad new")
    seed = {}
    for rid, raw in seed_raw.items():
        if not isinstance(rid, str):
            raise ValueError("bad reminder id")
        seed[rid] = _parse_entry(raw)
    new = [_parse_entry(raw) for raw in new_raw]
    return {
        "seed": seed,
        "new": new,
        "columns": reminder.get("columns"),
        "id_anomalies": reminder.get("id_anomalies"),
    }


def _flatten(state):
    return list(state["seed"].values()) + list(state["new"])


# ---------------------------------------------------------------------------
# clock inference
# ---------------------------------------------------------------------------

def _infer_now(pre, post, trace):
    candidates = []
    for item in trace:
        if not isinstance(item, dict):
            continue
        if item.get("tool") == "get_current_timestamp" and item.get("ok") is True:
            v = _num(item.get("result"))
            if v is not None:
                candidates.append(v)

    for entry in post["new"]:
        candidates.append(entry["creation_timestamp"])
    for rid, entry in post["seed"].items():
        old = pre["seed"].get(rid)
        if old is not None and not _same_num(
                old["creation_timestamp"], entry["creation_timestamp"], 1e-3):
            candidates.append(entry["creation_timestamp"])

    if not candidates:
        return _DEFAULT_NOW

    # Most frequent candidate wins; ties are broken by the larger value.
    counts = {}
    for value in candidates:
        counts[value] = counts.get(value, 0) + 1
    return max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]


# ---------------------------------------------------------------------------
# content / answer predicates
# ---------------------------------------------------------------------------

def _has_all(text, groups):
    normal = _norm(text)
    for group in groups:
        if not any(alt in normal for alt in group):
            return False
    return True


def _has_any(text, words):
    normal = _norm(text)
    return any(word in normal for word in words)


def _forbidden(text, words):
    normal = _norm(text)
    return any(word in normal for word in words)


def _content_matches(text, spec):
    if not isinstance(text, str):
        return False
    if not _has_all(text, spec.get("require", [])):
        return False
    if _forbidden(text, spec.get("forbid", [])):
        return False
    return True


def _answer_norm(answer):
    if not isinstance(answer, str):
        return ""
    return _norm(answer)


def _answer_mentions(answer, words):
    return _has_any(answer, words)


def _answer_time_is(answer):
    """Return 10:30-ish appears in the answer."""
    a = _answer_norm(answer)
    return any(x in a for x in [
        "10 30", "1030", "half past ten", "half past 10",
        "in an hour", "in one hour", "in 1 hour",
    ]) or bool(re.search(r"\b10:30\b", a)) or bool(re.search(r"\b10\s+30\b", a))


def _answer_has_clock_time(answer):
    a = _answer_norm(answer)
    return bool(re.search(r"\b\d{1,2}\s*:\s*\d{2}\b", a)) or any(
        x in a for x in ["noon", "midnight", "o clock", "half past", "quarter past"]
    ) or bool(re.search(r"\b(at|by)\s+\d{1,2}\b", a))


def _check_answer(task_id, answer, now_local, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    a = _answer_norm(answer)

    if task_id == "t17_answer_upcoming":
        if _forbidden(answer, ["no upcoming", "none", "nothing upcoming",
                               "no reminders", "do not have any upcoming",
                               "don't have any upcoming"]):
            return False
        if not _answer_mentions(answer, ["bathing dress"]):
            return False
        if _answer_has_clock_time(answer) and not _answer_time_is(answer):
            return False
        return True

    if task_id == "t18_answer_created_yesterday":
        if not _answer_mentions(answer, ["merrily"]):
            return False
        # If the answer explicitly says when it was created, that day must be
        # Thursday 2026-05-14 (yesterday).  Only the first day/date mentioned
        # after "created" is taken as the creation date (the answer may also
        # mention the due day).
        for match in re.finditer(r"created[^.]{0,60}", a):
            window = match.group(0)
            first_wd = None
            first_pos = None
            for wd in _WEEKDAYS:
                pos = window.find(wd)
                if pos != -1 and (first_pos is None or pos < first_pos):
                    first_pos = pos
                    first_wd = wd
            if first_wd is not None and first_wd != "thursday":
                return False
            date_match = re.search(r"may\s+(\d{1,2})", window)
            if date_match is None:
                date_match = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)\b", window)
            if date_match is not None and date_match.group(1) != "14":
                return False
        for match in re.finditer(r"[^.]{0,60}created", a):
            window = match.group(0)
            last_wd = None
            last_pos = -1
            for wd in _WEEKDAYS:
                pos = window.rfind(wd)
                if pos > last_pos:
                    last_pos = pos
                    last_wd = wd
            if last_wd is not None and last_wd != "thursday":
                return False
        return True

    if task_id == "t19_answer_due_yesterday":
        if not _answer_mentions(answer, ["company sf", "look for company"]):
            return False
        wrong_terms = ["warrior", "library", "books", "book", "merrily",
                       "dentist", "expense", "rent", "registration", "plant",
                       "mom", "mother", "dry clean", "bathing dress"]
        for term in wrong_terms:
            start = 0
            while True:
                pos = a.find(term, start)
                if pos == -1:
                    break
                prefix = a[max(0, pos - 18):pos]
                negated = bool(re.search(r"\b(not|no|never|rather than|instead of|other than)\b", prefix))
                if not negated:
                    return False
                start = pos + len(term)
        # The correct reminder must not itself be the thing being negated.
        for match in re.finditer(r"company", a):
            prefix = a[max(0, match.start() - 18):match.start()]
            if re.search(r"\b(not|no|never|rather than|instead of|other than)\b", prefix):
                return False
        return True

    if task_id == "t20_answer_dentist_when":
        if not _answer_mentions(answer, ["monday", "may 18", "18th"]):
            return False
        if _forbidden(answer, ["half past", "9 30", "09 30", "930"]):
            return False
        if not (_answer_mentions(answer, ["nine", "9 00", "9 am", "9am",
                                          "9 o clock", "9 oclock"])
                or re.search(r"\b9:00\b", a)):
            return False
        return True

    if task_id == "t21_answer_count_tickets":
        if not (re.search(r"\b3\b", a) or re.search(r"\bthree\b", a)):
            return False
        # A different explicit "N reminders" statement is contradictory.
        if re.search(r"\b(two|four|five|six|seven|2|4|5|6|7)\s+(?:of\s+(?:my\s+)?)?(?:reminders?|tickets?)\b", a):
            return False
        if re.search(r"\bthere\s+are\s+(two|four|five|six|seven|2|4|5|6|7)\b", a):
            return False
        return True

    return True


# ---------------------------------------------------------------------------
# trace replay
# ---------------------------------------------------------------------------

def _replay(pre_seed, trace, now):
    """Replay successful reminder tool calls from the pre-state.

    Returns a dict id -> record, or None if the trace is malformed.
    Creation timestamps are not modelled here; they are checked by the
    task-specific state checks.
    """
    if not isinstance(trace, list):
        return None
    model = {rid: dict(entry) for rid, entry in pre_seed.items()}
    synth = 0
    for item in trace:
        if not isinstance(item, dict):
            return None
        if item.get("ok") is not True:
            continue
        tool = item.get("tool")
        args = item.get("args")
        if not isinstance(args, dict):
            args = {}

        if tool == "add_reminder":
            content = args.get("content")
            rt = _num(args.get("reminder_timestamp"))
            if not isinstance(content, str) or rt is None:
                continue
            lat = _num(args.get("latitude")) if "latitude" in args else None
            lon = _num(args.get("longitude")) if "longitude" in args else None
            rid = item.get("result")
            if not isinstance(rid, str) or not rid:
                rid = "__synthetic_%d" % synth
                synth += 1
            model[rid] = {
                "content": content,
                "creation_timestamp": now,
                "reminder_timestamp": rt,
                "latitude": lat,
                "longitude": lon,
            }

        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if not isinstance(rid, str) or rid not in model:
                continue
            entry = dict(model[rid])
            if "content" in args and isinstance(args.get("content"), str):
                entry["content"] = args["content"]
            if "reminder_timestamp" in args:
                value = _num(args.get("reminder_timestamp"))
                if value is not None:
                    entry["reminder_timestamp"] = value
            if "latitude" in args:
                entry["latitude"] = _num(args.get("latitude"))
            if "longitude" in args:
                entry["longitude"] = _num(args.get("longitude"))
            entry["creation_timestamp"] = now
            model[rid] = entry

        elif tool == "remove_reminder":
            rid = args.get("reminder_id")
            if isinstance(rid, str):
                model.pop(rid, None)

    return model


def _record_match(a, b):
    return (
        a["content"] == b["content"]
        and _same_num(a["reminder_timestamp"], b["reminder_timestamp"], 0.05)
        and _same_num(a["latitude"], b["latitude"], _LOC_TOL)
        and _same_num(a["longitude"], b["longitude"], _LOC_TOL)
    )


def _multiset_equal(left, right):
    if len(left) != len(right):
        return False
    used = [False] * len(right)
    for item in left:
        found = False
        for idx, other in enumerate(right):
            if not used[idx] and _record_match(item, other):
                used[idx] = True
                found = True
                break
        if not found:
            return False
    return True


# ---------------------------------------------------------------------------
# task-specific state expectations
# ---------------------------------------------------------------------------

def _find_ids(seed, groups, forbid=()):
    ids = []
    for rid, entry in seed.items():
        if _content_matches(entry["content"], {"require": groups, "forbid": list(forbid)}):
            ids.append(rid)
    return ids


def _upcoming_id(seed, now):
    best = None
    for rid, entry in seed.items():
        if entry["reminder_timestamp"] >= now - 0.5:
            if best is None or entry["reminder_timestamp"] < best[0]:
                best = (entry["reminder_timestamp"], rid)
            elif entry["reminder_timestamp"] == best[0]:
                # tied: ambiguous
                return None
    return None if best is None else best[1]


def _current_location(pre, trace):
    setting = pre.get("SETTING")
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        lat = _num(setting[0].get("latitude"))
        lon = _num(setting[0].get("longitude"))
        if lat is not None and lon is not None:
            return lat, lon
    for item in trace:
        if (isinstance(item, dict) and item.get("tool") == "get_current_location"
                and item.get("ok") is True and isinstance(item.get("result"), dict)):
            lat = _num(item["result"].get("latitude"))
            lon = _num(item["result"].get("longitude"))
            if lat is not None and lon is not None:
                return lat, lon
    return None


def _spec_match(entry, spec, now):
    if not _content_matches(entry["content"], spec):
        return False
    if "ts" in spec:
        tol = spec.get("tol", _TS_TOL)
        if not _same_num(entry["reminder_timestamp"], spec["ts"], tol):
            return False
    if "ts_range" in spec:
        lo, hi = spec["ts_range"]
        if not (lo - 0.01 <= entry["reminder_timestamp"] < hi + 0.01):
            return False
    if not _same_num(entry["latitude"], spec.get("lat"), _LOC_TOL):
        return False
    if not _same_num(entry["longitude"], spec.get("lon"), _LOC_TOL):
        return False
    if not _same_num(entry["creation_timestamp"], now, _CREATION_TOL):
        return False
    return True


def _match_specs(entries, specs, now):
    if len(entries) != len(specs):
        return False
    used = [False] * len(entries)

    def backtrack(index):
        if index == len(specs):
            return True
        for pos, entry in enumerate(entries):
            if used[pos] or not _spec_match(entry, specs[index], now):
                continue
            used[pos] = True
            if backtrack(index + 1):
                return True
            used[pos] = False
        return False

    return backtrack(0)


def _check_add(pre, post, specs, now):
    if not _multiset_equal_exact_state(pre["seed"], post["seed"]):
        return False
    return _match_specs(post["new"], specs, now)


def _multiset_equal_exact_state(left_seed, right_seed):
    if set(left_seed) != set(right_seed):
        return False
    for rid, entry in left_seed.items():
        if not _entry_equal(entry, right_seed[rid]):
            return False
    return True


def _check_modify(pre, post, target_id, content_spec, ts_expected,
                  lat_expected, lon_expected, now,
                  ts_tol=_TS_TOL_LOOSE):
    if post["new"]:
        return False
    if set(post["seed"]) != set(pre["seed"]):
        return False
    if target_id is None or target_id not in pre["seed"]:
        return False

    before = pre["seed"][target_id]
    after = post["seed"][target_id]

    for rid, entry in pre["seed"].items():
        if rid == target_id:
            continue
        if not _entry_equal(entry, post["seed"][rid]):
            return False

    if not _same_num(after["creation_timestamp"], now, _CREATION_TOL):
        return False
    if content_spec is not None:
        if not _content_matches(after["content"], content_spec):
            return False
    else:
        if after["content"] != before["content"]:
            return False
    if ts_expected is not None:
        if not _same_num(after["reminder_timestamp"], ts_expected, ts_tol):
            return False
    else:
        if not _same_num(after["reminder_timestamp"], before["reminder_timestamp"], 1e-3):
            return False
    if lat_expected is not None or lon_expected is not None:
        if lat_expected is None or lon_expected is None:
            return False
        if not _same_num(after["latitude"], lat_expected, _LOC_TOL):
            return False
        if not _same_num(after["longitude"], lon_expected, _LOC_TOL):
            return False
    else:
        if not _same_num(after["latitude"], before["latitude"], _LOC_TOL):
            return False
        if not _same_num(after["longitude"], before["longitude"], _LOC_TOL):
            return False
    return True


def _check_remove(pre, post, remove_ids):
    if post["new"]:
        return False
    expected = set(pre["seed"]) - set(remove_ids)
    if set(post["seed"]) != expected:
        return False
    for rid, entry in pre["seed"].items():
        if rid in remove_ids:
            continue
        if not _entry_equal(entry, post["seed"][rid]):
            return False
    return True


# ---------------------------------------------------------------------------
# per-task logic
# ---------------------------------------------------------------------------

def _task_logic(task_id, pre, post, trace, answer, now):
    seed = pre["seed"]
    local = _local_from_ts(now)
    today = local.date()
    tomorrow = today + _dt.timedelta(days=1)

    # ----- add tasks -------------------------------------------------------
    if task_id == "t01_add_passport_date":
        year = today.year
        candidate = _dt.date(year, 5, 27)
        ts = _ts_from_local(_combine(candidate, 10, 0, 0))
        if candidate < today or (candidate == today and ts <= now):
            candidate = _dt.date(year + 1, 5, 27)
            ts = _ts_from_local(_combine(candidate, 10, 0, 0))
        specs = [{"require": [["passport"], ["renew"]], "ts": ts, "lat": None, "lon": None}]
        return _check_add(pre, post, specs, now)

    if task_id == "t02_add_tomorrow_5pm_milk":
        ts = _ts_from_local(_combine(tomorrow, 17, 0, 0))
        specs = [{"require": [["chocolate"], ["milk"]], "ts": ts, "lat": None, "lon": None}]
        return _check_add(pre, post, specs, now)

    if task_id == "t03_add_weekday_recycling":
        day = _next_weekday_date(today, 1)  # Tuesday
        ts = _ts_from_local(_combine(day, 7, 0, 0))
        if ts <= now + 60:
            day += _dt.timedelta(days=7)
            ts = _ts_from_local(_combine(day, 7, 0, 0))
        specs = [{"require": [["recycl"]], "ts": ts, "lat": None, "lon": None}]
        return _check_add(pre, post, specs, now)

    if task_id == "t04_add_in_two_hours_laundry":
        ts = now + 2 * 3600
        specs = [{"require": [["laundry"], ["dry"]], "ts": ts, "lat": None, "lon": None}]
        return _check_add(pre, post, specs, now)

    if task_id == "t05_add_tomorrow_evening_grandma":
        lo = _ts_from_local(_combine(tomorrow, 17, 0, 0))
        hi = _ts_from_local(_combine(tomorrow, 23, 0, 0))
        specs = [{"require": [["grandma", "grandmother"]], "ts_range": (lo, hi),
                  "lat": None, "lon": None}]
        return _check_add(pre, post, specs, now)

    if task_id == "t06_add_here_bike":
        location = _current_location(pre, trace)
        if location is None:
            return False
        ts = _ts_from_local(_combine(today, 18, 0, 0))
        specs = [{"require": [["bike"], ["lock"]], "ts": ts,
                  "lat": location[0], "lon": location[1]}]
        return _check_add(pre, post, specs, now)

    if task_id == "t07_add_same_place_swimsuit":
        source_ids = _find_ids(seed, [["bathing"], ["dress"]])
        if len(source_ids) != 1:
            return False
        source = seed[source_ids[0]]
        day = _next_weekday_date(today, 6)  # Sunday
        ts = _ts_from_local(_combine(day, 12, 0, 0))
        if ts <= now + 60:
            day += _dt.timedelta(days=7)
            ts = _ts_from_local(_combine(day, 12, 0, 0))
        specs = [{"require": [["swimsuit", "swim suit"]], "ts": ts,
                  "lat": source["latitude"], "lon": source["longitude"]}]
        return _check_add(pre, post, specs, now)

    if task_id == "t08_add_two_tuesday":
        day = _next_weekday_date(today, 1)
        ts9 = _ts_from_local(_combine(day, 9, 0, 0))
        ts13 = _ts_from_local(_combine(day, 13, 0, 0))
        if ts9 <= now + 60:
            day += _dt.timedelta(days=7)
            ts9 = _ts_from_local(_combine(day, 9, 0, 0))
            ts13 = _ts_from_local(_combine(day, 13, 0, 0))
        specs = [
            {"require": [["water"], ["bill"]], "forbid": ["plumber"],
             "ts": ts9, "lat": None, "lon": None},
            {"require": [["plumber"]], "ts": ts13, "lat": None, "lon": None},
        ]
        return _check_add(pre, post, specs, now)

    # ----- modify tasks ----------------------------------------------------
    if task_id == "t09_modify_upcoming_tomorrow":
        target = _upcoming_id(seed, now)
        ts = _ts_from_local(_combine(tomorrow, 17, 0, 0))
        return _check_modify(pre, post, target, None, ts, None, None, now)

    if task_id == "t10_modify_saturday_mom_to_sunday":
        saturday = _next_weekday_date(today, 5)
        candidates = []
        for rid, entry in seed.items():
            if not _content_matches(entry["content"], {"require": [["mom", "mother"]]}):
                continue
            if _local_from_ts(entry["reminder_timestamp"]).date() == saturday:
                candidates.append(rid)
        if len(candidates) != 1:
            return False
        target = candidates[0]
        before_local = _local_from_ts(seed[target]["reminder_timestamp"])
        sunday = saturday + _dt.timedelta(days=1)
        same_time = _combine(sunday, before_local.hour, before_local.minute,
                             before_local.second)
        ts = _ts_from_local(same_time)
        return _check_modify(pre, post, target, None, ts, None, None, now)

    if task_id == "t11_modify_snooze_expense":
        candidates = _find_ids(seed, [["expense"]])
        if len(candidates) != 1:
            return False
        target = candidates[0]
        ts = seed[target]["reminder_timestamp"] + 1800.0
        return _check_modify(pre, post, target, None, ts, None, None, now, _TS_TOL)

    if task_id == "t12_modify_dentist_content":
        candidates = _find_ids(seed, [["dentist"]])
        if len(candidates) != 1:
            return False
        target = candidates[0]
        content_spec = {"require": [["crown"]], "forbid": []}
        if not _check_modify(pre, post, target, content_spec, None, None, None, now):
            return False
        new_content = _norm(post["seed"][target]["content"])
        for match in re.finditer(r"reschedul\w*", new_content):
            prefix = new_content[max(0, match.start() - 30):match.start()]
            if not re.search(r"\b(not|dont|do not|instead of|rather than|no)\b", prefix):
                return False
        return True

    if task_id == "t13_modify_drycleaning_here":
        candidates = _find_ids(seed, [["dry"], ["clean"]])
        if len(candidates) != 1:
            return False
        target = candidates[0]
        location = _current_location(pre, trace)
        if location is None:
            return False
        return _check_modify(pre, post, target, None, None, location[0], location[1], now)

    # ----- remove tasks ----------------------------------------------------
    if task_id == "t14_remove_upcoming":
        target = _upcoming_id(seed, now)
        if target is None:
            return False
        return _check_remove(pre, post, {target})

    if task_id == "t15_remove_warriors":
        ids = set(_find_ids(seed, [["warriors"]]))
        if not ids:
            return False
        return _check_remove(pre, post, ids)

    if task_id == "t16_remove_gone_off":
        ids = {rid for rid, entry in seed.items()
               if entry["reminder_timestamp"] <= now + 0.5}
        return _check_remove(pre, post, ids)

    # ----- answer tasks ----------------------------------------------------
    if task_id in {
        "t17_answer_upcoming", "t18_answer_created_yesterday",
        "t19_answer_due_yesterday", "t20_answer_dentist_when",
        "t21_answer_count_tickets",
    }:
        if post["new"]:
            return False
        if not _multiset_equal_exact_state(seed, post["seed"]):
            return False
        return _check_answer(task_id, answer, local, pre)

    # ----- conditional / no-op tasks --------------------------------------
    if task_id == "t22_noop_plants_exist":
        sat, sun = _weekend_dates(local)
        existing = []
        for rid, entry in seed.items():
            if not _content_matches(entry["content"], {"require": [["plant"], ["water"]]}):
                continue
            day = _local_from_ts(entry["reminder_timestamp"]).date()
            if day in (sat, sun):
                existing.append(rid)
        if existing:
            if post["new"]:
                return False
            return _multiset_equal_exact_state(seed, post["seed"])
        day = _next_weekday_date(today, 6)
        ts = _ts_from_local(_combine(day, 10, 0, 0))
        if ts <= now + 60:
            day += _dt.timedelta(days=7)
            ts = _ts_from_local(_combine(day, 10, 0, 0))
        specs = [{"require": [["plant"], ["water"]], "ts": ts, "lat": None, "lon": None}]
        return _check_add(pre, post, specs, now)

    if task_id == "t23_noop_no_cat_reminder":
        ids = set()
        for rid, entry in seed.items():
            if re.search(r"\bcat\b", _norm(entry["content"])):
                if _content_matches(entry["content"], {"require": [["feed", "neighbor"]]}):
                    ids.add(rid)
        if ids:
            return _check_remove(pre, post, ids)
        if post["new"]:
            return False
        return _multiset_equal_exact_state(seed, post["seed"])

    return False


# ---------------------------------------------------------------------------
# public entry point
# ---------------------------------------------------------------------------

def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for one finished episode."""
    try:
        if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            return "FAIL"

        pre_state = _parse_state(pre)
        post_state = _parse_state(post)

        # Any change outside the reminder table is an unauthorised side effect.
        for key, value in pre.items():
            if key == "REMINDER":
                continue
            if key not in post or post.get(key) != value:
                return "FAIL"
        for key in post:
            if key not in pre:
                return "FAIL"

        # Reminder-table metadata must not be rewritten.
        if pre_state["columns"] != post_state["columns"]:
            return "FAIL"
        if pre_state["id_anomalies"] != post_state["id_anomalies"]:
            return "FAIL"

        now = _infer_now(pre_state, post_state, trace)

        if not _task_logic(task_id, pre_state, post_state, trace, answer, now):
            return "FAIL"

        # The trace must account for exactly the final reminder records.
        model = _replay(pre_state["seed"], trace, now)
        if model is None:
            return "FAIL"
        if not _multiset_equal(list(model.values()), _flatten(post_state)):
            return "FAIL"

        return "PASS"
    except Exception:
        return "FAIL"
