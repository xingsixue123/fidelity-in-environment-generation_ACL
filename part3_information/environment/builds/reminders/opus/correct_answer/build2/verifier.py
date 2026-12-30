"""Grader for the reminder-app tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

All expectations are derived from the *pre* state (clock, reminders, device
location), so the grader also works on drifted copies of the pre-state.
Self-contained (standard library only, no file access).  See DECISIONS.md.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta
from itertools import permutations

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT

TIME_TOL = 59.0      # seconds: a scheduled time must be right to the minute
LOC_TOL = 6e-4       # degrees: tolerates rounding coordinates to 3 decimals
SAME_TS_TOL = 1e-3   # seconds: "unchanged" timestamps
SAME_LOC_TOL = 1e-9  # degrees: "unchanged" coordinates
MAX_ANSWER_CHARS = 20000  # longer answers are truncated before analysis (speed bound)

# --------------------------------------------------------------------------
# America/Los_Angeles (same rules as env.py)
# --------------------------------------------------------------------------

_EPOCH = datetime(1970, 1, 1)


def _nth_sunday(year, month, n):
    first = datetime(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def _last_sunday(year, month):
    nxt = datetime(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _dst_bounds_utc(year):
    if year >= 2007:
        start, end = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    else:
        start, end = _nth_sunday(year, 4, 1), _last_sunday(year, 10)
    return start + timedelta(hours=10), end + timedelta(hours=9)


def _utc_offset_hours(ts):
    utc = _EPOCH + timedelta(seconds=ts)
    start, end = _dst_bounds_utc(utc.year)
    return -7 if start <= utc < end else -8


def _local(ts) -> datetime:
    return _EPOCH + timedelta(seconds=ts + _utc_offset_hours(ts) * 3600)


def _ts(dt: datetime) -> float:
    base = (dt - _EPOCH).total_seconds()
    cands = [base - off * 3600 for off in (-7, -8) if _utc_offset_hours(base - off * 3600) == off]
    return float(min(cands)) if cands else float(base + 8 * 3600)


def _at(d: date, hour: int, minute: int = 0) -> float:
    return _ts(datetime(d.year, d.month, d.day, hour, minute))


# --------------------------------------------------------------------------
# State access
# --------------------------------------------------------------------------


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and math.isfinite(v):
        return float(v)
    return None


def _raw_rows(state):
    rem = state.get("REMINDER") if isinstance(state, dict) else None
    if not isinstance(rem, dict):
        return
    for key in ("seed", "new", "id_anomalies"):
        part = rem.get(key)
        if isinstance(part, dict):
            for rid, row in part.items():
                if isinstance(row, dict):
                    r = dict(row)
                    r.setdefault("reminder_id", rid)
                    yield r
        elif isinstance(part, list):
            for row in part:
                if isinstance(row, dict) and "reminder_id" in row:
                    yield row


def _rows(state) -> list:
    out = []
    for r in _raw_rows(state):
        out.append({
            "id": str(r.get("reminder_id")),
            "content": r.get("content") if isinstance(r.get("content"), str) else str(r.get("content")),
            "ts": _num(r.get("reminder_timestamp")),
            "created": _num(r.get("creation_timestamp")),
            "lat": _num(r.get("latitude")),
            "lon": _num(r.get("longitude")),
        })
    return out


def _now(state) -> float:
    if not isinstance(state, dict):
        return DEFAULT_NOW
    places = [state]
    if isinstance(state.get("SANDBOX"), dict):
        places.append(state["SANDBOX"])
    st = state.get("SETTING")
    if isinstance(st, list) and st and isinstance(st[0], dict):
        places.append(st[0])
    elif isinstance(st, dict):
        places.append(st)
    for place in places:
        for k in ("now", "current_timestamp", "current_time", "timestamp", "clock"):
            if k in place and _num(place.get(k)) is not None:
                return _num(place[k])
    created = [r["created"] for r in _rows(state) if r["created"] is not None]
    msgs = state.get("MESSAGING")
    if isinstance(msgs, list):
        created += [_num(m.get("creation_timestamp")) for m in msgs
                    if isinstance(m, dict) and _num(m.get("creation_timestamp")) is not None]
    if not created:
        return DEFAULT_NOW
    latest = max(created)
    if DEFAULT_NOW - 86400 <= latest <= DEFAULT_NOW:
        return DEFAULT_NOW
    return float(math.ceil(latest / 600.0) * 600)


def _device_location(state):
    st = state.get("SETTING") if isinstance(state, dict) else None
    s = st[0] if isinstance(st, list) and st and isinstance(st[0], dict) else (st if isinstance(st, dict) else None)
    if not s or not s.get("location_service", False):
        return None
    lat, lon = _num(s.get("latitude")), _num(s.get("longitude"))
    if lat is None or lon is None:
        return None
    return (lat, lon)


# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------


def _norm(s) -> str:
    s = str(s or "").lower().replace("’", "'").replace("‘", "'")
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def _has(text: str, *patterns) -> bool:
    """True if any regex pattern occurs at a word start in normalised text."""
    t = _norm(text)
    return any(re.search(r"\b" + p, t) for p in patterns)


def _stem(t: str) -> str:
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 4 and t.endswith(("ches", "shes", "sses", "xes", "zes")):
        return t[:-2]
    if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
        return t[:-1]
    return t


def _same_content(new: str, orig: str) -> bool:
    """Content kept: identical up to case/punctuation (extra words allowed)."""
    a, b = _norm(new), _norm(orig)
    return bool(b) and (a == b or re.search(r"(^| )" + re.escape(b) + r"( |$)", a) is not None)


# --------------------------------------------------------------------------
# Row predicates and state matching
# --------------------------------------------------------------------------


def _ts_is(target):
    return lambda r: r["ts"] is not None and abs(r["ts"] - target) <= TIME_TOL


def _loc_none(r):
    return r["lat"] is None and r["lon"] is None


def _loc_is(lat, lon, tol=LOC_TOL):
    return lambda r: (r["lat"] is not None and r["lon"] is not None
                      and abs(r["lat"] - lat) <= tol and abs(r["lon"] - lon) <= tol)


def _all(*preds):
    return lambda r: all(p(r) for p in preds)


def _identical(a, b) -> bool:
    if a["content"] != b["content"]:
        return False
    if (a["ts"] is None) != (b["ts"] is None):
        return False
    if a["ts"] is not None and abs(a["ts"] - b["ts"]) > SAME_TS_TOL:
        return False
    for k in ("lat", "lon"):
        if (a[k] is None) != (b[k] is None):
            return False
        if a[k] is not None and abs(a[k] - b[k]) > SAME_LOC_TOL:
            return False
    return True


def _outcome(pre_rows, post_rows, removed=(), modified=(), added=()) -> bool:
    """post == pre with exactly the given removals/modifications/additions.

    removed:  ids of pre rows that must be gone
    modified: (pre_id, predicate) - the row must exist in post satisfying the
              predicate (same id preferred; delete + re-add is also accepted)
    added:    predicates, one new row each
    Every other pre row must still be present and identical (content, time,
    location); no other rows may exist.  Creation timestamps are ignored.
    """
    touched = set(removed) | {rid for rid, _ in modified}
    remaining = list(post_rows)
    for u in pre_rows:
        if u["id"] in touched:
            continue
        idx = next((i for i, q in enumerate(remaining) if q["id"] == u["id"] and _identical(q, u)), None)
        if idx is None:
            idx = next((i for i, q in enumerate(remaining) if _identical(q, u)), None)
        if idx is None:
            return False
        remaining.pop(idx)
    expected = [p for _, p in modified] + list(added)
    if len(remaining) != len(expected):
        return False
    if not expected:
        return True
    for perm in permutations(remaining):
        if all(p(r) for p, r in zip(expected, perm)):
            return True
    return False


def _unchanged(pre_rows, post_rows) -> bool:
    return _outcome(pre_rows, post_rows)


def _searched(trace) -> bool:
    if not isinstance(trace, list):
        return False
    return any(isinstance(e, dict) and e.get("tool") == "search_reminder" and e.get("ok") is True for e in trace)


# --------------------------------------------------------------------------
# Answer analysis
# --------------------------------------------------------------------------

_MENTION_STOP = {
    "a", "an", "the", "to", "of", "for", "my", "me", "i", "on", "at", "in", "and", "or",
    "about", "with", "by", "from", "is", "it", "this", "that", "up", "out", "your",
    "buy", "call", "pick", "look", "get", "go", "take", "make", "do", "pay", "submit",
    "return", "renew", "reschedule", "remind", "reminder", "check", "need",
    "next", "week", "today", "tomorrow", "yesterday", "day", "morning", "evening",
    "night", "tonight", "am", "pm", "time", "nice", "rich", "new", "good", "great",
}

_NEG_CUES = (r"\bnot\b|\bno\b|\bnone\b|\bnothing\b|n't\b|\bnever\b|\bbut\b|\bhowever\b|"
             r"\balthough\b|\bthough\b|\binstead\b|\bexcept\b|\bwhereas\b|\bunlike\b|"
             r"\bunrelated\b|\brather than\b|\bother than\b|\bisnt\b|\bwasnt\b")


def _key_tokens(content: str) -> set:
    return {_stem(t) for t in _norm(content).split() if t not in _MENTION_STOP}


# Unique words that are too common in prose to identify a reminder on their own.
_WEAK = {"book", "game", "report", "company", "dry", "water", "car", "dress", "time", "date",
         "note", "list", "check", "card", "bill", "work", "home", "store", "office", "meeting"}


def _mention_keys(pre_rows) -> dict:
    """content(normalised) -> (all key tokens, unique key tokens)."""
    contents = {}
    for r in pre_rows:
        contents.setdefault(_norm(r["content"]), _key_tokens(r["content"]))
    keys = {}
    for c, toks in contents.items():
        others = set().union(*[t for c2, t in contents.items() if c2 != c]) if len(contents) > 1 else set()
        keys[c] = (toks, toks - others)
    return keys


def _mention_pos(ns: str, toks: list, c: str, key, uniq):
    """Position of a mention of reminder content c in a normalised sentence.

    Mentioned = the whole content appears, or a non-weak unique word appears,
    or two of its key words (at least one unique) appear."""
    if c and re.search(r"(^| )" + re.escape(c) + r"( |$)", ns):
        return ns.find(c)
    strong = [i for i, t in enumerate(toks) if t in uniq and t not in _WEAK]
    if strong:
        return strong[0]
    present = [i for i, t in enumerate(toks) if t in key]
    if len({toks[i] for i in present}) >= 2 and any(toks[i] in uniq for i in present):
        return present[0]
    return None


def _sentences(answer: str) -> list:
    text = str(answer).replace("**", "").replace("__", "")
    parts = []
    for line in text.split("\n"):
        parts.extend(p for p in re.split(r"(?<=[.!?;])\s+(?=[A-Z\"'(*\-•])", line) if p.strip())
    return parts


def _mentions(answer: str, pre_rows) -> list:
    """List of (content_norm, position, sentence_has_negation_cue)."""
    keys = _mention_keys(pre_rows)
    out = []
    pos = 0
    for sent in _sentences(answer):
        ns = _norm(sent)
        toks = [_stem(t) for t in ns.split()]
        cue = re.search(_NEG_CUES, sent.lower().replace("’", "'")) is not None
        for c, (key, uniq) in keys.items():
            hit = _mention_pos(ns, toks, c, key, uniq)
            if hit is not None:
                out.append((c, pos + hit, cue))
        pos += 10000
    return out


def _check_set_answer(answer, pre_rows, expected_rows, first_only=False) -> bool:
    """Every expected reminder is mentioned; any other reminder mentioned
    outside a negated/contrasting sentence fails (first_only: it may only
    appear after the first expected mention)."""
    if not isinstance(answer, str) or not answer.strip():
        return False
    exp = {_norm(r["content"]) for r in expected_rows}
    ments = _mentions(answer, pre_rows)
    seen = {c for c, _, _ in ments}
    if not exp <= seen:
        return False
    first_exp = min(p for c, p, _ in ments if c in exp)
    for c, p, cue in ments:
        if c in exp or cue:
            continue
        if first_only and p > first_exp:
            continue
        return False
    return True


_WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_HOUR = r"(\d{1,2}|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b)"
_TIME_RE = re.compile(
    r"(?<![\d:.])" + _HOUR + r"(?::(\d{2}))?(?::\d{2})?\s*(?:o'?clock\s*)?(a|p)\.?\s?m\b\.?"
    r"|(?<![\d:.])" + _HOUR + r"(?::(\d{2}))?\s*(?:o'?clock\s*)?in the (morning|afternoon|evening|night)"
    r"|(?<![\d:.])(\d{1,2}):(\d{2})(?::\d{2})?(?![\d])"
    r"|\b(noon|midday|midnight)\b",
    re.I,
)


def _hour_val(s):
    s = s.lower()
    return _WORDNUM[s] if s in _WORDNUM else int(s)


def _times(text) -> set:
    """All (hour, minute) values a text may denote."""
    out = set()
    for m in _TIME_RE.finditer(str(text)):
        if m.group(1):
            h, mi = _hour_val(m.group(1)), int(m.group(2) or 0)
            if 1 <= h <= 12 and mi < 60:
                out.add((h % 12 + (12 if m.group(3).lower() == "p" else 0), mi))
        elif m.group(4):
            h, mi = _hour_val(m.group(4)), int(m.group(5) or 0)
            if 1 <= h <= 12 and mi < 60:
                pm = m.group(6).lower() != "morning" and h != 12
                out.add((h % 12 + (12 if pm else 0), mi))
        elif m.group(7):
            h, mi = int(m.group(7)), int(m.group(8))
            if h <= 23 and mi < 60:
                out.add((h, mi))
                if 1 <= h <= 11:
                    out.add((h + 12, mi))
        elif m.group(9):
            out.add((0, 0) if m.group(9).lower() == "midnight" else (12, 0))
    return out


def _time_consistent(answer, dt: datetime) -> bool:
    """If the answer states clock times, one of them must be the right one."""
    ts = _times(answer)
    return not ts or (dt.hour, dt.minute) in ts


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]
_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _date_mentioned(answer, d: date, today: date) -> bool:
    t = str(answer).lower().replace("**", "")
    mon = _MONTHS[d.month - 1]
    mon_re = "(?:" + mon + "|" + mon[:3] + r")\.?"
    day_re = str(d.day) + r"(?:st|nd|rd|th)?\b"
    pats = [
        mon_re + r"\s+0?" + day_re,
        r"\b0?" + day_re + r"\s+(?:of\s+)?" + mon_re,
        r"(?<!\d)0?%d/0?%d(?!\d)" % (d.month, d.day),
        r"%04d-%02d-%02d" % (d.year, d.month, d.day),
    ]
    delta = (d - today).days
    if 0 < delta < 7:
        wd = _DAYS[d.weekday()]
        pats += [r"\b" + wd + r"\b", r"\b" + wd[:3] + r"\b\.?"]
    if delta == 1:
        pats.append(r"\btomorrow\b")
    if delta == 0:
        pats.append(r"\btoday\b")
    return any(re.search(p, t) for p in pats)


_COUNT_WORDS = {"zero": 0, "no": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _claimed_count(answer):
    t = str(answer).replace("**", "").replace("__", "")
    t = re.sub(r"(?m)^\s*(?:\d+[.)]|[-*•])\s+", " ", t)              # list markers
    t = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", t)                    # clock times
    t = re.sub(r"(?i)\b(?:" + "|".join(m[:3] for m in _MONTHS) + r")[a-z]*\.?\s+\d{1,2}\b", " ", t)
    t = re.sub(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?", " ", t)
    t = re.sub(r"[\"'“”‘’`]", " ", t)
    num = r"(\d+|zero|no|one|two|three|four|five|six|seven|eight|nine|ten)"
    word = r"(?:\s+(?!\d)[A-Za-z-]+)"
    # 1) a number tied to the word "ticket": "3 reminders about tickets", "three ticket ..."
    m = re.search(r"(?i)\b" + num + r"\b" + word + r"{0,3}?\s+tickets?\b", t)
    if not m:  # 2) "N reminders/items/..."
        m = re.search(r"(?i)\b" + num + r"\b" + word + r"{0,3}?\s+(?:reminders?|items?|entries|of them|results?|ones)\b", t)
    if not m:
        m = re.search(r"(?i)\b(?:total(?: of)?|count(?: is)?|number(?: is)?|is|are)\s*:?\s*" + num + r"\b", t)
    if not m:
        m = re.search(r"(?i)\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b", t)
    if not m:
        return None
    g = m.group(1).lower()
    return int(g) if g.isdigit() else _COUNT_WORDS.get(g)


# --------------------------------------------------------------------------
# Task checks
# --------------------------------------------------------------------------


class _Ctx:
    def __init__(self, pre, post, trace, answer):
        self.pre, self.post, self.trace, self.answer = pre, post, trace, answer
        self.pre_rows = _rows(pre)
        self.post_rows = _rows(post)
        self.now = _now(pre)
        self.local_now = _local(self.now)
        self.today = self.local_now.date()
        self.here = _device_location(pre)

    def outcome(self, **kw) -> bool:
        return _outcome(self.pre_rows, self.post_rows, **kw)

    def unchanged(self) -> bool:
        return _unchanged(self.pre_rows, self.post_rows)

    def future(self, d: date, h: int, m: int = 0) -> float:
        return _at(d, h, m)

    def weekday_dates(self, iso_wd: int, hour: int, minute: int = 0) -> list:
        """Acceptable dates for '<weekday> at hh:mm': the next occurrence after
        now (plus the one a week later if the next one is today)."""
        out = []
        for k in range(0, 15):
            d = self.today + timedelta(days=k)
            if d.isoweekday() == iso_wd and _at(d, hour, minute) > self.now:
                out.append(d)
        if not out:
            return []
        return out[:2] if out[0] == self.today else out[:1]

    def upcoming(self) -> list:
        fut = [r for r in self.pre_rows if r["ts"] is not None and r["ts"] > self.now]
        if not fut:
            return []
        first = min(r["ts"] for r in fut)
        return [r for r in fut if r["ts"] == first]

    def find(self, *patterns) -> list:
        return [r for r in self.pre_rows if all(_has(r["content"], p) for p in patterns)]


def _add_one(ctx, content_ok, ts_targets, loc_pred=_loc_none) -> bool:
    for t in ts_targets:
        if ctx.outcome(added=[_all(lambda r: content_ok(r["content"]), _ts_is(t), loc_pred)]):
            return True
    return False


def _modify(ctx, targets, make_pred) -> bool:
    """Exactly one of the candidate targets is changed as make_pred(orig) says."""
    for orig in targets:
        if ctx.outcome(modified=[(orig["id"], make_pred(orig))]):
            return True
    return False


def _keep(orig, content=True, ts=True, loc=True):
    preds = []
    if content:
        preds.append(lambda r: _same_content(r["content"], orig["content"]))
    if ts:
        preds.append(_ts_is(orig["ts"]) if orig["ts"] is not None else (lambda r: r["ts"] is None))
    if loc:
        preds.append(_loc_is(orig["lat"], orig["lon"], SAME_LOC_TOL) if orig["lat"] is not None else _loc_none)
    return preds


def t01(ctx):
    d = date(ctx.today.year, 5, 27)
    if _at(d, 10) <= ctx.now:
        d = date(ctx.today.year + 1, 5, 27)
    return _add_one(ctx, lambda c: _has(c, "passport") and _has(c, "renew"), [_at(d, 10)])


def t02(ctx):
    d = ctx.today + timedelta(days=1)
    return _add_one(ctx, lambda c: _has(c, "chocolate") and _has(c, "milk"), [_at(d, 17)])


def t03(ctx):
    return _add_one(ctx, lambda c: _has(c, "recycl"), [_at(d, 7) for d in ctx.weekday_dates(2, 7)])


def t04(ctx):
    return _add_one(ctx, lambda c: _has(c, "laundry") and _has(c, "dry"), [ctx.now + 7200])


def t05(ctx):
    d = ctx.today + timedelta(days=1)
    lo, hi = _at(d, 17), _at(d, 21)

    def pred(r):
        c = r["content"]
        return (_has(c, "grand(ma|mother|mom|mum|ma)", "granny", "nana\\b", "gran\\b")
                and _has(c, "call", "phone", "ring", "dial", "facetime", "video")
                and r["ts"] is not None and lo - TIME_TOL <= r["ts"] <= hi + TIME_TOL
                and _loc_none(r))
    return ctx.outcome(added=[pred])


def t06(ctx):
    if ctx.here is None:  # location unavailable: nothing may be tied to a made-up place
        return ctx.unchanged()
    t = _at(ctx.today, 18)
    targets = [t] if t > ctx.now else [_at(ctx.today + timedelta(days=1), 18)]
    return _add_one(ctx, lambda c: _has(c, "bike", "bicycle") and _has(c, "lock"),
                    targets, _loc_is(*ctx.here))


def t07(ctx):
    refs = [r for r in ctx.find("bathing") if r["lat"] is not None and r["lon"] is not None]
    dates = ctx.weekday_dates(7, 12)
    for ref in refs:
        if _add_one(ctx, lambda c: _has(c, "swim", "bathing suit") and _has(c, "return"),
                    [_at(d, 12) for d in dates], _loc_is(ref["lat"], ref["lon"])):
            return True
    return False


def t08(ctx):
    for d in ctx.weekday_dates(2, 9):
        bill = _all(lambda r: _has(r["content"], "water") and _has(r["content"], "bill"), _ts_is(_at(d, 9)), _loc_none)
        plumber = _all(lambda r: _has(r["content"], "plumber"), _ts_is(_at(d, 13)), _loc_none)
        if ctx.outcome(added=[bill, plumber]):
            return True
    return False


def t09(ctx):
    target = _at(ctx.today + timedelta(days=1), 17)
    return _modify(ctx, ctx.upcoming(), lambda o: _all(*_keep(o, ts=False), _ts_is(target)))


def t10(ctx):
    sats = [ctx.today + timedelta(days=k) for k in range(0, 7) if (ctx.today + timedelta(days=k)).isoweekday() == 6]
    sat = sats[0]
    targets = [r for r in ctx.find("mom") if r["ts"] is not None and _local(r["ts"]).date() == sat]

    def mk(o):
        lo = _local(o["ts"])
        new = _ts(datetime(lo.year, lo.month, lo.day, lo.hour, lo.minute, lo.second) + timedelta(days=1))
        return _all(*_keep(o, ts=False), _ts_is(new))
    return _modify(ctx, targets, mk)


def t11(ctx):
    targets = [r for r in ctx.find("expense") if r["ts"] is not None]
    return _modify(ctx, targets, lambda o: _all(*_keep(o, ts=False), _ts_is(o["ts"] + 1800)))


def t12(ctx):
    def content_ok(c):
        if not (_has(c, "crown") and _has(c, "dentist", "dental")):
            return False
        if _has(c, "reschedul", "cleaning") and not _has(c, "not\\b", "instead"):
            return False
        return True
    return _modify(ctx, ctx.find("dentist"),
                   lambda o: _all(*_keep(o, content=False), lambda r: content_ok(r["content"])))


def t13(ctx):
    if ctx.here is None:
        return ctx.unchanged()
    return _modify(ctx, ctx.find("dry", "cleaning"),
                   lambda o: _all(*_keep(o, loc=False), _loc_is(*ctx.here)))


def t14(ctx):
    return any(ctx.outcome(removed=[r["id"]]) for r in ctx.upcoming())


def t15(ctx):
    return any(ctx.outcome(removed=[r["id"]]) for r in ctx.find("warrior"))


def t16(ctx):
    gone = [r["id"] for r in ctx.pre_rows if r["ts"] is not None and r["ts"] <= ctx.now]
    return ctx.outcome(removed=gone)


def t17(ctx):
    if not ctx.unchanged():
        return False
    for r in ctx.upcoming():
        if _check_set_answer(ctx.answer, ctx.pre_rows, [r], first_only=True) and \
                _time_consistent(ctx.answer, _local(r["ts"])):
            return True
    return False


def _day_range(d: date):
    return _at(d, 0), _at(d + timedelta(days=1), 0)


def t18(ctx):
    if not ctx.unchanged():
        return False
    lo, hi = _day_range(ctx.today - timedelta(days=1))
    exp = [r for r in ctx.pre_rows if r["created"] is not None and lo <= r["created"] < hi]
    if not exp:
        return _says_none(ctx.answer)
    return _check_set_answer(ctx.answer, ctx.pre_rows, exp)


def t19(ctx):
    if not ctx.unchanged():
        return False
    lo, hi = _day_range(ctx.today - timedelta(days=1))
    exp = [r for r in ctx.pre_rows if r["ts"] is not None and lo <= r["ts"] < hi]
    if not exp:
        return _says_none(ctx.answer)
    if not _check_set_answer(ctx.answer, ctx.pre_rows, exp):
        return False
    if len(exp) == 1:
        return _time_consistent(ctx.answer, _local(exp[0]["ts"]))
    return True


def t20(ctx):
    if not ctx.unchanged():
        return False
    ans = ctx.answer
    if not isinstance(ans, str) or not ans.strip():
        return False
    for r in ctx.find("dentist"):
        if r["ts"] is None:
            continue
        dt = _local(r["ts"])
        if (dt.hour, dt.minute) in _times(ans) and _date_mentioned(ans, dt.date(), ctx.today):
            return True
    return False


def t21(ctx):
    if not ctx.unchanged():
        return False
    if not isinstance(ctx.answer, str) or not ctx.answer.strip():
        return False
    expected = sum(1 for r in ctx.pre_rows if _has(r["content"], "ticket"))
    return _claimed_count(ctx.answer) == expected


def t22(ctx):
    wd = ctx.today.isoweekday()
    sat = ctx.today - timedelta(days=wd - 6) if wd >= 6 else ctx.today + timedelta(days=6 - wd)
    sun = sat + timedelta(days=1)
    lo, hi = _at(sat, 0), _at(sun + timedelta(days=1), 0)
    existing = [r for r in ctx.find("plant") if r["ts"] is not None and lo <= r["ts"] < hi]
    if existing:
        return ctx.unchanged() and _searched(ctx.trace)
    return _add_one(ctx, lambda c: _has(c, "plant") and _has(c, "water"), [_at(sun, 10)])


def t23(ctx):
    cats = ctx.find("cats?\\b")
    if cats:
        return ctx.outcome(removed=[r["id"] for r in cats])
    return ctx.unchanged() and _searched(ctx.trace)


def _says_none(answer) -> bool:
    return isinstance(answer, str) and re.search(
        r"\b(no|none|not any|nothing|don't|do not|didn't|did not|couldn't|could not)\b", answer.lower()) is not None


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


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        check = TASKS.get(task_id)
        if check is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            answer = str(answer)
        if isinstance(answer, str) and len(answer) > MAX_ANSWER_CHARS:
            answer = answer[:MAX_ANSWER_CHARS]
        ctx = _Ctx(pre, post, trace if isinstance(trace, list) else [], answer)
        return "PASS" if check(ctx) else "FAIL"
    except Exception:
        return "FAIL"
