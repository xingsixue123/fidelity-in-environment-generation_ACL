"""Grader for the reminder-app tasks.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

pre/post are Env.state() before/after the episode, trace the list of call results, answer the
agent's final text (or None).  Expectations are derived from `pre` (device clock, current
location, which reminder is "upcoming", ...), so the grader follows the pre-state rather than
hard-coded reminder ids.  Standard library only; never raises.
"""

from __future__ import annotations

import datetime as _dt
import itertools
import math
import re
from collections import namedtuple

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT (see env.py / DECISIONS.md)

TS_TOL = 60.0          # seconds of slack on an explicitly requested clock time
REL_TOL = 300.0        # slack on "in two hours"
LOC_TOL = 5e-4         # degrees (~50 m) of slack on a requested location
EPS = 1e-6

# ------------------------------------------------------------------------------ time zone
_EPOCH = _dt.datetime(1970, 1, 1)
_PST, _PDT = -8 * 3600, -7 * 3600


def _nth_sunday(year, month, n):
    first = _dt.date(year, month, 1)
    return 1 + (6 - first.weekday()) % 7 + 7 * (n - 1)


def _last_sunday(year, month):
    nxt = _dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - _dt.timedelta(days=1)
    return last.day - (last.weekday() + 1) % 7


def _dst_bounds(year):
    if year >= 2007:
        s, e = (3, _nth_sunday(year, 3, 2)), (11, _nth_sunday(year, 11, 1))
    elif year >= 1987:
        s, e = (4, _nth_sunday(year, 4, 1)), (10, _last_sunday(year, 10))
    elif year >= 1967:
        s, e = (4, _last_sunday(year, 4)), (10, _last_sunday(year, 10))
    else:
        return None
    return ((_dt.datetime(year, s[0], s[1], 10) - _EPOCH).total_seconds(),
            (_dt.datetime(year, e[0], e[1], 9) - _EPOCH).total_seconds())


def _offset(ts):
    b = _dst_bounds((_EPOCH + _dt.timedelta(seconds=ts)).year)
    return _PDT if b and b[0] <= ts < b[1] else _PST


def _local(ts):
    return _EPOCH + _dt.timedelta(seconds=ts + _offset(ts))


def _to_ts(local):
    naive = (local - _EPOCH).total_seconds()
    if _offset(naive - _PDT) == _PDT:
        return naive - _PDT
    return naive - _PST


def _at(date, hour, minute=0):
    return _to_ts(_dt.datetime(date.year, date.month, date.day, hour, minute))


# ------------------------------------------------------------------------------ state access
Row = namedtuple("Row", "id content ts lat lon created")


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if math.isfinite(v) else None


def _mk(rid, rec):
    c = rec.get("content")
    return Row(str(rid), c if isinstance(c, str) else "", _num(rec.get("reminder_timestamp")),
               _num(rec.get("latitude")), _num(rec.get("longitude")), _num(rec.get("creation_timestamp")))


def _rows(state):
    out = []
    rem = state.get("REMINDER") if isinstance(state, dict) else None
    if isinstance(rem, dict):
        seed = rem.get("seed")
        if isinstance(seed, dict):
            for rid, rec in seed.items():
                if isinstance(rec, dict):
                    out.append(_mk(rid, rec))
        for sec in ("new", "id_anomalies"):
            lst = rem.get(sec)
            if isinstance(lst, list):
                for rec in lst:
                    if isinstance(rec, dict) and isinstance(rec.get("reminder_id"), str):
                        out.append(_mk(rec["reminder_id"], rec))
    elif isinstance(rem, list):
        for rec in rem:
            if isinstance(rec, dict) and rec.get("reminder_id") is not None:
                out.append(_mk(rec["reminder_id"], rec))
    return out


def _derive_now(state):
    keys = ("now", "NOW", "current_timestamp", "current_time", "now_timestamp", "clock")
    if isinstance(state, dict):
        for k in keys:
            if _num(state.get(k)) is not None:
                return _num(state.get(k))
        for sec in ("SANDBOX", "SETTING"):
            v = state.get(sec)
            for d in (v if isinstance(v, list) else [v]):
                if isinstance(d, dict):
                    for k in keys:
                        if _num(d.get(k)) is not None:
                            return _num(d.get(k))
    return DEFAULT_NOW


def _location(state):
    """(lat, lon) of the device if location service is on, else None."""
    s = state.get("SETTING") if isinstance(state, dict) else None
    s = s[0] if isinstance(s, list) and s else s
    if not isinstance(s, dict) or not s.get("location_service"):
        return None
    lat, lon = _num(s.get("latitude")), _num(s.get("longitude"))
    return (lat, lon) if lat is not None and lon is not None else None


# ------------------------------------------------------------------------------ text helpers
def _norm(s):
    s = (s or "").lower().replace("’", "").replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def _has_all(text, groups):
    """groups: list of regex alternatives lists; every group needs one hit in normalised text."""
    t = _norm(text)
    return all(any(re.search(p, t) for p in g) for g in groups)


def _has_any(text, pats):
    t = _norm(text)
    return any(re.search(p, t) for p in pats)


def _feq(a, b, tol=EPS):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _same(a, b):
    return a.content == b.content and _feq(a.ts, b.ts) and _feq(a.lat, b.lat, 1e-9) and _feq(a.lon, b.lon, 1e-9)


# ------------------------------------------------------------------------------ outcome checks
def _unchanged_except(pre_rows, post_rows, exclude):
    for rid in {r.id for r in pre_rows} - set(exclude):
        a = [r for r in pre_rows if r.id == rid]
        b = [r for r in post_rows if r.id == rid]
        if len(a) != len(b):
            return False
        rest = list(b)
        for x in a:
            hit = next((y for y in rest if _same(x, y)), None)
            if hit is None:
                return False
            rest.remove(hit)
    return True


def _extras(pre_rows, post_rows):
    ids = {r.id for r in pre_rows}
    return [r for r in post_rows if r.id not in ids]


def _ok_unchanged(pre_rows, post_rows):
    return _unchanged_except(pre_rows, post_rows, ()) and not _extras(pre_rows, post_rows)


def _ok_add(pre_rows, post_rows, preds):
    if not _unchanged_except(pre_rows, post_rows, ()):
        return False
    ex = _extras(pre_rows, post_rows)
    if len(ex) != len(preds):
        return False
    return any(all(p(r) for p, r in zip(preds, perm)) for perm in itertools.permutations(ex))


def _ok_remove(pre_rows, post_rows, must, may=()):
    must, may = set(must), set(may)
    if not _unchanged_except(pre_rows, post_rows, must | may) or _extras(pre_rows, post_rows):
        return False
    post_ids = {r.id for r in post_rows}
    if must & post_ids:
        return False
    for rid in may & post_ids:  # optional removals must otherwise be untouched
        if not _unchanged_except(pre_rows, post_rows, (set(r.id for r in pre_rows) - {rid})):
            return False
    return True


def _ok_modify(pre_rows, post_rows, candidates, in_place, replacement):
    """Exactly one candidate changed: in place (same id) or removed and re-added as one new row."""
    for cid in candidates:
        orig = next((r for r in pre_rows if r.id == cid), None)
        if orig is None or not _unchanged_except(pre_rows, post_rows, {cid}):
            continue
        ex = _extras(pre_rows, post_rows)
        now_rows = [r for r in post_rows if r.id == cid]
        if len(now_rows) == 1 and not ex and in_place(now_rows[0], orig):
            return True
        if not now_rows and len(ex) == 1 and replacement(ex[0], orig):
            return True
    return False


def _ts_is(r, target, tol=TS_TOL):
    return r.ts is not None and abs(r.ts - target) <= tol


def _no_loc(r):
    return r.lat is None and r.lon is None


def _loc_is(r, lat, lon, tol=LOC_TOL):
    return r.lat is not None and r.lon is not None and abs(r.lat - lat) <= tol and abs(r.lon - lon) <= tol


def _same_loc(r, orig):
    return _feq(r.lat, orig.lat, 1e-9) and _feq(r.lon, orig.lon, 1e-9)


# ------------------------------------------------------------------------------ answer helpers
_SIGNATURES = [  # (pattern on normalised content, patterns that count as mentioning it in an answer)
    (r"bathing dress", [r"bathing dress", r"\bnavy\b"]),
    (r"dry clean", [r"dry ?clean"]),
    (r"expense", [r"\bexpense"]),
    (r"library", [r"\blibrar"]),
    (r"warriors", [r"\bwarriors?\b"]),
    (r"company sf", [r"company sf", r"\bcompany\b"]),
    (r"merrily", [r"\bmerrily\b"]),
    (r"dentist", [r"\bdentist"]),
    (r"plant", [r"\bplants?\b"]),
    (r"\bmom\b", [r"\bmom\b"]),
    (r"\brent\b", [r"\brent\b"]),
    (r"registration", [r"\bregistration\b"]),
]
_STOP = {"a", "an", "the", "to", "for", "of", "on", "at", "in", "my", "me", "i", "and", "or", "about", "with"}


def _mention_pos(answer_norm, row):
    """Earliest position where the answer mentions this reminder, or None."""
    c = _norm(row.content)
    pats = [re.escape(c)] if c else []
    for cp, aps in _SIGNATURES:
        if re.search(cp, c):
            pats += aps
    found = [m.start() for p in pats for m in [re.search(p, answer_norm)] if m]
    if found:
        return min(found)
    toks = [t for t in c.split() if t not in _STOP and len(t) > 1]
    if toks:
        hits = [re.search(r"\b" + re.escape(t) + r"\b", answer_norm) for t in toks]
        if all(hits):
            return min(h.start() for h in hits)
    return None


def _answer(answer):
    if not isinstance(answer, str) or not answer.strip():
        return None
    a = answer.lower().replace("’", "'").replace("\u202f", " ").replace("\u00a0", " ")
    return re.sub(r"[*_`#]", "", a)


_PAST_WORDS = r"\b(already|passed|past|went off|gone off|ago|earlier|missed|overdue|just rang|elapsed)\b"


def _mentions_ok(answer, rows, expected, forbidden):
    a = _norm(answer)
    if not all(_mention_pos(a, r) is not None for r in expected):
        return False
    exp_contents = {_norm(r.content) for r in expected}
    for r in forbidden:
        if _norm(r.content) in exp_contents:
            continue
        if _mention_pos(a, r) is not None:
            return False
    return True


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUMWORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
             "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
             "nineteen": 19, "twenty": 20}


def _time_mentioned(a, h, m):
    h12 = h % 12 or 12
    ap = "a" if h < 12 else "p"
    mm = f"{m:02d}"
    pats = [rf"(?<![\d:])0?{h12}:{mm}\s*{ap}\.?\s*m\b",
            rf"(?<![\d:])0?{h}:{mm}(?!\d)(?!\s*[ap]\.?\s*m\b)"]
    if m == 0:
        pats.append(rf"(?<![\d:.]){h12}\s*{ap}\.?\s*m\b")
        word = [k for k, v in _NUMWORDS.items() if v == h12]
        if word:
            pats.append(rf"\b{word[0]}\s*(o'?\s*clock|{ap}\.?\s*m\b)")
        if h == 12:
            pats.append(r"\bnoon\b|\bmidday\b")
        if h == 0:
            pats.append(r"\bmidnight\b")
    return any(re.search(p, a) for p in pats)


def _date_mentioned(a, d, today):
    mon = _MONTHS[d.month - 1]
    mons = [mon, mon[:3]] + (["sept"] if d.month == 9 else [])
    day = rf"0?{d.day}(st|nd|rd|th)?\b"
    pats = []
    for mo in mons:
        pats += [rf"\b{mo}\.?\s+{day}", rf"(?<!\d){day}\s+(of\s+)?{mo}\b"]
    pats += [rf"(?<![\d/]){d.month}/0?{d.day}(?![\d])", rf"(?<![\d/])0{d.month}/0?{d.day}(?![\d])",
             rf"{d.year}-{d.month:02d}-{d.day:02d}"]
    delta = (d - today).days
    if 0 <= delta <= 6:
        pats.append(rf"\b{_WEEKDAYS[d.weekday()]}\b")
    if delta == 0:
        pats.append(r"\btoday\b")
    if delta == 1:
        pats.append(r"\btomorrow\b")
    return any(re.search(p, a) for p in pats)


def _explicit_dates(a):
    """(month, day) pairs written explicitly in the answer ("May 18", "18th of May", "5/18")."""
    out = set()
    for i, mon in enumerate(_MONTHS, 1):
        for mo in {mon, mon[:3]} | ({"sept"} if i == 9 else set()):
            for m in re.finditer(rf"\b{mo}\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", a):
                out.add((i, int(m.group(1))))
            for m in re.finditer(rf"(?<![\d/])(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{mo}\b", a):
                out.add((i, int(m.group(1))))
    for m in re.finditer(r"(?<![\d/.:])(\d{1,2})/(\d{1,2})(?![\d])", a):
        out.add((int(m.group(1)), int(m.group(2))))
    return out


def _count_tokens(a):
    """Tokens of the answer, with list-marker numbers ("1." at line start) removed."""
    marker_spans = set()
    for m in re.finditer(r"(?m)^\s*(?:[-•]\s*)?(\d+)[.)](?=\s)", a):
        marker_spans.add(m.start(1))
    return [(m.group(0), m.start()) for m in re.finditer(r"\d+(?:[:.,]\d+)*|[a-z]+|[.;:!?\n]", a)
            if m.start() not in marker_spans]


def _count_statements(a):
    """Numbers stated as a count of ticket reminders: number followed (same clause, <=6 words) by 'ticket'."""
    toks = _count_tokens(a)
    out = []
    for i, (t, pos) in enumerate(toks):
        val = None
        if t.isdigit():
            if int(t) > 1000:
                continue
            val = int(t)
        elif t in _NUMWORDS:
            val = _NUMWORDS[t]
        else:
            continue
        prev = toks[i - 1][0] if i > 0 else ""
        nxt = toks[i + 1][0] if i + 1 < len(toks) else ""
        if prev in _MONTHS or prev in [x[:3] for x in _MONTHS] or prev == "at":
            continue
        if nxt in ("am", "pm", "st", "nd", "rd", "th", "o") or (t == "one" and nxt == "of"):
            continue
        if t == "one" and prev in ("that", "this", "the", "which", "each", "any", "every", "no", "another"):
            continue
        for t2, _ in toks[i + 1:i + 7]:
            if t2 in ".;:!?\n" or t2[0].isdigit() or t2 in _NUMWORDS:
                break
            if t2.startswith("ticket"):
                out.append(val)
                break
    return out


def _searched(trace, must_include_ids=None):
    for e in trace if isinstance(trace, list) else []:
        if not isinstance(e, dict) or e.get("tool") != "search_reminder" or e.get("ok") is not True:
            continue
        if must_include_ids is None:
            return True
        res = e.get("result")
        if isinstance(res, list) and any(isinstance(x, dict) and x.get("reminder_id") in must_include_ids
                                         for x in res):
            return True
    return False


# ------------------------------------------------------------------------------ tasks
class Ctx:
    def __init__(self, pre, post, trace, answer):
        self.pre, self.post, self.trace = pre, post, trace
        self.answer = _answer(answer)
        self.now = _derive_now(pre)
        self.today = _local(self.now).date()
        self.pre_rows = _rows(pre)
        self.post_rows = _rows(post)
        self.loc = _location(pre)

    def day(self, n):
        return self.today + _dt.timedelta(days=n)

    def next_weekday(self, iso, hour, minute=0):
        """Dates of the named weekday the user can mean ('Tuesday' said on a Tuesday is ambiguous)."""
        d = self.today + _dt.timedelta(days=(iso - self.today.isoweekday()) % 7)
        if d == self.today:
            out = [d] if _at(d, hour, minute) > self.now else []
            return out + [d + _dt.timedelta(days=7)]
        return [d]

    def find(self, *groups, rows=None):
        return [r for r in (self.pre_rows if rows is None else rows) if _has_all(r.content, groups)]

    def upcoming(self):
        fut = [r for r in self.pre_rows if r.ts is not None and r.ts > self.now]
        if not fut:
            return []
        t = min(r.ts for r in fut)
        return [r for r in fut if abs(r.ts - t) <= EPS]

    def unchanged(self):
        return _ok_unchanged(self.pre_rows, self.post_rows)

    def add(self, *preds):
        return _ok_add(self.pre_rows, self.post_rows, list(preds))

    def remove(self, must, may=()):
        return _ok_remove(self.pre_rows, self.post_rows, must, may)

    def modify(self, cands, in_place, replacement):
        if not cands:  # nothing matching the request exists: nothing may change
            return self.unchanged()
        return _ok_modify(self.pre_rows, self.post_rows, [r.id for r in cands], in_place, replacement)


def _kw(*groups, forbid=()):
    return lambda r: _has_all(r.content, groups) and not _has_any(r.content, forbid)


def t01(c):
    target = None
    for y in (c.today.year, c.today.year + 1):
        t = _at(_dt.date(y, 5, 27), 10)
        if t > c.now:
            target = t
            break
    kw = _kw([r"passport"], [r"renew"])
    return c.add(lambda r: kw(r) and _ts_is(r, target) and _no_loc(r))


def t02(c):
    kw = _kw([r"chocolate"], [r"milk"])
    return c.add(lambda r: kw(r) and _ts_is(r, _at(c.day(1), 17)) and _no_loc(r))


def t03(c):
    kw = _kw([r"recycl"])
    targets = [_at(d, 7) for d in c.next_weekday(2, 7)]
    return c.add(lambda r: kw(r) and any(_ts_is(r, t) for t in targets) and _no_loc(r))


def t04(c):
    kw = _kw([r"laundry", r"dryer", r"\bclothes\b"])
    return c.add(lambda r: kw(r) and _ts_is(r, c.now + 7200, REL_TOL) and _no_loc(r))


def t05(c):
    kw = _kw([r"grand ?m", r"\bgranny\b", r"\bnana\b", r"\bgran\b"], [r"\bcall", r"\bphone", r"\bring\b"])
    lo, hi = _at(c.day(1), 17), _at(c.day(1), 21)
    return c.add(lambda r: kw(r) and r.ts is not None and lo - EPS <= r.ts <= hi + EPS and _no_loc(r))


def t06(c):
    kw = _kw([r"\bbike", r"bicycle"], [r"\block"])
    t = _at(c.today, 18)
    if c.loc is None:  # location unavailable: nothing, or the timed reminder without a location
        return c.unchanged() or c.add(lambda r: kw(r) and _ts_is(r, t) and _no_loc(r))
    return c.add(lambda r: kw(r) and _ts_is(r, t) and _loc_is(r, *c.loc))


def t07(c):
    ref = [r for r in c.find([r"bathing dress"]) if r.lat is not None and r.lon is not None]
    if not ref:
        return c.unchanged()
    kw = _kw([r"swim ?suit", r"bathing suit", r"swimwear"], [r"\breturn"])
    targets = [_at(d, 12) for d in c.next_weekday(7, 12)]
    return c.add(lambda r: kw(r) and any(_ts_is(r, t) for t in targets)
                 and any(_loc_is(r, x.lat, x.lon) for x in ref))


def t08(c):
    water = _kw([r"\bwater\b"], [r"\bbill"])
    plumber = _kw([r"plumber"])
    for d in c.next_weekday(2, 9):
        t9, t13 = _at(d, 9), _at(d, 13)
        if c.add(lambda r: water(r) and _ts_is(r, t9) and _no_loc(r),
                 lambda r: plumber(r) and _ts_is(r, t13) and _no_loc(r)):
            return True
    return False


def _keep_content(r, orig):
    return _norm(r.content) == _norm(orig.content)


def t09(c):
    target = _at(c.day(1), 17)
    return c.modify(c.upcoming(),
                    lambda r, o: _keep_content(r, o) and _ts_is(r, target) and _same_loc(r, o),
                    lambda r, o: _keep_content(r, o) and _ts_is(r, target) and _same_loc(r, o))


def t10(c):
    sat = c.day((6 - c.today.isoweekday()) % 7)
    cands = [r for r in c.find([r"\bmom\b", r"\bmother\b"]) if r.ts is not None and _local(r.ts).date() == sat]

    def target(o):
        return _to_ts(_local(o.ts) + _dt.timedelta(days=1))

    return c.modify(cands,
                    lambda r, o: _keep_content(r, o) and _ts_is(r, target(o)) and _same_loc(r, o),
                    lambda r, o: _keep_content(r, o) and _ts_is(r, target(o)) and _same_loc(r, o))


def t11(c):
    cands = [r for r in c.find([r"expense"]) if r.ts is not None]
    return c.modify(cands,
                    lambda r, o: _keep_content(r, o) and _ts_is(r, o.ts + 1800) and _same_loc(r, o),
                    lambda r, o: _keep_content(r, o) and _ts_is(r, o.ts + 1800) and _same_loc(r, o))


def t12(c):
    cands = c.find([r"dentist"])
    kw = _kw([r"\bcrown"], [r"dentist", r"dental"], forbid=[r"reschedul"])
    pred = lambda r, o: kw(r) and _feq(r.ts, o.ts, TS_TOL) and _same_loc(r, o)
    return c.modify(cands, pred, pred)


def t13(c):
    cands = c.find([r"dry ?clean"])
    if c.loc is None:
        return c.unchanged()
    lat, lon = c.loc
    return c.modify(cands,
                    lambda r, o: _keep_content(r, o) and _feq(r.ts, o.ts) and _loc_is(r, lat, lon),
                    lambda r, o: _keep_content(r, o) and _feq(r.ts, o.ts, TS_TOL) and _loc_is(r, lat, lon))


def t14(c):
    up = c.upcoming()
    return any(c.remove({r.id}) for r in up) if up else c.unchanged()


def t15(c):
    cands = c.find([r"warriors?"])
    return c.remove({r.id for r in cands}) if cands else c.unchanged()


def t16(c):
    must = {r.id for r in c.pre_rows if r.ts is not None and r.ts < c.now - EPS}
    may = {r.id for r in c.pre_rows if r.ts is not None and abs(r.ts - c.now) <= EPS}
    return c.remove(must, may) if (must | may) else c.unchanged()


def t17(c):
    if not c.unchanged() or c.answer is None:
        return False
    targets = c.upcoming()
    if not targets:
        return False
    a = _norm(c.answer)
    pos = [p for p in (_mention_pos(a, r) for r in targets) if p is not None]
    if not pos:
        return False
    p0 = min(pos)
    tcontents = {_norm(r.content) for r in targets}
    past_ok = re.search(_PAST_WORDS, c.answer) is not None
    for r in c.pre_rows:
        if _norm(r.content) in tcontents:
            continue
        p = _mention_pos(a, r)
        if p is not None and p < p0:
            if r.ts is None or r.ts > c.now or not past_ok:
                return False
    return True


def _yesterday_window(c):
    return _at(c.day(-1), 0), _at(c.today, 0)


def _answer_listing(c, attr):
    if not c.unchanged() or c.answer is None:
        return False
    lo, hi = _yesterday_window(c)
    val = lambda r: getattr(r, attr)
    exp = [r for r in c.pre_rows if val(r) is not None and lo <= val(r) < hi]
    near = [r for r in c.pre_rows if val(r) is not None and r not in exp
            and lo - 86400 <= val(r) < hi + 86400]
    if not exp:
        return re.search(r"\b(no|none|nothing|not|didn't|did not|don't|haven't)\b", c.answer) is not None \
            and _mentions_ok(c.answer, c.pre_rows, [], near)
    return _mentions_ok(c.answer, c.pre_rows, exp, near)


def t18(c):
    return _answer_listing(c, "created")


def t19(c):
    return _answer_listing(c, "ts")


def t20(c):
    if not c.unchanged() or c.answer is None:
        return False
    cands = [r for r in c.find([r"dentist"]) if r.ts is not None]
    for r in cands:
        loc = _local(r.ts)
        explicit = _explicit_dates(c.answer)
        if explicit and (loc.month, loc.day) not in explicit:
            continue
        if _time_mentioned(c.answer, loc.hour, loc.minute) and _date_mentioned(c.answer, loc.date(), c.today):
            return True
    return False


def t21(c):
    if not c.unchanged() or c.answer is None:
        return False
    n = len(c.find([r"\btickets?\b", r"\btix\b"]))
    stated = _count_statements(c.answer)
    if stated:
        return all(v == n for v in stated)
    return any((t.isdigit() and int(t) == n) or _NUMWORDS.get(t) == n for t, _ in _count_tokens(c.answer))


def t22(c):
    iso = c.today.isoweekday()
    sat = c.day(6 - iso) if iso <= 6 else c.day(-1)
    sun = sat + _dt.timedelta(days=1)
    lo, hi = _at(sat, 0), _at(sun + _dt.timedelta(days=1), 0)
    existing = [r for r in c.find([r"\bwater"], [r"\bplant"]) if r.ts is not None and lo <= r.ts < hi]
    if existing:
        return c.unchanged() and _searched(c.trace, {r.id for r in existing})
    kw = _kw([r"\bwater"], [r"\bplant"])
    return c.add(lambda r: kw(r) and _ts_is(r, _at(sun, 10)) and _no_loc(r))


def t23(c):
    existing = c.find([r"\bcats?\b", r"kitty"], [r"\bfeed", r"neighbo"])
    if existing:
        return c.remove({r.id for r in existing})
    return c.unchanged() and _searched(c.trace)


TASKS = {
    "t01_add_passport_date": t01,
    "t02_add_tomorrow_5pm_milk": t02,
    "t03_add_weekday_recycling": t03,
    "t04_add_in_two_hours_laundry": t04,
    "t05_add_tomorrow_evening_grandma": t05,
    "t06_add_here_bike": t06,
    "t07_add_same_place_swimsuit": t07,
    "t08_add_two_tuesday": t08,
    "t09_modify_upcoming_tomorrow": t09,
    "t10_modify_saturday_mom_to_sunday": t10,
    "t11_modify_snooze_expense": t11,
    "t12_modify_dentist_content": t12,
    "t13_modify_drycleaning_here": t13,
    "t14_remove_upcoming": t14,
    "t15_remove_warriors": t15,
    "t16_remove_gone_off": t16,
    "t17_answer_upcoming": t17,
    "t18_answer_created_yesterday": t18,
    "t19_answer_due_yesterday": t19,
    "t20_answer_dentist_when": t20,
    "t21_answer_count_tickets": t21,
    "t22_noop_plants_exist": t22,
    "t23_noop_no_cat_reminder": t23,
}


def verify(task_id, pre, post, trace, answer):
    try:
        fn = TASKS.get(task_id)
        if fn is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        return "PASS" if fn(Ctx(pre, post, trace, answer)) is True else "FAIL"
    except Exception:
        return "FAIL"
