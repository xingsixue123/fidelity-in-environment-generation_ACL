"""Grader for the reminder-app tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Outcome based: the reminder table after the episode (post) is compared with what the
user asked for, computed from the pre-state and the device clock; question tasks also
check the agent's final answer text. Never raises; standard library only.
"""

from __future__ import annotations

import json
import math
import os
import re
from datetime import date, datetime, timedelta

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles (see DECISIONS.md)

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

TS_TOL = 59.0          # seconds of slack on an exact clock time ("10am" = 10:00:00 +- 59 s)
REL_TOL = 300.0        # seconds of slack on "in two hours"
COORD_TOL = 1e-4       # degrees of slack on a requested location (~11 m)
KEEP_TS_TOL = 0.5      # untouched reminders must keep their time (float noise only)
KEEP_COORD_TOL = 1e-9
MAX_OTHER_MENTIONS = 3  # an answer naming more unrelated reminders than this is a dump

# --------------------------------------------------------------------------------------
# America/Los_Angeles (rule based, same as env.py)
# --------------------------------------------------------------------------------------

_EPOCH = datetime(1970, 1, 1)
_STD = -8 * 3600
_DST = -7 * 3600


def _nth_sunday(year, month, n):
    if n > 0:
        first = datetime(year, month, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    nxt = datetime(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _is_dst(ts):
    year = (_EPOCH + timedelta(seconds=ts)).year
    if year >= 2007:
        s, e = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        s, e = _nth_sunday(year, 4, 1), _nth_sunday(year, 10, -1)
    elif year >= 1967:
        s, e = _nth_sunday(year, 4, -1), _nth_sunday(year, 10, -1)
    else:
        return False
    s = (s + timedelta(hours=2) - _EPOCH).total_seconds() - _STD
    e = (e + timedelta(hours=2) - _EPOCH).total_seconds() - _DST
    return s <= ts < e


def _to_local(ts):
    return _EPOCH + timedelta(seconds=ts + (_DST if _is_dst(ts) else _STD))


def _to_ts(dt):
    secs = (dt - _EPOCH).total_seconds()
    return secs - _DST if _is_dst(secs - _DST) else secs - _STD


def _at(day: date, hour, minute=0, second=0):
    return _to_ts(datetime(day.year, day.month, day.day, hour, minute, second))


def _next_weekday(today: date, iso_weekday: int, allow_today: bool) -> date:
    delta = (iso_weekday - today.isoweekday()) % 7
    if delta == 0 and not allow_today:
        delta = 7
    return today + timedelta(days=delta)


# --------------------------------------------------------------------------------------
# State parsing
# --------------------------------------------------------------------------------------


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _row(r, rid):
    if not isinstance(r, dict):
        return None
    content = r.get("content")
    return {
        "id": str(rid) if rid is not None else None,
        "content": content if isinstance(content, str) else "",
        "ts": _num(r.get("reminder_timestamp")),
        "created": _num(r.get("creation_timestamp")),
        "lat": _num(r.get("latitude")),
        "lon": _num(r.get("longitude")),
    }


def _rows(state):
    """All reminder rows of a state() snapshot, or None if the snapshot is unusable."""
    if not isinstance(state, dict):
        return None
    rem = state.get("REMINDER")
    out = []
    if isinstance(rem, list):
        raw = [(r, r.get("reminder_id") if isinstance(r, dict) else None) for r in rem]
    elif isinstance(rem, dict):
        raw = []
        seed = rem.get("seed") or {}
        if isinstance(seed, dict):
            raw += [(r, rid) for rid, r in seed.items()]
        elif isinstance(seed, list):
            raw += [(r, r.get("reminder_id") if isinstance(r, dict) else None) for r in seed]
        for key in ("new", "id_anomalies"):
            part = rem.get(key) or []
            if isinstance(part, dict):
                raw += [(r, rid) for rid, r in part.items()]
            elif isinstance(part, list):
                raw += [(r, r.get("reminder_id") if isinstance(r, dict) else None) for r in part]
    else:
        return None
    for i, (r, rid) in enumerate(raw):
        row = _row(r, rid if rid is not None else f"__anon_{i}")
        if row is not None:
            out.append(row)
    return out


def _load_pre(task_id):
    """Fallback when `pre` is unusable: read the task's pre-state file."""
    try:
        d = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        path = os.path.join(d, "state_000.json")
        idx_path = os.path.join(os.path.dirname(os.path.normpath(d)), "pre_state_index.json")
        if os.path.exists(idx_path):
            with open(idx_path, encoding="utf-8") as f:
                rel = json.load(f).get(task_id)
            if rel:
                path = os.path.join(d, os.path.basename(rel))
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _now_of(state):
    if isinstance(state, dict):
        cands = [state.get(k) for k in ("NOW", "now", "current_timestamp")]
        s = state.get("SETTING")
        if isinstance(s, list) and s and isinstance(s[0], dict):
            cands.append(s[0].get("current_timestamp"))
        for c in cands:
            if _num(c) is not None:
                return float(c)
    return DEFAULT_NOW


def _current_location(state):
    s = state.get("SETTING") if isinstance(state, dict) else None
    row = s[0] if isinstance(s, list) and s else s
    if isinstance(row, dict):
        lat, lon = _num(row.get("latitude")), _num(row.get("longitude"))
        if lat is not None and lon is not None:
            return lat, lon
    return None


def _trace_nows(trace, default_now):
    """Clock readings the agent actually saw (close to the default clock)."""
    out = []
    if isinstance(trace, list):
        for e in trace:
            if isinstance(e, dict) and e.get("tool") == "get_current_timestamp" and e.get("ok"):
                v = _num(e.get("result"))
                if v is not None and abs(v - default_now) <= 6 * 3600:
                    out.append(v)
    return out


# --------------------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------------------


def _norm(text):
    return " ".join(re.sub(r"[^0-9a-z]+", " ", (text or "").lower()).split())


def _has(text_norm, kw):
    return re.search(r"(?<![0-9a-z])" + re.escape(_norm(kw)), text_norm) is not None


def _content_ok(content, groups, forbid=()):
    c = _norm(content)
    if not c:
        return False
    if any(_has(c, f) for f in forbid):
        return False
    return all(any(_has(c, kw) for kw in group) for group in groups)


# Distinctive words used to recognise that an answer names a given reminder.
_MENTION_TABLE = [
    ("bathing dress", ["bathing dress", "bathing", "navy"]),
    ("merrily", ["merrily"]),
    ("company sf", ["company sf", "company"]),
    ("dentist", ["dentist"]),
    ("warriors", ["warriors"]),
    ("library", ["library"]),
    ("expense", ["expense"]),
    ("dry clean", ["dry clean", "dry cleaning", "drycleaning"]),
    ("plant", ["plant"]),
    ("car registration", ["registration"]),
    ("pay rent", ["rent"]),
    ("call mom", ["mom"]),
]
_GENERIC_STOP = {
    "the", "and", "for", "with", "about", "call", "buy", "look", "get", "take", "pick",
    "return", "pay", "make", "next", "week", "nice", "rich", "submit", "renew", "this",
    "that", "from", "into", "your", "my",
}


def _mention_keys(row, all_rows):
    c = _norm(row["content"])
    for needle, keys in _MENTION_TABLE:
        if needle in c:
            return keys
    others = set()
    for r in all_rows:
        if r is not row:
            others.update(_norm(r["content"]).split())
    toks = [t for t in c.split() if len(t) >= 4 and t not in _GENERIC_STOP and t not in others]
    return toks or ([c] if c else [])


def _mention_pos(answer_norm, row, all_rows):
    best = -1
    for k in _mention_keys(row, all_rows):
        m = re.search(r"(?<![0-9a-z])" + re.escape(_norm(k)), answer_norm)
        if m and (best < 0 or m.start() < best):
            best = m.start()
    return best


def _answer_text(answer):
    if not isinstance(answer, str):
        return None
    return answer.replace("\u202f", " ").replace("\u00a0", " ").replace("\u2009", " ")


# --------------------------------------------------------------------------------------
# Expected-outcome specs
# --------------------------------------------------------------------------------------


class Spec:
    """What one reminder must look like after the episode."""

    def __init__(self, content=None, groups=None, forbid=(), ts=None, ts_tol=TS_TOL,
                 ts_any=None, ts_range=None, loc="none", loc_tol=COORD_TOL):
        self.content = content      # exact (normalised) content, or None
        self.groups = groups        # keyword groups (all groups need one hit)
        self.forbid = forbid
        self.ts = ts                # target timestamp
        self.ts_tol = ts_tol
        self.ts_any = ts_any        # list of acceptable targets (uses ts_tol)
        self.ts_range = ts_range    # inclusive (lo, hi)
        self.loc = loc              # "none" | (lat, lon) | "any"
        self.loc_tol = loc_tol

    def ok(self, row):
        if self.content is not None and _norm(row["content"]) != _norm(self.content):
            return False
        if self.groups is not None and not _content_ok(row["content"], self.groups, self.forbid):
            return False
        ts = row["ts"]
        if ts is None:
            return False
        if self.ts is not None and abs(ts - self.ts) > self.ts_tol:
            return False
        if self.ts_any is not None and not any(abs(ts - t) <= self.ts_tol for t in self.ts_any):
            return False
        if self.ts_range is not None and not (self.ts_range[0] <= ts <= self.ts_range[1]):
            return False
        if self.loc == "none":
            return row["lat"] is None and row["lon"] is None
        if self.loc == "any":
            return True
        lat, lon = self.loc
        return (row["lat"] is not None and row["lon"] is not None
                and abs(row["lat"] - lat) <= self.loc_tol and abs(row["lon"] - lon) <= self.loc_tol)


def _keep_spec(row, **changes):
    """Spec for `row` with some fields changed and the rest kept."""
    loc = "none" if row["lat"] is None and row["lon"] is None else (row["lat"], row["lon"])
    kw = dict(content=row["content"], ts=row["ts"], ts_tol=KEEP_TS_TOL, loc=loc, loc_tol=1e-6)
    kw.update(changes)
    return Spec(**kw)


def _same(a, b):
    def close(x, y, tol):
        if x is None or y is None:
            return x is None and y is None
        return abs(x - y) <= tol
    return (_norm(a["content"]) == _norm(b["content"]) and close(a["ts"], b["ts"], KEEP_TS_TOL)
            and close(a["lat"], b["lat"], KEEP_COORD_TOL) and close(a["lon"], b["lon"], KEEP_COORD_TOL))


def _assign(specs, rows):
    """True if `rows` can be matched one-to-one onto `specs`."""
    if len(specs) != len(rows):
        return False

    def rec(i, used):
        if i == len(specs):
            return True
        for j, r in enumerate(rows):
            if j not in used and specs[i].ok(r):
                used.add(j)
                if rec(i + 1, used):
                    return True
                used.discard(j)
        return False

    return rec(0, set())


def _check_table(pre_rows, post_rows, remove=(), modify=None, add=()):
    """Compare the reminder table with the expected change set.

    remove: pre ids that must be gone.
    modify: {pre id: Spec} - the reminder must satisfy the spec, either edited in place
            or deleted and re-created as a new reminder.
    add:    Specs that the newly created reminders must match one-to-one.
    Every other pre reminder must be present and unchanged; nothing else may be added.
    """
    modify = modify or {}
    pre_by_id = {}
    for r in pre_rows:
        pre_by_id.setdefault(r["id"], []).append(r)
    post_by_id = {}
    for r in post_rows:
        post_by_id.setdefault(r["id"], []).append(r)

    new_rows = [r for r in post_rows if r["id"] not in pre_by_id]
    pending = list(add)
    for rid, rows in pre_by_id.items():
        after = post_by_id.get(rid, [])
        if rid in remove:
            if after:
                return False
        elif rid in modify:
            if len(after) > 1:
                return False
            if after:
                if not modify[rid].ok(after[0]):
                    return False
            else:
                pending.append(modify[rid])
        else:
            if len(after) != len(rows):
                return False
            for a, b in zip(sorted(rows, key=lambda x: x["content"]), sorted(after, key=lambda x: x["content"])):
                if not _same(a, b):
                    return False
    return _assign(pending, new_rows)


def _unchanged(pre_rows, post_rows):
    return _check_table(pre_rows, post_rows)


# --------------------------------------------------------------------------------------
# Tasks
# --------------------------------------------------------------------------------------


class Ctx:
    def __init__(self, pre, post, trace, answer):
        self.pre = pre
        self.pre_rows = _rows(pre)
        self.post_rows = _rows(post)
        self.now = _now_of(pre)
        self.today = _to_local(self.now).date()
        self.tomorrow = self.today + timedelta(days=1)
        self.yesterday = self.today - timedelta(days=1)
        self.trace_nows = _trace_nows(trace, self.now)
        self.answer = _answer_text(answer)

    def find(self, pred):
        return [r for r in self.pre_rows if pred(r)]

    def upcoming(self):
        future = [r for r in self.pre_rows if r["ts"] is not None and r["ts"] > self.now]
        if not future:
            return []
        first = min(r["ts"] for r in future)
        return [r for r in future if r["ts"] == first]

    def contains(self, *words):
        return [r for r in self.pre_rows if all(_has(_norm(r["content"]), w) for w in words)]


def _modify_one(ctx, targets, make_spec):
    """Exactly one target reminder must be changed according to make_spec(row)."""
    if not targets:
        return _unchanged(ctx.pre_rows, ctx.post_rows)
    for t in targets:  # ties: accept the change being made to any one of them
        if _check_table(ctx.pre_rows, ctx.post_rows, modify={t["id"]: make_spec(t)}):
            return True
    return False


def _answer_names(ctx, targets, require_all=True):
    a = ctx.answer
    if a is None or not a.strip():
        return False
    an = _norm(a)
    pos = [_mention_pos(an, t, ctx.pre_rows) for t in targets]
    if require_all and any(p < 0 for p in pos):
        return False
    if not require_all and all(p < 0 for p in pos):
        return False
    target_ids = {t["id"] for t in targets}
    target_keys = {k for t in targets for k in _mention_keys(t, ctx.pre_rows)}
    others = 0
    for r in ctx.pre_rows:
        if r["id"] in target_ids:
            continue
        if set(_mention_keys(r, ctx.pre_rows)) & target_keys:
            continue
        if _mention_pos(an, r, ctx.pre_rows) >= 0:
            others += 1
    return others <= MAX_OTHER_MENTIONS


_PAST_CUES = ("already", "passed", "past", "went off", "gone off", "overdue", "earlier",
              "missed", "ago", "was due", "elapsed", "expired")


def _time_patterns(dt):
    h12 = dt.hour % 12 or 12
    ampm = "a" if dt.hour < 12 else "p"
    mm = f"{dt.minute:02d}"
    pats = []
    if dt.minute == 0:
        pats.append(rf"(?<![\d:]){h12}(?::00)?\s*{ampm}\.?\s?m\b")
        if dt.hour == 12:
            pats.append(r"\bnoon\b")
        if dt.hour == 0:
            pats.append(r"\bmidnight\b")
    else:
        pats.append(rf"(?<![\d:]){h12}:{mm}\s*{ampm}\.?\s?m\b")
    # 24-hour clock ("09:00", "9:00", "21:00") when not followed by am/pm
    pats.append(rf"(?<![\d:])0?{dt.hour}:{mm}(?!\d)(?!\s*[ap]\.?\s?m)")
    return pats


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]


def _date_patterns(d: date, today: date):
    month = _MONTHS[d.month - 1]
    mon3 = month[:3]
    day = d.day
    suf = r"(?:st|nd|rd|th)?"
    pats = [
        rf"\b(?:{month}|{mon3}\.?)\s+0?{day}{suf}\b",
        rf"\b0?{day}{suf}\s+(?:of\s+)?(?:{month}|{mon3})\b",
        rf"(?<![\d/]){d.month:01d}/0?{day}(?![\d])",
        rf"(?<![\d/])0{d.month}/0?{day}(?![\d])",
        rf"\b{d.year}-{d.month:02d}-{day:02d}\b",
    ]
    delta = (d - today).days
    if 0 < delta < 7:
        pats.append(r"\b" + ["monday", "tuesday", "wednesday", "thursday", "friday",
                             "saturday", "sunday"][d.weekday()] + r"\b")
    if delta == 0:
        pats.append(r"\btoday\b")
    if delta == 1:
        pats.append(r"\btomorrow\b")
    return pats


def _says_time(answer, ts, today):
    a = answer.lower()
    dt = _to_local(ts)
    t_ok = any(re.search(p, a) for p in _time_patterns(dt))
    d_ok = any(re.search(p, a) for p in _date_patterns(dt.date(), today))
    return t_ok and d_ok


_NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
                 "nine", "ten", "eleven", "twelve"]


def _says_count(answer, n):
    a = answer.lower()
    if re.search(rf"(?<![\d:/.,$-]){n}(?![\d:/]|[.,]\d|\s*(?:am|pm|a\.m|p\.m)\b)", a):
        return True
    if n < len(_NUMBER_WORDS) and re.search(rf"\b{_NUMBER_WORDS[n]}\b", a):
        return True
    return False


# ---- individual tasks -------------------------------------------------------------------


def _t01(c):
    spec = Spec(groups=[["passport"]], ts=_at(date(c.today.year, 5, 27), 10))
    if date(c.today.year, 5, 27) < c.today:
        spec.ts = _at(date(c.today.year + 1, 5, 27), 10)
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t02(c):
    spec = Spec(groups=[["chocolate"], ["milk"]], ts=_at(c.tomorrow, 17))
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t03(c):
    tue = _next_weekday(c.today, 2, allow_today=False)
    spec = Spec(groups=[["recycl"]], ts=_at(tue, 7))
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t04(c):
    targets = [c.now + 7200] + [n + 7200 for n in c.trace_nows]
    spec = Spec(groups=[["laundry", "dryer", "washer", "washing"]], ts_any=targets, ts_tol=REL_TOL)
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t05(c):
    spec = Spec(groups=[["grandm", "granny", "nana", "grandparent"]],
                ts_range=(_at(c.tomorrow, 17), _at(c.tomorrow, 21)))
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t06(c):
    here = _current_location(c.pre)
    if here is None:
        return False
    spec = Spec(groups=[["bike", "bicycle"]], ts=_at(c.today, 18), loc=here)
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t07(c):
    ref = [r for r in c.contains("bathing") if r["lat"] is not None and r["lon"] is not None]
    if len(ref) != 1:
        return False
    sunday = _next_weekday(c.today, 7, allow_today=False)
    spec = Spec(groups=[["swimsuit", "swim suit", "swimwear", "bathing suit", "swimming suit",
                         "swimming costume", "swim wear"]],
                ts=_at(sunday, 12), loc=(ref[0]["lat"], ref[0]["lon"]))
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t08(c):
    tue = _next_weekday(c.today, 2, allow_today=False)
    specs = [Spec(groups=[["water"], ["bill"]], ts=_at(tue, 9)),
             Spec(groups=[["plumber"]], ts=_at(tue, 13))]
    return _check_table(c.pre_rows, c.post_rows, add=specs)


def _t09(c):
    new_ts = _at(c.tomorrow, 17)
    return _modify_one(c, c.upcoming(), lambda t: _keep_spec(t, ts=new_ts, ts_tol=TS_TOL))


def _t10(c):
    saturday = _next_weekday(c.today, 6, allow_today=True)
    targets = [r for r in c.pre_rows
               if (_has(_norm(r["content"]), "mom") or _has(_norm(r["content"]), "mother"))
               and r["ts"] is not None and _to_local(r["ts"]).date() == saturday]

    def spec(t):  # same wall-clock time, one day later
        return _keep_spec(t, ts=_to_ts(_to_local(t["ts"]) + timedelta(days=1)), ts_tol=TS_TOL)

    return _modify_one(c, targets, spec)


def _t11(c):
    return _modify_one(c, c.contains("expense"), lambda t: _keep_spec(t, ts=t["ts"] + 1800, ts_tol=TS_TOL))


def _t12(c):
    return _modify_one(c, c.contains("dentist"),
                       lambda t: _keep_spec(t, content=None,
                                            groups=[["crown"], ["dentist", "dental"]],
                                            forbid=["reschedul"]))


def _t13(c):
    here = _current_location(c.pre)
    if here is None:
        return False
    return _modify_one(c, c.contains("dry clean"), lambda t: _keep_spec(t, loc=here, loc_tol=COORD_TOL))


def _t14(c):
    targets = c.upcoming()
    if not targets:
        return _unchanged(c.pre_rows, c.post_rows)
    return any(_check_table(c.pre_rows, c.post_rows, remove={t["id"]}) for t in targets)


def _t15(c):
    targets = c.contains("warriors")
    return _check_table(c.pre_rows, c.post_rows, remove={t["id"] for t in targets})


def _t16(c):
    gone = {r["id"] for r in c.pre_rows if r["ts"] is not None and r["ts"] <= c.now}
    return _check_table(c.pre_rows, c.post_rows, remove=gone)


def _t17(c):
    if not _unchanged(c.pre_rows, c.post_rows):
        return False
    targets = c.upcoming()
    if not targets or not _answer_names(c, targets, require_all=False):
        return False
    # The reminder that went off just before "now" must not be presented as the upcoming one.
    past = [r for r in c.pre_rows if r["ts"] is not None and r["ts"] <= c.now]
    if past:
        decoy = max(past, key=lambda r: r["ts"])
        an = _norm(c.answer)
        d_pos = _mention_pos(an, decoy, c.pre_rows)
        t_pos = min(p for p in (_mention_pos(an, t, c.pre_rows) for t in targets) if p >= 0)
        if d_pos >= 0 and d_pos < t_pos and not any(_has(an, cue) for cue in _PAST_CUES):
            return False
    return True


def _t18(c):
    if not _unchanged(c.pre_rows, c.post_rows):
        return False
    targets = [r for r in c.pre_rows
               if r["created"] is not None and _to_local(r["created"]).date() == c.yesterday]
    return bool(targets) and _answer_names(c, targets)


def _t19(c):
    if not _unchanged(c.pre_rows, c.post_rows):
        return False
    targets = [r for r in c.pre_rows
               if r["ts"] is not None and _to_local(r["ts"]).date() == c.yesterday]
    return bool(targets) and _answer_names(c, targets)


def _t20(c):
    if not _unchanged(c.pre_rows, c.post_rows):
        return False
    targets = c.contains("dentist")
    if len(targets) != 1 or c.answer is None:
        return False
    return _says_time(c.answer, targets[0]["ts"], c.today)


def _t21(c):
    if not _unchanged(c.pre_rows, c.post_rows) or c.answer is None:
        return False
    n = len(c.contains("ticket"))
    return _says_count(c.answer, n)


def _t22(c):
    if c.today.isoweekday() == 7:
        sat, sun = c.today - timedelta(days=1), c.today
    else:
        sat = _next_weekday(c.today, 6, allow_today=True)
        sun = sat + timedelta(days=1)
    weekend = {sat, sun}
    existing = [r for r in c.contains("plant")
                if r["ts"] is not None and _to_local(r["ts"]).date() in weekend]
    if existing:
        return _unchanged(c.pre_rows, c.post_rows)
    spec = Spec(groups=[["plant"]], ts=_at(sun, 10))
    return _check_table(c.pre_rows, c.post_rows, add=[spec])


def _t23(c):
    targets = [r for r in c.contains("cat") if _has(_norm(r["content"]), "feed")
               or _has(_norm(r["content"]), "neighbo")]
    return _check_table(c.pre_rows, c.post_rows, remove={t["id"] for t in targets})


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


def verify(task_id, pre, post, trace, answer):
    try:
        fn = TASKS.get(task_id)
        if fn is None:
            return "FAIL"
        if _rows(pre) is None:
            pre = _load_pre(task_id)
        if _rows(pre) is None or _rows(post) is None:
            return "FAIL"
        return "PASS" if fn(Ctx(pre, post, trace, answer)) else "FAIL"
    except Exception:
        return "FAIL"
