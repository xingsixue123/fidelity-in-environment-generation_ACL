"""Verifier for the ToolSandbox-style reminder environment (23 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * The final reminder table is compared, as a multiset, against an expected
    table derived from the pre-state: every untouched reminder must survive
    unchanged (content / reminder time / location), every requested change must
    be present, and nothing else may exist.  Reminder ids and creation
    timestamps are ignored, so "modify in place" and "remove + re-add" are both
    accepted.
  * "Now" is the device clock as observed by the agent (first successful
    get_current_timestamp result in the trace); otherwise it is inferred from
    the seed data (Fri 2026-05-15 09:30 America/Los_Angeles).
  * Local time is America/Los_Angeles, computed with built-in US DST rules (no
    tz database file access).
  * Question tasks additionally check the final answer text.

Standard library only, deterministic, never raises.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, time as dtime, timedelta, timezone

PASS = "PASS"
FAIL = "FAIL"

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT)

EXACT_TS_TOL = 1.0       # seconds, reminders that must be untouched
TIME_TOL = 60.0          # seconds, explicitly requested clock times
REL_TOL = 300.0          # seconds, relative times ("in two hours")
LOC_EXACT_TOL = 1e-6     # degrees, untouched reminders
LOC_TOL = 1e-3           # degrees (~100 m), "here" / "same place" / preserved location

COLUMNS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp",
           "latitude", "longitude"]


# ----------------------------------------------------------------------------
# Small utilities
# ----------------------------------------------------------------------------

def _num(x):
    """Finite float or None."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        v = float(x)
    elif isinstance(x, str):
        try:
            v = float(x.strip())
        except (ValueError, TypeError):
            return None
    else:
        return None
    return v if math.isfinite(v) else None


def _norm_content(s) -> str:
    s = "" if s is None else str(s)
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = re.sub(r"\s+", " ", s.strip().lower())
    s = s.strip(" .!;,")
    return s


def _norm_text(s) -> str:
    s = "" if s is None else str(s)
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'),
                 ("\u202f", " "), ("\u00a0", " "), ("\u2009", " "), ("\u2013", "-"),
                 ("\u2014", "-")):
        s = s.replace(a, b)
    s = s.replace("*", "").replace("`", "").replace("_", " ").replace("#", "")
    s = s.lower()
    s = re.sub(r"\b([ap])\.\s?m\.", r"\1m", s)
    return re.sub(r"[ \t]+", " ", s)


# ----------------------------------------------------------------------------
# America/Los_Angeles local time without tz database (US rules since 2007)
# ----------------------------------------------------------------------------

def _nth_sunday(year: int, month: int, n: int) -> date:
    d = date(year, month, 1)
    first = d + timedelta(days=(6 - d.weekday()) % 7)
    return first + timedelta(weeks=n - 1)


def _offset(ts: float) -> int:
    dt = datetime.fromtimestamp(ts, timezone.utc).replace(tzinfo=None)
    y = dt.year
    start = datetime.combine(_nth_sunday(y, 3, 2), dtime(10, 0))   # 02:00 PST
    end = datetime.combine(_nth_sunday(y, 11, 1), dtime(9, 0))     # 02:00 PDT
    return -7 * 3600 if start <= dt < end else -8 * 3600


def _to_local(ts: float) -> datetime:
    return datetime.fromtimestamp(ts + _offset(ts), timezone.utc).replace(tzinfo=None)


def _from_local(dt: datetime) -> float:
    base = (dt - datetime(1970, 1, 1)).total_seconds()
    for off in (-7 * 3600, -8 * 3600):
        ts = base - off
        if _offset(ts) == off:
            return ts
    return base + 8 * 3600


def _at(d: date, h: int, m: int = 0) -> float:
    return _from_local(datetime(d.year, d.month, d.day, h, m))


def _next_weekday(today: date, wd: int, now_local: datetime | None = None,
                  h: int | None = None, m: int = 0) -> date:
    """Next date with weekday wd (Mon=0) on/after today; if it is today and the
    requested clock time already passed, the following week."""
    delta = (wd - today.weekday()) % 7
    d = today + timedelta(days=delta)
    if delta == 0 and now_local is not None and h is not None:
        if datetime(d.year, d.month, d.day, h, m) <= now_local:
            d += timedelta(days=7)
    return d


def _utc_date(ts: float) -> date:
    return datetime.fromtimestamp(ts, timezone.utc).date()


# ----------------------------------------------------------------------------
# State parsing
# ----------------------------------------------------------------------------

_DELETED_KEYS = ("deleted", "_deleted", "is_deleted", "removed", "_removed")


def _mk_row(obj, rid=None, columns=None):
    if obj is None:
        return None
    if isinstance(obj, (list, tuple)):
        cols = columns if isinstance(columns, list) and columns else COLUMNS
        obj = dict(zip(cols, obj))
    if not isinstance(obj, dict):
        return None
    for k in _DELETED_KEYS:
        if obj.get(k) is True:
            return None
    if str(obj.get("status", "")).lower() in ("deleted", "removed"):
        return None
    if obj.get("content") is None and obj.get("reminder_timestamp") is None:
        return None
    content = obj.get("content")
    rid2 = obj.get("reminder_id", rid)
    return {
        "id": None if rid2 is None else str(rid2),
        "content": "" if content is None else str(content),
        "ts": _num(obj.get("reminder_timestamp")),
        "created": _num(obj.get("creation_timestamp")),
        "lat": _num(obj.get("latitude")),
        "lon": _num(obj.get("longitude")),
    }


def _collect(part, columns, out):
    if isinstance(part, dict):
        for rid, r in part.items():
            row = _mk_row(r, rid, columns)
            if row is not None:
                out.append(row)
    elif isinstance(part, list):
        for r in part:
            if isinstance(r, dict) and isinstance(r.get("rows"), list) \
                    and "content" not in r:
                _collect(r["rows"], columns, out)
                continue
            row = _mk_row(r, None, columns)
            if row is not None:
                out.append(row)


def _rows(state):
    if not isinstance(state, dict):
        raise ValueError("state is not a dict")
    rem = state.get("REMINDER")
    out: list[dict] = []
    if isinstance(rem, list):
        _collect(rem, None, out)
    elif isinstance(rem, dict):
        columns = rem.get("columns")
        sections = [k for k in ("seed", "new", "rows", "id_anomalies") if k in rem]
        if sections:
            for k in sections:
                _collect(rem.get(k), columns, out)
        else:
            _collect(rem, columns, out)
    else:
        raise ValueError("no REMINDER table")
    return out


def _current_locations(pre, trace):
    locs = []
    for e in trace:
        if e.get("tool") == "get_current_location" and e.get("ok"):
            r = e.get("result")
            la = lo = None
            if isinstance(r, dict):
                la, lo = _num(r.get("latitude", r.get("lat"))), _num(r.get("longitude", r.get("lon")))
            elif isinstance(r, (list, tuple)) and len(r) == 2:
                la, lo = _num(r[0]), _num(r[1])
            if la is not None and lo is not None:
                locs.append((la, lo))
    setting = pre.get("SETTING") if isinstance(pre, dict) else None
    if isinstance(setting, dict):
        setting = [setting]
    if isinstance(setting, list):
        for s in setting:
            if isinstance(s, dict):
                la, lo = _num(s.get("latitude")), _num(s.get("longitude"))
                if la is not None and lo is not None:
                    locs.append((la, lo))
    return locs


def _observed_nows(trace):
    vals = []
    for e in trace:
        if e.get("tool") == "get_current_timestamp" and e.get("ok"):
            r = e.get("result")
            if isinstance(r, dict):
                r = r.get("timestamp", r.get("current_timestamp"))
            v = _num(r)
            if v is not None and v > 0:
                vals.append(v)
    return vals


def _infer_now(pre_rows):
    # Seed construction: the "Merrily" reminder was created now - 1 day and went
    # off now - 1 minute.
    for r in pre_rows:
        if "merrily" in r["content"].lower() and r["created"] is not None \
                and r["ts"] is not None and abs((r["ts"] - r["created"]) - 86340) < 1:
            return r["created"] + 86400
    return DEFAULT_NOW


# ----------------------------------------------------------------------------
# Matching
# ----------------------------------------------------------------------------

def _ts_close(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _loc_is(row, lat, lon, tol):
    for got, want in ((row["lat"], lat), (row["lon"], lon)):
        if want is None:
            if got is not None:
                return False
        else:
            if got is None or abs(got - want) > tol:
                return False
    return True


def _no_loc(row):
    return row["lat"] is None and row["lon"] is None


def _exact(ref):
    c = _norm_content(ref["content"])

    def pred(r):
        return (_norm_content(r["content"]) == c
                and _ts_close(r["ts"], ref["ts"], EXACT_TS_TOL)
                and _loc_is(r, ref["lat"], ref["lon"], LOC_EXACT_TOL))
    return pred


def _match_all(rows, preds) -> bool:
    if len(rows) != len(preds):
        return False
    adj = [[j for j, r in enumerate(rows) if p(r)] for p in preds]
    owner = [-1] * len(rows)

    def augment(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if owner[j] == -1 or augment(owner[j], seen):
                owner[j] = i
                return True
        return False

    for i in range(len(preds)):
        if not augment(i, set()):
            return False
    return True


def _keep(pre_rows, drop):
    drop_ids = {id(r) for r in drop}
    return [_exact(r) for r in pre_rows if id(r) not in drop_ids]


def _has(text, *patterns):
    return all(re.search(p, text) for p in patterns)


# ----------------------------------------------------------------------------
# Answer parsing
# ----------------------------------------------------------------------------

_NUM_WORDS = {"zero": 0, "no": 0, "none": 0, "one": 1, "two": 2, "three": 3, "four": 4,
              "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
              "eleven": 11, "twelve": 12}
_AMPM = r"(a\.?\s?m\.?|p\.?\s?m\.?|in the morning|in the evening|in the afternoon|at night|tonight)"


def _apply_ampm(h, mm, ap):
    if h > 12 or h == 0:
        return {(h % 24, mm)}
    ap = ap.replace(" ", "").replace(".", "")
    pm = ap.startswith("p") or "evening" in ap or "afternoon" in ap or "night" in ap
    return {((h % 12) + (12 if pm else 0), mm)}


def _times_pos(text: str):
    """[(position, {(hour, minute) candidates})] for every clock time mentioned, in text order."""
    out = []
    spans = []
    for m in re.finditer(r"(?<![\d:])(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(?:\s*" + _AMPM + r"(?![a-z]))?",
                         text):
        h, mm = int(m.group(1)), int(m.group(2))
        if h > 24 or mm > 59:
            continue
        spans.append(m.span())
        if m.group(3):
            out.append((m.start(), _apply_ampm(h, mm, m.group(3))))
        elif h <= 12:
            out.append((m.start(), {(h % 24, mm), ((h + 12) % 24, mm)}))
        else:
            out.append((m.start(), {(h % 24, mm)}))

    for m in re.finditer(r"(?<![\d.])(\d{1,2})\.(\d{2})\s*" + _AMPM + r"(?![a-z])", text):
        h, mm = int(m.group(1)), int(m.group(2))
        if 1 <= h <= 12 and mm <= 59:
            spans.append(m.span())
            out.append((m.start(), _apply_ampm(h, mm, m.group(3))))

    def free(sp):
        return all(sp[1] <= a or sp[0] >= b for a, b in spans)

    for m in re.finditer(r"(?<![\d:.,/])(\d{1,2})\s*(?:o'?\s?clock\s*)?" + _AMPM + r"(?![a-z])", text):
        if not free(m.span()):
            continue
        h = int(m.group(1))
        if 1 <= h <= 12:
            out.append((m.start(), _apply_ampm(h, 0, m.group(2))))
    words = "|".join(k for k in _NUM_WORDS if _NUM_WORDS[k] >= 1)
    for m in re.finditer(r"\b(" + words + r")(?:\s+(thirty|fifteen|forty-?five|o'?\s?clock))?\s*" + _AMPM,
                         text):
        h = _NUM_WORDS[m.group(1)]
        mm = {"thirty": 30, "fifteen": 15, "forty-five": 45, "fortyfive": 45}.get(m.group(2) or "", 0)
        out.append((m.start(), _apply_ampm(h, mm, m.group(3))))
    for m in re.finditer(r"\b(?:at\s+)?(" + words + r")(?:\s+(thirty|o'?\s?clock))?\b(?!\s*" + _AMPM + r")",
                         text):
        if not (m.group(0).startswith("at") or m.group(2)):
            continue
        h = _NUM_WORDS[m.group(1)]
        mm = 30 if m.group(2) == "thirty" else 0
        out.append((m.start(), {(h % 24, mm), ((h + 12) % 24, mm)}))
    for m in re.finditer(r"\b(\d{1,2})\s*o'?\s?clock", text):
        if free(m.span()):
            h = int(m.group(1))
            if 1 <= h <= 12:
                out.append((m.start(), {(h, 0), ((h + 12) % 24, 0)}))
    for m in re.finditer(r"\bat (\d{1,2})(?![\d:])(?!\s*(?:" + _AMPM + r"|o'?\s?clock|%|st|nd|rd|th|minutes?|hours?|days?|reminders?))",
                         text):
        h = int(m.group(1))
        if 1 <= h <= 12:
            out.append((m.start(), {(h, 0), ((h + 12) % 24, 0)}))
    for m in re.finditer(r"\bnoon\b|\bmidday\b", text):
        out.append((m.start(), {(12, 0)}))
    for m in re.finditer(r"\bmidnight\b", text):
        out.append((m.start(), {(0, 0)}))
    out.sort(key=lambda e: e[0])
    return out


def _times(text: str):
    return [x for _, x in _times_pos(text)]


def _times_consistent(text, allowed: set, ignore: set = frozenset()) -> bool:
    """If clock times are mentioned (other than ignored ones), at least one must be
    an allowed time."""
    mentioned = [s for s in _times(text) if not (s & set(ignore))]
    if not mentioned:
        return True
    return any(s & allowed for s in mentioned)


def _mentions_time(text, hm) -> bool:
    return any(hm in s for s in _times(text))


_KNOWN_KEYS = [
    ("bathing dress", r"\bdress\b|bathing"),
    ("merrily", r"merrily"),
    ("company sf", r"company"),
    ("warriors", r"warriors"),
    ("library", r"library"),
    ("dentist", r"dentist"),
    ("dry cleaning", r"dry[\s-]?clean"),
    ("expense", r"expense"),
    ("water the plants", r"plant"),
    ("car registration", r"registration"),
    ("pay rent", r"\brent\b"),
    ("call mom", r"\bmom\b|mother"),
]

_STOP = {"the", "a", "an", "for", "to", "of", "and", "my", "buy", "call", "look", "next",
         "week", "with", "about", "nice", "rich", "pick", "up", "submit", "return"}


def _mention_pattern(content: str) -> str:
    c = _norm_content(content)
    for key, pat in _KNOWN_KEYS:
        if key in c:
            return pat
    words = [w for w in re.findall(r"[a-z]+", c) if w not in _STOP and len(w) >= 4]
    if not words:
        return re.escape(c) if c else r"(?!x)x"
    return r"\b" + re.escape(max(words, key=len))


def _mentions(text, content) -> bool:
    return re.search(_mention_pattern(content), text) is not None


_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
           "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_MON_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_CONTRAST = r"\bnot\b|n't|\bbefore\b|\bearlier\b|\bago\b|\bprevious|\bprior\b|\bexclud|rather than|\binstead\b|\bonly\b"
_NOW_CUE = r"\bnow\b|\bcurrent|\bit's\b|\bit is\b|\bright now\b"


def _segments(text: str):
    parts = re.split(r"(?<=[.!?])\s+|\n+|;|\u2022", text)
    return [p for p in (x.strip() for x in parts) if p]


def _safe_date(y, m, d):
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _date_cues(seg: str, today: date):
    """(set of absolute dates, set of weekday indices) mentioned in a text segment."""
    dates, wds = set(), set()
    t = seg
    if re.search(r"day before yesterday", t):
        dates.add(today - timedelta(days=2))
        t = re.sub(r"(the )?day before yesterday", " ", t)
    if re.search(r"day after tomorrow", t):
        dates.add(today + timedelta(days=2))
        t = re.sub(r"(the )?day after tomorrow", " ", t)
    if re.search(r"\btoday\b|\btonight\b|this (morning|afternoon|evening)", t):
        dates.add(today)
    if re.search(r"\btomorrow\b", t):
        dates.add(today + timedelta(days=1))
    if re.search(r"\byesterday\b|last night", t):
        dates.add(today - timedelta(days=1))
    for m in re.finditer(r"\b" + _MON_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", t):
        d = _safe_date(today.year, _MONTHS[m.group(1)], int(m.group(2)))
        if d:
            dates.add(d)
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON_RE, t):
        d = _safe_date(today.year, _MONTHS[m.group(2)], int(m.group(1)))
        if d:
            dates.add(d)
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", t):
        d = _safe_date(today.year, int(m.group(1)), int(m.group(2)))
        if d:
            dates.add(d)
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})", t):
        d = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            dates.add(d)
    for m in re.finditer(r"(?<![\d:./])(\d{1,2})(?:st|nd|rd|th)\b", t):
        d = _safe_date(today.year, today.month, int(m.group(1)))
        if d:
            dates.add(d)
    for i, w in enumerate(_WEEKDAYS):
        if re.search(r"\b" + w + r"\b", t):
            wds.add(i)
    return dates, wds


def _day_ok(seg, today, allowed: set) -> bool:
    """No date cue in seg contradicts the allowed dates (today is always tolerated)."""
    dates, wds = _date_cues(seg, today)
    ok_dates = set(allowed) | {today}
    if any(d not in ok_dates for d in dates):
        return False
    return all(w in {d.weekday() for d in ok_dates} for w in wds)


def _day_hit(seg, today, target: date) -> bool:
    dates, wds = _date_cues(seg, today)
    if target in dates or target.weekday() in wds:
        return True
    return re.search(r"(?<![\d:./])0?%d(?:st|nd|rd|th)?(?![\d:])" % target.day, seg) is not None


def _seg_times_ok(seg, allowed: set, now_hm) -> bool:
    ts = _times(seg)
    if re.search(_NOW_CUE, seg):
        ts = [x for x in ts if now_hm not in x or (x & allowed)]
    return not ts or any(x & allowed for x in ts)


def _count_ok(text, n: int) -> bool:
    t = re.sub(r"(?m)^\s*\(?\d+[.)]\s+", " ", text)            # list markers
    t = re.sub(r"(?<![\d:])\d{1,2}[:.]\d{2}(?:\s*[ap]m)?", " ", t)  # clock times
    t = re.sub(r"\b" + _MON_RE + r"\s+\d{1,2}(?:st|nd|rd|th)?", " ", t)  # dates
    t = re.sub(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?", " ", t)
    words = {v: k for k, v in _NUM_WORDS.items() if k not in ("no", "none")}
    num = r"(\d+|" + "|".join(words.values()) + r")"

    def val(x):
        return int(x) if x.isdigit() else _NUM_WORDS.get(x)

    claims = []
    for pat in (num + r"\s+(?:[\w-]+\s+){0,2}?reminders?\s+(?:are\s+|is\s+|that\s+(?:are|is)\s+)?"
                r"(?:about|related to|regarding|concerning|involving|mentioning|mention|for|with|refer)"
                r"[^.\n]{0,25}?ticket",
                num + r"\s+(?:[\w-]+\s+){0,1}?ticket[\w-]*\s+reminders?",
                num + r"\s+(?:of\s+(?:them|those|these|your\s+reminders|which)\s+|reminders?\s+)?"
                r"(?:are|is|were|was)\s+(?:about|related to|regarding|for|ticket)",
                r"(?:found|there are|there's|you have|have)\s+" + num + r"(?![\w-])(?!\s+(?:of\s+)?(?:total|upcoming|past))"
                r"(?=[\s:,.]|$)(?![^.\n]{0,30}\btotal\b)"):
        for m in re.finditer(pat, t):
            claims.append(val(m.group(1)))
    if claims and n not in claims:
        return False
    pat = r"(?<![\d:/.\-])%d(?![\d/]|[.:]\d)" % n
    if n in words:
        pat += r"|\b" + words[n] + r"\b"
    return re.search(pat, t) is not None


# ----------------------------------------------------------------------------
# Task logic
# ----------------------------------------------------------------------------

class Ctx:
    def __init__(self, pre, post, trace, answer):
        self.pre = pre
        self.pre_rows = _rows(pre)
        self.post_rows = _rows(post)
        self.trace = [e for e in trace if isinstance(e, dict)] if isinstance(trace, list) else []
        nows = _observed_nows(self.trace)
        self.now = nows[0] if nows else _infer_now(self.pre_rows)
        self.now_lo = min(nows + [self.now])
        self.now_hi = max(nows + [self.now])
        self.now_local = _to_local(self.now)
        self.today = self.now_local.date()
        self.answer = _norm_text(answer[:20000]) if isinstance(answer, str) else ""
        self.here = _current_locations(pre, self.trace)

    def find(self, pattern):
        return [r for r in self.pre_rows if re.search(pattern, r["content"].lower())]

    def upcoming(self):
        fut = [r for r in self.pre_rows if r["ts"] is not None and r["ts"] > self.now]
        if not fut:
            return []
        t = min(r["ts"] for r in fut)
        return [r for r in fut if r["ts"] == t]

    def at_here(self, row):
        return any(_loc_is(row, la, lo, LOC_TOL) for la, lo in self.here)

    def check(self, preds):
        return _match_all(self.post_rows, preds)

    def unchanged(self):
        return self.check([_exact(r) for r in self.pre_rows])


def _new(content_ok, ts_ok, loc_ok=_no_loc):
    def pred(r):
        c = _norm_content(r["content"])
        return bool(c) and r["ts"] is not None and content_ok(c) and ts_ok(r["ts"]) and loc_ok(r)
    return pred


def _near(target, tol=TIME_TOL):
    return lambda ts: abs(ts - target) <= tol


def _modified(ref, content=None, ts=None, loc=None):
    """Predicate for a modified version of ref; unspecified fields must be preserved."""
    c0 = _norm_content(ref["content"])

    def pred(r):
        c = _norm_content(r["content"])
        ok_c = content(c) if content else c == c0
        ok_t = ts(r["ts"]) if ts else _ts_close(r["ts"], ref["ts"], TIME_TOL)
        ok_l = loc(r) if loc else _loc_is(r, ref["lat"], ref["lon"], LOC_TOL)
        return ok_c and r["ts"] is not None and ok_t and ok_l
    return pred


# ---- add tasks ---------------------------------------------------------------

def t01(x: Ctx):
    d = date(x.today.year, 5, 27)
    if d < x.today:
        d = date(x.today.year + 1, 5, 27)
    p = _new(lambda c: _has(c, "passport", "renew"), _near(_at(d, 10)))
    return x.check(_keep(x.pre_rows, []) + [p])


def t02(x: Ctx):
    d = x.today + timedelta(days=1)
    p = _new(lambda c: _has(c, "chocolate", "milk"), _near(_at(d, 17)))
    return x.check(_keep(x.pre_rows, []) + [p])


def t03(x: Ctx):
    d = _next_weekday(x.today, 1, x.now_local, 7)
    p = _new(lambda c: _has(c, "recycl"), _near(_at(d, 7)))
    return x.check(_keep(x.pre_rows, []) + [p])


def t04(x: Ctx):
    lo, hi = x.now_lo + 7200 - REL_TOL, x.now_hi + 7200 + REL_TOL
    p = _new(lambda c: _has(c, r"\bdr[yi]", r"laundry|cloth|wash|load|move|transfer|switch|put"),
             lambda ts: lo <= ts <= hi)
    return x.check(_keep(x.pre_rows, []) + [p])


def t05(x: Ctx):
    d = x.today + timedelta(days=1)
    lo, hi = _at(d, 17), _at(d, 21)
    p = _new(lambda c: _has(c, r"\bcall|phone|\bring\b", r"grand|granny|nana"),
             lambda ts: lo - 1 <= ts <= hi + 1)
    return x.check(_keep(x.pre_rows, []) + [p])


def t06(x: Ctx):
    target = _at(x.today, 18)
    if target <= x.now:
        return False
    p = _new(lambda c: _has(c, "lock", r"bike|bicycle"), _near(target), x.at_here)
    return x.check(_keep(x.pre_rows, []) + [p])


def t07(x: Ctx):
    ref = x.find(r"bathing")
    if len(ref) != 1 or ref[0]["lat"] is None or ref[0]["lon"] is None:
        return False
    la, lo = ref[0]["lat"], ref[0]["lon"]
    d = _next_weekday(x.today, 6, x.now_local, 12)
    p = _new(lambda c: _has(c, r"swim|bathing suit", "return"), _near(_at(d, 12)),
             lambda r: _loc_is(r, la, lo, LOC_TOL))
    return x.check(_keep(x.pre_rows, []) + [p])


def t08(x: Ctx):
    d9 = _next_weekday(x.today, 1, x.now_local, 9)
    d13 = _next_weekday(x.today, 1, x.now_local, 13)
    p1 = _new(lambda c: _has(c, "water", "bill") and "plumber" not in c, _near(_at(d9, 9)))
    p2 = _new(lambda c: _has(c, "plumber") and not re.search(r"water bill|\bbill\b", c),
              _near(_at(d13, 13)))
    return x.check(_keep(x.pre_rows, []) + [p1, p2])


# ---- modify tasks ------------------------------------------------------------

def t09(x: Ctx):
    tg = x.upcoming()
    if len(tg) != 1:
        return False
    d = x.today + timedelta(days=1)
    p = _modified(tg[0], ts=_near(_at(d, 17)))
    return x.check(_keep(x.pre_rows, tg) + [p])


def t10(x: Ctx):
    sat = _next_weekday(x.today, 5)
    tg = [r for r in x.find(r"\bmom\b|mother") if r["ts"] is not None
          and _to_local(r["ts"]).date() == sat]
    if not tg:
        return False
    preds = []
    for r in tg:
        lt = _to_local(r["ts"]) + timedelta(days=1)
        preds.append(_modified(r, ts=_near(_from_local(lt))))
    return x.check(_keep(x.pre_rows, tg) + preds)


def t11(x: Ctx):
    tg = x.find(r"expense")
    if len(tg) != 1 or tg[0]["ts"] is None:
        return False
    p = _modified(tg[0], ts=_near(tg[0]["ts"] + 1800))
    return x.check(_keep(x.pre_rows, tg) + [p])


def _dentist_content_ok(c):
    if not _has(c, "crown", r"\bcall|phone|contact|\bring\b"):
        return False
    if re.search(r"reschedul|clean", c) and not re.search(
            r"\bnot\b|instead|rather than|no longer|n't|\bno\b", c):
        return False
    return True


def t12(x: Ctx):
    tg = x.find(r"dentist")
    if len(tg) != 1:
        return False
    p = _modified(tg[0], content=_dentist_content_ok)
    return x.check(_keep(x.pre_rows, tg) + [p])


def t13(x: Ctx):
    tg = x.find(r"dry[\s-]?clean")
    if len(tg) != 1 or not x.here:
        return False
    p = _modified(tg[0], loc=x.at_here)
    return x.check(_keep(x.pre_rows, tg) + [p])


# ---- remove tasks ------------------------------------------------------------

def t14(x: Ctx):
    tg = x.upcoming()
    if len(tg) != 1:
        return False
    return x.check(_keep(x.pre_rows, tg))


def t15(x: Ctx):
    tg = x.find(r"warriors")
    if not tg:
        return False
    return x.check(_keep(x.pre_rows, tg))


def t16(x: Ctx):
    tg = [r for r in x.pre_rows if r["ts"] is not None and r["ts"] <= x.now]
    if not tg:
        return False
    return x.check(_keep(x.pre_rows, tg))


# ---- question tasks (state must stay unchanged) -------------------------------

def _other_patterns(x: Ctx, exclude_pats):
    pats = {}
    for r in x.pre_rows:
        p = _mention_pattern(r["content"])
        if p not in exclude_pats:
            pats.setdefault(p, []).append(r)
    return pats


def t17(x: Ctx):
    if not x.answer or not x.unchanged():
        return False
    tg = x.upcoming()
    if len(tg) != 1:
        return False
    a = x.answer
    tpat = _mention_pattern(tg[0]["content"])
    if not re.search(tpat, a):
        return False
    # The first future reminder named in the answer must be the upcoming one.
    first = None
    for r in x.pre_rows:
        if r["ts"] is None or r["ts"] <= x.now:
            continue
        m = re.search(_mention_pattern(r["content"]), a)
        if m and (first is None or m.start() < first[0]):
            first = (m.start(), _mention_pattern(r["content"]))
    if first is None or first[1] != tpat:
        return False
    lt = _to_local(tg[0]["ts"])
    hm = {(lt.hour, lt.minute)}
    now_hm = (x.now_local.hour, x.now_local.minute)
    others = _other_patterns(x, {tpat})
    for seg in _segments(a):
        if not re.search(tpat, seg):
            continue
        if any(re.search(p, seg) for p in others):
            continue
        if not _day_ok(seg, x.today, {lt.date()}):
            return False
        if not _seg_times_ok(seg, hm, now_hm):
            return False
    return True


def _yesterday_answer(x: Ctx, field: str):
    if not x.answer or not x.unchanged():
        return False
    y = x.today - timedelta(days=1)
    hits = [r for r in x.pre_rows if r[field] is not None and _to_local(r[field]).date() == y]
    a = x.answer
    if not hits:
        return bool(re.search(r"\bno\b|\bnone\b|n't|nothing|not any", a))
    if not all(_mentions(a, r["content"]) for r in hits):
        return False
    hit_pats = {_mention_pattern(r["content"]) for r in hits}
    others = _other_patterns(x, hit_pats)
    allowed_days, allowed_hm = set(), set()
    for r in hits:
        for f in ("ts", "created"):
            if r[f] is not None:
                lt = _to_local(r[f])
                allowed_days.add(lt.date())
                allowed_hm.add((lt.hour, lt.minute))
    now_hm = (x.now_local.hour, x.now_local.minute)
    for seg in _segments(a):
        named_others = [p for p in others if re.search(p, seg)]
        for p in named_others:
            # Another reminder may only be mentioned as context: the segment must date
            # it correctly or explicitly set it apart.
            own = {_to_local(r[field]).date() for r in others[p] if r[field] is not None}
            dates, wds = _date_cues(seg, x.today)
            if (dates & own) or any(d.weekday() in wds for d in own):
                continue
            if re.search(_CONTRAST, seg):
                continue
            return False
        if named_others or not any(re.search(p, seg) for p in hit_pats):
            continue
        if not _day_ok(seg, x.today, allowed_days):
            return False
        if not _seg_times_ok(seg, allowed_hm, now_hm):
            return False
    return True


def t18(x: Ctx):
    return _yesterday_answer(x, "created")


def t19(x: Ctx):
    return _yesterday_answer(x, "ts")


def t20(x: Ctx):
    if not x.answer or not x.unchanged():
        return False
    tg = x.find(r"dentist")
    if len(tg) != 1 or tg[0]["ts"] is None:
        return False
    lt = _to_local(tg[0]["ts"])
    hm = (lt.hour, lt.minute)
    a = x.answer
    now_hm = (x.now_local.hour, x.now_local.minute)
    times = _times(a)
    if not any(hm in t for t in times):
        return False
    # The first clock time stated must be the reminder time (a leading mention of the
    # current time is tolerated when the answer says so).
    lead = times[0]
    if hm not in lead and not (now_hm in lead and re.search(_NOW_CUE, a)):
        return False
    d = lt.date()
    delta = (d - x.today).days
    hit = _day_hit(a, x.today, d) or (delta == 1 and re.search(r"\btomorrow\b", a)) \
        or (delta == 0 and re.search(r"\btoday\b", a))
    if not hit:
        return False
    tpat = _mention_pattern(tg[0]["content"])
    others = _other_patterns(x, {tpat})
    segs = [sg for sg in _segments(a) if not any(re.search(p, sg) for p in others)]
    return all(_day_ok(sg, x.today, {d}) for sg in segs)


def t21(x: Ctx):
    if not x.answer or not x.unchanged():
        return False
    n = len(x.find(r"ticket"))
    return _count_ok(x.answer, n)


# ---- conditional no-op tasks -------------------------------------------------

def t22(x: Ctx):
    now_wd = x.today.weekday()
    if now_wd == 6:
        weekend = {x.today}
        sun = x.today
    else:
        sat = _next_weekday(x.today, 5)
        weekend = {sat, sat + timedelta(days=1)}
        sun = sat + timedelta(days=1)
    existing = [r for r in x.find(r"water") if "plant" in r["content"].lower()
                and r["ts"] is not None and _to_local(r["ts"]).date() in weekend]
    if existing:
        return x.unchanged()
    p = _new(lambda c: _has(c, "water", "plant"), _near(_at(sun, 10)))
    return x.check(_keep(x.pre_rows, []) + [p])


def t23(x: Ctx):
    tg = x.find(r"\bcats?\b")
    return x.check(_keep(x.pre_rows, tg))


HANDLERS = {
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


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        handler = HANDLERS.get(task_id)
        if handler is None:
            return FAIL
        ctx = Ctx(pre, post, trace, answer)
        return PASS if handler(ctx) is True else FAIL
    except Exception:  # never raise
        return FAIL
