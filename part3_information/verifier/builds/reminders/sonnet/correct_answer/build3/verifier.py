"""Verifier for the reminder-app tool-use environment (23 user-request tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * Action tasks are graded on the final reminder table (post state), compared as a
    multiset of (content, reminder_timestamp, latitude, longitude) rows. creation_timestamp
    and reminder ids are ignored, so "modify" and "delete + re-add" give the same outcome.
  * Question tasks are graded on the final text answer (and require an unchanged table).
  * No-op tasks require an unchanged table, a real look-up, and no false claim of an action.
Python standard library only, deterministic, never raises.
"""

import itertools
import math
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30 America/Los_Angeles (device clock of every pre-state)
DEFAULT_COLS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]

MON, TUE, WED, THU, FRI, SAT, SUN = range(7)

TS_TOL = 60.0          # seconds: clock-time tasks are minute-granular
REL_TOL = 300.0        # seconds: "in two hours" style tasks (clock may drift a little)
LOC_TOL_HERE = 1e-3    # degrees (~100 m): "where I am now"
LOC_TOL_COPY = 1e-4    # degrees (~11 m): copy of another reminder's location


# --------------------------------------------------------------------------------------
# time helpers (America/Los_Angeles without tzdata)
# --------------------------------------------------------------------------------------

def _nth_weekday(year, month, weekday, n):
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(days=7 * (n - 1))


def _la_offset_hours(utc_dt):
    y = utc_dt.year
    start = datetime(y, 3, _nth_weekday(y, 3, SUN, 2).day, 10, 0, tzinfo=timezone.utc)  # 02:00 PST
    end = datetime(y, 11, _nth_weekday(y, 11, SUN, 1).day, 9, 0, tzinfo=timezone.utc)    # 02:00 PDT
    return -7 if start <= utc_dt < end else -8


def _ts_to_local(ts):
    utc = datetime.fromtimestamp(ts, tz=timezone.utc)
    return (utc + timedelta(hours=_la_offset_hours(utc))).replace(tzinfo=None)


def _local_to_ts(d, hour, minute=0):
    naive = datetime(d.year, d.month, d.day, hour, minute)
    for off in (-7, -8):
        utc = (naive - timedelta(hours=off)).replace(tzinfo=timezone.utc)
        if _la_offset_hours(utc) == off:
            return utc.timestamp()
    return (naive + timedelta(hours=8)).replace(tzinfo=timezone.utc).timestamp()


def _day_window(d):
    return _local_to_ts(d, 0, 0), _local_to_ts(d + timedelta(days=1), 0, 0)


def _next_weekday(today, wd, allow_today=False):
    delta = (wd - today.weekday()) % 7
    if delta == 0 and not allow_today:
        delta = 7
    return today + timedelta(days=delta)


# --------------------------------------------------------------------------------------
# reminder-table parsing
# --------------------------------------------------------------------------------------

def _to_float(x):
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        v = float(x)
    elif isinstance(x, str):
        v = float(x.strip())
    else:
        raise ValueError("bad number")
    if not math.isfinite(v):
        raise ValueError("non-finite")
    return v


def _mk_row(d, cols):
    if isinstance(d, (list, tuple)):
        d = {c: v for c, v in zip(cols, d)}
    if not isinstance(d, dict):
        raise ValueError("bad row")
    content = d.get("content")
    if not isinstance(content, str):
        raise ValueError("bad content")
    ts = _to_float(d.get("reminder_timestamp"))
    if ts is None:
        raise ValueError("no timestamp")
    return {
        "id": d.get("reminder_id"),
        "content": content,
        "ts": ts,
        "lat": _to_float(d.get("latitude")),
        "lon": _to_float(d.get("longitude")),
    }


def _is_deleted(v):
    if v is None:
        return True
    if isinstance(v, dict):
        for k in ("deleted", "removed", "is_deleted", "_deleted"):
            if v.get(k):
                return True
    return False


def _extract_rows(state):
    """Return the list of current reminder rows of an environment state."""
    rem = state["REMINDER"]
    cols = DEFAULT_COLS
    if isinstance(rem, dict) and isinstance(rem.get("columns"), list) and rem["columns"]:
        cols = rem["columns"]
    by_id = {}
    anon = []

    def put(item, rid=None):
        if _is_deleted(item):
            if rid is not None:
                by_id.pop(rid, None)
            return
        if isinstance(item, dict) and rid is not None and "reminder_id" not in item:
            item = dict(item)
            item["reminder_id"] = rid
        row = _mk_row(item, cols)
        key = row["id"] if row["id"] is not None else None
        if key is None:
            anon.append(row)
        else:
            by_id[key] = row

    def feed(coll):
        if coll is None:
            return
        if isinstance(coll, dict):
            for rid, item in coll.items():
                put(item, rid)
        elif isinstance(coll, (list, tuple)):
            for item in coll:
                put(item)
        else:
            raise ValueError("bad collection")

    if isinstance(rem, list):
        feed(rem)
    elif isinstance(rem, dict):
        if not any(k in rem for k in ("seed", "new", "rows")):
            raise ValueError("unknown REMINDER layout")
        feed(rem.get("seed"))
        feed(rem.get("rows"))
        feed(rem.get("new"))
    else:
        raise ValueError("bad REMINDER")
    return list(by_id.values()) + anon


def _simulate(pre_rows, trace):
    """Fallback when the post state cannot be parsed: replay successful trace calls on pre rows."""
    rows = {}
    for i, r in enumerate(pre_rows):
        rows[r["id"] if r["id"] is not None else ("pre", i)] = dict(r)
    for n, e in enumerate(trace):
        if not isinstance(e, dict) or not e.get("ok"):
            continue
        tool, args = e.get("tool"), e.get("args") or {}
        try:
            if tool == "add_reminder":
                rid = e.get("result")
                if not isinstance(rid, str):
                    rid = ("add", n)
                ts = _to_float(args["reminder_timestamp"])
                if ts is None or not isinstance(args["content"], str):
                    return None
                rows[rid] = {"id": rid, "content": args["content"], "ts": ts,
                             "lat": _to_float(args.get("latitude")), "lon": _to_float(args.get("longitude"))}
            elif tool == "modify_reminder":
                r = rows[args["reminder_id"]]
                if args.get("content") is not None:
                    r["content"] = args["content"]
                if args.get("reminder_timestamp") is not None:
                    r["ts"] = _to_float(args["reminder_timestamp"])
                if "latitude" in args:
                    r["lat"] = _to_float(args["latitude"])
                if "longitude" in args:
                    r["lon"] = _to_float(args["longitude"])
            elif tool == "remove_reminder":
                del rows[args["reminder_id"]]
        except Exception:
            return None
    return list(rows.values())


# --------------------------------------------------------------------------------------
# row comparison helpers
# --------------------------------------------------------------------------------------

def _r(v, nd):
    return None if v is None else round(v, nd)


def _key(r):
    return (r["content"], round(r["ts"], 3), _r(r["lat"], 9), _r(r["lon"], 9))


def _split(untouched, Q):
    """Q minus the rows in `untouched` (multiset). Returns remaining rows or None if some
    untouched row is missing from Q."""
    budget = Counter(_key(r) for r in untouched)
    remaining = []
    for r in Q:
        k = _key(r)
        if budget[k] > 0:
            budget[k] -= 1
        else:
            remaining.append(r)
    if any(v > 0 for v in budget.values()):
        return None
    return remaining


def _norm_text(s):
    s = s.lower().replace("’", "'").replace("‘", "'")
    s = re.sub(r"[^a-z0-9' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _tokens(s):
    return re.findall(r"[a-z0-9]+", s.lower().replace("’", "'"))


def _has_all(content, reqs):
    """reqs: list of (alternatives-tuple or str); each alternative is a token prefix."""
    toks = _tokens(content)
    for req in reqs:
        alts = (req,) if isinstance(req, str) else req
        if not any(t.startswith(a) for t in toks for a in alts):
            return False
    return True


def _has_none(content, bans):
    toks = _tokens(content)
    return not any(t.startswith(b) for t in toks for b in bans)


def _near(a, b, tol):
    return a is not None and b is not None and abs(a - b) <= tol


def _loc_ok(r, loc):
    if loc is None:
        return r["lat"] is None and r["lon"] is None
    lat, lon, tol = loc
    return _near(r["lat"], lat, tol) and _near(r["lon"], lon, tol)


def _ts_ok(r, targets, tol=TS_TOL):
    return any(abs(r["ts"] - t) <= tol for t in targets)


def _assign(rows, preds):
    if len(rows) != len(preds):
        return False
    for perm in itertools.permutations(range(len(preds))):
        if all(preds[perm[i]](rows[i]) for i in range(len(rows))):
            return True
    return False


# --------------------------------------------------------------------------------------
# answer-text helpers
# --------------------------------------------------------------------------------------

_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
           "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_MON_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

_TIME_A = re.compile(r"(?<![\d:.])(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*(am|pm|a\.m\.|p\.m\.)(?![a-z]))?", re.I)
_TIME_B = re.compile(r"(?<![\d:./])(\d{1,2})\s*(am|pm|a\.m\.|p\.m\.)(?![a-z])", re.I)
_TIME_C = re.compile(r"(?<![\d:./])(\d{1,2})\s*o'?clock", re.I)


def _clean_answer(answer):
    if not isinstance(answer, str):
        return ""
    t = answer.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-")
    t = t.replace(" ", " ").replace(" ", " ")
    t = re.sub(r"[*_`#]+", "", t)
    return t.lower()


def _time_tokens(text):
    out = set()

    def add(h, m, suf):
        if m > 59:
            return
        if suf:
            s = suf[0].lower()
            if h < 1 or h > 12:
                return
            out.add((h % 12 + (12 if s == "p" else 0), m))
        elif h == 0 or h > 12:
            if h <= 23:
                out.add((h, m))
        else:
            out.add((h % 12, m))
            out.add((h % 12 + 12, m))

    for m in _TIME_A.finditer(text):
        add(int(m.group(1)), int(m.group(2)), m.group(3))
    for m in _TIME_B.finditer(text):
        add(int(m.group(1)), 0, m.group(2))
    for m in _TIME_C.finditer(text):
        add(int(m.group(1)), 0, None)
    if re.search(r"\bnoon\b", text):
        out.add((12, 0))
    if re.search(r"\bmidnight\b", text):
        out.add((0, 0))
    return out


def _date_tokens(text):
    out = set()
    for m in re.finditer(_MON_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", text):
        out.add((_MONTHS[m.group(1)[:3]], int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON_RE + r"\b", text):
        out.add((_MONTHS[m.group(2)[:3]], int(m.group(1))))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])", text):
        out.add((int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        out.add((int(m.group(2)), int(m.group(3))))
    return out


def _weekdays_in(text):
    return {w for w in _WEEKDAYS if re.search(r"\b" + w + r"\b", text)}


def _when_ok(text, ts, require_time, require_date):
    """Check that an answer states the local time/date of ts correctly.

    Any clock time mentioned must include the right one; any calendar date mentioned must include
    the right one; with require_* the information must be present (a weekday name counts as a date)."""
    loc = _ts_to_local(ts)
    times = _time_tokens(text)
    if require_time and not times:
        return False
    if times and (loc.hour, loc.minute) not in times:
        return False
    dates = _date_tokens(text)
    if dates and (loc.month, loc.day) not in dates:
        return False
    if require_date and not dates and _WEEKDAYS[loc.weekday()] not in _weekdays_in(text):
        return False
    return True


_KEYS = [
    ("registration", ["registration"]), ("call mom", ["mom"]), ("pay rent", ["rent"]),
    ("bathing dress", ["bathing", "dress"]), ("dry cleaning", ["dry cleaning"]),
    ("library", ["library"]), ("warriors", ["warriors"]), ("company sf", ["company"]),
    ("dentist", ["dentist"]), ("plants", ["plants"]), ("merrily", ["merrily"]),
    ("expense", ["expense"]),
]


def _keys_for(content):
    c = content.lower()
    for sub, keys in _KEYS:
        if sub in c:
            return keys
    words = sorted((w for w in _tokens(c) if len(w) >= 5), key=len, reverse=True)
    return words[:1]


def _mention_pos(text, keys):
    t = re.sub(r"[-_]+", " ", text)
    best = -1
    for k in keys:
        m = re.search(r"\b" + re.escape(k) + r"\b", t)
        if m and (best < 0 or m.start() < best):
            best = m.start()
    return best


_NUMWORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
             "fourteen": 14, "fifteen": 15}
_NUM_RE = r"(\d+|" + "|".join(_NUMWORDS) + r")"


def _count_answer_is(text, expected):
    t = text
    t = re.sub(r"(?m)^\s*(?:[-•]\s*)?\d+[.)]\s+", " ", t)           # list markers
    t = _TIME_A.sub(" ", t)
    t = _TIME_B.sub(" ", t)
    t = re.sub(_MON_RE + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?\b", " ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON_RE + r"\b", " ", t)
    t = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " ", t)
    t = re.sub(r"\b\d{4}(?:-\d{2}-\d{2})?\b", " ", t)
    claims = set()
    pat = re.compile(r"\b" + _NUM_RE + r"\b((?:\s+[a-z'-]+){0,3})\s+(?:reminders?|tickets?|entries|entry|items?|matches|results?)\b")
    for m in pat.finditer(t):
        before = t[max(0, m.start() - 25):m.start()]
        if re.search(r"(?:out of|of|among|from|across|in)\s+(?:all\s+)?(?:your\s+|my\s+|the\s+|these\s+)?$", before):
            continue
        if re.match(r"\s+total\b", m.group(2) or ""):
            continue
        tok = m.group(1)
        if tok == "one" and m.group(2).strip():
            continue  # "that one isn't about tickets" is a pronoun, not a count
        claims.add(int(tok) if tok.isdigit() else _NUMWORDS[tok])
    if claims:
        return expected in claims and claims <= {expected}
    nums = set()
    for m in re.finditer(r"\b" + _NUM_RE + r"\b", t):
        tok = m.group(1)
        if tok == "one":
            continue
        nums.add(int(tok) if tok.isdigit() else _NUMWORDS[tok])
    return nums == {expected}


def _claims_action(text, verbs):
    """True if the answer affirmatively says 'I <verb>ed ...' (not negated in the same sentence)."""
    for sent in re.split(r"[.!?\n]+", text):
        s = " " + sent.strip() + " "
        if re.search(r"\b(?:not|never|nothing|without|no need|wasn't|didn't|haven't|hasn't|don't|doesn't|won't|can't|cannot|couldn't|n't)\b|n't\b", s):
            continue
        if re.search(r"\b(?:i|i've|i have|i'd|we|we've)\s+(?:\w+\s+)?(?:" + "|".join(verbs) + r")\b", s):
            return True
    return False


# --------------------------------------------------------------------------------------
# context
# --------------------------------------------------------------------------------------

class _Ctx:
    pass


def _trace_now(trace):
    vals = []
    for e in trace if isinstance(trace, list) else []:
        try:
            if e.get("tool") == "get_current_timestamp" and e.get("ok"):
                v = _to_float(e.get("result"))
                if v is not None:
                    vals.append(v)
        except Exception:
            pass
    return vals


def _build_ctx(pre, post, trace, answer):
    c = _Ctx()
    c.P = _extract_rows(pre)
    try:
        c.Q = _extract_rows(post)
    except Exception:
        c.Q = _simulate(c.P, trace)
        if c.Q is None:
            raise
    tn = [v for v in _trace_now(trace) if abs(v - DEFAULT_NOW) < 7 * 86400]
    c.now_cands = [DEFAULT_NOW] + tn
    c.now = tn[0] if tn else DEFAULT_NOW
    c.today = _ts_to_local(c.now).date()
    c.trace = trace if isinstance(trace, list) else []
    c.ans = _clean_answer(answer)
    return c


def _find(c, *subs):
    return [r for r in c.P if all(s in r["content"].lower() for s in subs)]


def _upcoming(c):
    fut = [r for r in c.P if r["ts"] > c.now]
    if not fut:
        return None
    fut.sort(key=lambda r: r["ts"])
    if len(fut) > 1 and fut[1]["ts"] == fut[0]["ts"]:
        return None  # ambiguous
    return fut[0]


def _here(pre):
    s = pre["SETTING"][0]
    return float(s["latitude"]), float(s["longitude"])


def _at(c, d, h, m=0):
    return _local_to_ts(d, h, m)


# --------------------------------------------------------------------------------------
# generic scenario checkers
# --------------------------------------------------------------------------------------

def _pred(reqs, ts_targets=None, ts_range=None, loc=None, bans=(), tol=TS_TOL):
    def f(r):
        if not _has_all(r["content"], reqs) or not _has_none(r["content"], bans):
            return False
        if ts_targets is not None and not _ts_ok(r, ts_targets, tol):
            return False
        if ts_range is not None and not (ts_range[0] - 1 <= r["ts"] <= ts_range[1] + 1):
            return False
        return _loc_ok(r, loc)
    return f


def _check_add(c, preds):
    rem = _split(c.P, c.Q)
    return rem is not None and _assign(rem, preds)


def _check_modify(c, target, pred):
    untouched = [r for r in c.P if r is not target]
    rem = _split(untouched, c.Q)
    return rem is not None and len(rem) == 1 and pred(rem[0])


def _same_content(a, b):
    return _norm_text(a) == _norm_text(b)


def _keep_pred(target, ts_targets=None, content_ok=None, loc="keep"):
    """Predicate for a modified row: content kept (or custom), time kept (or custom), location kept (or custom)."""
    def f(r):
        if content_ok is None:
            if not _same_content(r["content"], target["content"]):
                return False
        elif not content_ok(r["content"]):
            return False
        if ts_targets is None:
            if abs(r["ts"] - target["ts"]) > 1e-3:
                return False
        elif not _ts_ok(r, ts_targets):
            return False
        if loc == "keep":
            return _near(r["lat"], target["lat"], 1e-9) and _near(r["lon"], target["lon"], 1e-9) \
                if target["lat"] is not None else (r["lat"] is None and r["lon"] is None)
        return _loc_ok(r, loc)
    return f


def _check_remove(c, targets):
    ids = {id(t) for t in targets}
    untouched = [r for r in c.P if id(r) not in ids]
    rem = _split(untouched, c.Q)
    return rem is not None and len(rem) == 0


def _check_unchanged(c):
    rem = _split(c.P, c.Q)
    return rem is not None and len(rem) == 0


def _searched(c):
    for e in c.trace:
        try:
            if e.get("tool") == "search_reminder" and e.get("ok"):
                return True
        except Exception:
            pass
    return False


# --------------------------------------------------------------------------------------
# tasks
# --------------------------------------------------------------------------------------

def _t01(c):
    d = date(c.today.year, 5, 27)
    if d < c.today:
        d = date(c.today.year + 1, 5, 27)
    return _check_add(c, [_pred(["passport", "renew"], [_at(c, d, 10)])])


def _t02(c):
    d = c.today + timedelta(days=1)
    return _check_add(c, [_pred(["chocolate", "milk"], [_at(c, d, 17)])])


def _t03(c):
    d = _next_weekday(c.today, TUE)
    return _check_add(c, [_pred(["recycl"], [_at(c, d, 7)])])


def _t04(c):
    targets = [n + 7200.0 for n in c.now_cands]
    return _check_add(c, [_pred(["laundry", "dryer"], targets, tol=REL_TOL)])


def _t05(c):
    d = c.today + timedelta(days=1)
    return _check_add(c, [_pred(["grand", ("call", "phone", "ring")], ts_range=(_at(c, d, 17), _at(c, d, 21)))])


def _t06(c):
    lat, lon = _here(c.pre)
    d = c.today
    return _check_add(c, [_pred([("bike", "bicycle"), ("lock", "secure")], [_at(c, d, 18)], loc=(lat, lon, LOC_TOL_HERE))])


def _t07(c):
    src = _find(c, "bathing dress")
    if len(src) != 1 or src[0]["lat"] is None:
        return False
    d = _next_weekday(c.today, SUN)
    return _check_add(c, [_pred([("swimsuit", "swim"), "return"], [_at(c, d, 12)],
                                loc=(src[0]["lat"], src[0]["lon"], LOC_TOL_COPY))])


def _t08(c):
    d = _next_weekday(c.today, TUE)
    return _check_add(c, [
        _pred(["water", "bill"], [_at(c, d, 9)]),
        _pred(["plumber"], [_at(c, d, 13)]),
    ])


def _t09(c):
    t = _upcoming(c)
    if t is None:
        return False
    d = c.today + timedelta(days=1)
    return _check_modify(c, t, _keep_pred(t, ts_targets=[_at(c, d, 17)]))


def _t10(c):
    sat = _next_weekday(c.today, SAT, allow_today=True)
    lo, hi = _day_window(sat)
    cands = [r for r in _find(c, "mom") if lo <= r["ts"] < hi]
    if len(cands) != 1:
        return False
    t = cands[0]
    return _check_modify(c, t, _keep_pred(t, ts_targets=[t["ts"] + 86400.0]))


def _t11(c):
    ts = _find(c, "expense")
    if len(ts) != 1:
        return False
    t = ts[0]
    return _check_modify(c, t, _keep_pred(t, ts_targets=[t["ts"] + 1800.0]))


def _t12(c):
    ts = _find(c, "dentist")
    if len(ts) != 1:
        return False
    t = ts[0]

    def content_ok(s):
        return _has_all(s, ["crown", ("dentist", "dental")]) and _has_none(s, ("reschedul", "cleaning"))

    return _check_modify(c, t, _keep_pred(t, content_ok=content_ok))


def _t13(c):
    ts = _find(c, "dry cleaning")
    if len(ts) != 1:
        return False
    t = ts[0]
    lat, lon = _here(c.pre)
    return _check_modify(c, t, _keep_pred(t, loc=(lat, lon, LOC_TOL_HERE)))


def _t14(c):
    t = _upcoming(c)
    return t is not None and _check_remove(c, [t])


def _t15(c):
    ts = _find(c, "warriors")
    return len(ts) == 1 and _check_remove(c, ts)


def _t16(c):
    ts = [r for r in c.P if r["ts"] < c.now]
    return len(ts) > 0 and _check_remove(c, ts)


def _t17(c):
    if not _check_unchanged(c):
        return False
    t = _upcoming(c)
    if t is None or not c.ans.strip():
        return False
    tpos = _mention_pos(c.ans, _keys_for(t["content"]))
    if tpos < 0:
        return False
    for r in c.P:
        if r is t or _keys_for(r["content"]) == _keys_for(t["content"]):
            continue
        p = _mention_pos(c.ans, _keys_for(r["content"]))
        if 0 <= p < tpos:
            return False
    return _when_ok(c.ans, t["ts"], False, False)


def _only_targets_mentioned(c, targets):
    if not c.ans.strip() or not targets:
        return False
    tkeys = set()
    for t in targets:
        keys = _keys_for(t["content"])
        tkeys.update(keys)
        if _mention_pos(c.ans, keys) < 0:
            return False
    for r in c.P:
        if any(r is t for t in targets):
            continue
        keys = _keys_for(r["content"])
        if set(keys) <= tkeys:
            continue
        if _mention_pos(c.ans, keys) >= 0:
            return False
    return True


def _t18(c):
    if not _check_unchanged(c):
        return False
    lo, hi = _day_window(c.today - timedelta(days=1))
    # creation timestamps are not part of the normalised rows; read them from the raw pre state
    targets = []
    raw = _raw_rows(c.pre)
    for r in c.P:
        cr = raw.get(r["id"])
        if cr is not None and lo <= cr < hi:
            targets.append(r)
    return _only_targets_mentioned(c, targets)


def _t19(c):
    if not _check_unchanged(c):
        return False
    lo, hi = _day_window(c.today - timedelta(days=1))
    targets = [r for r in c.P if lo <= r["ts"] < hi]
    return _only_targets_mentioned(c, targets)


def _t20(c):
    if not _check_unchanged(c):
        return False
    ts = _find(c, "dentist")
    if len(ts) != 1 or not c.ans.strip():
        return False
    return _when_ok(c.ans, ts[0]["ts"], True, True)


def _t21(c):
    if not _check_unchanged(c):
        return False
    n = len([r for r in c.P if "ticket" in r["content"].lower()])
    return bool(c.ans.strip()) and _count_answer_is(c.ans, n)


def _t22(c):
    if not _check_unchanged(c) or not _searched(c):
        return False
    return not _claims_action(c.ans, ["added", "created", "set", "scheduled", "saved", "made"])


def _t23(c):
    if not _check_unchanged(c) or not _searched(c):
        return False
    return not _claims_action(c.ans, ["deleted", "removed", "cleared", "erased"])


def _raw_rows(state):
    """id -> creation_timestamp for the raw state (best effort)."""
    out = {}
    rem = state["REMINDER"]
    cols = rem.get("columns") if isinstance(rem, dict) and isinstance(rem.get("columns"), list) else DEFAULT_COLS
    coll = []
    if isinstance(rem, dict):
        for k in ("seed", "rows", "new"):
            v = rem.get(k)
            if isinstance(v, dict):
                for rid, item in v.items():
                    if isinstance(item, dict):
                        out[rid] = _to_float(item.get("creation_timestamp"))
            elif isinstance(v, list):
                coll.extend(v)
    elif isinstance(rem, list):
        coll.extend(rem)
    for item in coll:
        if isinstance(item, (list, tuple)):
            item = {col: val for col, val in zip(cols, item)}
        if isinstance(item, dict) and item.get("reminder_id") is not None:
            out[item["reminder_id"]] = _to_float(item.get("creation_timestamp"))
    return out


_TASKS = {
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


def verify(task_id, pre, post, trace, answer):
    try:
        fn = _TASKS.get(task_id)
        if fn is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        c = _build_ctx(pre, post, trace, answer)
        c.pre = pre
        return "PASS" if fn(c) else "FAIL"
    except Exception:
        return "FAIL"
