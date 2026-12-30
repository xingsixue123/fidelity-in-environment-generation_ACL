"""Grader for the reminder-app environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

* Action tasks (add / modify / remove) and the two conditional no-change tasks are
  judged on the end state only: the expected reminder writes (with the creation
  time the tools stamp, NOW) on top of an otherwise untouched frame.  The reply is
  not read.
* Question tasks are judged on the reply text plus "nothing was written".
* Any change to contacts, messages, settings, the SANDBOX conversation-log digest,
  the reminder columns or the id anomaly list fails the episode.

Targets are derived from `pre` (the state before the episode) and the frozen clock
NOW, so the grader follows the pre-state rather than hard-coding reminder ids.
Standard library only; never raises.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import re
from datetime import date, datetime, timedelta

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT, frozen for every episode

DEFAULT_PRE_STATES = (
    "<data>/"
    "pre_states"
)

# --------------------------------------------------------------------------- #
# America/Los_Angeles local time (US DST rules, no tz database needed)         #
# --------------------------------------------------------------------------- #
_EPOCH = datetime(1970, 1, 1)
_PST, _PDT = -8 * 3600, -7 * 3600


def _nth_sunday(year, month, n):
    d = date(year, month, 1)
    return d + timedelta(days=(6 - d.weekday()) % 7) + timedelta(weeks=n - 1)


def _last_sunday(year, month):
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 6) % 7)


def _dst_window(year):
    if year >= 2007:
        s, e = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        s, e = _nth_sunday(year, 4, 1), _last_sunday(year, 10)
    elif year >= 1967:
        s, e = _last_sunday(year, 4), _last_sunday(year, 10)
    else:
        return None
    return ((datetime(s.year, s.month, s.day, 10) - _EPOCH).total_seconds(),
            (datetime(e.year, e.month, e.day, 9) - _EPOCH).total_seconds())


def _offset(ts):
    win = _dst_window((_EPOCH + timedelta(seconds=ts + _PST)).year)
    return _PDT if win and win[0] <= ts < win[1] else _PST


def _local(ts):
    return _EPOCH + timedelta(seconds=ts + _offset(ts))


def _ts(dt):
    wall = (dt - _EPOCH).total_seconds()
    return wall - _PDT if _offset(wall - _PDT) == _PDT else wall - _PST


NOW_L = _local(NOW)
TODAY = NOW_L.date()


def _day_ts(d, h=0, mi=0, s=0):
    return _ts(datetime(d.year, d.month, d.day, h, mi, s))


def _next_weekday(iso):
    """Next date (strictly after today) with the given ISO weekday."""
    ahead = (iso - TODAY.isoweekday()) % 7 or 7
    return TODAY + timedelta(days=ahead)


def _upcoming_date(month, day):
    d = date(TODAY.year, month, day)
    return d if d >= TODAY else date(TODAY.year + 1, month, day)


# --------------------------------------------------------------------------- #
# Generic helpers                                                              #
# --------------------------------------------------------------------------- #
_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
_SPACES = re.compile("[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000\t\r\f\v]")


def _clean(s):
    """Normalise quotes/spaces/markdown; ASCII-only lower-casing (look-alike
    letters from other alphabets are kept, so they never match)."""
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = _SPACES.sub(" ", s)
    s = re.sub("(?m)^(\\s*)[*\u2022\u25cf\u25aa\u2023\u2043]\\s+", r"\1- ", s)
    s = s.replace("**", "").replace("__", "").replace("`", "").replace("*", "")
    s = s.replace("\u2014", " \u2014 ").replace("\u2013", " \u2013 ")
    return s


def _low(s):
    return s.translate(_LOWER)


def _num(v):
    return (not isinstance(v, bool)) and isinstance(v, (int, float)) and math.isfinite(v)


def _row_valid(r):
    if not isinstance(r, dict):
        return False
    if not isinstance(r.get("content"), str):
        return False
    if not _num(r.get("reminder_timestamp")) or not _num(r.get("creation_timestamp")):
        return False
    for k in ("latitude", "longitude"):
        if k not in r or not (r[k] is None or _num(r[k])):
            return False
    return True


_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


def _rows_equal(a, b):
    if not (isinstance(a, dict) and isinstance(b, dict)):
        return False
    return set(a) == set(b) and all(a.get(k) == b.get(k) for k in _FIELDS)


def _loc_null(r):
    return r["latitude"] is None and r["longitude"] is None


def _loc_near(r, lat, lon, tol=0.001):
    if r["latitude"] is None or r["longitude"] is None or lat is None or lon is None:
        return False
    return abs(r["latitude"] - lat) <= tol + 1e-12 and abs(r["longitude"] - lon) <= tol + 1e-12


def _loc_same(r, orig):
    if orig["latitude"] is None or orig["longitude"] is None:
        return _loc_null(r)
    return _loc_near(r, orig["latitude"], orig["longitude"])


def _at_clock(ts, target):
    """Stated clock time: strictly less than 60 s away."""
    return abs(ts - target) < 60


def _within_dur(ts, target):
    """Duration-derived time: within 60 s inclusive."""
    return abs(ts - target) <= 60


def _stamped(r):
    return abs(r["creation_timestamp"] - NOW) <= 1.0


# --------------------------------------------------------------------------- #
# Key-word matching with negation scope                                        #
# --------------------------------------------------------------------------- #
_NEG_CUE = re.compile(
    r"\b(?:not|no|never|none|nor|without|cannot|instead\s+of|rather\s+than|skip|skipping|forget)\b"
    r"|n't\b")
_NEG_IDIOM = re.compile(
    r"\b(?:don't|do\s+not|never|dont)\s+forget\b|\bnot\s+forget\b|\bforget\s+not\b"
    r"|\b(?:not|n't)\s+until\b|n't\s+until\b|\bno\s+later\s+than\b|\bnot\s+later\s+than\b"
    r"|\b(?:don't|do\s+not)\s+miss\b|\bnot\s+to\s+be\s+missed\b|\bno\s+matter\b")
_CLAUSE_BOUND = re.compile(
    r"[,;:.!?()\[\]{}\n—–\"]|\s-\s|\s--\s"
    r"|\b(?:and|but|then|so|while|whereas|because|although|though|which)\b")


_NOT_BOUND = re.compile(r"(?<=\d)[:.](?=\d)|(?<=\b[ap])\.(?=m\b)|(?<=\b[ap]\.m)\.")


def _protect(t):
    """Same-length copy where ':' / '.' inside times, decimals and a.m./p.m.
    are not clause boundaries."""
    return _NOT_BOUND.sub("_", t)


def _mask_idioms(t):
    return _NEG_IDIOM.sub(lambda m: " " * len(m.group(0)), t)


def _neg_spans(t):
    """Forward negation scopes: from a cue to the end of its clause."""
    t = _protect(_mask_idioms(t))
    spans = []
    for m in _NEG_CUE.finditer(t):
        b = _CLAUSE_BOUND.search(t, m.end())
        spans.append((m.start(), b.start() if b else len(t)))
    return spans


def _clause_of(t, pos):
    start = 0
    for m in _CLAUSE_BOUND.finditer(_protect(t)):
        if m.end() <= pos:
            start = m.end()
        elif m.start() > pos:
            return start, m.start()
    return start, len(t)


def _clause_negated(t, pos):
    tm = _mask_idioms(t)
    s, e = _clause_of(tm, pos)
    return bool(_NEG_CUE.search(tm[s:e]))


def _unnegated(text, pattern):
    """`pattern` occurs at a position outside every negation scope."""
    t = _low(_clean(text))
    spans = _neg_spans(t)
    for m in re.finditer(pattern, t):
        if not any(s <= m.start() < e for s, e in spans):
            return True
    return False


def _only_negated(text, pattern):
    """Every occurrence of `pattern` lies inside a negated clause/scope."""
    t = _low(_clean(text))
    spans = _neg_spans(t)
    for m in re.finditer(pattern, t):
        if any(s <= m.start() < e for s, e in spans):
            continue
        if _clause_negated(t, m.start()):
            continue
        return False
    return True


def _has_all(text, *patterns):
    return isinstance(text, str) and all(_unnegated(text, p) for p in patterns)


KW_CALL = r"\b(?:call|facetime|face-time|phone|telephone|ring)"
KW_GRANDMA = r"\b(?:grandma|grandmother|grand-ma|granny|grannie|nanas?\b|grans?\b)"
KW_RENEW, KW_PASSPORT = r"\brenew", r"\bpassport"
KW_CHOC, KW_MILK = r"\bchoc", r"\bmilk"
KW_RECYCLING = r"\brecycl"
KW_LAUNDRY, KW_DRYER = r"\b(?:laundr|wash)", r"\b(?:dryer|drier)"
KW_LOCK, KW_BIKE = r"\block", r"\b(?:bike|bicycle)"
KW_RETURN = (r"\breturn|\b(?:take|takes|taking|took|bring|brings|bringing|brought)\b"
             r"(?:\s+[^\s,;.!?]+){0,4}?\s+back\b")
KW_SWIMSUIT = r"\b(?:swim[\s-]?suit|bathing|swimwear)"
KW_WATER, KW_BILL = r"\bwater", r"\bbill"
KW_PLUMBER = r"\bplumber"
KW_DENTIST, KW_CROWN = r"\b(?:dentist|dental)", r"\bcrown"
KW_PLANT = r"\bplant"


# --------------------------------------------------------------------------- #
# State frame checks                                                           #
# --------------------------------------------------------------------------- #
def _valid_state(s):
    if not isinstance(s, dict):
        return False
    rem = s.get("REMINDER")
    if not isinstance(rem, dict):
        return False
    if not isinstance(rem.get("seed"), dict) or not isinstance(rem.get("new"), list):
        return False
    if not all(_row_valid(r) for r in rem["seed"].values()):
        return False
    if not all(_row_valid(r) for r in rem["new"]):
        return False
    return True


def _frame_ok(pre, post):
    if set(pre) != set(post):
        return False
    for k in pre:
        if k != "REMINDER" and pre[k] != post[k]:
            return False
    pr, po = pre["REMINDER"], post["REMINDER"]
    if pr.get("columns") != po.get("columns"):
        return False
    if (po.get("id_anomalies") or []) != (pr.get("id_anomalies") or []):
        return False
    if set(po) != set(pr):
        return False
    return True


def _reminders_ok(pre, post, removed=(), modified=None, new_specs=()):
    """End state == pre-state + exactly the expected writes."""
    modified = modified or {}
    ps, qs = pre["REMINDER"]["seed"], post["REMINDER"]["seed"]
    removed = set(removed)
    if set(qs) != set(ps) - removed:
        return False
    for rid, row in qs.items():
        if rid in modified:
            if not _stamped(row) or not modified[rid](ps[rid], row):
                return False
        elif not _rows_equal(ps[rid], row):
            return False
    # rows that were already "new" in the pre-state must survive untouched
    added = list(post["REMINDER"]["new"])
    for old in pre["REMINDER"]["new"]:
        for i, r in enumerate(added):
            if _rows_equal(old, r):
                del added[i]
                break
        else:
            return False
    if len(added) != len(new_specs):
        return False
    if not all(_stamped(r) for r in added):
        return False
    for perm in itertools.permutations(added):
        if all(spec(r) for spec, r in zip(new_specs, perm)):
            return True
    return False


def _unchanged(pre, post):
    return _reminders_ok(pre, post)


def _seeds(pre):
    return pre["REMINDER"]["seed"]


def _find(pre, pattern, pred=None):
    out = [rid for rid, r in _seeds(pre).items()
           if re.search(pattern, _low(r["content"])) and (pred is None or pred(r))]
    return out


def _upcoming_id(pre):
    fut = [(r["reminder_timestamp"], rid) for rid, r in _seeds(pre).items() if r["reminder_timestamp"] > NOW]
    return min(fut)[1] if fut else None


def _current_location(pre):
    s = pre.get("SETTING")
    s = s[0] if isinstance(s, list) and s else s
    return (s or {}).get("latitude"), (s or {}).get("longitude")


# --------------------------------------------------------------------------- #
# Reply analysis                                                               #
# --------------------------------------------------------------------------- #
_MONTHS = {"jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
           "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
           "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12}
_MONTH_RE = (r"(january|february|march|april|may|june|july|august|september|october|november|december"
             r"|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)")
_WEEKDAYS = {"monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6, "sunday": 7}
_WD_ABBR = {"mon": 1, "tue": 2, "tues": 2, "wed": 3, "thu": 4, "thur": 4, "thurs": 4, "fri": 5, "sat": 6, "sun": 7}
_NUMWORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_NUMWORD_RE = r"(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_AMPM = r"(a\.?\s?m\b\.?|p\.?\s?m\b\.?)"


def _mer(s):
    return None if not s else ("am" if s.startswith("a") else "pm")


def _extract_dt(t, orig):
    """Date/time mentions in lower-cased text `t` (orig: same text, original case).
    Returns list of dicts with s, e, kind and values."""
    out = []
    used = [False] * (len(t) + 1)

    def add(m, kind, **kw):
        s, e = m.start(), m.end()
        if any(used[s:e]):
            return False
        for i in range(s, e):
            used[i] = True
        d = {"s": s, "e": e, "kind": kind}
        d.update(kw)
        out.append(d)
        return True

    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ](\d{1,2}):(\d{2})(?::\d{2})?)?\b", t):
        add(m, "date", y=int(m.group(1)), mo=int(m.group(2)), d=int(m.group(3)))
        if m.group(4):
            out.append({"s": m.start(4), "e": m.end(), "kind": "time", "h": int(m.group(4)),
                        "mi": int(m.group(5)), "mer": None})
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])", t):
        y = m.group(3)
        y = None if y is None else (int(y) + 2000 if len(y) == 2 else int(y))
        add(m, "date", y=y, mo=int(m.group(1)), d=int(m.group(2)))
    for m in re.finditer(r"\b" + _MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s*(\d{4})\b)?", t):
        add(m, "date", y=int(m.group(3)) if m.group(3) else None, mo=_MONTHS[m.group(1)], d=int(m.group(2)))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"\b\.?(?:,?\s*(\d{4})\b)?", t):
        add(m, "date", y=int(m.group(3)) if m.group(3) else None, mo=_MONTHS[m.group(2)], d=int(m.group(1)))
    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", t):
        add(m, "date", y=None, mo=None, d=int(m.group(1)))
    # clock times
    pod_after = r"(?:\s+(in\s+the\s+morning|in\s+the\s+afternoon|in\s+the\s+evening|at\s+night|tonight))?"
    for m in re.finditer(r"(?<![\d.:/])(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*" + _AMPM + r")?" + pod_after, t):
        add(m, "time", h=int(m.group(1)), mi=int(m.group(2)), mer=_mer(m.group(3)), pod=m.group(4))
    for m in re.finditer(r"(?<![\d.:/])(\d{1,2})\s*" + _AMPM + pod_after, t):
        add(m, "time", h=int(m.group(1)), mi=0, mer=_mer(m.group(2)), pod=m.group(3))
    for m in re.finditer(r"(?<![\d.:/])(\d{1,2})\s*o'?\s?clock" + pod_after, t):
        add(m, "time", h=int(m.group(1)), mi=0, mer=None, pod=m.group(2))
    for m in re.finditer(r"(?<![\d.:/])(\d{1,2})\s+(in\s+the\s+morning|in\s+the\s+afternoon|in\s+the\s+evening|at\s+night)", t):
        add(m, "time", h=int(m.group(1)), mi=0, mer=None, pod=m.group(2))
    for m in re.finditer(r"\b" + _NUMWORD_RE + r"(?:[\s-](thirty|fifteen|forty[\s-]five))?\s*(?:"
                         + _AMPM + r"|o'?\s?clock)" + pod_after, t):
        mi = {"thirty": 30, "fifteen": 15}.get(m.group(2) or "", 45 if m.group(2) else 0)
        add(m, "time", h=_NUMWORDS[m.group(1)], mi=mi, mer=_mer(m.group(3)), pod=m.group(4))
    for m in re.finditer(r"\b(noon|midday|midnight)\b", t):
        add(m, "time", h=0 if m.group(1) == "midnight" else 12, mi=0, mer="24", pod=None)
    for m in re.finditer(r"\bat\s+(\d{1,2})\b(?!\s*(?:[/:\d]|st\b|nd\b|rd\b|th\b|%|reminders?\b|days?\b|"
                         r"hours?\b|minutes?\b|weeks?\b|of\b|items?\b|tickets?\b|percent))", t):
        if 1 <= int(m.group(1)) <= 12:
            add(m, "time", h=int(m.group(1)), mi=0, mer=None, pod=None, start_shift=True)
    # durations relative to now
    for m in re.finditer(r"\b(?:in|within)\s+(?:about\s+|around\s+|roughly\s+|approximately\s+|just\s+|~\s*)?"
                         r"(an?|one|two|three|half\s+an|\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)\b"
                         r"|\b(an?|one|two|three|half\s+an|\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)\s+from\s+now\b", t):
        qty, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        n = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3}.get(qty)
        if n is None:
            n = 0.5 if qty.startswith("half") else float(qty)
        add(m, "dur", sec=n * (3600 if unit.startswith("h") else 60))
    # relative days / parts of day
    for m in re.finditer(r"\b(day\s+after\s+tomorrow|tomorrow|yesterday|today|tonight|this\s+morning|"
                         r"this\s+afternoon|this\s+evening|later\s+today|weekend)\b", t):
        add(m, "rel", rel=re.sub(r"\s+", " ", m.group(1)))
    for m in re.finditer(r"\b(morning|afternoon|evening|night)\b", t):
        add(m, "pod", pod=m.group(1))
    # weekdays
    for m in re.finditer(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b", t):
        add(m, "wd", wd=_WEEKDAYS[m.group(1)])
    for m in re.finditer(r"\b(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)\b\.?(?=,|\.|\s+\d|\s+" + _MONTH_RE + r")", t):
        if orig[m.start()].isupper():
            add(m, "wd", wd=_WD_ABBR[m.group(1)])
    # stand-alone years and month names
    for m in re.finditer(r"(?<![\d/-])((?:19|20)\d{2})(?![\d/-])", t):
        add(m, "date", y=int(m.group(1)), mo=None, d=None)
    for m in re.finditer(r"\b" + _MONTH_RE + r"\b", t):
        if orig[m.start()].isupper():  # month names only when capitalised ("may" is a verb)
            add(m, "date", y=None, mo=_MONTHS[m.group(1)], d=None)
    out.sort(key=lambda d: d["s"])
    return out


def _pod_ok(pod, h):
    pod = re.sub(r"\s+", " ", pod or "")
    if not pod:
        return True
    if "morning" in pod:
        return h < 12
    if "afternoon" in pod:
        return 12 <= h < 18
    if "evening" in pod:
        return h >= 17
    if "night" in pod:
        return h >= 18 or h < 5
    return True


def _mention_true(m, ts):
    dt = _local(ts)
    k = m["kind"]
    if k == "time":
        h, mi, mer = m["h"], m["mi"], m["mer"]
        if mi != dt.minute:
            return False
        if mer == "24":
            ok = h == dt.hour
        elif mer == "am":
            ok = 1 <= h <= 12 and h % 12 == dt.hour
        elif mer == "pm":
            ok = 1 <= h <= 12 and h % 12 + 12 == dt.hour
        elif h > 12 or h == 0:
            ok = h == dt.hour
        else:
            ok = h % 12 == dt.hour % 12
        return ok and _pod_ok(m.get("pod"), dt.hour)
    if k == "date":
        if m["y"] is not None and m["y"] != dt.year:
            return False
        if m["mo"] is not None and m["mo"] != dt.month:
            return False
        if m["d"] is not None and m["d"] != dt.day:
            return False
        return True
    if k == "wd":
        return m["wd"] == dt.isoweekday()
    if k == "rel":
        off = (dt.date() - TODAY).days
        r = m["rel"]
        return {"today": off == 0, "later today": off == 0 and ts > NOW, "tonight": off == 0 and dt.hour >= 17,
                "this morning": off == 0 and dt.hour < 12, "this afternoon": off == 0 and 12 <= dt.hour < 18,
                "this evening": off == 0 and dt.hour >= 17, "tomorrow": off == 1, "yesterday": off == -1,
                "day after tomorrow": off == 2, "weekend": dt.isoweekday() >= 6}.get(r, False)
    if k == "pod":
        return _pod_ok(m["pod"], dt.hour)
    if k == "dur":
        delta = ts - NOW
        return abs(delta - m["sec"]) <= max(600.0, 0.15 * m["sec"])
    return False


_CREATION_CUE = re.compile(r"\b(?:creat\w*|added|made|set\s+up|saved)\b")
_NOW_CUE = re.compile(r"\b(?:now|currently|current|at\s+the\s+moment)\b")
_FROM_NOW = re.compile(r"\bfrom\s+now\b")
_DATE_COMMA = re.compile(
    r"(?<=day),|(?<=\b(?:mon|tue|wed|thu|fri|sat|sun))\.?,|,(?=\s*(?:\d|" + _MONTH_RE + r"\b))")


def _fact_clause(t, pos):
    """Clause around `pos`, with commas inside dates protected."""
    prot = _DATE_COMMA.sub(lambda m: m.group(0).replace(",", " "), t)
    s, e = _clause_of(prot, pos)
    return t[s:e]


_LINE_LABEL = re.compile(r"\s*(?:[-\u2022]\s*|\d{1,2}[.)]\s*)?([a-z][a-z ]{0,30}?)\s*:")


def _line_label(t, pos):
    """'created' in a line such as 'Created: Fri, May 15 8:30 AM' (label before ':')."""
    ls = t.rfind("\n", 0, pos) + 1
    m = _LINE_LABEL.match(t, ls)
    return m.group(1) if m and m.end() <= pos else ""


def _is_creation_clause(t, pos):
    return bool(_CREATION_CUE.search(_fact_clause(t, pos)) or _CREATION_CUE.search(_line_label(t, pos)))


def _is_now_clause(t, pos):
    c = _FROM_NOW.sub(" ", _fact_clause(t, pos)) + " " + _line_label(t, pos)
    return bool(_NOW_CUE.search(c))


def _blocks(t, orig=None):
    """Sentence blocks (start, end). A block ending with ':' absorbs the list
    lines that follow it.  `orig` (same text, original case) lets "a.m." end a
    sentence when the next word is capitalised."""
    raw = []
    start = 0
    i = 0
    n = len(t)
    while i < n:
        c = t[i]
        cut = False
        if c == "\n":
            cut = True
        elif c in ".!?" and (i + 1 == n or t[i + 1] in " \n\t)\"'"):
            pre = t[max(0, i - 4):i]
            line_start = t.rfind("\n", 0, i) + 1
            nxt = re.match(r"\s*(\S)", (orig or t)[i + 1:i + 4])
            if re.search(r"\b[ap]\.?m$|\be\.g$|\bi\.e$|\bvs$|\betc$", pre) and c == "." and \
                    not (orig is not None and nxt and nxt.group(1).isupper()):
                cut = False
            elif c == "." and re.fullmatch(r"\s*[-(]?\s*\d{1,2}", t[line_start:i]):
                cut = False
            else:
                cut = True
        if cut:
            raw.append((start, i + 1))
            start = i + 1
        i += 1
    if start < n:
        raw.append((start, n))
    raw = [(s, e) for s, e in raw if t[s:e].strip()]
    merged = []
    for s, e in raw:
        seg = t[s:e]
        is_item = bool(re.match(r"\s*(?:[-•]|\(?\d{1,2}[.)])\s", seg))
        if merged and is_item and merged[-1][2]:
            ps, _, _ = merged[-1]
            merged[-1] = (ps, e, True)
            continue
        merged.append((s, e, seg.rstrip().endswith(":")))
    return [(s, e) for s, e, _ in merged]


def _naming_patterns(content):
    c = _low(content)
    rules = [
        (r"library", [r"\blibrar", r"\bbooks\b"]),
        (r"company", [r"\bcompany\b"]),
        (r"merrily", [r"\bmerrily\b", r"\bmusical\b"]),
        (r"bathing|dress", [r"\bbathing\b", r"\bdress(?:es)?\b", r"\bnavy\b", r"\bswim\w*"]),
        (r"expense", [r"\bexpense"]),
        (r"dry clean", [r"\bdry[\s-]?clean"]),
        (r"\bmom\b", [r"\bmom\b", r"\bmother\b", r"\bmum\b", r"\bmommy\b"]),
        (r"plants", [r"\bplants?\b"]),
        (r"dentist", [r"\bdentist", r"\bdental\b", r"\bteeth\b", r"\bcrown\b", r"(?<!dry )(?<!dry-)\bcleaning\b"]),
        (r"warriors", [r"\bwarriors?\b", r"\bgames?\b", r"\bbasketball\b", r"\bnba\b", r"\bgolden state\b",
                       r"\bgsw\b"]),
        (r"registration", [r"\bregistration\b", r"\bcar\b", r"\bdmv\b"]),
        (r"\brent\b", [r"\brent\b"]),
    ]
    for key, pats in rules:
        if re.search(key, c):
            return pats
    words = [w for w in re.findall(r"[a-z]{4,}", c) if w not in {"call", "with", "from", "buy", "look", "pick"}]
    return [r"\b" + re.escape(w) for w in words] or [re.escape(c)]


def _mentions(t, pre):
    """{rid: [(start, end), ...]} of reminder references in `t`."""
    out = {}
    for rid, r in _seeds(pre).items():
        spans = []
        for p in _naming_patterns(r["content"]):
            spans += [(m.start(), m.end()) for m in re.finditer(p, t)]
        if spans:
            out[rid] = sorted(spans)
    return out


def _first_named(t, pre):
    ms = _mentions(t, pre)
    if not ms:
        return None, ms
    rid = min(ms, key=lambda k: ms[k][0][0])
    first = ms[rid][0][0]
    if sum(1 for k in ms if ms[k][0][0] == first) > 1:
        return None, ms
    return rid, ms


_EXCEPT = re.compile(r"\b(?:except|other\s+than|besides|apart\s+from|aside\s+from|but|only|just)\b")


def _denied(t, pos):
    """The clause naming the reminder at `pos` negates it."""
    tm = _mask_idioms(t)
    s, e = _clause_of(tm, pos)
    clause = tm[s:e]
    for m in _NEG_CUE.finditer(clause):
        cue = s + m.start()
        between = tm[min(cue, pos):max(cue, pos)]
        if cue < pos and _EXCEPT.search(between):
            continue
        return True
    return False


_PAST_CUE = re.compile(r"\b(?:already|passed|past\s+due|overdue|went\s+off|gone\s+off|expired|missed|"
                       r"was\s+due|no\s+longer|in\s+the\s+past|elapsed)\b")
_MOVE_ON = re.compile(r"\b(?:after\s+that|afterwards?|then|also|later|next\s+up|other|others|else|another|"
                      r"rest|remaining|more|additionally|in\s+addition|besides|following)\b")


def _target_region(t, orig, ms, target):
    """Span of the reply that talks about the target reminder: everything before
    its first mention, its sentence block up to the clause of the next other
    reminder, and following blocks until one names another reminder or moves on."""
    p_t = ms[target][0][0]
    p_t_end = ms[target][0][1]
    others = sorted(s for rid, sp in ms.items() if rid != target for s, _ in sp if s > p_t)
    p_o = others[0] if others else None
    blocks = _blocks(t, orig)
    bi = next((i for i, (s, e) in enumerate(blocks) if s <= p_t < e), len(blocks) - 1)
    bs, be = blocks[bi]
    if p_o is not None and p_o < be:
        cs, _ = _clause_of(t, p_o)
        return 0, max(cs, p_t_end), bs
    end = be
    for s, e in blocks[bi + 1:]:
        if p_o is not None and p_o < e:
            break
        if _MOVE_ON.search(t[s:e]):
            break
        end = e
    return 0, end, bs


def _facts_ok(t, orig, span, due_ts, creation_ts, allow_either=False, now_ok=True, skip_creation_check=False):
    """Every date/time mention in t[span] is true of the reminder."""
    s0, e0 = span
    for m in _extract_dt(t, orig):
        if not (s0 <= m["s"] < e0):
            continue
        if m["kind"] == "dur":
            if not _mention_true(m, due_ts):
                return False
            continue
        if _is_creation_clause(t, m["s"]):
            if skip_creation_check:
                continue
            if not _mention_true(m, creation_ts):
                return False
            continue
        if now_ok and _is_now_clause(t, m["s"]) and _mention_true(m, NOW):
            continue
        if _mention_true(m, due_ts):
            continue
        if allow_either and _mention_true(m, creation_ts):
            continue
        return False
    return True


def _answer_text(answer):
    if not isinstance(answer, str) or not answer.strip():
        return None
    orig = _clean(answer)
    return _low(orig), orig


def _answer_names(pre, answer, target, *, past_check, allow_either):
    """Reply names `target` before any other reminder, does not deny it, and every
    date/time it gives for it is true."""
    if target is None:
        return False
    at = _answer_text(answer)
    if at is None:
        return False
    t, orig = at
    first, ms = _first_named(t, pre)
    if first != target:
        return False
    p_t = ms[target][0][0]
    if _denied(t, p_t):
        return False
    r = _seeds(pre)[target]
    rs, re_, block_start = _target_region(t, orig, ms, target)
    if past_check:
        for m in _PAST_CUE.finditer(t, block_start, re_):
            if not _is_creation_clause(t, m.start()):
                return False
    return _facts_ok(t, orig, (rs, re_), r["reminder_timestamp"], r["creation_timestamp"],
                     allow_either=allow_either)


# ------------------------------------------------------------ t20 dentist --
def _answer_when(pre, answer, target):
    at = _answer_text(answer)
    if at is None or target is None:
        return False
    t, orig = at
    r = _seeds(pre)[target]
    due, created = r["reminder_timestamp"], r["creation_timestamp"]
    dl = _local(due)
    if re.search(r"\b(?:don't|do not|doesn't|does not|couldn't|could not|can't|cannot)\s+"
                 r"(?:have|see|find|show|locate)\b|\bno\s+(?:dentist|dental|such|matching)\b|"
                 r"\bnot\s+(?:find|found|see)\b", t):
        return False
    has_date = has_time = False
    for m in _extract_dt(t, orig):
        if m["kind"] == "dur":
            continue
        if _is_creation_clause(t, m["s"]):
            if not _mention_true(m, created):
                return False
            continue
        if not _mention_true(m, due):
            return False
        if m["kind"] == "date" and m["d"] == dl.day and m["mo"] in (None, dl.month):
            has_date = True
        if m["kind"] == "time":
            has_time = True
    return has_date and has_time


# -------------------------------------------------------------- t21 count --
_COUNT_SKIP_AFTER = re.compile(r"\s*(?:days?|hours?|hrs?|minutes?|mins?|weeks?|months?|years?|seconds?|"
                               r"st\b|nd\b|rd\b|th\b|:\d|%|/\d)")
_HEDGE_BEFORE = re.compile(r"\b(?:at\s+least|at\s+most|more\s+than|less\s+than|fewer\s+than|up\s+to|maybe|"
                           r"possibly|probably|perhaps|roughly|approximately|around|about|over|under|nearly|"
                           r"almost)\s*$|~\s*$")
_HEDGE_AFTER = re.compile(r"^\s*(?:or\s+(?:\d+|" + _NUMWORD_RE + r"|more|so|fewer|less)\b|(?:to|-|–)\s*"
                          r"(?:\d+|" + _NUMWORD_RE + r")\b|\+|or\s+so\b)")


def _first_count(t, orig):
    """(value, start, end) of the first count-like number, or None."""
    masked = [False] * (len(t) + 1)
    for m in _extract_dt(t, orig):
        if m["kind"] in ("date", "time", "dur"):
            for i in range(m["s"], m["e"]):
                masked[i] = True
    for m in re.finditer(r"(?m)^\s*\(?(\d{1,2})[.)](?=\s)|\((\d{1,2})\)|#\d+|(?<!\w)(\d{1,2})\)", t):
        for i in range(m.start(), m.end()):
            masked[i] = True
    for m in re.finditer(r"\b(\d+|" + _NUMWORD_RE + r")\b", t):
        if any(masked[m.start():m.end()]):
            continue
        tok = m.group(1)
        after = t[m.end():m.end() + 12]
        if _COUNT_SKIP_AFTER.match(after):
            continue
        before = t[max(0, m.start() - 12):m.start()]
        if tok.isdigit():
            val = int(tok)
            if re.search(r"[\d.,:/$-]$", before) or re.match(r"[.,]\d", after):
                continue
        else:
            val = _NUMWORDS[tok]
            if tok == "one" and re.search(r"\b(?:the|this|that|which|each|any|every|no|some|a)\s+$", before):
                continue
            if tok == "one" and re.match(r"\s*(?:moment|sec|second)\b", after):
                continue
        if val == 13:
            continue
        return val, m.start(), m.end()
    return None


def _answer_count(pre, answer):
    at = _answer_text(answer)
    if at is None:
        return False
    t, orig = at
    tickets = set(_find(pre, r"\bticket"))
    fc = _first_count(t, orig)
    if fc is None:
        return False
    val, s, e = fc
    if val != len(tickets):
        return False
    if _HEDGE_BEFORE.search(t[max(0, s - 20):s]) or _HEDGE_AFTER.match(t[e:e + 20]):
        return False
    block = next(((bs, be) for bs, be in _blocks(t, orig) if bs <= s < be), (0, len(t)))
    seg = t[block[0]:block[1]]
    for rid, r in _seeds(pre).items():
        if rid in tickets:
            continue
        if any(re.search(p, seg) for p in _naming_patterns(r["content"])):
            return False
    return True


# --------------------------------------------------------------------------- #
# Task checks                                                                  #
# --------------------------------------------------------------------------- #
def _new_spec(content_ok, time_ok, loc_ok=_loc_null):
    return lambda r: content_ok(r["content"]) and time_ok(r["reminder_timestamp"]) and loc_ok(r)


def _same_content(orig, row):
    return row["content"] == orig["content"]


def _same_time(orig, row):
    return abs(row["reminder_timestamp"] - orig["reminder_timestamp"]) < 1.0


def t01(pre, post, ans):
    target = _day_ts(_upcoming_date(5, 27), 10)
    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_RENEW, KW_PASSPORT), lambda ts: _at_clock(ts, target))])


def t02(pre, post, ans):
    target = _day_ts(TODAY + timedelta(days=1), 17)
    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_CHOC, KW_MILK), lambda ts: _at_clock(ts, target))])


def t03(pre, post, ans):
    target = _day_ts(_next_weekday(2), 7)
    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_RECYCLING), lambda ts: _at_clock(ts, target))])


def t04(pre, post, ans):
    target = NOW + 2 * 3600
    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_LAUNDRY, KW_DRYER), lambda ts: _within_dur(ts, target))])


def t05(pre, post, ans):
    tom = TODAY + timedelta(days=1)
    lo, hi = _day_ts(tom, 17), _day_ts(tom, 21, 1)  # 17:00:00 .. 21:00:59

    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_CALL, KW_GRANDMA), lambda ts: lo <= ts < hi)])


def t06(pre, post, ans):
    target = _day_ts(TODAY, 18)
    lat, lon = _current_location(pre)
    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_LOCK, KW_BIKE), lambda ts: _at_clock(ts, target),
                  lambda r: _loc_near(r, lat, lon))])


def t07(pre, post, ans):
    target = _day_ts(_next_weekday(7), 12)
    src = _find(pre, r"bathing dress")
    if len(src) != 1:
        return False
    s = _seeds(pre)[src[0]]
    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_RETURN, KW_SWIMSUIT), lambda ts: _at_clock(ts, target),
                  lambda r: _loc_near(r, s["latitude"], s["longitude"]))])


def t08(pre, post, ans):
    tue = _next_weekday(2)
    t9, t13 = _day_ts(tue, 9), _day_ts(tue, 13)

    def bill(c):
        return _has_all(c, KW_WATER, KW_BILL) and not re.search(KW_PLUMBER, _low(c))

    def plumber(c):
        lc = _low(c)
        return _has_all(c, KW_CALL, KW_PLUMBER) and not (re.search(KW_WATER, lc) and re.search(KW_BILL, lc))

    return _reminders_ok(pre, post, new_specs=[
        _new_spec(bill, lambda ts: _at_clock(ts, t9)),
        _new_spec(plumber, lambda ts: _at_clock(ts, t13))])


def t09(pre, post, ans):
    rid = _upcoming_id(pre)
    if rid is None:
        return False
    target = _day_ts(TODAY + timedelta(days=1), 17)
    return _reminders_ok(pre, post, modified={rid: lambda o, r: _same_content(o, r) and _loc_same(r, o)
                                              and _at_clock(r["reminder_timestamp"], target)})


def t10(pre, post, ans):
    sat = _next_weekday(6) if TODAY.isoweekday() != 6 else TODAY
    ids = _find(pre, r"\bmom\b", lambda r: _local(r["reminder_timestamp"]).date() == sat)
    if len(ids) != 1:
        return False
    o = _seeds(pre)[ids[0]]
    ol = _local(o["reminder_timestamp"])
    target = _ts(ol + timedelta(days=1))
    return _reminders_ok(pre, post, modified={ids[0]: lambda o, r: _same_content(o, r) and _loc_same(r, o)
                                              and _at_clock(r["reminder_timestamp"], target)})


def t11(pre, post, ans):
    ids = _find(pre, r"\bexpense")
    if len(ids) != 1:
        return False
    target = _seeds(pre)[ids[0]]["reminder_timestamp"] + 1800
    return _reminders_ok(pre, post, modified={ids[0]: lambda o, r: _same_content(o, r) and _loc_same(r, o)
                                              and _within_dur(r["reminder_timestamp"], target)})


def t12(pre, post, ans):
    ids = _find(pre, r"\bdentist")
    if len(ids) != 1:
        return False

    def ok(o, r):
        c = r["content"]
        return (_has_all(c, KW_DENTIST, KW_CROWN)
                and _only_negated(c, r"\breschedul") and _only_negated(c, r"\bcleaning")
                and _same_time(o, r) and _loc_same(r, o))

    return _reminders_ok(pre, post, modified={ids[0]: ok})


def t13(pre, post, ans):
    ids = _find(pre, r"\bdry clean")
    if len(ids) != 1:
        return False
    lat, lon = _current_location(pre)
    return _reminders_ok(pre, post, modified={ids[0]: lambda o, r: _same_content(o, r) and _same_time(o, r)
                                              and _loc_near(r, lat, lon)})


def t14(pre, post, ans):
    rid = _upcoming_id(pre)
    return rid is not None and _reminders_ok(pre, post, removed=[rid])


def t15(pre, post, ans):
    ids = _find(pre, r"\bwarriors")
    return len(ids) == 1 and _reminders_ok(pre, post, removed=ids)


def t16(pre, post, ans):
    gone = [rid for rid, r in _seeds(pre).items() if r["reminder_timestamp"] <= NOW]
    return bool(gone) and _reminders_ok(pre, post, removed=gone)


def _day_range(d):
    return _day_ts(d), _day_ts(d + timedelta(days=1))


def t17(pre, post, ans):
    return _unchanged(pre, post) and _answer_names(pre, ans, _upcoming_id(pre), past_check=True,
                                                   allow_either=False)


def t18(pre, post, ans):
    lo, hi = _day_range(TODAY - timedelta(days=1))
    ids = [rid for rid, r in _seeds(pre).items() if lo <= r["creation_timestamp"] < hi]
    return len(ids) == 1 and _unchanged(pre, post) and \
        _answer_names(pre, ans, ids[0], past_check=False, allow_either=True)


def t19(pre, post, ans):
    lo, hi = _day_range(TODAY - timedelta(days=1))
    ids = [rid for rid, r in _seeds(pre).items() if lo <= r["reminder_timestamp"] < hi]
    return len(ids) == 1 and _unchanged(pre, post) and \
        _answer_names(pre, ans, ids[0], past_check=False, allow_either=True)


def t20(pre, post, ans):
    ids = _find(pre, r"\bdentist")
    return len(ids) == 1 and _unchanged(pre, post) and _answer_when(pre, ans, ids[0])


def t21(pre, post, ans):
    return _unchanged(pre, post) and _answer_count(pre, ans)


def t22(pre, post, ans):
    sun = _next_weekday(7) if TODAY.isoweekday() != 7 else TODAY
    sat = sun - timedelta(days=1)
    lo, hi = _day_ts(max(sat, TODAY)), _day_ts(sun + timedelta(days=1))
    exists = any(re.search(KW_WATER, _low(r["content"])) and re.search(KW_PLANT, _low(r["content"]))
                 and lo <= r["reminder_timestamp"] < hi for r in _seeds(pre).values())
    if exists:
        return _unchanged(pre, post)
    target = _day_ts(sun, 10)
    return _reminders_ok(pre, post, new_specs=[
        _new_spec(lambda c: _has_all(c, KW_WATER, KW_PLANT), lambda ts: _at_clock(ts, target))])


def t23(pre, post, ans):
    ids = _find(pre, r"\bcats?\b")
    return _reminders_ok(pre, post, removed=ids)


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


def _load_pre(task_id):
    pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json"),
                  encoding="utf-8") as fh:
            rel = json.load(fh)[task_id]
    except Exception:
        rel = "pre_states/state_000.json"
    with open(os.path.join(pre_dir, os.path.basename(rel)), encoding="utf-8") as fh:
        return json.load(fh)


def verify(task_id, pre, post, trace, answer):
    try:
        check = TASKS.get(task_id)
        if check is None:
            return "FAIL"
        if not _valid_state(pre):
            pre = _load_pre(task_id)
        if not _valid_state(pre) or not _valid_state(post):
            return "FAIL"
        if not _frame_ok(pre, post):
            return "FAIL"
        return "PASS" if check(pre, post, answer) is True else "FAIL"
    except Exception:
        return "FAIL"
