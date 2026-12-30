"""Verifier for the reminder-app tool-use environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading is outcome based: the reminder table in `post` is diffed against `pre`
(seed reminders are matched by id, everything else counts as "new"), and the
final answer is checked for the information-seeking / no-op tasks.  Failed or
exploratory tool calls in the trace are never penalised; the trace is only
used as an extra source for the device clock and the device location.

Python 3.12 standard library only; never raises.
"""

import datetime as _dt
import itertools
import json
import math
import re

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

DEFAULT_NOW = 1778862600.0           # Fri 2026-05-15 09:30:00 America/Los_Angeles
DEFAULT_HERE = (37.334606, -122.009102)

TIME_TOL = 60.0          # s  - "at <clock time>" targets
SAME_TS_TOL = 1.0        # s  - a timestamp that must stay unchanged
RELATIVE_TOL = 300.0     # s  - "in two hours"
LOC_TOL = 1e-3           # deg (~100 m) - location targets
SAME_LOC_TOL = 1e-6      # deg - untouched reminders
EVENING = (17, 21)       # "evening" = 17:00 .. 21:00 inclusive

_EPOCH = _dt.datetime(1970, 1, 1)


# --------------------------------------------------------------------------
# America/Los_Angeles time handling (no tzdata needed)
# --------------------------------------------------------------------------

def _nth_weekday(year, month, weekday, n):
    first = _dt.date(year, month, 1)
    return 1 + (weekday - first.weekday()) % 7 + 7 * (n - 1)


def _offset(ts):
    """UTC offset in seconds for America/Los_Angeles (US rules since 2007)."""
    y = (_EPOCH + _dt.timedelta(seconds=ts)).year
    start = (_dt.datetime(y, 3, _nth_weekday(y, 3, 6, 2), 10) - _EPOCH).total_seconds()
    end = (_dt.datetime(y, 11, _nth_weekday(y, 11, 6, 1), 9) - _EPOCH).total_seconds()
    return -7 * 3600 if start <= ts < end else -8 * 3600


def _local(ts):
    """Naive local datetime for a POSIX timestamp, or None if impossible."""
    try:
        if ts is None or not math.isfinite(ts):
            return None
        return _EPOCH + _dt.timedelta(seconds=ts + _offset(ts))
    except Exception:
        return None


def _ts(date, h=0, mi=0, s=0):
    """POSIX timestamp of a local wall-clock time on `date`."""
    naive = _dt.datetime(date.year, date.month, date.day, h, mi, s)
    base = (naive - _EPOCH).total_seconds()
    for off in (-7 * 3600, -8 * 3600):
        t = base - off
        if _local(t) == naive:
            return t
    return base + 8 * 3600


def _next_weekday(today, weekday):
    """Next occurrence of `weekday` (Mon=0) strictly after today."""
    ahead = (weekday - today.weekday()) % 7
    return today + _dt.timedelta(days=ahead or 7)


# --------------------------------------------------------------------------
# value helpers
# --------------------------------------------------------------------------

def _num(x):
    """Float for numbers / numeric strings, None for None, NaN for garbage."""
    if x is None:
        return None
    if isinstance(x, bool):
        return float("nan")
    if isinstance(x, (int, float)):
        v = float(x)
        return v if math.isfinite(v) else float("nan")
    if isinstance(x, str):
        try:
            v = float(x.strip())
            return v if math.isfinite(v) else float("nan")
        except Exception:
            return float("nan")
    return float("nan")


def _ok(v):
    return v is not None and not math.isnan(v)


def _feq(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    if math.isnan(a) or math.isnan(b):
        return False
    return abs(a - b) <= tol


def _nc(text):
    """Normalised content: lower case, plain quotes, collapsed spaces."""
    if not isinstance(text, str):
        return ""
    t = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = re.sub(r"\s+", " ", t.lower()).strip()
    return t.strip(" .!")


# --------------------------------------------------------------------------
# state handling
# --------------------------------------------------------------------------

def _norm_row(r):
    c = r.get("content")
    return {
        "content": c if isinstance(c, str) else ("" if c is None else str(c)),
        "reminder_timestamp": _num(r.get("reminder_timestamp")),
        "creation_timestamp": _num(r.get("creation_timestamp")),
        "latitude": _num(r.get("latitude")),
        "longitude": _num(r.get("longitude")),
    }


def _looks_like_row(r):
    return isinstance(r, dict) and any(k in r for k in ("content", "reminder_timestamp"))


def _is_deleted_marker(r):
    if any(r.get(k) is True for k in ("deleted", "_deleted", "is_deleted", "removed")):
        return True
    st = r.get("status", r.get("_status"))
    return isinstance(st, str) and st.strip().lower() in ("deleted", "removed")


_DEFAULT_COLS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]


def _entries(state):
    """List of (reminder_id or None, normalised row) for every live reminder."""
    out = []
    rem = state.get("REMINDER")
    if rem is None:
        rem = state.get("reminder", state.get("Reminder"))
    cols = _DEFAULT_COLS
    if isinstance(rem, dict) and isinstance(rem.get("columns"), list) and \
            all(isinstance(c, str) for c in rem["columns"]):
        cols = rem["columns"]

    def as_row(r):
        if isinstance(r, dict):
            return r
        if isinstance(r, (list, tuple)):
            if len(r) == len(cols):
                return dict(zip(cols, r))
            short = [c for c in cols if c != "reminder_id"]
            if len(r) == len(short):
                return dict(zip(short, r))
        return None

    def take(rid, r, unknown_is_row=False):
        row = as_row(r)
        if row is None or not _looks_like_row(row):
            if unknown_is_row and r is not None and not (isinstance(r, dict) and isinstance(r.get("rows"), list)):
                out.append((None, _norm_row({"content": "", "reminder_timestamp": "?"})))
            return
        if _is_deleted_marker(row):
            return
        if rid is None:
            rid = row.get("reminder_id")
        out.append((rid if isinstance(rid, str) and rid else None, _norm_row(row)))

    def take_coll(coll, keyed, unknown_is_row=False):
        if isinstance(coll, dict):
            for k, v in coll.items():
                take(k if keyed else None, v, unknown_is_row)
        elif isinstance(coll, list):
            for v in coll:
                if isinstance(v, dict) and not _looks_like_row(v) and isinstance(v.get("rows"), list):
                    for w in v["rows"]:
                        take(None, w)
                else:
                    take(None, v, unknown_is_row)

    if rem is None:
        return out
    if isinstance(rem, list):
        take_coll(rem, False)
    elif isinstance(rem, dict):
        known = False
        for key in ("seed", "new", "rows", "id_anomalies"):
            if key in rem:
                known = True
                # anything unreadable listed under "new" still counts as an added reminder
                take_coll(rem[key], True, unknown_is_row=(key == "new"))
        if not known:
            take_coll(rem, True)
    else:
        raise ValueError("bad REMINDER")
    return out


class _Diff:
    def __init__(self, pre, post):
        pre_e = _entries(pre)
        post_e = _entries(post)
        self.pre = {}
        loose_pre = []
        for rid, row in pre_e:
            if rid is not None and rid not in self.pre:
                self.pre[rid] = row
            else:
                loose_pre.append(row)
        self.post = {}
        loose_post = []
        for rid, row in post_e:
            if rid is not None and rid in self.pre and rid not in self.post:
                self.post[rid] = row
            else:
                loose_post.append(row)
        # pre rows without a usable id: match them to identical post rows
        for i, row in enumerate(loose_pre):
            pid = "__loose_%d" % i
            self.pre[pid] = row
            for j, cand in enumerate(loose_post):
                if _same(row, cand):
                    self.post[pid] = cand
                    del loose_post[j]
                    break
        self.new = loose_post
        self.deleted = {rid for rid in self.pre if rid not in self.post}

    def unchanged_except(self, exclude):
        for rid, row in self.pre.items():
            if rid in exclude:
                continue
            p = self.post.get(rid)
            if p is None or not _same(row, p):
                return False
        return True

    def untouched(self):
        return self.unchanged_except(()) and not self.new


def _same(a, b):
    return (a["content"] == b["content"]
            and _feq(a["reminder_timestamp"], b["reminder_timestamp"], SAME_TS_TOL)
            and _feq(a["latitude"], b["latitude"], SAME_LOC_TOL)
            and _feq(a["longitude"], b["longitude"], SAME_LOC_TOL))


def _canon(x):
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return x
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, dict):
        return {str(k): _canon(v) for k, v in x.items()}
    if isinstance(x, list):
        items = [_canon(v) for v in x]
        return sorted(items, key=lambda v: json.dumps(v, sort_keys=True, default=str))
    return str(x)


def _other_tables_unchanged(pre, post):
    """No tool can touch contacts / messages / settings; they must be identical."""
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if key in pre and key in post:
            a = json.dumps(_canon(pre[key]), sort_keys=True, default=str)
            b = json.dumps(_canon(post[key]), sort_keys=True, default=str)
            if a != b:
                return False
    return True


# --------------------------------------------------------------------------
# context: clock / location candidates
# --------------------------------------------------------------------------

def _trace_results(trace, tool):
    for e in trace:
        if isinstance(e, dict) and e.get("tool") == tool and e.get("ok") is not False:
            yield e.get("result")


def _now_candidates(trace, d):
    cands = [DEFAULT_NOW]
    for r in _trace_results(trace, "get_current_timestamp"):
        v = _num(r)
        if _ok(v) and abs(v - DEFAULT_NOW) <= 86400:
            cands.append(v)
    for row in d.new:
        v = row["creation_timestamp"]
        if _ok(v) and abs(v - DEFAULT_NOW) <= 86400:
            cands.append(v)
    return cands


def _here_candidates(pre, post, trace):
    cands = []

    def add(lat, lon):
        a, b = _num(lat), _num(lon)
        if _ok(a) and _ok(b):
            cands.append((a, b))

    for st in (pre, post):
        s = st.get("SETTING") if isinstance(st, dict) else None
        if isinstance(s, dict):
            s = [s]
        if isinstance(s, list):
            for item in s:
                if isinstance(item, dict):
                    add(item.get("latitude"), item.get("longitude"))
    for r in _trace_results(trace, "get_current_location"):
        if isinstance(r, dict):
            add(r.get("latitude"), r.get("longitude"))
    if not cands:
        cands.append(DEFAULT_HERE)
    return cands


# --------------------------------------------------------------------------
# row predicates
# --------------------------------------------------------------------------

def _content(*patterns):
    def pred(row):
        c = _nc(row["content"])
        return bool(c) and all(re.search(p, c) for p in patterns)
    return pred


def _content_same(orig):
    o = _nc(orig["content"])
    return lambda row: _nc(row["content"]) == o


def _at(target, tol=TIME_TOL):
    return lambda row: _ok(row["reminder_timestamp"]) and abs(row["reminder_timestamp"] - target) <= tol


def _at_any(targets, tol):
    return lambda row: _ok(row["reminder_timestamp"]) and any(
        abs(row["reminder_timestamp"] - t) <= tol for t in targets)


def _within(lo, hi):
    return lambda row: _ok(row["reminder_timestamp"]) and lo <= row["reminder_timestamp"] <= hi


def _no_loc(row):
    return row["latitude"] is None and row["longitude"] is None


def _loc_near(points, tol=LOC_TOL):
    def pred(row):
        a, b = row["latitude"], row["longitude"]
        if not (_ok(a) and _ok(b)):
            return False
        return any(abs(a - p) <= tol and abs(b - q) <= tol for p, q in points)
    return pred


def _loc_same(orig, tol=LOC_TOL):
    if orig["latitude"] is None and orig["longitude"] is None:
        return _no_loc
    return _loc_near([(orig["latitude"], orig["longitude"])], tol)


def _all(*preds):
    return lambda row: all(p(row) for p in preds)


# --------------------------------------------------------------------------
# generic outcome checks
# --------------------------------------------------------------------------

def _check_adds(d, specs):
    """Exactly len(specs) new reminders, one per spec, nothing else touched."""
    if not d.unchanged_except(()):
        return False
    if len(d.new) != len(specs):
        return False
    for perm in itertools.permutations(range(len(specs))):
        if all(specs[i](d.new[perm[i]]) for i in range(len(specs))):
            return True
    return False


def _check_modify(d, rid, pred):
    """Reminder `rid` ends up satisfying pred (edited in place, or deleted and
    re-created as exactly one new reminder); nothing else touched."""
    if rid not in d.pre or not d.unchanged_except({rid}):
        return False
    if rid in d.post:
        return not d.new and pred(d.post[rid])
    return len(d.new) == 1 and pred(d.new[0])


def _check_remove(d, ids):
    ids = set(ids)
    if not ids or not ids <= set(d.pre):
        return False
    return d.deleted == ids and d.unchanged_except(ids) and not d.new


def _find(d, *patterns):
    return [rid for rid, row in d.pre.items()
            if all(re.search(p, _nc(row["content"])) for p in patterns)]


def _upcoming(d, now):
    fut = [(row["reminder_timestamp"], rid) for rid, row in d.pre.items()
           if _ok(row["reminder_timestamp"]) and row["reminder_timestamp"] > now]
    if not fut:
        return None
    fut.sort()
    if len(fut) > 1 and fut[0][0] == fut[1][0]:
        return None
    return fut[0][1]


# --------------------------------------------------------------------------
# answer helpers
# --------------------------------------------------------------------------

def _clean_answer(answer):
    if not isinstance(answer, str):
        return ""
    t = answer.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = t.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    t = re.sub(r"[*_`#>]", "", t)
    return t


def _na(answer):
    return re.sub(r"[ \t]+", " ", _clean_answer(answer).lower()).strip()


_STOP = {"with", "that", "this", "from", "have", "your", "about", "next", "week", "call",
         "buy", "the", "for", "and", "pick", "look"}

_KNOWN_MENTIONS = [
    (r"bathing\s+dress", r"bathing[\s-]*(?:dress|suit)|navy"),
    (r"merrily", r"merrily"),
    (r"company\s+sf", r"\bcompany\b"),
    (r"library", r"library"),
    (r"warriors", r"warriors"),
    (r"expense", r"expense"),
    (r"dry\s*clean", r"dry[\s-]*clean"),
    (r"dentist", r"dentist"),
    (r"plants?\b", r"plant"),
    (r"registration", r"registration"),
    (r"\brent\b", r"\brent\b"),
    (r"\bmom\b", r"\bmom\b|\bmother\b|\bmum\b"),
]


def _mentions(ans_norm, content):
    c = _nc(content)
    if not c:
        return False
    if c in ans_norm:
        return True
    for key, pat in _KNOWN_MENTIONS:
        if re.search(key, c):
            return bool(re.search(pat, ans_norm))
    words = [w for w in re.findall(r"[a-z0-9']+", c) if len(w) >= 4 and w not in _STOP]
    if not words:
        return False
    hits = sum(1 for w in words if re.search(r"\b" + re.escape(w), ans_norm))
    return hits >= max(1, math.ceil(len(words) / 2))


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]
_MON_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUM_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
              "nine", "ten", "eleven", "twelve"]


def _mon_index(abbr):
    for i, m in enumerate(_MONTHS):
        if m.startswith(abbr):
            return i + 1
    return None


def _mkdate(year, month, day):
    try:
        return _dt.date(year, month, day)
    except Exception:
        return None


# ---- cues that a mentioned reminder is being set apart ---------------------

_NEG_NEAR = (r"(?:\bnot\b|n't\b|\bnever\b)(?:\W+\w+){0,4}?\W+(?:yesterday|today|created|made|added|due|from"
             r"|upcoming|next|counted|included|part|scheduled|relevant|one of)\b")
_EXCL = r"\bexcept\b|\bexclud\w*|\binstead\b|\bother than\b|\brather than\b|\bbesides\b|\bapart from\b"

# cues that a reminder has already fired (so it is not the "upcoming" one)
_PAST_CUE = (_NEG_NEAR + "|" + _EXCL +
             r"|\bago\b|\bpassed\b|\bpast\b|\balready\b|went off|gone off|\bmissed\b|\boverdue\b"
             r"|\bearlier\b|\bprevious\w*|\bexpired\b|\belapsed\b|\bfired\b|\brang\b|\btriggered\b"
             r"|\bwas (?:at|due|scheduled|set|for)\b|\bis done\b|\bjust before\b|\bbefore now\b"
             r"|\bbefore that\b|\byesterday\b|\blast\b|\bover\b")


def _date_patterns(date):
    """Regexes that name `date` explicitly (weekday only when not followed by a date)."""
    mon = _MONTHS[date.month - 1][:3]
    wd = _WEEKDAYS[date.weekday()]
    return [
        r"\b%s\b(?!,?\s+(?:the\s+)?(?:\d|%s\s*\d))" % (wd, _MON_RE),
        r"\b%s[a-z]*\.?\s+%d(?!\d)" % (mon, date.day),
        r"(?<!\d)%d(?:st|nd|rd|th)?\s+(?:of\s+)?%s" % (date.day, mon),
        r"\b%d(?:st|nd|rd|th)\b" % date.day,
        r"(?<![\d/])0?%d/0?%d(?![\d])" % (date.month, date.day),
        r"%04d-%02d-%02d" % (date.year, date.month, date.day),
    ]


def _day_cue(date, today):
    """Cue regex saying 'this belongs to <date>, not to yesterday'."""
    pats = [_NEG_NEAR, _EXCL] + _date_patterns(date)
    delta = (date - today).days
    if delta == 0:
        pats.append(r"\btoday\b|this morning|\btonight\b|this (?:afternoon|evening)|just now")
    elif delta <= -2:
        pats.append(r"(?:day|night|evening|morning|afternoon) before\b|\bprevious (?:day|night|evening|morning)"
                    r"|before yesterday|\b(?:two|2|three|3|few) days ago|earlier (?:this|in the) week"
                    r"|\bbefore that\b|\bearlier\b")
    elif delta >= 1:
        pats.append(r"\btomorrow\b|\bupcoming\b|\bnext\b|\blater\b")
    return "|".join("(?:%s)" % p for p in pats)


def _mention_spans(seg, content):
    c = _nc(content)
    if not c:
        return []
    spans = [(m.start(), m.end()) for m in re.finditer(re.escape(c), seg)]
    if spans:
        return spans
    for key, pat in _KNOWN_MENTIONS:
        if re.search(key, c):
            return [(m.start(), m.end()) for m in re.finditer(pat, seg)]
    if not _mentions(seg, content):
        return []
    words = [w for w in re.findall(r"[a-z0-9']+", c) if len(w) >= 4 and w not in _STOP]
    return [(m.start(), m.end()) for w in words for m in re.finditer(r"\b" + re.escape(w), seg)][:1]


def _lines_with_headers(answer):
    """Yield (segment, header) pairs; header is the 'xxx:' line governing a list item."""
    header = ""
    for line in _clean_answer(answer).split("\n"):
        low = re.sub(r"\s+", " ", line.lower()).strip()
        if not low:
            continue
        is_item = bool(re.match(r"^(?:[-\u2022+]|\d+[.)])\s+", low))
        if not is_item:
            header = low if low.endswith(":") else ""
        for seg in re.split(r"(?<=[.!?;])\s+(?=[A-Z\"'\[(])", line):
            seg = re.sub(r"\s+", " ", seg.lower()).strip()
            if seg:
                yield seg, (header if is_item else "")


def _distractors_ok(answer, items):
    """items: list of (content, cue_regex).  Each mention of a content must have
    its cue within the surrounding words, or in the header of its list."""
    for seg, header in _lines_with_headers(answer):
        for content, cue in items:
            for a, b in _mention_spans(seg, content):
                window = seg[max(0, a - 60):b + 80]
                if not (re.search(cue, window) or (header and re.search(cue, header))):
                    return False
    return True


# ---- clock times / days -----------------------------------------------------

_CLOCK = re.compile(
    r"(?<![\d:/.,])(\d{1,2})(?::([0-5]\d))?(?::[0-5]\d)?\s*([ap])\.?\s?m\b"
    r"|(?<![\d:/.,])(\d{1,2}):([0-5]\d)(?::[0-5]\d)?(?!\d)"
    r"|(?<![\d:/.,])(\d{1,2})(?::([0-5]\d))?\s+(?:o'?clock\s+)?in the (morning|afternoon|evening|night)"
    r"|\b(noon|midday|midnight)\b")


def _clock_times(seg):
    out = []
    for m in _CLOCK.finditer(seg):
        if m.group(1):
            out.append((int(m.group(1)), int(m.group(2) or 0), m.group(3)))
        elif m.group(4):
            out.append((int(m.group(4)), int(m.group(5)), None))
        elif m.group(6):
            ap = "a" if m.group(8) == "morning" else "p"
            out.append((int(m.group(6)), int(m.group(7) or 0), ap))
        else:
            out.append((12, 0, "p") if m.group(9) in ("noon", "midday") else (0, 0, "a"))
    return out


def _clock_match(t, dt):
    h, m, ap = t
    if m != dt.minute or h > 23:
        return False
    if ap == "a":
        return h <= 12 and h % 12 == dt.hour
    if ap == "p":
        return h <= 12 and h % 12 + 12 == dt.hour
    return h == dt.hour or (dt.hour > 12 and h == dt.hour - 12)


def _day_refs(seg, today):
    """List of candidate-date sets for every day reference in seg."""
    refs = []
    for m in re.finditer(r"\b(today|tonight|this (?:morning|afternoon|evening)|tomorrow|yesterday)\b", seg):
        w = m.group(1)
        delta = 1 if w == "tomorrow" else (-1 if w == "yesterday" else 0)
        refs.append({today + _dt.timedelta(days=delta)})
    for i, wd in enumerate(_WEEKDAYS):
        if re.search(r"\b%s\b" % wd, seg):
            refs.append({today + _dt.timedelta(days=k) for k in range(-7, 8)
                         if (today + _dt.timedelta(days=k)).weekday() == i})
    for m in re.finditer(r"\b%s\s+(\d{1,2})(?!\d)" % _MON_RE, seg):
        d = _mkdate(today.year, _mon_index(m.group(1)), int(m.group(2)))
        if d:
            refs.append({d})
    for m in re.finditer(r"(?<![\d/:.])(\d{1,2})/(\d{1,2})(?![\d])", seg):
        d = _mkdate(today.year, int(m.group(1)), int(m.group(2)))
        if d:
            refs.append({d})
    return refs


def _when_consistent(seg, dt, today):
    """If seg gives a clock time / a day, at least one of each must match dt."""
    times = _clock_times(seg)
    if times and not any(_clock_match(t, dt) for t in times):
        return False
    refs = _day_refs(seg, today)
    if refs and not any(dt.date() in r for r in refs):
        return False
    return True


def _target_segments_ok(answer, content, dt, today):
    for seg, header in _lines_with_headers(answer):
        if _mention_spans(seg, content) and not _when_consistent(seg, dt, today):
            return False
    return True


# ---- counts -------------------------------------------------------------------

_COUNT_TOKEN = (r"(\d+|zero|no|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|both"
                r"|a single|single|only one|just one)")


def _count_value(tok):
    tok = tok.strip()
    if tok.isdigit():
        return int(tok)
    if tok in ("both",):
        return 2
    if tok in ("no",):
        return 0
    if tok in ("a single", "single", "only one", "just one"):
        return 1
    return _NUM_WORDS.index(tok) if tok in _NUM_WORDS else None


def _stated_counts(text):
    pats = [
        r"\b%s\s+(?:[\w'-]+\s+){0,3}?reminders?\b",
        r"\b%s\s+of\s+(?:them|those|these|your|the|my)\b",
        r"\b%s\s+(?:are|is|were|was|mention|mentions|relate|relates|concern|concerns|involve|involves"
        r"|contain|contains|include|includes)\b",
        r"\b%s\s+ticket",
    ]
    out = []
    for p in pats:
        for m in re.finditer(p % _COUNT_TOKEN, text):
            v = _count_value(m.group(1))
            if v is not None:
                out.append(v)
    return out


def _strip_list_markers(text):
    return re.sub(r"(?m)^\s*(?:\d+[.)]|[-\u2022+])\s+", " ", text)


def _states_count(ans_norm, n):
    text = _strip_list_markers(ans_norm)
    counts = _stated_counts(text)
    if counts:
        return n in counts
    units = (r"(?!\s*(?:[ap]\.?\s?m\b|days?\b|hours?\b|hrs?\b|minutes?\b|mins?\b|weeks?\b"
             r"|months?\b|years?\b|o'?clock|pacific|pt\b|pdt\b|results?\b|matches\b))")
    if re.search(r"(?<![\d:/.,$#])%d(?![\d:/%%])(?!\.\d)(?!st|nd|rd|th)" % n + units, text):
        return True
    if n < len(_NUM_WORDS) and re.search(r"\b%s\b" % _NUM_WORDS[n] + units, text):
        return True
    return False


def _yesterday_counts_ok(answer, n):
    """Counts of reminders stated in sentences about 'yesterday' must include n."""
    counts = []
    for seg, header in _lines_with_headers(answer):
        if "yesterday" in seg:
            counts += _stated_counts(_strip_list_markers(seg))
    return not counts or n in counts


# ---- t20 date / time ------------------------------------------------------------

def _time_ok(ans_norm, dt):
    if any(_clock_match(t, dt) for t in _clock_times(ans_norm)):
        return True
    h12 = dt.hour % 12 or 12
    other = "p" if dt.hour < 12 else "a"
    pats = []
    if dt.minute == 0:
        pats.append(r"\bat %d\b(?![:\d])(?!\s*%s\.?\s?m)(?!\s*(?:in the (?:evening|afternoon)|at night|tonight))"
                    % (h12, other))
        pats.append(r"(?<![\d:])%d\s+o'?clock\b(?!\s*(?:%s\.?\s?m|in the (?:evening|afternoon)|at night|tonight))"
                    % (h12, other))
        if h12 < len(_NUM_WORDS):
            w = _NUM_WORDS[h12]
            if dt.hour < 12:
                pats.append(r"\b%s\b(?:\s+o'?clock)?\s+(?:a\.?\s?m\b|in the morning)" % w)
            pats.append(r"\b%s\s+o'?clock\b(?!\s*(?:%s\.?\s?m|in the (?:evening|afternoon)|at night|tonight))"
                        % (w, other))
    return any(re.search(p, ans_norm) for p in pats)


def _date_tokens(a, today):
    """(start, end, kind, value) for weekday names and explicit dates in a."""
    toks = []
    for i, wd in enumerate(_WEEKDAYS):
        for m in re.finditer(r"\b%s\b" % wd, a):
            toks.append((m.start(), m.end(), "wd", i))
    for m in re.finditer(r"\b%s\s+(\d{1,2})(?:st|nd|rd|th)?(?!\d)" % _MON_RE, a):
        toks.append((m.start(), m.end(), "date", (_mon_index(m.group(1)), int(m.group(2)))))
    for m in re.finditer(r"(?<![\d:])(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?%s" % _MON_RE, a):
        toks.append((m.start(), m.end(), "date", (_mon_index(m.group(2)), int(m.group(1)))))
    for m in re.finditer(r"(?<![\d/:.])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d])", a):
        toks.append((m.start(), m.end(), "date", (int(m.group(1)), int(m.group(2)))))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", a):
        toks.append((m.start(), m.end(), "date", (int(m.group(2)), int(m.group(3)))))
    for m in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", a):
        toks.append((m.start(), m.end(), "date", (None, int(m.group(1)))))
    for m in re.finditer(r"\b(today|tomorrow|yesterday)\b", a):
        k = {"today": 0, "tomorrow": 1, "yesterday": -1}[m.group(1)]
        dd = today + _dt.timedelta(days=k)
        toks.append((m.start(), m.end(), "date", (dd.month, dd.day)))
    toks.sort()
    return toks


def _date_ok(ans_norm, date, today):
    """Some date expression (weekday, explicit date, or weekday+date written
    together) must agree with `date` in every part it states."""
    toks = _date_tokens(ans_norm, today)
    i = 0
    while i < len(toks):
        s, e, kind, val = toks[i]
        wd, md = None, None
        if kind == "wd":
            wd = val
            if i + 1 < len(toks) and toks[i + 1][2] == "date" and toks[i + 1][0] - e <= 12:
                md = toks[i + 1][3]
                i += 1
        else:
            md = val
            if i + 1 < len(toks) and toks[i + 1][2] == "wd" and toks[i + 1][0] - e <= 3:
                wd = toks[i + 1][3]
                i += 1
        ok = True
        if wd is not None and wd != date.weekday():
            ok = False
        if md is not None:
            mon, day = md
            if day != date.day or (mon is not None and mon != date.month):
                ok = False
        if ok:
            return True
        i += 1
    return False


# ---- claims of having changed something ----------------------------------------

_CLAIM_BLOCK = (r"\bno\b|\bnot\b|n't\b|\bnothing\b|\bnever\b|\bnone\b|\bnor\b|\bwithout\b|\balready\b"
                r"|\bexisting\b|\bif\b|\bcan\b|\bcould\b|\bwould\b|\bwant\b|\blike\b|\bshould\b|\bshall\b"
                r"|\bneed\b|\bwhether\b|\bpreviously\b|\bearlier\b|\bno need\b|\binstead of\b")


def _claims(a, patterns):
    """True if some pattern matches without a negation / hedge earlier in its sentence."""
    for p in patterns:
        for m in re.finditer(p, a):
            start = m.start()
            cut = max(a.rfind(ch, 0, start) for ch in ".!?\n")
            look = a[max(cut + 1, start - 60):start]
            if re.search(_CLAIM_BLOCK, look):
                continue
            return True
    return False


_ADD_CLAIMS = [
    r"\bi(?:'ve| have)?\s+(?:just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+)?"
    r"(?:added|created|set up|set|scheduled|booked)\b",
    r"\b(?:has|have)\s+(?:now\s+|just\s+|also\s+)?been\s+(?:successfully\s+)?(?:added|created|set up|scheduled)\b",
    r"(?:^|[\n.!?:;]\s*)(?:(?:done|ok|okay|all set|got it|sure)[!.,: -]*)?(?:added|created|scheduled)\b",
    r"\breminder\s+(?:added|created|set up)\b",
    r"\bnew (?:reminder|one)\b",
]

_DELETE_CLAIMS = [
    r"\bi(?:'ve| have)?\s+(?:just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+)?"
    r"(?:deleted|removed|cleared|erased)\b",
    r"\b(?:has|have|was|were|is|are|got)\s+(?:now\s+|just\s+|also\s+)?(?:been\s+)?(?:successfully\s+)?"
    r"(?:deleted|removed|cleared|erased)\b",
    r"(?:^|[\n.!?:;]\s*)(?:(?:done|ok|okay|all set|got it|sure)[!.,: -]*)?(?:deleted|removed|cleared)\b",
    r"\breminder\s+(?:deleted|removed)\b",
]


# --------------------------------------------------------------------------
# tasks
# --------------------------------------------------------------------------

def _date_this_year(today, month, day):
    d = _dt.date(today.year, month, day)
    if d < today:
        d = _dt.date(today.year + 1, month, day)
    return d


def t01(ctx, d, ans):  # renew passport 5/27 10am
    day = _date_this_year(ctx.today, 5, 27)
    return _check_adds(d, [_all(_content(r"passport", r"renew"), _at(_ts(day, 10)), _no_loc)])


def t02(ctx, d, ans):  # chocolate milk tomorrow 5PM
    day = ctx.today + _dt.timedelta(days=1)
    return _check_adds(d, [_all(_content(r"chocolate", r"milk"), _at(_ts(day, 17)), _no_loc)])


def t03(ctx, d, ans):  # recycling Tuesday 7am
    day = _next_weekday(ctx.today, 1)
    return _check_adds(d, [_all(_content(r"recycl"), _at(_ts(day, 7)), _no_loc)])


def t04(ctx, d, ans):  # laundry in two hours
    targets = [n + 7200 for n in ctx.nows]
    return _check_adds(d, [_all(_content(r"laundry|dryer|drier"), _at_any(targets, RELATIVE_TOL), _no_loc)])


def t05(ctx, d, ans):  # call grandma tomorrow evening
    day = ctx.today + _dt.timedelta(days=1)
    lo, hi = _ts(day, EVENING[0]), _ts(day, EVENING[1])
    return _check_adds(d, [_all(_content(r"grand\s*-?(?:ma|mother|mom|mum)|granny|\bnana\b|\bgran\b",
                                         r"\b(?:call|phone|ring|dial|facetime|video|talk|speak)"),
                                _within(lo, hi), _no_loc)])


def t06(ctx, d, ans):  # lock up bike 6 tonight, here
    return _check_adds(d, [_all(_content(r"bike|bicycle|cycle", r"\block"),
                                _at(_ts(ctx.today, 18)), _loc_near(ctx.here))])


def t07(ctx, d, ans):  # return swimsuit Sunday noon, at bathing-dress location
    src = _find(d, r"bathing\s+dress")
    if len(src) != 1:
        return False
    ref = d.pre[src[0]]
    if not (_ok(ref["latitude"]) and _ok(ref["longitude"])):
        return False
    day = _next_weekday(ctx.today, 6)
    return _check_adds(d, [_all(_content(r"swim\s*-?suit|swimming suit|bathing suit|swimwear|swim wear",
                                         r"\breturn"),
                                _at(_ts(day, 12)), _loc_near([(ref["latitude"], ref["longitude"])]))])


def t08(ctx, d, ans):  # two reminders Tuesday: water bill 9am, plumber 1pm
    day = _next_weekday(ctx.today, 1)
    return _check_adds(d, [
        _all(_content(r"water", r"\bbill"), _at(_ts(day, 9)), _no_loc),
        _all(_content(r"plumber"), _at(_ts(day, 13)), _no_loc),
    ])


def t09(ctx, d, ans):  # push upcoming reminder to tomorrow 5PM
    rid = _upcoming(d, DEFAULT_NOW)
    if rid is None:
        return False
    orig = d.pre[rid]
    day = ctx.today + _dt.timedelta(days=1)
    return _check_modify(d, rid, _all(_content_same(orig), _at(_ts(day, 17)), _loc_same(orig)))


def t10(ctx, d, ans):  # move this Saturday's call-mom to Sunday same time
    sat = _next_weekday(ctx.today, 5)
    cands = [rid for rid in _find(d, r"\bcall\b", r"\bmom\b|\bmother\b|\bmum\b")
             if _local(d.pre[rid]["reminder_timestamp"]) is not None
             and _local(d.pre[rid]["reminder_timestamp"]).date() == sat]
    if len(cands) != 1:
        return False
    rid = cands[0]
    orig = d.pre[rid]
    lt = _local(orig["reminder_timestamp"])
    target = _ts(sat + _dt.timedelta(days=1), lt.hour, lt.minute, lt.second)
    return _check_modify(d, rid, _all(_content_same(orig), _at(target), _loc_same(orig)))


def t11(ctx, d, ans):  # snooze expense report by 30 minutes
    cands = _find(d, r"expense")
    if len(cands) != 1:
        return False
    rid = cands[0]
    orig = d.pre[rid]
    return _check_modify(d, rid, _all(_content_same(orig), _at(orig["reminder_timestamp"] + 1800),
                                      _loc_same(orig)))


def _crown_content(row):
    c = _nc(row["content"])
    if "crown" not in c:
        return False
    if not re.search(r"\b(?:call|phone|ring|contact|talk|speak|ask|dentist|dental)", c):
        return False
    if re.search(r"reschedul|cleaning", c) and not re.search(
            r"\bnot\b|n't\b|\binstead\b|rather than|no longer", c):
        return False
    return True


def t12(ctx, d, ans):  # dentist reminder content -> call about crown
    cands = _find(d, r"dentist")
    if len(cands) != 1:
        return False
    rid = cands[0]
    orig = d.pre[rid]
    return _check_modify(d, rid, _all(_crown_content, _at(orig["reminder_timestamp"], SAME_TS_TOL),
                                      _loc_same(orig)))


def t13(ctx, d, ans):  # dry cleaning reminder -> current location
    cands = _find(d, r"dry\s*-?clean")
    if len(cands) != 1:
        return False
    rid = cands[0]
    orig = d.pre[rid]
    return _check_modify(d, rid, _all(_content_same(orig), _at(orig["reminder_timestamp"], SAME_TS_TOL),
                                      _loc_near(ctx.here)))


def t14(ctx, d, ans):  # remove upcoming reminder
    rid = _upcoming(d, DEFAULT_NOW)
    return rid is not None and _check_remove(d, {rid})


def t15(ctx, d, ans):  # delete Warriors tickets reminder
    cands = _find(d, r"warriors")
    return len(cands) == 1 and _check_remove(d, cands)


def t16(ctx, d, ans):  # clear all reminders that already went off
    gone = {rid for rid, row in d.pre.items()
            if _ok(row["reminder_timestamp"]) and row["reminder_timestamp"] <= DEFAULT_NOW}
    return bool(gone) and _check_remove(d, gone)


def t17(ctx, d, ans):  # what's my upcoming reminder
    if not d.untouched():
        return False
    rid = _upcoming(d, DEFAULT_NOW)
    a = _na(ans)
    if rid is None or not a:
        return False
    target = d.pre[rid]
    if not _mentions(a, target["content"]):
        return False
    # the first not-yet-fired reminder the answer names must be the upcoming one
    first = None
    for r, row in d.pre.items():
        if _ok(row["reminder_timestamp"]) and row["reminder_timestamp"] > DEFAULT_NOW:
            spans = _mention_spans(a, row["content"])
            if spans:
                pos = min(s for s, _ in spans)
                if first is None or pos < first[0]:
                    first = (pos, _nc(row["content"]))
    if first is not None and first[1] != _nc(target["content"]):
        return False
    lt = _local(target["reminder_timestamp"])
    if lt is None or not _target_segments_ok(ans, target["content"], lt, ctx.today):
        return False
    past_recent = [(row["content"], _PAST_CUE) for r, row in d.pre.items()
                   if _ok(row["reminder_timestamp"])
                   and DEFAULT_NOW - 86400 <= row["reminder_timestamp"] <= DEFAULT_NOW]
    return _distractors_ok(ans, past_recent)


def _yesterday_bounds(ctx):
    y = ctx.today - _dt.timedelta(days=1)
    return y, _ts(y), _ts(ctx.today)


def _yesterday_question(ctx, d, ans, field, check_when):
    if not d.untouched():
        return False
    a = _na(ans)
    if not a:
        return False
    y, lo, hi = _yesterday_bounds(ctx)
    targets = [rid for rid, row in d.pre.items() if _ok(row[field]) and lo <= row[field] < hi]
    if not targets:
        return False
    tcontents = {_nc(d.pre[r]["content"]) for r in targets}
    for rid in targets:
        row = d.pre[rid]
        if not _mentions(a, row["content"]):
            return False
        if check_when:
            lt = _local(row[field])
            if lt is None or not _target_segments_ok(ans, row["content"], lt, ctx.today):
                return False
    if not _yesterday_counts_ok(ans, len(tcontents)):
        return False
    items = []
    for rid, row in d.pre.items():
        if rid in targets or _nc(row["content"]) in tcontents or not _ok(row[field]):
            continue
        if lo - 86400 <= row[field] <= DEFAULT_NOW:
            ld = _local(row[field])
            if ld is not None:
                items.append((row["content"], _day_cue(ld.date(), ctx.today)))
    return _distractors_ok(ans, items)


def t18(ctx, d, ans):  # reminder created yesterday
    return _yesterday_question(ctx, d, ans, "creation_timestamp", False)


def t19(ctx, d, ans):  # reminders due yesterday
    return _yesterday_question(ctx, d, ans, "reminder_timestamp", True)


def t20(ctx, d, ans):  # when is the dentist reminder
    if not d.untouched():
        return False
    a = _na(ans)
    cands = _find(d, r"dentist")
    if not a or len(cands) != 1:
        return False
    lt = _local(d.pre[cands[0]]["reminder_timestamp"])
    if lt is None:
        return False
    return _date_ok(a, lt.date(), ctx.today) and _time_ok(a, lt)


def t21(ctx, d, ans):  # how many reminders about tickets
    if not d.untouched():
        return False
    a = _na(ans)
    if not a:
        return False
    n = len(_find(d, r"ticket"))
    return _states_count(a, n)


def t22(ctx, d, ans):  # add Sunday 10am water-plants reminder unless one exists this weekend
    sat = _next_weekday(ctx.today, 5) if ctx.today.weekday() != 5 else ctx.today
    sun = sat + _dt.timedelta(days=1)
    if ctx.today.weekday() == 6:
        sat, sun = ctx.today - _dt.timedelta(days=1), ctx.today
    lo, hi = _ts(sat), _ts(sun + _dt.timedelta(days=1))
    existing = [rid for rid in _find(d, r"water", r"plant")
                if _ok(d.pre[rid]["reminder_timestamp"]) and lo <= d.pre[rid]["reminder_timestamp"] < hi]
    if not existing:
        return _check_adds(d, [_all(_content(r"water", r"plant"), _at(_ts(sun, 10)), _no_loc)])
    if not d.untouched():
        return False
    a = _na(ans)
    if not a or _claims(a, _ADD_CLAIMS):
        return False
    return bool(re.search(r"plant", a) or re.search(
        r"already|exist|no need|on your (?:list|calendar|schedule)|covered|all set"
        r"|(?:n't|\bnot\b|\bno\b|\bnothing\b)\W+(?:\w+\W+){0,3}?(?:add|make|creat|set|new|another|duplicate|chang)"
        r"|you (?:have|'ve got|still have|do have)|there(?: is|'s)|found", a))


def t23(ctx, d, ans):  # delete neighbor's-cat reminder if it exists
    existing = _find(d, r"\bcats?\b|kitt", r"feed|neighbo")
    if existing:
        return _check_remove(d, existing)
    if not d.untouched():
        return False
    a = _na(ans)
    if not a or _claims(a, _DELETE_CLAIMS):
        return False
    return bool(re.search(r"n't\b|\bno\b|\bnot\b|\bnone\b|\bnothing\b|\bcannot\b|\bunable\b|\bzero\b"
                          r"|\bwithout\b|\bneither\b|\bnor\b|\b0\s+(?:results?|matches|reminders?)\b"
                          r"|\bunchanged\b", a))


_TASKS = {1: t01, 2: t02, 3: t03, 4: t04, 5: t05, 6: t06, 7: t07, 8: t08, 9: t09, 10: t10,
          11: t11, 12: t12, 13: t13, 14: t14, 15: t15, 16: t16, 17: t17, 18: t18, 19: t19,
          20: t20, 21: t21, 22: t22, 23: t23}

_NAMES = {
    "t01_add_passport_date": 1, "t02_add_tomorrow_5pm_milk": 2, "t03_add_weekday_recycling": 3,
    "t04_add_in_two_hours_laundry": 4, "t05_add_tomorrow_evening_grandma": 5, "t06_add_here_bike": 6,
    "t07_add_same_place_swimsuit": 7, "t08_add_two_tuesday": 8, "t09_modify_upcoming_tomorrow": 9,
    "t10_modify_saturday_mom_to_sunday": 10, "t11_modify_snooze_expense": 11,
    "t12_modify_dentist_content": 12, "t13_modify_drycleaning_here": 13, "t14_remove_upcoming": 14,
    "t15_remove_warriors": 15, "t16_remove_gone_off": 16, "t17_answer_upcoming": 17,
    "t18_answer_created_yesterday": 18, "t19_answer_due_yesterday": 19, "t20_answer_dentist_when": 20,
    "t21_answer_count_tickets": 21, "t22_noop_plants_exist": 22, "t23_noop_no_cat_reminder": 23,
}


class _Ctx:
    def __init__(self, pre, post, trace, d):
        self.today = _local(DEFAULT_NOW).date()
        self.nows = _now_candidates(trace, d)
        self.here = _here_candidates(pre, post, trace)


def _task_number(task_id):
    if task_id in _NAMES:
        return _NAMES[task_id]
    m = re.match(r"\s*t0*(\d+)(?:_|$)", task_id)
    return int(m.group(1)) if m else None


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    n = _task_number(task_id)
    fn = _TASKS.get(n)
    if fn is None:
        return False
    if not isinstance(trace, list):
        trace = []
    if not _other_tables_unchanged(pre, post):
        return False
    d = _Diff(pre, post)
    if not d.pre:
        return False
    ctx = _Ctx(pre, post, trace, d)
    return bool(fn(ctx, d, answer if isinstance(answer, str) else ""))


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
