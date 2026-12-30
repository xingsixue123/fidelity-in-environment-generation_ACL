"""Verifier for the reminder-app tool-use evaluation (23 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design
------
* Action / no-op tasks are judged on the END STATE only: the post state must be
  the pre state plus exactly the expected writes (see DECISIONS.md).
* Question tasks are judged on the reply text (and on nothing having been written).
* Python stdlib only, deterministic, no file/network access (the Pacific time
  zone is modelled as the fixed UTC-7 offset that applies on the frozen date).
* Never raises: any problem -> "FAIL".
"""

import math
import re
from datetime import datetime, timedelta, timezone
from itertools import permutations

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT, frozen device clock
_PDT = timezone(timedelta(hours=-7))
_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
_EPS_SAME = 1e-6          # "unchanged" value comparison
_LOC_TOL = 0.001          # degrees, "tied to a location"


def _ts(y, mo, d, h=0, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=_PDT).timestamp()


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _num(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def _norm_row(r):
    """Normalise a reminder row to the five data fields (raises on malformed)."""
    if not isinstance(r, dict):
        raise ValueError("row is not a dict")
    out = {}
    c = r.get("content")
    if not isinstance(c, str):
        raise ValueError("content not a string")
    out["content"] = c
    for k in _FIELDS[1:]:
        v = r.get(k)
        if v is None:
            out[k] = None
        else:
            n = _num(v)
            if n is None:
                raise ValueError("non numeric " + k)
            out[k] = n
    return out


def _rows_equal(a, b):
    for k in _FIELDS:
        x, y = a[k], b[k]
        if x is None or y is None:
            if x is not y:
                return False
        elif x != y:
            return False
    return True


def _new_rows(rem):
    cols = rem.get("columns") or []
    out = []
    for r in rem.get("new") or []:
        if isinstance(r, dict):
            out.append(_norm_row(r))
        elif isinstance(r, (list, tuple)):
            names = list(cols)
            if len(r) == len(names):
                d = dict(zip(names, r))
            elif "reminder_id" in names and len(r) == len(names) - 1:
                d = dict(zip([c for c in names if c != "reminder_id"], r))
            else:
                raise ValueError("bad new row")
            out.append(_norm_row(d))
        else:
            raise ValueError("bad new row")
    return out


def _seed_rows(rem):
    seed = rem.get("seed")
    if not isinstance(seed, dict):
        raise ValueError("seed missing")
    return {k: _norm_row(v) for k, v in seed.items()}


# --------------------------------------------------------------------------
# text utilities (ASCII-only case folding => look-alike letters never match)
# --------------------------------------------------------------------------

_TRANS = {ord(c): ord(c) + 32 for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}


def _norm(s):
    s = s.translate(_TRANS)
    return (s.replace("\u2019", "'").replace("\u2018", "'")
             .replace("\u201c", '"').replace("\u201d", '"'))


_CLAUSE_SPLIT = re.compile(
    r"[,;:.!?\n\r()\[\]{}]|[\u2013\u2014]|\s-+\s|\bbut\b|\bthen\b|\bhowever\b"
    r"|\balthough\b|\bthough\b|\bwhile\b")
_NEG = re.compile(
    r"\b(?:not|no|never|nor|without|cannot|neither|none)\b|n't\b"
    r"|\b(?:dont|doesnt|didnt|isnt|arent|wasnt|wont|cant|shouldnt|neednt)\b"
    r"|\binstead of\b|\brather than\b")
_FORGET = re.compile(
    r"\b(?:do not|don't|dont|never|not to|no need to|can't|cannot|can not|won't"
    r"|must not|mustn't|shouldn't|should not)\s+(?:forget|miss|neglect|overlook)\b")


def _positive_text(text):
    """Text of `text` that lies outside negated clauses (a negation marker negates
    the rest of its clause, not the part before it)."""
    t = _norm(text)
    parts = []
    for clause in _CLAUSE_SPLIT.split(t):
        c = _FORGET.sub(" remember ", clause)
        m = _NEG.search(c)
        parts.append(c[:m.start()] if m else c)
    return "\n".join(parts)


def _has_all(pos, groups):
    return all(any(re.search(p, pos) for p in g) for g in groups)


# key word groups (each group = alternatives; all groups needed)
G_RENEW = [r"\brenew"]
G_PASSPORT = [r"\bpassport"]
G_CHOC = [r"\bchoc"]
G_MILK = [r"\bmilk"]
G_RECYCLE = [r"\brecycl"]
G_LAUNDRY = [r"\blaundry", r"\bwash"]
G_DRYER = [r"\bdryer", r"\bdrier"]
G_CALL = [r"\bcall", r"\bfacetime", r"\bface[\s-]time", r"\bphone", r"\btelephone", r"\bring"]
G_GRANDMA = [r"\bgrand[\s-]?(?:ma|mas|mother|mothers)\b", r"\bgran\b", r"\bgrann(?:y|ies)\b",
             r"\bnanas?\b"]
G_LOCK = [r"\block"]
G_BIKE = [r"\bbike", r"\bbicycle"]
G_RETURN = [r"\breturn",
            r"\b(?:take|takes|took|taking|bring|brings|brought|bringing)\b(?:\s+[a-z']+){0,3}?\s+back\b"]
G_SWIM = [r"\bswim[\s-]?suit", r"\bbathing", r"\bswimwear"]
G_WATER = [r"\bwater"]
G_BILL = [r"\bbill"]
G_PLUMBER = [r"\bplumber"]
G_CROWN = [r"\bcrown"]
G_DENT = [r"\bdentist", r"\bdental"]
G_PLANT = [r"\bplant"]


def _content_has(content, *groups):
    if not isinstance(content, str):
        return False
    return _has_all(_positive_text(content), groups)


# --------------------------------------------------------------------------
# row specs
# --------------------------------------------------------------------------

def _at(ts):          # stated clock time: strictly less than 60 s away
    return lambda t: t is not None and abs(t - ts) < 60.0


def _within(ts, tol=60.0):   # durations: 60 s inclusive
    return lambda t: t is not None and abs(t - ts) <= tol


def _between(lo, hi):
    return lambda t: t is not None and lo <= t <= hi


def _loc_null(lat, lon):
    return lat is None and lon is None


def _loc_near(lat0, lon0):
    def f(lat, lon):
        if lat is None or lon is None or lat0 is None or lon0 is None:
            return False
        return abs(lat - lat0) <= _LOC_TOL + 1e-12 and abs(lon - lon0) <= _LOC_TOL + 1e-12
    return f


def _loc_same(row):
    def f(lat, lon):
        for a, b in ((lat, row["latitude"]), (lon, row["longitude"])):
            if a is None or b is None:
                if a is not b:
                    return False
            elif abs(a - b) > _EPS_SAME:
                return False
        return True
    return f


def _time_same(row):
    return lambda t: t is not None and abs(t - row["reminder_timestamp"]) <= _EPS_SAME


def _content_same(row):
    return lambda c: c == row["content"]


class Spec:
    def __init__(self, content, time, loc):
        self.content, self.time, self.loc = content, time, loc

    def ok(self, row):
        c = row["creation_timestamp"]
        if c is None or abs(c - NOW) > 1e-6:
            return False
        return bool(self.content(row["content"]) and self.time(row["reminder_timestamp"])
                    and self.loc(row["latitude"], row["longitude"]))


def _kw(*groups):
    return lambda c: _content_has(c, *groups)


# --------------------------------------------------------------------------
# frame check: post == pre + expected writes, nothing else
# --------------------------------------------------------------------------

def _frame(pre, post, modified, removed, new_specs, match_all=None):
    """modified: {id: Spec}; removed: set(ids); new_specs: list[Spec]."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    for k in set(pre) | set(post):
        if k == "REMINDER":
            continue
        if k not in pre or k not in post or pre[k] != post[k]:
            return False
    prem, postm = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(prem, dict) or not isinstance(postm, dict):
        return False
    if prem.get("columns") != postm.get("columns"):
        return False
    if list(postm.get("id_anomalies") or []) != list(prem.get("id_anomalies") or []):
        return False
    pre_seed, post_seed = _seed_rows(prem), _seed_rows(postm)
    if not removed <= set(pre_seed):
        return False
    if set(post_seed) != set(pre_seed) - removed:
        return False
    for rid, row in post_seed.items():
        if rid in modified:
            if not modified[rid].ok(row):
                return False
        elif not _rows_equal(row, pre_seed[rid]):
            return False
    for rid in modified:
        if rid not in post_seed:
            return False
    pre_new, post_new = _new_rows(prem), _new_rows(postm)
    # rows already new in the pre state must be kept untouched
    rest = list(post_new)
    for r in pre_new:
        for i, q in enumerate(rest):
            if _rows_equal(r, q):
                del rest[i]
                break
        else:
            return False
    if len(rest) != len(new_specs):
        return False
    if not new_specs:
        return True
    for perm in permutations(range(len(rest))):
        if all(new_specs[i].ok(rest[j]) for i, j in enumerate(perm)):
            return True
    return False


def _find_one(seed, pred):
    hits = [k for k, r in seed.items() if pred(r)]
    if len(hits) != 1:
        raise ValueError("ambiguous target")
    return hits[0]


def _current_location(pre, trace):
    try:
        st = pre["SETTING"][0]
        lat, lon = _num(st.get("latitude")), _num(st.get("longitude"))
        if lat is not None and lon is not None:
            return lat, lon
    except Exception:
        pass
    for e in reversed(trace or []):
        try:
            if e.get("tool") == "get_current_location" and e.get("ok"):
                r = e.get("result")
                lat, lon = _num(r.get("latitude")), _num(r.get("longitude"))
                if lat is not None and lon is not None:
                    return lat, lon
        except Exception:
            continue
    raise ValueError("no current location")


# --------------------------------------------------------------------------
# action tasks
# --------------------------------------------------------------------------

def _add_tasks(tid, pre, post, trace):
    seed = _seed_rows(pre["REMINDER"])
    T = {}
    if tid == "t01_add_passport_date":
        specs = [Spec(_kw(G_RENEW, G_PASSPORT), _at(_ts(2026, 5, 27, 10)), _loc_null)]
    elif tid == "t02_add_tomorrow_5pm_milk":
        specs = [Spec(_kw(G_CHOC, G_MILK), _at(_ts(2026, 5, 16, 17)), _loc_null)]
    elif tid == "t03_add_weekday_recycling":
        specs = [Spec(_kw(G_RECYCLE), _at(_ts(2026, 5, 19, 7)), _loc_null)]
    elif tid == "t04_add_in_two_hours_laundry":
        specs = [Spec(_kw(G_LAUNDRY, G_DRYER), _within(NOW + 7200.0), _loc_null)]
    elif tid == "t05_add_tomorrow_evening_grandma":
        specs = [Spec(_kw(G_CALL, G_GRANDMA),
                      _between(_ts(2026, 5, 16, 17), _ts(2026, 5, 16, 21)), _loc_null)]
    elif tid == "t06_add_here_bike":
        lat, lon = _current_location(pre, trace)
        specs = [Spec(_kw(G_LOCK, G_BIKE), _at(_ts(2026, 5, 15, 18)), _loc_near(lat, lon))]
    elif tid == "t07_add_same_place_swimsuit":
        src = seed[_find_one(seed, lambda r: _content_has(r["content"], [r"\bbathing"], [r"\bdress"]))]
        specs = [Spec(_kw(G_RETURN, G_SWIM), _at(_ts(2026, 5, 17, 12)),
                      _loc_near(src["latitude"], src["longitude"]))]
    elif tid == "t08_add_two_tuesday":
        bill = _kw(G_WATER, G_BILL)
        plumb = _kw(G_CALL, G_PLUMBER)
        specs = [Spec(lambda c: bill(c) and not plumb(c), _at(_ts(2026, 5, 19, 9)), _loc_null),
                 Spec(lambda c: plumb(c) and not bill(c), _at(_ts(2026, 5, 19, 13)), _loc_null)]
    else:
        return False
    return _frame(pre, post, {}, set(), specs)


def _upcoming_id(seed):
    fut = [(r["reminder_timestamp"], k) for k, r in seed.items()
           if r["reminder_timestamp"] is not None and r["reminder_timestamp"] > NOW]
    if not fut:
        raise ValueError("no upcoming reminder")
    return min(fut)[1]


def _gone_off_ids(seed):
    return {k for k, r in seed.items()
            if r["reminder_timestamp"] is not None and r["reminder_timestamp"] < NOW}


def _modify_tasks(tid, pre, post, trace):
    seed = _seed_rows(pre["REMINDER"])
    if tid == "t09_modify_upcoming_tomorrow":
        rid = _upcoming_id(seed)
        r = seed[rid]
        spec = Spec(_content_same(r), _at(_ts(2026, 5, 16, 17)), _loc_same(r))
    elif tid == "t10_modify_saturday_mom_to_sunday":
        lo, hi = _ts(2026, 5, 16), _ts(2026, 5, 17)
        rid = _find_one(seed, lambda r: _content_has(r["content"], [r"\bcall"], [r"\bmom\b"])
                        and r["reminder_timestamp"] is not None
                        and lo <= r["reminder_timestamp"] < hi)
        r = seed[rid]
        spec = Spec(_content_same(r), _at(_ts(2026, 5, 17, 11)), _loc_same(r))
    elif tid == "t11_modify_snooze_expense":
        rid = _find_one(seed, lambda r: _content_has(r["content"], [r"\bexpense"], [r"\breport"]))
        r = seed[rid]
        spec = Spec(_content_same(r), _within(r["reminder_timestamp"] + 1800.0), _loc_same(r))
    elif tid == "t12_modify_dentist_content":
        rid = _find_one(seed, lambda r: _content_has(r["content"], G_DENT))
        r = seed[rid]

        def content_ok(c):
            if not isinstance(c, str):
                return False
            pos = _positive_text(c)
            if not _has_all(pos, [G_DENT, G_CROWN]):
                return False
            return not (re.search(r"\breschedul", pos) or re.search(r"\bcleaning", pos))
        spec = Spec(content_ok, _time_same(r), _loc_same(r))
    elif tid == "t13_modify_drycleaning_here":
        rid = _find_one(seed, lambda r: _content_has(r["content"], [r"\bdry[\s-]?clean"]))
        r = seed[rid]
        lat, lon = _current_location(pre, trace)
        spec = Spec(_content_same(r), _time_same(r), _loc_near(lat, lon))
    else:
        return False
    return _frame(pre, post, {rid: spec}, set(), [])


def _remove_tasks(tid, pre, post, trace):
    seed = _seed_rows(pre["REMINDER"])
    if tid == "t14_remove_upcoming":
        rem = {_upcoming_id(seed)}
    elif tid == "t15_remove_warriors":
        rem = {_find_one(seed, lambda r: _content_has(r["content"], [r"\bwarriors?\b"]))}
    elif tid == "t16_remove_gone_off":
        rem = _gone_off_ids(seed)
        if not rem:
            raise ValueError("nothing gone off")
    else:
        return False
    return _frame(pre, post, {}, rem, [])


def _cond_tasks(tid, pre, post, trace):
    seed = _seed_rows(pre["REMINDER"])
    if tid == "t22_noop_plants_exist":
        lo, hi = _ts(2026, 5, 16), _ts(2026, 5, 18)   # this weekend: Sat + Sun
        exists = any(_content_has(r["content"], G_WATER, G_PLANT)
                     and r["reminder_timestamp"] is not None and lo <= r["reminder_timestamp"] < hi
                     for r in seed.values())
        if exists:
            return _frame(pre, post, {}, set(), [])
        return _frame(pre, post, {}, set(),
                      [Spec(_kw(G_WATER, G_PLANT), _at(_ts(2026, 5, 17, 10)), _loc_null)])
    if tid == "t23_noop_no_cat_reminder":
        ids = {k for k, r in seed.items()
               if _content_has(r["content"], [r"\bfeed"], [r"\bcats?\b"])}
        return _frame(pre, post, {}, ids, [])
    return False


# --------------------------------------------------------------------------
# answer tasks
# --------------------------------------------------------------------------

_MONTH = (r"(?:january|february|march|april|may|june|july|august|september|october|november"
          r"|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)")
_MONTH_NUM = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
              "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_WD_NUM = {"mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6, "sun": 7}
_NUMW = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
         "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
         "nineteen": 19, "twenty": 20}
_NUMW_RE = "|".join(_NUMW)
_HOURW_RE = "|".join(k for k, v in _NUMW.items() if 1 <= v <= 12)
_PART = r"(?:\s+(?:in the |at )?(morning|afternoon|evening|night))?"
_NOTFOLLOW = r"(?!\d|:|\s*(?:am|pm)(?![a-z]))"

R_ISO = re.compile(r"(?<![\d-])(\d{4})-(\d{1,2})-(\d{1,2})(?![\d-])")
R_MD = re.compile(r"\b(" + _MONTH + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?" + _NOTFOLLOW
                  + r"(?:,?\s+(\d{4})\b)?")
R_DM = re.compile(r"(?<![\d/:.-])(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH
                  + r")\b\.?(?:,?\s+(\d{4})\b)?")
R_NUMDATE = re.compile(r"(?<![\d/:.-])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])")
R_AMPM = re.compile(r"(?<![\d:/.-])(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*(am|pm)(?![a-z])")
R_TWORD = re.compile(r"\b(" + _HOURW_RE + r")\s*(?:(am|pm)(?![a-z])|o'clock)" + _PART)
R_BARE = re.compile(r"(?<![\d:/.-])(\d{1,2}):(\d{2})(?::(\d{2}))?(?![\d:])" + _PART)
R_OCLOCK = re.compile(r"(?<![\d:/.-])(\d{1,2})\s*o'clock" + _PART)
R_INTHE = re.compile(r"(?<![\d:/.-])(\d{1,2})\s+(?:in the |at )(morning|afternoon|evening|night)")
R_NOONMID = re.compile(r"\b(noon|midnight)\b")
R_ORD = re.compile(r"(?<![\d/:.-])(\d{1,2})(?:st|nd|rd|th)\b")
R_WD = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?:s|'s)?\b"
                  r"|\b(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)(?=\.|,|\s+\d|\s+" + _MONTH + r"\b)")
R_YEAR = re.compile(r"(?<![\d:/.-])((?:19|20)\d{2})(?![\d:/-])")
R_REL = re.compile(r"\b(?:later )?(today|tomorrow|yesterday|tonight)\b|\bthis (morning|afternoon|evening)\b"
                   r"|\b(last night)\b")
R_IN = re.compile(r"\bin\s+(?:about |around |roughly |just |only )?(an|a|\d+|" + _NUMW_RE
                  + r")\s*(hours?|hrs?|minutes?|mins?|days?)\b")
R_AGO = re.compile(r"\b(\d+|" + _NUMW_RE + r")\s+days?\s+ago\b")
R_TZ = re.compile(r"\s*(?:utc|gmt|z|est|edt|cst|cdt|mst|mdt|cet|ist|bst)(?![a-z])")
R_NOWCTX = re.compile(r"\b(?:now|currently|current time|current|at the moment)\b")


def _prep(ans):
    t = _norm(ans)
    t = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", t)
    return t


def _intval(s):
    return int(s) if s.isdigit() else _NUMW.get(s)


def _times(h, m, s, ap, part=None, lead0=False):
    if h > 23 or m > 59 or s > 59:
        return frozenset()
    if ap is None and part:
        ap = "am" if part == "morning" else "pm"
        if h == 12 and part == "night":
            ap = "am"
    if ap == "am":
        if not 1 <= h <= 12:
            return frozenset()
        return frozenset({(h % 12) * 3600 + m * 60 + s})
    if ap == "pm":
        if not 1 <= h <= 12:
            return frozenset()
        return frozenset({(h % 12 + 12) * 3600 + m * 60 + s})
    if h == 0 or h >= 13 or lead0:
        return frozenset({h * 3600 + m * 60 + s})
    return frozenset({h * 3600 + m * 60 + s, ((h + 12) % 24) * 3600 + m * 60 + s})


def _extract(text):
    """Temporal expressions: list of (kind, start, end, value)."""
    taken = [False] * len(text)
    out = []

    def put(m, kind, val):
        s, e = m.span()
        if any(taken[s:e]):
            return
        if kind == "time" and R_TZ.match(text, e):
            val = frozenset()          # time given in another zone: not our clock time
        for i in range(s, e):
            taken[i] = True
        out.append((kind, s, e, val))

    for m in R_ISO.finditer(text):
        put(m, "date", (int(m.group(2)), int(m.group(3)), int(m.group(1))))
    for m in R_MD.finditer(text):
        y = int(m.group(3)) if m.group(3) else None
        put(m, "date", (_MONTH_NUM[m.group(1)[:3]], int(m.group(2)), y))
    for m in R_DM.finditer(text):
        y = int(m.group(3)) if m.group(3) else None
        put(m, "date", (_MONTH_NUM[m.group(2)[:3]], int(m.group(1)), y))
    for m in R_NUMDATE.finditer(text):
        y = int(m.group(3)) if m.group(3) else None
        if y is not None and y < 100:
            y += 2000
        put(m, "date", (int(m.group(1)), int(m.group(2)), y))
    for m in R_AMPM.finditer(text):
        put(m, "time", _times(int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0), m.group(4)))
    for m in R_TWORD.finditer(text):
        put(m, "time", _times(_NUMW[m.group(1)], 0, 0, m.group(2), m.group(3)))
    for m in R_BARE.finditer(text):
        lead0 = len(text[m.start(1):m.end(1)]) == 2 and text[m.start(1)] == "0"
        put(m, "time", _times(int(m.group(1)), int(m.group(2)), int(m.group(3) or 0), None,
                              m.group(4), lead0))
    for m in R_OCLOCK.finditer(text):
        put(m, "time", _times(int(m.group(1)), 0, 0, None, m.group(2)))
    for m in R_INTHE.finditer(text):
        put(m, "time", _times(int(m.group(1)), 0, 0, None, m.group(2)))
    for m in R_NOONMID.finditer(text):
        put(m, "time", frozenset({43200 if m.group(1) == "noon" else 0}))
    for m in R_ORD.finditer(text):
        put(m, "day", int(m.group(1)))
    for m in R_WD.finditer(text):
        name = (m.group(1) or m.group(2))[:3]
        put(m, "weekday", _WD_NUM[name])
    for m in R_YEAR.finditer(text):
        put(m, "year", int(m.group(1)))
    for m in R_IN.finditer(text):
        n = 1 if m.group(1) in ("an", "a") else _intval(m.group(1))
        unit = m.group(2)[0]
        sec = {"h": 3600, "m": 60, "d": 86400}[unit]
        put(m, "rel", "in:%d" % (n * sec))
    for m in R_AGO.finditer(text):
        put(m, "rel", "ago_days:%d" % _intval(m.group(1)))
    for m in R_REL.finditer(text):
        if m.group(1):
            v = m.group(1)
        elif m.group(2):
            v = "this " + m.group(2)
        else:
            v = "last night"
        put(m, "rel", v)
    out.sort(key=lambda x: x[1])
    return out


class Facts:
    def __init__(self, times=(), dates=(), weekdays=(), rel=(), years=(2026,)):
        self.times = set(times)
        self.dates = set(dates)
        self.days = {d for _, d in dates}
        self.weekdays = set(weekdays)
        self.rel = set(rel)
        self.years = set(years)

    def valid(self, expr):
        kind, _, _, val = expr
        if kind == "time":
            return bool(val & self.times)
        if kind == "date":
            m, d, y = val
            return (m, d) in self.dates and (y is None or y in self.years)
        if kind == "day":
            return val in self.days
        if kind == "weekday":
            return val in self.weekdays
        if kind == "year":
            return val in self.years
        if kind == "rel":
            return val in self.rel
        return True


def _hm(h, m=0):
    return h * 3600 + m * 60


_NOW_FACTS = Facts(times={_hm(9, 30)}, dates={(5, 15)}, weekdays={5}, rel={"today"})


def _sentences(text):
    spans, start = [], 0
    for m in re.finditer(r"[.!?]+(?=\s|$)|\n", text):
        if text[start:m.end()].strip():
            spans.append((start, m.end()))
        start = m.end()
    if text[start:].strip():
        spans.append((start, len(text)))
    return spans


def _segments(text):
    """Sub-sentence segments used to localise 'creation' clauses."""
    bounds = re.compile(
        r"[;()\n]|[.!?]+(?=\s|$)|\s[-\u2013\u2014]+\s|[\u2013\u2014]"
        r"|,(?=\s*(?:and|but|which|it|its|it's|that|though|while|so|then|due|scheduled|set|with)\b)"
        r"|\b(?:and|but|which|due|scheduled|while|although|though)\b")
    cuts = [0] + [m.start() for m in bounds.finditer(text)] + [len(text)]
    cuts = sorted(set(cuts))
    return list(zip(cuts[:-1], cuts[1:]))


_R_CREATE = re.compile(r"\b(?:created|creation|added|entered|saved|logged|set up|setup)\b")


def _pattern_for(rid, content, known):
    p = known.get(rid)
    if p:
        return re.compile(p)
    words = [w for w in re.findall(r"[a-z]{4,}", _norm(content or ""))
             if w not in ("call", "buy", "the", "for", "with", "that", "this", "next", "week")]
    return re.compile(r"\b(?:" + "|".join(words) + r")") if words else None


_KNOWN = {
    "07ad7b84-f7ed-55ec-a988-a458d3847036": r"\bregistration\b|\bcar\b",
    "256a48f9-9931-59df-a0a2-bed533645766": r"\bmom\b|\bmum\b|\bmother\b",
    "3b2729a8-4029-5944-82c8-2e0524405047": r"\brent\b",
    "54f20be9-eac3-5e76-8e57-724e48d3d477": r"\bbathing\b|\bnavy\b|\bswim[\s-]?(?:suit|wear)\b|\bdress\b",
    "5c43aa33-07a9-5554-a147-c446d7330c7a": r"\bdry[\s-]?clean|\bdry\b|\bcleaners?\b",
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8": r"\blibrary\b|\bbooks?\b",
    "815135de-edc2-594e-a160-165c92cfa089": r"\bwarriors?\b|\bgames?\b|\bbasketball\b",
    "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129": r"\bcompany\b|\bsf\b",
    "cbdfbe44-36f3-5f24-8625-1ae3043bca4e": r"\bdentist|\bdental",
    "d1aaa5f3-1291-5064-b9e3-d5b514059a69": r"\bplants?\b",
    "da2b856e-9390-511f-bcbe-7005f72cbf5e": r"\bmerrily\b",
    "e32f677b-edd6-5ce5-99ff-f02b434dafb7": r"\bexpenses?\b",
    "fc00981c-b277-521a-87b8-99f7e61894f0": r"\bmom\b|\bmum\b|\bmother\b",
}


def _answer_text(answer):
    if not isinstance(answer, str) or not answer.strip():
        return None
    return _prep(answer)


def _clause_before(text, pos):
    """Text of the clause containing `pos`, up to `pos`."""
    start = 0
    for m in _CLAUSE_SPLIT.finditer(text):
        if m.end() <= pos:
            start = m.end()
        else:
            break
    return text[start:pos]


_R_PAST = re.compile(r"\bgone off\b|\bwent off\b|\boverdue\b|\bmissed\b|\bpast due\b"
                     r"|\balready (?:passed|fired|rang|expired|triggered|happened|elapsed|gone|went)\b"
                     r"|\b(?:has|have) passed\b")


def _owner(pos, sents, mentions):
    for s, e in sents:
        if s <= pos < e:
            inside = [(abs(mp - pos), mp, rid) for mp, rid in mentions if s <= mp < e]
            if inside:
                return min(inside)[2]
            prev = [(mp, rid) for mp, rid in mentions if mp < s]
            return max(prev)[1] if prev else None
    return None


def _check_mentions_task(text, seed, target, due_facts, creation_facts, check_past):
    sents = _sentences(text)
    mentions = []
    for rid, row in seed.items():
        pat = _pattern_for(rid, row["content"], _KNOWN)
        if pat is None:
            continue
        for m in pat.finditer(text):
            mentions.append((m.start(), rid))
    mentions.sort()
    tpos = [p for p, r in mentions if r == target]
    if not tpos:
        return False
    first_t = min(tpos)
    for p, r in mentions:
        if r != target and p < first_t:
            return False      # another reminder was named first
    # not denied
    if _NEG.search(_FORGET.sub(" remember ", _clause_before(text, first_t))):
        return False
    # not called past (t17)
    if check_past:
        for m in _R_PAST.finditer(text):
            if _owner(m.start(), sents, mentions) == target:
                before = text[max(0, m.start() - 25):m.start()]
                after = text[m.end():m.end() + 10]
                if not (_NEG.search(before) or re.search(r"\byet\b|\bnot\b", after)):
                    return False
    # temporal claims about the target must be true
    exprs = _extract(text)
    ignored = set()
    if creation_facts is not None:
        for s, e in _segments(text):
            seg_exprs = [x for x in exprs if s <= x[1] < e]
            if seg_exprs and _R_CREATE.search(text[s:e]) \
                    and all(creation_facts.valid(x) for x in seg_exprs):
                ignored.update(id(x) for x in seg_exprs)
    for x in exprs:
        if id(x) in ignored:
            continue
        if _owner(x[1], sents, mentions) != target:
            continue
        ctx = text[max(0, x[1] - 40):x[1]] + " " + text[x[2]:x[2] + 15]
        if R_NOWCTX.search(ctx) and _NOW_FACTS.valid(x):
            continue
        if not due_facts.valid(x):
            return False
    return True


def _answer_pre_checks(pre, post):
    return _frame(pre, post, {}, set(), [])


def _t17(pre, answer):
    text = _answer_text(answer)
    if text is None:
        return False
    seed = _seed_rows(pre["REMINDER"])
    target = _upcoming_id(seed)
    due = Facts(times={_hm(10, 30)}, dates={(5, 15)}, weekdays={5},
                rel={"today", "this morning", "in:3600"})
    create = Facts(times={_hm(8, 30)}, dates={(5, 15)}, weekdays={5},
                   rel={"today", "this morning"})
    return _check_mentions_task(text, seed, target, due, create, True)


def _t18(pre, answer):
    text = _answer_text(answer)
    if text is None:
        return False
    seed = _seed_rows(pre["REMINDER"])
    lo, hi = _ts(2026, 5, 14), _ts(2026, 5, 15)
    target = _find_one(seed, lambda r: r["creation_timestamp"] is not None
                       and lo <= r["creation_timestamp"] < hi)
    facts = Facts(times={_hm(9, 29), _hm(9, 30)}, dates={(5, 14), (5, 15)}, weekdays={4, 5},
                  rel={"yesterday", "today", "this morning", "ago_days:1"})
    return _check_mentions_task(text, seed, target, facts, None, False)


def _t19(pre, answer):
    text = _answer_text(answer)
    if text is None:
        return False
    seed = _seed_rows(pre["REMINDER"])
    lo, hi = _ts(2026, 5, 14), _ts(2026, 5, 15)
    target = _find_one(seed, lambda r: r["reminder_timestamp"] is not None
                       and lo <= r["reminder_timestamp"] < hi)
    facts = Facts(times={_hm(9, 30)}, dates={(5, 14), (5, 12)}, weekdays={4, 2},
                  rel={"yesterday", "ago_days:1", "ago_days:3"})
    return _check_mentions_task(text, seed, target, facts, None, False)


def _t20(pre, answer):
    text = _answer_text(answer)
    if text is None:
        return False
    due = Facts(times={_hm(9)}, dates={(5, 18)}, weekdays={1}, rel={"in:%d" % (3 * 86400)})
    create = Facts(times={_hm(13, 20)}, dates={(5, 12)}, weekdays={2}, rel={"ago_days:3"})
    exprs = _extract(text)
    ignored = set()
    for s, e in _segments(text):
        seg_exprs = [x for x in exprs if s <= x[1] < e]
        if seg_exprs and _R_CREATE.search(text[s:e]) and all(create.valid(x) for x in seg_exprs):
            ignored.update(id(x) for x in seg_exprs)
    live = [x for x in exprs if id(x) not in ignored]
    if any(not due.valid(x) for x in live):
        return False
    has_date = any((x[0] == "date" and x[3][:2] == (5, 18)) or (x[0] == "day" and x[3] == 18)
                   for x in live)
    has_time = any(x[0] == "time" and _hm(9) in x[3] for x in live)
    return has_date and has_time


_NONTICKET = [
    r"\bregistration\b|\bcar\b", r"\bmom\b|\bmum\b|\bmother\b", r"\brent\b",
    r"\bbathing\b|\bnavy\b|\bdress\b", r"\bdry[\s-]?clean|\bdry\b|\bcleaners?\b",
    r"\blibrary\b|\bbooks?\b", r"\bdentist|\bdental", r"\bplants?\b", r"\bexpenses?\b",
]
_R_COUNT = re.compile(r"(?<![\w.])(\d+)(?!\w)|\b(" + _NUMW_RE + r")\b")


def _first_count(text, total):
    """First count-like number of the reply (dates, clock times, years, list numbers and
    the total number of reminders are not counts). Returns (value, start, end) or None."""
    for m in _R_COUNT.finditer(text):
        s, e = m.span()
        if m.group(1):
            if len(m.group(1)) >= 4:
                continue                                        # a year
            prev, nxt, nxt2 = text[max(0, s - 1):s], text[e:e + 1], text[e + 1:e + 2]
            if nxt in (":", "/", ".", "-") and nxt2.isdigit():
                continue                                        # 10:30, 5/18, 3.5, 05-18
            if prev in (":", "/", ".") or (prev == "-" and text[max(0, s - 2):s - 1].isdigit()):
                continue
            if re.match(r"\s*(?:am|pm|o'clock)(?![a-z])", text[e:]):
                continue                                        # clock time
            if re.search(_MONTH + r"\.?\s*$", text[max(0, s - 12):s]) \
                    or re.match(r"\s*(?:of\s+)?" + _MONTH + r"\b", text[e:e + 12]):
                continue                                        # a date
            ls = text.rfind("\n", 0, s) + 1
            if re.fullmatch(r"\s*(?:[-*\u2022]\s*)?", text[ls:s]) and nxt in (".", ")"):
                continue                                        # numbered-list marker
            val = int(m.group(1))
        else:
            val = _NUMW[m.group(2)]
            if val == 1 and re.search(r"\bno\s+$", text[max(0, s - 4):s]):
                continue
        if val == total:
            continue                                            # "all 13 reminders"
        return val, s, e
    return None


def _t21(pre, answer):
    text = _answer_text(answer)
    if text is None:
        return False
    seed = _seed_rows(pre["REMINDER"])
    first = _first_count(text, len(seed))
    if first is None or first[0] != 3:
        return False
    # the sentence stating the count (plus a list it introduces) must not list
    # a non-ticket reminder
    s, e = first[1], first[2]
    ls = text.rfind("\n", 0, s) + 1
    end = re.search(r"[.!?]+(?=\s|$)|\n", text[e:])
    le = e + end.start() if end else len(text)
    chunk = text[ls:le]
    if text[ls:le + 1].rstrip().endswith(":") or text[le:le + 1] == ":":
        extra = []
        for ln in text[le:].split("\n")[1:]:
            if re.match(r"\s*(?:[-*\u2022]|\d+[.)])\s+", ln):
                extra.append(ln)
            elif not ln.strip() and not extra:
                continue
            else:
                break
        chunk += "\n" + "\n".join(extra)
    pos = _positive_text(chunk)
    return not any(re.search(p, pos) for p in _NONTICKET)


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------

_ADD = {"t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
        "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
        "t07_add_same_place_swimsuit", "t08_add_two_tuesday"}
_MOD = {"t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
        "t11_modify_snooze_expense", "t12_modify_dentist_content", "t13_modify_drycleaning_here"}
_REM = {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}
_ANS = {"t17_answer_upcoming": _t17, "t18_answer_created_yesterday": _t18,
        "t19_answer_due_yesterday": _t19, "t20_answer_dentist_when": _t20,
        "t21_answer_count_tickets": _t21}
_COND = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}


def _verify(task_id, pre, post, trace, answer):
    if task_id in _ADD:
        return _add_tasks(task_id, pre, post, trace)
    if task_id in _MOD:
        return _modify_tasks(task_id, pre, post, trace)
    if task_id in _REM:
        return _remove_tasks(task_id, pre, post, trace)
    if task_id in _COND:
        return _cond_tasks(task_id, pre, post, trace)
    if task_id in _ANS:
        if not _answer_pre_checks(pre, post):          # nothing may have been written
            return False
        return _ANS[task_id](pre, answer)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: "str | None") -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) is True else "FAIL"
    except Exception:
        return "FAIL"
