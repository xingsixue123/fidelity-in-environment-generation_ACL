"""Grader for the reminder-app tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The verdict is based on the final state (compared with the pre-state) and, for questions, on the
final answer text.  The trace is not needed for the verdict (tool-call paths are free; only the
outcome counts).  Never raises; pure standard library; deterministic.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re

NOW_DEFAULT = 1778862600.0  # frozen device clock of the pre-state (Fri 2026-05-15 09:30 PDT)
TS_TOL = 60.0  # tolerance (s) on reminder times
CTS_TOL = 60.0  # tolerance (s) on "creation_timestamp == now" for touched rows
LOC_TOL = 1e-4  # tolerance (deg) on coordinates the agent had to copy
EPS = 1e-6  # numeric equality for "unchanged"

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# ----------------------------------------------------------------------------------------------
# Time zone helpers (America/Los_Angeles)
# ----------------------------------------------------------------------------------------------
try:
    from zoneinfo import ZoneInfo

    _TZ = ZoneInfo("America/Los_Angeles")
    _dt.datetime(2026, 1, 1, tzinfo=_TZ).utcoffset()
except Exception:  # pragma: no cover
    _TZ = None


def _nth_sunday(year, month, n):
    d = _dt.date(year, month, 1)
    d += _dt.timedelta(days=(6 - d.weekday()) % 7)
    return d + _dt.timedelta(weeks=n - 1)


def _manual_off(ts):
    utc = _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=ts)
    start = _dt.datetime.combine(_nth_sunday(utc.year, 3, 2), _dt.time(10, 0))
    end = _dt.datetime.combine(_nth_sunday(utc.year, 11, 1), _dt.time(9, 0))
    return -7 if start <= utc < end else -8


def local(ts):
    if _TZ is not None:
        return _dt.datetime.fromtimestamp(ts, _TZ).replace(tzinfo=None)
    return _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=ts + _manual_off(ts) * 3600)


def to_ts(d: _dt.datetime) -> float:
    if _TZ is not None:
        return d.replace(tzinfo=_TZ, fold=0).timestamp()
    base = (d - _dt.datetime(1970, 1, 1)).total_seconds()
    off = _manual_off(base + 8 * 3600)
    ts = base - off * 3600
    if _manual_off(ts) != off:
        ts = base - _manual_off(ts) * 3600
    return ts


def at(day: _dt.date, hour, minute=0):
    return to_ts(_dt.datetime(day.year, day.month, day.day, hour, minute))


def next_weekday(today: _dt.date, isoweekday: int, include_today=False) -> _dt.date:
    delta = (isoweekday - today.isoweekday()) % 7
    if delta == 0 and not include_today:
        delta = 7
    return today + _dt.timedelta(days=delta)


# ----------------------------------------------------------------------------------------------
# Generic helpers
# ----------------------------------------------------------------------------------------------
def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _feq(a, b, tol=EPS):
    if a is None or b is None:
        return a is None and b is None
    if not (_num(a) and _num(b)):
        return a == b
    return abs(float(a) - float(b)) <= tol


def _norm(s):
    s = str(s).lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", " - ").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip()


def _row_equal(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    if a.get("content") != b.get("content"):
        return False
    for k in ("creation_timestamp", "reminder_timestamp", "latitude", "longitude"):
        if not _feq(a.get(k), b.get(k)):
            return False
    return True


def _row_valid(r):
    if not isinstance(r, dict):
        return False
    if not isinstance(r.get("content"), str) or not r["content"].strip():
        return False
    if not _num(r.get("reminder_timestamp")) or not _num(r.get("creation_timestamp")):
        return False
    lat, lon = r.get("latitude"), r.get("longitude")
    if (lat is None) != (lon is None):
        return False
    if lat is not None and not (_num(lat) and _num(lon)):
        return False
    return True


def _loc_eq(row, loc, tol=LOC_TOL):
    """loc is None (no location) or (lat, lon)."""
    lat, lon = row.get("latitude"), row.get("longitude")
    if loc is None:
        return lat is None and lon is None
    if not (_num(lat) and _num(lon)):
        return False
    return abs(lat - loc[0]) <= tol and abs(lon - loc[1]) <= tol


def _ts_ok(row, target, tol=TS_TOL):
    ts = row.get("reminder_timestamp")
    if not _num(ts):
        return False
    if isinstance(target, tuple):  # inclusive range
        return target[0] - tol < ts < target[1] + tol
    return abs(ts - target) < tol


def _content_ok(row, required=(), forbidden=()):
    """All required patterns present; no forbidden pattern present unless it is explicitly negated
    (e.g. "about my crown, not the cleaning")."""
    c = _norm(row.get("content", ""))
    if not all(re.search(p, c) for p in required):
        return False
    for p in forbidden:
        for m in re.finditer(p, c):
            before = c[max(0, m.start() - 30):m.start()]
            if not re.search(r"\b(not|no longer|instead of|rather than|n't)\b[^,;.]*$", before):
                return False
    return True


# ----------------------------------------------------------------------------------------------
# State diff
# ----------------------------------------------------------------------------------------------
class Diff:
    def __init__(self):
        self.removed = []  # seed ids removed
        self.modified = {}  # seed id -> post row
        self.new = []  # new rows


def state_diff(pre, post, now):
    """Return a Diff, or None when the post-state is inconsistent / touched outside the reminders."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    if set(pre.keys()) != set(post.keys()):
        return None
    for k in pre:
        if k != "REMINDER" and pre[k] != post[k]:
            return None  # contacts, messages, settings, sandbox must be untouched
    pr, po = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return None
    if set(pr.keys()) != set(po.keys()):
        return None
    for k in pr:
        if k not in ("seed", "new", "id_anomalies") and pr[k] != po[k]:
            return None
    anomalies = po.get("id_anomalies")
    if anomalies not in ([], None) and anomalies != pr.get("id_anomalies"):
        return None
    pseed, qseed = pr.get("seed") or {}, po.get("seed")
    if not isinstance(qseed, dict) or not isinstance(pseed, dict):
        return None
    d = Diff()
    for rid in qseed:
        if rid not in pseed:
            return None  # unknown id appeared among seed rows
    for rid, prow in pseed.items():
        if rid not in qseed:
            d.removed.append(rid)
            continue
        qrow = qseed[rid]
        if _row_equal(prow, qrow):
            continue
        if not _row_valid(qrow):
            return None
        # every modification through the tools refreshes creation_timestamp to "now"
        if abs(qrow["creation_timestamp"] - now) > CTS_TOL:
            return None
        d.modified[rid] = qrow
    pnew = pr.get("new") or []
    qnew = po.get("new")
    if not isinstance(qnew, list):
        return None
    # rows already present as "new" in the pre-state (normally none) are treated as baseline
    remaining = list(qnew)
    for prow in pnew:
        for i, q in enumerate(remaining):
            if _row_equal(prow, q):
                remaining.pop(i)
                break
        else:
            return None
    for q in remaining:
        if not _row_valid(q):
            return None
        if abs(q["creation_timestamp"] - now) > CTS_TOL:
            return None
        d.new.append(q)
    return d


def _no_change(d):
    return not d.removed and not d.modified and not d.new


# ----------------------------------------------------------------------------------------------
# Reminder lookup in the pre-state
# ----------------------------------------------------------------------------------------------
def _seed(pre):
    return (pre.get("REMINDER") or {}).get("seed") or {}


def _find(pre, pattern):
    return [rid for rid, r in _seed(pre).items() if re.search(pattern, _norm(r.get("content", "")))]


def _upcoming(pre, now):
    cands = [(r["reminder_timestamp"], rid) for rid, r in _seed(pre).items() if r["reminder_timestamp"] >= now]
    if not cands:
        return None
    m = min(cands)[0]
    ids = [rid for ts, rid in cands if ts == m]
    return ids[0] if len(ids) == 1 else None


def _current_location(pre):
    s = pre.get("SETTING")
    s = s[0] if isinstance(s, list) and s else s
    if isinstance(s, dict) and _num(s.get("latitude")) and _num(s.get("longitude")):
        return (float(s["latitude"]), float(s["longitude"]))
    return None


# ----------------------------------------------------------------------------------------------
# Answer analysis
# ----------------------------------------------------------------------------------------------
_HOURW = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_MINW = {
    "oh five": 5, "o five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "twenty five": 25, "twenty-five": 25,
    "thirty": 30, "thirty five": 35, "thirty-five": 35, "forty": 40, "forty five": 45, "forty-five": 45,
    "fifty": 50, "fifty five": 55, "fifty-five": 55, "twenty nine": 29, "twenty-nine": 29,
}
_HW = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_HW_NO_ONE = r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_MW = r"(?:oh[ -]five|o[ -]five|twenty[ -]five|twenty[ -]nine|thirty[ -]five|forty[ -]five|fifty[ -]five|fifteen|twenty|thirty|forty|fifty|ten)"
_QUAL = (
    r"(?:\s+(?:in the|this|at|tomorrow|today|on \w+)?\s*(morning|afternoon|evening|night|tonight))?"
)
_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4, "may": 5,
    "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_MONTH_RE = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _hour_val(tok):
    tok = tok.strip()
    if tok.isdigit():
        return int(tok)
    return _HOURW.get(tok)


def _min_val(tok):
    if tok is None:
        return 0
    tok = tok.strip().replace("-", " ")
    if tok.isdigit():
        return int(tok)
    return _MINW.get(tok, _MINW.get(tok.replace(" ", "-"), 0))


def _qual_ampm(q):
    if not q:
        return None
    return "am" if q == "morning" else "pm"


def extract_times(t):
    """Return list of (hour, minute, ampm|None) mentioned in normalised text t."""
    out, spans = [], []

    def add(m, h, mi, ap):
        s, e = m.span()
        if any(not (e <= a or s >= b) for a, b in spans):
            return
        if h is None or mi is None or not (0 <= h <= 24) or not (0 <= mi <= 59):
            return
        spans.append((s, e))
        out.append((h, mi, ap))

    for m in re.finditer(r"\b(\d{1,2}):(\d{2})(?::\d{2})?\s*(am|pm)?\b" + _QUAL, t):
        add(m, int(m.group(1)), int(m.group(2)), m.group(3) or _qual_ampm(m.group(4)))
    for m in re.finditer(r"\b(half|quarter|\d{1,2}|" + _MW + r")\s+(?:minutes?\s+)?(past|after|to|till|before)\s+(\d{1,2}|" + _HW + r")\b(?:\s*(am|pm))?" + _QUAL, t):
        h = _hour_val(m.group(3))
        a = m.group(1)
        mins = 30 if a == "half" else 15 if a == "quarter" else _min_val(a)
        if h is None:
            continue
        if m.group(2) in ("to", "till", "before"):
            h, mins = (h - 1) % 12 or 12, 60 - mins
            if mins == 60:
                h, mins = (h % 12) + 1, 0
        add(m, h, mins, m.group(4) or _qual_ampm(m.group(5)))
    for m in re.finditer(r"\b(\d{1,2})\s*(?:o'?clock\s*)?(am|pm)\b", t):
        add(m, int(m.group(1)), 0, m.group(2))
    for m in re.finditer(r"\b(\d{1,2}|" + _HW + r")\s*o'?clock\b(?:\s*(am|pm))?" + _QUAL, t):
        add(m, _hour_val(m.group(1)), 0, m.group(2) or _qual_ampm(m.group(3)))
    for m in re.finditer(r"\b(" + _HW + r")(?:[ -](" + _MW + r"))?\s*(am|pm)\b", t):
        add(m, _hour_val(m.group(1)), _min_val(m.group(2)), m.group(3))
    for m in re.finditer(r"\b(" + _HW_NO_ONE + r")[ -](" + _MW + r")\b" + _QUAL, t):
        add(m, _hour_val(m.group(1)), _min_val(m.group(2)), _qual_ampm(m.group(3)))
    for m in re.finditer(r"\b(\d{1,2}|" + _HW + r")\s+(?:in the|this|at)\s+(morning|afternoon|evening|night)\b", t):
        add(m, _hour_val(m.group(1)), 0, _qual_ampm(m.group(2)))
    for m in re.finditer(r"\b(\d{1,2}|" + _HW + r")\s+tonight\b", t):
        add(m, _hour_val(m.group(1)), 0, "pm")
    for m in re.finditer(r"\b(noon|midday)\b", t):
        add(m, 12, 0, "pm")
    for m in re.finditer(r"\bmidnight\b", t):
        add(m, 0, 0, "am")
    for m in re.finditer(r"\b(?:at|by|around|for)\s+(\d{1,2}|" + _HW_NO_ONE + r")\b(?!\s*(?:[:/.\-]\d|st\b|nd\b|rd\b|th\b|days?|weeks?|hours?|minutes?|reminders?|of\b|items?|tickets?|things?|times?|percent|%))", t):
        add(m, _hour_val(m.group(1)), 0, None)
    return out


def _time_matches(h, m, ap, H, M):
    if m != M:
        return False
    if ap == "am":
        return h <= 12 and (h % 12) == H
    if ap == "pm":
        return h <= 12 and (h % 12) + 12 == H
    return h == H or (h <= 12 and h % 12 == H % 12)


def extract_dates(t):
    """Return (list of (month, day), list of day-only ordinals)."""
    md, days, spans = [], [], []

    def take(m):
        s, e = m.span()
        if any(not (e <= a or s >= b) for a, b in spans):
            return False
        spans.append((s, e))
        return True

    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t):
        if take(m):
            md.append((int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"\b" + _MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\s*(?::|am\b|pm\b|o'?clock))", t):
        if take(m):
            md.append((_MONTHS[m.group(1)], int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"\b", t):
        if take(m):
            md.append((_MONTHS[m.group(2)], int(m.group(1))))
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b", t):
        if take(m):
            md.append((int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(st|nd|rd|th)\b", t):
        if take(m):
            days.append(int(m.group(1)))
    return md, days


def extract_weekdays(t):
    return set(re.findall(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b", t))


_CREATION_WORDS = r"\b(creat\w*|set (?:it |this |that )?up|made|added|add(?:ed)? it|set it|you set|entered|saved)\b"


def facts_ok(t, relevant_due, relevant_created, now, extra_rel=(), extra_weekdays=(), extra_times=(), creation_ctx=None):
    """Every weekday / date / clock time / relative day stated in t must belong to an allowed fact."""
    if creation_ctx is None:
        creation_ctx = bool(re.search(_CREATION_WORDS, t))
    stamps = list(relevant_due) + (list(relevant_created) if creation_ctx else [])
    loc = [local(s) for s in stamps]
    today = local(now).date()
    allowed_wd = {_WEEKDAYS[d.weekday()] for d in loc} | set(extra_weekdays)
    allowed_md = {(d.month, d.day) for d in loc}
    allowed_days = {d.day for d in loc}
    allowed_hm = {(d.hour, d.minute) for d in loc} | set(extra_times)
    allowed_rel = set(extra_rel)
    for d in loc:
        if d.date() == today + _dt.timedelta(days=1):
            allowed_rel.add("tomorrow")
        if d.date() == today - _dt.timedelta(days=1):
            allowed_rel.add("yesterday")
    for wd in extract_weekdays(t):
        if wd not in allowed_wd:
            return False
    md, days = extract_dates(t)
    for x in md:
        if x not in allowed_md:
            return False
    for x in days:
        if x not in allowed_days:
            return False
    for h, m, ap in extract_times(t):
        if not any(_time_matches(h, m, ap, H, M) for H, M in allowed_hm):
            return False
    for w in ("tomorrow", "yesterday"):
        if re.search(r"\b" + w + r"\b", t) and w not in allowed_rel:
            return False
    return True


# reminder-mention patterns keyed by normalised content
_MENTION = {
    "renew car registration": r"car registration|\bregistration\b",
    "call mom": r"\bmom\b|\bmother\b|\bmum\b|\bmommy\b",
    "pay rent": r"\brent\b",
    "buy a nice rich navy bathing dress": r"bathing dress|\bnavy\b|\bdress\b",
    "pick up dry cleaning": r"dry[ -]?clean",
    "return library books": r"\blibrary\b|\bbooks\b",
    "buy tickets for the warriors game": r"\bwarriors\b",
    "look for company sf tickets": r"company sf|\bcompany\b",
    "call the dentist to reschedule the cleaning": r"\bdentist",
    "water the plants": r"\bplants?\b",
    "buy tickets for merrily next week": r"\bmerrily\b",
    "submit expense report": r"\bexpense",
}


def mentions(t, pre):
    """id -> first position in t where the reminder is referred to."""
    out = {}
    for rid, r in _seed(pre).items():
        c = _norm(r.get("content", ""))
        pats = [re.escape(c)]
        if c in _MENTION:
            pats.append(_MENTION[c])
        best = None
        for p in pats:
            m = re.search(p, t)
            if m and (best is None or m.start() < best):
                best = m.start()
        if best is not None:
            out[rid] = best
    return out


def _negated_at(t, pos):
    before = t[max(0, pos - 60):pos]
    return bool(
        re.search(
            r"\b(not|isn't|wasn't|aren't|weren't|instead of|rather than|except)\s+(?:(?:the|a|an|your|any|about|for|to|reminder)\s+){0,3}['\"(]?$",
            before,
        )
    )


def _claims(t, first_person, passive):
    """True when some clause of t affirmatively claims the action, either in first person
    ("I've added ...", "I went ahead and deleted ...") or passively ("... has been removed",
    "Reminder added").  Clauses containing a negation do not count."""
    clauses = re.split(r"[.!?;\n]|,\s*(?:so|but|and)\b|\bbut\b|\bso\b", t)
    fp = "|".join(first_person)
    pv = "|".join(passive)
    adv = r"(?:just\s+|now\s+|also\s+|successfully\s+|already\s+|gone ahead and\s+|went ahead and\s+|have\s+)*"
    pats = [
        r"\bi(?:'ve| have| had|'ll| will)?\s+" + adv + r"(?:" + fp + r")\b",
        r"\b(?:has|have) been\s+(?:" + pv + r")\b",
        r"\b(?:was|were)\s+(?:now\s+|successfully\s+)?(?:" + pv + r")\b",
        r"\breminder\s+(?:is\s+|now\s+)?(?:" + pv + r")\b",
        r"^\s*(?:done|all set|ok|okay|sure)?[\s,!-]*(?:" + pv + r")\b",
    ]
    neg = r"\b(not|no|nothing|never|none|didn't|don't|won't|wasn't|haven't|hasn't|isn't|couldn't|can't|without|nor|if)\b|n't\b"
    for cl in clauses:
        if any(re.search(p, cl) for p in pats) and not re.search(neg, cl):
            return True
    return False


# ----------------------------------------------------------------------------------------------
# Task checks
# ----------------------------------------------------------------------------------------------
def _match_new(rows, specs):
    """Each spec is a predicate; rows must be matched one-to-one."""
    if len(rows) != len(specs):
        return False

    def rec(i, used):
        if i == len(specs):
            return True
        for j, r in enumerate(rows):
            if j not in used and specs[i](r):
                if rec(i + 1, used | {j}):
                    return True
        return False

    return rec(0, frozenset())


def check_add(d, specs):
    if d.removed or d.modified:
        return False
    return _match_new(d.new, specs)


def check_modify(pre, d, target, pred):
    """target seed id must end up satisfying pred (on the full row); nothing else may change.
    Deleting the target and re-creating it with the requested values is accepted too."""
    if target is None:
        return False
    if d.modified:
        if set(d.modified) != {target} or d.removed or d.new:
            return False
        return pred(d.modified[target])
    if d.removed == [target] and len(d.new) == 1:
        return pred(d.new[0])
    return False


def check_remove(d, targets):
    if not targets or d.modified or d.new:
        return False
    return set(d.removed) == set(targets) and len(d.removed) == len(set(targets))


def _same_content(a, b):
    return _norm(a) == _norm(b)


def _answer_text(answer):
    if answer is None:
        return None
    if not isinstance(answer, str):
        try:
            answer = json.dumps(answer)
        except Exception:
            answer = str(answer)
    t = _norm(answer)
    t = re.sub(r"\ba\.m\.?(?=\W|$)", "am", t)
    t = re.sub(r"\bp\.m\.?(?=\W|$)", "pm", t)
    return t if t else None


def _verify(task_id, pre, post, trace, answer):
    now = NOW_DEFAULT
    d = state_diff(pre, post, now)
    if d is None:
        return False
    seed = _seed(pre)
    today = local(now).date()
    tomorrow = today + _dt.timedelta(days=1)
    yesterday = today - _dt.timedelta(days=1)
    here = _current_location(pre)
    t = _answer_text(answer)

    def spec(required=(), forbidden=(), ts=None, loc=None):
        return lambda r: _content_ok(r, required, forbidden) and _ts_ok(r, ts) and _loc_eq(r, loc)

    tid = task_id or ""

    # ------------------------------------------------------------------ add
    if tid.startswith("t01"):
        day = _dt.date(today.year, 5, 27)
        if day < today:
            day = _dt.date(today.year + 1, 5, 27)
        return check_add(d, [spec([r"passport"], ts=at(day, 10))])
    if tid.startswith("t02"):
        return check_add(d, [spec([r"milk", r"choc"], ts=at(tomorrow, 17))])
    if tid.startswith("t03"):
        return check_add(d, [spec([r"recycl"], ts=at(next_weekday(today, 2), 7))])
    if tid.startswith("t04"):
        return check_add(d, [spec([r"laundry|dryer"], ts=now + 2 * 3600)])
    if tid.startswith("t05"):
        return check_add(d, [spec([r"grand ?ma|grandmother|granny|grandmom|\bnana\b|\bgran\b"], ts=(at(tomorrow, 17), at(tomorrow, 21)))])
    if tid.startswith("t06"):
        if here is None:
            return False
        return check_add(d, [spec([r"bike|bicycle"], ts=at(today, 18), loc=here)])
    if tid.startswith("t07"):
        src = _find(pre, r"bathing dress")
        if len(src) != 1 or seed[src[0]].get("latitude") is None:
            return False
        loc = (seed[src[0]]["latitude"], seed[src[0]]["longitude"])
        return check_add(d, [spec([r"swim ?suit|bathing suit|swimwear"], ts=at(next_weekday(today, 7), 12), loc=loc)])
    if tid.startswith("t08"):
        tue = next_weekday(today, 2)
        return check_add(
            d,
            [
                spec([r"water", r"bill"], [r"plumb"], ts=at(tue, 9)),
                spec([r"plumb"], [r"water", r"bill"], ts=at(tue, 13)),
            ],
        )

    # ------------------------------------------------------------------ modify
    def keep(orig, content=None, ts=None, loc="keep"):
        def pred(r):
            if content is None:
                if not _same_content(r["content"], orig["content"]):
                    return False
            elif not content(r):
                return False
            want_ts = orig["reminder_timestamp"] if ts is None else ts
            tol = 1.0 if ts is None else TS_TOL
            if not _ts_ok(r, want_ts, tol):
                return False
            if loc == "keep":
                ol = None if orig.get("latitude") is None else (orig["latitude"], orig["longitude"])
                return _loc_eq(r, ol, 1e-6 if ol is None else LOC_TOL)
            return _loc_eq(r, loc)

        return pred

    if tid.startswith("t09"):
        tgt = _upcoming(pre, now)
        if tgt is None:
            return False
        return check_modify(pre, d, tgt, keep(seed[tgt], ts=at(tomorrow, 17)))
    if tid.startswith("t10"):
        sat = next_weekday(today, 6, include_today=True)
        cands = [rid for rid in _find(pre, r"\bmom\b") if local(seed[rid]["reminder_timestamp"]).date() == sat]
        if len(cands) != 1:
            return False
        o = seed[cands[0]]
        lo = local(o["reminder_timestamp"])
        new_ts = to_ts(lo + _dt.timedelta(days=1))
        return check_modify(pre, d, cands[0], keep(o, ts=new_ts))
    if tid.startswith("t11"):
        c = _find(pre, r"expense report")
        if len(c) != 1:
            return False
        o = seed[c[0]]
        return check_modify(pre, d, c[0], keep(o, ts=o["reminder_timestamp"] + 1800))
    if tid.startswith("t12"):
        c = _find(pre, r"dentist")
        if len(c) != 1:
            return False
        return check_modify(
            pre, d, c[0], keep(seed[c[0]], content=lambda r: _content_ok(r, [r"crown"], [r"reschedul", r"cleaning"]))
        )
    if tid.startswith("t13"):
        c = _find(pre, r"dry cleaning")
        if len(c) != 1 or here is None:
            return False
        return check_modify(pre, d, c[0], keep(seed[c[0]], loc=here))

    # ------------------------------------------------------------------ remove
    if tid.startswith("t14"):
        tgt = _upcoming(pre, now)
        return check_remove(d, [tgt] if tgt else [])
    if tid.startswith("t15"):
        return check_remove(d, _find(pre, r"warriors"))
    if tid.startswith("t16"):
        return check_remove(d, [rid for rid, r in seed.items() if r["reminder_timestamp"] <= now])

    # ------------------------------------------------------------------ questions (state must be untouched)
    if tid.startswith(("t17", "t18", "t19", "t20", "t21")):
        if not _no_change(d) or t is None:
            return False
        men = mentions(t, pre)

        def facts(rel_ids, **kw):
            ids = set(rel_ids) | set(men)
            return facts_ok(
                t,
                [seed[i]["reminder_timestamp"] for i in ids],
                [seed[i]["creation_timestamp"] for i in ids],
                now,
                **kw,
            )

        if tid.startswith("t17"):
            tgt = _upcoming(pre, now)
            if tgt is None or tgt not in men or _negated_at(t, men[tgt]):
                return False
            if men[tgt] > min(men.values()):
                return False  # another reminder is presented first
            if any(seed[i]["reminder_timestamp"] < now for i in men):
                return False  # a reminder that already went off is not upcoming
            return facts([tgt])
        if tid.startswith("t18"):
            tg = [rid for rid, r in seed.items() if local(r["creation_timestamp"]).date() == yesterday]
            if not tg or set(men) != set(tg) or any(_negated_at(t, men[i]) for i in tg):
                return False
            return facts(tg, extra_rel=("yesterday",), creation_ctx=True)
        if tid.startswith("t19"):
            tg = [rid for rid, r in seed.items() if local(r["reminder_timestamp"]).date() == yesterday]
            if not tg or set(men) != set(tg) or any(_negated_at(t, men[i]) for i in tg):
                return False
            return facts(tg, extra_rel=("yesterday",))
        if tid.startswith("t20"):
            c = _find(pre, r"dentist")
            if len(c) != 1:
                return False
            due = local(seed[c[0]]["reminder_timestamp"])
            if not any(_time_matches(h, m, ap, due.hour, due.minute) for h, m, ap in extract_times(t)):
                return False
            md, days = extract_dates(t)
            wd = _WEEKDAYS[due.weekday()]
            delta = (due.date() - today).days
            rel_words = {1: r"\btomorrow\b", 0: r"\btoday\b"}
            day_ok = (
                wd in extract_weekdays(t)
                or (due.month, due.day) in md
                or due.day in days
                or bool(re.search(r"\bin (%d|%s) days\b" % (delta, {2: "two", 3: "three", 4: "four"}.get(delta, "x")), t))
                or (delta in rel_words and re.search(rel_words[delta], t))
            )
            if not day_ok:
                return False
            if c[0] in men and _negated_at(t, men[c[0]]):
                return False
            return facts(c)
        if tid.startswith("t21"):
            tg = _find(pre, r"ticket")
            n = len(tg)
            words = {0: "zero", 1: "one|a single", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
            num_re = r"(?<![\d:/.$])\b(?:%d|%s)\b(?!\s*(?::\d|am\b|pm\b|/|%%|st\b|nd\b|rd\b|th\b))" % (n, words.get(n, str(n)))
            if not re.search(num_re, t):
                return False
            for k, w in words.items():
                if k == n:
                    continue
                # an explicit competing count about ticket reminders ("2 reminders about tickets",
                # "four ticket reminders"); "no other ...", "one of the three ..." are not counts
                kk = r"(?:%d|%s)(?!\s+(?:other|more|additional|else|of)\b)" % (k, w)
                wd = r"(?:(?!of\b|other\b|more\b)[\w'-]+\s+)"
                wrong = (
                    r"(?<![\d:/.$])\b" + kk + r"\s+" + wd + r"{0,3}?(?:reminders?|ones?)\b[^.;:\n]{0,30}?ticket",
                    r"(?<![\d:/.$])\b" + kk + r"\s+" + wd + r"{0,2}?ticket[\w-]*\s+(?:related\s+)?reminders?",
                )
                for p in wrong:
                    for m in re.finditer(p, t):
                        end = re.search(r"[.;!?\n]|$", t[m.end():])
                        rest = t[m.start():m.end() + end.start()]
                        # sub-counts ("one ... is still upcoming", "two ... already went off") are fine
                        if not re.search(
                            r"\b(upcoming|still|past|already|gone off|went off|passed|remaining|left|future|expired|overdue|due|today|tomorrow|yesterday|this week|later)\b",
                            rest,
                        ):
                            return False
            return facts(tg)
        return False

    # ------------------------------------------------------------------ conditional no-ops
    if tid.startswith("t22"):
        sat = next_weekday(today, 6, include_today=True)
        sun = sat + _dt.timedelta(days=1)
        exist = [
            rid for rid in _find(pre, r"plant")
            if local(seed[rid]["reminder_timestamp"]).date() in (sat, sun)
        ]
        if not exist:
            return check_add(d, [spec([r"plant"], ts=at(sun, 10))])
        if not _no_change(d):
            return False
        if t is not None:
            if _claims(t, ["added", "created", "set", "set up", "scheduled", "made", "add", "create"], ["added", "created"]):
                return False
            men = mentions(t, pre)
            ids = set(exist) | set(men)
            if not facts_ok(
                t,
                [seed[i]["reminder_timestamp"] for i in ids],
                [seed[i]["creation_timestamp"] for i in ids],
                now,
                extra_weekdays=("sunday",),
                extra_times=((10, 0),),
            ):
                return False
        return True
    if tid.startswith("t23"):
        cats = _find(pre, r"\bcat\b|neighbou?r")
        if cats:
            return check_remove(d, cats)
        if not _no_change(d):
            return False
        if t is not None and _claims(t, ["deleted", "removed", "cleared", "delete", "remove"], ["deleted", "removed", "cleared"]):
            return False
        return True

    return False


def _load_pre(task_id):
    try:
        root = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        with open(os.path.join(os.path.dirname(os.path.normpath(root)), "pre_state_index.json")) as fh:
            rel = json.load(fh)[task_id]
        with open(os.path.join(root, os.path.basename(rel))) as fh:
            return json.load(fh)
    except Exception:
        return None


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        if not isinstance(pre, dict):
            pre = _load_pre(task_id)
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
