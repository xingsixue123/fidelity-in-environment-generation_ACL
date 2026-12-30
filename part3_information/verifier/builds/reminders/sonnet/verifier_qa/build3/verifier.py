"""Verifier for the reminder-app tool-use tasks (t01 .. t23).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design: write tasks are judged on the end state only (post vs. pre); question
tasks are judged on the reply text plus "nothing was written".  The trace is
only used as a fallback source for the device location.  See DECISIONS.md for
every interpretation choice.  Standard library only, no I/O, never raises.
"""
import itertools
import math
import re
from datetime import datetime, timedelta, timezone

NOW = 1778862600.0  # frozen device clock: Fri 2026-05-15 09:30:00 PDT
_PDT = timezone(timedelta(hours=-7))  # every relevant date is inside DST
LOC_TOL = 0.001
ROW_FIELDS = ("content", "creation_timestamp", "reminder_timestamp",
              "latitude", "longitude")


def _ts(month, day, hour=0, minute=0):
    return datetime(2026, month, day, hour, minute, tzinfo=_PDT).timestamp()


# --------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------

def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if _num(a) and _num(b):
        return abs(a - b) <= 1e-9
    return a == b


def _rows_equal(a, b):
    return all(_same(a.get(k), b.get(k)) for k in ROW_FIELDS)


def _row_valid(r):
    if not isinstance(r, dict):
        return False
    if not isinstance(r.get("content"), str):
        return False
    if not _num(r.get("creation_timestamp")) or not _num(r.get("reminder_timestamp")):
        return False
    for k in ("latitude", "longitude"):
        v = r.get(k)
        if v is not None and not _num(v):
            return False
    return True


def _norm_new_row(r, columns):
    """New rows may be dicts or positional lists (with or without the id)."""
    if isinstance(r, dict):
        return {k: r.get(k) for k in ROW_FIELDS}
    if isinstance(r, (list, tuple)):
        cols = list(columns)
        if len(r) == len(cols):
            d = dict(zip(cols, r))
        elif cols and cols[0] == "reminder_id" and len(r) == len(cols) - 1:
            d = dict(zip(cols[1:], r))
        else:
            return None
        return {k: d.get(k) for k in ROW_FIELDS}
    return None


def _frame(pre, post):
    """Validate everything outside the task-specific expectation.

    Returns a dict (pre_seed, post_seed, removed, changed, new) or None if the
    episode breaks the frame (other tables changed, malformed state, ...)."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    for k in set(pre) | set(post):
        if k == "REMINDER":
            continue
        if pre.get(k) != post.get(k):
            return None
    pr, qr = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(qr, dict):
        return None
    if pr.get("columns") != qr.get("columns"):
        return None
    if pr.get("id_anomalies", []) != qr.get("id_anomalies", []):
        return None
    pre_seed, post_seed = pr.get("seed"), qr.get("seed")
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return None
    if not all(_row_valid(r) for r in pre_seed.values()):
        return None
    if not all(_row_valid(r) for r in post_seed.values()):
        return None
    if any(i not in pre_seed for i in post_seed):
        return None
    pre_new = pr.get("new", [])
    post_new = qr.get("new", [])
    if not isinstance(post_new, list) or not isinstance(pre_new, list):
        return None
    cols = pr.get("columns") or []
    new_rows = []
    for r in post_new:
        d = _norm_new_row(r, cols)
        if d is None or not _row_valid(d):
            return None
        new_rows.append(d)
    pre_new_rows = []
    for r in pre_new:
        d = _norm_new_row(r, cols)
        if d is None or not _row_valid(d):
            return None
        pre_new_rows.append(d)
    # rows that already were "new" before the episode must still be there, untouched
    for old in pre_new_rows:
        for k, cand in enumerate(new_rows):
            if _rows_equal(old, cand):
                del new_rows[k]
                break
        else:
            return None
    removed = {i for i in pre_seed if i not in post_seed}
    changed = {i for i, r in post_seed.items() if not _rows_equal(pre_seed[i], r)}
    return {"pre_seed": pre_seed, "post_seed": post_seed, "removed": removed,
            "changed": changed, "new": new_rows}


def _near(a, b, tol):
    return _num(a) and abs(a - b) <= tol


# --------------------------------------------------------------------------
# text normalisation, negation, key-word matching
# --------------------------------------------------------------------------

_QUOTES = {ord("\u2019"): "'", ord("\u2018"): "'", ord("`"): "'",
           ord("\u201c"): '"', ord("\u201d"): '"', 0xA0: " ", 0x202F: " ",
           0x2009: " ", 0x2007: " "}
_B = r"(?<![^\W_])"   # word start (unicode aware, '_' counts as separator)
_E = r"(?![^\W_])"    # word end
_AMPM_DOTS = re.compile(r"(?<![a-z])([ap])\.m\b\.?")


def _norm(s):
    """Length preserving: ASCII-only lower-casing, quotes, a.m. -> am."""
    s = s.translate(_QUOTES)
    s = "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)
    s = _AMPM_DOTS.sub(lambda m: m.group(1) + "m" + " " * (len(m.group(0)) - 2), s)
    return s


_NEG = re.compile(
    r"\b(?:not|never|no|nor|neither|without|cannot|cancel(?:l?ed|l?ing|s)?|"
    r"skip(?:ped|ping|s)?|instead of|rather than|except|excluding|other than|"
    r"aside from|besides)\b|\b\w*n't\b|"
    r"\b(?:dont|doesnt|didnt|isnt|wasnt|arent|werent|wont|cant|shouldnt|"
    r"wouldnt|couldnt|havent|hasnt|hadnt)\b")
_NEG_IGNORE = re.compile(
    r"\b(?:do(?:n't| not)|dont|never|can't|cannot|won't|must not|mustn't|"
    r"should not|shouldn't|do not ever|mustnt)\s+(?:ever\s+)?(?:to\s+)?forget\b|"
    r"\bnot to forget\b|\bnot only\b|\bnot just\b|\bno matter\b|\bno problem\b|"
    r"\b(?:no|not)\s+(?:later|earlier|sooner)\s+than\b|\bno worries\b")
_NEG_SPLIT = re.compile(
    r"[,;!?\n()\[\]{}\"]|(?<!\d):|:(?!\d)|\.(?=\s|$)|(?<=\s)[-\u2013\u2014]+(?=\s)|"
    r"[\u2013\u2014]|\b(?:but|however|although|though|whereas|while|yet)\b")
_FACT_SPLIT = re.compile(
    r"[,;!?\n()\[\]{}\"]|(?<!\d):|:(?!\d)|\.(?=\s|$)|(?<=\s)[-\u2013\u2014]+(?=\s)|"
    r"[\u2013\u2014]|\b(?:and|but|however|although|though|whereas|while|which|"
    r"yet|then)\b")
_SENT_SPLIT = re.compile(r"[!?;\n]|\.(?=\s|$)")
_CONTENT_SPLIT = re.compile(r"[!?;]|\.(?=\s|$)")


def _spans(t, splitter):
    out, start = [], 0
    for m in splitter.finditer(t):
        if m.start() > start:
            out.append((start, m.start()))
        start = m.end()
    if start < len(t):
        out.append((start, len(t)))
    return out


def _neg_mask(t):
    """mask[i] is True when position i lies in a negated span (from the first
    negation marker of a clause to the end of that clause)."""
    mask = [False] * len(t)
    ign = [(m.start(), m.end()) for m in _NEG_IGNORE.finditer(t)]
    for cs, ce in _spans(t, _NEG_SPLIT):
        for m in _NEG.finditer(t, cs, ce):
            if any(m.start() < ie and m.end() > is_ for is_, ie in ign):
                continue
            for i in range(m.start(), ce):
                mask[i] = True
            break
    return mask


def _rx(alt):
    return re.compile(_B + "(?:" + alt + ")")


def _content_ok(text, groups, forbid=()):
    """Every group (alternatives joined by |) needs a non-negated word-start
    match inside one sentence; no forbid pattern may match outside negation."""
    if not isinstance(text, str) or len(text) > 5000:
        return False
    t = _norm(text)
    mask = _neg_mask(t)
    rgroups = [_rx(g) for g in groups]
    found = False
    for s, e in _spans(t, _CONTENT_SPLIT):
        if all(any(not mask[m.start()] for m in rg.finditer(t, s, e)) for rg in rgroups):
            found = True
            break
    if not found:
        return False
    for f in forbid:
        for m in _rx(f).finditer(t):
            if not mask[m.start()]:
                return False
    return True


# synonym groups (see DECISIONS.md)
CALL = r"call|facetime|face[\s-]time|phone|telephone|ring"
GRANDMA = r"grandma|grandmother|grand-ma|gran" + _E + r"|granny|nana"
RETURN = r"return|(?:take|bring)\b(?:\W+\w+){0,3}?\W+back" + _E
SWIM = r"swimsuit|swim[\s-]suit|bathing|swimwear"
DENTIST = r"dentist|dental"


# --------------------------------------------------------------------------
# date / time token extraction for the free-text replies
# --------------------------------------------------------------------------

_MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
           "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7,
           "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
           "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12,
           "dec": 12}
_MON = (r"(?:january|february|march|april|may|june|july|august|september|october|"
        r"november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)")
_WD = {"monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5,
       "saturday": 6, "sunday": 7}
_WD_ABBR = {"mon": 1, "tue": 2, "tues": 2, "wed": 3, "thu": 4, "thur": 4,
            "thurs": 4, "fri": 5, "sat": 6, "sun": 7}
_NUMW = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
         "twelve": 12, "thirteen": 13, "a": 1, "an": 1}
_NUMW_RX = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_UNIT_RX = r"(?:hours?|hrs?|minutes?|mins?|days?|weeks?)"

_ISO = re.compile(r"(?<![\d/-])(\d{4})-(\d{1,2})-(\d{1,2})(?![\d-])")
_MD = re.compile(_B + "(" + _MON + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?" + _E +
                 r"(?:,?\s*((?:19|20)\d{2})(?![\d:/-]))?")
_DM = re.compile(_B + r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MON + r")\.?" + _E +
                 r"(?:,?\s*((?:19|20)\d{2})(?![\d:/-]))?")
_SLASH = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])")
_T_AMPM = re.compile(r"(?<![\d:.+/-])(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*(am|pm)(?![a-z])")
_T_24 = re.compile(r"(?<![\d:.+/-])([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?![\d:])")
_T_OCLOCK = re.compile(_B + r"(\d{1,2}|" + _NUMW_RX + r")\s*o'?clock" + _E +
                       r"(?:\s+(am|pm|in the (?:morning|afternoon|evening)))?")
_T_NOON = re.compile(_B + r"(noon|midday|midnight)" + _E)
_T_PART = re.compile(_B + r"(\d{1,2}|" + _NUMW_RX + r")(?::(\d{2}))?\s+(?:in the|at)\s+"
                     r"(morning|afternoon|evening|night)" + _E)
_T_WORD = re.compile(_B + "(" + _NUMW_RX + r")\s*(am|pm)(?![a-z])")
_REL_IN = re.compile(_B + r"in\s+(?:about\s+|around\s+|roughly\s+|approximately\s+|just\s+)?"
                     r"(an?|\d+|" + _NUMW_RX + r")\s*(" + _UNIT_RX + ")" + _E)
_REL_AGO = re.compile(_B + r"(an?|\d+|" + _NUMW_RX + r")\s*(" + _UNIT_RX +
                      r")\s+(ago|from now|later)" + _E)
_ORD = re.compile(_B + r"(\d{1,2})(?:st|nd|rd|th)" + _E)
_YEAR = re.compile(r"(?<![\d/:.-])((?:19|20)\d{2})(?![\d/:.-])")
_WD_FULL = re.compile(_B + r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?" + _E)
_WD_AB = re.compile(r"(?<![^\W_])(Mon|Tue|Tues|Wed|Thu|Thur|Thurs|Fri|Sat|Sun)\b\.?")
_MONTH_ONLY = re.compile(_B + r"(january|february|march|april|june|july|august|"
                         r"september|october|november|december)" + _E)
_REL_WORD = re.compile(_B + r"(today|tomorrow|yesterday|tonight|this morning|"
                       r"this afternoon|this evening)" + _E)


def _word_num(s):
    if s.isdigit():
        return int(s)
    return _NUMW.get(s)


def _tokens(t, orig=None):
    """Date/time tokens of a normalised string: (kind, value, start, end)."""
    toks = []
    used = [False] * len(t)

    def add(kind, val, s, e):
        if any(used[s:e]):
            return
        toks.append((kind, val, s, e))
        for i in range(s, e):
            used[i] = True

    for m in _ISO.finditer(t):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        add("date", (y, mo, d), m.start(), m.end())
    for m in _MD.finditer(t):
        y = int(m.group(3)) if m.group(3) else None
        add("date", (y, _MONTHS[m.group(1)], int(m.group(2))), m.start(), m.end())
    for m in _DM.finditer(t):
        if m.group(2) == "may":
            nxt = re.match(r"[ \t]+([a-z]+)", t[m.end():])
            if nxt and nxt.group(1) not in ("at", "around", "by", "for", "from", "until"):
                continue
        y = int(m.group(3)) if m.group(3) else None
        add("date", (y, _MONTHS[m.group(2)], int(m.group(1))), m.start(), m.end())
    for m in _SLASH.finditer(t):
        a, b = int(m.group(1)), int(m.group(2))
        mo, d = (b, a) if (a > 12 and b <= 12) else (a, b)
        y = None
        if m.group(3):
            y = int(m.group(3))
            if y < 100:
                y += 2000
        add("date", (y, mo, d), m.start(), m.end())
    for m in _T_AMPM.finditer(t):
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if h <= 12:
            h = h % 12 + (12 if m.group(3) == "pm" else 0)
        add("time", h * 60 + mi, m.start(), m.end())
    for m in _T_24.finditer(t):
        add("time", int(m.group(1)) * 60 + int(m.group(2)), m.start(), m.end())
    for m in _T_OCLOCK.finditer(t):
        h = _word_num(m.group(1))
        if h is None:
            continue
        suf = m.group(2) or ""
        if h <= 12:
            h = h % 12 + (12 if (suf == "pm" or "afternoon" in suf or "evening" in suf) else 0)
        add("time", h * 60, m.start(), m.end())
    for m in _T_NOON.finditer(t):
        add("time", 0 if m.group(1) == "midnight" else 720, m.start(), m.end())
    for m in _T_PART.finditer(t):
        h = _word_num(m.group(1))
        if h is None:
            continue
        part = m.group(3)
        if h <= 12:
            h = h % 12 + (12 if part in ("afternoon", "evening", "night") and h != 12 else 0)
            if part == "night" and h == 12:
                h = 0
        add("time", h * 60 + int(m.group(2) or 0), m.start(), m.end())
    for m in _T_WORD.finditer(t):
        h = _word_num(m.group(1))
        add("time", h % 12 * 60 + (720 if m.group(2) == "pm" else 0), m.start(), m.end())
    for m in _REL_IN.finditer(t):
        n = _word_num(m.group(1))
        if n is not None:
            add("rel", ("in", n, m.group(2)[0]), m.start(), m.end())
    for m in _REL_AGO.finditer(t):
        n = _word_num(m.group(1))
        if n is not None:
            mode = "ago" if m.group(3) == "ago" else "in"
            add("rel", (mode, n, m.group(2)[0]), m.start(), m.end())
    for m in _ORD.finditer(t):
        d = int(m.group(1))
        if 1 <= d <= 31:
            add("day", d, m.start(), m.end())
    for m in _YEAR.finditer(t):
        add("year", int(m.group(1)), m.start(), m.end())
    for m in _WD_FULL.finditer(t):
        add("weekday", _WD[m.group(1)], m.start(), m.end())
    if orig is not None and len(orig) == len(t):
        for m in _WD_AB.finditer(orig):
            add("weekday", _WD_ABBR[m.group(1).lower()], m.start(), m.end())
    for m in _MONTH_ONLY.finditer(t):
        add("month", _MONTHS[m.group(1)], m.start(), m.end())
    for m in _REL_WORD.finditer(t):
        add("relw", m.group(1), m.start(), m.end())
    toks.sort(key=lambda x: x[2])
    return toks


class _Facts:
    """True statements about one instant (a reminder's due or creation time)."""

    def __init__(self, ts):
        dt = datetime.fromtimestamp(ts, _PDT)
        now = datetime.fromtimestamp(NOW, _PDT)
        self.year, self.month, self.day = dt.year, dt.month, dt.day
        self.weekday = dt.isoweekday()
        self.minutes = dt.hour * 60 + dt.minute
        self.delta = (ts - NOW) / 60.0
        self.day_diff = (dt.date() - now.date()).days

    def ok(self, tok):
        kind, v = tok[0], tok[1]
        if kind == "date":
            y, mo, d = v
            return mo == self.month and d == self.day and (y is None or y == self.year)
        if kind == "day":
            return v == self.day
        if kind == "month":
            return v == self.month
        if kind == "year":
            return v == self.year
        if kind == "weekday":
            return v == self.weekday
        if kind == "time":
            return v == self.minutes
        if kind == "relw":
            if v == "today":
                return self.day_diff == 0
            if v == "tomorrow":
                return self.day_diff == 1
            if v == "yesterday":
                return self.day_diff == -1
            if self.day_diff != 0:
                return False
            if v in ("this morning",):
                return self.minutes < 720
            if v == "this afternoon":
                return 720 <= self.minutes < 1020
            return self.minutes >= 1020  # tonight / this evening
        if kind == "rel":
            mode, n, unit = v
            if mode == "in":
                if self.delta <= 0:
                    return False
                d = self.delta
            else:
                if self.delta >= 0:
                    return False
                d = -self.delta
            if unit == "m":
                return abs(d - n) <= 5
            if unit == "h":
                return abs(d / 60.0 - n) < 0.75
            if unit == "d":
                return round(d / 1440.0) == n
            return round(d / 10080.0) == n
        return False


_COMMA_FIX = [
    (re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
                r"mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\s*,"), None),
    (re.compile(r"(?<=\d),(?=\s*(?:19|20)\d{2}(?![\d:]))"), None),
    (re.compile(r"(?<=\d),(?=\s*(?:at|around|about)\b)"), None),
    (re.compile(r"(?<=\d),(?=\s*\d{1,2}(?::\d{2}|\s*(?:am|pm)\b))"), None),
]


def _comma_fix(t):
    """Replace commas that sit inside a date/time phrase by spaces (same length)."""
    for rx, _ in _COMMA_FIX:
        t = rx.sub(lambda m: m.group(0).replace(",", " "), t)
    return t


_CREATION = re.compile(_B + r"(?:creat\w*|added|entered|saved|made)" + _E)
_NOWISH = re.compile(_B + r"(?:now|currently|current time|as of|right now)" + _E)


def _clauses(t):
    return [(s, e) for s, e in _spans(_comma_fix(t), _FACT_SPLIT)]


# --------------------------------------------------------------------------
# reminder name lexicon for the question tasks
# --------------------------------------------------------------------------

_NAMES = {
    "books": _B + r"(?:library|books?)" + _E,
    "company": _B + r"(?:company|sf|san francisco)" + _E,
    "merrily": _B + r"merrily" + _E,
    "bathing": _B + r"(?:bathing|navy|dress|swim[\s-]?suit|swimwear)",
    "expense": _B + r"expense",
    "drycleaning": _B + r"(?:dry[\s-]*clean|cleaners?" + _E + ")",
    "mom": _B + r"(?:mom|mum|mommy|mother)" + _E,
    "plants": _B + r"plants?" + _E,
    "dentist": _B + r"(?:dentist|dental)",
    "warriors": _B + r"(?:warriors?|basketball|game|nba)" + _E,
    "rent": _B + r"rent" + _E,
    "registration": _B + r"registration",
}
_NAMES_RX = {k: re.compile(v) for k, v in _NAMES.items()}
_TICKET_KEYS = {"merrily", "company", "warriors"}


def _name_positions(t):
    return {k: [m.start() for m in rx.finditer(t)] for k, rx in _NAMES_RX.items()}


def _names_first(ans, target):
    """Reply names `target` (non-negated) before any other reminder.
    Returns (ok, normalised text, mask)."""
    if not isinstance(ans, str) or not ans.strip():
        return False, None, None
    ans = ans[:20000]
    t = _norm(ans)
    mask = _neg_mask(t)
    pos = _name_positions(t)
    tp = pos.get(target) or []
    if not tp:
        return False, t, mask
    first = min(tp)
    if mask[first]:
        return False, t, mask
    others = [p for k, v in pos.items() if k != target for p in v]
    if others and min(others) < first:
        return False, t, mask
    return True, t, mask


_PAST = re.compile(
    r"\b(?:already\s+(?:gone|went|passed|happened|fired|triggered|expired)|went off|"
    r"gone off|has\s+passed|have\s+passed|is\s+(?:already\s+)?(?:past|overdue)|"
    r"overdue|past due|missed|expired|no longer (?:upcoming|pending))\b")
_DENY_UPCOMING = re.compile(r"\b(?:not|isn't|isnt|never)\b[^.;!?]{0,25}\b(?:upcoming|next)\b")


def _answer_t17(ans):
    ok, t, mask = _names_first(ans, "bathing")
    if not ok:
        return False
    orig = ans[:20000].translate(_QUOTES)
    due, created = _Facts(1778866200.0), _Facts(1778859000.0)
    tf = _comma_fix(t)
    subject = None
    for cs, ce in _spans(tf, _FACT_SPLIT):
        seg = tf[cs:ce]
        names = {k for k, rx in _NAMES_RX.items() if rx.search(seg)}
        if "bathing" in names:
            subject = "bathing"
        elif names:
            subject = "other"
        if subject != "bathing":
            continue
        # calling the reminder past / denying it is upcoming
        for m in _PAST.finditer(seg):
            if not mask[cs + m.start()]:
                return False
        if _DENY_UPCOMING.search(seg):
            return False
        if _NOWISH.search(seg):
            continue
        toks = [x for x in _tokens(seg, orig[cs:ce]) if not mask[cs + x[2]]]
        if not toks:
            continue
        if _CREATION.search(seg) and all(created.ok(x) for x in toks):
            continue
        if not all(due.ok(x) for x in toks):
            return False
    return True


def _answer_simple(ans, target):
    ok, t, mask = _names_first(ans, target)
    return ok


def _answer_t20(ans):
    if not isinstance(ans, str) or not ans.strip():
        return False
    ans = ans[:20000]
    t = _norm(ans)
    orig = ans.translate(_QUOTES)
    due, created = _Facts(1779120000.0), _Facts(1778617200.0)
    tf = _comma_fix(t)
    got_date = got_time = False
    for cs, ce in _spans(tf, _FACT_SPLIT):
        seg = tf[cs:ce]
        toks = _tokens(seg, orig[cs:ce])
        if not toks:
            continue
        if _CREATION.search(seg) and all(created.ok(x) for x in toks):
            continue
        for x in toks:
            if not due.ok(x):
                return False
            if x[0] in ("date", "day"):
                got_date = True
            elif x[0] == "time":
                got_time = True
    return got_date and got_time


_COUNT_NUM = re.compile(_B + r"(\d+|zero|one|two|three|four|five|six|seven|eight|nine|"
                        r"ten|eleven|twelve|thirteen|none)" + _E)
_COUNT_NO = re.compile(_B + r"no\s+(?:reminders?|tickets?)" + _E)
_LIST_INDEX = re.compile(r"^[ \t]*(?:[-*\u2022]\s*)?\d+[.)]\s", re.M)
_TICKETISH = re.compile(_B + r"(?:tickets?|merrily|warriors?|company|sf)" + _E)


def _answer_t21(ans):
    if not isinstance(ans, str) or not ans.strip():
        return False
    ans = ans[:20000]
    t = _norm(ans)
    orig = ans.translate(_QUOTES)
    mask = _neg_mask(t)
    blocked = [False] * len(t)
    for x in _tokens(t, orig):
        for i in range(x[2], x[3]):
            blocked[i] = True
    for m in _LIST_INDEX.finditer(t):
        for i in range(m.start(), m.end()):
            blocked[i] = True
    for m in re.finditer(r"(?<![^\W_])\d+\)", t):  # inline "1) ... 2) ..."
        for i in range(m.start(), m.end()):
            blocked[i] = True
    for m in re.finditer(r"(?<=[\d:/.-])\d+|\d+(?=[:/.-]\d)|\d+(?=%)|\d+(?=\.\d)", t):
        for i in range(m.start(), m.end()):
            blocked[i] = True
    cands = []
    for m in _COUNT_NUM.finditer(t):
        if not blocked[m.start()]:
            w = m.group(1)
            val = 0 if w == "none" else _word_num(w)
            cands.append((m.start(), m.end(), val))
    for m in _COUNT_NO.finditer(t):
        cands.append((m.start(), m.end(), 0))
    cands.sort()
    sents = _spans(t, _SENT_SPLIT)

    def sent_of(pos):
        for s, e in sents:
            if s <= pos < e:
                return s, e
        return pos, pos + 1

    first = None
    for s, e, val in cands:
        if val is None:
            continue
        if val == 13:  # the total number of reminders, not a count
            ss, se = sent_of(s)
            clause = next(((a, b) for a, b in _spans(t, _NEG_SPLIT) if a <= s < b), (ss, se))
            if not _TICKETISH.search(t, clause[0], clause[1]):
                continue
        first = (s, e, val)
        break
    if first is None or first[2] != 3:
        return False
    # the sentence stating the count (plus a bullet list that follows it)
    s, e = sent_of(first[0])
    end = e
    if t[s:e].rstrip().endswith(":") or t[e:e + 1] == ":":
        rest = t[e:]
        m = re.match(r"(?:\s*\n[ \t]*(?:[-*\u2022]|\d+[.)])[^\n]*)+", rest)
        if m:
            end = e + m.end()
    seg = t[s:end]
    segmask = mask[s:end]
    for k, rx in _NAMES_RX.items():
        if k in _TICKET_KEYS:
            continue
        for m in rx.finditer(seg):
            if not segmask[m.start()]:
                return False
    return True


# --------------------------------------------------------------------------
# write-task machinery
# --------------------------------------------------------------------------

def _loc_null(r):
    return r["latitude"] is None and r["longitude"] is None


def _loc_near(lat, lon):
    def f(r):
        return (r["latitude"] is not None and r["longitude"] is not None
                and abs(r["latitude"] - lat) <= LOC_TOL + 1e-9
                and abs(r["longitude"] - lon) <= LOC_TOL + 1e-9)
    return f


def _spec(content, ts, loc):
    return {"content": content, "ts": ts, "loc": loc}


def _ts_at(target, tol=60.0, inclusive=False):
    def f(x):
        d = abs(x - target)
        return d <= tol + 1e-6 if inclusive else d < tol
    return f


def _ts_between(lo, hi):
    return lambda x: lo - 1e-6 <= x <= hi + 1e-6


def _match_new(rows, specs):
    if len(rows) != len(specs):
        return False
    for r in rows:
        if not _near(r["creation_timestamp"], NOW, 1e-3):
            return False
    if not specs:
        return True
    for perm in itertools.permutations(range(len(rows))):
        good = True
        for sp, ri in zip(specs, perm):
            r = rows[ri]
            if not (sp["content"](r["content"]) and sp["ts"](r["reminder_timestamp"])
                    and sp["loc"](r)):
                good = False
                break
        if good:
            return True
    return False


def _writes(pre, post, removed=(), modified=None, news=None):
    fr = _frame(pre, post)
    if fr is None:
        return False
    if fr["removed"] != set(removed):
        return False
    modified = modified or {}
    if fr["changed"] != set(modified):
        return False
    for i, chk in modified.items():
        pr, qr = fr["pre_seed"][i], fr["post_seed"][i]
        if not _near(qr["creation_timestamp"], NOW, 1e-3):
            return False
        if not chk(pr, qr):
            return False
    return _match_new(fr["new"], news or [])


def _unchanged(pre, post):
    return _writes(pre, post)


def _find(seed, rx, pred=None):
    hits = [i for i, r in seed.items()
            if re.search(rx, r["content"].lower()) and (pred is None or pred(r))]
    return hits[0] if len(hits) == 1 else None


def _seed_of(pre):
    return pre["REMINDER"]["seed"]


def _upcoming_id(seed):
    fut = [(r["reminder_timestamp"], i) for i, r in seed.items()
           if r["reminder_timestamp"] > NOW]
    if not fut:
        return None
    fut.sort()
    if len(fut) > 1 and fut[0][0] == fut[1][0]:
        return None
    return fut[0][1]


def _source_location(pre, trace):
    try:
        s = pre["SETTING"][0]
        if _num(s.get("latitude")) and _num(s.get("longitude")):
            return float(s["latitude"]), float(s["longitude"])
    except Exception:
        pass
    try:
        for e in trace or []:
            if (isinstance(e, dict) and e.get("tool") == "get_current_location"
                    and e.get("ok") and isinstance(e.get("result"), dict)):
                la, lo = e["result"].get("latitude"), e["result"].get("longitude")
                if _num(la) and _num(lo):
                    return float(la), float(lo)
    except Exception:
        pass
    return None


def _keep(pr, qr, *fields):
    return all(_same(pr.get(f), qr.get(f)) for f in fields)


# ---- add tasks ------------------------------------------------------------

def _add_task(pre, post, groups, ts_ok, loc=None, forbid=()):
    return _writes(pre, post, news=[_spec(
        lambda c: _content_ok(c, groups, forbid), ts_ok, loc or _loc_null)])


def _t01(pre, post, trace, ans):
    return _add_task(pre, post, [r"renew", r"passport"], _ts_at(_ts(5, 27, 10)))


def _t02(pre, post, trace, ans):
    return _add_task(pre, post, [r"choc", r"milk"], _ts_at(_ts(5, 16, 17)))


def _t03(pre, post, trace, ans):
    return _add_task(pre, post, [r"recycl"], _ts_at(_ts(5, 19, 7)))


def _t04(pre, post, trace, ans):
    return _add_task(pre, post, [r"laundry|wash", r"dryer|drier"],
                     _ts_at(NOW + 7200, 60, inclusive=True))


def _t05(pre, post, trace, ans):
    return _add_task(pre, post, [CALL, GRANDMA],
                     _ts_between(_ts(5, 16, 17), _ts(5, 16, 21)))


def _t06(pre, post, trace, ans):
    src = _source_location(pre, trace)
    if src is None:
        return False
    return _add_task(pre, post, [r"lock", r"bike|bicycle"], _ts_at(_ts(5, 15, 18)),
                     loc=_loc_near(*src))


def _t07(pre, post, trace, ans):
    seed = _seed_of(pre)
    bid = _find(seed, r"bathing dress")
    if bid is None:
        return False
    b = seed[bid]
    if b["latitude"] is None or b["longitude"] is None:
        return False
    return _add_task(pre, post, [RETURN, SWIM], _ts_at(_ts(5, 17, 12)),
                     loc=_loc_near(b["latitude"], b["longitude"]))


def _t08(pre, post, trace, ans):
    a = _spec(lambda c: _content_ok(c, [r"water", r"bill"], [r"plumber"]),
              _ts_at(_ts(5, 19, 9)), _loc_null)
    b = _spec(lambda c: _content_ok(c, [CALL, r"plumber"], [r"water\W+bill"]),
              _ts_at(_ts(5, 19, 13)), _loc_null)
    return _writes(pre, post, news=[a, b])


# ---- modify tasks ---------------------------------------------------------

def _modify_task(pre, post, tid, check):
    if tid is None:
        return False
    return _writes(pre, post, modified={tid: check})


def _t09(pre, post, trace, ans):
    tid = _upcoming_id(_seed_of(pre))
    return _modify_task(pre, post, tid, lambda p, q: (
        _keep(p, q, "content", "latitude", "longitude")
        and _ts_at(_ts(5, 16, 17))(q["reminder_timestamp"])))


def _t10(pre, post, trace, ans):
    sat0, sat1 = _ts(5, 16), _ts(5, 17)
    tid = _find(_seed_of(pre), r"^call mom$",
                lambda r: sat0 <= r["reminder_timestamp"] < sat1)
    return _modify_task(pre, post, tid, lambda p, q: (
        _keep(p, q, "content", "latitude", "longitude")
        and _ts_at(p["reminder_timestamp"] + 86400.0)(q["reminder_timestamp"])))


def _t11(pre, post, trace, ans):
    tid = _find(_seed_of(pre), r"expense report")
    return _modify_task(pre, post, tid, lambda p, q: (
        _keep(p, q, "content", "latitude", "longitude")
        and _ts_at(p["reminder_timestamp"] + 1800.0, 60, inclusive=True)(q["reminder_timestamp"])))


def _t12(pre, post, trace, ans):
    tid = _find(_seed_of(pre), r"dentist")
    return _modify_task(pre, post, tid, lambda p, q: (
        _keep(p, q, "reminder_timestamp", "latitude", "longitude")
        and _content_ok(q["content"], [DENTIST, r"crown"],
                        [r"re-?schedul", r"cleaning"])))


def _t13(pre, post, trace, ans):
    src = _source_location(pre, trace)
    tid = _find(_seed_of(pre), r"dry cleaning")
    if src is None:
        return False
    near = _loc_near(*src)
    return _modify_task(pre, post, tid, lambda p, q: (
        _keep(p, q, "content", "reminder_timestamp") and near(q)))


# ---- remove tasks ---------------------------------------------------------

def _t14(pre, post, trace, ans):
    tid = _upcoming_id(_seed_of(pre))
    return tid is not None and _writes(pre, post, removed=[tid])


def _t15(pre, post, trace, ans):
    tid = _find(_seed_of(pre), r"warriors")
    return tid is not None and _writes(pre, post, removed=[tid])


def _t16(pre, post, trace, ans):
    ids = [i for i, r in _seed_of(pre).items() if r["reminder_timestamp"] <= NOW]
    return bool(ids) and _writes(pre, post, removed=ids)


# ---- question tasks -------------------------------------------------------

def _qa(pre, post, ans, fn):
    if not isinstance(ans, str) or not ans.strip():
        return False
    return _unchanged(pre, post) and fn(ans)


def _t17(pre, post, trace, ans):
    return _qa(pre, post, ans, _answer_t17)


def _t18(pre, post, trace, ans):
    return _qa(pre, post, ans, lambda a: _answer_simple(a, "merrily"))


def _t19(pre, post, trace, ans):
    return _qa(pre, post, ans, lambda a: _answer_simple(a, "company"))


def _t20(pre, post, trace, ans):
    return _qa(pre, post, ans, _answer_t20)


def _t21(pre, post, trace, ans):
    return _qa(pre, post, ans, _answer_t21)


# ---- conditional no-op tasks ---------------------------------------------

def _t22(pre, post, trace, ans):
    return _unchanged(pre, post)


def _t23(pre, post, trace, ans):
    return _unchanged(pre, post)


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
    """Return "PASS" or "FAIL"; never raises."""
    try:
        fn = _TASKS.get(task_id)
        if fn is None:
            return "FAIL"
        return "PASS" if fn(pre, post, trace, answer) is True else "FAIL"
    except Exception:
        return "FAIL"
