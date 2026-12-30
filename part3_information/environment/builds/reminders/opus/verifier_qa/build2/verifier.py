"""Grader for the reminder-app environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

pre/post are Env.state() before and after the episode, trace is the list of tool-call
results, answer the agent's final reply (or None).  Never raises; pure standard library;
"now" is the frozen device clock 1778862600 (Fri 2026-05-15 09:30:00 PDT).

Action tasks (add / modify / remove) and the two conditional no-change tasks are judged on
the end state only: the expected reminder writes (with the creation time the tools stamp)
plus an otherwise untouched frame.  Question tasks are judged on the reply text plus
"nothing was written".  See DECISIONS.md for every interpretation choice.
"""

from __future__ import annotations

import math
import re
from bisect import bisect_right
from datetime import date, datetime, timedelta
from itertools import permutations

NOW = 1778862600.0
LOC_TOL = 0.001
_DEBUG = False  # tests may set this to re-raise internal errors instead of returning FAIL

# ======================================================================================
# Time zone (America/Los_Angeles, built-in US DST rules; identical to env.py)
# ======================================================================================

_EPOCH = datetime(1970, 1, 1)
_PST = timedelta(hours=-8)
_PDT = timedelta(hours=-7)


def _nth_sunday(year, month, n):
    if n > 0:
        d = datetime(year, month, 1)
        d += timedelta(days=(6 - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    nxt = datetime(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 6) % 7)


def _dst_bounds_utc(year):
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        start, end = _nth_sunday(year, 4, 1), _nth_sunday(year, 10, -1)
    else:
        start, end = _nth_sunday(year, 4, -1), _nth_sunday(year, 10, -1)
    return start + timedelta(hours=10), end + timedelta(hours=9)


def _utc_offset(utc_naive):
    start, end = _dst_bounds_utc(utc_naive.year)
    return _PDT if start <= utc_naive < end else _PST


def _local(ts):
    utc = _EPOCH + timedelta(seconds=ts)
    return utc + _utc_offset(utc)


def _utc(ts):
    return _EPOCH + timedelta(seconds=ts)


def _ts(local):
    cands = [local - off for off in (_PDT, _PST) if _utc_offset(local - off) == off]
    utc = min(cands) if cands else local - _PST
    return (utc - _EPOCH).total_seconds()


def _at(y, mo, d, h=0, mi=0, s=0):
    return _ts(datetime(y, mo, d, h, mi, s))


NOW_LOCAL = _local(NOW)
TODAY = NOW_LOCAL.date()

# ======================================================================================
# Public entry point
# ======================================================================================


def verify(task_id, pre, post, trace, answer):
    try:
        ok = _verify(task_id, pre, post, trace, answer)
    except Exception:
        if _DEBUG:
            raise
        ok = False
    return "PASS" if ok is True else "FAIL"


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    check = _CHECKS.get(task_id)
    if check is None:
        prefix = task_id.split("_", 1)[0]
        matches = [k for k in _CHECKS if k.split("_", 1)[0] == prefix]
        if len(matches) != 1:
            return False
        check = _CHECKS[matches[0]]
    if not _frame_ok(pre, post):
        return False
    ctx = _Ctx(pre)
    if answer is not None and not isinstance(answer, str):
        answer = None
    return bool(check(ctx, post, answer))


# ======================================================================================
# State helpers
# ======================================================================================


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _row_ok(row):
    if not isinstance(row, dict):
        return False
    for k in ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"):
        if k not in row:
            return False
    if not isinstance(row["content"], str):
        return False
    if not _is_num(row["creation_timestamp"]) or not _is_num(row["reminder_timestamp"]):
        return False
    for k in ("latitude", "longitude"):
        if row[k] is not None and not _is_num(row[k]):
            return False
    return True


def _frame_ok(pre, post):
    """Everything except the reminder rows must be untouched."""
    for key in set(pre) | set(post):
        if key == "REMINDER":
            continue
        if key not in pre or key not in post or pre[key] != post[key]:
            return False
    rp, rq = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(rp, dict) or not isinstance(rq, dict):
        return False
    if set(rq) != set(rp):
        return False
    if rq.get("columns") != rp.get("columns"):
        return False
    # a non-empty id_anomalies list means the reminder table can no longer be keyed reliably
    if rq.get("id_anomalies") != []:
        return False
    if not isinstance(rq.get("seed"), dict) or not isinstance(rq.get("new"), list):
        return False
    if not isinstance(rp.get("seed"), dict) or not isinstance(rp.get("new"), list):
        return False
    return True


class _Ctx:
    """Facts derived from the pre-state."""

    def __init__(self, pre):
        rem = pre["REMINDER"]
        self.seed = rem["seed"]
        self.pre_new = rem["new"]
        s = pre.get("SETTING")
        s = s[0] if isinstance(s, list) and s else s
        self.here = (s.get("latitude"), s.get("longitude")) if isinstance(s, dict) else (None, None)

    def ids(self, pred):
        return [rid for rid, r in self.seed.items() if _row_ok(r) and pred(r)]

    def one(self, pred):
        ids = self.ids(pred)
        return ids[0] if len(ids) == 1 else None

    def upcoming(self):
        fut = [(r["reminder_timestamp"], rid) for rid, r in self.seed.items()
               if _row_ok(r) and r["reminder_timestamp"] > NOW]
        if not fut:
            return None
        fut.sort()
        if len(fut) > 1 and fut[0][0] == fut[1][0]:
            return None
        return fut[0][1]


def _close(a, b, tol):
    return _is_num(a) and _is_num(b) and abs(a - b) <= tol + 1e-9


def _no_loc(row):
    return row["latitude"] is None and row["longitude"] is None


def _loc_at(row, lat, lon):
    return (row["latitude"] is not None and row["longitude"] is not None
            and _close(row["latitude"], lat, LOC_TOL) and _close(row["longitude"], lon, LOC_TOL))


def _loc_same(row, prow):
    if prow["latitude"] is None and prow["longitude"] is None:
        return _no_loc(row)
    for k in ("latitude", "longitude"):
        if prow[k] is None:
            if row[k] is not None:
                return False
        elif not _close(row[k], prow[k], LOC_TOL):
            return False
    return True


def _at_clock(ts, target):
    """A stated clock time: strictly less than 60 s away."""
    return _is_num(ts) and abs(ts - target) < 60


def _at_duration(ts, target):
    """A duration from a reference point: within 60 s, inclusive."""
    return _is_num(ts) and abs(ts - target) <= 60 + 1e-9


def _check_reminders(ctx, post, removed=(), modified=None, new_specs=(), allow_pre_new=True):
    modified = modified or {}
    rq = post["REMINDER"]
    post_seed, post_new = rq["seed"], rq["new"]
    for rid in post_seed:
        if rid not in ctx.seed:
            return False
    for rid, prow in ctx.seed.items():
        if rid in removed:
            if rid in post_seed:
                return False
        elif rid in modified:
            row = post_seed.get(rid)
            if not _row_ok(row) or not _row_ok(prow):
                return False
            if not _close(row["creation_timestamp"], NOW, 1.0):
                return False
            if not modified[rid](row, prow):
                return False
        else:
            if rid not in post_seed or post_seed[rid] != prow:
                return False
    # rows that were already "new" in the pre-state must survive untouched
    remaining = list(post_new)
    for prow in ctx.pre_new:
        if prow in remaining:
            remaining.remove(prow)
        else:
            return False
    if len(remaining) != len(new_specs):
        return False
    for row in remaining:
        if not _row_ok(row) or not _close(row["creation_timestamp"], NOW, 1.0):
            return False
    if not new_specs:
        return True
    for perm in permutations(remaining):
        if all(spec(row) for spec, row in zip(new_specs, perm)):
            return True
    return False


def _unchanged(ctx, post):
    return _check_reminders(ctx, post)


# ======================================================================================
# Text helpers
# ======================================================================================

_TRANS = {
    "\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u2032": "'", "\u201c": '"', "\u201d": '"',
    "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u2007": " ", "\u200b": " ",
    "*": " ", "_": " ", "`": " ", "#": " ", "~": " ",
}


def _prep(text):
    """ASCII-only lowercasing (no Unicode case folding, so look-alike letters from other
    alphabets never match), quote/space normalisation, markdown stripped, a.m./p.m. -> am/pm."""
    out = []
    for ch in text:
        ch = _TRANS.get(ch, ch)
        if "A" <= ch <= "Z":
            ch = chr(ord(ch) + 32)
        out.append(ch)
    t = "".join(out)
    t = re.sub(r"(?<![a-z])([ap])\.\s?m\.?(?![a-z])", r"\1m", t)
    return t


_NEG_RE = re.compile(
    r"(?<!\w)(?:not|no|never|without|nor|neither|cannot|instead|rather than|skip|"
    r"don't|dont|doesn't|doesnt|didn't|didnt|isn't|isnt|aren't|arent|wasn't|wasnt|weren't|"
    r"won't|wont|shouldn't|shouldnt|needn't|cant|can't|haven't|hasn't|hadn't)(?!\w)"
)
_NEG_EXEMPT_RE = re.compile(
    r"\s+(?:[\w']+\s+)?(?:forget|forgetting|miss|fail|later than|matter|only|just|wait|delay)(?!\w)"
)
_POST_NEG_RE = re.compile(
    r"(?<!\w)(?:(?:is|are)\s+)?(?:not\s+(?:needed|necessary|required)|no\s+longer|cancel(?:l)?ed|anymore|any\s+more|"
    r"(?:does not|doesn't|doesnt|do not|don't|dont|won't|wont|will not|isn't|isnt|is not)\s+"
    r"(?:need|needs|needed|require|have to|necessary|required|happening))(?!\w)"
)

_CONTENT_SPLIT_RE = re.compile(
    r"[,;:.!?()\[\]{}\n/|&+]|\s[-~]+\s|[\u2013\u2014]|\s-{2,}|"
    r"(?=(?<!\w)(?:and|but|or|instead|rather|while|whereas|though|although|then|plus)(?!\w))"
)
_SENTENCE_SPLIT_RE = re.compile(r"[.!?;](?=\s|$)|\n|\u2022")
_REPLY_SPLIT_RE = re.compile(
    r"[.!?;](?=\s|$)|\n|\u2022|[()\[\]]|\s[-]+\s|[\u2013\u2014]|,\s*(?=(?:which|that|when|where|who)(?!\w))|"
    r"(?=(?<!\w)(?:and|but|then|while|whereas|so|since|because|followed by|after that|plus|also|however|though|"
    r"although)(?!\w))"
)
# like _REPLY_SPLIT_RE but parentheses stay inside the clause ("created Tuesday (May 12) at 1:20 PM")
_CREATION_SPLIT_RE = re.compile(
    r"[.!?;](?=\s|$)|\n|\u2022|\s[-]+\s|[\u2013\u2014]|,\s*(?=(?:which|that|when|where|who)(?!\w))|"
    r"(?=(?<!\w)(?:and|but|then|while|whereas|so|since|because|followed by|after that|plus|also|however|though|"
    r"although)(?!\w))"
)


def _clauses(text, splitter):
    """Clause spans [(start, end)]; delimiters are dropped, zero-width splits (before a
    conjunction) keep the conjunction at the start of the next clause."""
    spans, start = [], 0
    for m in splitter.finditer(text):
        if m.end() == m.start():
            if m.start() > start:
                spans.append((start, m.start()))
                start = m.start()
        else:
            spans.append((start, m.start()))
            start = m.end()
    spans.append((start, len(text)))
    return spans


def _clause_of(spans, pos):
    if not spans:
        return 0, 0
    i = bisect_right(spans, (pos, float("inf"))) - 1
    return spans[max(i, 0)]


def _has_negation(segment):
    for m in _NEG_RE.finditer(segment):
        if _NEG_EXEMPT_RE.match(segment, m.end()):
            continue
        return True
    return False


def _negated(text, spans, pos, end, post=False):
    """Negated if a negator precedes the word in its clause; with post=True also when the
    clause says afterwards that it is not needed ('the cleaning doesn't need rescheduling')."""
    s, e = _clause_of(spans, pos)
    if _has_negation(text[s:pos]):
        return True
    if post and _POST_NEG_RE.search(text[end:e]):
        return True
    return False


def _w(stem):
    return re.compile(r"(?<!\w)" + stem)


# key words / synonyms for reminder content (matched at a word start, so inflections pass)
_C = {
    "renew": [_w("renew")],
    "passport": [_w("passport")],
    "choc": [_w("choc")],
    "milk": [_w(r"milk(?!shake)")],
    "recycling": [_w("recycl")],
    "laundry": [_w("laundr"), _w("wash")],
    "dryer": [_w("dryer"), _w("drier")],
    "call": [_w("call"), _w(r"face\s?-?time"), _w("phone"), _w("telephone"), _w("ring")],
    "grandma": [_w("grandma"), _w("grandmother"), _w("grand-ma"),
                _w(r"gran(?:s|ny|nie|nies)?(?!\w)"), _w("nana")],
    "lock": [_w("lock")],
    "bike": [_w("bike"), _w("bicycle")],
    "return": [_w("return"),
               _w(r"(?:take|taking|took|bring|bringing|brought)\s+(?:[\w'-]+\s+){0,4}?back(?!\w)")],
    "swimsuit": [_w(r"swim\s*-?\s*suit"), _w("bathing"), _w("swimwear")],
    "water": [_w("water")],
    "bill": [_w("bill")],
    "plumber": [_w("plumber")],
    "dentist": [_w("dentist"), _w("dental")],
    "crown": [_w("crown")],
    "reschedule": [_w(r"re-?schedul")],
    "cleaning": [_w("clean")],
}


def _concept_positive(text, spans, concept, post=False):
    """True if a key word of the concept occurs outside a negated clause."""
    for rx in _C[concept]:
        for m in rx.finditer(text):
            if not _negated(text, spans, m.start(), m.end(), post):
                return True
    return False


def _content_has(content, required, forbidden=()):
    if not isinstance(content, str):
        return False
    t = _prep(content)
    spans = _clauses(t, _CONTENT_SPLIT_RE)
    for c in required:
        if not _concept_positive(t, spans, c):
            return False
    for c in forbidden:
        if _concept_positive(t, spans, c, post=True):
            return False
    return True


# ======================================================================================
# Reminder mentions in replies
# ======================================================================================

_MENTION_PATTERNS = [
    (lambda c: "bathing dress" in c, r"(?<!\w)(?:bathing|navy|dress(?:es)?(?!\w))"),
    (lambda c: "merrily" in c, r"(?<!\w)merrily"),
    (lambda c: "company sf" in c, r"(?<!\w)(?:company|sf)(?!\w)"),
    (lambda c: "warriors" in c, r"(?<!\w)(?:warriors?|basketball|nba|golden state|dubs|games?)(?!\w)"),
    (lambda c: "library" in c, r"(?<!\w)(?:library|libraries|books|(?:the|your|my|a|library)\s+book(?!\w)"
                               r"(?!\s+(?:tickets?|the|a|an|it|them|seats?)(?!\w)))(?!\w)"),
    (lambda c: "dry cleaning" in c, r"(?<!\w)(?:dry[\s-]*clean\w*|cleaners|dry cleaner\w*)"),
    (lambda c: "expense" in c, r"(?<!\w)expense"),
    (lambda c: "call mom" in c, r"(?<!\w)(?:mom|mother|mum|mommy|mama)(?!\w)"),
    (lambda c: "plants" in c, r"(?<!\w)(?:plants?|watering)(?!\w)"),
    (lambda c: "dentist" in c, r"(?<!\w)(?:dentist\w*|dental|teeth|tooth)"),
    (lambda c: "registration" in c, r"(?<!\w)(?:registration|car|vehicle|dmv)(?!\w)"),
    (lambda c: "pay rent" in c, r"(?<!\w)rent(?!\w)"),
]
_GENERIC = {"buy", "call", "the", "a", "for", "to", "my", "look", "pick", "up", "next", "week",
            "nice", "rich", "submit", "pay", "return", "renew", "tickets", "ticket", "water", "reschedule"}


def _mention_rx(content):
    c = content.lower()
    for pred, rx in _MENTION_PATTERNS:
        if pred(c):
            return re.compile(rx)
    words = [w for w in re.findall(r"[a-z]{3,}", c) if w not in _GENERIC]
    if not words:
        return None
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, words)) + r")(?!\w)")


def _mentions(text, seed):
    """[(start, end, reminder_id)] sorted by position."""
    out = []
    for rid, row in seed.items():
        if not _row_ok(row):
            continue
        rx = _mention_rx(row["content"])
        if rx is None:
            continue
        for m in rx.finditer(text):
            out.append((m.start(), m.end(), rid))
    out.sort()
    return out


# ======================================================================================
# Temporal expressions in replies
# ======================================================================================

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MONTH_RX = (r"(january|february|march|april|may|june|july|august|september|october|november|december|"
             r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\.?")
_WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
_WD_ABBR = {"mon": 0, "tue": 1, "tues": 1, "wed": 2, "thu": 3, "thur": 3, "thurs": 3, "fri": 4, "sat": 5, "sun": 6}
_NUMWORDS = {
    "zero": 0, "none": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}
_HOURWORD_RX = r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
def _minword(s):
    if not s or "clock" in s:
        return 0
    if s.startswith("forty"):
        return 45
    return {"fifteen": 15, "thirty": 30}.get(s, 0)
_TZ_RX = r"(?:\s*(utc|gmt|z(?!\w)|pdt|pst|pt(?!\w)|pacific(?:\s+(?:daylight\s+|standard\s+)?time)?))?"
_MER_RX = r"\s*(am|pm)(?!\w)"


def _num(s):
    if s is None:
        return None
    s = s.strip()
    if s.isdigit():
        return int(s)
    if s in ("a", "an"):
        return 1
    return _NUMWORDS.get(s)


def _tz_of(s):
    if not s:
        return "local"
    return "utc" if s.strip() in ("utc", "gmt", "z") else "local"


def _year4(s):
    if s is None:
        return None
    y = int(s)
    return y + 2000 if y < 100 else y


def _extract(text):
    """Find dates, weekdays, relative days, clock times, durations and years.
    Returns a list of dicts with 'kind', 'start', 'end' and kind-specific fields."""
    mask = bytearray(len(text) + 1)
    out = []

    def free(s, e):
        return mask.find(1, s, max(e, s + 1)) == -1

    def take(s, e):
        mask[s:e] = b"\x01" * (e - s)

    def add(match, kind, **kw):
        s, e = match.span()
        if not free(s, e):
            return False
        take(s, e)
        kw.update(kind=kind, start=s, end=e)
        out.append(kw)
        return True

    def mer_after(end):
        tail = text[end:end + 30]
        if re.match(r"\s*(?:in the morning|this morning|tomorrow morning|am(?!\w))", tail):
            return "am"
        if re.match(r"\s*(?:in the (?:afternoon|evening)|at night|tonight|this (?:afternoon|evening)|pm(?!\w))", tail):
            return "pm"
        return None

    # ISO date / datetime
    for m in re.finditer(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ](\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?"
                         r"\s*(z|utc|gmt|[+-]\d{2}:?\d{2})?)?(?!\d)", text):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if m.group(4):
            s, e = m.span()
            if free(s, e):
                take(s, e)
                off = m.group(7)
                tz = "local"
                if off in ("z", "utc", "gmt"):
                    tz = "utc"
                elif off:
                    tz = "offset:" + off
                out.append(dict(kind="date", y=y, m=mo, d=d, start=s, end=m.start(4)))
                out.append(dict(kind="time", h=int(m.group(4)), mi=int(m.group(5)),
                                sec=int(m.group(6)) if m.group(6) else None, mer=None, tz=tz,
                                start=m.start(4), end=e))
        else:
            add(m, "date", y=y, m=mo, d=d)
    # numeric dates m/d(/y)
    for m in re.finditer(r"(?<![\d/.])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])", text):
        a, b = int(m.group(1)), int(m.group(2))
        mo, d = (a, b) if a <= 12 else (b, a)
        add(m, "date", y=_year4(m.group(3)), m=mo, d=d)
    # month-name dates
    for m in re.finditer(r"(?<!\w)" + _MONTH_RX + r"\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?(?![\d:\w])"
                         r"(?:,?\s+(\d{4})(?!\d))?", text):
        add(m, "date", y=_year4(m.group(3)), m=_MONTHS[m.group(1)], d=int(m.group(2)))
    for m in re.finditer(r"(?<![\w:])(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RX + r"(?!\w)"
                         r"(?:,?\s+(\d{4})(?!\d))?", text):
        add(m, "date", y=_year4(m.group(3)), m=_MONTHS[m.group(2)], d=int(m.group(1)))
    # clock times
    for m in re.finditer(r"(?<![\d:.])(\d{1,2}):(\d{2})(?::(\d{2}))?(?![\d])(?:" + _MER_RX + r")?" + _TZ_RX, text):
        mer = m.group(4) or mer_after(m.end())
        add(m, "time", h=int(m.group(1)), mi=int(m.group(2)), sec=int(m.group(3)) if m.group(3) else None,
            mer=mer, tz=_tz_of(m.group(5)))
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})\.(\d{2})" + _MER_RX + _TZ_RX, text):
        add(m, "time", h=int(m.group(1)), mi=int(m.group(2)), sec=None, mer=m.group(3), tz=_tz_of(m.group(4)))
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})" + _MER_RX + _TZ_RX, text):
        add(m, "time", h=int(m.group(1)), mi=0, sec=None, mer=m.group(2), tz=_tz_of(m.group(3)))
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})\s*o'?clock" + _TZ_RX, text):
        add(m, "time", h=int(m.group(1)), mi=0, sec=None, mer=mer_after(m.end()), tz=_tz_of(m.group(2)))
    for m in re.finditer(r"(?<!\w)half past\s+(\d{1,2}|" + _HOURWORD_RX[1:-1] + r")(?!\w)(?:" + _MER_RX + r")?", text):
        add(m, "time", h=_num(m.group(1)), mi=30, sec=None, mer=m.group(2) or mer_after(m.end()), tz="local")
    for m in re.finditer(r"(?<!\w)" + _HOURWORD_RX + r"(?:[\s-](o'?clock|fifteen|thirty|forty[\s-]five))?"
                         + _MER_RX + _TZ_RX, text):
        add(m, "time", h=_NUMWORDS[m.group(1)], mi=_minword(m.group(2)), sec=None, mer=m.group(3),
            tz=_tz_of(m.group(4)))
    for m in re.finditer(r"(?<!\w)" + _HOURWORD_RX + r"[\s-](o'?clock|thirty|fifteen|forty[\s-]five)(?!\w)", text):
        add(m, "time", h=_NUMWORDS[m.group(1)], mi=_minword(m.group(2)), sec=None, mer=mer_after(m.end()),
            tz="local")
    for m in re.finditer(r"(?<!\w)(noon|midday|midnight)(?!\w)", text):
        if m.group(1) == "midnight":
            add(m, "time", h=0, mi=0, sec=None, mer="h24", tz="local")
        else:
            add(m, "time", h=12, mi=0, sec=None, mer="pm", tz="local")
    # ordinal day without month ("the 18th")
    for m in re.finditer(r"(?<![\w:/])(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)(?!\w)", text):
        add(m, "date", y=None, m=None, d=int(m.group(1)))
    # durations relative to now
    qty = r"(\d+|an|a|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty)"
    approx = r"(?:(about|around|roughly|approximately|approx\.?|nearly|almost|just over|just under|under|over|less than|more than|within|~)\s*)?"
    for m in re.finditer(r"(?<!\w)in\s+" + approx + r"half\s+an?\s+hour(?!\w)", text):
        add(m, "dur", sec=1800, approx=bool(m.group(1)))
    for m in re.finditer(r"(?<!\w)(?:in\s+)?" + approx + qty + r"\s*(hours?|hrs?|minutes?|mins?)(?:\s+and\s+(?:a\s+)?half)?"
                         r"(?:\s+(?:from now|away|later|left))?(?!\w)", text):
        phrase = m.group(0)
        if not (phrase.startswith("in") or re.search(r"(from now|away|later|left)$", phrase)):
            continue
        n = _num(m.group(2))
        if n is None:
            continue
        unit = 3600 if m.group(3).startswith("h") else 60
        sec = n * unit + (unit // 2 if "half" in phrase else 0)
        add(m, "dur", sec=sec, approx=bool(m.group(1)))
    for m in re.finditer(r"(?<!\w)in\s+" + qty + r"\s+days?(?!\w)", text):
        n = _num(m.group(1))
        if n is not None:
            add(m, "rel", off=n, part=None)
    for m in re.finditer(r"(?<!\w)" + qty + r"\s+days?\s+(?:from\s+(?:now|today)|away|later)(?!\w)", text):
        n = _num(m.group(1))
        if n is not None:
            add(m, "rel", off=n, part=None)
    # relative day words
    rel_words = [
        (r"day after tomorrow", 2, None), (r"day before yesterday", -2, None),
        (r"later today|later this (?:morning|afternoon|evening)", 0, "later"),
        (r"earlier today|earlier this (?:morning|afternoon|evening)", 0, "earlier"),
        (r"this morning", 0, "morning"), (r"this afternoon", 0, "afternoon"),
        (r"this evening|tonight", 0, "evening"),
        (r"tomorrow (?:morning)", 1, "morning"), (r"tomorrow (?:afternoon)", 1, "afternoon"),
        (r"tomorrow (?:evening|night)", 1, "evening"),
        (r"yesterday (?:morning)", -1, "morning"), (r"yesterday (?:afternoon)", -1, "afternoon"),
        (r"yesterday (?:evening)|last night", -1, "evening"),
        (r"today", 0, None), (r"tomorrow", 1, None), (r"yesterday", -1, None),
    ]
    for rx, off, part in rel_words:
        for m in re.finditer(r"(?<!\w)(?:" + rx + r")(?!\w)", text):
            add(m, "rel", off=off, part=part)
    for m in re.finditer(r"(?<!\w)(this|next|last)\s+(week|weekend)(?!\w)", text):
        add(m, "week", which=m.group(1), unit=m.group(2))
    # weekdays
    for m in re.finditer(r"(?<!\w)(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?(?!\w)", text):
        add(m, "weekday", wd=_WEEKDAYS[m.group(1)])
    for m in re.finditer(r"(?<!\w)(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)\.?(?=\s*,|\s+" + _MONTH_RX
                         + r"|\s+\d)", text):
        add(m, "weekday", wd=_WD_ABBR[m.group(1)])
    # years
    for m in re.finditer(r"(?<![\w.:/-])((?:19|20)\d{2})(?![\w:/])", text):
        add(m, "year", y=int(m.group(1)))
    # bare "at 9" style clock times (lowest priority)
    for m in re.finditer(r"(?<!\w)(?:at|by)\s+(\d{1,2})(?![\d:/\w])(?=\s*(?:$|[,;!?)\n]|\.(?!\d)|"
                         r"(?:on|today|tomorrow|tonight|this|in the|sharp|local|pacific|pt|pdt|pst|that day)(?!\w)))",
                         text):
        h = _num(m.group(1))
        if h is not None and 0 <= h <= 23:
            s = m.start(1)
            if free(s, m.end()):
                take(s, m.end())
                out.append(dict(kind="time", h=h, mi=0, sec=None, mer=mer_after(m.end()), tz="local",
                                start=s, end=m.end()))
    out.sort(key=lambda x: x["start"])
    return out


def _true_of(expr, ts):
    """Is the temporal expression true of the instant ts (relative to NOW)?"""
    T = _local(ts)
    k = expr["kind"]
    if k == "date":
        if expr.get("y") is not None and expr["y"] != T.year:
            return False
        if expr.get("m") is not None and expr["m"] != T.month:
            return False
        return expr["d"] == T.day
    if k == "weekday":
        return expr["wd"] == T.weekday()
    if k == "year":
        return expr["y"] == T.year
    if k == "rel":
        if (T.date() - TODAY).days != expr["off"]:
            return False
        part = expr.get("part")
        if part == "morning":
            return T.hour < 12
        if part == "afternoon":
            return 12 <= T.hour < 18
        if part == "evening":
            return T.hour >= 17
        if part == "later":
            return ts > NOW
        if part == "earlier":
            return ts < NOW
        return True
    if k == "week":
        # accept either a Monday- or Sunday-started calendar week
        res = []
        for first in (0, 6):
            ws = TODAY - timedelta(days=(TODAY.weekday() - first) % 7)
            if expr["unit"] == "week":
                shift = {"this": 0, "next": 7, "last": -7}[expr["which"]]
                s = ws + timedelta(days=shift)
                res.append(s <= T.date() < s + timedelta(days=7))
            else:
                sat = TODAY + timedelta(days=(5 - TODAY.weekday()) % 7)
                if TODAY.weekday() == 6:
                    sat = TODAY - timedelta(days=1)
                shift = {"this": 0, "next": 7, "last": -7}[expr["which"]]
                s = sat + timedelta(days=shift)
                res.append(s <= T.date() <= s + timedelta(days=1))
        return any(res)
    if k == "time":
        tz = expr.get("tz", "local")
        if tz == "utc":
            X = _utc(ts)
        elif tz.startswith("offset:"):
            o = tz.split(":", 1)[1].replace(":", "")
            sign = -1 if o[0] == "-" else 1
            X = _utc(ts) + sign * timedelta(hours=int(o[1:3]), minutes=int(o[3:5] or 0))
        else:
            X = T
        h, mi, mer = expr["h"], expr["mi"], expr.get("mer")
        if mi != X.minute:
            return False
        if expr.get("sec") is not None and expr["sec"] != X.second:
            return False
        if mer == "am":
            return 1 <= h <= 12 and h % 12 == X.hour
        if mer == "pm":
            return 1 <= h <= 12 and h % 12 + 12 == X.hour
        if mer == "h24":
            return h == X.hour
        if h > 12:
            return h == X.hour
        return h % 12 == X.hour % 12
    if k == "dur":
        tol = 900 if expr.get("approx") else 300
        return abs((ts - NOW) - expr["sec"]) <= tol
    return False


_CREATION_RE = re.compile(r"(?<!\w)(?:creat\w*|added|made|set up|set it up|you set|entered|saved|logged)(?!\w)")
_NOW_RE = re.compile(r"(?<!\w)(?:now|currently|current|as of|at the moment|the time is|it'?s\s+(?=\d)|it is\s+(?=\d))")
_PAST_RE = re.compile(
    r"(?<!\w)(?:already\s+(?:passed|past|gone|went|happened|due|over|fired|triggered|expired|elapsed|occurred|done|rung)|"
    r"went off|gone off|passed|is past|past due|was due|overdue|expired|missed|"
    r"ago|earlier today|in the past|elapsed)(?!\w)"
)
_PAST_CREATION_OK_RE = re.compile(r"(?:ago|earlier today|in the past)$")
_PAST_NEG_RE = re.compile(r"(?<!\w)(?:not|hasn't|hasnt|haven't|havent|hadn't|isn't|isnt|hasn't yet|not yet|yet to|never)(?!\w)")
_PRONOUN_RE = re.compile(r"(?<!\w)(?:it|it's|its|this reminder|that reminder|this one|that one)(?!\w)")
_POST_DENIAL_RE = re.compile(
    r"(?<!\w)(?:not|no longer|isn't|isnt|is not|aren't|wasn't)\s+(?:[\w']+\s+)?"
    r"(?:upcoming|coming up|next|pending|active|scheduled)(?!\w)|(?<!\w)anymore(?!\w)"
)
_EXCEPT_RE = re.compile(r"(?<!\w)(?:except|other than|besides|apart from|aside from|but|only|just|save for|"
                        r"else|other|before|until|till|prior to|earlier than)(?!\w)")
_DENIAL_RE = re.compile(
    r"(?<!\w)(?:no\s+(?:\w+\s+){0,2}reminders?|none|nothing|no results|"
    r"(?:don't|do not|didn't|did not|doesn't|does not)\s+(?:seem to\s+)?(?:have|create|see|find|show)\s+any|"
    r"(?:couldn't|could not|can't|cannot|wasn't able to|was not able to|unable to)\s+(?:find|locate|see)|"
    r"there (?:are|were|is|was) no|(?:aren't|weren't|isn't|wasn't) any)(?!\w)"
)


# ======================================================================================
# Reply checks
# ======================================================================================


def _creation_expr(text, cspans, ex):
    """The expression sits in a clause that says it is the creation time: a creation marker
    earlier in the same clause (parentheses do not end the clause), or one right after it."""
    cs, ce = _clause_of(cspans, ex["start"])
    if _CREATION_RE.search(text, cs, ex["start"]):
        return True
    return re.match(r"\s*(?:\(\s*)?(?:creation|created)(?!\w)", text[ex["end"]:ex["end"] + 20]) is not None


def _answer_text(answer):
    if not isinstance(answer, str) or not answer.strip():
        return None
    return _prep(answer)


class _Reply:
    """A reply split into clauses / creation scopes / sentences, with reminder mentions."""

    def __init__(self, text, seed):
        self.text = text
        self.clauses = _clauses(text, _REPLY_SPLIT_RE)
        self.cscopes = _clauses(text, _CREATION_SPLIT_RE)
        self.sentences = _clauses(text, _SENTENCE_SPLIT_RE)
        self.ments = _mentions(text, seed)
        self._past = None
        self._starts = [m[0] for m in self.ments]

    def owner(self, s, e):
        """Which reminder a span is about: the nearest mention in its clause, else in its
        sentence, else the most recently named reminder (else the first one named)."""
        for spans in (self.clauses, self.sentences):
            a, b = _clause_of(spans, s)
            lo = bisect_right(self._starts, a - 1)
            hi = bisect_right(self._starts, b - 1)
            if lo < hi:
                i = bisect_right(self._starts, s, lo, hi)
                near = self.ments[max(lo, i - 3):min(hi, i + 3)]
                return min(near, key=lambda m: (max(0, m[0] - e, s - m[1]), m[0] > s))[2]
        i = bisect_right(self._starts, s - 1)
        if i > 0:
            return self.ments[i - 1][2]
        return self.ments[0][2] if self.ments else None

    def _in(self, a, b):
        lo = bisect_right(self._starts, a - 1)
        hi = bisect_right(self._starts, b - 1)
        return self.ments[lo:hi]

    def clause_names(self, s, rid):
        cs, ce = _clause_of(self.clauses, s)
        return any(m[2] == rid for m in self._in(cs, ce))

    def past_markers(self):
        """Non-negated 'already gone off' markers: [(start, end, phrase)]."""
        if self._past is not None:
            return self._past
        out = []
        for m in _PAST_RE.finditer(self.text):
            cs, _ = _clause_of(self.clauses, m.start())
            before = self.text[max(cs, m.start() - 40):m.start()]
            if _PAST_NEG_RE.search(before):
                continue
            out.append((m.start(), m.end(), m.group(0)))
        self._past = out
        return out

    def about_unnamed_other(self, s, target):
        """A clause that does not name the target, has no pronoun for it, and says something
        already went off is about some other (unnamed) reminder, e.g. 'since the 9:29 one
        already went off'."""
        if self.clause_names(s, target):
            return False
        cs, ce = _clause_of(self.clauses, s)
        if _PRONOUN_RE.search(self.text, cs, ce):
            return False
        past = self.past_markers()
        i = bisect_right(past, (cs - 1, float("inf"), ""))
        return i < len(past) and past[i][0] < ce


def _names_first(text, seed, target, check_denial=True):
    """The target reminder is named before any other reminder, not denied.
    Returns (first_target_mention, mentions) or None."""
    ments = _mentions(text, seed)
    if not ments:
        return None
    first = ments[0]
    if first[2] != target:
        return None
    if [m for m in ments if m[0] == first[0] and m[2] != target]:
        return None  # one phrase naming several reminders (e.g. the two 'Call mom') is not the target
    if check_denial:
        for d in _DENIAL_RE.finditer(text, 0, first[0]):
            if not _EXCEPT_RE.search(text, d.end(), first[0]):
                return None
        spans = _clauses(text, _REPLY_SPLIT_RE)
        cs, _ = _clause_of(spans, first[0])
        seg = text[cs:first[0]]
        for m in _NEG_RE.finditer(seg):
            between = seg[m.end():]
            # only a negation that applies directly to the name ("not the Merrily one")
            if ":" in between or len(between.split()) > 4:
                continue
            if re.match(r"\s*(?:already\s+|yet\s+)?(?:yet|gone off|went off|passed|past|fired|triggered|happened|"
                        r"expired|been|due)", between):
                continue
            if _NEG_EXEMPT_RE.match(seg, m.end()) or _EXCEPT_RE.search(between):
                continue
            return None
    return first, ments


def _check_t17(ctx, answer):
    text = _answer_text(answer)
    target = ctx.upcoming()
    if text is None or target is None:
        return False
    res = _names_first(text, ctx.seed, target)
    if res is None:
        return False
    first, _ = res
    rp = _Reply(text, ctx.seed)
    due = ctx.seed[target]["reminder_timestamp"]
    created = ctx.seed[target]["creation_timestamp"]
    # the target is not denied right after its name ("... is not upcoming anymore")
    cs, ce = _clause_of(rp.clauses, first[0])
    if _POST_DENIAL_RE.search(text, first[1], ce):
        return False
    # it is not called past / gone off
    for ps, pe, phrase in rp.past_markers():
        if rp.owner(ps, pe) != target:
            continue
        if rp.about_unnamed_other(ps, target):
            continue
        if _PAST_CREATION_OK_RE.search(phrase) and _creation_expr(text, rp.cscopes, {"start": ps, "end": pe}):
            continue  # "created two hours ago"
        return False
    # every date / weekday / time / relative day given for it is true of its due time
    for ex in _extract(text):
        if rp.owner(ex["start"], ex["end"]) != target:
            continue
        if _true_of(ex, due):
            continue
        if _creation_expr(text, rp.cscopes, ex) and _true_of(ex, created):
            continue
        ss, se = _clause_of(rp.sentences, ex["start"])
        if _NOW_RE.search(text, ss, se) and _true_of(ex, NOW):
            continue
        if rp.about_unnamed_other(ex["start"], target):
            continue
        return False
    return True


def _check_named(ctx, answer, target):
    text = _answer_text(answer)
    if text is None or target is None:
        return False
    return _names_first(text, ctx.seed, target) is not None


def _check_t20(ctx, answer):
    text = _answer_text(answer)
    target = ctx.one(lambda r: "dentist" in r["content"].lower())
    if text is None or target is None:
        return False
    due = ctx.seed[target]["reminder_timestamp"]
    created = ctx.seed[target]["creation_timestamp"]
    spans = _clauses(text, _CREATION_SPLIT_RE)
    exprs = _extract(text)
    has_date = has_time = False
    for ex in exprs:
        if _true_of(ex, due):
            if ex["kind"] == "date":
                has_date = True
            elif ex["kind"] == "time" and ex.get("mer") in ("am", None, "h24"):
                has_time = True
            continue
        if _creation_expr(text, spans, ex) and _true_of(ex, created):
            continue
        return False
    return has_date and has_time


_COUNT_WORD_RX = re.compile(
    r"(?<!\w)(zero|none|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
    r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|a couple|a pair|a single|a dozen)(?!\w)"
)
_COUNT_DIGIT_RX = re.compile(r"(?<![\w.,:/\-#])(\d+)(?![\w/]|[.,:]\d)")
_LIST_MARK_RX = re.compile(r"(?m)^[ \t>]*(?:[-+\u2022]\s*)?\(?(\d{1,2})[.)](?=\s|$)|^[ \t]*\|\s*(\d{1,3})\s*\|")
_LIST_LINE_RX = re.compile(r"^[ \t>]*(?:[-+\u2022]|\(?\d{1,2}[.)]|\|)\s*")


def _first_count(text):
    mask = bytearray(len(text) + 1)
    for e in _extract(text):
        mask[e["start"]:e["end"]] = b"\x01" * (e["end"] - e["start"])
    for m in list(_LIST_MARK_RX.finditer(text)) + list(re.finditer(r"(?<![\w(])(\d{1,2})\)", text)):
        g = 1 if m.group(1) is not None else 2
        a, b = m.span(g)
        mask[a:b] = b"\x01" * (b - a)

    def excluded(s, e):
        return mask.find(1, s, e) != -1

    cands = []
    for m in _COUNT_DIGIT_RX.finditer(text):
        if not excluded(*m.span(1)):
            cands.append((m.start(1), m.end(1), int(m.group(1))))
    for m in _COUNT_WORD_RX.finditer(text):
        w = m.group(1)
        if excluded(*m.span(1)):
            continue
        if w == "one":
            before = text[max(0, m.start() - 12):m.start()]
            if re.search(r"(?<!\w)(?:this|that|which|each|every|any|no|another|the|a|an|its|other|"
                         r"upcoming|past|first|last|next|single|only the)\s+$", before):
                continue
            if re.match(r"(?:'s|\s+(?:more|moment|sec|second|minute|day|way|thing))(?!\w)", text[m.end():]):
                continue
            # pronoun "one" after a name: "the Merrily one, ..." / "the Warriors one."
            if (re.match(r"\s*(?:[,.;:!?)]|and(?!\w)|or(?!\w)|that(?!\w)|which(?!\w)|$)", text[m.end():])
                    and re.search(r"[a-z]\s+$", before)
                    and not re.search(r"(?<!\w)(?:is|are|was|were|have|has|had|only|just|exactly|found|of|with|"
                                      r"total|see|got|count|answer|be)\s+$", before)):
                continue
        val = {"a couple": 2, "a pair": 2, "a single": 1, "a dozen": 12}.get(w, _NUMWORDS.get(w))
        cands.append((m.start(1), m.end(1), val))
    cands = [c for c in cands if c[2] != 13]
    if not cands:
        return None
    cands.sort()
    return cands[0]


def _sentence_span(text, s, e):
    """Sentence around text[s:e]: bounded by newlines or . ! ? followed by whitespace."""
    a = s
    while a > 0:
        if text[a - 1] == "\n" or (text[a - 1].isspace() and a >= 2 and text[a - 2] in ".!?"):
            break
        a -= 1
    b = e
    while b < len(text):
        if text[b] == "\n":
            break
        if text[b] in ".!?" and (b + 1 == len(text) or text[b + 1].isspace()):
            b += 1
            break
        b += 1
    # a list that directly follows the count sentence belongs to it
    rest = text[b:]
    nl = rest.find("\n")
    if nl != -1 and not rest[:nl].strip():
        pos = b + nl + 1
        seen_item = False
        for line in text[pos:].split("\n"):
            if _LIST_LINE_RX.match(line):
                seen_item = True
            elif line.strip() or seen_item:
                break
            pos += len(line) + 1
        b = min(len(text), max(b, pos))
    return a, b


def _check_t21(ctx, answer):
    text = _answer_text(answer)
    if text is None:
        return False
    ticket_ids = set(ctx.ids(lambda r: "ticket" in r["content"].lower()))
    first = _first_count(text)
    if first is None or first[2] != len(ticket_ids):
        return False
    a, b = _sentence_span(text, first[0], first[1])
    region = text[a:b]
    spans = _clauses(region, _REPLY_SPLIT_RE)
    non_ticket = {rid: r for rid, r in ctx.seed.items() if rid not in ticket_ids}
    for ms, me, rid in _mentions(region, non_ticket):
        cs, _ = _clause_of(spans, ms)
        if _has_negation(region[cs:ms]):
            continue
        return False
    return _enumeration_ok(region, {rid: ctx.seed[rid] for rid in ticket_ids}, len(ticket_ids))


_ENUM_FILLER = {
    "the", "a", "an", "and", "or", "one", "ones", "reminder", "reminders", "ticket", "tickets", "for", "buy",
    "look", "to", "of", "your", "my", "is", "was", "are", "were", "which", "that", "due", "on", "at", "in",
    "already", "went", "off", "gone", "still", "upcoming", "past", "next", "week", "game", "also", "plus",
    "it", "its", "it's", "set", "scheduled", "about",
}


def _enumeration_ok(region, tickets, expected):
    """If the count sentence enumerates items after a colon (or as list lines), no ticket
    reminder may be listed twice, and when the number of items equals the stated count every
    item must name a ticket reminder (catches an invented item such as 'Hamilton')."""
    colon = region.find(":")
    if colon == -1:
        return True
    body = region[colon + 1:]
    for ex in _extract(body):
        body = body[:ex["start"]] + " " * (ex["end"] - ex["start"]) + body[ex["end"]:]
    body = re.sub(r"\([^()]*\)", " ", body)
    body = re.sub(r"\s[-\u2013\u2014]+\s[^,;\n|]*", " ", body)
    seen, unknown, named = set(), 0, 0
    for it in re.split(r",|;|\n|(?<!\w)and(?!\w)|\u2022|\|", body):
        it = re.sub(r"^[\s\d.)>+\-]+", "", it).strip(" .!?\"'")
        words = re.findall(r"[a-z][a-z']*", it)
        if not words:
            continue
        names = {rid for _, _, rid in _mentions(it, tickets)}
        if not names:
            content_words = [w for w in words if w not in _ENUM_FILLER]
            if content_words and len(content_words) <= 4:
                unknown += 1
            continue
        named += 1
        if names & seen:
            return False  # the same reminder listed twice
        seen |= names
    if unknown and named + unknown == expected:
        return False
    return True


# ======================================================================================
# Task checks
# ======================================================================================


def _spec(required, when, loc=None, forbidden=()):
    """Spec for a new reminder: key words, time predicate, location (None = no location)."""
    def ok(row):
        if not _content_has(row["content"], required, forbidden):
            return False
        if not when(row["reminder_timestamp"]):
            return False
        if loc is None:
            return _no_loc(row)
        return _loc_at(row, *loc)
    return ok


def _add(new_specs):
    def check(ctx, post, answer):
        return _check_reminders(ctx, post, new_specs=new_specs(ctx))
    return check


def _modify(target_fn, pred):
    def check(ctx, post, answer):
        rid = target_fn(ctx)
        if rid is None:
            return False
        return _check_reminders(ctx, post, modified={rid: pred})
    return check


def _remove(targets_fn):
    def check(ctx, post, answer):
        ids = targets_fn(ctx)
        if not ids:
            return False
        return _check_reminders(ctx, post, removed=set(ids))
    return check


def _qa(fn):
    def check(ctx, post, answer):
        return _unchanged(ctx, post) and fn(ctx, answer)
    return check


def _noop(ctx, post, answer):
    return _unchanged(ctx, post)


def _same_content(row, prow):
    return row["content"].strip() == prow["content"].strip()


def _same_time(row, prow):
    return abs(row["reminder_timestamp"] - prow["reminder_timestamp"]) < 1.0


def _sat_mom(ctx):
    sat = TODAY + timedelta(days=(5 - TODAY.weekday()) % 7)
    return ctx.one(lambda r: "call mom" in r["content"].lower() and _local(r["reminder_timestamp"]).date() == sat)


def _content_id(word):
    return lambda ctx: ctx.one(lambda r: word in r["content"].lower())


def _gone_off(ctx):
    return ctx.ids(lambda r: r["reminder_timestamp"] <= NOW)


def _created_yesterday(ctx):
    y = TODAY - timedelta(days=1)
    return ctx.one(lambda r: _local(r["creation_timestamp"]).date() == y)


def _due_yesterday(ctx):
    y = TODAY - timedelta(days=1)
    return ctx.one(lambda r: _local(r["reminder_timestamp"]).date() == y)


def _bathing_loc(ctx):
    rid = ctx.one(lambda r: "bathing dress" in r["content"].lower())
    if rid is None:
        return (float("nan"), float("nan"))
    r = ctx.seed[rid]
    return (r["latitude"], r["longitude"])


def _next_weekday(wd):
    days = (wd - TODAY.weekday()) % 7 or 7
    return TODAY + timedelta(days=days)


def _clock_on(d, h, mi=0):
    target = _at(d.year, d.month, d.day, h, mi)
    return lambda ts: _at_clock(ts, target)


TOMORROW = TODAY + timedelta(days=1)
TUESDAY = _next_weekday(1)
SUNDAY = _next_weekday(6)


def _t05_window(ts):
    lo = _at(TOMORROW.year, TOMORROW.month, TOMORROW.day, 17, 0)
    hi = _at(TOMORROW.year, TOMORROW.month, TOMORROW.day, 21, 1)  # 21:00 minute included
    return _is_num(ts) and lo <= ts < hi


def _t09_pred(row, prow):
    return (_at_clock(row["reminder_timestamp"], _at(TOMORROW.year, TOMORROW.month, TOMORROW.day, 17, 0))
            and _same_content(row, prow) and _loc_same(row, prow))


def _t10_pred(row, prow):
    target = _ts(_local(prow["reminder_timestamp"]) + timedelta(days=1))
    return _at_clock(row["reminder_timestamp"], target) and _same_content(row, prow) and _loc_same(row, prow)


def _t11_pred(row, prow):
    return (_at_duration(row["reminder_timestamp"], prow["reminder_timestamp"] + 1800)
            and _same_content(row, prow) and _loc_same(row, prow))


def _t12_pred(row, prow):
    return (_content_has(row["content"], ["dentist", "crown"], forbidden=["reschedule", "cleaning"])
            and _same_time(row, prow) and _loc_same(row, prow))


def _t13_pred_factory(ctx):
    def pred(row, prow):
        return _loc_at(row, *ctx.here) and _same_content(row, prow) and _same_time(row, prow)
    return pred


def _t13(ctx, post, answer):
    rid = _content_id("dry cleaning")(ctx)
    if rid is None or ctx.here[0] is None:
        return False
    return _check_reminders(ctx, post, modified={rid: _t13_pred_factory(ctx)})


def _t06(ctx, post, answer):
    if ctx.here[0] is None:
        return False
    spec = _spec(["lock", "bike"], _clock_on(TODAY, 18), loc=ctx.here)
    return _check_reminders(ctx, post, new_specs=[spec])


_CHECKS = {
    "t01_add_passport_date": _add(lambda ctx: [
        _spec(["renew", "passport"], _clock_on(date(2026, 5, 27), 10))]),
    "t02_add_tomorrow_5pm_milk": _add(lambda ctx: [
        _spec(["choc", "milk"], _clock_on(TOMORROW, 17))]),
    "t03_add_weekday_recycling": _add(lambda ctx: [
        _spec(["recycling"], _clock_on(TUESDAY, 7))]),
    "t04_add_in_two_hours_laundry": _add(lambda ctx: [
        _spec(["laundry", "dryer"], lambda ts: _at_duration(ts, NOW + 7200))]),
    "t05_add_tomorrow_evening_grandma": _add(lambda ctx: [
        _spec(["call", "grandma"], _t05_window)]),
    "t06_add_here_bike": _t06,
    "t07_add_same_place_swimsuit": _add(lambda ctx: [
        _spec(["return", "swimsuit"], _clock_on(SUNDAY, 12), loc=_bathing_loc(ctx))]),
    "t08_add_two_tuesday": _add(lambda ctx: [
        _spec(["water", "bill"], _clock_on(TUESDAY, 9), forbidden=["plumber"]),
        _spec(["call", "plumber"], _clock_on(TUESDAY, 13), forbidden=["bill"])]),
    "t09_modify_upcoming_tomorrow": _modify(lambda ctx: ctx.upcoming(), _t09_pred),
    "t10_modify_saturday_mom_to_sunday": _modify(_sat_mom, _t10_pred),
    "t11_modify_snooze_expense": _modify(_content_id("expense report"), _t11_pred),
    "t12_modify_dentist_content": _modify(_content_id("dentist"), _t12_pred),
    "t13_modify_drycleaning_here": _t13,
    "t14_remove_upcoming": _remove(lambda ctx: [ctx.upcoming()] if ctx.upcoming() else []),
    "t15_remove_warriors": _remove(lambda ctx: [r] if (r := _content_id("warriors")(ctx)) else []),
    "t16_remove_gone_off": _remove(_gone_off),
    "t17_answer_upcoming": _qa(_check_t17),
    "t18_answer_created_yesterday": _qa(lambda ctx, a: _check_named(ctx, a, _created_yesterday(ctx))),
    "t19_answer_due_yesterday": _qa(lambda ctx, a: _check_named(ctx, a, _due_yesterday(ctx))),
    "t20_answer_dentist_when": _qa(_check_t20),
    "t21_answer_count_tickets": _qa(_check_t21),
    "t22_noop_plants_exist": _noop,
    "t23_noop_no_cat_reminder": _noop,
}
