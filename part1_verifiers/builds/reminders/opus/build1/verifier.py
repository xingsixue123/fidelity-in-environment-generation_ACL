"""Verifier for the ToolSandbox-style reminder environment (23 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * The reminder table is normalised from pre/post into rows and diffed
    (removed ids, modified ids, added rows).  Only content, reminder time and
    location are compared; creation_timestamp is ignored (modify_reminder
    rewrites it automatically).
  * "Now" is the device clock: the first successful get_current_timestamp
    result in the trace, else the design time 2026-05-15 09:30:00 PDT.
    All relative dates (tomorrow, Tuesday, yesterday, upcoming, gone off) are
    computed from it in America/Los_Angeles, with a built-in US DST rule (no
    tz database / file access needed).
  * Every task demands the exact expected end state and nothing else changed;
    question tasks additionally check the final answer text.
Standard library only, deterministic, never raises.
"""

import math
import re
from datetime import date, datetime, timedelta, timezone

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles
TS_TOL = 60.0               # seconds tolerance for an exactly specified time
REL_TOL = 300.0             # seconds tolerance for "in two hours"
LOC_TOL = 5e-4              # degrees (~50 m) tolerance on coordinates
SAME_LOC_TOL = 1e-6         # degrees: "location unchanged"

# --------------------------------------------------------------------------
# Time zone (America/Los_Angeles, US rules since 2007) without tzdata
# --------------------------------------------------------------------------


def _nth_sunday(year, month, n):
    first = date(year, month, 1)
    first_sun = 1 + (6 - first.weekday()) % 7
    return first_sun + 7 * (n - 1)


def _la_offset_hours(ts):
    utc = datetime.fromtimestamp(ts, timezone.utc)
    y = utc.year
    start = datetime(y, 3, _nth_sunday(y, 3, 2), 10, tzinfo=timezone.utc)
    end = datetime(y, 11, _nth_sunday(y, 11, 1), 9, tzinfo=timezone.utc)
    return -7 if start <= utc < end else -8


def _local(ts):
    """Naive local (LA) datetime for a POSIX timestamp."""
    off = _la_offset_hours(ts)
    return datetime.fromtimestamp(ts, timezone.utc).replace(tzinfo=None) + timedelta(hours=off)


def _local_ts(d, hh=0, mm=0, ss=0):
    """POSIX timestamp of local (LA) wall time on date d."""
    naive = datetime(d.year, d.month, d.day, hh, mm, ss)
    for off in (-7, -8):
        ts = (naive - timedelta(hours=off)).replace(tzinfo=timezone.utc).timestamp()
        if _la_offset_hours(ts) == off:
            return ts
    return (naive + timedelta(hours=8)).replace(tzinfo=timezone.utc).timestamp()


def _utc_date(ts):
    return datetime.fromtimestamp(ts, timezone.utc).date()


# --------------------------------------------------------------------------
# State normalisation
# --------------------------------------------------------------------------


class _Bad(Exception):
    pass


def _num(x, allow_none=True):
    if x is None:
        if allow_none:
            return None
        raise _Bad("missing number")
    if isinstance(x, bool):
        raise _Bad("bool as number")
    if isinstance(x, (int, float)):
        v = float(x)
    elif isinstance(x, str):
        v = float(x.strip())
    else:
        raise _Bad("bad number")
    if not math.isfinite(v):
        raise _Bad("non-finite")
    return v


def _row(raw, rid):
    if not isinstance(raw, dict):
        raise _Bad("row not a dict")
    if rid is None:
        rid = raw.get("reminder_id", raw.get("id"))
    content = raw.get("content")
    if content is None:
        content = ""
    if not isinstance(content, str):
        content = str(content)
    return {
        "id": rid if isinstance(rid, str) and rid else None,
        "content": content,
        "ts": _num(raw.get("reminder_timestamp"), allow_none=False),
        "lat": _num(raw.get("latitude")),
        "lon": _num(raw.get("longitude")),
        "ctime": _num(raw.get("creation_timestamp")) if raw.get("creation_timestamp") is not None else None,
    }


def _is_deleted_marker(raw):
    if raw is None:
        return True
    if isinstance(raw, dict):
        for k in ("deleted", "removed", "_deleted", "__deleted__"):
            if raw.get(k) is True:
                return True
    return False


def _extract(state):
    """Return (rows, anomalies) for the REMINDER table of a state dict."""
    if not isinstance(state, dict):
        raise _Bad("state not a dict")
    rem = state.get("REMINDER")
    rows = []
    anomalies = []
    if isinstance(rem, dict) and ("seed" in rem or "new" in rem):
        seed = rem.get("seed") or {}
        if isinstance(seed, dict):
            for rid, raw in seed.items():
                if _is_deleted_marker(raw):
                    continue
                rows.append(_row(raw, rid))
        elif isinstance(seed, list):
            for raw in seed:
                if _is_deleted_marker(raw):
                    continue
                rows.append(_row(raw, None))
        else:
            raise _Bad("bad seed")
        new = rem.get("new") or []
        if isinstance(new, dict):
            for rid, raw in new.items():
                if _is_deleted_marker(raw):
                    continue
                rows.append(_row(raw, rid))
        elif isinstance(new, list):
            for raw in new:
                if _is_deleted_marker(raw):
                    continue
                rows.append(_row(raw, None))
        else:
            raise _Bad("bad new")
        anomalies = rem.get("id_anomalies") or []
    elif isinstance(rem, list):
        for raw in rem:
            rows.append(_row(raw, None))
    elif isinstance(rem, dict) and isinstance(rem.get("rows"), list):
        for raw in rem["rows"]:
            rows.append(_row(raw, None))
    else:
        raise _Bad("no reminder table")
    return rows, anomalies


def _same_loc(a_lat, a_lon, b_lat, b_lon, tol):
    if a_lat is None or a_lon is None or b_lat is None or b_lon is None:
        return a_lat is None and a_lon is None and b_lat is None and b_lon is None
    return abs(a_lat - b_lat) <= tol and abs(a_lon - b_lon) <= tol


def _same_row(a, b):
    return (
        a["content"] == b["content"]
        and abs(a["ts"] - b["ts"]) <= 0.5
        and _same_loc(a["lat"], a["lon"], b["lat"], b["lon"], SAME_LOC_TOL)
    )


class _Diff:
    def __init__(self, pre_rows, post_rows):
        pre_by_id = {}
        pre_noid = []
        for r in pre_rows:
            if r["id"]:
                if r["id"] in pre_by_id:
                    raise _Bad("duplicate id in pre")
                pre_by_id[r["id"]] = r
            else:
                pre_noid.append(r)
        post_by_id = {}
        added = []
        for r in post_rows:
            if r["id"] and r["id"] in pre_by_id:
                if r["id"] in post_by_id:
                    raise _Bad("duplicate id in post")
                post_by_id[r["id"]] = r
            else:
                added.append(r)
        removed = [rid for rid in pre_by_id if rid not in post_by_id]
        for pr in pre_noid:  # id-less baseline rows: match by value
            hit = None
            for i, ar in enumerate(added):
                if _same_row(pr, ar):
                    hit = i
                    break
            if hit is None:
                removed.append(("__noid__", pr["content"], pr["ts"]))
            else:
                added.pop(hit)
        modified = {}
        for rid, post_r in post_by_id.items():
            if not _same_row(pre_by_id[rid], post_r):
                modified[rid] = post_r
        self.pre_by_id = pre_by_id
        self.removed = removed
        self.modified = modified
        self.added = added

    def unchanged(self):
        return not self.removed and not self.modified and not self.added


# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------


def _nt(s):
    """Normalised text: lowercase, alphanumerics separated by single spaces."""
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _has(text, *patterns):
    """All patterns found (regex, on normalised text)."""
    t = _nt(text)
    return all(re.search(p, t) for p in patterns)


# Distinctive patterns used to tell whether an answer mentions a seed reminder.
_MENTION = {
    "renew car registration": [r"registration"],
    "call mom": [r"\bmom\b", r"\bmother\b", r"\bmum\b"],
    "pay rent": [r"\brent\b"],
    "buy a nice rich navy bathing dress": [r"bathing", r"\bnavy\b"],
    "pick up dry cleaning": [r"\bdry\s*clean", r"drycleaning"],
    "return library books": [r"library"],
    "buy tickets for the warriors game": [r"warriors"],
    "look for company sf tickets": [r"\bcompany\b"],
    "call the dentist to reschedule the cleaning": [r"dentist"],
    "water the plants": [r"\bplants?\b"],
    "buy tickets for merrily next week": [r"merrily"],
    "submit expense report": [r"expense"],
}

# Patterns that must survive when a reminder's content was not supposed to change.
_KEEP = {
    "buy a nice rich navy bathing dress": [r"bathing", r"dress"],
    "call mom": [r"\bmom\b|\bmother\b"],
    "submit expense report": [r"expense"],
    "pick up dry cleaning": [r"\bdry\s*clean|drycleaning"],
    "call the dentist to reschedule the cleaning": [r"dentist", r"reschedul", r"cleaning"],
}

_STOP = {
    "a", "an", "the", "to", "for", "of", "and", "or", "my", "on", "at", "in",
    "up", "buy", "call", "look", "pay", "get", "nice", "rich", "next", "week",
    "reminder", "about", "with", "this", "that",
}


def _mention_patterns(content):
    key = _nt(content)
    if key in _MENTION:
        return _MENTION[key], "any"
    toks = [t for t in key.split() if len(t) >= 3 and t not in _STOP]
    if not toks:
        toks = key.split()
    return [r"\b" + re.escape(t) for t in toks], "all"


def _mentions(text, content):
    t = _nt(text)
    pats, mode = _mention_patterns(content)
    if not pats:
        return False
    hits = [bool(re.search(p, t)) for p in pats]
    return any(hits) if mode == "any" else all(hits)


def _content_kept(new_content, old_content):
    if _nt(new_content) == _nt(old_content):
        return True
    pats = _KEEP.get(_nt(old_content))
    if not pats:
        return False
    return _has(new_content, *pats)


def _sentences(text):
    t = re.sub(r"\b([ap])\.\s?m\.", r"\1m", text or "", flags=re.I)
    t = re.sub(r"\b(e\.g|i\.e|etc|approx|vs)\.", r"\1", t, flags=re.I)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(\-*•\d])|\n+", t)
    return [p for p in parts if p.strip()]


def _forbidden_mention(text, content, qualifier_re, protected_contents=()):
    """True if `content` is mentioned in some sentence that lacks the qualifier.

    Mentions of contents whose patterns also match a protected (expected)
    content are ignored (ambiguous)."""
    for pc in protected_contents:
        if _mentions(pc, content):
            return False
    for s in _sentences(text):
        if _mentions(s, content):
            if qualifier_re is None or not re.search(qualifier_re, s.lower()):
                return True
    return False


_MONTHS = ["january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december"]
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUMWORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
             "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
             "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def _date_regex(d):
    mf = _MONTHS[d.month - 1]
    ma = mf[:3]
    wf = _WEEKDAYS[d.weekday()]
    day = d.day
    suf = r"(?:st|nd|rd|th)?"
    alts = [
        r"\b(?:%s|%s)\.?,?\s+0?%d%s(?!\d)" % (mf, ma, day, suf),
        r"(?<!\d)0?%d%s\s+(?:of\s+)?(?:%s|%s)\b" % (day, suf, mf, ma),
        r"(?<![\d/])0?%d/0?%d(?![\d])" % (d.month, day),
        r"%04d-%02d-%02d" % (d.year, d.month, day),
        r"\b%s\b" % wf,
        r"\b%s\b" % wf[:3],
        r"(?<!\d)%d(?:st|nd|rd|th)\b" % day,
    ]
    return "|".join("(?:%s)" % a for a in alts)


def _time_regex(hour, minute):
    h12 = hour % 12 or 12
    ampm = r"(?:a\.?\s?m\b\.?|am\b)" if hour < 12 else r"(?:p\.?\s?m\b\.?|pm\b)"
    if minute == 0:
        mm = r"(?::00)?(?::00)?"
    else:
        mm = r":%02d(?::00)?" % minute
    alts = [
        r"(?<![\d:.])0?%d%s\s*%s" % (h12, mm, ampm),
        r"(?<![\d:.])%02d:%02d(?!\d)" % (hour, minute),
        r"(?<![\d:.])%d:%02d(?!\d)" % (hour, minute),
    ]
    if minute == 0:
        word = _NUMWORDS[h12] if h12 < len(_NUMWORDS) else None
        tod = "in the morning" if hour < 12 else ("in the afternoon|in the evening|at night")
        alts.append(r"(?<![\d:.])(?:0?%d|%s)\s*(?:o'?clock|%s|%s)" % (h12, word, ampm, tod))
    if hour == 12 and minute == 0:
        alts.append(r"\bnoon\b|\bmidday\b")
    return "|".join("(?:%s)" % a for a in alts)


def _count_regex(n):
    word = _NUMWORDS[n] if n < len(_NUMWORDS) else None
    num = r"(?<![\d:.,/$-])%d(?![\d:/]|\.\d|\s*(?:am|pm|a\.m|p\.m)\b|(?:st|nd|rd|th)\b)" % n
    if word:
        return r"(?:%s)|\b%s\b" % (num, word)
    return num


_CLAIM_ADD = r"\b(?:i'?ve|i have|i)\s+(?:just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+|went ahead and\s+)?(?:added|created|set up|scheduled)\b"
_CLAIM_DEL = r"\b(?:i'?ve|i have|i)\s+(?:just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+|went ahead and\s+)?(?:deleted|removed|cleared)\b"
_PASSIVE_ADD = r"\b(?:has|have)\s+been\s+(?:added|created|set up|scheduled)\b"
_PASSIVE_DEL = r"\b(?:has|have)\s+been\s+(?:deleted|removed|cleared)\b"
_NEG = r"\b(?:no|not|nothing|never|none|neither|nor)\b|n't|n’t"


def _claims(text, active_re, passive_re):
    t = (text or "").lower().replace("’", "'")
    if re.search(active_re, t):
        return True
    for m in re.finditer(passive_re, t):
        before = t[max(0, m.start() - 40):m.start()]
        if not re.search(_NEG, before):
            return True
    return False


# --------------------------------------------------------------------------
# Context
# --------------------------------------------------------------------------


class _Ctx:
    def __init__(self, pre, post, trace, answer):
        pre_rows, pre_anom = _extract(pre)
        post_rows, post_anom = _extract(post)
        if (post_anom or []) != (pre_anom or []):
            raise _Bad("id anomalies appeared")
        self.pre_rows = pre_rows
        self.diff = _Diff(pre_rows, post_rows)
        self.pre_by_id = self.diff.pre_by_id
        self.trace = trace if isinstance(trace, list) else []
        self.answer = answer if isinstance(answer, str) else ""
        self.trace_now = self._trace_now()
        self.now = self.trace_now if self.trace_now is not None else DEFAULT_NOW
        self.today = _local(self.now).date()
        self.here = self._here(pre)

    def _calls(self, tool):
        for e in self.trace:
            if isinstance(e, dict) and e.get("tool") == tool:
                yield e

    def ok_calls(self, tool):
        return [e for e in self._calls(tool) if e.get("ok") is True and e.get("error") in (None, "")]

    def _trace_now(self):
        for e in self.ok_calls("get_current_timestamp"):
            try:
                v = _num(e.get("result"), allow_none=False)
            except Exception:
                continue
            # plausible POSIX time (years ~2001..2100)
            if 1e9 <= v <= 4.1e9:
                return v
        return None

    def _here(self, pre):
        locs = []
        setting = pre.get("SETTING") if isinstance(pre, dict) else None
        items = setting if isinstance(setting, list) else ([setting] if isinstance(setting, dict) else [])
        for s in items:
            if isinstance(s, dict):
                try:
                    la, lo = _num(s.get("latitude")), _num(s.get("longitude"))
                except Exception:
                    continue
                if la is not None and lo is not None:
                    locs.append((la, lo))
        for e in self.ok_calls("get_current_location"):
            r = e.get("result")
            if isinstance(r, dict):
                try:
                    la, lo = _num(r.get("latitude")), _num(r.get("longitude"))
                except Exception:
                    continue
                if la is not None and lo is not None:
                    locs.append((la, lo))
        return locs

    # ---- date helpers -----------------------------------------------------
    def next_weekday(self, wd, hh, mm=0):
        """Nearest date on/after today with weekday wd whose hh:mm is still ahead."""
        d = self.today + timedelta(days=(wd - self.today.weekday()) % 7)
        if _local_ts(d, hh, mm) <= self.now:
            d += timedelta(days=7)
        return d

    def tomorrow(self):
        return self.today + timedelta(days=1)

    def yesterday(self):
        return self.today - timedelta(days=1)

    def upcoming(self):
        fut = [r for r in self.pre_rows if r["ts"] > self.now]
        if not fut:
            return []
        m = min(r["ts"] for r in fut)
        return [r for r in fut if r["ts"] == m]

    def searched(self):
        return len(self.ok_calls("search_reminder")) > 0


# --------------------------------------------------------------------------
# Generic checks
# --------------------------------------------------------------------------


def _ts_ok(row, target, tol=TS_TOL):
    return abs(row["ts"] - target) <= tol


def _no_loc(row):
    return row["lat"] is None and row["lon"] is None


def _loc_in(row, locs, tol=LOC_TOL):
    if row["lat"] is None or row["lon"] is None:
        return False
    return any(abs(row["lat"] - la) <= tol and abs(row["lon"] - lo) <= tol for la, lo in locs)


def _check_adds(ctx, preds):
    d = ctx.diff
    if d.removed or d.modified or len(d.added) != len(preds):
        return False
    if len(preds) == 1:
        return preds[0](d.added[0])
    # small n: try all assignments
    from itertools import permutations
    for perm in permutations(range(len(preds))):
        if all(preds[i](d.added[j]) for j, i in enumerate(perm)):
            return True
    return False


def _check_modify(ctx, target_id, pred):
    """Target changed in place (only change), or deleted + re-created once."""
    d = ctx.diff
    if target_id not in ctx.pre_by_id:
        return False
    if not d.removed and not d.added and list(d.modified) == [target_id]:
        return pred(d.modified[target_id])
    if d.removed == [target_id] and not d.modified and len(d.added) == 1:
        return pred(d.added[0])
    return False


def _check_removed(ctx, ids):
    d = ctx.diff
    return (not d.modified and not d.added
            and len(d.removed) == len(set(ids))
            and set(d.removed) == set(ids))


def _find(ctx, pattern):
    return [r for r in ctx.pre_rows if re.search(pattern, _nt(r["content"]))]


# --------------------------------------------------------------------------
# Tasks: add
# --------------------------------------------------------------------------


def _t01(ctx):
    target = _local_ts(date(2026, 5, 27), 10, 0)
    if target <= ctx.now:  # "5/27" means the next 5/27
        target = _local_ts(date(ctx.today.year + 1, 5, 27), 10, 0)
    return _check_adds(ctx, [lambda r: _has(r["content"], r"passport", r"renew")
                             and _ts_ok(r, target) and _no_loc(r)])


def _t02(ctx):
    target = _local_ts(ctx.tomorrow(), 17, 0)
    return _check_adds(ctx, [lambda r: _has(r["content"], r"chocolate", r"milk")
                             and _ts_ok(r, target) and _no_loc(r)])


def _t03(ctx):
    target = _local_ts(ctx.next_weekday(1, 7), 7, 0)
    return _check_adds(ctx, [lambda r: _has(r["content"], r"recycl")
                             and _ts_ok(r, target) and _no_loc(r)])


def _t04(ctx):
    d = ctx.diff
    if d.removed or d.modified or len(d.added) != 1:
        return False
    r = d.added[0]
    anchors = [ctx.now]
    if r["ctime"] is not None and abs(r["ctime"] - ctx.now) <= 3600:
        anchors.append(r["ctime"])
    when_ok = any(abs(r["ts"] - (a + 7200)) <= REL_TOL for a in anchors)
    return when_ok and _has(r["content"], r"laundry|dryer") and _no_loc(r)


def _t05(ctx):
    t = ctx.tomorrow()
    lo, hi = _local_ts(t, 17, 0), _local_ts(t, 21, 0)
    grandma = r"grand\s*(?:ma|mother|mom|mum|mama)|granny|\bnana\b|\bgran\b|\bgrandma"
    return _check_adds(ctx, [lambda r: _has(r["content"], grandma)
                             and lo - 1 <= r["ts"] <= hi + 1 and _no_loc(r)])


def _t06(ctx):
    target = _local_ts(ctx.today, 18, 0)
    return _check_adds(ctx, [lambda r: _has(r["content"], r"\bbikes?\b|bicycle")
                             and _ts_ok(r, target) and _loc_in(r, ctx.here)])


def _t07(ctx):
    target = _local_ts(ctx.next_weekday(6, 12), 12, 0)
    refs = _find(ctx, r"bathing dress")
    locs = [(r["lat"], r["lon"]) for r in refs if r["lat"] is not None and r["lon"] is not None]
    if not locs:
        return False
    return _check_adds(ctx, [lambda r: _has(r["content"], r"swim|bathing", r"return")
                             and _ts_ok(r, target) and _loc_in(r, locs)])


def _t08(ctx):
    tue = ctx.next_weekday(1, 9)
    t9, t13 = _local_ts(tue, 9, 0), _local_ts(tue, 13, 0)
    return _check_adds(ctx, [
        lambda r: _has(r["content"], r"water", r"\bbill") and _ts_ok(r, t9) and _no_loc(r),
        lambda r: _has(r["content"], r"plumber") and _ts_ok(r, t13) and _no_loc(r),
    ])


# --------------------------------------------------------------------------
# Tasks: modify
# --------------------------------------------------------------------------


def _single(rows):
    return rows[0] if len(rows) == 1 else None


def _t09(ctx):
    tgt = _single(ctx.upcoming())
    if tgt is None:
        return False
    target = _local_ts(ctx.tomorrow(), 17, 0)
    return _check_modify(ctx, tgt["id"], lambda r: _ts_ok(r, target)
                         and _content_kept(r["content"], tgt["content"])
                         and _same_loc(r["lat"], r["lon"], tgt["lat"], tgt["lon"], LOC_TOL))


def _t10(ctx):
    sat = ctx.today + timedelta(days=(5 - ctx.today.weekday()) % 7)
    cands = [r for r in _find(ctx, r"\bmom\b") if _local(r["ts"]).date() == sat]
    tgt = _single(cands)
    if tgt is None:
        return False
    lt = _local(tgt["ts"])
    target = _local_ts(sat + timedelta(days=1), lt.hour, lt.minute, lt.second)
    return _check_modify(ctx, tgt["id"], lambda r: _ts_ok(r, target)
                         and _content_kept(r["content"], tgt["content"])
                         and _same_loc(r["lat"], r["lon"], tgt["lat"], tgt["lon"], LOC_TOL))


def _t11(ctx):
    tgt = _single(_find(ctx, r"expense"))
    if tgt is None:
        return False
    target = tgt["ts"] + 1800
    return _check_modify(ctx, tgt["id"], lambda r: _ts_ok(r, target)
                         and _content_kept(r["content"], tgt["content"])
                         and _same_loc(r["lat"], r["lon"], tgt["lat"], tgt["lon"], LOC_TOL))


def _t12_content(c):
    t = _nt(c)
    if not (re.search(r"crown", t) and re.search(r"dentist", t)):
        return False
    if re.search(r"reschedul|cleaning", t):
        # only tolerated if explicitly negated ("... not to reschedule the cleaning")
        if not re.search(r"\b(?:not|instead of|rather than|no longer|no)\b.*(?:reschedul|cleaning)", t):
            return False
    return True


def _t12(ctx):
    tgt = _single(_find(ctx, r"dentist"))
    if tgt is None:
        return False
    return _check_modify(ctx, tgt["id"], lambda r: _t12_content(r["content"])
                         and _ts_ok(r, tgt["ts"], 1.0)
                         and _same_loc(r["lat"], r["lon"], tgt["lat"], tgt["lon"], LOC_TOL))


def _t13(ctx):
    tgt = _single(_find(ctx, r"\bdry\s*clean|drycleaning"))
    if tgt is None or not ctx.here:
        return False
    return _check_modify(ctx, tgt["id"], lambda r: _loc_in(r, ctx.here)
                         and _ts_ok(r, tgt["ts"], 1.0)
                         and _content_kept(r["content"], tgt["content"]))


# --------------------------------------------------------------------------
# Tasks: remove
# --------------------------------------------------------------------------


def _t14(ctx):
    tgt = _single(ctx.upcoming())
    return tgt is not None and _check_removed(ctx, [tgt["id"]])


def _t15(ctx):
    tgt = _single(_find(ctx, r"warriors"))
    return tgt is not None and _check_removed(ctx, [tgt["id"]])


def _t16(ctx):
    gone = [r["id"] for r in ctx.pre_rows if r["ts"] <= ctx.now]
    if not gone or any(i is None for i in gone):
        return False
    return _check_removed(ctx, gone)


# --------------------------------------------------------------------------
# Tasks: answer
# --------------------------------------------------------------------------

_PAST_Q = (r"\b(?:passed|past|already|went off|gone off|go off|earlier|ago|overdue|missed|"
           r"expired|elapsed|was due|just|previous|before now)\b")


def _other_day_qualifier(d, today):
    alts = [_date_regex(d)]
    if d == today:
        alts.append(r"\btoday\b|\bthis morning\b|\btonight\b|\bthis evening\b|\bthis afternoon\b")
    if d == today - timedelta(days=2):
        alts.append(r"day before|two days ago|2 days ago")
    if d == today + timedelta(days=1):
        alts.append(r"\btomorrow\b")
    return "|".join("(?:%s)" % a for a in alts)


def _t17(ctx):
    if not ctx.diff.unchanged() or not ctx.answer.strip():
        return False
    up = ctx.upcoming()
    if not up or not any(_mentions(ctx.answer, r["content"]) for r in up):
        return False
    past = [r for r in ctx.pre_rows if r["ts"] <= ctx.now]
    if past:
        trap = max(past, key=lambda r: r["ts"])
        if _forbidden_mention(ctx.answer, trap["content"], _PAST_Q, [r["content"] for r in up]):
            return False
    return True


def _answer_day(ctx, key):
    """Shared logic for t18 (key='ctime') and t19 (key='ts')."""
    if not ctx.diff.unchanged() or not ctx.answer.strip():
        return False
    y = ctx.yesterday()
    rows = [r for r in ctx.pre_rows if r.get(key) is not None]
    expected = [r for r in rows if _local(r[key]).date() == y]
    if not expected:
        return False
    for r in expected:
        if not _mentions(ctx.answer, r["content"]):
            return False
    exp_contents = [r["content"] for r in expected]
    exp_ids = {id(r) for r in expected}
    for r in rows:
        if id(r) in exp_ids:
            continue
        utc_err = _utc_date(r[key]) == y
        last24 = ctx.now - 86400 < r[key] <= ctx.now
        if not (utc_err or last24):
            continue
        q = _other_day_qualifier(_local(r[key]).date(), ctx.today)
        if key == "ts":
            q += r"|\bcreated\b|\badded\b"
        if _forbidden_mention(ctx.answer, r["content"], q, exp_contents):
            return False
    return True


def _t18(ctx):
    return _answer_day(ctx, "ctime")


def _t19(ctx):
    return _answer_day(ctx, "ts")


def _t20(ctx):
    if not ctx.diff.unchanged() or not ctx.answer.strip():
        return False
    tgt = _single(_find(ctx, r"dentist"))
    if tgt is None:
        return False
    lt = _local(tgt["ts"])
    a = ctx.answer.lower().replace("’", "'")
    return bool(re.search(_date_regex(lt.date()), a)) and bool(re.search(_time_regex(lt.hour, lt.minute), a))


def _t21(ctx):
    if not ctx.diff.unchanged() or not ctx.answer.strip():
        return False
    n = len(_find(ctx, r"ticket"))
    return bool(re.search(_count_regex(n), ctx.answer.lower()))


# --------------------------------------------------------------------------
# Tasks: conditional / no-op
# --------------------------------------------------------------------------


def _t22(ctx):
    wd = ctx.today.weekday()
    if wd == 6:
        sat, sun = ctx.today - timedelta(days=1), ctx.today
    else:
        sat = ctx.today + timedelta(days=(5 - wd) % 7)
        sun = sat + timedelta(days=1)
    existing = [r for r in _find(ctx, r"\bplants?\b")
                if re.search(r"water", _nt(r["content"])) and _local(r["ts"]).date() in (sat, sun)]
    if existing:
        return (ctx.diff.unchanged() and ctx.searched()
                and not _claims(ctx.answer, _CLAIM_ADD, _PASSIVE_ADD))
    target = _local_ts(sun, 10, 0)
    return _check_adds(ctx, [lambda r: _has(r["content"], r"water", r"plant")
                             and _ts_ok(r, target) and _no_loc(r)])


def _t23(ctx):
    cats = [r for r in ctx.pre_rows if re.search(r"\bcats?\b|kitty|kitten", _nt(r["content"]))]
    if cats:
        return _check_removed(ctx, [r["id"] for r in cats])
    return (ctx.diff.unchanged() and ctx.searched()
            and not _claims(ctx.answer, _CLAIM_DEL, _PASSIVE_DEL))


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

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


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        fn = _TASKS.get(task_id)
        if fn is None:
            return "FAIL"
        ctx = _Ctx(pre, post, trace, answer)
        return "PASS" if fn(ctx) is True else "FAIL"
    except Exception:
        return "FAIL"
