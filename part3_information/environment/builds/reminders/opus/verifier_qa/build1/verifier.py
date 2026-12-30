"""Grader for the reminder-app tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

* Action tasks (add / modify / remove) and the two conditional no-change tasks
  are judged on the end state only: the expected writes (with the creation time
  the tools stamp, i.e. the frozen clock) plus an otherwise untouched frame.
* Question-answering tasks are judged on the reply text and on nothing having
  been written.
* The trace is not reconciled with the state; failed calls never fail an episode.

Standard library only, deterministic, never raises.
"""

from __future__ import annotations

import bisect
import math
import re
from datetime import datetime, timedelta

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT, frozen device clock

# --------------------------------------------------------------------------
# time zone helpers (America/Los_Angeles, US rules since 2007)
# --------------------------------------------------------------------------

_EPOCH = datetime(1970, 1, 1)


def _nth_sunday(year, month, n):
    d = datetime(year, month, 1)
    first = d + timedelta(days=(6 - d.weekday()) % 7)
    return first + timedelta(days=7 * (n - 1))


def _offset_hours(utc):
    start = _nth_sunday(utc.year, 3, 2) + timedelta(hours=10)
    end = _nth_sunday(utc.year, 11, 1) + timedelta(hours=9)
    return -7 if start <= utc < end else -8


def _local(ts):
    utc = _EPOCH + timedelta(seconds=ts)
    return utc + timedelta(hours=_offset_hours(utc))


def _utc(ts):
    return _EPOCH + timedelta(seconds=ts)


def _ts(y, mo, d, h=0, mi=0, s=0):
    local = datetime(y, mo, d, h, mi, s)
    for off in (-7, -8):
        utc = local - timedelta(hours=off)
        if _offset_hours(utc) == off:
            return (utc - _EPOCH).total_seconds()
    return (local + timedelta(hours=8) - _EPOCH).total_seconds()


# --------------------------------------------------------------------------
# seed reminder ids
# --------------------------------------------------------------------------

CAR = "07ad7b84-f7ed-55ec-a988-a458d3847036"        # Renew car registration
MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"  # Call mom, Sat 05-23 11:00
RENT = "3b2729a8-4029-5944-82c8-2e0524405047"       # Pay rent
DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"      # navy bathing dress, today 10:30 (upcoming)
DRYCLEAN = "5c43aa33-07a9-5554-a147-c446d7330c7a"   # Pick up dry cleaning, today 18:30
LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"    # Return library books, Wed 05-13 18:00 (gone off)
WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"   # Warriors tickets, created Wed 05-13 21:10
COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"    # Company SF tickets, due Thu 05-14 09:30 (gone off)
DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"    # dentist, Mon 05-18 09:00
PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"     # Water the plants, Sun 05-17 10:00
MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"    # Merrily tickets, created Thu 05-14 09:30, due 09:29 today
EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"    # Submit expense report, today 16:00
MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"    # Call mom, Sat 05-16 11:00

CURRENT_LOCATION = (37.334606, -122.009102)
COORD_TOL = 0.001

# --------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _row_ok(r):
    if not isinstance(r, dict):
        return False
    if not isinstance(r.get("content"), str):
        return False
    if not _num(r.get("reminder_timestamp")) or not _num(r.get("creation_timestamp")):
        return False
    for k in ("latitude", "longitude"):
        v = r.get(k)
        if v is not None and not _num(v):
            return False
    return True


def _stamped(r):
    """Creation time equals the frozen clock (what add/modify stamp)."""
    return abs(r["creation_timestamp"] - NOW) <= 1.0


def _no_location(r):
    return r.get("latitude") is None and r.get("longitude") is None


def _at_location(r, lat, lon):
    la, lo = r.get("latitude"), r.get("longitude")
    if la is None or lo is None:
        return False
    return abs(la - lat) <= COORD_TOL and abs(lo - lon) <= COORD_TOL


def _same_location(r, pre_row):
    if pre_row.get("latitude") is None and pre_row.get("longitude") is None:
        return _no_location(r)
    return _at_location(r, pre_row["latitude"], pre_row["longitude"])


def _norm_content(s):
    s = re.sub(r"\s+", " ", s.replace("’", "'")).strip().casefold()
    return s.rstrip(".! ")


def _same_content(r, pre_row):
    return _norm_content(r["content"]) == _norm_content(pre_row["content"])


def _clock_ok(ts, target):
    """A stated clock time: strictly less than 60 s away."""
    return abs(ts - target) < 60.0


def _duration_ok(ts, target):
    """A duration-derived time: within 60 s inclusive."""
    return abs(ts - target) <= 60.0


# --------------------------------------------------------------------------
# frame check
# --------------------------------------------------------------------------


def _frame(pre, post, modified=(), removed=()):
    """Return the post 'new' rows if everything outside the expected writes is
    untouched, else None."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    if set(pre.keys()) != set(post.keys()):
        return None
    for k in pre:
        if k != "REMINDER" and pre[k] != post[k]:
            return None  # contacts, messages, settings, conversation log (SANDBOX)
    pr, po = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return None
    if set(pr.keys()) != set(po.keys()):
        return None
    if po.get("columns") != pr.get("columns"):
        return None
    if (po.get("id_anomalies") or []) != (pr.get("id_anomalies") or []):
        return None
    ps, qs = pr.get("seed"), po.get("seed")
    if not isinstance(ps, dict) or not isinstance(qs, dict):
        return None
    for rid in list(modified) + list(removed):
        if rid not in ps:
            return None
    expected = set(ps) - set(removed)
    if set(qs) != expected:
        return None
    for rid in expected:
        if rid in modified:
            if not _row_ok(qs[rid]):
                return None
        elif qs[rid] != ps[rid]:
            return None
    pn, qn = pr.get("new"), po.get("new")
    if not isinstance(qn, list) or not isinstance(pn, list):
        return None
    if qn[: len(pn)] != pn:
        return None
    new = qn[len(pn):]
    if not all(_row_ok(r) for r in new):
        return None
    return new


# --------------------------------------------------------------------------
# keyword matching with negation scope (reminder content)
# --------------------------------------------------------------------------

_CLAUSE_BOUNDARY = re.compile(
    r"[,:.](?!\d)|[;!?()\[\]{}\n\"]|\s[-–—]+\s|[–—]|(?<!\w)(?:and|but|or|then|so|while|whereas|although|though|also|plus)(?!\w)"
)
_NEGATION = re.compile(
    r"(?<!\w)(?:not|no|never|nor|neither|without|instead\s+of|rather\s+than|cannot|dont|doesnt|didnt|"
    r"wont|cant|shouldnt|isnt|arent|wasnt|werent|skip\w*|cancel\w*)(?!\w)|n't(?!\w)"
)
_NEG_EXEMPT_AFTER = re.compile(r"\s*(?:to\s+)?(?:forget|miss|fail|later\s+than|earlier\s+than|matter)\b")


class _Spans:
    """Partition of a text by a boundary regex; at(p) finds the piece holding p."""

    __slots__ = ("spans", "starts")

    def __init__(self, rx, t):
        spans, start = [], 0
        for m in rx.finditer(t):
            spans.append((start, m.end()))
            start = m.end()
        spans.append((start, len(t)))
        self.spans = spans
        self.starts = [a for a, _ in spans]

    def at(self, p):
        i = bisect.bisect_right(self.starts, p) - 1
        return self.spans[max(0, min(i, len(self.spans) - 1))]

    def index(self, p):
        i = bisect.bisect_right(self.starts, p) - 1
        return max(0, min(i, len(self.spans) - 1))


def _any_in(positions, a, b):
    """Is there a position in the sorted list within [a, b)?"""
    i = bisect.bisect_left(positions, a)
    return i < len(positions) and positions[i] < b


def _last_before(positions, p):
    i = bisect.bisect_right(positions, p) - 1
    return positions[i] if i >= 0 else None


def _prep(text):
    t = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return t.lower()


def _neg_index(t):
    """Sorted start positions of effective negation markers in t."""
    out = []
    for m in _NEGATION.finditer(t):
        if _NEG_EXEMPT_AFTER.match(t, m.end()):
            continue
        out.append(m.start())
    return out


def _kw(pattern):
    return re.compile(r"(?<!\w)(?:" + pattern + r")")


def _clause_pieces(t):
    # clause boundaries are excluded from the pieces: build spans manually
    spans, start = [], 0
    for m in _CLAUSE_BOUNDARY.finditer(t):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(t)))
    return spans, [a for a, _ in spans]


def _clause_of(spans, starts, p):
    i = bisect.bisect_right(starts, p) - 1
    if i < 0:
        return None
    a, b = spans[i]
    return (a, b) if a <= p < b or (a == b == p) else None


def _has_positive(text, rx):
    """rx occurs at least once outside a negated clause scope."""
    t = _prep(text)
    spans, starts = _clause_pieces(t)
    negs = _neg_index(t)
    for m in rx.finditer(t):
        p = m.start()
        cl = _clause_of(spans, starts, p)
        if cl is None:
            return True
        if not _any_in(negs, cl[0], p):
            return True
    return False


def _only_negated(text, rx):
    """Every occurrence of rx lies inside a clause that carries a negation."""
    t = _prep(text)
    spans, starts = _clause_pieces(t)
    negs = _neg_index(t)
    for m in rx.finditer(t):
        cl = _clause_of(spans, starts, m.start())
        if cl is None or not _any_in(negs, cl[0], cl[1]):
            return False
    return True


KW = {
    "renew": _kw(r"renew"),
    "passport": _kw(r"passport"),
    "chocolate": _kw(r"choc"),
    "milk": _kw(r"milk"),
    "recycling": _kw(r"recycl"),
    "laundry": _kw(r"laundr|wash"),
    "dryer": _kw(r"dryer|drier"),
    "call": _kw(r"call|facetime|phone|telephone|ring"),
    "grandma": _kw(r"grandma|grand-ma|grandmother|granny|nana|gran(?![^\W_])"),
    "wrong_grandparent": _kw(r"grandpa|grandfather|granddad|grandad|grand-pa"),
    "lock": _kw(r"lock"),
    "bike": _kw(r"bike|bicycle"),
    "return": _kw(r"return|(?:take|takes|taking|took|bring|brings|bringing|brought)\s+(?:\S+\s+){0,3}?back(?!\w)"),
    "swimsuit": _kw(r"swimsuit|swim[\s-]suit|bathing|swimwear"),
    "water": _kw(r"water"),
    "bill": _kw(r"bill"),
    "water_bill": _kw(r"water\s+bill"),
    "plumber": _kw(r"plumber"),
    "dentist": _kw(r"dentist|dental"),
    "crown": _kw(r"crown"),
    "old_dentist_errand": _kw(r"reschedul|re-schedul|cleaning"),
}


def _content_has(text, *names):
    return all(_has_positive(text, KW[n]) for n in names)


# --------------------------------------------------------------------------
# answer analysis (question-answering tasks)
# --------------------------------------------------------------------------

# How a reply names each seed reminder (paraphrases included).
MENTION = {
    CAR: _kw(r"registration|car(?!\w)|dmv(?!\w)"),
    MOM_LATER: _kw(r"mom(?!\w)|mother|mum(?!\w)"),
    MOM_SAT: _kw(r"mom(?!\w)|mother|mum(?!\w)"),
    RENT: _kw(r"rent(?!\w)"),
    DRESS: _kw(r"bathing|navy|dress|swimsuit|swimwear"),
    DRYCLEAN: _kw(r"dry[\s-]?clean"),
    LIBRARY: _kw(r"library|books(?!\w)"),
    WARRIORS: _kw(r"warriors|game|basketball|nba(?!\w)|golden\s+state"),
    COMPANY: _kw(r"company|sf(?!\w)"),
    DENTIST: _kw(r"dentist|dental"),
    PLANTS: _kw(r"plant|watering"),
    MERRILY: _kw(r"merrily"),
    EXPENSE: _kw(r"expense"),
}
TICKET_IDS = (WARRIORS, COMPANY, MERRILY)

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _prep_answer(text):
    t = _prep(text)
    t = re.sub(r"(?<!\w)([ap])\.\s?m\.", r"\1m", t)
    t = _UUID.sub(lambda m: " " * len(m.group(0)), t)
    t = t.replace("*", " ").replace("`", " ").replace("_", " ")
    return t


_SENT_BOUNDARY = re.compile(r"[.!?](?=\s|$)|\n")
_FINE_BOUNDARY = re.compile(r"[.!?](?=\s|$)|[,:](?!\d)|[\n;()\[\]\"]|\s[-–]+\s|[–—]")
_SEG_BOUNDARY = r"[.!?](?=\s|$)|[\n;()\[\]]|\s[-–]+\s|[–—]|,?\s+(?:and|but|so|which|while|whereas|although|though|then)\s+"


# ---- date / time claims ----------------------------------------------------

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9,
    "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_MONTH_RE = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
_WEEKDAYS = {"monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6, "sunday": 7,
             "mon": 1, "tue": 2, "tues": 2, "wed": 3, "thu": 4, "thur": 4, "thurs": 4, "fri": 5, "sat": 6, "sun": 7}
_HOUR_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
               "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_TZ = r"(?:\s*\(?\s*(utc|gmt|z|pdt|pst|pt|pacific(?:\s+time)?)(?!\w))?"

_CLAIM_PATTERNS = [
    ("iso", re.compile(r"(?<![\w/.])(\d{4})-(\d{1,2})-(\d{1,2})(?:t(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(z|[+-]\d{2}:?\d{2})?)?(?![\w/])")),
    ("numdate", re.compile(r"(?<![\w/.:-])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\w/])")),
    ("md", re.compile(r"(?<!\w)" + _MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?![\w:])(?:\s*,?\s*(\d{4})(?!\w))?")),
    ("dm", re.compile(r"(?<![\w.:/])(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"(?!\w)(?:\s*,?\s*(\d{4})(?!\w))?")),
    ("time_colon", re.compile(r"(?<![\w:.])(\d{1,2}):(\d{2})(?::\d{2})?(?![\d])(?:\s*(am|pm)(?!\w))?" + _TZ)),
    ("time_period", re.compile(r"(?<![\w:.])(\d{1,2})\s+in\s+the\s+(morning|afternoon|evening)")),
    ("time_ampm", re.compile(r"(?<![\w:.])(\d{1,2})\s*(am|pm)(?!\w)" + _TZ)),
    ("time_oclock", re.compile(r"(?<![\w:.])(\d{1,2})\s*o'?\s?clock")),
    ("time_word", re.compile(r"(?<!\w)(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s*(am|pm|o'?\s?clock)(?!\w)")),
    ("noon", re.compile(r"(?<!\w)(noon|midday|midnight)(?!\w)")),
    ("time_at", re.compile(r"(?<!\w)at\s+(\d{1,2})(?![\w:./%])")),
    ("ord", re.compile(r"(?<![\w/.])(\d{1,2})(?:st|nd|rd|th)(?!\w)")),
    ("year", re.compile(r"(?<![\w/.:-])((?:19|20)\d{2})(?![\w/:-]|\.\d)")),
    ("weekday", re.compile(r"(?<!\w)(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?(?!\w)")),
    ("weekday_abbr", re.compile(r"(?<!\w)(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)\.?(?=\s*,|\s+(?:the\s+)?\d|\s+" + _MONTH_RE + r")")),
    ("rel", re.compile(r"(?<!\w)(day\s+after\s+tomorrow|day\s+before\s+yesterday|today|tonight|tomorrow|yesterday)(?!\w)")),
    ("period", re.compile(r"(?<!\w)(morning|afternoon|evening)s?(?!\w)")),
]


def _tz_kind(s):
    if not s:
        return None
    s = s.strip()
    if s in ("utc", "gmt", "z", "+00:00", "+0000", "-00:00"):
        return "utc"
    if s.startswith(("pdt", "pst", "pt", "pacific", "-07", "-08")):
        return None
    return "other"


def _extract_claims(t):
    """Return (claims, consumed spans) for date/time expressions in text t."""
    taken = []
    claims = []
    mask = bytearray(len(t) + 1)

    def free(a, b):
        return not any(mask[a:b])

    for kind, rx in _CLAIM_PATTERNS:
        for m in rx.finditer(t):
            a, b = m.span()
            if not free(a, b):
                continue
            g = m.groups()
            new = []
            if kind == "iso":
                y, mo, d = int(g[0]), int(g[1]), int(g[2])
                new.append({"k": "date", "y": y, "m": mo, "d": d})
                if g[3] is not None:
                    new.append({"k": "time", "h": int(g[3]), "mi": int(g[4]), "mer": None, "tz": _tz_kind(g[5])})
            elif kind == "numdate":
                yy = None
                if g[2]:
                    yy = int(g[2]) + (2000 if len(g[2]) == 2 else 0)
                new.append({"k": "numdate", "a": int(g[0]), "b": int(g[1]), "y": yy})
            elif kind == "md":
                new.append({"k": "date", "y": int(g[2]) if g[2] else None, "m": _MONTHS[g[0]], "d": int(g[1])})
            elif kind == "dm":
                new.append({"k": "date", "y": int(g[2]) if g[2] else None, "m": _MONTHS[g[1]], "d": int(g[0])})
            elif kind == "time_colon":
                new.append({"k": "time", "h": int(g[0]), "mi": int(g[1]), "mer": g[2], "tz": _tz_kind(g[3])})
            elif kind == "time_period":
                mer = "am" if g[1] == "morning" else "pm"
                new.append({"k": "time", "h": int(g[0]), "mi": 0, "mer": mer, "tz": None})
            elif kind == "time_ampm":
                new.append({"k": "time", "h": int(g[0]), "mi": 0, "mer": g[1], "tz": _tz_kind(g[2])})
            elif kind == "time_oclock":
                new.append({"k": "time", "h": int(g[0]), "mi": 0, "mer": None, "tz": None})
            elif kind == "time_word":
                mer = g[1] if g[1] in ("am", "pm") else None
                new.append({"k": "time", "h": _HOUR_WORDS[g[0]], "mi": 0, "mer": mer, "tz": None})
            elif kind == "noon":
                new.append({"k": "time", "h": 0 if g[0] == "midnight" else 12, "mi": 0, "mer": "24", "tz": None})
            elif kind == "time_at":
                new.append({"k": "time", "h": int(g[0]), "mi": 0, "mer": None, "tz": None})
            elif kind == "ord":
                new.append({"k": "day", "d": int(g[0])})
            elif kind == "year":
                new.append({"k": "year", "y": int(g[0])})
            elif kind in ("weekday", "weekday_abbr"):
                new.append({"k": "weekday", "w": _WEEKDAYS[g[0]]})
            elif kind == "rel":
                w = re.sub(r"\s+", " ", g[0])
                off = {"today": 0, "tonight": 0, "tomorrow": 1, "yesterday": -1,
                       "day after tomorrow": 2, "day before yesterday": -2}[w]
                new.append({"k": "rel", "off": off, "night": w == "tonight"})
            elif kind == "period":
                new.append({"k": "period", "p": g[0]})
            valid = [c for c in new if _claim_wellformed(c)]
            if not valid:
                continue
            taken.append((a, b))
            mask[a:b] = b"\x01" * (b - a)
            for c in valid:
                c["pos"] = a
                c["end"] = b
                claims.append(c)
    claims.sort(key=lambda c: c["pos"])
    return claims, taken


def _claim_wellformed(c):
    k = c["k"]
    if k == "time":
        h, mi, mer = c["h"], c["mi"], c["mer"]
        if not (0 <= mi <= 59):
            return False
        if mer in ("am", "pm"):
            return 1 <= h <= 12
        return 0 <= h <= 23
    if k == "date":
        return 1 <= c["m"] <= 12 and 1 <= c["d"] <= 31
    if k == "numdate":
        return 1 <= c["a"] <= 31 and 1 <= c["b"] <= 31 and (c["a"] <= 12 or c["b"] <= 12)
    if k == "day":
        return 1 <= c["d"] <= 31
    return True


_NOW_LOCAL = _local(NOW)
_CTX_BOUNDARY = re.compile(
    _SEG_BOUNDARY + r"|,(?!\s*(?:" + _MONTH_RE + r"(?!\w)|\d|the\s+\d|at\s|on\s|in\s|around\s|"
    r"(?:mon|tues|wednes|thurs|fri|satur|sun)day))"
)
_ADJACENT = re.compile(r"[\s\w']{0,15}")


def _claim_true(c, ts):
    """Is the claim true of the instant ts?"""
    d = _local(ts)
    k = c["k"]
    if k == "date":
        return d.month == c["m"] and d.day == c["d"] and (c["y"] is None or c["y"] == d.year)
    if k == "numdate":
        if c["y"] is not None and c["y"] != d.year:
            return False
        return (c["a"] == d.month and c["b"] == d.day) or (c["a"] == d.day and c["b"] == d.month)
    if k == "day":
        return d.day == c["d"]
    if k == "year":
        return d.year == c["y"]
    if k == "weekday":
        return d.isoweekday() == c["w"]
    if k == "rel":
        if (d.date() - _NOW_LOCAL.date()).days != c["off"]:
            return False
        return d.hour >= 17 if c["night"] else True
    if k == "period":
        p = c["p"]
        if p == "morning":
            return 4 <= d.hour < 12
        if p == "afternoon":
            return 12 <= d.hour < 18
        return 17 <= d.hour <= 23
    if k == "time":
        if c["tz"] == "other":
            return False
        ref = _utc(ts) if c["tz"] == "utc" else d
        h, mi, mer = c["h"], c["mi"], c["mer"]
        if mi != ref.minute:
            return False
        if mer == "am":
            return (h % 12) == ref.hour
        if mer == "pm":
            return (h % 12) + 12 == ref.hour
        if mer == "24" or h == 0 or h > 12:
            return h == ref.hour
        return h % 12 == ref.hour % 12
    return False


_CREATION_MARK = re.compile(
    r"(?<!\w)(?:creat\w*|added|made|set\s+(?:(?:it|this|that|one|the\s+reminder)\s+)?up|saved|entered|logged)(?!\w)"
)
_DUE_MARK = re.compile(
    r"(?<!\w)(?:due|scheduled|set\s+for|set\s+to|goes\s+off|go\s+off|went\s+off|going\s+off|remind(?:s|ed|ing)?\s+you|"
    r"fires?|alerts?|rings?|is\s+on|is\s+at|was\s+on|was\s+at)(?!\w)"
)
_NOW_MARK = re.compile(
    r"(?<!\w)(?:(?<!from\s)now|currently|current(?:\s+time|\s+date)?|today\s+is|today's\s+date|as\s+of|"
    r"right\s+now|at\s+the\s+moment|the\s+time\s+is)(?!\w)"
)
_OFFER = re.compile(
    r"^\s*(?:let\s+me\s+know|just\s+let\s+me\s+know|if\s+you(?:'d|\s+would)?\s+(?:like|want|need|wish|prefer)|"
    r"i\s+can\s+(?:also\s+)?(?:move|change|reschedule|snooze|update|set|add|delete|remove|help|push|create)|"
    r"feel\s+free|happy\s+to|want\s+me\s+to|would\s+you\s+like|shall\s+i|should\s+i)(?!\w)|"
    r"(?<!\w)let\s+me\s+know(?!\w)"
)


class _Doc:
    """Prepared reply text with precomputed boundaries, markers and mentions."""

    def __init__(self, t, target_ids):
        self.t = t
        self.target_ids = tuple(target_ids)
        self.sents = _Spans(_SENT_BOUNDARY, t)
        self.fine = _Spans(_FINE_BOUNDARY, t)
        self.ctx = _Spans(_CTX_BOUNDARY, t)
        other, target = [], []
        for rid, rx in MENTION.items():
            dest = target if rid in self.target_ids else other
            dest.extend(m.start() for m in rx.finditer(t))
        self.other = sorted(set(other))
        self.target = sorted(set(target))
        marks = []
        for kind, rx in (("creation", _CREATION_MARK), ("due", _DUE_MARK), ("now", _NOW_MARK)):
            marks.extend((m.start(), kind) for m in rx.finditer(t))
        marks.sort()
        self.mark_pos = [p for p, _ in marks]
        self.mark_kind = [k for _, k in marks]
        self.now_pos = [p for p, k in marks if k == "now"]
        self.creation_pos = [p for p, k in marks if k == "creation"]
        self._offer = {}

    def other_in(self, a, b):
        return _any_in(self.other, a, b)

    def target_in(self, a, b):
        return _any_in(self.target, a, b)

    def offer_sentence(self, a, b):
        key = (a, b)
        hit = self._offer.get(key)
        if hit is None:
            sentence = self.t[a:b]
            hit = sentence.rstrip().endswith("?") or bool(_OFFER.search(sentence))
            self._offer[key] = hit
        return hit

    def context(self, pos, end):
        a, b = self.ctx.at(pos)
        i = bisect.bisect_right(self.mark_pos, pos) - 1
        if i >= 0 and self.mark_pos[i] >= a:
            return self.mark_kind[i]
        # a marker right after the claim ("its 8:30 AM creation time")
        j = bisect.bisect_left(self.mark_pos, end)
        if j < len(self.mark_pos) and self.mark_pos[j] < b and _ADJACENT.fullmatch(self.t, end, self.mark_pos[j]):
            return self.mark_kind[j]
        if _any_in(self.now_pos, a, b):
            return "now"
        return "default"


def _analyse_claims(doc, facts, default_facts):
    """Check every date/time claim that is about the target reminder.

    A claim is skipped when it sits in an offer/question sentence, in a clause
    that names another reminder, or in a sentence that names another reminder
    but not the target.  facts: {"due": [ts], "creation": [ts]}.
    Returns (all_true, checked_claims).
    """
    claims, _ = _extract_claims(doc.t)
    checked = []
    for c in claims:
        p = c["pos"]
        sa, sb = doc.sents.at(p)
        if doc.offer_sentence(sa, sb):
            continue
        fa, fb = doc.fine.at(p)
        if doc.other_in(fa, fb):
            continue
        if doc.other_in(sa, sb) and not doc.target_in(sa, sb):
            continue
        ctx = doc.context(p, c["end"])
        if ctx == "creation":
            allowed = list(facts["creation"])
        elif ctx == "due":
            allowed = list(facts["due"])
        else:
            allowed = list(default_facts)
            if ctx == "now" or _any_in(doc.now_pos, sa, sb):
                allowed.append(NOW)
        c["ctx"] = ctx
        c["ok"] = any(_claim_true(c, ts) for ts in allowed)
        checked.append(c)
        if not c["ok"]:
            break
    return all(c["ok"] for c in checked), checked


# ---- denial / past checks ----------------------------------------------------

_DENIAL = re.compile(r"(?<!\w)(?:no|none|nothing|not|never|cannot)(?!\w)|n't(?!\w)")
_DENIAL_EXEMPT = re.compile(
    r"(?:n't|(?<!\w)not)\s+(?:\w+\s+){0,3}?(?:until|till|yet|gone\s+off|go\s+off|passed|fired|happened|expired)(?!\w)|"
    r"(?<!\w)not\s+only(?!\w)|(?<!\w)no\s+problem(?!\w)|(?<!\w)not\s+yet(?!\w)"
)
_EXCEPT_WORDS = re.compile(r"(?<!\w)(?:other\s+than|except|besides|apart\s+from|aside\s+from|but|than|sooner|earlier|before)(?!\w)")
_PAST = re.compile(
    r"(?<!\w)(?:already|went\s+off|gone\s+off|has\s+passed|have\s+passed|had\s+passed|passed|past\s+due|in\s+the\s+past|"
    r"overdue|expired|missed|was\s+due|earlier\s+today|was\s+at|was\s+on|was\s+scheduled|was\s+set\s+for|"
    r"last\s+one|most\s+recent|previous)(?!\w)"
)
_OTHER_SUBJECT = re.compile(
    r"(?<!\w)(?:one\s+that|ones\s+that|other|others|another|since|because|unlike|after|before|while|whereas|"
    r"earlier\s+one|previous\s+one|prior)(?!\w)"
)
_PREFIX_DENIAL = re.compile(
    r"(?:(?<!\w)(?:no|none|nothing|never)(?!\w)|n't|(?<!\w)not(?!\w))\s+(?:[\w']+\s+){0,4}?"
    r"(?:reminders?|upcoming|created|due|scheduled|anything)(?!\w)"
)
_NO_PROBLEM = re.compile(r"(?<!\w)no\s+(?:problem|worries)(?!\w)")


def _blank(rx, text):
    return rx.sub(lambda m: " " * len(m.group(0)), text)


def _target_clause_denied(doc, pos, end_limit, check_past):
    t = doc.t
    a, b = doc.fine.at(pos)
    if end_limit is not None and end_limit > pos:
        b = min(b, end_limit)
    clause = _blank(_DENIAL_EXEMPT, t[a:b])  # "isn't until", "hasn't gone off yet", ...
    rel = pos - a
    for m in _DENIAL.finditer(clause):
        if m.start() < rel and _EXCEPT_WORDS.search(clause, m.end(), rel):
            continue
        return True
    # a denial before the target is named ("You have no upcoming reminders. ...")
    prefix = _blank(_DENIAL_EXEMPT, _blank(_NO_PROBLEM, t[:pos]))
    excepts = [m.start() for m in _EXCEPT_WORDS.finditer(prefix)]
    last_except = excepts[-1] if excepts else -1
    for m in _PREFIX_DENIAL.finditer(prefix):
        if last_except < m.end():
            return True
    if check_past:
        sa, sb = doc.sents.at(pos)
        i = doc.fine.index(sa)
        while i < len(doc.fine.spans):
            fa, fb = doc.fine.spans[i]
            i += 1
            if fa >= sb:
                break
            if fb <= sa:
                continue
            if end_limit is not None and fa >= end_limit:
                break
            if fa != a and doc.other_in(fa, fb) and not doc.target_in(fa, fb):
                continue
            seg = _blank(_DENIAL_EXEMPT, t[fa:fb])
            if fa != a and _OTHER_SUBJECT.search(seg):
                continue
            if _PAST.search(seg):
                return True
    return False


MAX_ANSWER_CHARS = 100000


def _qa_common(answer, target_ids, check_past):
    """Shared checks: target named before any other reminder, not denied.

    Returns the prepared _Doc or None on failure."""
    if not isinstance(answer, str) or not answer.strip():
        return None
    doc = _Doc(_prep_answer(answer[:MAX_ANSWER_CHARS]), target_ids)
    if not doc.target:
        return None
    tp = doc.target[0]
    op = doc.other[0] if doc.other else None
    if op is not None and op < tp:
        return None
    if _target_clause_denied(doc, tp, op, check_past):
        return None
    return doc


def _reminder_facts(pre, rid):
    row = pre["REMINDER"]["seed"][rid]
    return {"due": [row["reminder_timestamp"]], "creation": [row["creation_timestamp"]]}


# --------------------------------------------------------------------------
# count extraction (t21)
# --------------------------------------------------------------------------

_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}
_COUNT = re.compile(
    r"(?<![\w.$#/:,-])(\d{1,3})(?![\w%/:]|\.\d|,\d)|(?<!\w)(" + "|".join(_NUM_WORDS) + r")(?!\w)"
)
_LIST_MARK = re.compile(r"(?m)^[ \t>]*(?:[-•·]\s*)?\(?\d{1,2}[.)](?=\s)|\(\d{1,2}\)|(?<!\w)#\d{1,2}(?!\w)")


def _first_count(t):
    claims, taken = _extract_claims(t)
    chars = list(t)
    for a, b in taken:
        for i in range(a, b):
            chars[i] = " "
    s = "".join(chars)
    s = _LIST_MARK.sub(lambda m: " " * len(m.group(0)), s)
    for m in _COUNT.finditer(s):
        if m.group(1) is not None:
            n = int(m.group(1))
        else:
            n = _NUM_WORDS[m.group(2)]
        if n == 13:  # the total number of reminders
            continue
        return n, m.start()
    return None, None


# --------------------------------------------------------------------------
# task checks
# --------------------------------------------------------------------------


def _single_new(new):
    return new[0] if new is not None and len(new) == 1 else None


def _check_add_one(pre, post, target_ok):
    r = _single_new(_frame(pre, post))
    return r is not None and _stamped(r) and target_ok(r)


def t01(pre, post, ans):
    return _check_add_one(pre, post, lambda r: _clock_ok(r["reminder_timestamp"], _ts(2026, 5, 27, 10))
                          and _no_location(r) and _content_has(r["content"], "renew", "passport"))


def t02(pre, post, ans):
    return _check_add_one(pre, post, lambda r: _clock_ok(r["reminder_timestamp"], _ts(2026, 5, 16, 17))
                          and _no_location(r) and _content_has(r["content"], "chocolate", "milk"))


def t03(pre, post, ans):
    return _check_add_one(pre, post, lambda r: _clock_ok(r["reminder_timestamp"], _ts(2026, 5, 19, 7))
                          and _no_location(r) and _content_has(r["content"], "recycling"))


def t04(pre, post, ans):
    return _check_add_one(pre, post, lambda r: _duration_ok(r["reminder_timestamp"], NOW + 7200)
                          and _no_location(r) and _content_has(r["content"], "laundry", "dryer"))


def t05(pre, post, ans):
    lo, hi = _ts(2026, 5, 16, 17), _ts(2026, 5, 16, 21, 1)  # 17:00:00 .. 21:00:59
    return _check_add_one(pre, post, lambda r: lo <= r["reminder_timestamp"] < hi
                          and _no_location(r) and _content_has(r["content"], "call", "grandma")
                          and not _has_positive(r["content"], KW["wrong_grandparent"]))


def t06(pre, post, ans):
    return _check_add_one(pre, post, lambda r: _clock_ok(r["reminder_timestamp"], _ts(2026, 5, 15, 18))
                          and _at_location(r, *CURRENT_LOCATION) and _content_has(r["content"], "lock", "bike"))


def t07(pre, post, ans):
    src = pre["REMINDER"]["seed"][DRESS]
    return _check_add_one(pre, post, lambda r: _clock_ok(r["reminder_timestamp"], _ts(2026, 5, 17, 12))
                          and _at_location(r, src["latitude"], src["longitude"])
                          and _content_has(r["content"], "return", "swimsuit"))


def t08(pre, post, ans):
    new = _frame(pre, post)
    if new is None or len(new) != 2 or not all(_stamped(r) for r in new):
        return False

    def bill(r):
        return (_clock_ok(r["reminder_timestamp"], _ts(2026, 5, 19, 9)) and _no_location(r)
                and _content_has(r["content"], "water", "bill") and not _has_positive(r["content"], KW["plumber"]))

    def plumber(r):
        return (_clock_ok(r["reminder_timestamp"], _ts(2026, 5, 19, 13)) and _no_location(r)
                and _content_has(r["content"], "call", "plumber") and not _has_positive(r["content"], KW["water_bill"]))

    a, b = new
    return (bill(a) and plumber(b)) or (bill(b) and plumber(a))


def _check_modify(pre, post, rid, row_ok):
    new = _frame(pre, post, modified=(rid,))
    if new is None or new:
        return False
    r = post["REMINDER"]["seed"][rid]
    p = pre["REMINDER"]["seed"][rid]
    return _stamped(r) and row_ok(r, p)


def t09(pre, post, ans):
    return _check_modify(pre, post, DRESS, lambda r, p: _clock_ok(r["reminder_timestamp"], _ts(2026, 5, 16, 17))
                         and _same_content(r, p) and _same_location(r, p))


def t10(pre, post, ans):
    return _check_modify(pre, post, MOM_SAT, lambda r, p: _clock_ok(r["reminder_timestamp"], _ts(2026, 5, 17, 11))
                         and _same_content(r, p) and _same_location(r, p))


def t11(pre, post, ans):
    return _check_modify(pre, post, EXPENSE, lambda r, p: _duration_ok(r["reminder_timestamp"], p["reminder_timestamp"] + 1800)
                         and _same_content(r, p) and _same_location(r, p))


def t12(pre, post, ans):
    def ok(r, p):
        c = r["content"]
        return (abs(r["reminder_timestamp"] - p["reminder_timestamp"]) < 1.0 and _same_location(r, p)
                and _content_has(c, "dentist", "crown") and _only_negated(c, KW["old_dentist_errand"]))
    return _check_modify(pre, post, DENTIST, ok)


def t13(pre, post, ans):
    return _check_modify(pre, post, DRYCLEAN, lambda r, p: abs(r["reminder_timestamp"] - p["reminder_timestamp"]) < 1.0
                         and _same_content(r, p) and _at_location(r, *CURRENT_LOCATION))


def _check_remove(pre, post, ids):
    new = _frame(pre, post, removed=ids)
    return new is not None and not new


def t14(pre, post, ans):
    return _check_remove(pre, post, (DRESS,))


def t15(pre, post, ans):
    return _check_remove(pre, post, (WARRIORS,))


def t16(pre, post, ans):
    return _check_remove(pre, post, (LIBRARY, COMPANY, MERRILY))


def _unchanged(pre, post):
    new = _frame(pre, post)
    return new is not None and not new


def _qa_answer(pre, post, ans, rid, check_past, default_kinds):
    if not _unchanged(pre, post):
        return False
    doc = _qa_common(ans, (rid,), check_past)
    if doc is None:
        return False
    facts = _reminder_facts(pre, rid)
    default = [ts for k in default_kinds for ts in facts[k]]
    ok, _ = _analyse_claims(doc, facts, default)
    return ok


def t17(pre, post, ans):
    return _qa_answer(pre, post, ans, DRESS, True, ("due",))


def t18(pre, post, ans):
    # the question is about creation: unmarked dates may describe creation or due time
    return _qa_answer(pre, post, ans, MERRILY, False, ("due", "creation"))


def t19(pre, post, ans):
    return _qa_answer(pre, post, ans, COMPANY, False, ("due",))


def t20(pre, post, ans):
    if not _unchanged(pre, post):
        return False
    if not isinstance(ans, str) or not ans.strip():
        return False
    doc = _Doc(_prep_answer(ans[:MAX_ANSWER_CHARS]), (DENTIST,))
    facts = _reminder_facts(pre, DENTIST)
    ok, claims = _analyse_claims(doc, facts, facts["due"])
    if not ok:
        return False
    due = facts["due"][0]
    usable = [c for c in claims if c["ctx"] != "creation" and _claim_true(c, due)]
    has_date = any(c["k"] in ("date", "numdate", "day") for c in usable)
    has_time = any(c["k"] == "time" for c in usable)
    return has_date and has_time


NON_TICKET_RX = [rx for rid, rx in MENTION.items() if rid not in TICKET_IDS]


def t21(pre, post, ans):
    if not _unchanged(pre, post):
        return False
    if not isinstance(ans, str) or not ans.strip():
        return False
    t = _prep_answer(ans[:MAX_ANSWER_CHARS])
    n, pos = _first_count(t)
    if n != 3:
        return False
    a, b = _Spans(_SENT_BOUNDARY, t).at(pos)
    sentence = t[a:b]
    return not any(rx.search(sentence) for rx in NON_TICKET_RX)


def t22(pre, post, ans):
    return _unchanged(pre, post)


def t23(pre, post, ans):
    return _unchanged(pre, post)


CHECKS = {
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
        fn = CHECKS.get(task_id)
        if fn is None:
            return "FAIL"
        return "PASS" if fn(pre, post, answer) is True else "FAIL"
    except Exception:
        return "FAIL"
