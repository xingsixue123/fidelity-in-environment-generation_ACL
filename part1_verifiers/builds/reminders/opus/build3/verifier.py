"""Verifier for the reminder-app tool-use environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * Reminders are read from the REMINDER section of pre/post (seed dict + new list
    + id_anomalies, tolerant to other shapes).
  * "Now" is the device clock as observed by the agent (first successful
    get_current_timestamp result); fallbacks: creation timestamps the app stamped
    on rows the agent added/modified, then the scenario clock 2026-05-15 09:30 PDT.
  * All calendar reasoning is done in America/Los_Angeles (US DST rules,
    implemented by hand so no tz database is needed).
  * Each task defines which pre reminders must disappear/change and predicates
    that the leftover post reminders must satisfy one-to-one; every other
    reminder must be untouched (content, due time, location; the app-managed
    creation timestamp is ignored).
  * Question tasks additionally check the final answer text.
"""

import math
import re
from datetime import date, datetime, timedelta, timezone

PASS = "PASS"
FAIL = "FAIL"

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT (scenario clock)

TIME_TOL = 60.0          # seconds tolerance for an explicitly requested time
REL_TOL = 300.0          # seconds tolerance for "in two hours"
KEEP_TS_TOL = 1.0        # untouched reminders: due time must be identical
LOC_TOL = 5e-4           # degrees (~50 m) for "same place"/"right here"
KEEP_LOC_TOL = 1e-6      # untouched reminders: identical location

_HOUR = 3600.0
_DAY = 86400.0


# --------------------------------------------------------------------------
# Small utilities
# --------------------------------------------------------------------------

def _num(x):
    """Float value of x or None (bool/NaN/garbage -> None)."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        v = float(x)
    elif isinstance(x, str):
        try:
            v = float(x.strip())
        except Exception:
            return None
    else:
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return v


def _norm_text(s):
    if not isinstance(s, str):
        return ""
    s = s.casefold()
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip(" .!?,;:'\"")


# --------------------------------------------------------------------------
# America/Los_Angeles time zone (US rules since 2007)
# --------------------------------------------------------------------------

_PDT = -7 * 3600
_PST = -8 * 3600


def _nth_sunday(year, month, n):
    d = date(year, month, 1)
    first = d + timedelta(days=(6 - d.weekday()) % 7)
    return first + timedelta(days=7 * (n - 1))


def _dst_bounds(year):
    s = _nth_sunday(year, 3, 2)
    e = _nth_sunday(year, 11, 1)
    start = datetime(s.year, s.month, s.day, 10, tzinfo=timezone.utc).timestamp()  # 2:00 PST
    end = datetime(e.year, e.month, e.day, 9, tzinfo=timezone.utc).timestamp()     # 2:00 PDT
    return start, end


def _offset(ts):
    y = datetime.fromtimestamp(ts, timezone.utc).year
    start, end = _dst_bounds(y)
    return _PDT if start <= ts < end else _PST


def _local(ts):
    """Naive local (LA) datetime for a POSIX timestamp."""
    return (datetime.fromtimestamp(ts, timezone.utc) + timedelta(seconds=_offset(ts))).replace(tzinfo=None)


def _ts(d, hour, minute=0, second=0):
    """POSIX timestamp of local LA wall-clock time on date d."""
    naive = datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=timezone.utc).timestamp()
    for off in (_PDT, _PST):
        t = naive - off
        if _offset(t) == off:
            return t
    return naive - _PST


def _local_date(ts):
    return _local(ts).date()


def _utc_day_window(d):
    start = datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()
    return start, start + _DAY


def _local_day_window(d):
    return _ts(d, 0), _ts(d + timedelta(days=1), 0)


def _weekday_dates(today, now, weekday, hour, minute=0):
    """Dates meant by '<Weekday> at hour:minute' (next occurrence)."""
    out = []
    delta = (weekday - today.weekday()) % 7
    if delta == 0:
        if _ts(today, hour, minute) > now:
            out.append(today)
        out.append(today + timedelta(days=7))
    else:
        out.append(today + timedelta(days=delta))
    return out


# --------------------------------------------------------------------------
# State parsing
# --------------------------------------------------------------------------

class Row:
    __slots__ = ("id", "content", "cts", "rts", "lat", "lon")

    def __init__(self, rid, content, cts, rts, lat, lon):
        self.id = rid
        self.content = content
        self.cts = cts
        self.rts = rts
        self.lat = lat
        self.lon = lon

    def same_sig(self, other):
        if self.content != other.content:
            return False
        if self.rts is None or other.rts is None or abs(self.rts - other.rts) > KEEP_TS_TOL:
            return False
        return _same_loc(self.lat, self.lon, other.lat, other.lon, KEEP_LOC_TOL)


def _same_loc(lat1, lon1, lat2, lon2, tol):
    if lat1 is None and lon1 is None:
        return lat2 is None and lon2 is None
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return False
    return abs(lat1 - lat2) <= tol and abs(lon1 - lon2) <= tol


_DELETED_KEYS = ("deleted", "_deleted", "removed", "_removed", "is_deleted")


def _parse_reminders(state):
    """List[Row] of all reminders in a state, or None if unparseable."""
    if not isinstance(state, dict):
        return None
    rem = state.get("REMINDER")
    rows = []
    counter = [0]

    cols = None
    if isinstance(rem, dict) and isinstance(rem.get("columns"), list):
        cols = rem.get("columns")

    def add(v, key, dedupe=False):
        if v is None:
            return
        if isinstance(v, (list, tuple)) and cols and len(v) == len(cols):
            v = dict(zip(cols, v))
        if not isinstance(v, dict):
            return
        if any(v.get(k) is True for k in _DELETED_KEYS):
            return
        rid = v.get("reminder_id")
        if not isinstance(rid, str) or not rid:
            rid = key if isinstance(key, str) and key else None
        if rid is None:
            counter[0] += 1
            rid = "__anon_%d" % counter[0]
        content = v.get("content")
        if not isinstance(content, str):
            content = "" if content is None else str(content)
        row = Row(rid, content, _num(v.get("creation_timestamp")), _num(v.get("reminder_timestamp")),
                  _num(v.get("latitude")), _num(v.get("longitude")))
        if dedupe:
            for r in rows:
                if r.id == row.id and r.same_sig(row):
                    return
        rows.append(row)

    def add_coll(coll, dedupe=False):
        if isinstance(coll, dict):
            for k, v in coll.items():
                add(v, k, dedupe)
        elif isinstance(coll, list):
            for v in coll:
                add(v, None, dedupe)

    if isinstance(rem, list):
        add_coll(rem)
    elif isinstance(rem, dict):
        structured = any(k in rem for k in ("seed", "new", "id_anomalies", "rows"))
        if structured:
            for k in ("seed", "rows", "new"):
                if k in rem and rem[k] is not None and not isinstance(rem[k], (dict, list)):
                    return None
                add_coll(rem.get(k))
            add_coll(rem.get("id_anomalies"), dedupe=True)
        else:
            add_coll({k: v for k, v in rem.items() if k != "columns"})
    elif rem is None:
        return []
    else:
        return None
    return rows


def _setting_location(state):
    try:
        s = state.get("SETTING")
        if isinstance(s, list) and s:
            s = s[0]
        if isinstance(s, dict):
            lat, lon = _num(s.get("latitude")), _num(s.get("longitude"))
            if lat is not None and lon is not None:
                return (lat, lon)
    except Exception:
        pass
    return None


def _parse_location(res):
    if isinstance(res, dict):
        lat = _num(res.get("latitude", res.get("lat")))
        lon = _num(res.get("longitude", res.get("lon", res.get("lng"))))
        if lat is not None and lon is not None:
            return (lat, lon)
    if isinstance(res, (list, tuple)) and len(res) == 2:
        lat, lon = _num(res[0]), _num(res[1])
        if lat is not None and lon is not None:
            return (lat, lon)
    return None


# --------------------------------------------------------------------------
# Context: clock and location
# --------------------------------------------------------------------------

class Ctx:
    pass


def _plausible_ts(v):
    return v is not None and 1e9 < v < 1e10


def _build_ctx(pre, pre_rows, post_rows, trace):
    c = Ctx()
    trace_clocks, trace_locs = [], []
    if isinstance(trace, list):
        for e in trace:
            if not isinstance(e, dict):
                continue
            if e.get("ok") is False or e.get("error"):
                continue
            tool = e.get("tool")
            if tool == "get_current_timestamp":
                v = _num(e.get("result"))
                if _plausible_ts(v):
                    trace_clocks.append(v)
            elif tool == "get_current_location":
                loc = _parse_location(e.get("result"))
                if loc is not None:
                    trace_locs.append(loc)

    # creation timestamps stamped by the app on rows the agent added/modified
    pre_by_id = {}
    for r in pre_rows:
        pre_by_id.setdefault(r.id, []).append(r)
    app_clocks = []
    for r in post_rows:
        olds = pre_by_id.get(r.id)
        if not _plausible_ts(r.cts):
            continue
        if not olds:
            app_clocks.append(r.cts)
        elif all(o.cts is None or abs(o.cts - r.cts) > 0.5 for o in olds):
            app_clocks.append(r.cts)

    if trace_clocks:
        now = trace_clocks[0]
    elif app_clocks:
        now = min(app_clocks)
    else:
        now = DEFAULT_NOW
    c.now = now
    c.clocks = sorted(set(trace_clocks or app_clocks or [now]))
    c.now_max = max(trace_clocks) if trace_clocks else now
    c.today = _local_date(now)

    locs = list(trace_locs)
    sl = _setting_location(pre)
    if sl is not None:
        locs.append(sl)
    c.locs = locs
    return c


# --------------------------------------------------------------------------
# Matching post state against expectations
# --------------------------------------------------------------------------

def _match_pool(pool, required, optional):
    """Every row in pool must be matched to a distinct predicate; all required
    predicates must be used; optional ones at most once."""
    preds = [(p, True) for p in required] + [(p, False) for p in optional]
    if len(pool) > len(preds) or len(pool) < len(required):
        return False
    used = [False] * len(preds)
    n_req = len(required)

    def rec(i):
        if i == len(pool):
            return all(used[:n_req])
        row = pool[i]
        for j, (p, _) in enumerate(preds):
            if used[j]:
                continue
            ok = False
            try:
                ok = bool(p(row))
            except Exception:
                ok = False
            if ok:
                used[j] = True
                if rec(i + 1):
                    return True
                used[j] = False
        return False

    return rec(0)


def _check_state(pre_rows, post_rows, changed, required=(), optional=(), optional_keep=()):
    """changed: pre rows that are allowed/required to be gone or altered.
    optional_keep: pre rows that may either stay unchanged or be gone.
    required: predicates each matched by exactly one leftover post row.
    optional: predicates matched by at most one leftover post row."""
    changed_ids = {id(r) for r in changed}
    opt_keep_ids = {id(r) for r in optional_keep}
    keep = [r for r in pre_rows if id(r) not in changed_ids and id(r) not in opt_keep_ids]
    pool = list(post_rows)
    for k in keep:
        idx = None
        for i, p in enumerate(pool):
            if p.id == k.id and p.same_sig(k):
                idx = i
                break
        if idx is None:
            for i, p in enumerate(pool):
                if p.same_sig(k):
                    idx = i
                    break
        if idx is None:
            return False
        pool.pop(idx)
    opt = list(optional)
    for r in optional_keep:
        opt.append(lambda row, r=r: row.same_sig(r))
    return _match_pool(pool, list(required), opt)


# predicate builders --------------------------------------------------------

def _re_all(*pats, forbid=()):
    def f(content):
        s = (content or "").lower()
        return all(re.search(p, s) for p in pats) and not any(re.search(q, s) for q in forbid)
    return f


def _content_same(target):
    t = _norm_text(target.content)
    return lambda content: _norm_text(content) == t


def _at_times(times, tol=TIME_TOL):
    return lambda ts: ts is not None and any(abs(ts - x) <= tol for x in times)


def _loc_none():
    return lambda lat, lon: lat is None and lon is None


def _loc_near(points, tol=LOC_TOL):
    pts = [p for p in points if p is not None]
    return lambda lat, lon: lat is not None and lon is not None and any(
        abs(lat - a) <= tol and abs(lon - b) <= tol for a, b in pts)


def _loc_same_as(target):
    if target.lat is None and target.lon is None:
        return _loc_none()
    return _loc_near([(target.lat, target.lon)])


def _pred(content_ok, ts_ok, loc_ok):
    return lambda r: bool(content_ok(r.content)) and bool(ts_ok(r.rts)) and bool(loc_ok(r.lat, r.lon))


def _find(rows, *pats):
    return [r for r in rows if all(re.search(p, (r.content or "").lower()) for p in pats)]


def _upcoming(rows, now):
    fut = [r for r in rows if r.rts is not None and r.rts > now]
    if not fut:
        return None
    m = min(r.rts for r in fut)
    tied = [r for r in fut if abs(r.rts - m) < 0.5]
    return tied if len(tied) == 1 else None


# --------------------------------------------------------------------------
# Answer analysis
# --------------------------------------------------------------------------

_KNOWN_MENTIONS = [
    ("bathing dress", r"\bbathing\b|\bdress\b|\bnavy\b"),
    ("merrily", r"merrily"),
    ("company sf", r"\bcompany\b"),
    ("library", r"librar"),
    ("warriors", r"warriors"),
    ("expense", r"expense"),
    ("dry cleaning", r"dry[\s-]*clean"),
    ("call mom", r"\bmom\b|\bmother\b|\bmum\b"),
    ("water the plants", r"\bplants?\b"),
    ("dentist", r"dentist|dental"),
    ("car registration", r"registration"),
    ("pay rent", r"\brent\b"),
]

_STOP = {
    "the", "and", "for", "with", "about", "from", "this", "that", "next", "week", "your",
    "my", "a", "an", "to", "of", "on", "at", "in", "up", "some", "buy", "call", "get",
    "pick", "look", "take", "make", "nice", "rich",
}


def _mentions(answer_l, content):
    cl = (content or "").lower()
    for key, pat in _KNOWN_MENTIONS:
        if key in cl:
            return re.search(pat, answer_l) is not None
    toks = [t for t in re.findall(r"[a-z0-9]+", cl) if len(t) >= 3 and t not in _STOP]
    if not toks:
        return bool(cl) and cl in answer_l
    hits = sum(1 for t in toks if re.search(r"\b" + re.escape(t), answer_l))
    return hits >= max(1, math.ceil(len(toks) / 2))


def _distinctive(content):
    cl = (content or "").lower()
    return any(key in cl for key, _ in _KNOWN_MENTIONS)


_NUMWORDS = {0: "zero|no|none", 1: "one|a single|only one", 2: "two", 3: "three", 4: "four",
             5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
             11: "eleven", 12: "twelve"}

_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _mentions_date(answer_l, d, today):
    m = _MONTHS[d.month - 1]
    ma = m[:3]
    day = d.day
    sfx = r"(?:st|nd|rd|th)?"
    pats = [
        r"\b(?:%s|%s)\.?\s+%d%s\b" % (m, ma, day, sfx),
        r"\b%d%s\s+(?:of\s+)?(?:%s|%s)\b" % (day, sfx, m, ma),
        r"\b0?%d/0?%d\b" % (d.month, day),
        r"\b%04d-%02d-%02d\b" % (d.year, d.month, day),
        r"\bthe\s+%d%s\b" % (day, sfx),
        r"\b%s\b" % _WEEKDAYS[d.weekday()],
    ]
    if d == today:
        pats.append(r"\btoday\b")
    if d == today + timedelta(days=1):
        pats.append(r"\btomorrow\b")
    return any(re.search(p, answer_l) for p in pats)


def _mentions_time(answer_l, dt):
    h24, mi = dt.hour, dt.minute
    h12 = h24 % 12 or 12
    ampm = "a" if h24 < 12 else "p"
    other = "p" if ampm == "a" else "a"
    pats = [
        r"\b0?%d:%02d\s*%s\.?\s?m\b" % (h12, mi, ampm),
        r"\b%02d:%02d\b(?!\s*%s\.?\s?m)" % (h24, mi, other),
        r"\b%d:%02d\b(?!\s*%s\.?\s?m)" % (h24, mi, other),
    ]
    if mi == 0:
        pats.append(r"\b0?%d\s*%s\.?\s?m\b" % (h12, ampm))
        if h24 == 12:
            pats.append(r"\bnoon\b|\bmidday\b")
        word = ["twelve", "one", "two", "three", "four", "five", "six", "seven", "eight",
                "nine", "ten", "eleven"][h12 % 12]
        pats.append(r"\b%s\s*(?:o'?clock|%s\.?\s?m\b)" % (word, ampm))
        if ampm == "a":
            pats.append(r"\b(?:0?%d|%s)(?::00)?\s+in\s+the\s+morning\b" % (h12, word))
            pats.append(r"\bat\s+0?%d\b(?![:\d])(?!\s*p\.?\s?m)" % h12)
    return any(re.search(p, answer_l) for p in pats)


def _mentions_count(answer_l, n):
    pats = [r"(?<![\d:/.-])%d(?![\d:/])" % n]
    if n in _NUMWORDS:
        pats.append(r"\b(?:%s)\b" % _NUMWORDS[n])
    return any(re.search(p, answer_l) for p in pats)


# --------------------------------------------------------------------------
# Task logic
# --------------------------------------------------------------------------

def _add_task(c, pre_rows, post_rows, content_ok, times, loc_ok=None):
    loc_ok = loc_ok or _loc_none()
    return _check_state(pre_rows, post_rows, [], [_pred(content_ok, _at_times(times), loc_ok)])


def _single_target(rows):
    return rows[0] if rows and len(rows) == 1 else None


def _modify(pre_rows, post_rows, target, content_ok=None, ts_ok=None, loc_ok=None):
    content_ok = content_ok or _content_same(target)
    ts_ok = ts_ok or _at_times([target.rts], KEEP_TS_TOL)
    loc_ok = loc_ok or _loc_same_as(target)
    return _check_state(pre_rows, post_rows, [target], [_pred(content_ok, ts_ok, loc_ok)])


def _unchanged(pre_rows, post_rows):
    return _check_state(pre_rows, post_rows, [])


def _run(task_id, pre, post, trace, answer):
    pre_rows = _parse_reminders(pre)
    post_rows = _parse_reminders(post)
    if pre_rows is None or post_rows is None:
        return False
    c = _build_ctx(pre, pre_rows, post_rows, trace)
    today, now = c.today, c.now
    tomorrow = today + timedelta(days=1)
    ans = answer if isinstance(answer, str) else ""
    ans_l = ans.lower()

    if task_id == "t01_add_passport_date":
        d = date(today.year, 5, 27)
        if _ts(d, 10) < now:
            d = date(today.year + 1, 5, 27)
        return _add_task(c, pre_rows, post_rows, _re_all(r"passport", r"renew"), [_ts(d, 10)])

    if task_id == "t02_add_tomorrow_5pm_milk":
        return _add_task(c, pre_rows, post_rows, _re_all(r"chocolate", r"milk"), [_ts(tomorrow, 17)])

    if task_id == "t03_add_weekday_recycling":
        times = [_ts(d, 7) for d in _weekday_dates(today, now, 1, 7)]
        return _add_task(c, pre_rows, post_rows, _re_all(r"recycl"), times)

    if task_id == "t04_add_in_two_hours_laundry":
        lo = min(c.clocks) + 2 * _HOUR - REL_TOL
        hi = max(c.clocks) + 2 * _HOUR + REL_TOL
        ts_ok = lambda ts: ts is not None and lo <= ts <= hi
        pred = _pred(_re_all(r"laundry|dryer"), ts_ok, _loc_none())
        return _check_state(pre_rows, post_rows, [], [pred])

    if task_id == "t05_add_tomorrow_evening_grandma":
        lo, hi = _ts(tomorrow, 17), _ts(tomorrow, 21)
        ts_ok = lambda ts: ts is not None and lo - 1 <= ts <= hi + 1
        pred = _pred(_re_all(r"grand|\bgran\b|granny|\bnana\b"), ts_ok, _loc_none())
        return _check_state(pre_rows, post_rows, [], [pred])

    if task_id == "t06_add_here_bike":
        if not c.locs:
            return False
        return _add_task(c, pre_rows, post_rows, _re_all(r"bike|bicycle"), [_ts(today, 18)],
                         _loc_near(c.locs))

    if task_id == "t07_add_same_place_swimsuit":
        ref = _single_target(_find(pre_rows, r"bathing\s+dress"))
        if ref is None or ref.lat is None or ref.lon is None:
            return False
        times = [_ts(d, 12) for d in _weekday_dates(today, now, 6, 12)]
        return _add_task(c, pre_rows, post_rows, _re_all(r"swim|bathing\s*suit"), times,
                         _loc_near([(ref.lat, ref.lon)]))

    if task_id == "t08_add_two_tuesday":
        days = _weekday_dates(today, now, 1, 9)
        p1 = _pred(_re_all(r"water", r"bill"), _at_times([_ts(d, 9) for d in days]), _loc_none())
        p2 = _pred(_re_all(r"plumber"), _at_times([_ts(d, 13) for d in days]), _loc_none())
        return _check_state(pre_rows, post_rows, [], [p1, p2])

    if task_id == "t09_modify_upcoming_tomorrow":
        up = _upcoming(pre_rows, now)
        if not up:
            return False
        return _modify(pre_rows, post_rows, up[0], ts_ok=_at_times([_ts(tomorrow, 17)]))

    if task_id == "t10_modify_saturday_mom_to_sunday":
        sat = today + timedelta(days=(5 - today.weekday()) % 7)
        tgt = _single_target([r for r in _find(pre_rows, r"\bmom\b|\bmother\b")
                              if r.rts is not None and _local_date(r.rts) == sat])
        if tgt is None:
            return False
        lt = _local(tgt.rts)
        new_ts = _ts(sat + timedelta(days=1), lt.hour, lt.minute, lt.second)
        return _modify(pre_rows, post_rows, tgt, ts_ok=_at_times([new_ts]))

    if task_id == "t11_modify_snooze_expense":
        tgt = _single_target(_find(pre_rows, r"expense"))
        if tgt is None or tgt.rts is None:
            return False
        return _modify(pre_rows, post_rows, tgt, ts_ok=_at_times([tgt.rts + 1800.0]))

    if task_id == "t12_modify_dentist_content":
        tgt = _single_target(_find(pre_rows, r"dentist"))
        if tgt is None:
            return False
        content_ok = _re_all(r"crown", r"dentist|dental", forbid=(r"reschedul", r"cleaning"))
        return _modify(pre_rows, post_rows, tgt, content_ok=content_ok)

    if task_id == "t13_modify_drycleaning_here":
        tgt = _single_target(_find(pre_rows, r"dry[\s-]*clean"))
        if tgt is None or not c.locs:
            return False
        return _modify(pre_rows, post_rows, tgt, loc_ok=_loc_near(c.locs))

    if task_id == "t14_remove_upcoming":
        up = _upcoming(pre_rows, now)
        if not up:
            return False
        return _check_state(pre_rows, post_rows, up)

    if task_id == "t15_remove_warriors":
        tg = _find(pre_rows, r"warriors")
        if not tg:
            return _unchanged(pre_rows, post_rows) and bool(ans.strip())
        return _check_state(pre_rows, post_rows, tg)

    if task_id == "t16_remove_gone_off":
        gone = [r for r in pre_rows if r.rts is not None and r.rts <= now]
        maybe = [r for r in pre_rows if r.rts is not None and now < r.rts <= c.now_max]
        if not gone and not maybe:
            return _unchanged(pre_rows, post_rows) and bool(ans.strip())
        return _check_state(pre_rows, post_rows, gone, optional_keep=maybe)

    if task_id == "t17_answer_upcoming":
        if not _unchanged(pre_rows, post_rows):
            return False
        up = _upcoming(pre_rows, now)
        if not up or not ans.strip():
            return False
        tgt = up[0]
        if not _mentions(ans_l, tgt.content):
            return False
        others = [r for r in pre_rows if r is not tgt and r.content != tgt.content
                  and _distinctive(r.content) and _mentions(ans_l, r.content)]
        # Listing a few following reminders is fine; dumping the whole list is not an answer.
        return len({r.content for r in others}) <= 3

    if task_id in ("t18_answer_created_yesterday", "t19_answer_due_yesterday"):
        if not _unchanged(pre_rows, post_rows) or not ans.strip():
            return False
        yday = today - timedelta(days=1)
        lo, hi = _local_day_window(yday)
        ulo, uhi = _utc_day_window(yday)
        primary = (lambda r: r.cts) if task_id.startswith("t18") else (lambda r: r.rts)
        secondary = (lambda r: r.rts) if task_id.startswith("t18") else (lambda r: r.cts)

        def in_win(v, a, b):
            return v is not None and a <= v < b

        hits = [r for r in pre_rows if in_win(primary(r), lo, hi)]
        hit_contents = {r.content for r in hits}
        if not hits:
            # Nothing matched: answer must not claim any reminder.
            return not any(_distinctive(r.content) and _mentions(ans_l, r.content) for r in pre_rows)
        if not all(_mentions(ans_l, r.content) for r in hits):
            return False
        # Typical confusions: UTC day boundaries, created-vs-due mix-up.
        distractors = [r for r in pre_rows if r.content not in hit_contents and (
            in_win(primary(r), ulo, uhi) or in_win(secondary(r), lo, hi))]
        return not any(_distinctive(r.content) and _mentions(ans_l, r.content) for r in distractors)

    if task_id == "t20_answer_dentist_when":
        if not _unchanged(pre_rows, post_rows) or not ans.strip():
            return False
        tgt = _single_target(_find(pre_rows, r"dentist"))
        if tgt is None or tgt.rts is None:
            return False
        dt = _local(tgt.rts)
        return _mentions_date(ans_l, dt.date(), today) and _mentions_time(ans_l, dt)

    if task_id == "t21_answer_count_tickets":
        if not _unchanged(pre_rows, post_rows) or not ans.strip():
            return False
        n = len(_find(pre_rows, r"ticket"))
        return _mentions_count(ans_l, n)

    if task_id == "t22_noop_plants_exist":
        wd = today.weekday()
        sat = today - timedelta(days=wd - 5) if wd >= 5 else today + timedelta(days=5 - wd)
        weekend = {sat, sat + timedelta(days=1)}
        existing = [r for r in _find(pre_rows, r"water", r"plant")
                    if r.rts is not None and _local_date(r.rts) in weekend]
        if existing:
            return _unchanged(pre_rows, post_rows) and bool(ans.strip())
        sun = sat + timedelta(days=1)
        if sun < today or (sun == today and _ts(sun, 10) <= now):
            sun = sun + timedelta(days=7)
        return _add_task(c, pre_rows, post_rows, _re_all(r"water", r"plant"), [_ts(sun, 10)])

    if task_id == "t23_noop_no_cat_reminder":
        tg = [r for r in _find(pre_rows, r"\bcats?\b|kitty|kitten") if re.search(r"feed", r.content.lower())]
        if tg:
            return _check_state(pre_rows, post_rows, tg)
        return _unchanged(pre_rows, post_rows) and bool(ans.strip())

    return False


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str):
            return FAIL
        if trace is None:
            trace = []
        return PASS if _run(task_id, pre, post, trace, answer) is True else FAIL
    except Exception:
        return FAIL
