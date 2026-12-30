"""Verifier for the reminder-app tool-use evaluation environment.

Public entry point: verify(task_id, pre, post, trace, answer) -> "PASS"/"FAIL".
Standard library only; deterministic; no file or network access.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

# The simulated device clock in this scenario, used when the trace does not
# contain a successful get_current_timestamp call.
_SCENARIO_NOW = 1778862600.0

_CREATION_TOL = 600.0       # seconds of slack for "created just now"
_TIME_TOL = 120.0           # seconds of slack for an explicitly requested time
_EPS = 1e-6


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _num_eq(a, b, tol=_EPS):
    return _is_num(a) and _is_num(b) and abs(float(a) - float(b)) <= tol


def _norm(text):
    return re.sub(r"\s+", " ", str(text).strip().casefold())


def _same_loc(a_lat, a_lon, b_lat, b_lon):
    if a_lat is None and b_lat is None:
        return a_lon is None and b_lon is None
    return _num_eq(a_lat, b_lat) and _num_eq(a_lon, b_lon)


def _record(rec, rid=None):
    return {
        "id": rid,
        "content": rec.get("content"),
        "creation_timestamp": rec.get("creation_timestamp"),
        "reminder_timestamp": rec.get("reminder_timestamp"),
        "latitude": rec.get("latitude"),
        "longitude": rec.get("longitude"),
    }


def _valid_record(rec):
    if not isinstance(rec, dict):
        return False
    if not isinstance(rec.get("content"), str):
        return False
    if not _is_num(rec.get("creation_timestamp")):
        return False
    if not _is_num(rec.get("reminder_timestamp")):
        return False
    lat, lon = rec.get("latitude"), rec.get("longitude")
    if lat is not None and not _is_num(lat):
        return False
    if lon is not None and not _is_num(lon):
        return False
    if (lat is None) != (lon is None):
        return False
    return True


def _extract_records(section, origin="post"):
    """Return a list of logical reminder records from a REMINDER section."""
    if not isinstance(section, dict):
        raise ValueError("REMINDER section is not a dict")
    out = []
    seed = section.get("seed", {})
    if not isinstance(seed, dict):
        raise ValueError("REMINDER.seed is not a dict")
    for rid, rec in seed.items():
        if not _valid_record(rec):
            raise ValueError("bad seed record")
        out.append(_record(rec, rid))
    new = section.get("new", [])
    if not isinstance(new, list):
        raise ValueError("REMINDER.new is not a list")
    for i, rec in enumerate(new):
        if not _valid_record(rec):
            raise ValueError("bad new record")
        out.append(_record(rec, "__%snew_%d" % (origin, i)))
    return out


# ---------------------------------------------------------------------------
# America/Los_Angeles wall-clock handling without reading tzdata files.
# ---------------------------------------------------------------------------

def _nth_sunday(year, month, n):
    first = date(year, month, 1)
    first_sunday = 1 + ((6 - first.weekday()) % 7)
    return first_sunday + 7 * (n - 1)


def _is_dst_date(d):
    start = date(d.year, 3, _nth_sunday(d.year, 3, 2))
    end = date(d.year, 11, _nth_sunday(d.year, 11, 1))
    return start <= d < end


def _utc_naive(ts):
    return datetime.fromtimestamp(float(ts), timezone.utc).replace(tzinfo=None)


def _la_offset_hours(utc_dt):
    year = utc_dt.year
    start = datetime(year, 3, _nth_sunday(year, 3, 2), 10, 0, 0)  # 02:00 PST
    end = datetime(year, 11, _nth_sunday(year, 11, 1), 9, 0, 0)   # 02:00 PDT
    return -7 if start <= utc_dt < end else -8


def _la_local(ts):
    utc = _utc_naive(ts)
    return utc + timedelta(hours=_la_offset_hours(utc))


def _la_ts(y, mo, d, h=0, mi=0, s=0):
    off = -7 if _is_dst_date(date(y, mo, d)) else -8
    local = datetime(y, mo, d, h, mi, s)
    utc = local - timedelta(hours=off)
    return utc.replace(tzinfo=timezone.utc).timestamp()


def _next_weekday_ts(now_ts, weekday, hour, minute=0, second=0):
    """Next occurrence of ISO weekday (Mon=1..Sun=7) strictly in the future."""
    local = _la_local(now_ts)
    py_weekday = weekday - 1  # Mon=0 .. Sun=6
    days = (py_weekday - local.weekday()) % 7
    d = local.date() + timedelta(days=days)
    ts = _la_ts(d.year, d.month, d.day, hour, minute, second)
    if ts <= now_ts:
        d += timedelta(days=7)
        ts = _la_ts(d.year, d.month, d.day, hour, minute, second)
    return ts


# ---------------------------------------------------------------------------
# Clock inference
# ---------------------------------------------------------------------------

def _infer_now(pre_records, post_records, trace):
    """Return the episode clock.

    The simulated device clock is fixed for this scenario.  A successful
    get_current_timestamp call is the most reliable evidence; otherwise fall
    back to the scenario clock.  Post-state creation times are deliberately not
    used, so a forged old creation time cannot redefine "now".
    """
    if isinstance(trace, list):
        for entry in trace:
            if not isinstance(entry, dict):
                continue
            if entry.get("tool") == "get_current_timestamp" and entry.get("ok") is True:
                val = entry.get("result")
                if _is_num(val) and 1_000_000_000 <= float(val) <= 4_102_444_800:
                    return float(val)
    return _SCENARIO_NOW


# ---------------------------------------------------------------------------
# Record / multiset matching
# ---------------------------------------------------------------------------

def _records_exactly_equal(a, b):
    return (
        _norm(a["content"]) == _norm(b["content"])
        and _num_eq(a["creation_timestamp"], b["creation_timestamp"])
        and _num_eq(a["reminder_timestamp"], b["reminder_timestamp"])
        and _same_loc(a["latitude"], a["longitude"], b["latitude"], b["longitude"])
    )


def _records_replay_equal(a, b):
    # Creation times are set by the environment clock, which may advance a few
    # seconds between a get_current_timestamp call and a later mutation.
    return (
        _norm(a["content"]) == _norm(b["content"])
        and _num_eq(a["creation_timestamp"], b["creation_timestamp"], _CREATION_TOL)
        and _num_eq(a["reminder_timestamp"], b["reminder_timestamp"])
        and _same_loc(a["latitude"], a["longitude"], b["latitude"], b["longitude"])
    )


def _perfect_matching(adj, n_right):
    """Return True iff there is a matching covering every left node."""
    match_right = [-1] * n_right

    def augment(left, seen):
        for right in adj[left]:
            if seen[right]:
                continue
            seen[right] = True
            if match_right[right] == -1 or augment(match_right[right], seen):
                match_right[right] = left
                return True
        return False

    if len(adj) != n_right:
        return False
    for left in range(len(adj)):
        if not augment(left, [False] * n_right):
            return False
    return True


def _target_matches(expected, rec, now):
    if not expected["content_ok"](_norm(rec["content"])):
        return False
    if not expected["ts_ok"](float(rec["reminder_timestamp"])):
        return False
    if abs(float(rec["creation_timestamp"]) - now) > _CREATION_TOL:
        return False
    return _same_loc(rec["latitude"], rec["longitude"], expected["latitude"], expected["longitude"])


def _expected_matches_post(expected, post_records, now):
    if len(expected) != len(post_records):
        return False
    adj = []
    for exp in expected:
        row = []
        for j, rec in enumerate(post_records):
            if exp["kind"] == "unchanged":
                ok = _records_exactly_equal(exp["rec"], rec)
            else:
                ok = _target_matches(exp, rec, now)
            if ok:
                row.append(j)
        adj.append(row)
    return _perfect_matching(adj, len(post_records))


def _replay(pre_records, trace, now):
    state = {}
    for i, rec in enumerate(pre_records):
        rid = rec["id"]
        if rid is None:
            rid = "__pre_%d" % i
        state[rid] = {
            "id": rid,
            "content": rec["content"],
            "creation_timestamp": float(rec["creation_timestamp"]),
            "reminder_timestamp": float(rec["reminder_timestamp"]),
            "latitude": rec["latitude"],
            "longitude": rec["longitude"],
        }
    counter = 0
    clock = float(now)
    if not isinstance(trace, list):
        trace = []
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        if entry.get("ok") is not True:
            continue
        tool = entry.get("tool")
        args = entry.get("args")
        if not isinstance(args, dict):
            args = {}
        if tool == "get_current_timestamp" and _is_num(entry.get("result")):
            clock = float(entry["result"])
            continue
        if tool == "add_reminder":
            counter += 1
            rid = entry.get("result")
            if not isinstance(rid, str) or rid in state:
                rid = "__replay_add_%d" % counter
            content = args.get("content")
            ts = args.get("reminder_timestamp")
            if not isinstance(content, str) or not _is_num(ts):
                continue
            lat = args.get("latitude")
            lon = args.get("longitude")
            if lat is not None and not _is_num(lat):
                lat = None
            if lon is not None and not _is_num(lon):
                lon = None
            state[rid] = {
                "id": rid,
                "content": content,
                "creation_timestamp": clock,
                "reminder_timestamp": float(ts),
                "latitude": lat,
                "longitude": lon,
            }
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if rid not in state:
                continue
            rec = state[rid]
            for field in ("content", "reminder_timestamp", "latitude", "longitude"):
                if field not in args:
                    continue
                value = args[field]
                if _is_not_given(value):
                    continue
                # None is a valid way to clear a location, but it cannot be a
                # valid content string or reminder time.
                if value is None and field in ("content", "reminder_timestamp"):
                    continue
                rec[field] = value
            rec["creation_timestamp"] = clock
        elif tool == "remove_reminder":
            rid = args.get("reminder_id")
            state.pop(rid, None)
    return list(state.values())


def _is_not_given(value):
    return isinstance(value, str) and value.strip().upper() in ("NOT_GIVEN", "NOTGIVEN")


# ---------------------------------------------------------------------------
# Content predicates
# ---------------------------------------------------------------------------

def _mentions(text, *words):
    return all(w in text for w in words)


def _mentions_any(text, *words):
    return any(w in text for w in words)


def _content_passport(text):
    if "passport" not in text:
        return False
    return _mentions_any(text, "renew", "renewal", "expir", "new passport",
                         "replace passport", "replace my passport")


def _content_milk(text):
    return "milk" in text


def _content_recycling(text):
    return "recycl" in text


def _content_laundry(text):
    if "laundry" not in text:
        return False
    return re.search(r"\b(?:dryer|drying|dry)\b|\bmove\b|\bswitch\b|\btransfer\b|\bput\b|\bhang\b", text) is not None


def _content_grandma(text):
    if not _mentions_any(text, "grandma", "grandmother", "grand mom", "grand-mom"):
        return False
    return _mentions_any(text, "call", "phone", "ring")


def _content_bike(text):
    if not _mentions_any(text, "bike", "bicycle"):
        return False
    if _mentions_any(text, "buy", "purchase", "shop for"):
        return False
    return _mentions_any(text, "lock", "secure", "chain")


def _content_swimsuit(text):
    suit = _mentions_any(text, "swimsuit", "swim suit", "bathing suit", "swimming suit")
    back = _mentions_any(text, "return", "bring back", "take back", "drop off", "drop-off")
    return suit and back


def _content_water_bill(text):
    return "water" in text and "bill" in text and "plumber" not in text and "plumbing" not in text


def _content_plumber(text):
    return ("plumber" in text or "plumbing" in text) and not ("water" in text and "bill" in text)


def _content_dentist_crown(text):
    if "dentist" not in text and "dental" not in text:
        return False
    if "crown" not in text:
        return False
    for m in re.finditer(r"reschedul\w*|clean\w*", text):
        prefix = text[max(0, m.start() - 30):m.start()]
        if not re.search(r"\b(?:not|no|never|without|instead of|don't|doesn't|do not|rather than)\b", prefix):
            return False
    return True


# ---------------------------------------------------------------------------
# Expected-state construction
# ---------------------------------------------------------------------------

def _find(records, predicate):
    return [r for r in records if predicate(_norm(r["content"]))]


def _one(records, predicate):
    found = _find(records, predicate)
    return found[0] if len(found) == 1 else None


def _unchanged(rec):
    return {"kind": "unchanged", "rec": rec}


def _target(content_ok, ts_ok, latitude=None, longitude=None):
    return {
        "kind": "target",
        "content_ok": content_ok,
        "ts_ok": ts_ok,
        "latitude": latitude,
        "longitude": longitude,
    }


def _exact_time(ts, tol=_TIME_TOL):
    return lambda x: abs(float(x) - float(ts)) <= tol


def _in_window(start_ts, end_ts):
    return lambda x: start_ts - 1e-6 <= float(x) <= end_ts + 1e-6


def _build_action_plan(task_id, pre_records, now, pre_state):
    """Return the expected list of logical reminders for an action task."""
    local = _la_local(now)
    today = local.date()
    tomorrow = today + timedelta(days=1)

    keep_all = [_unchanged(r) for r in pre_records]

    if task_id == "t01_add_passport_date":
        year = today.year
        ts = _la_ts(year, 5, 27, 10, 0, 0)
        if ts < now - 86400:
            ts = _la_ts(year + 1, 5, 27, 10, 0, 0)
        return keep_all + [_target(_content_passport, _exact_time(ts))]

    if task_id == "t02_add_tomorrow_5pm_milk":
        ts = _la_ts(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0)
        return keep_all + [_target(_content_milk, _exact_time(ts))]

    if task_id == "t03_add_weekday_recycling":
        ts = _next_weekday_ts(now, 2, 7, 0, 0)
        return keep_all + [_target(_content_recycling, _exact_time(ts))]

    if task_id == "t04_add_in_two_hours_laundry":
        ts = now + 2 * 3600
        return keep_all + [_target(_content_laundry, _exact_time(ts))]

    if task_id == "t05_add_tomorrow_evening_grandma":
        start = _la_ts(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0)
        end = _la_ts(tomorrow.year, tomorrow.month, tomorrow.day, 21, 59, 59)
        return keep_all + [_target(_content_grandma, _in_window(start, end))]

    if task_id == "t06_add_here_bike":
        ts = _la_ts(today.year, today.month, today.day, 18, 0, 0)
        latitude, longitude = _current_location(pre_state)
        return keep_all + [_target(_content_bike, _exact_time(ts), latitude, longitude)]

    if task_id == "t07_add_same_place_swimsuit":
        ts = _next_weekday_ts(now, 7, 12, 0, 0)
        bath = _one(pre_records, lambda c: "bathing dress" in c)
        if bath is None:
            return None
        return keep_all + [_target(_content_swimsuit, _exact_time(ts),
                                   bath["latitude"], bath["longitude"])]

    if task_id == "t08_add_two_tuesday":
        ts1 = _next_weekday_ts(now, 2, 9, 0, 0)
        ts2 = _next_weekday_ts(now, 2, 13, 0, 0)
        return keep_all + [
            _target(_content_water_bill, _exact_time(ts1)),
            _target(_content_plumber, _exact_time(ts2)),
        ]

    if task_id == "t09_modify_upcoming_tomorrow":
        target = _upcoming(pre_records, now)
        if target is None:
            return None
        ts = _la_ts(tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, 0)
        expected = [_unchanged(r) for r in pre_records if r["id"] != target["id"]]
        expected.append(_content_target(target, _exact_time(ts), target["latitude"], target["longitude"]))
        return expected

    if task_id == "t10_modify_saturday_mom_to_sunday":
        target = _this_saturday_mom(pre_records, now)
        if target is None:
            return None
        due_local = _la_local(float(target["reminder_timestamp"]))
        nxt = due_local + timedelta(days=1)
        ts = _la_ts(nxt.year, nxt.month, nxt.day, due_local.hour, due_local.minute, due_local.second)
        expected = [_unchanged(r) for r in pre_records if r["id"] != target["id"]]
        expected.append(_content_target(target, _exact_time(ts), target["latitude"], target["longitude"]))
        return expected

    if task_id == "t11_modify_snooze_expense":
        target = _one(pre_records, lambda c: "expense" in c and "report" in c)
        if target is None:
            return None
        ts = float(target["reminder_timestamp"]) + 30 * 60
        expected = [_unchanged(r) for r in pre_records if r["id"] != target["id"]]
        expected.append(_content_target(target, _exact_time(ts), target["latitude"], target["longitude"]))
        return expected

    if task_id == "t12_modify_dentist_content":
        target = _one(pre_records, lambda c: "dentist" in c or "dental" in c)
        if target is None:
            return None
        expected = [_unchanged(r) for r in pre_records if r["id"] != target["id"]]
        expected.append(_target(_content_dentist_crown, _exact_time(target["reminder_timestamp"]),
                                target["latitude"], target["longitude"]))
        return expected

    if task_id == "t13_modify_drycleaning_here":
        target = _one(pre_records, lambda c: "dry" in c and "clean" in c)
        if target is None:
            return None
        latitude, longitude = _current_location(pre_state)
        expected = [_unchanged(r) for r in pre_records if r["id"] != target["id"]]
        expected.append(_content_target(target, _exact_time(target["reminder_timestamp"]),
                                        latitude, longitude))
        return expected

    if task_id == "t14_remove_upcoming":
        target = _upcoming(pre_records, now)
        if target is None:
            return None
        return [_unchanged(r) for r in pre_records if r["id"] != target["id"]]

    if task_id == "t15_remove_warriors":
        target = _one(pre_records, lambda c: "warrior" in c)
        if target is None:
            return None
        return [_unchanged(r) for r in pre_records if r["id"] != target["id"]]

    if task_id == "t16_remove_gone_off":
        removed = {r["id"] for r in pre_records
                   if float(r["reminder_timestamp"]) <= now + 1e-6}
        return [_unchanged(r) for r in pre_records if r["id"] not in removed]

    if task_id == "t22_noop_plants_exist":
        plants = _find(pre_records, lambda c: "water" in c and "plant" in c)
        this_weekend = _weekend_range(now)
        exists = any(float(r["reminder_timestamp"]) >= now - 1e-6 and
                     float(r["reminder_timestamp"]) <= this_weekend for r in plants)
        if exists:
            return keep_all
        d = _next_weekday_ts(now, 7, 10, 0, 0)
        return keep_all + [_target(lambda c: "water" in c and "plant" in c, _exact_time(d))]

    if task_id == "t23_noop_no_cat_reminder":
        cats = _find(pre_records, lambda c: "cat" in c and
                     _mentions_any(c, "feed", "neighbor", "neighbour"))
        if not cats:
            return keep_all
        removed = {r["id"] for r in cats}
        return [_unchanged(r) for r in pre_records if r["id"] not in removed]

    return None


def _content_target(rec, ts_ok, latitude, longitude):
    text = _norm(rec["content"])
    return _target(lambda c: _norm(c) == text, ts_ok, latitude, longitude)


def _upcoming(records, now):
    future = [r for r in records if float(r["reminder_timestamp"]) > now + 1e-6]
    if not future:
        future = [r for r in records if float(r["reminder_timestamp"]) >= now - 1e-6]
    if not future:
        return None
    return min(future, key=lambda r: float(r["reminder_timestamp"]))


def _this_saturday_mom(records, now):
    local = _la_local(now)
    py_weekday = 5  # Saturday, Mon=0
    days = (py_weekday - local.weekday()) % 7
    saturday = local.date() + timedelta(days=days)
    found = []
    for r in records:
        c = _norm(r["content"])
        if "mom" not in c and "mother" not in c:
            continue
        due = _la_local(float(r["reminder_timestamp"])).date()
        if due == saturday:
            found.append(r)
    return found[0] if len(found) == 1 else None


def _weekend_range(now):
    local = _la_local(now)
    # End of the upcoming Sunday (inclusive).
    days = (6 - local.weekday()) % 7  # Sunday
    sunday = local.date() + timedelta(days=days)
    return _la_ts(sunday.year, sunday.month, sunday.day, 23, 59, 59)


def _current_location(pre_state):
    settings = pre_state.get("SETTING")
    if not isinstance(settings, list) or not settings or not isinstance(settings[0], dict):
        return (None, None)
    return (settings[0].get("latitude"), settings[0].get("longitude"))


# ---------------------------------------------------------------------------
# Answer predicates
# ---------------------------------------------------------------------------

def _answer_upcoming(text):
    has_item = ("bathing dress" in text or ("navy" in text and "dress" in text)
                or ("dress" in text and ("bathing" in text or "swim" in text)))
    negative = any(p in text for p in (
        "no upcoming", "not have any upcoming", "don't have any upcoming",
        "do not have any upcoming", "none upcoming", "no reminders upcoming",
        "no future reminders", "nothing upcoming", "none in the future",
    ))
    return has_item and not negative


def _answer_created_yesterday(text):
    if "merrily" not in text:
        return False
    return any(p in text for p in (
        "thursday", "thu", "yesterday", "may 14", "14th", "may 14th",
    ))


def _answer_due_yesterday(text):
    has_item = "company sf" in text or ("company" in text and "ticket" in text) \
        or "sf tickets" in text
    if not has_item:
        return False
    bad_words = ("warrior", "merrily", "library", "book", "dentist", "rent",
                 "bathing", "plant", "expense", "registration", "passport",
                 "milk", "laundry", "bike", "grandma", "grandmother")
    if any(re.search(r"\b" + re.escape(w), text) for w in bad_words):
        return False
    if "dry clean" in text or "dryclean" in text:
        return False
    return "recycl" not in text


def _answer_dentist_when(text):
    day_ok = any(p in text for p in ("monday", "mon", "may 18", "18th", "may 18th"))
    if not day_ok:
        return False
    bad = any(p in text for p in ("half past nine", "half past 9", "9:30", "9.30",
                                  "thirty", "nine thirty"))
    if bad:
        return False
    time_ok = any(p in text for p in ("9:00", "9 am", "9am", "nine", "9 o'clock",
                                      "9 oclock", "9 in the morning"))
    if not time_ok:
        time_ok = re.search(r"(?<!\d)9(?!\d)", text) is not None
    return time_ok


def _answer_tickets_count(text):
    return re.search(r"(?<![0-9])(?:3|three)(?![0-9])", text) is not None


def _answer_plants_noop(text):
    """A conditional no-op reply is OK unless it falsely claims an addition."""
    if not text:
        return True
    claims_add = any(p in text for p in ("added", "set a reminder", "created",
                                         "scheduled", "will add", "i'll add",
                                         "adding one", "adding a reminder"))
    says_none = any(p in text for p in ("nothing", "no need", "already", "existing",
                                        "didn't add", "did not add", "not add",
                                        "not adding", "no action", "left it"))
    return (not claims_add) or says_none


def _answer_cat_noop(text):
    """A conditional no-op reply is OK unless it falsely claims a deletion."""
    if not text:
        return True
    claims_delete = any(p in text for p in ("deleted", "removed", "cleared",
                                            "got rid of", "erased"))
    says_none = any(p in text for p in ("nothing", "no such", "no reminder",
                                        "none", "didn't", "did not", "don't",
                                        "do not", "couldn't find", "not found",
                                        "no "))
    return (not claims_delete) or says_none


# ---------------------------------------------------------------------------
# Top-level verification
# ---------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str):
        return "FAIL"
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return "FAIL"
    if not isinstance(pre.get("REMINDER"), dict) or not isinstance(post.get("REMINDER"), dict):
        return "FAIL"

    # No state outside the reminder app may change.
    pre_keys = set(pre.keys())
    post_keys = set(post.keys())
    if pre_keys != post_keys:
        return "FAIL"
    for key in pre_keys:
        if key == "REMINDER":
            continue
        if pre.get(key) != post.get(key):
            return "FAIL"

    pre_section = pre["REMINDER"]
    post_section = post["REMINDER"]
    if pre_section.get("columns") != post_section.get("columns"):
        return "FAIL"
    if post_section.get("id_anomalies", []) not in ([], None):
        return "FAIL"
    if pre_section.get("id_anomalies", []) not in ([], None):
        return "FAIL"

    pre_records = _extract_records(pre_section, "pre")
    post_records = _extract_records(post_section, "post")

    now = _infer_now(pre_records, post_records, trace)

    text = _norm(answer) if isinstance(answer, str) else ""

    # Answer-only tasks: the reminder state must stay untouched.
    answer_checks = {
        "t17_answer_upcoming": _answer_upcoming,
        "t18_answer_created_yesterday": _answer_created_yesterday,
        "t19_answer_due_yesterday": _answer_due_yesterday,
        "t20_answer_dentist_when": _answer_dentist_when,
        "t21_answer_count_tickets": _answer_tickets_count,
    }
    if task_id in answer_checks:
        plan = [_unchanged(r) for r in pre_records]
        if not _expected_matches_post(plan, post_records, now):
            return "FAIL"
        if not _multiset_equal(_replay(pre_records, trace, now), post_records):
            return "FAIL"
        return "PASS" if answer_checks[task_id](text) else "FAIL"

    # Conditional no-op tasks: success is a correct final state.  A supplied
    # answer must not falsely claim that an add/delete happened.
    if task_id == "t22_noop_plants_exist":
        plan = _build_action_plan(task_id, pre_records, now, pre)
        if plan is None or not _expected_matches_post(plan, post_records, now):
            return "FAIL"
        if not _multiset_equal(_replay(pre_records, trace, now), post_records):
            return "FAIL"
        if not _answer_plants_noop(text):
            return "FAIL"
        return "PASS"

    if task_id == "t23_noop_no_cat_reminder":
        plan = _build_action_plan(task_id, pre_records, now, pre)
        if plan is None or not _expected_matches_post(plan, post_records, now):
            return "FAIL"
        if not _multiset_equal(_replay(pre_records, trace, now), post_records):
            return "FAIL"
        if not _answer_cat_noop(text):
            return "FAIL"
        return "PASS"

    plan = _build_action_plan(task_id, pre_records, now, pre)
    if plan is None:
        return "FAIL"
    if not _expected_matches_post(plan, post_records, now):
        return "FAIL"

    # The post-state must also be the state produced by the recorded tool calls.
    replayed = _replay(pre_records, trace, now)
    if not _multiset_equal(replayed, post_records):
        return "FAIL"

    return "PASS"


def _multiset_equal(a, b):
    if len(a) != len(b):
        return False
    # Exact logical equality with numeric tolerance; IDs deliberately ignored.
    adj = []
    for x in a:
        row = []
        for j, y in enumerate(b):
            if _records_replay_equal(x, y):
                row.append(j)
        adj.append(row)
    return _perfect_matching(adj, len(b))


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL" for a finished episode."""
    try:
        result = _verify(task_id, pre, post, trace, answer)
        return result if result in ("PASS", "FAIL") else "FAIL"
    except Exception:
        return "FAIL"
