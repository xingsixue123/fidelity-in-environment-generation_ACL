"""Grader for the reminder-app tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Outcome based: expectations are derived from the *pre* state (device clock,
reminders, current location) and compared with the *post* state; the final
answer text is checked only for tasks where the user asked a question (plus a
"no false claim" check on the two conditional no-op tasks). The trace is not
required (any sequence of calls that produces the right outcome passes).
Never raises; standard library only.
"""

from __future__ import annotations

import datetime as _dt
import math
import re

# --------------------------------------------------------------------------
# Time zone: America/Los_Angeles (same implementation as env.py)
# --------------------------------------------------------------------------

_EPOCH = _dt.datetime(1970, 1, 1)
_PST = _dt.timedelta(hours=-8)
_PDT = _dt.timedelta(hours=-7)


def _nth_weekday(year, month, weekday, n):
    if n > 0:
        first = _dt.date(year, month, 1)
        return first + _dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    nxt = _dt.date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - _dt.timedelta(days=1)
    return last - _dt.timedelta(days=(last.weekday() - weekday) % 7)


def _dst_window_utc(year):
    if year >= 2007:
        start, end = _nth_weekday(year, 3, 6, 2), _nth_weekday(year, 11, 6, 1)
    elif year >= 1987:
        start, end = _nth_weekday(year, 4, 6, 1), _nth_weekday(year, 10, 6, -1)
    elif year == 1974:
        start, end = _dt.date(1974, 1, 6), _dt.date(1974, 10, 27)
    elif year == 1975:
        start, end = _dt.date(1975, 2, 23), _dt.date(1975, 10, 26)
    elif year >= 1967:
        start, end = _nth_weekday(year, 4, 6, -1), _nth_weekday(year, 10, 6, -1)
    else:
        return None
    return (
        _dt.datetime(start.year, start.month, start.day, 10),
        _dt.datetime(end.year, end.month, end.day, 9),
    )


def _offset_at_utc(u):
    w = _dst_window_utc(u.year)
    return _PDT if (w and w[0] <= u < w[1]) else _PST


def _to_local(ts):
    u = _EPOCH + _dt.timedelta(seconds=ts)
    return u + _offset_at_utc(u)


def _to_utc_naive(ts):
    return _EPOCH + _dt.timedelta(seconds=ts)


def _from_local(local):
    u_std, u_dst = local - _PST, local - _PDT
    if _offset_at_utc(u_dst) == _PDT:
        u = u_dst
    else:
        u = u_std
    return (u - _EPOCH).total_seconds()


def _at(date, h, m=0, s=0):
    return _from_local(_dt.datetime(date.year, date.month, date.day, h, m, s))


# --------------------------------------------------------------------------
# State access
# --------------------------------------------------------------------------


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _rows(state):
    if not isinstance(state, dict):
        return None
    rem = state.get("REMINDER")
    out = []

    def add(c, tag=None):
        if isinstance(c, dict):
            for rid, row in c.items():
                if isinstance(row, dict):
                    r = dict(row)
                    r.setdefault("reminder_id", rid)
                    out.append(r)
        elif isinstance(c, list):
            for i, row in enumerate(c):
                if isinstance(row, dict) and "reminder_id" in row:
                    out.append(dict(row))
                elif tag and isinstance(row, dict) and "content" in row:
                    out.append(dict(row, reminder_id=f"{tag}#{i}"))

    if isinstance(rem, dict):
        add(rem.get("seed"))
        add(rem.get("new"), tag="new")
        add(rem.get("id_anomalies"))
    elif isinstance(rem, list):
        add(rem)
    else:
        return None
    for r in out:
        r["reminder_id"] = str(r.get("reminder_id"))
    return out


def _resolve_now(state):
    for holder in (state, state.get("SANDBOX")):
        if isinstance(holder, dict):
            for key in ("now", "current_timestamp", "NOW", "current_time"):
                if _num(holder.get(key)):
                    return float(holder[key])
    latest = None
    for r in _rows(state) or []:
        if _num(r.get("creation_timestamp")):
            latest = r["creation_timestamp"] if latest is None else max(latest, r["creation_timestamp"])
    msgs = state.get("MESSAGING")
    if isinstance(msgs, list):
        for m in msgs:
            if isinstance(m, dict) and _num(m.get("creation_timestamp")):
                ct = m["creation_timestamp"]
                latest = ct if latest is None else max(latest, ct)
    if latest is None:
        return 1778862600.0
    return float((math.floor(latest / 1800.0) + 1) * 1800)


def _current_location(state):
    s = state.get("SETTING")
    if isinstance(s, list) and s and isinstance(s[0], dict):
        s = s[0]
    if isinstance(s, dict) and _num(s.get("latitude")) and _num(s.get("longitude")):
        return float(s["latitude"]), float(s["longitude"])
    return None


# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------


def _norm(s):
    """Content normalisation: lowercase, apostrophes dropped, non-alnum -> space."""
    s = str(s or "").lower().replace("’", "'").replace("‘", "'")
    s = s.replace("'", "")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def _norm_answer(a):
    if not isinstance(a, str):
        return ""
    s = a.lower()
    for x, y in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("\u00a0", " "), ("\u202f", " ")):
        s = s.replace(x, y)
    s = re.sub(r"[*_`#>|]", " ", s)
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def _sentences(text):
    return [p for p in re.split(r"(?<=[.!?])\s+(?=[^0-9])|\n+", text) if p.strip()]


# Distinctive phrases used to recognise that an answer talks about a reminder.
_KNOWN_ALIASES = {
    "buy a nice rich navy bathing dress": [r"bathing dress", r"\bnavy\b"],
    "look for company sf tickets": [r"\bcompany\s*s\.?\s*f\b", r"\bcompany\b"],
    "buy tickets for merrily next week": [r"\bmerrily\b"],
    "return library books": [r"\blibrary\b"],
    "buy tickets for the warriors game": [r"\bwarriors\b"],
    "call the dentist to reschedule the cleaning": [r"\bdentist"],
    "water the plants": [r"\bplants?\b"],
    "submit expense report": [r"\bexpense"],
    "pick up dry cleaning": [r"\bdry[\s-]?cleaning\b"],
    "call mom": [r"\bmom\b", r"\bmother\b"],
    "renew car registration": [r"\bregistration\b", r"\bcar reg"],
    "pay rent": [r"\brent\b"],
}

_GENERIC = {
    "a", "an", "the", "to", "for", "of", "my", "me", "on", "at", "in", "and", "or", "about",
    "with", "buy", "call", "look", "pick", "up", "get", "pay", "next", "week", "return",
    "submit", "renew", "this", "that", "your", "tickets", "ticket", "remind", "reminder",
}


def _aliases(content, all_contents):
    key = _norm(content)
    if key in _KNOWN_ALIASES:
        return _KNOWN_ALIASES[key]
    toks = [t for t in key.split() if len(t) >= 3 and t not in _GENERIC]
    others = set()
    for c in all_contents:
        if _norm(c) != key:
            others.update(_norm(c).split())
    distinct = [t for t in toks if t not in others] or toks
    pats = [re.escape(key)] if key else []
    pats += [r"\b" + re.escape(t) + r"\b" for t in distinct]
    return pats


def _mention_positions(text, content, all_contents):
    pos = []
    for p in _aliases(content, all_contents):
        for m in re.finditer(p, text):
            pos.append(m.start())
    return pos


_AMPM = r"(a\.?\s?m\b\.?|p\.?\s?m\b\.?)"


def _hm_candidates(h, m, ampm):
    if m > 59:
        return set()
    if ampm:
        if not 1 <= h <= 12:
            return set()
        h = h % 12 + (12 if ampm.startswith("p") else 0)
        return {(h, m)}
    if h >= 24:
        return set()
    if h >= 13 or h == 0:
        return {(h, m)}
    return {(h % 12, m), (h % 12 + 12, m)}


def _times(text):
    out = set()
    for mt in re.finditer(r"(?<![\d/])(\d{1,2}):([0-5]\d)(?::[0-5]\d)?(?:\s*" + _AMPM + r")?", text):
        out |= _hm_candidates(int(mt.group(1)), int(mt.group(2)), mt.group(3))
    for mt in re.finditer(r"(?<![\d:/.,])(\d{1,2})\s*" + _AMPM, text):
        out |= _hm_candidates(int(mt.group(1)), 0, mt.group(2))
    for mt in re.finditer(r"(?<![\d:])(\d{1,2})\s*o'?\s?clock", text):
        out |= _hm_candidates(int(mt.group(1)), 0, None)
    if re.search(r"\bnoon\b", text):
        out.add((12, 0))
    if re.search(r"\bmidnight\b", text):
        out.add((0, 0))
    return out


_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4,
    "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11,
    "nov": 11, "december": 12, "dec": 12,
}
_MONTH_RE = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _dates(text):
    """Set of (month, day) mentioned; month None for a bare ordinal like '18th'."""
    out = set()
    for mt in re.finditer(r"\b(" + _MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)", text):
        out.add((_MONTHS[mt.group(1)], int(mt.group(2))))
    for mt in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_RE + r")\b", text):
        out.add((_MONTHS[mt.group(2)], int(mt.group(1))))
    for mt in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])", text):
        mo, d = int(mt.group(1)), int(mt.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            out.add((mo, d))
    for mt in re.finditer(r"\b\d{4}-(\d{2})-(\d{2})\b", text):
        out.add((int(mt.group(1)), int(mt.group(2))))
    for mt in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)\b", text):
        out.add((None, int(mt.group(1))))
    return {(m, d) for (m, d) in out if 1 <= d <= 31}


def _date_listed(dates, date):
    return (date.month, date.day) in dates or (None, date.day) in dates


def _weekdays(text):
    return {w for w in _WEEKDAYS if re.search(r"\b" + w + r"s?\b", text)}


_NUMWORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15,
}
_NUM_RE = r"(\d+|" + "|".join(sorted(_NUMWORDS, key=len, reverse=True)) + r")"


def _to_int(tok):
    return int(tok) if tok.isdigit() else _NUMWORDS.get(tok)


_COUNT_SKIP_WORDS = {
    "is", "are", "was", "were", "for", "to", "the", "a", "an", "of", "and", "or", "in", "on",
    "at", "about", "with", "has", "have", "had", "be",
}


_COUNT_SKIP_QUALIFIERS = {
    "reminder", "reminders", "other", "remaining", "non-ticket", "unrelated", "total", "more", "additional",
}


def _count_claims(text):
    """Numbers used as a count of reminders/tickets ('3 reminders', 'two ticket reminders')."""
    out = []
    pat = (
        r"(?<![\w.:/$-])" + _NUM_RE + r"\s+(?:of\s+(?:your|my|the|these|those)\s+)?"
        r"(?:([a-z][a-z-]*)\s+)?(reminders?|tickets?)\b"
    )
    for mt in re.finditer(pat, text):
        word = mt.group(2)
        if word and (word in _COUNT_SKIP_WORDS or word in _COUNT_SKIP_QUALIFIERS):
            continue
        prefix = text[max(0, mt.start() - 30): mt.start()]
        if re.search(r"(?:out of|\bof|among|from|across|\btotal)\s+(?:(?:your|the|my|all|total)\s+){0,2}$", prefix):
            continue
        if re.search(r"\b(?:other|remaining|rest of the|non-ticket|unrelated)\s+$", prefix):
            continue
        suffix = text[mt.end(): mt.end() + 20]
        if re.match(r"\s*(?:in total|total|overall|altogether|in all)\b", suffix):
            continue
        n = _to_int(mt.group(1))
        if n is not None:
            out.append(n)
    return out


# --------------------------------------------------------------------------
# Specs for reminders that must exist after the episode
# --------------------------------------------------------------------------

LOC_TOL = 5e-4  # degrees (~50 m)
TS_TOL = 1.0  # seconds


class Spec:
    def __init__(self, content, ts, loc):
        self.content, self.ts, self.loc = content, ts, loc

    def ok(self, row):
        try:
            ts = row.get("reminder_timestamp")
            return (
                isinstance(row.get("content"), str)
                and bool(self.content(row["content"]))
                and _num(ts)
                and bool(self.ts(ts))
                and bool(self.loc(row.get("latitude"), row.get("longitude")))
            )
        except Exception:
            return False


def c_all(*patterns):
    return lambda c: all(re.search(p, _norm(c)) for p in patterns)


def c_same_as(content, all_contents):
    key = _norm(content)
    pats = _aliases(content, all_contents)
    return lambda c: _norm(c) == key or any(re.search(p, _norm(c)) for p in pats)


def t_near(t, tol=TS_TOL):
    return lambda x: abs(x - t) <= tol


def t_range(lo, hi):
    return lambda x: lo - TS_TOL <= x <= hi + TS_TOL


def l_none():
    return lambda lat, lon: lat is None and lon is None


def l_near(lat0, lon0, tol=LOC_TOL):
    return lambda lat, lon: _num(lat) and _num(lon) and abs(lat - lat0) <= tol and abs(lon - lon0) <= tol


def l_same(row):
    lat, lon = row.get("latitude"), row.get("longitude")
    if _num(lat) and _num(lon):
        return l_near(lat, lon)
    return l_none()


class Expect:
    def __init__(self):
        self.removed = set()
        self.modified = {}  # pre id -> Spec (in-place edit or remove + re-add)
        self.new = []  # Specs for added reminders
        self.answer = None  # callable(text) -> bool, or None


# --------------------------------------------------------------------------
# Context derived from the pre-state
# --------------------------------------------------------------------------


class Ctx:
    def __init__(self, pre):
        self.pre = pre
        self.rows = _rows(pre) or []
        self.contents = [r.get("content") for r in self.rows]
        self.now = _resolve_now(pre)
        self.now_local = _to_local(self.now)
        self.today = self.now_local.date()
        self.loc = _current_location(pre)

    def day(self, offset):
        return self.today + _dt.timedelta(days=offset)

    def next_weekday(self, wd, h, m=0):
        """First date >= today with weekday wd (Mon=0) whose h:m is still ahead."""
        for i in range(0, 8):
            d = self.day(i)
            if d.weekday() == wd and _at(d, h, m) > self.now:
                return d
        return self.day(7)

    def find(self, pattern):
        return [r for r in self.rows if re.search(pattern, _norm(r.get("content")))]

    def upcoming(self):
        fut = [r for r in self.rows if _num(r.get("reminder_timestamp")) and r["reminder_timestamp"] > self.now]
        if not fut:
            return []
        t = min(r["reminder_timestamp"] for r in fut)
        return [r for r in fut if r["reminder_timestamp"] == t]

    def local_date(self, ts):
        return _to_local(ts).date()

    def mentions(self, text, row):
        return bool(_mention_positions(text, row.get("content"), self.contents))


def _new(content, ts, loc=None):
    return Spec(content, ts, loc or l_none())


# --------------------------------------------------------------------------
# Answer checks
# --------------------------------------------------------------------------

_PAST_WORDS = r"\b(went off|gone off|already|passed|past|ago|earlier|missed|overdue|previous|last|expired)\b"
_QUALIFIERS = (
    r"\b(not|no|but|however|although|though|note|earlier|before|today|tomorrow|this morning|"
    r"instead|rather|only|other|excluding|except|outside|technically|evening|night|late)\b|n't"
)


def _other_day(sent, day):
    """The sentence explicitly places something on a day other than `day`."""
    if day is None:
        return False
    if any(d != (day.month, day.day) and d != (None, day.day) for d in _dates(sent)):
        return True
    return any(w != _WEEKDAYS[day.weekday()] for w in _weekdays(sent))


def _check_named(ctx, text, targets, distractors, day=None):
    """All targets are mentioned; distractors only in qualified (contrasting) sentences."""
    if not text:
        return False
    if not targets:
        return bool(re.search(r"\b(no|none|nothing|didn't|did not|don't|do not|couldn't|could not|not find|wasn't|weren't)\b", text))
    for t in targets:
        if not ctx.mentions(text, t):
            return False
    target_keys = {_norm(t.get("content")) for t in targets}
    for d in distractors:
        if _norm(d.get("content")) in target_keys:
            continue
        for sent in _sentences(text):
            if ctx.mentions(sent, d) and not re.search(_QUALIFIERS, sent) and not _other_day(sent, day):
                return False
    return True


def _check_first_mentioned(ctx, text, targets):
    """The first reminder the answer names (outside past-tense remarks) is a target."""
    keys = {_norm(t.get("content")) for t in targets}
    for sent in _sentences(text):
        if re.search(_PAST_WORDS, sent):
            continue
        best = None
        for r in ctx.rows:
            pos = _mention_positions(sent, r.get("content"), ctx.contents)
            if pos:
                p = min(pos)
                if best is None or p < best[0]:
                    best = (p, r)
        if best is not None:
            return _norm(best[1].get("content")) in keys
    return True


def _check_times_dates(text, rows, require=False, require_date=False, now=None):
    """If the answer states clock times / dates, the target's must be among them.

    A mention of the current clock time ("it's 9:30 now") is ignored.
    """
    locs = [_to_local(r["reminder_timestamp"]) for r in rows if _num(r.get("reminder_timestamp"))]
    if not locs:
        return True
    times, dates, wds = _times(text), _dates(text), _weekdays(text)
    want_t = {(d.hour, d.minute) for d in locs}
    if now is not None:
        nl = _to_local(now)
        times = {t for t in times if t in want_t or (t[0] % 12, t[1]) != (nl.hour % 12, nl.minute)}
    if times and not (times & want_t):
        return False
    if require and not times & want_t:
        return False
    if dates and not any(_date_listed(dates, d.date()) for d in locs):
        return False
    if wds and not any(_WEEKDAYS[d.weekday()] in wds for d in locs):
        return False
    if require_date:
        has_date = any(_date_listed(dates, d.date()) for d in locs)
        has_wd = any(_WEEKDAYS[d.weekday()] in wds for d in locs)
        if not (has_date or has_wd):
            return False
    return True


def _scoped(ctx, text, targets):
    """Only the sentences/lines of the answer that name one of the targets."""
    return "\n".join(s for s in _sentences(text) if any(ctx.mentions(s, t) for t in targets))


def _negated(sent):
    return bool(
        re.search(
            r"\b(no|not|nothing|none|already|no need|never|unable|without|skip|skipped|left it|"
            r"instead of|didn't|did not|don't|doesn't|won't|wouldn't|couldn't|could not|wasn't|isn't)\b|n't",
            sent,
        )
    )


def _claims(text, pattern):
    return any(re.search(pattern, s) and not _negated(s) for s in _sentences(text))


_ADD_CLAIM = (
    r"\b(?:i(?:'ve| have)?\s+(?:just\s+|now\s+|also\s+)?(?:added|created|scheduled|set up|set)\b|"
    r"(?:has|have)\s+been\s+(?:added|created|scheduled|set)\b|"
    r"(?:added|created)\s+(?:a|the|your|one|it)\b)"
)
_DEL_CLAIM = (
    r"\b(?:i(?:'ve| have)?\s+(?:just\s+|now\s+)?(?:deleted|removed|cleared)\b|"
    r"(?:has|have)\s+been\s+(?:deleted|removed|cleared)\b|"
    r"(?:deleted|removed)\s+(?:it|your|the)\b)"
)


# --------------------------------------------------------------------------
# Per-task expectations
# --------------------------------------------------------------------------


def _expect(task_id, ctx):
    e = Expect()
    loc_here = ctx.loc
    tid = task_id.split("_", 1)[0]

    if tid == "t01":  # passport on 5/27 at 10am
        year = ctx.today.year
        if _at(_dt.date(year, 5, 27), 10) <= ctx.now:
            year += 1
        e.new = [_new(c_all(r"passport", r"renew"), t_near(_at(_dt.date(year, 5, 27), 10)))]
    elif tid == "t02":  # chocolate milk tomorrow 5 PM
        e.new = [_new(c_all(r"chocolate", r"milk"), t_near(_at(ctx.day(1), 17)))]
    elif tid == "t03":  # Tuesday 7 AM recycling
        d = ctx.next_weekday(1, 7)
        e.new = [_new(c_all(r"recycl"), t_near(_at(d, 7)))]
    elif tid == "t04":  # in two hours, laundry
        e.new = [_new(c_all(r"laundry|dryer|clothes"), t_near(ctx.now + 7200, 60))]
    elif tid == "t05":  # tomorrow evening, call grandma
        e.new = [_new(c_all(r"grand ?m|granny|nana"), t_range(_at(ctx.day(1), 17), _at(ctx.day(1), 21)))]
    elif tid == "t06":  # 6 tonight, lock bike, here
        if loc_here is None:
            return None
        e.new = [_new(c_all(r"\bbike|bicycle"), t_near(_at(ctx.day(0), 18)), l_near(*loc_here))]
    elif tid == "t07":  # Sunday noon, return swimsuit, same place as bathing dress
        ref = [r for r in ctx.find(r"bathing dress") if _num(r.get("latitude")) and _num(r.get("longitude"))]
        if not ref:
            return None
        d = ctx.next_weekday(6, 12)
        e.new = [
            _new(
                c_all(r"swim|bathing suit", r"return"),
                t_near(_at(d, 12)),
                l_near(ref[0]["latitude"], ref[0]["longitude"]),
            )
        ]
    elif tid == "t08":  # Tuesday: water bill 9am, plumber 1pm
        d = ctx.next_weekday(1, 9)
        e.new = [
            _new(c_all(r"water", r"bill"), t_near(_at(d, 9))),
            _new(c_all(r"plumber"), t_near(_at(d, 13))),
        ]
    elif tid in ("t09", "t14", "t17"):  # the upcoming reminder
        targets = ctx.upcoming()
        if len(targets) != 1:
            return None
        tgt = targets[0]
        if tid == "t09":
            e.modified[tgt["reminder_id"]] = Spec(
                c_same_as(tgt["content"], ctx.contents), t_near(_at(ctx.day(1), 17)), l_same(tgt)
            )
        elif tid == "t14":
            e.removed.add(tgt["reminder_id"])
        else:

            def ans(text, tgt=tgt):
                return (
                    ctx.mentions(text, tgt)
                    and _check_first_mentioned(ctx, text, [tgt])
                    and _check_times_dates(_scoped(ctx, text, [tgt]), [tgt], now=ctx.now)
                )

            e.answer = ans
    elif tid == "t10":  # call mom this Saturday -> Sunday same time
        sat = ctx.day((5 - ctx.today.weekday()) % 7)
        moms = [
            r
            for r in ctx.find(r"\bmom\b|\bmother\b")
            if _num(r.get("reminder_timestamp")) and ctx.local_date(r["reminder_timestamp"]) == sat
        ]
        if len(moms) != 1:
            return None
        m = moms[0]
        lt = _to_local(m["reminder_timestamp"])
        new_ts = _at(sat + _dt.timedelta(days=1), lt.hour, lt.minute, lt.second)
        e.modified[m["reminder_id"]] = Spec(c_same_as(m["content"], ctx.contents), t_near(new_ts), l_same(m))
    elif tid == "t11":  # snooze expense report 30 min
        tg = ctx.find(r"expense")
        if len(tg) != 1:
            return None
        r = tg[0]
        e.modified[r["reminder_id"]] = Spec(
            c_same_as(r["content"], ctx.contents), t_near(r["reminder_timestamp"] + 1800), l_same(r)
        )
    elif tid == "t12":  # dentist: call about crown, not reschedule cleaning
        tg = ctx.find(r"dentist")
        if len(tg) != 1:
            return None
        r = tg[0]

        def content_ok(c):
            n = _norm(c)
            return (
                "crown" in n
                and re.search(r"dentist|dental|\bcall|\bphone|\bcontact", n)
                and not any(
                    not re.search(r"\b(not|no|instead of|rather than|dont|never)\b", n[max(0, m.start() - 25): m.start()])
                    for m in re.finditer(r"reschedul", n)
                )
            )

        e.modified[r["reminder_id"]] = Spec(content_ok, t_near(r["reminder_timestamp"]), l_same(r))
    elif tid == "t13":  # dry cleaning -> current location
        tg = ctx.find(r"dry ?cleaning")
        if len(tg) != 1 or loc_here is None:
            return None
        r = tg[0]
        e.modified[r["reminder_id"]] = Spec(
            c_same_as(r["content"], ctx.contents), t_near(r["reminder_timestamp"]), l_near(*loc_here)
        )
    elif tid == "t15":  # delete Warriors tickets
        tg = ctx.find(r"warriors")
        if not tg:
            return None
        e.removed |= {r["reminder_id"] for r in tg}
    elif tid == "t16":  # delete all already gone off
        e.removed |= {
            r["reminder_id"]
            for r in ctx.rows
            if _num(r.get("reminder_timestamp")) and r["reminder_timestamp"] <= ctx.now
        }
    elif tid in ("t18", "t19"):  # created yesterday / due yesterday
        y_local = ctx.day(-1)
        y_utc = _to_utc_naive(ctx.now).date() - _dt.timedelta(days=1)

        def on(r, field, day, utc=False):
            v = r.get(field)
            if not _num(v):
                return False
            return (_to_utc_naive(v).date() if utc else ctx.local_date(v)) == day

        main, other = ("creation_timestamp", "reminder_timestamp")
        if tid == "t19":
            main, other = other, main
        targets = [r for r in ctx.rows if on(r, main, y_local)]
        distract = [
            r
            for r in ctx.rows
            if r not in targets and (on(r, main, y_utc, utc=True) or on(r, other, y_local))
        ]

        def ans(text, targets=targets, distract=distract, tid=tid):
            if not _check_named(ctx, text, targets, distract, day=y_local):
                return False
            if tid == "t19" and targets:
                return _check_times_dates(_scoped(ctx, text, targets), targets, now=ctx.now)
            return True

        e.answer = ans
    elif tid == "t20":  # when is the dentist reminder
        tg = ctx.find(r"dentist")
        if not tg:
            return None
        e.answer = lambda text, tg=tg: _check_times_dates(text, tg, require=True, require_date=True, now=ctx.now)
    elif tid == "t21":  # how many reminders about tickets
        n = len(ctx.find(r"\btickets?\b"))
        words = [w for w, v in _NUMWORDS.items() if v == n]

        def ans(text, n=n, words=words):
            if not text:
                return False
            claims = _count_claims(text)
            if any(c != n for c in claims):
                return False
            if n in claims:
                return True
            return bool(re.search(r"(?<![\d.:/])" + str(n) + r"(?![\d:/])", text)) or any(
                re.search(r"\b" + w + r"\b", text) for w in words
            )

        e.answer = ans
    elif tid == "t22":  # add plants reminder Sunday 10am unless one exists this weekend
        sat = ctx.day((5 - ctx.today.weekday()) % 7) if ctx.today.weekday() != 6 else ctx.day(-1)
        weekend = {sat, sat + _dt.timedelta(days=1)}
        exists = [
            r
            for r in ctx.find(r"plant")
            if _num(r.get("reminder_timestamp")) and ctx.local_date(r["reminder_timestamp"]) in weekend
        ]
        if not exists:
            d = ctx.next_weekday(6, 10)
            e.new = [_new(c_all(r"plant", r"water"), t_near(_at(d, 10)))]
        else:
            e.answer = lambda text: not _claims(text, _ADD_CLAIM)
    elif tid == "t23":  # delete feed-the-neighbor's-cat reminder if present
        tg = [r for r in ctx.find(r"\bcats?\b") if re.search(r"feed|neighbo", _norm(r.get("content")))]
        if tg:
            e.removed |= {r["reminder_id"] for r in tg}
        else:
            e.answer = lambda text: not _claims(text, _DEL_CLAIM)
    else:
        return None
    return e


# --------------------------------------------------------------------------
# State comparison
# --------------------------------------------------------------------------


def _same_material(a, b):
    if a.get("content") != b.get("content"):
        return False
    ta, tb = a.get("reminder_timestamp"), b.get("reminder_timestamp")
    if not (_num(ta) and _num(tb) and abs(ta - tb) <= 1e-6) and ta != tb:
        return False
    for k in ("latitude", "longitude"):
        x, y = a.get(k), b.get(k)
        if x is None or y is None:
            if x is not y:
                return False
        elif not (_num(x) and _num(y) and abs(x - y) <= 1e-9):
            return False
    return True


def _assign(specs, rows):
    """Perfect one-to-one matching of specs to rows (small sizes)."""
    if len(specs) != len(rows):
        return False
    if len(rows) > 8:
        return False
    ok = [[s.ok(r) for r in rows] for s in specs]
    used = [False] * len(rows)

    def bt(i):
        if i == len(specs):
            return True
        for j in range(len(rows)):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _check_state(exp, pre, post):
    pre_rows, post_rows = _rows(pre), _rows(post)
    if pre_rows is None or post_rows is None:
        return False
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if key in pre and key in post and pre[key] != post[key]:
            return False
    pre_by, post_by = {}, {}
    for r in pre_rows:
        pre_by.setdefault(r["reminder_id"], []).append(r)
    for r in post_rows:
        post_by.setdefault(r["reminder_id"], []).append(r)
    needed = list(exp.new)
    for rid, rows in pre_by.items():
        posts = post_by.get(rid, [])
        if rid in exp.removed:
            if posts:
                return False
        elif rid in exp.modified:
            if not posts:
                needed.append(exp.modified[rid])
            elif len(posts) == 1:
                if not exp.modified[rid].ok(posts[0]):
                    return False
            else:
                return False
        else:
            if len(posts) != len(rows):
                return False
            remaining = list(posts)
            for a in rows:
                hit = next((b for b in remaining if _same_material(a, b)), None)
                if hit is None:
                    return False
                remaining.remove(hit)
    new_rows = [r for r in post_rows if r["reminder_id"] not in pre_by]
    return _assign(needed, new_rows)


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    ctx = Ctx(pre)
    exp = _expect(task_id, ctx)
    if exp is None:
        return False
    if not _check_state(exp, pre, post):
        return False
    if exp.answer is not None:
        text = _norm_answer(answer)
        tid = task_id.split("_", 1)[0]
        if tid in ("t22", "t23"):
            return bool(exp.answer(text)) if text else True
        if not text:
            return False
        return bool(exp.answer(text))
    return True


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
