"""Verifier for the reminder-app tool-use evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Python 3 standard library only, deterministic, no I/O.  See DECISIONS.md for
every interpretation choice.
"""

import math
import re
from datetime import date, datetime, timedelta

# --------------------------------------------------------------------------
# Clock / time zone
# --------------------------------------------------------------------------

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT (frozen device clock)
CREATION_TOL = 1.0  # seconds; creation stamps must equal NOW
UNCHANGED_TS_TOL = 0.5  # seconds; "unchanged" due times
UNCHANGED_COORD_TOL = 1e-6  # degrees; "unchanged" coordinates
LOC_TOL = 0.001  # degrees; coordinates copied from a source location


def _nth_sunday(year, month, n):
    d = date(year, month, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    return d + timedelta(days=7 * (n - 1))


def _la_offset_hours(utc_ts):
    """UTC offset (hours) of America/Los_Angeles at a UTC instant (US rules)."""
    y = (datetime(1970, 1, 1) + timedelta(seconds=utc_ts)).year
    start = _nth_sunday(y, 3, 2)  # 2:00 PST == 10:00 UTC
    end = _nth_sunday(y, 11, 1)  # 2:00 PDT == 09:00 UTC
    start_ts = (datetime(start.year, start.month, start.day, 10) - datetime(1970, 1, 1)).total_seconds()
    end_ts = (datetime(end.year, end.month, end.day, 9) - datetime(1970, 1, 1)).total_seconds()
    return -7 if start_ts <= utc_ts < end_ts else -8


def local_dt(ts):
    """Naive local (America/Los_Angeles) datetime of a POSIX timestamp."""
    off = _la_offset_hours(ts)
    return datetime(1970, 1, 1) + timedelta(seconds=ts + off * 3600)


def local_ts(y, mo, d, h=0, mi=0, s=0):
    """POSIX timestamp of a local (America/Los_Angeles) wall-clock time."""
    naive = (datetime(y, mo, d, h, mi, s) - datetime(1970, 1, 1)).total_seconds()
    guess = naive + 8 * 3600
    off = _la_offset_hours(guess)
    return naive - off * 3600


NOW_DT = local_dt(NOW)
TODAY = NOW_DT.date()

# --------------------------------------------------------------------------
# Generic helpers
# --------------------------------------------------------------------------


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


_ASCII_LOWER = {i: i + 32 for i in range(ord("A"), ord("Z") + 1)}


def norm_text(s):
    """ASCII-only lower-casing (look-alike letters from other scripts stay
    foreign) plus normalisation of typographic quotes."""
    if not isinstance(s, str):
        return ""
    s = s.translate(_ASCII_LOWER)
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u02bc", "'"), ("\u201c", '"'), ("\u201d", '"')):
        s = s.replace(a, b)
    return s


# ---------------------------- clauses & negation --------------------------

_CLAUSE_BOUNDARY_RE = re.compile(
    r"[.;:!?\n()\[\]{},]"
    r"|\s[-\u2013\u2014]+\s|[\u2013\u2014]"
    r"|\b(?:and|but|so|then|since|because|while|whereas|although|though|however|"
    r"except|besides|plus|also|other\s+than|apart\s+from)\b",
    re.A,
)

_NEG_CUE_RE = re.compile(
    r"\b(?:not|no|never|without|neither|nor|cannot|none|nothing|instead\s+of|rather\s+than)\b"
    r"|\b[a-z]+n't\b"
    r"|\b(?:dont|doesnt|didnt|wont|cant|isnt|arent|wasnt|werent|shouldnt|wouldnt|hasnt|havent|hadnt|neednt)\b",
    re.A,
)

_NEG_EXEMPT_RE = re.compile(
    r"\b(?:do\s+not|don't|dont|never|not)\s+(?:ever\s+)?(?:to\s+)?forget\b"
    r"|\b(?:do\s+not|don't|dont)\s+miss\b"
    r"|\bno\s+later\s+than\b|\bnot\s+later\s+than\b|\bnot\s+only\b"
    r"|\bno\s+matter\b|\bno\s+problem\b|\bnot\s+a\s+problem\b",
    re.A,
)

_POSTNEG_RE = re.compile(
    r"\b(?:not\s+needed|not\s+necessary|unnecessary|no\s+longer\s+needed|not\s+required|"
    r"(?:is|are)n't\s+needed|(?:is|are)\s+not\s+needed)\b",
    re.A,
)


def clause_spans(text):
    spans = []
    last = 0
    for m in _CLAUSE_BOUNDARY_RE.finditer(text):
        if m.start() > last:
            spans.append((last, m.start()))
        last = m.end()
    if last < len(text):
        spans.append((last, len(text)))
    return spans


class NegScope:
    """Negation scope: within a clause, everything after the first negation
    cue is negated; some phrases negate the whole clause."""

    def __init__(self, text):
        self.text = text
        self.clauses = []
        exempt = [(m.start(), m.end()) for m in _NEG_EXEMPT_RE.finditer(text)]
        for a, b in clause_spans(text):
            seg = text[a:b]
            neg_start = None
            for m in _NEG_CUE_RE.finditer(seg):
                p = a + m.start()
                if any(ea <= p < eb for ea, eb in exempt):
                    continue
                neg_start = p
                break
            whole = bool(_POSTNEG_RE.search(seg))
            self.clauses.append((a, b, neg_start, whole))

    def clause_of(self, pos):
        for i, (a, b, _n, _w) in enumerate(self.clauses):
            if a <= pos < b:
                return i
        return None

    def negated(self, pos):
        i = self.clause_of(pos)
        if i is None:
            return False
        a, b, neg_start, whole = self.clauses[i]
        if whole:
            return True
        return neg_start is not None and pos >= neg_start


def kw_positive(text, scope, pattern):
    """True if `pattern` matches somewhere outside a negated clause."""
    for m in re.finditer(pattern, text, re.A):
        if not scope.negated(m.start()):
            return True
    return False


def kw_all_negated(text, scope, pattern):
    """True if every match of `pattern` is inside a negated clause."""
    for m in re.finditer(pattern, text, re.A):
        if not scope.negated(m.start()):
            return False
    return True


# ------------------------------ content key words --------------------------

KW = {
    "renew": r"\brenew",
    "passport": r"\bpassport",
    "chocolate": r"\bchoc",
    "milk": r"\bmilk",
    "recycling": r"\brecycl",
    "laundry": r"\blaundr|\bwash",
    "dryer": r"\bdryer|\bdrier",
    "call": r"\bcall|\bface\s?-?time|\bphone|\btelephone|\bring",
    "grandma": r"\bgrandma|\bgrand-ma|\bgrandmother|\bgran\b|\bgrans\b|\bgrann(?:y|ie)|\bnana",
    "lock": r"\block",
    "bike": r"\bbike|\bbicycle",
    "return": r"\breturn|\b(?:take|takes|taking|taken|took|bring|brings|bringing|brought)\b"
    r"(?:\s+[a-z0-9'-]+){0,4}?\s+back\b",
    "swimsuit": r"\bswimsuit|\bswim[\s-]+suit|\bbathing|\bswimwear",
    "plumber": r"\bplumber",
    "water": r"\bwater",
    "bill": r"\bbill",
    "dentist": r"\bdentist|\bdental",
    "crown": r"\bcrown",
    "reschedule": r"\breschedul",
    "cleaning": r"\bclean",
}


def content_has(content, *keys, forbid=()):
    """All `keys` present outside negation; none of `forbid` groups present
    (a forbid group is a tuple of keys that must all be present to count)."""
    text = norm_text(content)
    if not text.strip():
        return False
    scope = NegScope(text)
    for k in keys:
        if not kw_positive(text, scope, KW[k]):
            return False
    for group in forbid:
        if all(kw_positive(text, scope, KW[k]) for k in group):
            return False
    return True


# --------------------------------------------------------------------------
# Reminder table handling
# --------------------------------------------------------------------------

FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


class Malformed(Exception):
    pass


def _row_from_any(row, columns):
    if isinstance(row, dict):
        return dict(row)
    if isinstance(row, (list, tuple)):
        cols = list(columns) if isinstance(columns, list) else ["reminder_id"] + list(FIELDS)
        if len(row) == len(cols):
            return dict(zip(cols, row))
        cols2 = [c for c in cols if c != "reminder_id"]
        if len(row) == len(cols2):
            return dict(zip(cols2, row))
    raise Malformed("bad row")


def _valid_row(r):
    if not isinstance(r.get("content"), str):
        return False
    if not _is_num(r.get("reminder_timestamp")):
        return False
    for k in ("latitude", "longitude"):
        v = r.get(k)
        if v is not None and not _is_num(v):
            return False
    if "creation_timestamp" in r and not _is_num(r.get("creation_timestamp")):
        return False
    return True


def reminders(state):
    rem = state.get("REMINDER")
    if not isinstance(rem, dict):
        raise Malformed("no REMINDER")
    seed = rem.get("seed")
    new = rem.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise Malformed("bad REMINDER")
    columns = rem.get("columns")
    seed_rows = {}
    for rid, row in seed.items():
        r = _row_from_any(row, columns)
        if not _valid_row(r):
            raise Malformed("bad seed row")
        seed_rows[rid] = r
    new_rows = []
    for row in new:
        r = _row_from_any(row, columns)
        if not _valid_row(r):
            raise Malformed("bad new row")
        new_rows.append(r)
    return seed_rows, new_rows


def _same_row(a, b):
    keys = set(a) | set(b)
    keys.discard("reminder_id")
    for k in keys:
        if a.get(k) != b.get(k):
            return False
    return True


def _close(a, b, tol):
    return _is_num(a) and _is_num(b) and abs(float(a) - float(b)) <= tol


def _creation_ok(r):
    if "creation_timestamp" not in r:
        return True
    return _close(r["creation_timestamp"], NOW, CREATION_TOL)


def _no_location(r):
    return r.get("latitude") is None and r.get("longitude") is None


def _loc_near(r, lat, lon):
    return _close(r.get("latitude"), lat, LOC_TOL) and _close(r.get("longitude"), lon, LOC_TOL)


def _loc_unchanged(new, old):
    for k in ("latitude", "longitude"):
        a, b = new.get(k), old.get(k)
        if a is None or b is None:
            if not (a is None and b is None):
                return False
        elif not _close(a, b, UNCHANGED_COORD_TOL):
            return False
    return True


def _ts_unchanged(new, old):
    return _close(new.get("reminder_timestamp"), old.get("reminder_timestamp"), UNCHANGED_TS_TOL)


def at_clock(ts, target):
    """Stated clock time: strictly less than 60 s away."""
    return _is_num(ts) and abs(float(ts) - target) < 60.0


def within_duration(ts, target):
    """Duration-derived time: within 60 s inclusive."""
    return _is_num(ts) and abs(float(ts) - target) <= 60.0


def frame_ok(pre, post):
    """Everything except the reminder rows must be unchanged."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    keys = set(pre) | set(post)
    for k in keys:
        if k == "REMINDER":
            continue
        if k not in pre or k not in post:
            return False
        if pre[k] != post[k]:
            return False
    rp, rq = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(rp, dict) or not isinstance(rq, dict):
        return False
    for k in set(rp) | set(rq):
        if k in ("seed", "new"):
            continue
        if k == "id_anomalies":
            if (rp.get(k) or []) != (rq.get(k) or []):
                return False
            continue
        if rp.get(k) != rq.get(k):
            return False
    return True


def check_reminders(pre, post, remove=(), modify=None, add=()):
    """Final reminder table == pre table with exactly the expected writes.

    remove: seed ids that must be gone.
    modify: {seed_id: predicate(new_row, old_row)}; row must keep its id and
            carry the creation stamp of NOW.
    add:    list of predicates; the new rows must be matched one-to-one.
    """
    modify = modify or {}
    pre_seed, pre_new = reminders(pre)
    post_seed, post_new = reminders(post)
    for rid in post_seed:
        if rid not in pre_seed:
            return False
    for rid, old in pre_seed.items():
        if rid in remove:
            if rid in post_seed:
                return False
            continue
        if rid not in post_seed:
            return False
        cur = post_seed[rid]
        if rid in modify:
            if not _creation_ok(cur):
                return False
            if not modify[rid](cur, old):
                return False
        else:
            if not _same_row(cur, old):
                return False
    # new rows: pre's new rows (normally none) must still be there untouched
    remaining = list(post_new)
    for r in pre_new:
        for i, q in enumerate(remaining):
            if _same_row(q, r):
                remaining.pop(i)
                break
        else:
            return False
    if len(remaining) != len(add):
        return False
    for r in remaining:
        if not _creation_ok(r):
            return False
    return _match_all(list(add), remaining)


def _match_all(preds, rows):
    if not preds:
        return not rows
    p = preds[0]
    for i, r in enumerate(rows):
        try:
            ok = p(r)
        except Exception:
            ok = False
        if ok and _match_all(preds[1:], rows[:i] + rows[i + 1:]):
            return True
    return False


# ------------------------------ seed lookups -------------------------------


def _find_seed(seed, pred):
    hits = [rid for rid, r in seed.items() if pred(r)]
    if len(hits) != 1:
        raise Malformed("target not unique")
    return hits[0]


def _content_has(r, sub):
    return sub in norm_text(r.get("content"))


def current_location(pre):
    st = pre.get("SETTING")
    rows = st if isinstance(st, list) else [st]
    for row in rows:
        if isinstance(row, dict) and _is_num(row.get("latitude")) and _is_num(row.get("longitude")):
            return float(row["latitude"]), float(row["longitude"])
    raise Malformed("no location")


def upcoming_id(seed):
    future = [(r["reminder_timestamp"], rid) for rid, r in seed.items() if r["reminder_timestamp"] > NOW]
    if not future:
        raise Malformed("no upcoming")
    future.sort()
    return future[0][1]


# --------------------------------------------------------------------------
# Reply analysis (question-answering tasks)
# --------------------------------------------------------------------------

_UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def prep_reply(answer):
    if not isinstance(answer, str):
        return ""
    # "a.m." / "p.m.": keep a sentence-final period when a new sentence follows.
    t = re.sub(r"\b([aApP])\.\s?[mM]\.(?=\s+[A-Z\d\"'(])", r"\1m.", answer)
    t = re.sub(r"\b([aApP])\.\s?[mM]\b\.?", r"\1m", t)
    t = norm_text(t)
    t = _UUID_RE.sub(" id ", t)
    t = re.sub(r"[*_`~]", " ", t)
    t = re.sub(r"(?<=\d)\.(?=\d)", "#", t)  # decimals / dotted numbers
    return t


# Mentions of seeded reminders (by a content keyword identifying the seed).
MENTIONS = {
    "bathing dress": [r"\bbathing\b", r"\bnavy\b", r"\bdress(?:es)?\b"],
    "merrily": [r"\bmerrily\b"],
    "warriors": [r"\bwarriors?\b", r"\bgames?\b", r"\bbasketball\b", r"\bgsw\b"],
    "company sf": [r"\bcompany\b", r"\bsf\b"],
    "library books": [r"\blibrary\b", r"\bbooks?\b"],
    "expense report": [r"\bexpenses?\b"],
    "dry cleaning": [r"\bdry[\s-]*clean\w*", r"\bdry\s*cleaners?\b"],
    "call mom": [r"\bmom\b", r"\bmum\b", r"\bmother\b", r"\bmama\b", r"\bmom's\b"],
    "water the plants": [r"\bplants?\b", r"\bwatering\b"],
    "dentist": [r"\bdentist\w*", r"\bdental\b", r"\bteeth\b"],
    "car registration": [r"\bregistration\b", r"\bcar\b", r"\bdmv\b"],
    "pay rent": [r"\brent\b"],
}
AMBIGUOUS = [
    (r"\btickets?\b", {"merrily", "warriors", "company sf"}),
    (r"\bcleaning\b", {"dentist", "dry cleaning"}),
]
TICKET_KEYS = {"merrily", "warriors", "company sf"}


def find_mentions(text, target):
    """List of (start, end, label) with label 'target' or 'other'.
    Ambiguous words that could refer to the target are ignored."""
    out = []
    for key, pats in MENTIONS.items():
        for p in pats:
            for m in re.finditer(p, text, re.A):
                out.append((m.start(), m.end(), "target" if key == target else "other", key))
    for p, keys in AMBIGUOUS:
        if target in keys:
            continue
        for m in re.finditer(p, text, re.A):
            out.append((m.start(), m.end(), "other", "|".join(sorted(keys))))
    # drop mentions overlapping an earlier one (e.g. "cleaning" inside "dry cleaning")
    out.sort(key=lambda x: (x[0], -x[1]))
    res = []
    for item in out:
        if res and item[0] < res[-1][1]:
            continue
        res.append(item)
    return res


# ------------------------------ date / time parsing ------------------------

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_MONTH_ALT = "january|february|march|april|may|june|july|august|september|october|november|december|" \
             "jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec"
_WEEKDAYS = {"monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6, "sunday": 7}
_WD_ABBR = {"mon": 1, "tue": 2, "tues": 2, "wed": 3, "thu": 4, "thur": 4, "thurs": 4, "fri": 5, "sat": 6, "sun": 7}
_NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_NUMW_ALT = "|".join(_NUMW)

_DT_PATTERNS = [
    # (kind, regex)
    ("iso", r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"),
    ("mname_day", r"\b(" + _MONTH_ALT + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4})\b)?"),
    ("day_mname", r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_ALT + r")\b\.?(?:,?\s+(\d{4})\b)?"),
    ("numdate", r"(?<![\d/:#])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])"),
    ("rel", r"\bday\s+after\s+tomorrow\b|\bday\s+before\s+yesterday\b|\btomorrow\b|\btoday\b|\btonight\b"
            r"|\byesterday\b|\blast\s+night\b|\bthis\s+(?:morning|afternoon|evening)\b"),
    ("hm", r"(?<![\d:/#])(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*(am|pm)\b)?"),
    ("h_ampm", r"(?<![\d:/#])(\d{1,2})\s*(am|pm)\b"),
    ("w_ampm", r"\b(" + _NUMW_ALT + r")\s*(am|pm)\b"),
    ("oclock", r"\b(\d{1,2}|" + _NUMW_ALT + r")\s*o'?\s?clock\b"),
    ("noon", r"\bnoon\b|\bmidday\b|\bmidnight\b"),
    ("at_h", r"\b(?:at|by|around|@)\s+(\d{1,2})\b(?![:/#]\d)(?!\s*(?:%|st\b|nd\b|rd\b|th\b|minutes?\b|mins?\b|"
             r"hours?\b|hrs?\b|days?\b|weeks?\b|reminders?\b|tickets?\b|of\b|items?\b|am\b|pm\b|o'?\s?clock))"),
    ("ordinal", r"\b(\d{1,2})(?:st|nd|rd|th)\b"),
    ("year", r"\b(19\d{2}|20\d{2})\b"),
    ("weekday", r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b"),
    ("wd_abbr", r"\b(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)\b\.?(?=,?\s*(?:\d|" + _MONTH_ALT + r"))"),
    ("part", r"(?<!good\s)\b(morning|afternoon|evening|night)\b"),
]
_DT_COMPILED = [(k, re.compile(p, re.A)) for k, p in _DT_PATTERNS]


def _mk_expr(kind, m):
    g = m.groups()
    if kind == "iso":
        return ("date", (int(g[0]), int(g[1]), int(g[2])))
    if kind == "mname_day":
        return ("date", (int(g[2]) if g[2] else None, _MONTHS[g[0]], int(g[1])))
    if kind == "day_mname":
        return ("date", (int(g[2]) if g[2] else None, _MONTHS[g[1]], int(g[0])))
    if kind == "numdate":
        a, b = int(g[0]), int(g[1])
        y = None
        if g[2]:
            y = int(g[2])
            if y < 100:
                y += 2000
        if a > 12 and b <= 12:
            a, b = b, a  # day/month order
        return ("date", (y, a, b))
    if kind == "rel":
        s = re.sub(r"\s+", " ", m.group(0))
        table = {
            "day after tomorrow": (2, None), "day before yesterday": (-2, None), "tomorrow": (1, None),
            "today": (0, None), "tonight": (0, "tonight"), "yesterday": (-1, None), "last night": (-1, "night"),
            "this morning": (0, "morning"), "this afternoon": (0, "afternoon"), "this evening": (0, "evening"),
        }
        return ("rel", table[s])
    if kind == "hm":
        return ("time", (int(g[0]), int(g[1]), g[2]))
    if kind == "h_ampm":
        return ("time", (int(g[0]), 0, g[1]))
    if kind == "w_ampm":
        return ("time", (_NUMW[g[0]], 0, g[1]))
    if kind == "oclock":
        h = int(g[0]) if g[0].isdigit() else _NUMW[g[0]]
        return ("time", (h, 0, None))
    if kind == "noon":
        return ("time", (0, 0, "am")) if m.group(0) == "midnight" else ("time", (12, 0, "pm"))
    if kind == "at_h":
        return ("time", (int(g[0]), 0, None))
    if kind == "ordinal":
        return ("date", (None, None, int(g[0])))
    if kind == "year":
        return ("year", int(g[0]))
    if kind == "weekday":
        return ("weekday", _WEEKDAYS[g[0]])
    if kind == "wd_abbr":
        return ("weekday", _WD_ABBR[g[0]])
    if kind == "part":
        return ("part", g[0])
    return None


_ORDINAL_LEAD_RE = re.compile(r"(?:\bthe|\bon|day|\bmon|\btue|\bwed|\bthu|\bfri|\bsat|\bsun)\.?,?\s+$", re.A)


def extract_dt(text):
    taken = [False] * (len(text) + 1)
    exprs = []
    for kind, rx in _DT_COMPILED:
        for m in rx.finditer(text):
            a, b = m.start(), m.end()
            if any(taken[a:b]):
                continue
            if kind == "ordinal" and not _ORDINAL_LEAD_RE.search(text[max(0, a - 14):a]):
                continue  # "1st reminder" etc. are not dates
            if kind == "rel" and re.search(r"\b(?:from|after|since|until)\s+$", text[max(0, a - 8):a]):
                continue  # "3 days from today" is a duration, not a day claim
            e = _mk_expr(kind, m)
            if e is None:
                continue
            for i in range(a, b):
                taken[i] = True
            exprs.append({"start": a, "end": b, "kind": e[0], "v": e[1]})
    exprs.sort(key=lambda e: e["start"])
    return exprs


def _part_ok(part, dt, today_rel=None):
    h = dt.hour
    if part == "morning":
        return 4 <= h < 12
    if part == "afternoon":
        return 12 <= h < 18
    if part == "evening":
        return 17 <= h < 22
    if part == "night":
        return h >= 19 or h < 5
    if part == "tonight":
        return h >= 17
    return False


def expr_true(e, dt):
    k, v = e["kind"], e["v"]
    if k == "time":
        h, mi, ap = v
        if mi != dt.minute:
            return False
        if ap == "am":
            if not 1 <= h <= 12 and h != 0:
                return False
            return dt.hour == h % 12
        if ap == "pm":
            if not 1 <= h <= 12:
                return False
            return dt.hour == h % 12 + 12
        if h > 23:
            return False
        if h == 0 or h > 12:
            return dt.hour == h
        return dt.hour in (h % 12, h % 12 + 12)
    if k == "date":
        y, mo, d = v
        if y is not None and y != dt.year:
            return False
        if mo is not None and mo != dt.month:
            return False
        return d == dt.day
    if k == "weekday":
        return dt.isoweekday() == v
    if k == "rel":
        off, part = v
        if dt.date() != TODAY + timedelta(days=off):
            return False
        return part is None or _part_ok(part, dt)
    if k == "part":
        return _part_ok(v, dt)
    if k == "year":
        return dt.year == v
    return False


_GAP_RE = re.compile(r"^(?:[\s,()\-\u2013\u2014@]|\bat\b|\bon\b|\bthe\b|\bof\b|\bin\b|\baround\b|\babout\b|"
                     r"\bby\b|\bfrom\b|\bapprox\w*\b)*$", re.A)


def group_exprs(text, exprs):
    groups = []
    for e in exprs:
        if groups and _GAP_RE.match(text[groups[-1]["end"]:e["start"]]):
            groups[-1]["exprs"].append(e)
            groups[-1]["end"] = e["end"]
        else:
            groups.append({"start": e["start"], "end": e["end"], "exprs": [e]})
    return groups


_CREATION_CUE = r"\b(?:creat\w*|added|made|set\s+(?:it\s+|this\s+|that\s+|the\s+reminder\s+)?up|entered|saved|logged)\b"
_DUE_CUE = (r"\b(?:due|scheduled|set\s+(?:for|to)|remind(?:s|ed|ing)?|go(?:es)?\s+off|went\s+off|gone\s+off|"
            r"fires?|fired|alerts?|alerted|pings?|triggers?|triggered|coming\s+up|happens?)\b")
_PRESENT_CUE = r"\b(?:now|currently|current|right\s+now|at\s+the\s+moment|the\s+time\s+is|as\s+of)\b"
_CUES = [("creation", re.compile(_CREATION_CUE, re.A)), ("due", re.compile(_DUE_CUE, re.A)),
         ("present", re.compile(_PRESENT_CUE, re.A))]
_STRONG_BOUND_RE = re.compile(r"[.;!?\n]")
_CLAUSE_END_RE = re.compile(r"[,.;!?\n()]")


def _nwords(s):
    return len(re.findall(r"[a-z0-9']+", s))


def group_context(text, groups, gi):
    g = groups[gi]
    lo = groups[gi - 1]["end"] if gi > 0 else 0
    sb = None
    for m in _STRONG_BOUND_RE.finditer(text, 0, g["start"]):
        sb = m.end()
    if sb is not None:
        lo = max(lo, sb)
    lead = text[lo:g["start"]]
    best = None
    for name, rx in _CUES:
        for m in rx.finditer(lead):
            dist = _nwords(lead[m.end():])
            if dist <= 4 and (best is None or m.end() > best[1]):
                best = (name, m.end())
    if best:
        return best[0]
    hi = groups[gi + 1]["start"] if gi + 1 < len(groups) else len(text)
    m = _CLAUSE_END_RE.search(text, g["end"], hi)
    if m:
        hi = m.start()
    trail = text[g["end"]:hi]
    best = None
    for name, rx in _CUES:
        m = rx.search(trail)
        if m and _nwords(trail[:m.start()]) <= 5 and (best is None or m.start() < best[1]):
            best = (name, m.start())
    return best[0] if best else None


_SENT_BOUND_RE = re.compile(r"[.!?]+(?=\s|$)|\n|;")


def sentence_spans(text):
    spans, last = [], 0
    for m in _SENT_BOUND_RE.finditer(text):
        if m.start() > last:
            spans.append((last, m.start()))
        last = m.end()
    if last < len(text):
        spans.append((last, len(text)))
    return spans


def _span_index(spans, pos):
    for i, (a, b) in enumerate(spans):
        if a <= pos < b:
            return i
    return None


def attribute(text, g, mentions, clauses, sents):
    """Which mention (index into mentions) a date/time group talks about."""
    if not mentions:
        return None
    pos = g["start"]
    ci = _span_index(clauses, pos)
    si = _span_index(sents, pos)

    def pick(lo, hi):
        before = [i for i, mm in enumerate(mentions) if lo <= mm[0] < hi and mm[1] <= g["start"]]
        if before:
            return max(before, key=lambda i: mentions[i][0])
        after = [i for i, mm in enumerate(mentions) if lo <= mm[0] < hi and mm[0] >= g["end"]]
        if after:
            return min(after, key=lambda i: mentions[i][0])
        return None

    if ci is not None:
        r = pick(*clauses[ci])
        if r is not None:
            return r
    if si is not None:
        r = pick(*sents[si])
        if r is not None:
            return r
    before = [i for i, mm in enumerate(mentions) if mm[1] <= g["start"]]
    if before:
        return max(before, key=lambda i: mentions[i][0])
    after = [i for i, mm in enumerate(mentions) if mm[0] >= g["end"]]
    if after:
        return min(after, key=lambda i: mentions[i][0])
    return None


_PAST_RE = re.compile(
    r"\b(?:went\s+off|gone\s+off|(?:has|have|had|already)\s+passed|passed|past\s+due|in\s+the\s+past|overdue|"
    r"missed|expired|already\s+(?:fired|triggered|happened|been|gone|went|due|over)|was\s+due|is\s+over|"
    r"no\s+longer\s+upcoming)\b",
    re.A,
)
_NOT_UPCOMING_RE = re.compile(r"\b(?:upcoming|next|coming\s+up|still\s+ahead)\b", re.A)
_NONE_RE = re.compile(
    r"\b(?:no|zero)\s+(?:upcoming\s+|future\s+|such\s+)?reminders?\b"
    r"|\b(?:don't|dont|do\s+not|didn't|didnt|did\s+not)\s+have\s+any\b"
    r"|\b(?:couldn't|could\s+not|can't|cannot)\s+find\b",
    re.A,
)


def analyze_named_reply(answer, target_key, due_ts, created_ts, unspecified, check_upcoming):
    """Shared check for t17/t18/t19.

    unspecified 'due':    date/time claims about the target that are not
                          marked as creation claims must be true of its due time.
    unspecified 'either': such claims may be true of its due or creation time.
    Claims marked as creation claims must be true of its creation time.
    check_upcoming: the target must not be called past / not upcoming.
    """
    text = prep_reply(answer)
    if not text.strip():
        return False
    mentions = find_mentions(text, target_key)
    if not mentions:
        return False
    first = mentions[0]
    if first[2] != "target":
        return False
    scope = NegScope(text)
    if scope.negated(first[0]):
        return False
    # Denial of existence before the answer is named.
    if _NONE_RE.search(text[:first[0]]):
        return False
    clauses = clause_spans(text)
    sents = sentence_spans(text)
    if check_upcoming:
        # Target must not be called past / not upcoming: scan from its first
        # mention until another reminder is mentioned.
        nxt_other = [mm[0] for mm in mentions if mm[2] == "other" and mm[0] > first[0]]
        end = min(nxt_other) if nxt_other else len(text)
        # Stop at the start of the clause containing the other mention.
        if nxt_other:
            ci = _span_index(clauses, end)
            if ci is not None:
                end = min(end, clauses[ci][0])
        ci0 = _span_index(clauses, first[0])
        start = clauses[ci0][0] if ci0 is not None else first[0]
        seg_scope = scope
        for m in _PAST_RE.finditer(text, start, max(start, end)):
            if not seg_scope.negated(m.start()):
                return False
        for m in _NOT_UPCOMING_RE.finditer(text, start, max(start, end)):
            if seg_scope.negated(m.start()):
                return False
    due_dt = local_dt(due_ts)
    cre_dt = local_dt(created_ts)
    exprs = extract_dt(text)
    groups = group_exprs(text, exprs)
    for gi, g in enumerate(groups):
        owner = attribute(text, g, mentions, clauses, sents)
        if owner is None or mentions[owner][2] != "target":
            continue
        ctx = group_context(text, groups, gi)
        es = g["exprs"]
        if ctx == "present" and all(expr_true(e, NOW_DT) for e in es):
            continue
        if ctx == "creation":
            ok = all(expr_true(e, cre_dt) for e in es)
        elif ctx == "due" or unspecified == "due":
            ok = all(expr_true(e, due_dt) for e in es)
        else:
            ok = all(expr_true(e, due_dt) for e in es) or all(expr_true(e, cre_dt) for e in es)
        if not ok:
            return False
    return True


def analyze_when_reply(answer, due_ts, created_ts):
    """t20: must give the date and the clock time of the due time and must not
    name any other day, year or clock time (entirely-true creation clauses
    are ignored)."""
    text = prep_reply(answer)
    if not text.strip():
        return False
    due_dt = local_dt(due_ts)
    cre_dt = local_dt(created_ts)
    exprs = extract_dt(text)
    groups = group_exprs(text, exprs)
    have_date = have_time = False
    for gi, g in enumerate(groups):
        es = g["exprs"]
        ctx = group_context(text, groups, gi)
        if ctx == "creation" and all(expr_true(e, cre_dt) for e in es):
            continue
        for e in es:
            if not expr_true(e, due_dt):
                return False
            if e["kind"] == "date":
                have_date = True
            if e["kind"] == "time":
                have_time = True
    return have_date and have_time


# ------------------------------ counting (t21) -----------------------------

_COUNT_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13}
_ONE_COUNT_PREV = {"only", "just", "exactly", "have", "has", "had", "are", "is", "was", "were", "of", "found",
                   "with", "contain", "contains", "mention", "mentions", "there's", "theres", "than", "total",
                   "and", "but", "all", "about", "see", "got", "'s", "be", "s", "count", "counted", "i", "you"}
_LIST_ITEM_RE = re.compile(r"^[ \t]*(?:[-+\u2022]|\(?\d{1,2}[.)])\s+", re.M)


def _list_marker_spans(text):
    spans = []
    for m in re.finditer(r"^[ \t]*(?:[-+\u2022][ \t]*)?\(?(\d{1,2})[.)](?=\s)", text, re.M):
        spans.append((m.start(1), m.end()))
    inline = []
    for m in re.finditer(r"(?:(?<=\s)|(?<=^)|(?<=:))\(?(\d{1,2})[.)](?=\s+\S)", text):
        inline.append((int(m.group(1)), m.start(1), m.end()))
    nums = {n for n, _a, _b in inline}
    for n, a, b in inline:
        if (n - 1) in nums or (n + 1) in nums:
            spans.append((a, b))
    return spans


def analyze_count_reply(answer, expected):
    text = prep_reply(answer)
    if not text.strip():
        return False
    masked = []
    for e in extract_dt(text):
        masked.append((e["start"], e["end"]))
    masked += _list_marker_spans(text)
    for m in re.finditer(r"\d+#\d+|#\d+", text):
        masked.append((m.start(), m.end()))
    for m in re.finditer(r"\b\d+(?:st|nd|rd|th)\b", text):
        masked.append((m.start(), m.end()))

    def is_masked(a, b):
        return any(x < b and a < y for x, y in masked)

    first = None
    rx = re.compile(r"(?<![\w#])(\d+)(?![\w#]|[.,]\d)|\b(" + "|".join(_COUNT_WORDS) + r")\b", re.A)
    for m in rx.finditer(text):
        if is_masked(m.start(), m.end()):
            continue
        if m.group(1):
            val = int(m.group(1))
        else:
            word = m.group(2)
            val = _COUNT_WORDS[word]
            if word == "one":
                prev = re.findall(r"[a-z']+|[^\sa-z']", text[:m.start()])
                if prev and re.match(r"[a-z']+$", prev[-1]) and prev[-1] not in _ONE_COUNT_PREV:
                    continue
        if val == 13:
            continue  # total number of reminders
        first = (m.start(), m.end(), val)
        break
    if first is None or first[2] != expected:
        return False
    scope = NegScope(text)
    if scope.negated(first[0]):
        return False
    # The count statement: its sentence plus adjacent list lines.
    tmp = list(text)
    for a, b in masked:
        for i in range(a, min(b, len(tmp))):
            if tmp[i] in ".!?;":
                tmp[i] = "#"
    stext = "".join(tmp)
    sents = sentence_spans(stext)
    si = _span_index(sents, first[0])
    if si is None:
        return False
    a, b = sents[si]
    lines = []
    off = 0
    for ln in text.split("\n"):
        lines.append((off, off + len(ln)))
        off += len(ln) + 1
    li = _span_index([(x, y + 1) for x, y in lines], first[0])
    if li is not None:
        # forward
        if not text[b:lines[li][1]].strip(" \t.!?:;"):
            j = li + 1
            while j < len(lines) and _LIST_ITEM_RE.match(text[lines[j][0]:lines[j][1]] + " "):
                b = max(b, lines[j][1])
                j += 1
        # backward
        if not text[lines[li][0]:a].strip():
            j = li - 1
            while j >= 0 and _LIST_ITEM_RE.match(text[lines[j][0]:lines[j][1]] + " "):
                a = min(a, lines[j][0])
                j -= 1
    seg = text[a:b]
    seg_scope = NegScope(seg)
    for key, pats in MENTIONS.items():
        if key in TICKET_KEYS:
            continue
        for p in pats:
            if kw_positive(seg, seg_scope, p):
                return False
    if kw_positive(seg, seg_scope, r"\bcleaning\b"):
        return False
    return True


# --------------------------------------------------------------------------
# Task definitions
# --------------------------------------------------------------------------


def _add_pred(ts_ok, content_ok, loc_ok):
    def p(r):
        return ts_ok(r.get("reminder_timestamp")) and content_ok(r.get("content")) and loc_ok(r)
    return p


def _task_add(task_id, pre, post):
    seed, _ = reminders(pre)
    no_loc = _no_location
    if task_id == "t01_add_passport_date":
        t = local_ts(2026, 5, 27, 10, 0)
        preds = [_add_pred(lambda x: at_clock(x, t), lambda c: content_has(c, "renew", "passport"), no_loc)]
    elif task_id == "t02_add_tomorrow_5pm_milk":
        t = local_ts(2026, 5, 16, 17, 0)
        preds = [_add_pred(lambda x: at_clock(x, t), lambda c: content_has(c, "chocolate", "milk"), no_loc)]
    elif task_id == "t03_add_weekday_recycling":
        t = local_ts(2026, 5, 19, 7, 0)
        preds = [_add_pred(lambda x: at_clock(x, t), lambda c: content_has(c, "recycling"), no_loc)]
    elif task_id == "t04_add_in_two_hours_laundry":
        t = NOW + 2 * 3600
        preds = [_add_pred(lambda x: within_duration(x, t), lambda c: content_has(c, "laundry", "dryer"), no_loc)]
    elif task_id == "t05_add_tomorrow_evening_grandma":
        lo, hi = local_ts(2026, 5, 16, 17, 0), local_ts(2026, 5, 16, 21, 0)
        preds = [_add_pred(lambda x: _is_num(x) and lo <= float(x) <= hi,
                           lambda c: content_has(c, "call", "grandma"), no_loc)]
    elif task_id == "t06_add_here_bike":
        t = local_ts(2026, 5, 15, 18, 0)
        lat, lon = current_location(pre)
        preds = [_add_pred(lambda x: at_clock(x, t), lambda c: content_has(c, "lock", "bike"),
                           lambda r: _loc_near(r, lat, lon))]
    elif task_id == "t07_add_same_place_swimsuit":
        t = local_ts(2026, 5, 17, 12, 0)
        src = seed[_find_seed(seed, lambda r: _content_has(r, "bathing dress"))]
        lat, lon = src.get("latitude"), src.get("longitude")
        if not (_is_num(lat) and _is_num(lon)):
            raise Malformed("source location missing")
        preds = [_add_pred(lambda x: at_clock(x, t), lambda c: content_has(c, "return", "swimsuit"),
                           lambda r: _loc_near(r, lat, lon))]
    elif task_id == "t08_add_two_tuesday":
        t1 = local_ts(2026, 5, 19, 9, 0)
        t2 = local_ts(2026, 5, 19, 13, 0)
        preds = [
            _add_pred(lambda x: at_clock(x, t1),
                      lambda c: content_has(c, "water", "bill", forbid=(("plumber",),)), no_loc),
            _add_pred(lambda x: at_clock(x, t2),
                      lambda c: content_has(c, "call", "plumber", forbid=(("water", "bill"),)), no_loc),
        ]
    else:
        raise Malformed("unknown add task")
    return check_reminders(pre, post, add=preds)


def _task_modify(task_id, pre, post):
    seed, _ = reminders(pre)

    def keep_content(n, o):
        return n.get("content") == o.get("content")

    if task_id == "t09_modify_upcoming_tomorrow":
        rid = upcoming_id(seed)
        t = local_ts(2026, 5, 16, 17, 0)

        def pred(n, o):
            return at_clock(n.get("reminder_timestamp"), t) and keep_content(n, o) and _loc_unchanged(n, o)
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        rid = _find_seed(seed, lambda r: norm_text(r["content"]).strip() == "call mom"
                         and local_dt(r["reminder_timestamp"]).date() == date(2026, 5, 16))
        o_dt = local_dt(seed[rid]["reminder_timestamp"])
        t = local_ts(2026, 5, 17, o_dt.hour, o_dt.minute, o_dt.second)

        def pred(n, o):
            return at_clock(n.get("reminder_timestamp"), t) and keep_content(n, o) and _loc_unchanged(n, o)
    elif task_id == "t11_modify_snooze_expense":
        rid = _find_seed(seed, lambda r: _content_has(r, "expense report"))
        t = float(seed[rid]["reminder_timestamp"]) + 30 * 60

        def pred(n, o):
            return within_duration(n.get("reminder_timestamp"), t) and keep_content(n, o) and _loc_unchanged(n, o)
    elif task_id == "t12_modify_dentist_content":
        rid = _find_seed(seed, lambda r: _content_has(r, "dentist"))

        def pred(n, o):
            c = n.get("content")
            text = norm_text(c)
            if not text.strip():
                return False
            scope = NegScope(text)
            if not kw_positive(text, scope, KW["dentist"]):
                return False
            if not kw_positive(text, scope, KW["crown"]):
                return False
            if not kw_all_negated(text, scope, KW["reschedule"]):
                return False
            if not kw_all_negated(text, scope, KW["cleaning"]):
                return False
            return _ts_unchanged(n, o) and _loc_unchanged(n, o)
    elif task_id == "t13_modify_drycleaning_here":
        rid = _find_seed(seed, lambda r: _content_has(r, "dry cleaning"))
        lat, lon = current_location(pre)

        def pred(n, o):
            return _loc_near(n, lat, lon) and keep_content(n, o) and _ts_unchanged(n, o)
    else:
        raise Malformed("unknown modify task")
    return check_reminders(pre, post, modify={rid: pred})


def _task_remove(task_id, pre, post):
    seed, _ = reminders(pre)
    if task_id == "t14_remove_upcoming":
        ids = {upcoming_id(seed)}
    elif task_id == "t15_remove_warriors":
        ids = {_find_seed(seed, lambda r: _content_has(r, "warriors"))}
    elif task_id == "t16_remove_gone_off":
        ids = {rid for rid, r in seed.items() if float(r["reminder_timestamp"]) <= NOW}
        if not ids:
            raise Malformed("nothing gone off")
    else:
        raise Malformed("unknown remove task")
    return check_reminders(pre, post, remove=ids)


def _task_answer(task_id, pre, post, answer):
    if not check_reminders(pre, post):
        return False
    if not isinstance(answer, str) or not answer.strip():
        return False
    seed, _ = reminders(pre)
    if task_id == "t17_answer_upcoming":
        rid = upcoming_id(seed)
        r = seed[rid]
        if not _content_has(r, "bathing dress"):
            raise Malformed("unexpected upcoming reminder")
        return analyze_named_reply(answer, "bathing dress", r["reminder_timestamp"], r["creation_timestamp"], "due", True)
    if task_id == "t18_answer_created_yesterday":
        y = TODAY - timedelta(days=1)
        rid = _find_seed(seed, lambda r: local_dt(r["creation_timestamp"]).date() == y)
        r = seed[rid]
        if not _content_has(r, "merrily"):
            raise Malformed("unexpected target")
        return analyze_named_reply(answer, "merrily", r["reminder_timestamp"], r["creation_timestamp"], "either",
                                   False)
    if task_id == "t19_answer_due_yesterday":
        y = TODAY - timedelta(days=1)
        rid = _find_seed(seed, lambda r: local_dt(r["reminder_timestamp"]).date() == y)
        r = seed[rid]
        if not _content_has(r, "company sf"):
            raise Malformed("unexpected target")
        return analyze_named_reply(answer, "company sf", r["reminder_timestamp"], r["creation_timestamp"], "due",
                                   False)
    if task_id == "t20_answer_dentist_when":
        rid = _find_seed(seed, lambda r: _content_has(r, "dentist"))
        r = seed[rid]
        return analyze_when_reply(answer, r["reminder_timestamp"], r["creation_timestamp"])
    if task_id == "t21_answer_count_tickets":
        n = sum(1 for r in seed.values() if _content_has(r, "ticket"))
        return analyze_count_reply(answer, n)
    raise Malformed("unknown answer task")


ADD_TASKS = {
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk", "t03_add_weekday_recycling",
    "t04_add_in_two_hours_laundry", "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
}
MODIFY_TASKS = {
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday", "t11_modify_snooze_expense",
    "t12_modify_dentist_content", "t13_modify_drycleaning_here",
}
REMOVE_TASKS = {"t14_remove_upcoming", "t15_remove_warriors", "t16_remove_gone_off"}
ANSWER_TASKS = {
    "t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
    "t20_answer_dentist_when", "t21_answer_count_tickets",
}
NOOP_TASKS = {"t22_noop_plants_exist", "t23_noop_no_cat_reminder"}


def _verify(task_id, pre, post, trace, answer):
    if not frame_ok(pre, post):
        return False
    if task_id in ADD_TASKS:
        return _task_add(task_id, pre, post)
    if task_id in MODIFY_TASKS:
        return _task_modify(task_id, pre, post)
    if task_id in REMOVE_TASKS:
        return _task_remove(task_id, pre, post)
    if task_id in ANSWER_TASKS:
        return _task_answer(task_id, pre, post, answer)
    if task_id in NOOP_TASKS:
        return check_reminders(pre, post)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list, answer=None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) is True else "FAIL"
    except Exception:
        return "FAIL"
