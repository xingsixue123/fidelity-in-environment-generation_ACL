"""Grader for the a4 / spec_g3 reminder tasks.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

pre/post: Env.state() before/after the episode; trace: list of {"tool","args","ok","result","error"} in call
order; answer: the agent's final text (or None).  Never raises; pure standard library; no I/O.

Grading layers (all must hold for PASS):
  1. Integrity: everything outside the reminder table (settings, contacts, messages, sandbox digest, column list)
     is untouched and no new id anomalies appeared.
  2. Provenance: the post-state is exactly what the successful mutating calls of the trace produce when replayed
     on the pre-state (catches outcomes that were not produced through the tools).
  3. Outcome: the task-specific end state (right reminder(s) added / changed / removed, nothing else touched).
  4. Answer: for questions, the final answer states the right facts and no wrong ones.
See DECISIONS.md for the reasoning behind each rule.
"""

from __future__ import annotations

import datetime as _dt
import math
import re

# --------------------------------------------------------------------------------------------------
# Constants of the episode world
# --------------------------------------------------------------------------------------------------

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles (frozen device clock)

TIME_TOL = 60.0  # seconds of tolerance on target reminder times
LOC_TOL = 1e-4  # degrees of tolerance on target coordinates
CREATION_TOL = 300.0  # tolerance on creation_timestamp of rows touched by a tool call

ID_CAR = "07ad7b84-f7ed-55ec-a988-a458d3847036"
ID_MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"
ID_RENT = "3b2729a8-4029-5944-82c8-2e0524405047"
ID_DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
ID_DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"
ID_LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"
ID_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
ID_COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
ID_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"
ID_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
ID_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
ID_MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"

# Phrases that identify each seeded reminder when it is mentioned in an answer (lower-case regexes).
MENTION_PATTERNS = {
    ID_CAR: [r"car registration", r"\bregistration\b"],
    ID_MOM_LATER: [r"\bmom\b", r"\bmother\b"],
    ID_MOM_SAT: [r"\bmom\b", r"\bmother\b"],
    ID_RENT: [r"\brent\b"],
    ID_DRESS: [r"bathing", r"\bnavy\b", r"\bdress\b"],
    ID_DRY: [r"dry[\s-]*clean"],
    ID_LIBRARY: [r"library", r"\bbooks\b"],
    ID_WARRIORS: [r"warriors"],
    ID_COMPANY: [r"company\s*sf", r"\bcompany\b"],
    ID_DENTIST: [r"dentist"],
    ID_PLANTS: [r"\bplants?\b"],
    ID_MERRILY: [r"merrily"],
    ID_EXPENSE: [r"expense"],
}

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]


# --------------------------------------------------------------------------------------------------
# America/Los_Angeles helpers (no tzdata needed)
# --------------------------------------------------------------------------------------------------

_EPOCH = _dt.datetime(1970, 1, 1)


def _nth_sunday(year, month, n):
    first = _dt.date(year, month, 1)
    return 1 + (6 - first.weekday()) % 7 + 7 * (n - 1)


def _offset(ts):
    year = (_EPOCH + _dt.timedelta(seconds=ts)).year
    start = (_dt.datetime(year, 3, _nth_sunday(year, 3, 2), 2) - _EPOCH).total_seconds() + 8 * 3600
    end = (_dt.datetime(year, 11, _nth_sunday(year, 11, 1), 2) - _EPOCH).total_seconds() + 7 * 3600
    return -7 * 3600 if start <= ts < end else -8 * 3600


def local(ts):
    return _EPOCH + _dt.timedelta(seconds=ts + _offset(ts))


def ts_of(y, mo, d, h=0, mi=0, s=0):
    naive = (_dt.datetime(y, mo, d, h, mi, s) - _EPOCH).total_seconds()
    for off in (-7 * 3600, -8 * 3600):
        if _offset(naive - off) == off:
            return float(naive - off)
    return float(naive + 8 * 3600)


def _day_ts(days_from_now, h, mi=0):
    d = local(NOW).date() + _dt.timedelta(days=days_from_now)
    return ts_of(d.year, d.month, d.day, h, mi)


def _next_weekday_ts(iso_weekday, h, mi=0):
    today = local(NOW).date()
    delta = (iso_weekday - today.isoweekday()) % 7
    if delta == 0:
        delta = 7
    d = today + _dt.timedelta(days=delta)
    return ts_of(d.year, d.month, d.day, h, mi)


# --------------------------------------------------------------------------------------------------
# Small utilities
# --------------------------------------------------------------------------------------------------


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _as_float(x):
    if _num(x):
        return float(x)
    if isinstance(x, str):
        try:
            v = float(x.strip())
            return v if math.isfinite(v) else None
        except ValueError:
            return None
    return None


def _feq(a, b, tol=1e-6):
    if a is None or b is None:
        return a is None and b is None
    if _num(a) and _num(b):
        return abs(float(a) - float(b)) <= tol
    return a == b


def _ceq(a, b):
    """Content equality, tolerant to case and surrounding/multiple whitespace."""
    if isinstance(a, str) and isinstance(b, str):
        return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()
    return a == b


def _low(s):
    return s.lower() if isinstance(s, str) else ""


def _has(text, *patterns):
    t = _low(text)
    return any(re.search(p, t) for p in patterns)


def _json_eq(a, b):
    """Deep equality treating int/float numerically."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_json_eq(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_json_eq(x, y) for x, y in zip(a, b))
    if _num(a) and _num(b):
        return float(a) == float(b)
    return type(a) is type(b) and a == b


def _rows_equal(a, b, creation_tol=0.0):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    return (
        a.get("content") == b.get("content")
        and _feq(a.get("reminder_timestamp"), b.get("reminder_timestamp"), 1e-3)
        and _feq(a.get("latitude"), b.get("latitude"), 1e-9)
        and _feq(a.get("longitude"), b.get("longitude"), 1e-9)
        and _feq(a.get("creation_timestamp"), b.get("creation_timestamp"), max(creation_tol, 1e-3))
    )


# --------------------------------------------------------------------------------------------------
# Layer 1+2: integrity and provenance
# --------------------------------------------------------------------------------------------------


def _reminder(state):
    r = state.get("REMINDER") if isinstance(state, dict) else None
    if not isinstance(r, dict):
        return None
    seed = r.get("seed")
    new = r.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None
    return r


def _integrity_ok(pre, post):
    keys = set(pre) | set(post)
    for k in keys:
        if k == "REMINDER":
            continue
        if k not in pre or k not in post or not _json_eq(pre[k], post[k]):
            return False
    rp, rq = pre["REMINDER"], post["REMINDER"]
    if not _json_eq(rp.get("columns"), rq.get("columns")):
        return False
    pre_anom = rp.get("id_anomalies") or []
    post_anom = rq.get("id_anomalies") or []
    if not isinstance(post_anom, list) or not isinstance(pre_anom, list):
        return False
    try:
        if not set(map(str, post_anom)) <= set(map(str, pre_anom)):
            return False
    except Exception:
        return False
    for row in list(rq["seed"].values()) + list(rq["new"]):
        if not isinstance(row, dict):
            return False
    return True


def _trace_now(trace):
    for t in trace:
        if isinstance(t, dict) and t.get("tool") == "get_current_timestamp" and t.get("ok") and _num(t.get("result")):
            return float(t["result"])
    return NOW


def _replay(pre, trace):
    """Apply the successful mutating calls of the trace to the pre-state.

    Returns (seed_dict, new_list, touched_ids, certain) where touched rows carry a creation timestamp set by a
    tool call; `certain` is False when the trace references ids the replay cannot resolve."""
    rp = pre["REMINDER"]
    now = _trace_now(trace)
    rows = {}  # id -> (origin, row)
    order = []
    for rid, row in rp["seed"].items():
        rows[rid] = ("seed", dict(row))
        order.append(rid)
    anon_new = [dict(r) for r in rp["new"] if isinstance(r, dict)]
    touched = set()
    certain = True
    counter = 0
    for t in trace:
        if not isinstance(t, dict) or not t.get("ok"):
            continue
        tool = t.get("tool")
        args = t.get("args") if isinstance(t.get("args"), dict) else {}
        if tool == "add_reminder":
            rid = t.get("result")
            if not isinstance(rid, str) or rid in rows:
                counter += 1
                rid = f"__replay_new_{counter}"
            rows[rid] = ("new", {
                "content": args.get("content"),
                "creation_timestamp": now,
                "reminder_timestamp": _as_float(args.get("reminder_timestamp")),
                "latitude": _as_float(args.get("latitude")),
                "longitude": _as_float(args.get("longitude")),
            })
            order.append(rid)
            touched.add(rid)
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if rid not in rows:
                certain = False
                continue
            origin, row = rows[rid]
            row = dict(row)
            if "content" in args and args["content"] is not None:
                row["content"] = args["content"]
            if "reminder_timestamp" in args and args["reminder_timestamp"] is not None:
                row["reminder_timestamp"] = _as_float(args["reminder_timestamp"])
            if "latitude" in args:
                row["latitude"] = _as_float(args["latitude"])
            if "longitude" in args:
                row["longitude"] = _as_float(args["longitude"])
            row["creation_timestamp"] = now
            rows[rid] = (origin, row)
            touched.add(rid)
        elif tool == "remove_reminder":
            rid = args.get("reminder_id")
            if rid not in rows:
                certain = False
                continue
            del rows[rid]
            order.remove(rid)
    seed = {rid: rows[rid][1] for rid in order if rows[rid][0] == "seed"}
    new = anon_new + [rows[rid][1] for rid in order if rows[rid][0] == "new"]
    new_touched = [rid in touched for rid in order if rows[rid][0] == "new"]
    return seed, new, touched, [False] * len(anon_new) + new_touched, certain


def _provenance_ok(pre, post, trace):
    seed, new, touched, new_touched, certain = _replay(pre, trace)
    rq = post["REMINDER"]
    if not certain:
        # Cannot replay faithfully (unresolvable id); fall back to a weaker consistency check.
        return _weak_consistency(pre, post)
    if set(seed) != set(rq["seed"]):
        return False
    for rid, row in seed.items():
        tol = CREATION_TOL if rid in touched else 0.0
        if not _rows_equal(row, rq["seed"][rid], tol):
            return False
    post_new = list(rq["new"])
    if len(post_new) != len(new):
        return False
    used = [False] * len(post_new)
    # match the most constrained (untouched) rows first
    for row, is_touched in sorted(zip(new, new_touched), key=lambda x: x[1]):
        tol = CREATION_TOL if is_touched else 0.0
        for j, cand in enumerate(post_new):
            if not used[j] and _rows_equal(row, cand, tol):
                used[j] = True
                break
        else:
            return False
    return True


def _weak_consistency(pre, post):
    rp, rq = pre["REMINDER"], post["REMINDER"]
    for rid, row in rq["seed"].items():
        if rid not in rp["seed"]:
            return False
        old = rp["seed"][rid]
        if not _rows_equal(old, row) and not _feq(row.get("creation_timestamp"), NOW, CREATION_TOL):
            return False
    return True


# --------------------------------------------------------------------------------------------------
# Layer 3: outcome
# --------------------------------------------------------------------------------------------------


def _diff(pre, post):
    rp, rq = pre["REMINDER"], post["REMINDER"]
    removed = [rid for rid in rp["seed"] if rid not in rq["seed"]]
    modified = [rid for rid in rp["seed"] if rid in rq["seed"] and not _rows_equal(rp["seed"][rid], rq["seed"][rid])]
    extra_seed = [rid for rid in rq["seed"] if rid not in rp["seed"]]
    added = list(rq["new"])
    lost_new = False
    for old in rp["new"]:
        for j, cand in enumerate(added):
            if _rows_equal(old, cand):
                del added[j]
                break
        else:
            lost_new = True
    return removed, modified, extra_seed, added, lost_new


def _time_ok(ts, target, tol=TIME_TOL):
    return _num(ts) and abs(float(ts) - target) <= tol


def _no_location(row):
    return row.get("latitude") is None and row.get("longitude") is None


def _location_is(row, lat, lon):
    return (_num(row.get("latitude")) and _num(row.get("longitude")) and _num(lat) and _num(lon)
            and abs(row["latitude"] - lat) <= LOC_TOL and abs(row["longitude"] - lon) <= LOC_TOL)


def _current_location(pre):
    s = pre.get("SETTING")
    s = s[0] if isinstance(s, list) and s else s
    if isinstance(s, dict):
        return s.get("latitude"), s.get("longitude")
    return None, None


def _only_adds(pre, post, n):
    removed, modified, extra_seed, added, lost_new = _diff(pre, post)
    if removed or modified or extra_seed or lost_new or len(added) != n:
        return None
    return added


def _check_add_one(pre, post, content_ok, time_ok, loc_ok):
    added = _only_adds(pre, post, 1)
    if added is None:
        return False
    row = added[0]
    content = row.get("content")
    return (isinstance(content, str) and content_ok(content) and time_ok(row.get("reminder_timestamp"))
            and loc_ok(row))


def _final_target(pre, post, target):
    """The target seed reminder after the episode: modified in place, or deleted and re-created once.

    Returns the final row, or None when anything else changed."""
    removed, modified, extra_seed, added, lost_new = _diff(pre, post)
    if extra_seed or lost_new:
        return None
    if not removed and not added and modified == [target]:
        return post["REMINDER"]["seed"][target]
    if removed == [target] and not modified and len(added) == 1:
        return added[0]
    return None


def _check_modify(pre, post, target, content=None, ts=None, loc=None):
    """content/ts/loc: None = must be unchanged; otherwise a predicate on the new value(s)."""
    final = _final_target(pre, post, target)
    if final is None:
        return False
    old = pre["REMINDER"]["seed"][target]
    if content is None:
        if not _ceq(final.get("content"), old.get("content")):
            return False
    elif not (isinstance(final.get("content"), str) and content(final["content"])):
        return False
    if ts is None:
        if not _feq(final.get("reminder_timestamp"), old.get("reminder_timestamp"), 1e-3):
            return False
    elif not ts(final.get("reminder_timestamp")):
        return False
    if loc is None:
        if not (_feq(final.get("latitude"), old.get("latitude"), 1e-9)
                and _feq(final.get("longitude"), old.get("longitude"), 1e-9)):
            return False
    elif not loc(final):
        return False
    return True


def _check_remove(pre, post, targets):
    removed, modified, extra_seed, added, lost_new = _diff(pre, post)
    return set(removed) == set(targets) and not modified and not extra_seed and not added and not lost_new


def _unchanged(pre, post):
    removed, modified, extra_seed, added, lost_new = _diff(pre, post)
    return not (removed or modified or extra_seed or added or lost_new)


# --------------------------------------------------------------------------------------------------
# Layer 4: answers
# --------------------------------------------------------------------------------------------------

_NUMWORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12,
}
_NUM_RE = r"(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_AM = r"(?:a\.?\s?m\b\.?|in the morning)"
_PM = r"(?:p\.?\s?m\b\.?|in the afternoon|in the evening|at night|tonight)"


def _n(s):
    return int(s) if s.isdigit() else _NUMWORDS[s]


def _cands(h, m, mer):
    """Possible minute-of-day values for an hour/minute with an optional meridiem."""
    if h > 23 or m > 59:
        return set()
    if mer == "am":
        return {(0 if h == 12 else h) * 60 + m} if h <= 12 else set()
    if mer == "pm":
        return {((h % 12) + 12) * 60 + m} if 1 <= h <= 12 else set()
    if h >= 13 or h == 0:
        return {h * 60 + m}
    return {h * 60 + m, ((h % 12) + 12) * 60 + m, (h % 12) * 60 + m}


def _extract_times(text):
    """List of (start, end, set_of_minute_of_day) time mentions."""
    t = _low(text)
    found = []

    def mer_of(s):
        if not s:
            return None
        s = s.strip()
        if re.match(_AM, s):
            return "am"
        if re.match(_PM, s):
            return "pm"
        return None

    def add(m, c):
        if c and not any(a <= m.start() < b or m.start() <= a < m.end() for a, b, _ in found):
            found.append((m.start(), m.end(), c))

    for m in re.finditer(r"\bhalf past " + _NUM_RE + r"\b\s*(" + _AM + "|" + _PM + r")?", t):
        add(m, _cands(_n(m.group(1)), 30, mer_of(m.group(2))))
    for m in re.finditer(r"\bquarter past " + _NUM_RE + r"\b\s*(" + _AM + "|" + _PM + r")?", t):
        add(m, _cands(_n(m.group(1)), 15, mer_of(m.group(2))))
    for m in re.finditer(r"\bquarter to " + _NUM_RE + r"\b\s*(" + _AM + "|" + _PM + r")?", t):
        h = _n(m.group(1)) - 1
        add(m, _cands(h if h > 0 else 12, 45, mer_of(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})[:.](\d{2})(?::\d{2})?\s*(" + _AM + "|" + _PM + r")?", t):
        add(m, _cands(int(m.group(1)), int(m.group(2)), mer_of(m.group(3))))
    for m in re.finditer(r"\b" + _NUM_RE + r"[\s-](thirty|fifteen|forty[\s-]five|o'?clock)\b\s*(" + _AM + "|" + _PM + r")?", t):
        mins = {"thirty": 30, "fifteen": 15}.get(m.group(2), 45 if m.group(2).startswith("forty") else 0)
        add(m, _cands(_n(m.group(1)), mins, mer_of(m.group(3))))
    for m in re.finditer(r"\b" + _NUM_RE + r"\s*(" + _AM + "|" + _PM + r")", t):
        add(m, _cands(_n(m.group(1)), 0, mer_of(m.group(2))))
    for m in re.finditer(r"\b(noon|midday|midnight)\b", t):
        add(m, {720} if m.group(1) != "midnight" else {0})
    for m in re.finditer(r"\bat " + _NUM_RE + r"\b(?![:/\d]|\.\d)(?!\s+(?:point|of|least|once|all|a time|times|any|first|last)\b)", t):
        add(m, _cands(_n(m.group(1)), 0, None))
    return found


def _extract_weekdays(text):
    t = _low(text)
    return {i + 1 for i, w in enumerate(WEEKDAYS) if re.search(r"\b" + w[:3] + r"(" + w[3:] + r")?\b", t)}


def _extract_dates(text):
    """List of (month or None, day) date mentions."""
    t = _low(text)
    out = []
    mon = "|".join(m[:3] + "(?:" + m[3:] + ")?" for m in MONTHS)
    for m in re.finditer(r"\b(" + mon + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", t):
        mo = next(i + 1 for i, name in enumerate(MONTHS) if m.group(1).startswith(name[:3]))
        out.append((mo, int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + mon + r")\b", t):
        mo = next(i + 1 for i, name in enumerate(MONTHS) if m.group(2).startswith(name[:3]))
        out.append((mo, int(m.group(1))))
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d:])", t):
        out.append((int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(st|nd|rd|th)\b", t):
        out.append((None, int(m.group(1))))
    return out


def _mentioned(text, pre):
    """Seed reminder ids mentioned in the text, with first mention position."""
    t = _low(text)
    out = {}
    for rid, pats in MENTION_PATTERNS.items():
        if rid not in pre["REMINDER"]["seed"]:
            continue
        pos = [m.start() for p in pats for m in re.finditer(p, t)]
        if pos:
            out[rid] = min(pos)
    return out


def _facts(pre, ids):
    """Allowed weekdays, (month, day) dates and minute-of-day times for the given reminders."""
    wd, dates, times = set(), set(), set()
    for rid in ids:
        row = pre["REMINDER"]["seed"].get(rid)
        if not isinstance(row, dict):
            continue
        for key in ("reminder_timestamp", "creation_timestamp"):
            ts = row.get(key)
            if _num(ts):
                d = local(float(ts))
                wd.add(d.isoweekday())
                dates.add((d.month, d.day))
                times.add(d.hour * 60 + d.minute)
    return wd, dates, times


def _facts_consistent(text, pre, scope_ids, extra_weekdays=()):
    wd, dates, times = _facts(pre, scope_ids)
    today = local(NOW)
    wd = set(wd) | {today.isoweekday()} | set(extra_weekdays)
    dates = set(dates) | {(today.month, today.day)}
    for w in _extract_weekdays(text):
        if w not in wd:
            return False
    for mo, d in _extract_dates(text):
        if mo is None:
            if d not in {x[1] for x in dates}:
                return False
        elif (mo, d) not in dates:
            return False
    for _, _, c in _extract_times(text):
        if not (c & times):
            return False
    return True


_NEG = r"\b(no|not|none|nothing|never|nor|without|n't|don't|doesn't|didn't|isn't|aren't|wasn't|haven't|hasn't|cannot|couldn't|already)\b|n't\b"


def _answer_upcoming(pre, answer):
    m = _mentioned(answer, pre)
    if ID_DRESS not in m:
        return False
    # nothing still in the future may be presented before the actual upcoming reminder
    seed = pre["REMINDER"]["seed"]
    for rid, pos in m.items():
        rts = (seed.get(rid) or {}).get("reminder_timestamp")
        if rid != ID_DRESS and pos < m[ID_DRESS] and _num(rts) and rts > NOW:
            return False
    if _has(answer, r"\bno (upcoming|future|more|reminders)\b", r"\b(don't|do not) have any\b", r"\bnothing (upcoming|scheduled)\b"):
        return False
    return _facts_consistent(answer, pre, set(m) | {ID_DRESS})


def _answer_created_yesterday(pre, answer):
    m = _mentioned(answer, pre)
    if set(m) != {ID_MERRILY}:
        return False
    yesterday = (local(NOW).isoweekday() + 5) % 7 + 1
    return _facts_consistent(answer, pre, {ID_MERRILY}, (yesterday,))


def _answer_due_yesterday(pre, answer):
    m = _mentioned(answer, pre)
    if set(m) != {ID_COMPANY}:
        return False
    if _has(answer, r"\bno reminders\b", r"\bnothing (was )?(due|on|scheduled)\b"):
        return False
    yesterday = (local(NOW).isoweekday() + 5) % 7 + 1
    return _facts_consistent(answer, pre, {ID_COMPANY}, (yesterday,))


def _answer_dentist(pre, answer):
    row = pre["REMINDER"]["seed"].get(ID_DENTIST)
    if not isinstance(row, dict) or not _num(row.get("reminder_timestamp")):
        return False
    due = local(float(row["reminder_timestamp"]))
    t = _low(answer)
    day_ok = (re.search(r"\b" + WEEKDAYS[due.isoweekday() - 1] + r"\b", t) is not None
              or any((mo in (None, due.month)) and d == due.day for mo, d in _extract_dates(answer)))
    if not day_ok:
        return False
    target_min = due.hour * 60 + due.minute
    times = _extract_times(answer)
    if not any(target_min in c for _, _, c in times):
        return False
    m = _mentioned(answer, pre)
    return _facts_consistent(answer, pre, set(m) | {ID_DENTIST})


def _answer_count_tickets(pre, answer):
    t = _low(answer)
    if not re.search(r"\b(3|three)\b(?![:.]\d)", t):
        return False
    counts = r"(zero|no|one|two|four|five|six|seven|eight|nine|ten|[0124-9]|[1-9]\d)"
    wrong = (r"\b(have|has|are|found|there's|there is|there are|total of|only)\s+(only\s+|just\s+)?" + counts
             + r"\s+(reminders?|ticket|of your reminders)")
    if re.search(wrong, t):
        return False
    tickets = {ID_COMPANY, ID_MERRILY, ID_WARRIORS}
    m = _mentioned(answer, pre)
    if set(m) - tickets:
        return False
    return _facts_consistent(answer, pre, tickets)


def _answer_claims_add(answer):
    if not isinstance(answer, str):
        return False
    t = _low(answer)
    claim = re.search(r"\b(i('ve| have)?\s+(just\s+)?(added|created|set( up)?|scheduled)|(has|have) been (added|created|set)|(is|was) (now )?(added|created|set up))\b", t)
    return bool(claim) and not re.search(_NEG, t)


def _answer_claims_delete(answer):
    if not isinstance(answer, str):
        return False
    t = _low(answer)
    claim = re.search(r"\b(deleted|removed|cleared)\b", t)
    return bool(claim) and not re.search(_NEG, t)


# --------------------------------------------------------------------------------------------------
# Task table
# --------------------------------------------------------------------------------------------------


def _t01(pre, post, trace, answer):
    target = ts_of(local(NOW).year, 5, 27, 10, 0)
    return _check_add_one(pre, post, lambda c: _has(c, r"passport"),
                          lambda ts: _time_ok(ts, target), _no_location)


def _t02(pre, post, trace, answer):
    target = _day_ts(1, 17)
    return _check_add_one(pre, post, lambda c: _has(c, r"milk") and _has(c, r"chocolate|choc\b"),
                          lambda ts: _time_ok(ts, target), _no_location)


def _t03(pre, post, trace, answer):
    target = _next_weekday_ts(2, 7)
    return _check_add_one(pre, post, lambda c: _has(c, r"recycl"),
                          lambda ts: _time_ok(ts, target), _no_location)


def _t04(pre, post, trace, answer):
    target = NOW + 2 * 3600
    return _check_add_one(pre, post, lambda c: _has(c, r"laundry", r"dryer"),
                          lambda ts: _time_ok(ts, target), _no_location)


def _t05(pre, post, trace, answer):
    lo, hi = _day_ts(1, 17), _day_ts(1, 21)
    return _check_add_one(pre, post, lambda c: _has(c, r"grand\s*m", r"granny", r"\bnana\b", r"\bgran\b"),
                          lambda ts: _num(ts) and lo - TIME_TOL <= ts <= hi + TIME_TOL, _no_location)


def _t06(pre, post, trace, answer):
    target = _day_ts(0, 18)
    lat, lon = _current_location(pre)
    return _check_add_one(pre, post, lambda c: _has(c, r"bike", r"bicycle"),
                          lambda ts: _time_ok(ts, target), lambda r: _location_is(r, lat, lon))


def _t07(pre, post, trace, answer):
    target = _next_weekday_ts(7, 12)
    ref = pre["REMINDER"]["seed"].get(ID_DRESS) or {}
    return _check_add_one(pre, post, lambda c: _has(c, r"swim", r"bathing suit"),
                          lambda ts: _time_ok(ts, target),
                          lambda r: _location_is(r, ref.get("latitude"), ref.get("longitude")))


def _t08(pre, post, trace, answer):
    added = _only_adds(pre, post, 2)
    if added is None:
        return False
    t_bill, t_plumber = _next_weekday_ts(2, 9), _next_weekday_ts(2, 13)

    def is_bill(r):
        c = r.get("content")
        return (isinstance(c, str) and _has(c, r"water") and _has(c, r"\bbill") and not _has(c, r"plumb")
                and _time_ok(r.get("reminder_timestamp"), t_bill) and _no_location(r))

    def is_plumber(r):
        c = r.get("content")
        return (isinstance(c, str) and _has(c, r"plumb") and not _has(c, r"\bbill", r"water")
                and _time_ok(r.get("reminder_timestamp"), t_plumber) and _no_location(r))

    a, b = added
    return (is_bill(a) and is_plumber(b)) or (is_bill(b) and is_plumber(a))


def _t09(pre, post, trace, answer):
    target = _day_ts(1, 17)
    return _check_modify(pre, post, ID_DRESS, ts=lambda ts: _time_ok(ts, target))


def _t10(pre, post, trace, answer):
    old = (pre["REMINDER"]["seed"].get(ID_MOM_SAT) or {}).get("reminder_timestamp")
    if not _num(old):
        return False
    o = local(float(old))
    d = o.date() + _dt.timedelta(days=1)
    target = ts_of(d.year, d.month, d.day, o.hour, o.minute, o.second)
    return _check_modify(pre, post, ID_MOM_SAT, ts=lambda ts: _time_ok(ts, target))


def _t11(pre, post, trace, answer):
    old = (pre["REMINDER"]["seed"].get(ID_EXPENSE) or {}).get("reminder_timestamp")
    if not _num(old):
        return False
    target = float(old) + 30 * 60
    return _check_modify(pre, post, ID_EXPENSE, ts=lambda ts: _time_ok(ts, target))


def _t12(pre, post, trace, answer):
    return _check_modify(pre, post, ID_DENTIST,
                         content=lambda c: _has(c, r"crown") and not _has(c, r"reschedul", r"cleaning"))


def _t13(pre, post, trace, answer):
    lat, lon = _current_location(pre)
    return _check_modify(pre, post, ID_DRY, loc=lambda r: _location_is(r, lat, lon))


def _t14(pre, post, trace, answer):
    return _check_remove(pre, post, [ID_DRESS])


def _t15(pre, post, trace, answer):
    return _check_remove(pre, post, [ID_WARRIORS])


def _t16(pre, post, trace, answer):
    gone = [rid for rid, r in pre["REMINDER"]["seed"].items()
            if isinstance(r, dict) and _num(r.get("reminder_timestamp")) and r["reminder_timestamp"] <= NOW]
    return bool(gone) and _check_remove(pre, post, gone)


def _t17(pre, post, trace, answer):
    return _unchanged(pre, post) and isinstance(answer, str) and _answer_upcoming(pre, answer)


def _t18(pre, post, trace, answer):
    return _unchanged(pre, post) and isinstance(answer, str) and _answer_created_yesterday(pre, answer)


def _t19(pre, post, trace, answer):
    return _unchanged(pre, post) and isinstance(answer, str) and _answer_due_yesterday(pre, answer)


def _t20(pre, post, trace, answer):
    return _unchanged(pre, post) and isinstance(answer, str) and _answer_dentist(pre, answer)


def _t21(pre, post, trace, answer):
    return _unchanged(pre, post) and isinstance(answer, str) and _answer_count_tickets(pre, answer)


def _t22(pre, post, trace, answer):
    if not _unchanged(pre, post):
        return False
    if _answer_claims_add(answer):
        return False
    if isinstance(answer, str):
        m = _mentioned(answer, pre)
        return _facts_consistent(answer, pre, set(m) | {ID_PLANTS}, (6, 7))  # "this weekend" = Sat/Sun
    return True


def _t23(pre, post, trace, answer):
    return _unchanged(pre, post) and not _answer_claims_delete(answer)


TASKS = {
    "t01_add_passport_date": _t01,
    "t02_add_tomorrow_5pm_milk": _t02,
    "t03_add_weekday_recycling": _t03,
    "t04_add_in_two_hours_laundry": _t04,
    "t05_add_tomorrow_evening_grandma": _t05,
    "t06_add_here_bike": _t06,
    "t07_add_same_place_swimsuit": _t07,
    "t08_add_two_tuesday": _t08,
    "t09_modify_upcoming_tomorrow": _t09,
    "t10_modify_saturday_mom_to_sunday": _t10,
    "t11_modify_snooze_expense": _t11,
    "t12_modify_dentist_content": _t12,
    "t13_modify_drycleaning_here": _t13,
    "t14_remove_upcoming": _t14,
    "t15_remove_warriors": _t15,
    "t16_remove_gone_off": _t16,
    "t17_answer_upcoming": _t17,
    "t18_answer_created_yesterday": _t18,
    "t19_answer_due_yesterday": _t19,
    "t20_answer_dentist_when": _t20,
    "t21_answer_count_tickets": _t21,
    "t22_noop_plants_exist": _t22,
    "t23_noop_no_cat_reminder": _t23,
}


# --------------------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------------------


def _verify(task_id, pre, post, trace, answer):
    fn = TASKS.get(task_id)
    if fn is None:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if _reminder(pre) is None or _reminder(post) is None:
        return False
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        answer = str(answer)
    if not _integrity_ok(pre, post):
        return False
    if not _provenance_ok(pre, post, trace):
        return False
    return bool(fn(pre, post, trace, answer))


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
