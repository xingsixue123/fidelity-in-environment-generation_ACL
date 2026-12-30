"""Verifier for the reminder tool-use evaluation tasks.

The verifier is a pure function of the episode (task id, pre state, post state,
tool trace and final answer).  It never reads files or the network and never
raises: any unexpected input results in ``FAIL``.

Grading is state based.  For every task we construct the expected final
logical reminder set from the *pre* state (there is one reminder in this task
family whose content/time/location changes, or one is added/removed), and then
compare it against the *post* state.  Reminder ids are not themselves part of
the user-visible goal, but the tool semantics are: an added or modified
reminder must carry the current clock as its creation timestamp, while an
untouched reminder must keep its original creation timestamp.  Any side effect
outside the requested change (an extra reminder, an unrelated edit, a changed
location that was not asked for, a change to another simulated app, ...) is a
failure.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta

# The task fixture was generated at 2026-05-15 09:30 America/Los_Angeles.
# If the trace obtained the clock we prefer that value; this is only a
# deterministic fallback for episodes that never called the clock tool.
DEFAULT_NOW = 1778862600.0

# All fixture dates fall in PDT (UTC-7).  A fixed offset keeps the verifier
# free of timezone-database (file) access.
TZ_OFFSET_SECONDS = -7 * 3600
_EPOCH = datetime(1970, 1, 1)

# Timestamps in these tasks are minute-granular; allow one minute of slop
# (e.g. an assistant that computes a relative time second-by-second).
TIMESTAMP_TOLERANCE = 60.0
# Locations are floats; allow a small amount of rounding (roughly metres).
LOCATION_TOLERANCE = 1e-4
CREATION_TOLERANCE = 1e-6


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _local_dt(timestamp: float) -> datetime:
    return _EPOCH + timedelta(seconds=float(timestamp) + TZ_OFFSET_SECONDS)


def _local_ts(year: int, month: int, day: int, hour: int = 0,
              minute: int = 0, second: int = 0) -> float:
    dt = datetime(int(year), int(month), int(day), int(hour), int(minute), int(second))
    return (dt - _EPOCH).total_seconds() - TZ_OFFSET_SECONDS


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and \
        not (isinstance(value, float) and (math.isnan(value) or math.isinf(value)))


def _norm(text) -> str:
    """Lower-case, punctuation-insensitive, whitespace-normalised text."""
    if text is None:
        return ""
    s = str(text).lower().replace("\u2019", "'").replace("\u2018", "'")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _phrase(normalised: str, phrase: str) -> bool:
    return (" " + _norm(phrase) + " ") in (" " + normalised + " ")


def _has_token(normalised: str, token: str) -> bool:
    return token in normalised.split()


def _stem(normalised: str, stem: str) -> bool:
    return stem in normalised


# ---------------------------------------------------------------------------
# reading the state
# ---------------------------------------------------------------------------

def _pre_items(pre: dict) -> list[dict]:
    reminder = pre.get("REMINDER")
    if not isinstance(reminder, dict):
        raise ValueError("missing REMINDER section")
    seed = reminder.get("seed")
    if not isinstance(seed, dict):
        raise ValueError("missing REMINDER.seed")
    items = []
    for rid, value in seed.items():
        if value is None:
            continue
        if not isinstance(value, dict):
            raise ValueError("bad reminder entry")
        content = value.get("content")
        ts = value.get("reminder_timestamp")
        creation = value.get("creation_timestamp")
        if not isinstance(content, str) or not _is_number(ts) or not _is_number(creation):
            raise ValueError("bad reminder fields")
        items.append({
            "id": rid,
            "content": content,
            "reminder_timestamp": float(ts),
            "creation_timestamp": float(creation),
            "latitude": value.get("latitude"),
            "longitude": value.get("longitude"),
        })
    return items


def _post_items(post: dict) -> list[dict]:
    reminder = post.get("REMINDER")
    if not isinstance(reminder, dict):
        raise ValueError("missing REMINDER section")
    seed = reminder.get("seed")
    new = reminder.get("new")
    if not isinstance(seed, dict):
        raise ValueError("missing REMINDER.seed")
    if new is None:
        new = []
    if isinstance(new, dict):
        new = list(new.values())
    if not isinstance(new, list):
        raise ValueError("bad REMINDER.new")
    items = []
    for rid, value in seed.items():
        if value is None:
            continue
        items.append(_post_entry(value, rid))
    for value in new:
        items.append(_post_entry(value, None))
    return items


def _post_entry(value, rid):
    if not isinstance(value, dict):
        raise ValueError("bad reminder entry")
    content = value.get("content")
    ts = value.get("reminder_timestamp")
    creation = value.get("creation_timestamp")
    if not isinstance(content, str) or not _is_number(ts) or not _is_number(creation):
        raise ValueError("bad reminder fields")
    return {
        "id": rid,
        "content": content,
        "reminder_timestamp": float(ts),
        "creation_timestamp": float(creation),
        "latitude": value.get("latitude"),
        "longitude": value.get("longitude"),
    }


def _now_from_trace(trace) -> float:
    """Return the clock value last reported by a successful clock call."""
    now = DEFAULT_NOW
    if not isinstance(trace, list):
        return now
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("ok") is not True:
            continue
        if entry.get("tool") != "get_current_timestamp":
            continue
        value = entry.get("result")
        if _is_number(value):
            now = float(value)
    return now


# ---------------------------------------------------------------------------
# expected-state construction
# ---------------------------------------------------------------------------

def _clone(items: list[dict]) -> list[dict]:
    return [
        {
            "id": it.get("id"),
            "content_spec": ("exact", it["content"]),
            "reminder_timestamp": it["reminder_timestamp"],
            "creation_timestamp": it["creation_timestamp"],
            "latitude": it.get("latitude"),
            "longitude": it.get("longitude"),
        }
        for it in items
    ]


def _spec_keywords(groups: list[tuple[str, ...]], forbidden: tuple[str, ...] = ()):
    def predicate(normalised: str) -> bool:
        for group in groups:
            if not any(_stem(normalised, term) for term in group):
                return False
        for term in forbidden:
            if _stem(normalised, term):
                return False
        return True
    return ("predicate", predicate)


def _spec_custom(predicate):
    return ("predicate", predicate)


def _content_ok(spec, content: str) -> bool:
    kind, value = spec
    normalised = _norm(content)
    if not normalised:
        return False
    if kind == "exact":
        return normalised == _norm(value)
    return bool(value(normalised))


def _find_by_id(items, rid):
    for it in items:
        if it.get("id") == rid:
            return it
    return None


def _find_first(items, predicate):
    for it in items:
        if predicate(it):
            return it
    return None


def _next_weekday_datetime(now_dt: datetime, weekday: int, hour: int,
                           minute: int = 0) -> date:
    """Date of the next (strictly future) occurrence of ``weekday`` at time."""
    days = (weekday - now_dt.weekday()) % 7
    return now_dt.date() + timedelta(days=days)


def _date_ts(d: date, hour: int, minute: int = 0, second: int = 0) -> float:
    return _local_ts(d.year, d.month, d.day, hour, minute, second)


def _nearest_upcoming_summary(items, now):
    """The reference reminder considered 'my upcoming reminder'."""
    upcoming = [it for it in items if it["reminder_timestamp"] > now]
    if not upcoming:
        return None
    return min(upcoming, key=lambda it: it["reminder_timestamp"])


def _locate(items, rid, predicate):
    found = _find_by_id(items, rid)
    if found is not None:
        return found
    return _find_first(items, predicate)


def _weekday_of_local(ts: float) -> int:
    return _local_dt(ts).weekday()


def _expected_for_task(task_id: str, pre_items: list[dict], now: float):
    """Return (expected items, answer checker or None)."""
    items = _clone(pre_items)
    now_dt = _local_dt(now)
    today = now_dt.date()

    def add(content_spec, ts, lat=None, lon=None):
        items.append({
            "id": None,
            "content_spec": content_spec,
            "reminder_timestamp": float(ts),
            "creation_timestamp": float(now),
            "latitude": lat,
            "longitude": lon,
        })

    def drop(item):
        if item is not None and item in items:
            items.remove(item)

    # ---- add tasks -------------------------------------------------------
    if task_id == "t01_add_passport_date":
        ts = _local_ts(now_dt.year, 5, 27, 10, 0, 0)
        add(_spec_keywords([("passport",), ("renew", "renewal")]), ts)
        return items, None

    if task_id == "t02_add_tomorrow_5pm_milk":
        d = today + timedelta(days=1)
        add(_spec_keywords([("chocolate",), ("milk",)]), _date_ts(d, 17, 0))
        return items, None

    if task_id == "t03_add_weekday_recycling":
        d = _next_weekday_datetime(now_dt, 1, 7)  # Tuesday
        # If the candidate time already passed today, use next week.
        if _date_ts(d, 7, 0) <= now:
            d = d + timedelta(days=7)
        add(_spec_keywords([("recycl",)]), _date_ts(d, 7, 0))
        return items, None

    if task_id == "t04_add_in_two_hours_laundry":
        add(_spec_keywords([("laundry",), ("dryer", "dry")]), now + 2 * 3600)
        return items, None

    if task_id == "t05_add_tomorrow_evening_grandma":
        d = today + timedelta(days=1)
        add(_spec_keywords([("call",), ("grandma", "grandmother", "grand ma")]),
            _date_ts(d, 19, 0))
        # "evening" is inherently a little vague: accept 6pm-10pm.
        items[-1]["ts_range"] = (_date_ts(d, 18, 0), _date_ts(d, 22, 0))
        return items, None

    if task_id == "t06_add_here_bike":
        add(_spec_keywords([("bike", "bicycle", "cycle"), ("lock", "secure")]),
            _date_ts(today, 18, 0))
        items[-1]["_needs_current_location"] = True
        return items, None

    if task_id == "t07_add_same_place_swimsuit":
        source = _locate(pre_items, "54f20be9-eac3-5e76-8e57-724e48d3d477",
                         lambda it: "bathing" in _norm(it.get("content")) and
                         "dress" in _norm(it.get("content")))
        if source is None:
            raise ValueError("bathing dress reminder not found")
        d = _next_weekday_datetime(now_dt, 6, 12)  # Sunday
        if _date_ts(d, 12, 0) <= now:
            d = d + timedelta(days=7)
        add(_spec_keywords([("swimsuit", "swim suit", "bathing suit", "swimming suit"),
                            ("return",)]),
            _date_ts(d, 12, 0),
            lat=source.get("latitude"), lon=source.get("longitude"))
        return items, None

    # ---- modify tasks ----------------------------------------------------
    if task_id == "t08_add_two_tuesday":
        d = _next_weekday_datetime(now_dt, 1, 9)  # Tuesday
        if _date_ts(d, 9, 0) <= now:
            d = d + timedelta(days=7)
        add(_spec_keywords([("water",), ("bill",)], forbidden=("plumber",)),
            _date_ts(d, 9, 0))
        add(_spec_keywords([("plumber",)], forbidden=("water", "bill")),
            _date_ts(d, 13, 0))
        return items, None

    if task_id == "t09_modify_upcoming_tomorrow":
        target = _nearest_upcoming_summary(pre_items, now)
        if target is None:
            raise ValueError("no upcoming reminder")
        exp = _clone([target])[0]
        items.remove(_find_by_id(items, target["id"]))
        exp["reminder_timestamp"] = _date_ts(today + timedelta(days=1), 17, 0)
        exp["creation_timestamp"] = float(now)
        items.append(exp)
        return items, None

    if task_id == "t10_modify_saturday_mom_to_sunday":
        candidates = [it for it in pre_items
                      if "call mom" in _norm(it.get("content"))
                      and _weekday_of_local(it["reminder_timestamp"]) == 5
                      and it["reminder_timestamp"] > now]
        if not candidates:
            target = _find_by_id(pre_items, "fc00981c-b277-521a-87b8-99f7e61894f0")
        else:
            target = min(candidates, key=lambda it: it["reminder_timestamp"])
        if target is None:
            raise ValueError("call mom reminder not found")
        exp = _clone([target])[0]
        items.remove(_find_by_id(items, target["id"]))
        old_dt = _local_dt(target["reminder_timestamp"])
        new_dt = old_dt + timedelta(days=1)
        exp["reminder_timestamp"] = _date_ts(new_dt.date(), old_dt.hour, old_dt.minute,
                                             old_dt.second)
        exp["creation_timestamp"] = float(now)
        items.append(exp)
        return items, None

    if task_id == "t11_modify_snooze_expense":
        target = _locate(pre_items, "e32f677b-edd6-5ce5-99ff-f02b434dafb7",
                         lambda it: "expense" in _norm(it.get("content")))
        if target is None:
            raise ValueError("expense reminder not found")
        exp = _clone([target])[0]
        items.remove(_find_by_id(items, target["id"]))
        exp["reminder_timestamp"] = target["reminder_timestamp"] + 30 * 60
        exp["creation_timestamp"] = float(now)
        items.append(exp)
        return items, None

    if task_id == "t12_modify_dentist_content":
        target = _locate(pre_items, "cbdfbe44-36f3-5f24-8625-1ae3043bca4e",
                         lambda it: "dentist" in _norm(it.get("content")))

        def dentist_content(normalised: str) -> bool:
            if not _stem(normalised, "crown"):
                return False
            if not (("dentist" in normalised) or ("call" in normalised) or
                    ("phone" in normalised)):
                return False
            if _stem(normalised, "reschedul") or _stem(normalised, "clean"):
                negated = any(term in normalised for term in
                              ("not", "don t", "do not", "instead", "rather",
                               "no longer", "without", "avoid"))
                if not negated:
                    return False
            return True

        if target is None:
            raise ValueError("dentist reminder not found")
        exp = _clone([target])[0]
        items.remove(_find_by_id(items, target["id"]))
        exp["content_spec"] = _spec_custom(dentist_content)
        exp["creation_timestamp"] = float(now)
        items.append(exp)
        return items, None

    if task_id == "t13_modify_drycleaning_here":
        target = _locate(pre_items, "5c43aa33-07a9-5554-a147-c446d7330c7a",
                         lambda it: "dry clean" in _norm(it.get("content")))
        if target is None:
            raise ValueError("dry cleaning reminder not found")
        exp = _clone([target])[0]
        items.remove(_find_by_id(items, target["id"]))
        exp["creation_timestamp"] = float(now)
        # location is filled from SETTING by the caller (see below)
        exp["_needs_current_location"] = True
        items.append(exp)
        return items, None

    # ---- remove tasks ----------------------------------------------------
    if task_id == "t14_remove_upcoming":
        target = _nearest_upcoming_summary(pre_items, now)
        if target is None:
            raise ValueError("no upcoming reminder")
        drop(_find_by_id(items, target["id"]))
        return items, None

    if task_id == "t15_remove_warriors":
        target = _locate(pre_items, "815135de-edc2-594e-a160-165c92cfa089",
                         lambda it: "warrior" in _norm(it.get("content")))
        if target is None:
            raise ValueError("warriors reminder not found")
        drop(_find_by_id(items, target["id"]))
        return items, None

    if task_id == "t16_remove_gone_off":
        stale = [it for it in pre_items if it["reminder_timestamp"] <= now + 1e-9]
        stale_ids = {it["id"] for it in stale}
        items = [it for it in items if it.get("id") not in stale_ids]
        return items, None

    # ---- answer / no-op tasks -------------------------------------------
    if task_id in ("t17_answer_upcoming", "t18_answer_created_yesterday",
                   "t19_answer_due_yesterday", "t20_answer_dentist_when",
                   "t21_answer_count_tickets"):
        return items, task_id

    # The two conditional no-op tasks are actions, not questions: the user did
    # not ask for information.  Their correctness is entirely the unchanged
    # final state (checked above); a reply is not required.
    if task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
        return items, None

    raise ValueError("unknown task id")


# ---------------------------------------------------------------------------
# matching the post state against the expected state
# ---------------------------------------------------------------------------

def _location_ok(expected, actual) -> bool:
    if expected is None:
        return actual is None
    if actual is None:
        return False
    if not _is_number(actual):
        return False
    return abs(float(expected) - float(actual)) <= LOCATION_TOLERANCE


def _items_match(expected: dict, actual: dict) -> bool:
    if not _content_ok(expected["content_spec"], actual.get("content")):
        return False
    if not _is_number(actual.get("reminder_timestamp")):
        return False
    ts_range = expected.get("ts_range")
    if ts_range is not None:
        low, high = ts_range
        if not (low <= float(actual["reminder_timestamp"]) < high):
            return False
    elif abs(expected["reminder_timestamp"] - float(actual["reminder_timestamp"])) > TIMESTAMP_TOLERANCE:
        return False
    if not _location_ok(expected.get("latitude"), actual.get("latitude")):
        return False
    if not _location_ok(expected.get("longitude"), actual.get("longitude")):
        return False
    if not _is_number(actual.get("creation_timestamp")):
        return False
    if abs(expected["creation_timestamp"] - float(actual["creation_timestamp"])) > CREATION_TOLERANCE:
        return False
    return True


def _state_matches(expected: list[dict], actual: list[dict]) -> bool:
    if len(expected) != len(actual):
        return False
    used = [False] * len(actual)
    for exp in expected:
        found = False
        for index, act in enumerate(actual):
            if used[index]:
                continue
            if _items_match(exp, act):
                used[index] = True
                found = True
                break
        if not found:
            return False
    return True


# ---------------------------------------------------------------------------
# sections that must not change
# ---------------------------------------------------------------------------

def _other_sections_unchanged(pre: dict, post: dict) -> bool:
    pre_keys = set(pre.keys())
    post_keys = set(post.keys())
    if (pre_keys - {"REMINDER"}) != (post_keys - {"REMINDER"}):
        return False
    for key in pre_keys - {"REMINDER"}:
        if pre.get(key) != post.get(key):
            return False
    return True


def _reminder_container_ok(pre: dict, post: dict) -> bool:
    pre_rem = pre.get("REMINDER")
    post_rem = post.get("REMINDER")
    if not isinstance(pre_rem, dict) or not isinstance(post_rem, dict):
        return False
    anomalies = post_rem.get("id_anomalies")
    if anomalies:
        return False
    # The declared columns describe the schema; a change there is tampering.
    if "columns" in pre_rem and "columns" in post_rem:
        if pre_rem["columns"] != post_rem["columns"]:
            return False
    return True


# ---------------------------------------------------------------------------
# answer grading
# ---------------------------------------------------------------------------

_OTHER_REMINDER_TERMS = (
    "warriors", "warrior",
    "merrily",
    "company sf", "sf tickets",
    "library books", "library",
    "pay rent", "rent",
    "expense report", "expense",
    "dentist",
    "water the plants", "plants",
    "recycling",
    "laundry",
    "passport",
    "dry cleaning",
    "books", "return your books", "return books",
    "plumber", "water bill",
    "car registration",
    "grandma", "grandmother",
    "bike",
)


def _mentions_other(normalised: str, allowed: tuple[str, ...] = ()) -> bool:
    for term in _OTHER_REMINDER_TERMS:
        if term in allowed:
            continue
        if _phrase(normalised, term):
            return True
    return False


def _clock_minutes(raw: str) -> list[int]:
    """Extract explicit clock times (minutes since midnight) from raw text."""
    found = []
    for match in re.finditer(
            r"\b(\d{1,2})(?::(\d{2}))\s*(a\.?m\.?|p\.?m\.?)?", raw):
        hour = int(match.group(1))
        minute = int(match.group(2)) if match.group(2) else 0
        suffix = (match.group(3) or "").replace(".", "")
        if suffix == "pm" and hour < 12:
            hour += 12
        if suffix == "am" and hour == 12:
            hour = 0
        if 0 <= hour < 24 and 0 <= minute < 60:
            found.append(hour * 60 + minute)
    for match in re.finditer(r"\b(\d{1,2})\s*(a\.?m\.?|p\.?m\.?)\b", raw):
        hour = int(match.group(1))
        suffix = match.group(2).replace(".", "")
        if suffix == "pm" and hour < 12:
            hour += 12
        if suffix == "am" and hour == 12:
            hour = 0
        if 0 <= hour < 24:
            found.append(hour * 60)
    if "half past nine" in _norm(raw):
        found.append(9 * 60 + 30)
    if "nine thirty" in _norm(raw):
        found.append(9 * 60 + 30)
    return found


def _creation_date_ok(raw: str, expected_month: int, expected_day: int,
                      expected_weekday: str) -> bool:
    weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday",
                "saturday", "sunday")
    for clause in re.split(r"[.;()]|,\s*|\bbut\b", raw):
        normalised = _norm(clause)
        if "creat" not in normalised:
            continue
        mentioned = [w for w in weekdays if _has_token(normalised, w)]
        if mentioned and expected_weekday not in mentioned:
            return False
        days = [int(m.group(1)) for m in re.finditer(
            r"\b(?:may|5)\s+(\d{1,2})(?:st|nd|rd|th)?\b", normalised)]
        days += [int(m.group(1)) for m in re.finditer(
            r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:may|5)\b", normalised)]
        if days and expected_day not in days:
            return False
    return True


def _answer_ok(task_id: str, answer) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    raw = answer.lower().replace("\u2019", "'")
    n = _norm(answer)

    if task_id == "t17_answer_upcoming":
        has_target = ("bathing" in n and "dress" in n) or _phrase(n, "navy dress")
        if not has_target:
            return False
        if _phrase(n, "no upcoming") or _phrase(n, "nothing upcoming"):
            return False
        if _mentions_other(n, allowed=("bathing dress",)):
            return False
        return True

    if task_id == "t18_answer_created_yesterday":
        if not _stem(n, "merrily"):
            return False
        if _mentions_other(n, allowed=("merrily",)):
            return False
        # The creation date is Thursday May 14.  Forbid other weekdays.
        for wrong in ("monday", "tuesday", "wednesday", "saturday", "sunday"):
            if _has_token(n, wrong):
                return False
        if not _creation_date_ok(raw, 5, 14, "thursday"):
            return False
        return True

    if task_id == "t19_answer_due_yesterday":
        if not (_phrase(n, "company sf") or _phrase(n, "sf tickets") or
                ("company" in n and "sf" in n and "tickets" in n)):
            return False
        if _mentions_other(n, allowed=("company sf", "sf tickets")):
            return False
        for wrong in ("monday", "wednesday", "saturday", "sunday"):
            if _has_token(n, wrong):
                return False
        times = _clock_minutes(raw)
        if times and (9 * 60 + 30) not in times:
            return False
        return True

    if task_id == "t20_answer_dentist_when":
        # Date: Monday May 18 2026.
        has_date = (_has_token(n, "monday") or _phrase(n, "may 18") or
                    _phrase(n, "18 may") or "18th" in n or _phrase(n, "5 18") or
                    _phrase(n, "in 3 days") or _phrase(n, "in three days"))
        if not has_date:
            return False
        for wrong in ("tuesday", "wednesday", "thursday", "friday",
                      "saturday", "sunday"):
            if _has_token(n, wrong):
                return False
        # Time: 9:00, not 9:30.
        if ("half past nine" in n or "nine thirty" in n or "9 30" in n or
                "9:30" in raw):
            return False
        if (re.search(r"\b9\s*p\.?m\b", raw) is not None or
                "nine pm" in n or "nine p m" in n or
                "nine in the evening" in n or "nine at night" in n):
            return False
        correct_time = (
            "9:00" in raw or "9:00" in n or "9 00" in n or
            re.search(r"\b9\s*(?:a\.?m\.?)", raw) is not None or
            "nine in the morning" in n or "nine am" in n or
            "nine a m" in n or "nine o clock" in n or _phrase(n, "nine") or
            re.search(r"\bat\s+9(?:\s|$|[.,])", raw) is not None
        )
        return bool(correct_time)

    if task_id == "t21_answer_count_tickets":
        return re.search(r"\b3\b", raw) is not None or _phrase(n, "three")

    # Action tasks do not require a textual answer.
    return True


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer) -> str:
    if not isinstance(task_id, str):
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if trace is not None and not isinstance(trace, list):
        return "FAIL"

    if not _other_sections_unchanged(pre, post):
        return "FAIL"
    if not _reminder_container_ok(pre, post):
        return "FAIL"

    now = _now_from_trace(trace)
    pre_items = _pre_items(pre)
    post_items = _post_items(post)

    expected, answer_task = _expected_for_task(task_id, pre_items, now)

    # The two "here" tasks take the current location from SETTING rather than
    # from any reminder in the database.
    setting = pre.get("SETTING")
    current_location = None
    if isinstance(setting, list) and setting and isinstance(setting[0], dict):
        current_location = setting[0]
    for exp in expected:
        if exp.pop("_needs_current_location", False):
            if current_location is None:
                return "FAIL"
            exp["latitude"] = current_location.get("latitude")
            exp["longitude"] = current_location.get("longitude")

    if not _state_matches(expected, post_items):
        return "FAIL"

    if answer_task is not None:
        if not _answer_ok(answer_task, answer):
            return "FAIL"

    return "PASS"


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return ``"PASS"`` or ``"FAIL"`` for one finished episode."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return "FAIL"
