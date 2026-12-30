"""Grader: verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL".

Self-contained (standard library only), never raises, no I/O.

Approach
--------
Every task is graded on the final outcome, derived from the pre-state rather
than hard-coded ids/timestamps:

* State tasks: the reminders that should change ("targets") are located in
  the pre-state by meaning (content / due time relative to the device clock).
  Every other pre-state reminder must survive with the same id and the same
  content, due time and location. What remains in the post-state must match the
  list of expected reminders one-to-one (content keywords, due time, location).
  Ids and creation timestamps of targets / new reminders are not checked, so
  modify-in-place and delete-and-recreate are both accepted.
* Question tasks: the state must be unchanged and the final answer must
  contain the correct information (and not present wrong reminders).
"""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta

# --------------------------------------------------------------------------- #
# Clock and America/Los_Angeles local time (same rules as env.py)
# --------------------------------------------------------------------------- #
DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT

_EPOCH = datetime(1970, 1, 1)
_PST = -8 * 3600
_PDT = -7 * 3600


def _nth_sunday(year, month, n):
    if n > 0:
        first = datetime(year, month, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    nxt = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _dst_window_utc(year):
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    elif year >= 1987:
        start, end = _nth_sunday(year, 4, 1), _nth_sunday(year, 10, -1)
    elif year >= 1967:
        start, end = _nth_sunday(year, 4, -1), _nth_sunday(year, 10, -1)
    else:
        return None
    s = (start - _EPOCH).total_seconds() + 2 * 3600 - _PST
    e = (end - _EPOCH).total_seconds() + 2 * 3600 - _PDT
    return s, e


def _utc_offset(ts):
    year = (_EPOCH + timedelta(seconds=ts)).year
    win = _dst_window_utc(year)
    if win and win[0] <= ts < win[1]:
        return _PDT
    return _PST


def ts_to_local(ts):
    return _EPOCH + timedelta(seconds=ts + _utc_offset(ts))


def local_to_ts(local):
    base = (local - _EPOCH).total_seconds()
    cand = base - _PDT
    if _utc_offset(cand) == _PDT:
        return cand
    return base - _PST


def derive_now(state):
    keys = ("now", "NOW", "current_timestamp", "CURRENT_TIMESTAMP", "clock", "CLOCK")
    containers = []
    if isinstance(state, dict):
        containers.append(state)
        setting = state.get("SETTING")
        if isinstance(setting, list) and setting and isinstance(setting[0], dict):
            containers.append(setting[0])
        elif isinstance(setting, dict):
            containers.append(setting)
    for c in containers:
        for k in keys:
            v = c.get(k)
            if isinstance(v, dict):
                v = v.get("timestamp", v.get("now"))
            if _num(v) and math.isfinite(v):
                return float(v)
    return DEFAULT_NOW


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# --------------------------------------------------------------------------- #
# State access
# --------------------------------------------------------------------------- #
_COLS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


def _row(rid, r):
    out = {"reminder_id": rid}
    for c in _COLS:
        out[c] = r.get(c)
    return out


def reminder_rows(state):
    rem = state.get("REMINDER")
    rows = []
    if isinstance(rem, list):
        for r in rem:
            if isinstance(r, dict):
                rows.append(_row(r.get("reminder_id"), r))
        return rows
    if not isinstance(rem, dict):
        raise ValueError("no REMINDER table")
    seed = rem.get("seed") or {}
    for rid, r in seed.items():
        if isinstance(r, dict):
            rows.append(_row(rid, r))
    for r in rem.get("id_anomalies") or []:
        if isinstance(r, dict) and "reminder_id" in r and "content" in r:
            rows.append(_row(r.get("reminder_id"), r))
    for r in rem.get("new") or []:
        if isinstance(r, dict):
            rows.append(_row(r.get("reminder_id"), r))
    return rows


def _location_of_settings(state):
    s = state.get("SETTING")
    if isinstance(s, list):
        s = s[0] if s else None
    if not isinstance(s, dict) or not _num(s.get("latitude")) or not _num(s.get("longitude")):
        return None
    return float(s["latitude"]), float(s["longitude"])


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #
def norm(s):
    s = str(s or "").lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u00a0", " ").replace("\u202f", " ")
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def toks(s):
    return norm(s).split()


def stem(t):
    return t[:-1] if len(t) > 4 and t.endswith("s") and not t.endswith("ss") else t


def has_any(content, *stems):
    ts = toks(content)
    return any(t.startswith(s) for s in stems for t in ts)


def has_all(content, *stems):
    ts = toks(content)
    return all(any(t.startswith(s) for t in ts) for s in stems)


_SMALL = {"a", "an", "the", "to", "for", "of", "my", "on", "at", "in", "and", "up", "about"}

# Words too common in answers to identify a reminder on their own.
_COMMON = {
    "next", "week", "weeks", "call", "look", "nice", "rich", "with", "that", "this",
    "your", "have", "from", "about", "reminder", "reminders", "remind", "today",
    "tomorrow", "yesterday", "time", "date", "will", "there", "they", "them", "what",
    "when", "some", "make", "sure", "need", "take", "game", "back",
}


def _same_content_pred(orig):
    o = norm(orig)
    osig = [stem(t) for t in toks(orig) if t not in _SMALL]

    def pred(c):
        if norm(c) == o:
            return True
        if not osig:
            return False
        ctoks = {stem(t) for t in toks(c)}
        hits = sum(1 for t in osig if t in ctoks)
        return hits >= math.ceil(len(osig) * 2 / 3)

    return pred


# --------------------------------------------------------------------------- #
# Outcome matching
# --------------------------------------------------------------------------- #
TS_EXACT_TOL = 1.0      # seconds
LOC_TOL = 1e-4          # degrees (~11 m)


def _feq(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    return _num(a) and _num(b) and abs(a - b) <= tol


def _unchanged(a, b):
    return (
        a["reminder_id"] == b["reminder_id"]
        and a["content"] == b["content"]
        and _feq(a["reminder_timestamp"], b["reminder_timestamp"], 1e-6)
        and _feq(a["latitude"], b["latitude"], 1e-9)
        and _feq(a["longitude"], b["longitude"], 1e-9)
    )


def P(content, ts, loc):
    """Expected reminder predicate.
    content: callable(str)->bool; ts: callable(float)->bool;
    loc: None (no location) or (lat, lon)."""

    def pred(r):
        c = r.get("content")
        t = r.get("reminder_timestamp")
        if not isinstance(c, str) or not _num(t):
            return False
        if not content(c) or not ts(float(t)):
            return False
        lat, lon = r.get("latitude"), r.get("longitude")
        if loc is None:
            return lat is None and lon is None
        return _feq(lat, loc[0], LOC_TOL) and _feq(lon, loc[1], LOC_TOL)

    return pred


def at_ts(target, tol=TS_EXACT_TOL):
    return lambda t: abs(t - target) <= tol


def in_range(lo, hi):
    return lambda t: lo - TS_EXACT_TOL <= t <= hi + TS_EXACT_TOL


def _perfect_match(rows, preds):
    if len(rows) != len(preds):
        return False
    if not rows:
        return True
    ok = [[p(r) for p in preds] for r in rows]
    used = [False] * len(preds)

    def bt(i):
        if i == len(rows):
            return True
        for j in range(len(preds)):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


# --------------------------------------------------------------------------- #
# Context
# --------------------------------------------------------------------------- #
class Ctx:
    def __init__(self, pre, post, trace, answer):
        if not isinstance(pre, dict) or not isinstance(post, dict):
            raise ValueError("bad states")
        self.pre, self.post, self.trace = pre, post, trace
        self.answer = answer if isinstance(answer, str) and answer.strip() else None
        self.now = derive_now(pre)
        self.pre_rows = reminder_rows(pre)
        self.post_rows = reminder_rows(post)
        self.today = ts_to_local(self.now).date()
        self._dist_cache = {}
        self._atoks = toks(self.answer) if self.answer is not None else []
        self._first_stem = {}
        self._positions = {}
        for k, t in enumerate(self._atoks):
            self._first_stem.setdefault(stem(t), k)
            self._positions.setdefault(t, []).append(k)
        self._row_toks = [toks(r["content"]) for r in self.pre_rows]
        self._row_norm = [" ".join(t) for t in self._row_toks]

    # ---- time helpers ----
    def at(self, d, h, m=0):
        return local_to_ts(datetime(d.year, d.month, d.day, h, m))

    def local_date(self, ts):
        return ts_to_local(ts).date()

    def next_weekday(self, iso):
        """Nearest upcoming date with the given ISO weekday (today excluded)."""
        delta = (iso - self.today.isoweekday()) % 7
        return self.today + timedelta(days=delta or 7)

    def this_weekday(self, iso):
        """'this <weekday>': today if it is that weekday, else the next one."""
        return self.today + timedelta(days=(iso - self.today.isoweekday()) % 7)

    # ---- selection helpers ----
    def idx(self, cond):
        return {i for i, r in enumerate(self.pre_rows) if cond(r)}

    def upcoming_idx(self):
        fut = [(r["reminder_timestamp"], i) for i, r in enumerate(self.pre_rows)
               if _num(r["reminder_timestamp"]) and r["reminder_timestamp"] > self.now]
        if not fut:
            return set()
        m = min(t for t, _ in fut)
        return {i for t, i in fut if t == m}

    # ---- outcome ----
    def others_unchanged(self):
        keys = (set(self.pre) | set(self.post)) - {"REMINDER"}
        return all(self.pre.get(k) == self.post.get(k) for k in keys)

    def outcome(self, targets, expected):
        if not self.others_unchanged():
            return False
        remaining = list(self.post_rows)
        for i, r in enumerate(self.pre_rows):
            if i in targets:
                continue
            j = next((k for k, q in enumerate(remaining) if _unchanged(r, q)), None)
            if j is None:
                return False
            remaining.pop(j)
        return _perfect_match(remaining, expected)

    def unchanged(self):
        return self.outcome(set(), [])

    # ---- answer analysis ----
    def distinctive(self, i):
        """Stems that identify pre-row i among the other reminders."""
        if i in self._dist_cache:
            return self._dist_cache[i]
        mine = self._row_norm[i]
        others = set()
        for k, rt in enumerate(self._row_toks):
            if k != i and self._row_norm[k] != mine:
                others |= {stem(t) for t in rt}
        cand = [t for t in self._row_toks[i] if len(t) >= 4 and t not in _COMMON]
        d = {stem(t) for t in cand if len(t) >= 5 and stem(t) not in others}
        if not d:
            d = {stem(t) for t in cand if stem(t) not in others}
        self._dist_cache[i] = d
        return d

    def mention_pos(self, i):
        """Index of the first answer token that refers to pre-row i, or None."""
        if self.answer is None:
            return None
        d = self.distinctive(i)
        if d:
            hits = [self._first_stem[x] for x in d if x in self._first_stem]
            return min(hits) if hits else None
        phrase = self._row_toks[i]
        n = len(phrase)
        if n == 0:
            return None
        for k in self._positions.get(phrase[0], []):
            if self._atoks[k:k + n] == phrase:
                return k
        return None

    def mentions(self, i):
        return self.mention_pos(i) is not None


def _same_text_as_any(ctx, i, idxs):
    return any(ctx._row_norm[j] == ctx._row_norm[i] for j in idxs)


_NEG_RE = re.compile(
    r"\b(no|none|not|nothing|zero|don't|dont|didn't|didnt|haven't|havent|weren't|wasn't|isn't|aren't)\b"
)


def _answer_lists_exactly(ctx, targets):
    """Answer names every target and no other (distinguishable) reminder."""
    if ctx.answer is None:
        return False
    if not targets:
        if not _NEG_RE.search(ctx.answer.lower().replace("\u2019", "'")):
            return False
        return not any(ctx.mentions(i) for i in range(len(ctx.pre_rows)))
    if not all(ctx.mentions(i) for i in targets):
        return False
    for i in range(len(ctx.pre_rows)):
        if i in targets or _same_text_as_any(ctx, i, targets):
            continue
        if ctx.mentions(i):
            return False
    return True


# ---- date / time / number recognition in answers ----
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUMWORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
             "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
             "seventeen", "eighteen", "nineteen", "twenty"]


def _answer_text(ans):
    s = ans.lower()
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u00a0", " "), ("\u202f", " "), ("\u2009", " ")):
        s = s.replace(a, b)
    return s


def _time_mentioned(text, h, m):
    h12 = h % 12 or 12
    ap = "a" if h < 12 else "p"
    other = "p" if h < 12 else "a"
    mm = f":{m:02d}" if m else r"(?::00)?"
    pats = [
        rf"\b0?{h12}{mm}\s*{ap}\.?\s*m\b",
        rf"\b{h:02d}:{m:02d}\b(?!\s*{other}\.?\s*m\b)",
        rf"(?<![\d:]){h}:{m:02d}\b(?!\s*{other}\.?\s*m\b)",
    ]
    if m == 0:
        word = _NUMWORDS[h12]
        part = "morning" if h < 12 else ("afternoon" if h < 17 else "evening|night")
        pats.append(rf"\b(?:0?{h12}|{word})(?:\s*o'?\s*clock)?\s+(?:in\s+the\s+|at\s+|this\s+|tomorrow\s+)?(?:{part})\b")
        pats.append(rf"\b{word}\s*{ap}\.?\s*m\b")
        if h == 12:
            pats.append(r"\b(?:noon|midday)\b")
        if h == 0:
            pats.append(r"\bmidnight\b")
    return any(re.search(p, text) for p in pats)


def _date_mentioned(text, d, today):
    full = _MONTHS[d.month - 1]
    abbr = full[:3] + ("t?" if d.month == 9 else "")
    day = d.day
    wd = _WEEKDAYS[d.weekday()]
    pats = [
        rf"\b(?:{full}|{abbr})\.?\s+0?{day}(?:st|nd|rd|th)?\b",
        rf"\b0?{day}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{full}|{abbr})\b",
        rf"(?<![\d/]){d.month}/0?{day}\b",
        rf"(?<![\d/])0{d.month}/0?{day}\b",
        rf"\b{d.year}-{d.month:02d}-{day:02d}\b",
        rf"\b{wd}\b",
        rf"\b{wd[:3]}\b",
    ]
    if wd in ("tuesday", "thursday"):
        pats.append(r"\btues\b" if wd == "tuesday" else r"\bthurs?\b")
    if d == today:
        pats.append(r"\btoday\b|\bthis (?:morning|afternoon|evening)\b|\btonight\b")
    if d == today + timedelta(days=1):
        pats.append(r"\btomorrow\b")
    return any(re.search(p, text) for p in pats)


_TOTAL_AFTER = re.compile(
    r"\s+((?:[a-z-]+\s+){0,2})(?:in\s+total|total|overall|altogether|in\s+all)\b")
_MONTH_BEFORE = re.compile(r"(?:" + "|".join(m_[:3] for m_ in _MONTHS) + r")[a-z]*\.?\s*$")
_GROUP_BEFORE = re.compile(
    r"\b(?:out\s+of|of\s+(?:your|my|the|all|these|those)|among(?:\s+(?:your|my|the|all|these|those))?)\s*$")


def _first_count(text, max_n, topic):
    """First number in the text that reads as the requested count: skips times,
    dates, list markers and totals ("13 reminders in total", "out of 13")."""
    words = "|".join(_NUMWORDS[: max_n + 1])
    of_before = re.compile(rf"\b(?:\d+|{words})\s+of\s*$")
    for m in re.finditer(rf"\b(\d+|{words})\b", text):
        tok = m.group(1)
        before = text[max(0, m.start() - 24): m.start()]
        after = text[m.end(): m.end() + 8]
        if tok.isdigit():
            n = int(tok)
            if len(tok) >= 4:
                continue
            if re.match(r"\s*(?::|/|-\d|[ap]\.?\s*m\b|st\b|nd\b|rd\b|th\b|%)", after):
                continue
            if re.search(r"[/:]\s*$", before) or _MONTH_BEFORE.search(before):
                continue
            if re.match(r"[.)]\s", after) and re.search(r"(?:^|\n)\s*$", before):
                continue  # list marker "1. ..."
        else:
            n = _NUMWORDS.index(tok)
            if re.match(r"\s*o'?\s*clock", after):
                continue
        mt = _TOTAL_AFTER.match(text, m.end())
        if mt and topic not in mt.group(1):
            continue  # "13 reminders in total"
        if _GROUP_BEFORE.search(before) or of_before.search(before):
            continue  # "out of 13", "of your 13", "3 of 13"
        if n <= max_n:
            return n
    return None


# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #
def _new_only(ctx, preds):
    return ctx.outcome(set(), preds)


def t01(ctx):
    year = ctx.today.year
    ts = ctx.at(date(year, 5, 27), 10)
    if ts <= ctx.now:
        ts = ctx.at(date(year + 1, 5, 27), 10)
    return _new_only(ctx, [P(lambda c: has_all(c, "passport", "renew"), at_ts(ts), None)])


def t02(ctx):
    ts = ctx.at(ctx.today + timedelta(days=1), 17)
    return _new_only(ctx, [P(lambda c: has_all(c, "chocolate", "milk"), at_ts(ts), None)])


def t03(ctx):
    ts = ctx.at(ctx.next_weekday(2), 7)
    return _new_only(ctx, [P(lambda c: has_any(c, "recycl"), at_ts(ts), None)])


def t04(ctx):
    return _new_only(ctx, [P(lambda c: has_any(c, "laundry", "dryer"),
                             at_ts(ctx.now + 2 * 3600, tol=300), None)])


def t05(ctx):
    d = ctx.today + timedelta(days=1)
    return _new_only(ctx, [P(lambda c: has_any(c, "grandm", "granny", "nana"),
                             in_range(ctx.at(d, 17), ctx.at(d, 21)), None)])


def t06(ctx):
    loc = _location_of_settings(ctx.pre)
    if loc is None:
        return False
    ts = ctx.at(ctx.today, 18)
    return _new_only(ctx, [P(lambda c: has_any(c, "bike", "bicycl"), at_ts(ts), loc)])


def t07(ctx):
    src = [r for r in ctx.pre_rows if has_all(r["content"] or "", "bathing", "dress")]
    if len(src) != 1 or not _num(src[0]["latitude"]) or not _num(src[0]["longitude"]):
        return False
    loc = (src[0]["latitude"], src[0]["longitude"])
    ts = ctx.at(ctx.next_weekday(7), 12)

    def content(c):
        return (has_any(c, "swim") or has_all(c, "bathing", "suit")) and has_any(c, "return")

    return _new_only(ctx, [P(content, at_ts(ts), loc)])


def t08(ctx):
    d = ctx.next_weekday(2)
    return _new_only(ctx, [
        P(lambda c: has_all(c, "water", "bill"), at_ts(ctx.at(d, 9)), None),
        P(lambda c: has_any(c, "plumber"), at_ts(ctx.at(d, 13)), None),
    ])


def _loc(r):
    if r["latitude"] is None and r["longitude"] is None:
        return None
    return (r["latitude"], r["longitude"])


def _modify(ctx, targets, new_ts=None, new_loc="keep", content=None):
    """Each target must end up (in place or re-created) with the given changes;
    unspecified fields keep their pre-state values."""
    if not targets:
        return False
    preds = []
    for i in targets:
        r = ctx.pre_rows[i]
        if not _num(r["reminder_timestamp"]):
            return False
        ts = new_ts(r) if new_ts else r["reminder_timestamp"]
        loc = _loc(r) if new_loc == "keep" else new_loc
        cpred = content if content else _same_content_pred(r["content"] or "")
        preds.append(P(cpred, at_ts(ts), loc))
    return ctx.outcome(set(targets), preds)


def t09(ctx):
    ts = ctx.at(ctx.today + timedelta(days=1), 17)
    return _modify(ctx, ctx.upcoming_idx(), new_ts=lambda r: ts)


def t10(ctx):
    sat = ctx.this_weekday(6)
    targets = ctx.idx(lambda r: has_any(r["content"] or "", "mom", "mother")
                      and _num(r["reminder_timestamp"])
                      and ctx.local_date(r["reminder_timestamp"]) == sat)

    def plus_day(r):
        return local_to_ts(ts_to_local(r["reminder_timestamp"]) + timedelta(days=1))

    return _modify(ctx, targets, new_ts=plus_day)


def t11(ctx):
    targets = ctx.idx(lambda r: has_any(r["content"] or "", "expense"))
    return _modify(ctx, targets, new_ts=lambda r: r["reminder_timestamp"] + 30 * 60)


def t12(ctx):
    targets = ctx.idx(lambda r: has_any(r["content"] or "", "dentist"))

    def content(c):
        if not has_any(c, "crown") or not has_any(c, "dentist", "dental"):
            return False
        if has_any(c, "reschedul", "cleaning") and not re.search(
                r"\b(not|instead|rather|no longer)\b", norm(c)):
            return False
        return True

    return _modify(ctx, targets, content=content)


def t13(ctx):
    loc = _location_of_settings(ctx.pre)
    if loc is None:
        return False
    targets = ctx.idx(lambda r: has_all(r["content"] or "", "dry", "clean"))
    return _modify(ctx, targets, new_loc=loc)


def t14(ctx):
    targets = ctx.upcoming_idx()
    return bool(targets) and ctx.outcome(targets, [])


def t15(ctx):
    targets = ctx.idx(lambda r: has_any(r["content"] or "", "warrior"))
    return bool(targets) and ctx.outcome(targets, [])


def t16(ctx):
    targets = ctx.idx(lambda r: _num(r["reminder_timestamp"]) and r["reminder_timestamp"] <= ctx.now)
    return bool(targets) and ctx.outcome(targets, [])


def t17(ctx):
    if not ctx.unchanged() or ctx.answer is None:
        return False
    up = ctx.upcoming_idx()
    if not up:
        return False
    pos = [ctx.mention_pos(i) for i in up]
    if any(p is None for p in pos):
        return False
    first = min(pos)
    # The next reminder must be the first future reminder the answer names.
    for i, r in enumerate(ctx.pre_rows):
        if i in up or _same_text_as_any(ctx, i, up):
            continue
        if _num(r["reminder_timestamp"]) and r["reminder_timestamp"] > ctx.now:
            p = ctx.mention_pos(i)
            if p is not None and p < first:
                return False
    return True


def t18(ctx):
    if not ctx.unchanged():
        return False
    y = ctx.today - timedelta(days=1)
    targets = ctx.idx(lambda r: _num(r["creation_timestamp"])
                      and ctx.local_date(r["creation_timestamp"]) == y)
    return _answer_lists_exactly(ctx, targets)


def t19(ctx):
    if not ctx.unchanged():
        return False
    y = ctx.today - timedelta(days=1)
    targets = ctx.idx(lambda r: _num(r["reminder_timestamp"])
                      and ctx.local_date(r["reminder_timestamp"]) == y)
    return _answer_lists_exactly(ctx, targets)


def t20(ctx):
    if not ctx.unchanged() or ctx.answer is None:
        return False
    targets = ctx.idx(lambda r: has_any(r["content"] or "", "dentist"))
    if not targets:
        return False
    text = _answer_text(ctx.answer)
    for i in targets:
        ts = ctx.pre_rows[i]["reminder_timestamp"]
        if not _num(ts):
            return False
        lt = ts_to_local(ts)
        if not _time_mentioned(text, lt.hour, lt.minute):
            return False
        if not _date_mentioned(text, lt.date(), ctx.today):
            return False
    return True


def t21(ctx):
    if not ctx.unchanged() or ctx.answer is None:
        return False
    n = len(ctx.idx(lambda r: any(t.startswith("ticket") for t in toks(r["content"]))))
    got = _first_count(_answer_text(ctx.answer), max(20, len(ctx.pre_rows)), "ticket")
    return got == n


def t22(ctx):
    iso = ctx.today.isoweekday()
    if iso == 6:
        weekend = [ctx.today, ctx.today + timedelta(days=1)]
    elif iso == 7:
        weekend = [ctx.today]
    else:
        sat = ctx.today + timedelta(days=6 - iso)
        weekend = [sat, sat + timedelta(days=1)]
    exists = ctx.idx(lambda r: has_all(r["content"] or "", "water", "plant")
                     and _num(r["reminder_timestamp"])
                     and ctx.local_date(r["reminder_timestamp"]) in weekend)
    if exists:
        return ctx.unchanged()
    ts = ctx.at(weekend[-1], 10)
    return _new_only(ctx, [P(lambda c: has_all(c, "water", "plant"), at_ts(ts), None)])


def t23(ctx):
    cats = ctx.idx(lambda r: any(t in ("cat", "cats", "kitty", "kitten") for t in toks(r["content"])))
    if cats:
        return ctx.outcome(cats, [])
    return ctx.unchanged()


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
        return "PASS" if fn(Ctx(pre, post, trace, answer)) is True else "FAIL"
    except Exception:
        return "FAIL"
