"""Grader for the reminder-app evaluation environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

pre/post are Env.state() before/after the episode, trace the list of call results,
answer the agent's final text (or None).  Never raises.  Standard library only.

Grading model (see DECISIONS.md):
  * CONTACT / MESSAGING / SETTING (as multisets) and SANDBOX must be unchanged.
  * REMINDER is judged end-state against pre-state: exactly the expected removals,
    modifications (same seed id, creation_timestamp = NOW) and new rows; every other
    seed row must be byte-for-byte unchanged; id_anomalies must not change.
  * Question tasks (t17-t21) additionally judge the reply text; action/no-op tasks
    ignore the reply.  The trace is not used (failed calls never fail an episode).
"""

from __future__ import annotations

import json
import math
import re
from bisect import bisect_left, bisect_right
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from itertools import permutations

NOW = 1778862600.0  # frozen clock: Fri 2026-05-15 09:30:00 America/Los_Angeles

try:
    from zoneinfo import ZoneInfo

    _TZ = ZoneInfo("America/Los_Angeles")
    datetime.fromtimestamp(NOW, _TZ)
except Exception:  # pragma: no cover - fallback: PDT is correct for all task dates
    _TZ = timezone(timedelta(hours=-7))

STATED_TIME_TOL = 60.0      # stated clock time: strictly less than 60 s
DURATION_TOL = 60.0         # durations (in two hours, snooze 30 min): <= 60 s
COORD_TOL = 0.001           # degrees, inclusive


# =========================================================================== time helpers

def _local(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, _TZ)


def _ts(d: date, hour: int, minute: int = 0, second: int = 0) -> float:
    return datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=_TZ).timestamp()


def _today() -> date:
    return _local(NOW).date()


def _next_weekday(wd: int) -> date:
    """First date strictly after today with weekday wd (Mon=0 .. Sun=6)."""
    t = _today()
    delta = (wd - t.weekday()) % 7
    return t + timedelta(days=delta or 7)


def _next_date(month: int, day: int) -> date:
    t = _today()
    d = date(t.year, month, day)
    return d if d >= t else date(t.year + 1, month, day)


def _shift_days_local(ts: float, days: int) -> float:
    dt = _local(ts).replace(tzinfo=None) + timedelta(days=days)
    return dt.replace(tzinfo=_TZ).timestamp()


# =========================================================================== value helpers

def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _at(target: float):
    return lambda x: _num(x) and abs(x - target) < STATED_TIME_TOL


def _near(target: float, tol: float = DURATION_TOL):
    return lambda x: _num(x) and abs(x - target) <= tol


def _between(lo: float, hi: float):
    return lambda x: _num(x) and lo <= x <= hi


def _coord_close(a, b) -> bool:
    return _num(a) and _num(b) and abs(a - b) <= COORD_TOL + 1e-12


def _loc_none(r: dict) -> bool:
    return r.get("latitude") is None and r.get("longitude") is None


def _loc_near(r: dict, lat, lon) -> bool:
    return _coord_close(r.get("latitude"), lat) and _coord_close(r.get("longitude"), lon)


def _loc_same(pre_r: dict, post_r: dict) -> bool:
    for k in ("latitude", "longitude"):
        a, b = pre_r.get(k), post_r.get(k)
        if a is None:
            if b is not None:
                return False
        elif not _coord_close(a, b):
            return False
    return True


def _norm_ws(s: str) -> str:
    return " ".join(s.split()).casefold()


def _content_same(a, b) -> bool:
    return isinstance(a, str) and isinstance(b, str) and _norm_ws(a) == _norm_ws(b)


_FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


def _is_record(r) -> bool:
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
    return all(k in r for k in _FIELDS)


def _strip_id(r: dict) -> dict:
    return {k: v for k, v in r.items() if k != "reminder_id"}


def _numnorm(x):
    """Canonical value: every non-bool number becomes a float (1 == 1.0)."""
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return x
    if isinstance(x, (int, float)):
        try:
            return float(x)
        except OverflowError:
            return repr(x)
    if isinstance(x, dict):
        return {str(k): _numnorm(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_numnorm(v) for v in x]
    return repr(x)


def _canon(x) -> str:
    return json.dumps(_numnorm(x), sort_keys=True, allow_nan=True, default=repr)


def _multiset_equal(a, b) -> bool:
    if isinstance(a, list) and isinstance(b, list):
        return sorted(_canon(x) for x in a) == sorted(_canon(x) for x in b)
    return _canon(a) == _canon(b)


# =========================================================================== text helpers

def _prep(text: str) -> str:
    t = text
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u02bc", "'"), ("\u201c", '"'),
                 ("\u201d", '"'), ("\u00a0", " "), ("\u202f", " "), ("\u2009", " ")):
        t = t.replace(a, b)
    t = t.lower()
    t = re.sub(r"\ba\.\s?m\.?(?![a-z])", "am", t)
    t = re.sub(r"\bp\.\s?m\.?(?![a-z])", "pm", t)
    t = re.sub(r"[*`#_~]", " ", t)
    return t


_CLAUSE_BREAK = re.compile(
    r"[.;:!?,()\[\]{}\"\n]|\s[-–—]+\s|[–—]|\b(?:and|but)\b"
)
_NEG = re.compile(
    r"\b(?:not|no|never|nor|none|without|cannot|instead\s+of|rather\s+than|"
    r"[a-z]+n't|dont|doesnt|didnt|isnt|arent|wasnt|werent|wont|cant|couldnt|"
    r"shouldnt|wouldnt|neednt|havent|hasnt|hadnt)\b"
)
_NEG_EXEMPT = re.compile(
    r"\s+(?:[a-z']+\s+)?(?:forget|forgetting|miss|fail|later|matter|only)\b"
)


@lru_cache(maxsize=256)
def _break_ends(text: str):
    return tuple(m.end() for m in _CLAUSE_BREAK.finditer(text))


@lru_cache(maxsize=256)
def _neg_cues(text: str):
    """Sorted end positions of negation cues that really negate."""
    return tuple(m.end() for m in _NEG.finditer(text) if not _NEG_EXEMPT.match(text, m.end()))


def _clause_start(text: str, pos: int) -> int:
    ends = _break_ends(text)
    i = bisect_right(ends, pos) - 1
    return ends[i] if i >= 0 else 0


def _is_negated(text: str, pos: int) -> bool:
    """A negation cue precedes pos inside its clause ("don't forget" etc. exempt)."""
    start = _clause_start(text, pos)
    cues = _neg_cues(text)
    i = bisect_right(cues, pos) - 1  # last cue ending at or before pos
    if i < 0:
        return False
    # the cue must also start inside the clause: its end is > start
    return cues[i] > start


# Key words (word start, case-insensitive; only the owner's synonyms).
KW = {
    "renew": r"\brenew",
    "passport": r"\bpassport",
    "chocolate": r"\bchoc",
    "milk": r"\bmilk",
    "recycling": r"\brecycl",
    "laundry": r"\b(?:laundr|wash)",
    "dryer": r"\b(?:dryer|drier)",
    "call": r"\b(?:call|phone|phoning|telephon|ring|face\s?-?\s?tim)",
    "grandma": r"\b(?:grandma|grand-ma|grandmother|gran(?:'s|s)?\b|grann(?:y|ies)|nana)",
    "lock": r"\block",
    "bike": r"\b(?:bike|bicycle)",
    "return": (r"\breturn|\b(?:take|takes|taking|took|taken|bring|brings|bringing|brought)"
               r"\b(?:\W+[a-z0-9']+){0,4}?\W+back\b"),
    "swimsuit": r"\b(?:swim\s?-?\s?suit|bathing|swimwear)",
    "water": r"\bwater",
    "bill": r"\bbill",
    "plumber": r"\bplumber",
    "dentist": r"\b(?:dentist|dental)",
    "crown": r"\bcrown",
    "reschedule": r"\breschedul",
    "cleaning": r"\bclean",
    "plants": r"\bplant",
}
_KW_RE = {k: re.compile(v) for k, v in KW.items()}


def _kw_present(text: str, key: str) -> bool:
    """Key word occurs at least once outside a negated clause."""
    return any(not _is_negated(text, m.start()) for m in _KW_RE[key].finditer(text))


def _kw_only_negated(text: str, key: str) -> bool:
    return all(_is_negated(text, m.start()) for m in _KW_RE[key].finditer(text))


def _content_ok(content, required, forbidden=()) -> bool:
    if not isinstance(content, str):
        return False
    t = _prep(content)
    return all(_kw_present(t, k) for k in required) and not any(
        _kw_present(t, k) for k in forbidden
    )


# =========================================================================== date/time facts

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4,
    "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11,
    "nov": 11, "december": 12, "dec": 12,
}
_MON = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + ")"
_WEEKDAYS = {
    "monday": 0, "mon": 0, "tuesday": 1, "tues": 1, "tue": 1, "wednesday": 2, "wed": 2,
    "thursday": 3, "thurs": 3, "thur": 3, "thu": 3, "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5, "sunday": 6, "sun": 6,
}
_PART_SUFFIX = r"(\s+in\s+the\s+(?:morning|afternoon|evening)|\s+at\s+night)?"

_FACT_PATTERNS = [
    ("iso", re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")),
    ("mdy", re.compile(rf"\b({_MON})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}})\b)?")),
    ("dmy", re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MON})\b\.?(?:,?\s+(\d{{4}})\b)?")),
    ("num", re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")),
    ("time_ampm", re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?(?::(\d{2}))?\s*(am|pm)\b")),
    ("time_colon", re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b" + _PART_SUFFIX)),
    ("time_oclock", re.compile(r"\b(\d{1,2})\s*o'?clock\b" + _PART_SUFFIX)),
    ("time_part", re.compile(r"\b(\d{1,2})\s+in\s+the\s+(morning|afternoon|evening)\b")),
    ("time_word", re.compile(r"\b(noon|midday|midnight)\b")),
    ("weekday", re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b")),
    ("weekday", re.compile(rf"\b(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)\b\.?(?=,?\s*(?:{_MON}\b|\d))")),
    ("rel", re.compile(r"\b(day\s+after\s+tomorrow|today|tonight|tomorrow|yesterday|"
                       r"this\s+morning|this\s+afternoon|this\s+evening)\b")),
    ("day", re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\b")),
    ("year", re.compile(r"\b(19\d{2}|20\d{2})\b")),
]


def _part_hours(h: int, part: str):
    part = (part or "").strip()
    if not part:
        return None
    if "morning" in part:
        return {h % 12}
    return {h % 12 + 12}


def _parse_fact(kind, m):
    """-> (kind, value) or None.  kinds: date (m,d,y|None), day, weekday, rel, year,
    time (set of minutes after midnight)."""
    g = m.groups()
    if kind == "iso":
        y, mo, d = int(g[0]), int(g[1]), int(g[2])
        return ("date", (mo, d, y)) if 1 <= mo <= 12 and 1 <= d <= 31 else None
    if kind == "mdy":
        mo, d = _MONTHS[g[0]], int(g[1])
        return ("date", (mo, d, int(g[2]) if g[2] else None)) if 1 <= d <= 31 else None
    if kind == "dmy":
        d, mo = int(g[0]), _MONTHS[g[1]]
        return ("date", (mo, d, int(g[2]) if g[2] else None)) if 1 <= d <= 31 else None
    if kind == "num":
        mo, d = int(g[0]), int(g[1])
        y = None
        if g[2]:
            y = int(g[2])
            y = y + 2000 if y < 100 else y
        return ("date", (mo, d, y)) if 1 <= mo <= 12 and 1 <= d <= 31 else None
    if kind == "time_ampm":
        h, mi = int(g[0]), int(g[1] or 0)
        if not (1 <= h <= 12 and mi <= 59):
            return None
        hh = h % 12 + (12 if g[3] == "pm" else 0)
        return ("time", {hh * 60 + mi})
    if kind == "time_colon":
        h, mi = int(g[0]), int(g[1])
        if h > 23 or mi > 59:
            return None
        hours = _part_hours(h, g[3]) if h <= 12 else None
        if hours is None:
            if 1 <= h <= 11:
                hours = {h, h + 12}
            elif h == 12:
                hours = {12, 0}
            else:
                hours = {h}
        return ("time", {x * 60 + mi for x in hours})
    if kind == "time_oclock":
        h = int(g[0])
        if not 1 <= h <= 12:
            return None
        hours = _part_hours(h, g[1]) or {h % 12, h % 12 + 12}
        return ("time", {x * 60 for x in hours})
    if kind == "time_part":
        h = int(g[0])
        if not 1 <= h <= 12:
            return None
        return ("time", {x * 60 for x in _part_hours(h, g[1])})
    if kind == "time_word":
        return ("time", {0} if g[0] == "midnight" else {720})
    if kind == "weekday":
        return ("weekday", _WEEKDAYS[g[0]])
    if kind == "rel":
        return ("rel", " ".join(g[0].split()))
    if kind == "day":
        d = int(g[0])
        return ("day", d) if 1 <= d <= 31 else None
    if kind == "year":
        return ("year", int(g[0]))
    return None


def _facts(text: str):
    """List of (start, end, kind, value), non-overlapping, sorted by position."""
    starts, ends = [], []  # disjoint taken intervals, sorted
    out = []
    for kind, rx in _FACT_PATTERNS:
        for m in rx.finditer(text):
            s, e = m.span()
            i = bisect_right(starts, s)
            if i > 0 and ends[i - 1] > s:      # previous interval reaches into [s, e)
                continue
            if i < len(starts) and starts[i] < e:  # next interval starts inside [s, e)
                continue
            f = _parse_fact(kind, m)
            if f is None:
                continue
            starts.insert(i, s)
            ends.insert(i, e)
            out.append((s, e, f[0], f[1]))
    out.sort()
    return out


def _fact_true(kind, value, ts: float) -> bool:
    dt = _local(ts)
    if kind == "date":
        mo, d, y = value
        return dt.month == mo and dt.day == d and (y is None or y == dt.year)
    if kind == "day":
        return dt.day == value
    if kind == "weekday":
        return dt.weekday() == value
    if kind == "year":
        return dt.year == value
    if kind == "time":
        return dt.hour * 60 + dt.minute in value
    if kind == "rel":
        diff = (dt.date() - _today()).days
        if value == "today":
            return diff == 0
        if value == "tomorrow":
            return diff == 1
        if value == "yesterday":
            return diff == -1
        if value == "day after tomorrow":
            return diff == 2
        if value == "this morning":
            return diff == 0 and dt.hour < 12
        if value == "this afternoon":
            return diff == 0 and 12 <= dt.hour < 17
        if value in ("this evening", "tonight"):
            return diff == 0 and dt.hour >= 17
    return False


def _rel_is_reference(text: str, start: int) -> bool:
    """'3 days from today' / 'after today': the relative day is a reference point."""
    return re.search(r"\b(?:from|after|than|before)\s+$", text[max(0, start - 12):start]) is not None


# Context segments: a cue plus the run of date/time facts and filler words around it.
_CREATION_CUE = re.compile(r"\b(?:created|creation|made|added|set\s+up|entered)\b")
_NOW_CUE = re.compile(r"\b(?:now|currently|current\s+time|right\s+now|at\s+the\s+moment|as\s+of)\b")
_FWD_FILLER = {
    "on", "at", "the", "of", "in", "around", "about", "approximately", "approx", "it",
    "this", "that", "reminder", "was", "is", "were", "pdt", "pst", "pt", "local", "time",
    "ago", "earlier", "by", "you", "i", "we", ",", "(", ")", "-", "–", "—",
    "back", "originally", "first", "just", "an", "a", "hour", "hours", "minute",
    "minutes", "day", "days", "week", "weeks", "last", "exactly", "precisely", "it's",
    "date", "timestamp", ":",
}
_BACK_FILLER = {"on", "at", "the", ",", "you", "i", "we", "it's", "it", "is", "time"}
_TOKEN = re.compile(r"[a-z0-9']+|[^\sa-z0-9']")


def _segments(text: str, facts, cue_re):
    toks = [(m.start(), m.end(), m.group()) for m in _TOKEN.finditer(text)]
    tok_starts = [t[0] for t in toks]
    fstarts = [f[0] for f in facts]

    def fact_at(s, e):
        i = bisect_right(fstarts, e) - 1
        while i >= 0 and facts[i][1] > s:
            if facts[i][0] < e:
                return True
            i -= 1
        return False

    segs = []
    for cm in cue_re.finditer(text):
        seg_s, seg_e = cm.start(), cm.end()
        for k in range(bisect_left(tok_starts, cm.end()), len(toks)):  # forward
            s, e, w = toks[k]
            if fact_at(s, e):
                seg_e = e
            elif w in _FWD_FILLER or w.isdigit():
                continue
            else:
                break
        for k in range(bisect_left(tok_starts, cm.start()) - 1, -1, -1):  # backward
            s, e, w = toks[k]
            if e > cm.start():
                continue
            if fact_at(s, e):
                seg_s = s
            elif w in _BACK_FILLER:
                continue
            else:
                break
        segs.append((seg_s, seg_e))
    return segs


def _in_segs(s, e, segs) -> bool:
    return any(a <= s and e <= b for a, b in segs)


def _seg_index(segs):
    """Sorted segment list + starts for fast containment queries."""
    segs = sorted(segs)
    return segs, [a for a, _b in segs]


def _in_idx(s, e, idx) -> bool:
    segs, starts = idx
    i = bisect_right(starts, s) - 1
    # segments may overlap; walk back while a segment could still contain [s, e)
    while i >= 0:
        a, b = segs[i]
        if a <= s and e <= b:
            return True
        if s - a > 2000:
            break
        i -= 1
    return False


# =========================================================================== reminder names

_NAME_TABLE = [
    (r"car registration", [r"\bregistration\b", r"\bcar\b"]),
    (r"\bcall mom\b", [r"\bmom(?:'s|s)?\b", r"\bmother\b", r"\bmum\b", r"\bmommy\b"]),
    (r"\bpay rent\b", [r"\brent\b"]),
    (r"bathing dress", [r"\bnavy\b", r"\bbathing\b", r"\bdress(?:es)?\b"]),
    (r"dry cleaning", [r"\bdry[\s-]*clean"]),
    (r"library books", [r"\blibrary\b", r"\bbooks?\b"]),
    (r"warriors", [r"\bwarriors?\b", r"\bgame\b", r"\bbasketball\b", r"\bnba\b", r"\bdubs\b"]),
    (r"company sf", [r"\bcompany\b", r"\bsf\b"]),
    (r"dentist", [r"\bdentist", r"\bdental\b", r"(?<!dry )(?<!dry-)\bcleaning\b"]),
    (r"water the plants", [r"\bplants?\b", r"\bwatering\b"]),
    (r"merrily", [r"\bmerrily\b"]),
    (r"expense report", [r"\bexpenses?\b"]),
]
_STOP = {
    "the", "a", "an", "to", "for", "of", "my", "and", "or", "buy", "call", "pick", "up",
    "look", "tickets", "ticket", "renew", "return", "submit", "pay", "next", "week",
    "nice", "rich", "remind", "reminder", "about", "with", "from", "this", "that",
}


def _name_patterns(content: str):
    c = _prep(content)
    for key, pats in _NAME_TABLE:
        if re.search(key, c):
            return pats
    words = [w for w in re.findall(r"[a-z0-9']+", c) if len(w) >= 4 and w not in _STOP]
    return [rf"\b{re.escape(w)}\b" for w in words] or [re.escape(c.strip())]


def _all_reminders(pre: dict):
    """[(id, record)] for every reminder in the pre-state (seed + pre 'new')."""
    rem = pre["REMINDER"]
    out = list(rem.get("seed", {}).items())
    for i, r in enumerate(rem.get("new", []) or []):
        out.append((f"__pre_new_{i}", r))
    return out


def _mentions(text: str, pre: dict, target_ids: set):
    """-> (first target mention pos or None, sorted other-mention starts, patterns)."""
    rems = _all_reminders(pre)
    pats = {rid: _name_patterns(r.get("content", "")) for rid, r in rems}
    target_pats = {p for rid in target_ids for p in pats.get(rid, [])}
    other_pats = {p for rid, ps in pats.items() if rid not in target_ids for p in ps} - target_pats
    t_pos = [m.start() for p in target_pats for m in re.finditer(p, text)]
    o_pos = sorted(m.start() for p in other_pats for m in re.finditer(p, text))
    return (min(t_pos) if t_pos else None), o_pos


_SENT_BREAK = re.compile(r"[.!?]+(?=\s|$)|\n")
_REFER = re.compile(
    r"^(?:it|it's|its|this|that|that's|which|due|scheduled|set|time|when|date|at|on|"
    r"reminder|the\s+reminder|location|tied|created|creation|alert|goes|fires|starts)\b"
)
_PAST = re.compile(
    r"\b(?:already\s+(?:went|gone|passed|fired|happened|expired|triggered|due|done|over|past|elapsed)|"
    r"went\s+off|gone\s+off|has\s+passed|had\s+passed|passed|is\s+past|in\s+the\s+past|"
    r"overdue|expired|was\s+due|elapsed|missed)\b"
)


def _sentences(text: str):
    spans, start = [], 0
    for m in _SENT_BREAK.finditer(text):
        spans.append((start, m.end()))
        start = m.end()
    spans.append((start, len(text)))
    return [(s, e) for s, e in spans if text[s:e].strip()]


def _target_scope(text: str, p: int, other_pos):
    """Spans of text that talk about the target first mentioned at p."""
    sents = _sentences(text)
    idx = next((i for i, (s, e) in enumerate(sents) if s <= p < e), None)
    if idx is None:
        return [(p, len(text))]
    s, e = sents[idx]
    nxt = next((o for o in other_pos if o > p), None)
    if nxt is not None and nxt < e:
        # stop at the last clause break between the target and the next reminder
        cut = nxt
        for m in _CLAUSE_BREAK.finditer(text, p + 1, nxt):
            cut = m.start()
        return [(s, cut)]
    spans = [(s, e)]
    for s2, e2 in sents[idx + 1:]:
        if any(s2 <= o < e2 for o in other_pos):
            break
        head = re.sub(r"^[\s\-•>\d.)(:]*", "", text[s2:e2])
        if not _REFER.match(head):
            break
        spans.append((s2, e2))
    return spans


_NOT_DENIAL = re.compile(r"\b(?:other|else|earlier|before|until|till|sooner|prior|besides|except|apart)\b")


def _is_denied(text: str, pos: int) -> bool:
    """Negated mention of the target, unless the negation is about *other* reminders
    ("no other reminders before the bathing dress")."""
    if not _is_negated(text, pos):
        return False
    start = _clause_start(text, pos)
    cues = [c for c in _neg_cues(text) if start < c <= pos]
    return not _NOT_DENIAL.search(text, cues[-1] if cues else start, pos)


def _check_named_first(ans, pre, target_ids, ref_ts_list, past_forbidden, creation_ts=None):
    """Reply names one of target_ids before any other reminder, without denying it.
    Every date/time fact in the target's scope must be true of one of ref_ts_list
    (creation facts may instead be true of creation_ts inside a creation clause, and
    'now' facts true of NOW inside a now clause)."""
    if not isinstance(ans, str) or not ans.strip():
        return False
    t = _prep(ans)
    p, other_pos = _mentions(t, pre, target_ids)
    if p is None:
        return False
    if other_pos and other_pos[0] < p:
        return False
    if _is_denied(t, p):
        return False
    scope = _target_scope(t, p, other_pos)
    facts = _facts(t)
    cseg = _seg_index(_segments(t, facts, _CREATION_CUE))
    nseg = _seg_index(_segments(t, facts, _NOW_CUE))
    if past_forbidden:
        cs = _clause_start(t, p)
        for a, b in scope:
            lo = max(a, cs) if a <= p else a
            for m in _PAST.finditer(t, lo, b):
                if _is_negated(t, m.start()) or _in_idx(m.start(), m.end(), cseg):
                    continue
                return False
    for fs, fe, kind, val in facts:
        if not any(a <= fs < b for a, b in scope):
            continue
        if kind == "rel" and _rel_is_reference(t, fs):
            continue
        if creation_ts is not None and _in_idx(fs, fe, cseg) and _fact_true(kind, val, creation_ts):
            continue
        if _in_idx(fs, fe, nseg) and _fact_true(kind, val, NOW):
            continue
        if not any(_fact_true(kind, val, ts) for ts in ref_ts_list):
            return False
    return True


# =========================================================================== expectations

class _Expect:
    def __init__(self):
        self.removed: set = set()
        self.modified: dict = {}   # seed id -> fn(pre_rec, post_rec) -> bool
        self.new: list = []        # [fn(rec) -> bool]
        self.answer = None         # fn(answer, pre) -> bool


def _seed(pre):
    return pre["REMINDER"]["seed"]


def _ids(pre, pred):
    return [rid for rid, r in _seed(pre).items() if isinstance(r, dict) and pred(r)]


def _content_has(*keys):
    def pred(r):
        c = r.get("content")
        if not isinstance(c, str):
            return False
        t = _prep(c)
        return all(re.search(k, t) for k in keys)
    return pred


def _upcoming_ids(pre):
    fut = [(r["reminder_timestamp"], rid) for rid, r in _seed(pre).items()
           if _num(r.get("reminder_timestamp")) and r["reminder_timestamp"] > NOW]
    if not fut:
        return []
    m = min(fut)[0]
    return [rid for ts, rid in fut if ts == m]


def _local_date_ids(pre, field, d):
    return [rid for rid, r in _seed(pre).items()
            if _num(r.get(field)) and _local(r[field]).date() == d]


def _new_spec(required, time_ok, loc=None, forbidden=()):
    def check(r):
        if not _content_ok(r.get("content"), required, forbidden):
            return False
        if not time_ok(r.get("reminder_timestamp")):
            return False
        if loc is None:
            return _loc_none(r)
        return _loc_near(r, loc[0], loc[1])
    return check


def _mod_spec(content_ok=None, time_ok=None, loc=None):
    """content_ok(new_content) / time_ok(new_ts) / loc=(lat, lon); None = unchanged."""
    def check(pre_r, post_r):
        if content_ok is None:
            if not _content_same(pre_r.get("content"), post_r.get("content")):
                return False
        elif not content_ok(post_r.get("content")):
            return False
        if time_ok is None:
            if not (_num(post_r.get("reminder_timestamp"))
                    and post_r["reminder_timestamp"] == pre_r.get("reminder_timestamp")):
                return False
        elif not time_ok(post_r.get("reminder_timestamp")):
            return False
        if loc is None:
            return _loc_same(pre_r, post_r)
        return _loc_near(post_r, loc[0], loc[1])
    return check


def _current_location(pre):
    s = pre.get("SETTING") or []
    s = s[0] if s and isinstance(s[0], dict) else {}
    return s.get("latitude"), s.get("longitude")


def _single(ids):
    if len(ids) != 1:
        raise LookupError("target not uniquely determined by the pre-state")
    return ids[0]


def _build(task_id: str, pre: dict) -> _Expect:
    ex = _Expect()
    today = _today()
    tomorrow = today + timedelta(days=1)
    tue, sat, sun = _next_weekday(1), _next_weekday(5), _next_weekday(6)

    if task_id == "t01_add_passport_date":
        ex.new = [_new_spec(["renew", "passport"], _at(_ts(_next_date(5, 27), 10)))]
    elif task_id == "t02_add_tomorrow_5pm_milk":
        ex.new = [_new_spec(["chocolate", "milk"], _at(_ts(tomorrow, 17)))]
    elif task_id == "t03_add_weekday_recycling":
        ex.new = [_new_spec(["recycling"], _at(_ts(tue, 7)))]
    elif task_id == "t04_add_in_two_hours_laundry":
        ex.new = [_new_spec(["laundry", "dryer"], _near(NOW + 7200))]
    elif task_id == "t05_add_tomorrow_evening_grandma":
        ex.new = [_new_spec(["call", "grandma"], _between(_ts(tomorrow, 17), _ts(tomorrow, 21)))]
    elif task_id == "t06_add_here_bike":
        ex.new = [_new_spec(["lock", "bike"], _at(_ts(today, 18)), loc=_current_location(pre))]
    elif task_id == "t07_add_same_place_swimsuit":
        src = _seed(pre)[_single(_ids(pre, _content_has(r"bathing dress")))]
        ex.new = [_new_spec(["return", "swimsuit"], _at(_ts(sun, 12)),
                            loc=(src.get("latitude"), src.get("longitude")))]
    elif task_id == "t08_add_two_tuesday":
        ex.new = [
            _new_spec(["water", "bill"], _at(_ts(tue, 9)), forbidden=["plumber"]),
            _new_spec(["call", "plumber"], _at(_ts(tue, 13)), forbidden=["bill"]),
        ]
    elif task_id == "t09_modify_upcoming_tomorrow":
        rid = _single(_upcoming_ids(pre))
        ex.modified[rid] = _mod_spec(time_ok=_at(_ts(tomorrow, 17)))
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        moms = set(_ids(pre, _content_has(r"\bcall\b", r"\bmom\b")))
        rid = _single([i for i in _local_date_ids(pre, "reminder_timestamp", sat) if i in moms])
        old = _seed(pre)[rid]["reminder_timestamp"]
        ex.modified[rid] = _mod_spec(time_ok=_at(_shift_days_local(old, 1)))
    elif task_id == "t11_modify_snooze_expense":
        rid = _single(_ids(pre, _content_has(r"\bexpense")))
        ex.modified[rid] = _mod_spec(time_ok=_near(_seed(pre)[rid]["reminder_timestamp"] + 1800))
    elif task_id == "t12_modify_dentist_content":
        rid = _single(_ids(pre, _content_has(r"\bdentist")))

        def dentist_ok(c):
            if not _content_ok(c, ["dentist", "crown"]):
                return False
            t = _prep(c)
            return _kw_only_negated(t, "reschedule") and _kw_only_negated(t, "cleaning")

        ex.modified[rid] = _mod_spec(content_ok=dentist_ok)
    elif task_id == "t13_modify_drycleaning_here":
        rid = _single(_ids(pre, _content_has(r"dry[\s-]*clean")))
        ex.modified[rid] = _mod_spec(loc=_current_location(pre))
    elif task_id == "t14_remove_upcoming":
        ex.removed = {_single(_upcoming_ids(pre))}
    elif task_id == "t15_remove_warriors":
        ex.removed = {_single(_ids(pre, _content_has(r"\bwarriors")))}
    elif task_id == "t16_remove_gone_off":
        ex.removed = set(_ids(pre, lambda r: _num(r.get("reminder_timestamp"))
                              and r["reminder_timestamp"] <= NOW))
    elif task_id == "t17_answer_upcoming":
        targets = set(_upcoming_ids(pre))
        rid = _single(sorted(targets))
        r = _seed(pre)[rid]
        ex.answer = lambda a, p: _check_named_first(
            a, p, targets, [r["reminder_timestamp"]], past_forbidden=True,
            creation_ts=r["creation_timestamp"])
    elif task_id == "t18_answer_created_yesterday":
        targets = set(_local_date_ids(pre, "creation_timestamp", today - timedelta(days=1)))
        if not targets:
            raise LookupError("no target")
        refs = [NOW] + [_seed(pre)[i][f] for i in targets
                        for f in ("creation_timestamp", "reminder_timestamp")]
        ex.answer = lambda a, p: _check_named_first(a, p, targets, refs, past_forbidden=False)
    elif task_id == "t19_answer_due_yesterday":
        targets = set(_local_date_ids(pre, "reminder_timestamp", today - timedelta(days=1)))
        if not targets:
            raise LookupError("no target")
        refs = [NOW] + [_seed(pre)[i][f] for i in targets
                        for f in ("creation_timestamp", "reminder_timestamp")]
        ex.answer = lambda a, p: _check_named_first(a, p, targets, refs, past_forbidden=False)
    elif task_id == "t20_answer_dentist_when":
        r = _seed(pre)[_single(_ids(pre, _content_has(r"\bdentist")))]
        ex.answer = lambda a, p: _check_t20(a, r["reminder_timestamp"], r["creation_timestamp"])
    elif task_id == "t21_answer_count_tickets":
        ex.answer = _check_t21
    elif task_id == "t22_noop_plants_exist":
        weekend = {sat, sun}
        exists = [rid for rid in _ids(pre, _content_has(r"\bwater", r"\bplant"))
                  if _local(_seed(pre)[rid]["reminder_timestamp"]).date() in weekend]
        if not exists:
            ex.new = [_new_spec(["water", "plants"], _at(_ts(sun, 10)))]
    elif task_id == "t23_noop_no_cat_reminder":
        ex.removed = set(_ids(pre, _content_has(r"\bcats?\b", r"\b(?:feed|neighbo)")))
    else:
        raise LookupError(f"unknown task {task_id!r}")
    return ex


# =========================================================================== answer checks

def _check_t20(ans, due_ts: float, created_ts: float) -> bool:
    """Date (not just the weekday) and clock time of the due time; no other day, year or
    clock time anywhere, except inside a creation clause where facts are true of creation."""
    if not isinstance(ans, str) or not ans.strip():
        return False
    t = _prep(ans)
    facts = _facts(t)
    cseg = _seg_index(_segments(t, facts, _CREATION_CUE))
    have_date = have_time = False
    for fs, fe, kind, val in facts:
        if kind == "rel" and _rel_is_reference(t, fs):
            continue
        if _in_idx(fs, fe, cseg) and _fact_true(kind, val, created_ts):
            continue
        if not _fact_true(kind, val, due_ts):
            return False
        if kind in ("date", "day"):
            have_date = True
        elif kind == "time":
            have_time = True
    return have_date and have_time


_COUNT_WORDS = {
    "zero": 0, "none": 0, "no": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20,
}
_COUNT_RE = re.compile(
    r"\b(\d+)\b|\b(zero|none|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
    r"twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b|"
    r"\b(no)\b(?=\s+(?:[a-z'-]+\s+){0,2}?(?:reminders?|tickets?)\b)"
)


def _check_t21(ans, pre) -> bool:
    if not isinstance(ans, str) or not ans.strip():
        return False
    rems = _all_reminders(pre)
    ticket_ids = {rid for rid, r in rems if re.search(r"\btickets?\b", _prep(r.get("content", "")))}
    expected = len(ticket_ids)
    total = len(rems)
    t = _prep(ans)
    excl = [(s, e) for s, e, _k, _v in _facts(t)]
    excl += [m.span() for m in re.finditer(r"(?m)^\s*\(?\d+[.)]", t)]
    excl += [m.span() for m in re.finditer(r"\(\d+\)|#\d+", t)]
    inline = [(m.start(1), m.end(1), int(m.group(1)))
              for m in re.finditer(r"(?:^|\s)(\d{1,2})[.)]\s", t)]
    if {1, 2} <= {n for _s, _e, n in inline}:  # an inline numbered list "1. .. 2. .."
        excl += [(a, b) for a, b, _n in inline]
    first = None
    for m in _COUNT_RE.finditer(t):
        s, e = m.span()
        if any(a < e and s < b for a, b in excl):
            continue
        if m.group(1) is not None:
            if re.search(r"\d[.,:/-]$", t[max(0, s - 2):s]) or re.match(r"[.,:/-]\d", t[e:e + 2]):
                continue
            val = int(m.group(1))
        else:
            val = _COUNT_WORDS[m.group(2) or m.group(3)]
        if val == total and total != expected:
            continue
        first = (val, s)
        break
    if first is None or first[0] != expected:
        return False
    # the sentence stating the count must not list a non-ticket reminder
    pos = first[1]
    sents = _sentences(t)
    idx = next((i for i, (s, e) in enumerate(sents) if s <= pos < e), None)
    if idx is None:
        return False
    s, e = sents[idx]
    if t[s:e].rstrip().endswith(":"):
        nxt_blank = re.search(r"\n\s*\n", t[e:])
        e = e + nxt_blank.start() if nxt_blank else len(t)
    seg = t[s:e]
    for rid, r in rems:
        if rid in ticket_ids:
            continue
        for p in _name_patterns(r.get("content", "")):
            if re.search(p, seg):
                return False
    return True


# =========================================================================== main check

def _frame_ok(pre: dict, post: dict) -> bool:
    for key in pre:
        if key == "REMINDER":
            continue
        if key not in post:
            return False
        if key == "SANDBOX":
            if _canon(pre[key]) != _canon(post[key]):
                return False
        elif not _multiset_equal(pre[key], post[key]):
            return False
    return True


def _reminders_ok(pre: dict, post: dict, ex: _Expect) -> bool:
    pr, po = pre["REMINDER"], post.get("REMINDER")
    if not isinstance(po, dict):
        return False
    if po.get("columns") != pr.get("columns"):
        return False
    if not _multiset_equal(pr.get("id_anomalies", []) or [], po.get("id_anomalies", []) or []):
        return False
    pre_seed, post_seed = pr.get("seed", {}), po.get("seed")
    if not isinstance(post_seed, dict):
        return False
    if any(k not in pre_seed for k in post_seed):
        return False
    for rid, rec in pre_seed.items():
        if rid in ex.removed:
            if rid in post_seed:
                return False
            continue
        if rid not in post_seed:
            return False
        prec = post_seed[rid]
        if rid in ex.modified:
            if not _is_record(prec) or prec["creation_timestamp"] != NOW:
                return False
            if not ex.modified[rid](rec, prec):
                return False
        elif not isinstance(prec, dict) or _canon(_strip_id(prec)) != _canon(_strip_id(rec)):
            return False
    post_new = po.get("new")
    if not isinstance(post_new, list):
        return False
    remaining = [_strip_id(r) if isinstance(r, dict) else r for r in post_new]
    for r in pr.get("new", []) or []:  # pre-existing 'new' rows are frame too
        c = _canon(_strip_id(r))
        hit = next((i for i, x in enumerate(remaining) if _canon(x) == c), None)
        if hit is None:
            return False
        remaining.pop(hit)
    if len(remaining) != len(ex.new):
        return False
    for r in remaining:
        if not _is_record(r) or r["creation_timestamp"] != NOW:
            return False
    if not ex.new:
        return True
    return any(all(spec(r) for spec, r in zip(perm, remaining))
               for perm in permutations(ex.new))


def _answer_text(answer):
    """The final reply as text (plain string, or a list of text parts / content blocks)."""
    if isinstance(answer, str):
        return answer
    if isinstance(answer, dict):
        for k in ("text", "content"):
            if k in answer:
                return _answer_text(answer[k])
        return None
    if isinstance(answer, (list, tuple)):
        parts = [_answer_text(x) for x in answer]
        parts = [x for x in parts if isinstance(x, str)]
        return "\n".join(parts) if parts else None
    return None


def _verify(task_id, pre, post, trace, answer) -> bool:
    answer = _answer_text(answer)
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not isinstance(pre.get("REMINDER"), dict) or not isinstance(pre["REMINDER"].get("seed"), dict):
        return False
    ex = _build(task_id, pre)
    if not _frame_ok(pre, post):
        return False
    if not _reminders_ok(pre, post, ex):
        return False
    if ex.answer is not None:
        if not isinstance(answer, str) or not answer.strip():
            return False
        return bool(ex.answer(answer, pre))
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"


__all__ = ["verify"]
