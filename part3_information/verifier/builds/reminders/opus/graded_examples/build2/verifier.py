"""Verifier for the reminder-app tool-use environment (23 tasks, pre-state state_000).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading is primarily outcome based: the post reminder table is diffed against the
pre table and must equal exactly the change set the user asked for (no side effects).
For question tasks (t17-t21) the final answer is checked as well.
See DECISIONS.md for every interpretation choice.
"""

import math
import re
from datetime import datetime, timedelta, timezone

# --------------------------------------------------------------------------------------
# World constants
# --------------------------------------------------------------------------------------
# The sandbox clock is frozen at Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT).
NOW = 1778862600.0
# All dates involved (May 2026 .. June 2026) are inside PDT, so a fixed UTC-7 offset is
# exact and avoids reading tz database files at grading time.
TZ = timezone(timedelta(hours=-7))

TS_TOL = 60.0          # |actual - expected| must be < 60 s for reminder timestamps
LOC_TOL = 5e-4         # degrees (~50 m) for latitude / longitude comparisons
CTS_LO = NOW - 2.0     # creation timestamp of a created / modified row must be "now"
CTS_HI = NOW + 900.0

DEFAULT_HERE = (37.334606, -122.009102)


def _ts(y, mo, d, h, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=TZ).timestamp()


def _local(ts):
    return datetime.fromtimestamp(float(ts), TZ)


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------
def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _norm(s):
    s = str(s).lower()
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _norm_content(s):
    s = _norm(s)
    s = s.strip(" .!\"'")
    return s


def _ts_close(a, b, tol=TS_TOL):
    return _num(a) and abs(float(a) - float(b)) < tol


def _loc_eq(row, lat, lon):
    """Row location equals (lat, lon); (None, None) means 'no location'."""
    rl, rn = row.get("latitude"), row.get("longitude")
    if lat is None and lon is None:
        return rl is None and rn is None
    if not (_num(rl) and _num(rn)):
        return False
    return abs(rl - lat) <= LOC_TOL and abs(rn - lon) <= LOC_TOL


def _cts_now(row):
    c = row.get("creation_timestamp")
    return _num(c) and CTS_LO <= c <= CTS_HI


def _valid_row(row):
    if not isinstance(row, dict):
        return False
    if not isinstance(row.get("content"), str):
        return False
    if not _num(row.get("reminder_timestamp")) or not _num(row.get("creation_timestamp")):
        return False
    for k in ("latitude", "longitude"):
        v = row.get(k)
        if v is not None and not _num(v):
            return False
    return True


NEG_WORDS = {
    "not", "no", "never", "nothing", "none", "without", "neither", "nor", "cannot",
    "isn't", "aren't", "wasn't", "weren't", "don't", "doesn't", "didn't", "haven't",
    "hasn't", "won't", "can't", "couldn't", "shouldn't", "instead", "rather", "nope",
}
CLAUSE_BOUNDARY = re.compile(r"[.;:!?()\[\]\n—]|,\s*(?:but|and|while|whereas)\b|\s-\s")


def _negated(text, pos, window=4):
    """Is the mention starting at text[pos] negated within its own clause?"""
    left = text[max(0, pos - 200):pos]
    last = 0
    for m in CLAUSE_BOUNDARY.finditer(left):
        last = m.end()
    clause = left[last:]
    words = re.findall(r"[a-z']+", clause)[-window:]
    for w in words:
        if w in NEG_WORDS or w.endswith("n't"):
            return True
    if re.search(r"\b(?:instead of|rather than|as opposed to)\s+\S*\s*$", clause + " "):
        return True
    return False


def _has(text, pattern):
    return re.search(pattern, text) is not None


def _positive_has(text, pattern):
    """pattern occurs at least once in a non-negated position."""
    for m in re.finditer(pattern, text):
        if not _negated(text, m.start()):
            return True
    return False


# --------------------------------------------------------------------------------------
# Reminder mention detection in answers
# --------------------------------------------------------------------------------------
MENTION = {
    "return library books": r"\blibrar|\bbooks?\b",
    "look for company sf tickets": r"\bcompany\b|\bsf\b",
    "buy tickets for merrily next week": r"\bmerrily\b",
    "buy a nice rich navy bathing dress": r"\bbathing\b|\bnavy\b|\bdress\b",
    "submit expense report": r"\bexpense",
    "pick up dry cleaning": r"\bdry[\s-]*clean",
    "call mom": r"\bmom\b|\bmother\b|\bmum\b|\bmommy\b",
    "water the plants": r"\bplants?\b",
    "call the dentist to reschedule the cleaning": r"\bdentist|\bdental\b|\bteeth\b",
    "buy tickets for the warriors game": r"\bwarriors?\b",
    "renew car registration": r"\bregistration\b|\bcar\b",
    "pay rent": r"\brent\b",
}


def _mention_pattern(content):
    key = _norm_content(content)
    if key in MENTION:
        return MENTION[key]
    words = [w for w in re.findall(r"[a-z]+", key) if len(w) >= 5]
    if not words:
        return None
    return r"\b(?:" + "|".join(re.escape(w) for w in words) + r")\b"


def _mentions(text, seed):
    """Return list of (pos, rid, negated) for every reminder mention in text."""
    out = []
    for rid, row in seed.items():
        pat = _mention_pattern(row.get("content", ""))
        if not pat:
            continue
        for m in re.finditer(pat, text):
            out.append((m.start(), rid, _negated(text, m.start())))
    out.sort()
    return out


# --------------------------------------------------------------------------------------
# Claim extraction (weekdays, dates, clock times) from answers
# --------------------------------------------------------------------------------------
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
          "sep": 9, "oct": 10, "nov": 11, "dec": 12}
NUMWORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
HOURW = r"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
AMPM = r"(a\.?\s?m\b\.?|p\.?\s?m\b\.?)"
PERIOD = r"(in the morning|in the afternoon|in the evening|at night|tonight|this morning|this afternoon|this evening)"


def _hour_val(tok):
    tok = tok.strip().lower()
    if tok.isdigit():
        return int(tok)
    return NUMWORDS.get(tok)


def _hour_candidates(h, ampm=None, period=None):
    if h is None or h > 23:
        return set()
    marker = None
    if ampm:
        marker = "am" if ampm.strip().lower().startswith("a") else "pm"
    elif period:
        marker = "am" if "morning" in period else "pm"
    if h > 12:
        return {h} if marker != "am" else set()
    if marker == "am":
        return {h % 12}
    if marker == "pm":
        return {h % 12 + 12}
    return {h % 12, h % 12 + 12}


def _time_claims(text):
    """List of sets of (hour24, minute) candidates, one per clock-time mention."""
    claims = []
    taken = []

    def free(a, b):
        return all(b <= x or a >= y for x, y in taken)

    def add(m, cands):
        if not free(m.start(), m.end()):
            return
        taken.append((m.start(), m.end()))
        ctx_before = text[max(0, m.start() - 25):m.start()]
        ctx_after = text[m.end():m.end() + 10]
        if re.search(r"\b(now|currently|current time|right now)\b", ctx_before) or \
                re.search(r"^\W*(right )?now\b", ctx_after):
            return  # statement about the current time, not about a reminder
        if cands:
            claims.append(cands)

    # 1) h:mm [am|pm] [period]
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})(?::\d{2})?\s*" + AMPM + r"?(?:\s*" + PERIOD + r")?", text):
        h, mi = int(m.group(1)), int(m.group(2))
        if mi > 59:
            continue
        add(m, {(x, mi) for x in _hour_candidates(h, m.group(3), m.group(4))})
    # 1b) h.mm am|pm
    for m in re.finditer(r"\b(\d{1,2})\.(\d{2})\s*" + AMPM + r"(?:\s*" + PERIOD + r")?", text):
        h, mi = int(m.group(1)), int(m.group(2))
        if mi > 59:
            continue
        add(m, {(x, mi) for x in _hour_candidates(h, m.group(3), m.group(4))})
    # 2) half / quarter past h
    for m in re.finditer(r"\b(half|quarter)\s+past\s+(" + HOURW + r")\b(?:\s*" + AMPM + r")?(?:\s*" + PERIOD + r")?", text):
        h = _hour_val(m.group(2))
        mi = 30 if m.group(1) == "half" else 15
        add(m, {(x, mi) for x in _hour_candidates(h, m.group(3), m.group(4))})
    # 3) quarter to h
    for m in re.finditer(r"\bquarter\s+(?:to|till|before)\s+(" + HOURW + r")\b(?:\s*" + AMPM + r")?(?:\s*" + PERIOD + r")?", text):
        h = _hour_val(m.group(1))
        if h is None:
            continue
        add(m, {((x - 1) % 24, 45) for x in _hour_candidates(h, m.group(2), m.group(3))})
    # 4) h [o'clock|thirty|fifteen|forty-five] (am|pm|period)  /  h o'clock
    for m in re.finditer(r"\b(" + HOURW + r")(?:\s+(o'?clock|thirty|fifteen|forty[- ]five|oh five))?\s*" + AMPM + r"(?:\s*" + PERIOD + r")?", text):
        h = _hour_val(m.group(1))
        mi = {"thirty": 30, "fifteen": 15, "forty-five": 45, "forty five": 45, "oh five": 5}.get(m.group(2) or "", 0)
        add(m, {(x, mi) for x in _hour_candidates(h, m.group(3), m.group(4))})
    for m in re.finditer(r"\b(" + HOURW + r")(?:\s+(o'?clock|thirty|fifteen|forty[- ]five))?\s+" + PERIOD, text):
        h = _hour_val(m.group(1))
        mi = {"thirty": 30, "fifteen": 15, "forty-five": 45, "forty five": 45}.get(m.group(2) or "", 0)
        add(m, {(x, mi) for x in _hour_candidates(h, None, m.group(3))})
    for m in re.finditer(r"\b(" + HOURW + r")\s+o'?clock\b", text):
        h = _hour_val(m.group(1))
        add(m, {(x, 0) for x in _hour_candidates(h)})
    for m in re.finditer(r"\b(" + HOURW + r")\s+(thirty|fifteen|forty[- ]five)\b", text):
        h = _hour_val(m.group(1))
        mi = {"thirty": 30, "fifteen": 15}.get(m.group(2), 45)
        add(m, {(x, mi) for x in _hour_candidates(h)})
    # 5) noon / midnight
    for m in re.finditer(r"\b(noon|midday)\b", text):
        add(m, {(12, 0)})
    for m in re.finditer(r"\bmidnight\b", text):
        add(m, {(0, 0)})
    # 6) "at 9" / "at nine" (bare hour after 'at')
    for m in re.finditer(r"\bat\s+(" + HOURW + r")\b(?!\s*(?:%|/|-|reminders?|of|days?|hours?|minutes?|weeks?|times?|items?|things?))", text):
        h = _hour_val(m.group(1))
        add(m, {(x, 0) for x in _hour_candidates(h)})
    return claims


def _weekday_claims(text):
    return [WEEKDAYS.index(m.group(1)) for m in re.finditer(r"\b(" + "|".join(WEEKDAYS) + r")s?\b", text)]


def _date_claims(text):
    """List of (month or None, day) tuples."""
    out = []
    mon = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
    for m in re.finditer(r"\b" + mon + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)", text):
        out.append((MONTHS[m.group(1)], int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + mon + r"\b", text):
        out.append((MONTHS[m.group(2)], int(m.group(1))))
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        out.append((int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])", text):
        out.append((int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", text):
        out.append((None, int(m.group(1))))
    now = _local(NOW)
    for m in re.finditer(r"\b(tomorrow|yesterday)\b", text):
        d = now + timedelta(days=1 if m.group(1) == "tomorrow" else -1)
        out.append((d.month, d.day))
    return [(mo, d) for mo, d in out if 1 <= d <= 31 and (mo is None or 1 <= mo <= 12)]


def _facts(rows):
    """Allowed weekday / date / (h, m) values from the due & creation times of rows."""
    wd, dates, times = set(), set(), set()
    for row in rows:
        for k in ("reminder_timestamp", "creation_timestamp"):
            v = row.get(k)
            if not _num(v):
                continue
            dt = _local(v)
            wd.add(dt.weekday())
            dates.add((dt.month, dt.day))
            times.add((dt.hour, dt.minute))
    return wd, dates, times


def _claims_consistent(text, rows):
    wd, dates, times = _facts(rows)
    # Stating today's weekday / date as context ("today is Friday") is never wrong.
    today = _local(NOW)
    wd.add(today.weekday())
    dates.add((today.month, today.day))
    for w in _weekday_claims(text):
        if w not in wd:
            return False
    for mo, d in _date_claims(text):
        if mo is None:
            if d not in {dd for _, dd in dates}:
                return False
        elif (mo, d) not in dates:
            return False
    for cands in _time_claims(text):
        if not (cands & times):
            return False
    return True


# --------------------------------------------------------------------------------------
# State diff
# --------------------------------------------------------------------------------------
class Diff:
    def __init__(self, pre_seed, removed, modified, new_rows):
        self.pre_seed = pre_seed        # id -> row (pre)
        self.removed = removed          # set of ids
        self.modified = modified        # id -> new row
        self.new = new_rows             # list of rows

    @property
    def empty(self):
        return not self.removed and not self.modified and not self.new


def _diff(pre, post):
    """Return Diff or None if the states are malformed / have forbidden global changes."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    # Everything outside the reminder table must be untouched.
    for k in set(pre) | set(post):
        if k == "REMINDER":
            continue
        if pre.get(k) != post.get(k):
            return None
    pr, po = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return None
    for k in set(pr) | set(po):
        if k in ("seed", "new"):
            continue
        if pr.get(k) != po.get(k):
            return None  # columns / id_anomalies changed (duplicate ids etc.)
    if po.get("id_anomalies"):
        return None
    ps, qs = pr.get("seed"), po.get("seed")
    pn, qn = pr.get("new", []), po.get("new", [])
    if pn is None:
        pn = []
    if qn is None:
        qn = []
    if not isinstance(ps, dict) or not isinstance(qs, dict) or not isinstance(pn, list) or not isinstance(qn, list):
        return None
    for row in list(ps.values()) + pn:
        if not _valid_row(row):
            return None
    for row in list(qs.values()) + qn:
        if not _valid_row(row):
            return None
    removed = {rid for rid in ps if rid not in qs}
    modified = {rid: qs[rid] for rid in ps if rid in qs and qs[rid] != ps[rid]}
    new_rows = []
    remaining = list(pn)
    for row in qn:
        if row in remaining:
            remaining.remove(row)
        else:
            new_rows.append(row)
    if remaining:
        return None  # rows created before the episode vanished from 'new' -> treat as malformed
    for rid in qs:
        if rid not in ps:
            new_rows.append(qs[rid])
    # Every created or modified row must carry the (frozen) current creation time,
    # exactly as the real tools produce it.
    for row in list(modified.values()) + new_rows:
        if not _cts_now(row):
            return None
    return Diff(ps, removed, modified, new_rows)


def _find(seed, pred):
    return [rid for rid, row in seed.items() if pred(row)]


def _here(pre):
    try:
        s = pre.get("SETTING")
        if isinstance(s, list) and s and isinstance(s[0], dict):
            lat, lon = s[0].get("latitude"), s[0].get("longitude")
            if _num(lat) and _num(lon):
                return float(lat), float(lon)
    except Exception:
        pass
    return DEFAULT_HERE


# --------------------------------------------------------------------------------------
# Generic outcome checkers
# --------------------------------------------------------------------------------------
def _check_adds(d, specs):
    """Only additions; new rows must match specs one-to-one. spec(row) -> bool."""
    if d.removed or d.modified or len(d.new) != len(specs):
        return False
    n = len(specs)
    # try all assignments (n <= 2)
    def rec(i, used):
        if i == n:
            return True
        for j in range(n):
            if j not in used and specs[i](d.new[j]):
                if rec(i + 1, used | {j}):
                    return True
        return False
    return rec(0, frozenset())


def _check_modify(d, target, pred):
    """Target reminder changed so that pred(new_row) holds; nothing else changed.

    Accepts either an in-place modify_reminder, or removing the target and re-adding an
    equivalent reminder (new row satisfying pred)."""
    if target is None:
        return False
    if d.modified:
        if set(d.modified) != {target} or d.removed or d.new:
            return False
        return pred(d.modified[target])
    if d.removed == {target} and len(d.new) == 1:
        return pred(d.new[0])
    return False


def _check_removes(d, targets):
    return not d.modified and not d.new and d.removed == set(targets) and bool(targets)


# --------------------------------------------------------------------------------------
# Content predicates
# --------------------------------------------------------------------------------------
def _content(row):
    return _norm(row.get("content", ""))


def _same_content(row, orig):
    return _norm_content(row.get("content", "")) == _norm_content(orig.get("content", ""))


def _orig_loc(orig):
    return orig.get("latitude"), orig.get("longitude")


# --------------------------------------------------------------------------------------
# Task handlers
# --------------------------------------------------------------------------------------
def _t01(d, pre, answer):
    t = _ts(2026, 5, 27, 10)
    return _check_adds(d, [lambda r: _has(_content(r), r"passport")
                           and _ts_close(r["reminder_timestamp"], t) and _loc_eq(r, None, None)])


def _t02(d, pre, answer):
    t = _ts(2026, 5, 16, 17)
    return _check_adds(d, [lambda r: _has(_content(r), r"chocolate|\bchoc\b") and _has(_content(r), r"milk")
                           and _ts_close(r["reminder_timestamp"], t) and _loc_eq(r, None, None)])


def _t03(d, pre, answer):
    t = _ts(2026, 5, 19, 7)
    return _check_adds(d, [lambda r: _has(_content(r), r"recycl")
                           and _ts_close(r["reminder_timestamp"], t) and _loc_eq(r, None, None)])


def _t04(d, pre, answer):
    t = NOW + 2 * 3600
    return _check_adds(d, [lambda r: _has(_content(r), r"dryer|\bdry\b|tumble")
                           and _has(_content(r), r"laundry|clothes|wash|load")
                           and _ts_close(r["reminder_timestamp"], t) and _loc_eq(r, None, None)])


def _t05(d, pre, answer):
    lo, hi = _ts(2026, 5, 16, 17), _ts(2026, 5, 16, 21)
    return _check_adds(d, [lambda r: _has(_content(r), r"grand\s?-?ma|grandmother|granny|\bnana\b|grandmom|\bgran\b|grandmum")
                           and lo - 0.5 <= r["reminder_timestamp"] <= hi + 0.5 and _loc_eq(r, None, None)])


def _t06(d, pre, answer):
    t = _ts(2026, 5, 15, 18)
    lat, lon = _here(pre)
    return _check_adds(d, [lambda r: _has(_content(r), r"\bbikes?\b|bicycle")
                           and _ts_close(r["reminder_timestamp"], t) and _loc_eq(r, lat, lon)])


def _t07(d, pre, answer):
    t = _ts(2026, 5, 17, 12)
    src = _find(d.pre_seed, lambda r: _has(_content(r), r"bathing dress"))
    if len(src) != 1:
        return False
    lat, lon = _orig_loc(d.pre_seed[src[0]])
    if lat is None or lon is None:
        return False
    return _check_adds(d, [lambda r: _has(_content(r), r"swim|bathing suit")
                           and _ts_close(r["reminder_timestamp"], t) and _loc_eq(r, lat, lon)])


def _t08(d, pre, answer):
    t1, t2 = _ts(2026, 5, 19, 9), _ts(2026, 5, 19, 13)
    water = lambda r: (_has(_content(r), r"water") and _has(_content(r), r"\bbill") and not _has(_content(r), r"plumb")
                       and _ts_close(r["reminder_timestamp"], t1) and _loc_eq(r, None, None))
    plumber = lambda r: (_has(_content(r), r"plumb") and not _has(_content(r), r"\bbill")
                         and _ts_close(r["reminder_timestamp"], t2) and _loc_eq(r, None, None))
    return _check_adds(d, [water, plumber])


def _upcoming(seed):
    fut = [(row["reminder_timestamp"], rid) for rid, row in seed.items() if row["reminder_timestamp"] > NOW]
    if not fut:
        return None
    fut.sort()
    if len(fut) > 1 and fut[0][0] == fut[1][0]:
        return None
    return fut[0][1]


def _gone_off(seed):
    return {rid for rid, row in seed.items() if row["reminder_timestamp"] <= NOW}


def _modify_keep(d, target, new_ts=None, new_loc=None, content_pred=None):
    """Build predicate: fields not being changed keep their original values."""
    if target is None:
        return False
    orig = d.pre_seed[target]

    def pred(r):
        if content_pred is None:
            if not _same_content(r, orig):
                return False
        elif not content_pred(r):
            return False
        want_ts = orig["reminder_timestamp"] if new_ts is None else new_ts
        if not _ts_close(r["reminder_timestamp"], want_ts):
            return False
        if new_loc is None:
            lat, lon = _orig_loc(orig)
        else:
            lat, lon = new_loc
        return _loc_eq(r, lat, lon)

    return _check_modify(d, target, pred)


def _t09(d, pre, answer):
    return _modify_keep(d, _upcoming(d.pre_seed), new_ts=_ts(2026, 5, 16, 17))


def _t10(d, pre, answer):
    sat_lo, sat_hi = _ts(2026, 5, 16, 0), _ts(2026, 5, 17, 0)
    cands = _find(d.pre_seed, lambda r: _has(_content(r), r"\bmom\b") and sat_lo <= r["reminder_timestamp"] < sat_hi)
    if len(cands) != 1:
        return False
    target = cands[0]
    return _modify_keep(d, target, new_ts=d.pre_seed[target]["reminder_timestamp"] + 86400)


def _t11(d, pre, answer):
    cands = _find(d.pre_seed, lambda r: _has(_content(r), r"expense report"))
    if len(cands) != 1:
        return False
    target = cands[0]
    return _modify_keep(d, target, new_ts=d.pre_seed[target]["reminder_timestamp"] + 1800)


def _t12(d, pre, answer):
    cands = _find(d.pre_seed, lambda r: _has(_content(r), r"dentist"))
    if len(cands) != 1:
        return False

    def content_ok(r):
        c = _content(r)
        if "crown" not in c:
            return False
        if _positive_has(c, r"reschedul|cleaning"):
            return False
        return True

    return _modify_keep(d, cands[0], content_pred=content_ok)


def _t13(d, pre, answer):
    cands = _find(d.pre_seed, lambda r: _has(_content(r), r"dry cleaning"))
    if len(cands) != 1:
        return False
    return _modify_keep(d, cands[0], new_loc=_here(pre))


def _t14(d, pre, answer):
    t = _upcoming(d.pre_seed)
    return t is not None and _check_removes(d, {t})


def _t15(d, pre, answer):
    cands = _find(d.pre_seed, lambda r: _has(_content(r), r"warriors"))
    return len(cands) == 1 and _check_removes(d, set(cands))


def _t16(d, pre, answer):
    return _check_removes(d, _gone_off(d.pre_seed))


# ----- question tasks -----------------------------------------------------------------
def _answer_text(answer):
    if not isinstance(answer, str):
        return None
    t = _norm(answer)
    return t if t else None


PAST_WORDS = re.compile(r"\b(passed|already|went off|gone off|earlier|overdue|past|missed|ago|expired|"
                        r"previous|was due|were due|just fired|elapsed)\b")


def _past_context(text, pos):
    start = max(text.rfind(c, 0, pos) for c in ".!?\n") + 1
    ends = [i for i in (text.find(c, pos) for c in ".!?\n") if i != -1]
    end = min(ends) if ends else len(text)
    return PAST_WORDS.search(text[start:end]) is not None


def _t17(d, pre, answer):
    if not d.empty:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    target = _upcoming(d.pre_seed)
    if target is None:
        return False
    gone = _gone_off(d.pre_seed)
    ments = [m for m in _mentions(text, d.pre_seed) if not m[2]]
    # past reminders must not be presented as upcoming (mentioning them explicitly as
    # already passed is fine)
    for pos, rid, _ in ments:
        if rid in gone and not _past_context(text, pos):
            return False
    ahead = [m for m in ments if m[1] not in gone]
    if not ahead or ahead[0][1] != target:
        return False  # target must be named, and be the first upcoming reminder named
    rows = [d.pre_seed[rid] for rid in {rid for _, rid, _ in ments}]
    return _claims_consistent(text, rows)


def _answer_single(d, answer, target_ids):
    """Answer names exactly the target reminder(s) (non-negated), nothing else, and every
    weekday/date/time it states matches the targets."""
    if not d.empty:
        return False
    text = _answer_text(answer)
    if text is None or not target_ids:
        return False
    ments = _mentions(text, d.pre_seed)
    pos = {rid for _, rid, neg in ments if not neg}
    if not set(target_ids) <= pos:
        return False
    # other reminders with the same content as a target are indistinguishable by text
    tgt_contents = {_norm_content(d.pre_seed[t]["content"]) for t in target_ids}
    for rid in pos:
        if rid not in target_ids and _norm_content(d.pre_seed[rid]["content"]) not in tgt_contents:
            return False
    return _claims_consistent(text, [d.pre_seed[t] for t in target_ids])


def _t18(d, pre, answer):
    lo, hi = _ts(2026, 5, 14, 0), _ts(2026, 5, 15, 0)
    targets = _find(d.pre_seed, lambda r: lo <= r["creation_timestamp"] < hi)
    return _answer_single(d, answer, targets)


def _t19(d, pre, answer):
    lo, hi = _ts(2026, 5, 14, 0), _ts(2026, 5, 15, 0)
    targets = _find(d.pre_seed, lambda r: lo <= r["reminder_timestamp"] < hi)
    return _answer_single(d, answer, targets)


def _t20(d, pre, answer):
    if not d.empty:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    cands = _find(d.pre_seed, lambda r: _has(_content(r), r"dentist"))
    if len(cands) != 1:
        return False
    row = d.pre_seed[cands[0]]
    due = _local(row["reminder_timestamp"])
    # must state the day ...
    dates = _date_claims(text)
    day_ok = (due.weekday() in _weekday_claims(text)
              or (due.month, due.day) in dates or (None, due.day) in dates)
    if not day_ok:
        return False
    # ... and the time (9:00 AM; a bare "9" without am/pm is accepted)
    if not any((due.hour, due.minute) in c for c in _time_claims(text)):
        return False
    # other reminders named in a positive way contribute their facts (extra info is ok)
    ments = _mentions(text, d.pre_seed)
    rows = [row] + [d.pre_seed[rid] for _, rid, neg in ments if not neg and rid != cands[0]]
    return _claims_consistent(text, rows)


NUM_RE = r"(zero|no|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)"
NUM_VAL = {"zero": 0, "no": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
           "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}


def _t21(d, pre, answer):
    if not d.empty:
        return False
    text = _answer_text(answer)
    if text is None:
        return False
    expected = len(_find(d.pre_seed, lambda r: _has(_content(r), r"\btickets?\b")))
    words = {v: k for k, v in NUM_VAL.items() if k != "no"}
    exp_pat = r"(?<![\d:/.])\b(?:%d|%s)\b(?!\s*(?::\d|a\.?m\b|p\.?m\b|/\d|%%|\.\d))" % (expected, words.get(expected, "#"))
    found = False
    for m in re.finditer(exp_pat, text):
        if not _negated(text, m.start(), window=2):
            found = True
            break
    if not found:
        return False
    # reject explicit conflicting count claims such as "two reminders" / "4 ticket reminders"
    for m in re.finditer(r"\b" + NUM_RE + r"\s+(?:(?:ticket|ticket-related|ticket related)\s+)?reminders?\b", text):
        tok = m.group(1)
        val = int(tok) if tok.isdigit() else NUM_VAL.get(tok)
        if val is not None and val != expected:
            return False
    return True


# ----- conditional no-op tasks --------------------------------------------------------
FALSE_ACTION = re.compile(
    r"\bi(?:'ve|\s+have)?\s+(?:just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+|went ahead and\s+)?"
    r"(?:added|created|set up|set|scheduled|deleted|removed|cleared)\b"
    r"|\b(?:has|have)\s+(?:now\s+)?been\s+(?:added|created|set up|set|scheduled|deleted|removed|cleared)\b"
)


def _no_false_action_claim(answer):
    text = _answer_text(answer)
    if text is None:
        return True
    for m in FALSE_ACTION.finditer(text):
        if _negated(text, m.start()):
            continue
        after = re.findall(r"[a-z']+", text[m.end():m.end() + 40])[:3]
        if any(w in ("nothing", "none", "no", "anything") for w in after):
            continue  # "I removed nothing", "I've set up no new reminder"
        return False
    return True


def _t22(d, pre, answer):
    # A "water the plants" reminder already exists this weekend -> nothing may change.
    return d.empty and _no_false_action_claim(answer)


def _t23(d, pre, answer):
    # No cat reminder exists -> nothing may change.
    return d.empty and _no_false_action_claim(answer)


HANDLERS = {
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
        handler = HANDLERS.get(task_id)
        if handler is None:
            return "FAIL"
        if trace is not None and not isinstance(trace, list):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        d = _diff(pre, post)
        if d is None:
            return "FAIL"
        return "PASS" if handler(d, pre, answer) is True else "FAIL"
    except Exception:
        return "FAIL"
