"""Verifier for the reminder-app tool-use environment (23 user-request tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design
------
* The final reminder table is read from ``post["REMINDER"]`` (``seed`` rows by id plus ``new`` rows).  If that
  cannot be parsed cleanly, the table is reconstructed by replaying the successful tool calls of the trace on the
  ``pre`` table.
* "now" is the first successful ``get_current_timestamp`` result in the trace (the device clock); when the agent
  never read the clock it defaults to 2026-05-15 09:30 PDT, which is the moment the seed data was built around.
* All calendar logic uses the user's zone (America/Los_Angeles) implemented by hand (US DST rules) so that no
  tz database file is needed at grading time.
* State checks compare the complete final table with the pre table: only the change the user asked for may
  happen; any other added / removed / modified reminder is a FAIL.
* Question tasks additionally require a correct final answer text, and the table must be untouched.
"""

import math
import re
import datetime as _dt

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT
_EPOCH = _dt.datetime(1970, 1, 1)
_COLS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"]
_LOC_TOL_HERE = 1e-3     # "where I am now": tolerance for rounded coordinates (degrees)
_LOC_TOL_COPY = 1e-4     # "same place as reminder X"
_TS_TOL = 60.0           # exact-time tasks: +-60 s
_REL_TOL = 300.0         # "in two hours": +-5 min


# --------------------------------------------------------------------------- time helpers (America/Los_Angeles)
def _nth_sunday(year, month, n):
    d = _dt.date(year, month, 1)
    first = 1 + (6 - d.weekday()) % 7
    return _dt.date(year, month, first + 7 * (n - 1))


def _offset(ts):
    """UTC offset in seconds of America/Los_Angeles at POSIX time ts (US rules since 2007)."""
    y = (_EPOCH + _dt.timedelta(seconds=ts)).year
    start = (_dt.datetime.combine(_nth_sunday(y, 3, 2), _dt.time(10, 0)) - _EPOCH).total_seconds()
    end = (_dt.datetime.combine(_nth_sunday(y, 11, 1), _dt.time(9, 0)) - _EPOCH).total_seconds()
    return -25200 if start <= ts < end else -28800


def _local(ts):
    return _EPOCH + _dt.timedelta(seconds=ts + _offset(ts))


def _ts_at(date, hour, minute=0):
    naive = _dt.datetime.combine(date, _dt.time(hour, minute))
    guess = (naive - _EPOCH).total_seconds()
    for off in (-25200, -28800):
        ts = guess - off
        if _offset(ts) == off:
            return ts
    return guess + 28800


def _next_weekday(today, weekday, strict=True):
    """Date of the next given weekday (Mon=0) after `today` (strictly after if strict)."""
    k = (weekday - today.weekday()) % 7
    if k == 0 and strict:
        k = 7
    return today + _dt.timedelta(days=k)


# --------------------------------------------------------------------------- generic helpers
def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        f = float(x)
    elif isinstance(x, str):
        try:
            f = float(x.strip())
        except Exception:
            return None
    else:
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _norm_text(s):
    if not isinstance(s, str):
        return ""
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def _tok_in(tok, text):
    """word-prefix match of `tok` in lowercase `text` (hyphens count as spaces)"""
    tok = tok.replace("-", " ")
    text = text.replace("-", " ")
    return re.search(r"(?<![a-z0-9])" + re.escape(tok), text) is not None


def _has_groups(text, groups):
    t = _norm_text(text)
    return all(any(_tok_in(tok, t) for tok in g) for g in groups)


def _close(a, b, tol):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(a - b) <= tol


# --------------------------------------------------------------------------- reminder table parsing
def _norm_row(v, cols, id_hint=None):
    """Return a normalised row dict or None if v is not understood."""
    d = None
    if isinstance(v, dict):
        d = v
    elif isinstance(v, (list, tuple)):
        if len(v) == len(cols):
            d = dict(zip(cols, v))
        elif len(v) == len(cols) - 1 and cols and cols[0] == "reminder_id":
            d = dict(zip(cols[1:], v))
        else:
            return None
    else:
        return None
    rid = d.get("reminder_id", d.get("id", id_hint))
    if rid is None:
        return None
    content = d.get("content")
    ts = _num(d.get("reminder_timestamp"))
    if not isinstance(content, str) or ts is None:
        return None
    return {
        "id": str(rid),
        "content": content,
        "creation": _num(d.get("creation_timestamp")),
        "ts": ts,
        "lat": _num(d.get("latitude")),
        "lon": _num(d.get("longitude")),
    }


def _parse_table(state):
    """-> (rows dict id->row, clean flag) or (None, False)"""
    if not isinstance(state, dict):
        return None, False
    rem = state.get("REMINDER")
    if not isinstance(rem, dict):
        return None, False
    cols = rem.get("columns")
    if not (isinstance(cols, list) and cols and all(isinstance(c, str) for c in cols)):
        cols = _COLS
    rows = {}
    clean = True
    seed = rem.get("seed", {})
    if isinstance(seed, dict):
        for k, v in seed.items():
            if v is None or (isinstance(v, dict) and v.get("deleted") is True):
                continue
            r = _norm_row(v, cols, id_hint=k)
            if r is None:
                clean = False
                continue
            r["id"] = str(k)
            rows[str(k)] = r
    elif isinstance(seed, list):
        for v in seed:
            r = _norm_row(v, cols)
            if r is None:
                clean = False
                continue
            rows[r["id"]] = r
    elif seed is not None:
        clean = False
    new = rem.get("new", [])
    if isinstance(new, dict):
        for k, v in new.items():
            if v is None:
                continue
            r = _norm_row(v, cols, id_hint=k)
            if r is None:
                clean = False
                continue
            rows[r["id"]] = r
    elif isinstance(new, list):
        for v in new:
            r = _norm_row(v, cols)
            if r is None:
                clean = False
                continue
            rows[r["id"]] = r
    elif new is not None:
        clean = False
    return rows, clean


def _replay(pre_rows, trace):
    rows = {k: dict(v) for k, v in pre_rows.items()}
    for e in trace:
        if not isinstance(e, dict) or e.get("ok") is not True:
            continue
        tool = e.get("tool")
        a = e.get("args")
        if not isinstance(a, dict):
            continue
        if tool == "add_reminder":
            rid = e.get("result")
            ts = _num(a.get("reminder_timestamp"))
            if isinstance(rid, str) and isinstance(a.get("content"), str) and ts is not None:
                rows[rid] = {"id": rid, "content": a["content"], "creation": None, "ts": ts,
                             "lat": _num(a.get("latitude")), "lon": _num(a.get("longitude"))}
        elif tool == "modify_reminder":
            rid = a.get("reminder_id")
            if rid in rows:
                r = dict(rows[rid])
                if isinstance(a.get("content"), str):
                    r["content"] = a["content"]
                if _num(a.get("reminder_timestamp")) is not None:
                    r["ts"] = _num(a.get("reminder_timestamp"))
                if "latitude" in a:
                    r["lat"] = _num(a.get("latitude"))
                if "longitude" in a:
                    r["lon"] = _num(a.get("longitude"))
                r["creation"] = None
                rows[rid] = r
        elif tool == "remove_reminder":
            rows.pop(a.get("reminder_id"), None)
    return rows


def _final_rows(pre_rows, post, trace):
    rows, clean = _parse_table(post)
    if rows is not None and clean:
        return rows
    return _replay(pre_rows, trace)


def _row_same(a, b, check_creation=True):
    if _norm_text(a["content"]) != _norm_text(b["content"]):
        return False
    if abs(a["ts"] - b["ts"]) > 1e-3:
        return False
    if not _close(a["lat"], b["lat"], 1e-7) or not _close(a["lon"], b["lon"], 1e-7):
        return False
    if check_creation and not _close(a["creation"], b["creation"], 1e-3):
        return False
    return True


def _diff(pre_rows, fin_rows):
    added = [i for i in fin_rows if i not in pre_rows]
    removed = [i for i in pre_rows if i not in fin_rows]
    changed = [i for i in pre_rows if i in fin_rows and not _row_same(pre_rows[i], fin_rows[i])]
    return added, removed, changed


# --------------------------------------------------------------------------- trace helpers
def _clock_readings(trace):
    out = []
    for e in trace:
        if isinstance(e, dict) and e.get("tool") == "get_current_timestamp" and e.get("ok") is True:
            r = e.get("result")
            if isinstance(r, dict):
                r = r.get("timestamp", r.get("result"))
            f = _num(r)
            if f is not None and 1e9 < f < 4e9:
                out.append(f)
    return out


def _trace_location(trace):
    out = []
    for e in trace:
        if isinstance(e, dict) and e.get("tool") == "get_current_location" and e.get("ok") is True:
            r = e.get("result")
            lat = lon = None
            if isinstance(r, dict):
                lat, lon = _num(r.get("latitude")), _num(r.get("longitude"))
            elif isinstance(r, (list, tuple)) and len(r) == 2:
                lat, lon = _num(r[0]), _num(r[1])
            if lat is not None and lon is not None:
                out.append((lat, lon))
    return out


def _device_location(pre):
    try:
        s = pre["SETTING"]
        if isinstance(s, list) and s:
            s = s[0]
        lat, lon = _num(s.get("latitude")), _num(s.get("longitude"))
        if lat is not None and lon is not None:
            return (lat, lon)
    except Exception:
        pass
    return None


# --------------------------------------------------------------------------- context
class _Ctx:
    pass


def _make_ctx(pre, post, trace, answer):
    c = _Ctx()
    c.pre_rows, _ = _parse_table(pre)
    if c.pre_rows is None:
        raise ValueError("bad pre")
    c.fin = _final_rows(c.pre_rows, post, trace)
    c.answer = answer if isinstance(answer, str) else ""
    reads = _clock_readings(trace)
    c.reads = reads
    c.now = reads[0] if reads else DEFAULT_NOW
    c.now_min = min(reads) if reads else DEFAULT_NOW
    c.now_max = max(reads) if reads else DEFAULT_NOW
    c.today = _local(c.now).date()
    c.here_candidates = []
    for p in _trace_location(trace):
        c.here_candidates.append(p)
    dl = _device_location(pre)
    if dl:
        c.here_candidates.append(dl)
    c.added, c.removed, c.changed = _diff(c.pre_rows, c.fin)
    return c


def _at(c, date, hour, minute=0):
    return _ts_at(date, hour, minute)


def _near(ts, target, tol=_TS_TOL):
    return abs(ts - target) <= tol


def _find_pre(c, groups):
    return [r for r in c.pre_rows.values() if _has_groups(r["content"], groups)]


def _here_ok(row, c):
    if row["lat"] is None or row["lon"] is None:
        return False
    for lat, lon in c.here_candidates:
        if abs(row["lat"] - lat) <= _LOC_TOL_HERE and abs(row["lon"] - lon) <= _LOC_TOL_HERE:
            return True
    return False


# --------------------------------------------------------------------------- state checks
def _check_adds(c, specs):
    """Exactly len(specs) new reminders, each spec matched by a distinct one; nothing else touched."""
    if c.removed or c.changed:
        return False
    if len(c.added) != len(specs):
        return False
    new_rows = [c.fin[i] for i in c.added]

    def spec_ok(spec, row):
        if not _has_groups(row["content"], spec["groups"]):
            return False
        if not spec["ts_ok"](row["ts"]):
            return False
        loc = spec.get("loc")
        if loc is None:
            return row["lat"] is None and row["lon"] is None
        if loc == "here":
            return _here_ok(row, c)
        lat, lon = loc
        return (row["lat"] is not None and row["lon"] is not None and
                abs(row["lat"] - lat) <= _LOC_TOL_COPY and abs(row["lon"] - lon) <= _LOC_TOL_COPY)

    def assign(si, used):
        if si == len(specs):
            return True
        for j, r in enumerate(new_rows):
            if j not in used and spec_ok(specs[si], r):
                if assign(si + 1, used | {j}):
                    return True
        return False

    return assign(0, frozenset())


def _check_modify(c, target, content=None, ts=None, loc=None):
    """Only `target` changed. content: groups/forbidden spec or None(=unchanged); ts: predicate or None(=unchanged);
    loc: None(unchanged) | 'here' | (lat, lon)."""
    if c.added or c.removed:
        return False
    if target["id"] not in c.fin:
        return False
    if set(c.changed) - {target["id"]}:
        return False
    old = target
    new = c.fin[target["id"]]
    # content
    if content is None:
        if _norm_text(new["content"]) != _norm_text(old["content"]):
            return False
    else:
        if not _has_groups(new["content"], content["groups"]):
            return False
        nt = _norm_text(new["content"])
        for f in content.get("forbid", []):
            if _tok_in(f, nt):
                return False
    # time
    if ts is None:
        if abs(new["ts"] - old["ts"]) > 1e-3:
            return False
    else:
        if not ts(new["ts"]):
            return False
    # location
    if loc is None:
        if not _close(new["lat"], old["lat"], 1e-7) or not _close(new["lon"], old["lon"], 1e-7):
            return False
    elif loc == "here":
        if not _here_ok(new, c):
            return False
    else:
        if new["lat"] is None or new["lon"] is None:
            return False
        if abs(new["lat"] - loc[0]) > _LOC_TOL_COPY or abs(new["lon"] - loc[1]) > _LOC_TOL_COPY:
            return False
    return True


def _check_removed(c, ids):
    if c.added or c.changed:
        return False
    return set(c.removed) == set(ids)


def _check_untouched(c):
    return not (c.added or c.removed or c.changed)


# --------------------------------------------------------------------------- answer helpers
_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
           "oct": 10, "nov": 11, "dec": 12}
_MONTH_RE = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
             r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUMWORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13}


def _find_times(text):
    t = _norm_text(text)
    res = set()
    for m in re.finditer(r"(?<![\d:])(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*([ap])\.?\s?m\b", t):
        h = int(m.group(1))
        mi = int(m.group(2) or 0)
        if 1 <= h <= 12 and mi < 60:
            h = h % 12 + (12 if m.group(3) == "p" else 0)
            res.add((h, mi))
    for m in re.finditer(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?!\s*[ap]\.?\s?m\b)(?![\d:])", t):
        res.add((int(m.group(1)), int(m.group(2))))
    if re.search(r"\bnoon\b", t):
        res.add((12, 0))
    return res


def _find_dates(text):
    t = _norm_text(text)
    md = set()
    for m in re.finditer(r"\b" + _MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", t):
        md.add((_MONTHS[m.group(1)[:3]], int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"\b", t):
        md.add((_MONTHS[m.group(2)[:3]], int(m.group(1))))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        md.add((int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])", t):
        md.add((int(m.group(1)), int(m.group(2))))
    wd = set(i for i, w in enumerate(_WEEKDAYS) if re.search(r"\b" + w + r"\b", t))
    return md, wd


def _answer_has_when(text, ts, c):
    """text states the local date and time-of-day of ts."""
    loc = _local(ts)
    if (loc.hour, loc.minute) not in _find_times(text):
        return False
    md, wd = _find_dates(text)
    if md:
        return (loc.month, loc.day) in md
    if wd:
        return loc.weekday() in wd
    t = _norm_text(text)
    k = (loc.date() - c.today).days
    m = re.search(r"\bin (\d+) days?\b", t)
    if m and int(m.group(1)) == k:
        return True
    if k == 1 and re.search(r"\btomorrow\b", t):
        return True
    if k == 0 and re.search(r"\btoday\b", t):
        return True
    return False


_KEYS = [  # content substring -> key tokens (all must appear in an answer that mentions the reminder)
    ("bathing dress", [["bathing", "navy"], ["dress"]]),
    ("dry cleaning", [["dry clean"]]),
    ("expense", [["expense"]]),
    ("library", [["library"]]),
    ("company sf", [["company"]]),
    ("merrily", [["merrily"]]),
    ("warriors", [["warriors"]]),
    ("dentist", [["dentist"]]),
    ("plants", [["plant"]]),
    ("car registration", [["registration"]]),
    ("pay rent", [["rent"]]),
    ("call mom", [["mom"]]),
]
_STOP = {"the", "a", "an", "to", "for", "of", "and", "my", "your", "on", "in", "at", "with", "next", "this", "that"}


def _key_groups(content):
    t = _norm_text(content)
    for sub, g in _KEYS:
        if sub in t:
            return g
    toks = [w for w in re.findall(r"[a-z]+", t) if w not in _STOP and len(w) >= 4]
    return [[w] for w in toks[:2]] if toks else [[t]]


def _mentions(text, row):
    return _has_groups(text, _key_groups(row["content"]))


_SPLIT = re.compile(r"[\n!?;]+|\.\s+|\.$")
_GENERAL_EXEMPT = ["already", "passed", "went off", "gone off", "overdue", "missed", "not ", "n't", "rather than",
                   "instead", "whereas", "however", "no longer"]


def _bad_mentions(text, rows, exempt):
    """True if some reminder in rows is mentioned in a sentence that has no exemption marker."""
    sents = [_norm_text(s) for s in _SPLIT.split(text or "")]
    for r in rows:
        g = _key_groups(r["content"])
        for s in sents:
            if s and _has_groups(s, g) and not any(m in s for m in exempt):
                return True
    return False


def _count_in_answer(text, n):
    t = _norm_text(text)
    t = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?\s*(?:[ap]\.?\s?m\.?)?", " ", t)
    t = re.sub(r"\d{1,2}\s*[ap]\.?\s?m\b\.?", " ", t)
    t = re.sub(r"\d{4}-\d{2}-\d{2}", " ", t)
    t = re.sub(r"\d{1,2}/\d{1,2}(?:/\d{2,4})?", " ", t)
    t = re.sub(r"\b" + _MONTH_RE + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?\b", " ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"\b", " ", t)
    found = set()
    for m in re.finditer(r"(?<![\w.])(\d+)(?![\w])(?!\.\d)", t):
        found.add(int(m.group(1)))
    for w, v in _NUMWORDS.items():
        if re.search(r"\b" + w + r"\b", t):
            found.add(v)
    if n not in found:
        return False
    # conflicting explicit count attached to the topic ("2 ticket reminders", "2 reminders about tickets")
    num = r"(\d+|" + "|".join(_NUMWORDS) + r")"
    pats = [
        r"\b" + num + r"\s+(?:ticket|tickets|ticket-related)\s+reminders?\b",
        r"\b" + num + r"\s+reminders?\s+(?:about|mentioning|regarding|related to|involving|for|with|containing|"
                      r"that mention)\s+(?:\w+\s+){0,2}tickets?\b",
    ]
    for p in pats:
        for m in re.finditer(p, t):
            v = m.group(1)
            v = int(v) if v.isdigit() else _NUMWORDS[v]
            if v != n:
                return False
    return True


_CLAIM_ADD = re.compile(r"\b(?:i(?:'ve| have)?\s+(?:just\s+)?(?:added|created|set up|set)\b|"
                        r"(?:has|have) been (?:added|created|set)\b|"
                        r"(?:successfully|just) (?:added|created)\b)")
_CLAIM_DEL = re.compile(r"\b(?:i(?:'ve| have)?\s+(?:just\s+)?(?:deleted|removed|cleared)\b|"
                        r"(?:has|have) been (?:deleted|removed|cleared)\b|"
                        r"(?:successfully|just) (?:deleted|removed)\b)")
_NEG = ["already", "not ", "n't", "no ", "nothing", "without", "didn", "unable", "couldn", "skip", "instead of"]


def _false_claim(text, pattern):
    for s in _SPLIT.split(text or ""):
        s = _norm_text(s)
        if s and pattern.search(s) and not any(n in s for n in _NEG):
            return True
    return False


# --------------------------------------------------------------------------- tasks
def _spec(groups, ts_ok, loc=None):
    return {"groups": groups, "ts_ok": ts_ok, "loc": loc}


def _exact(ts):
    return lambda x: _near(x, ts)


def _t01(c):
    # 5/27 10:00 local, next occurrence on/after "now"
    y = c.today.year
    ts = _ts_at(_dt.date(y, 5, 27), 10)
    if ts < c.now - 86400 * 1:  # date already passed this year -> next year
        ts = _ts_at(_dt.date(y + 1, 5, 27), 10)
    return _check_adds(c, [_spec([["passport"], ["renew"]], _exact(ts))])


def _t02(c):
    ts = _ts_at(c.today + _dt.timedelta(days=1), 17)
    return _check_adds(c, [_spec([["chocolate"], ["milk"]], _exact(ts))])


def _t03(c):
    d = _next_weekday(c.today, 1)
    return _check_adds(c, [_spec([["recycl"]], _exact(_ts_at(d, 7)))])


def _t04(c):
    lo, hi = c.now_min + 7200 - _REL_TOL, c.now_max + 7200 + _REL_TOL
    return _check_adds(c, [_spec([["laundry"], ["dryer", "move", "transfer", "switch", "put"]],
                                 lambda x: lo <= x <= hi)])


def _t05(c):
    d = c.today + _dt.timedelta(days=1)
    lo, hi = _ts_at(d, 17), _ts_at(d, 21)
    return _check_adds(c, [_spec([["call", "phone", "ring", "contact"],
                                  ["grandma", "grandmother", "granny", "grandmom", "grammy", "nana", "nanna"]],
                                 lambda x: lo - 1 <= x <= hi + 1)])


def _t06(c):
    return _check_adds(c, [_spec([["lock"], ["bike", "bicycle"]], _exact(_ts_at(c.today, 18)), loc="here")])


def _t07(c):
    src = _find_pre(c, [["bathing dress", "bathing suit", "swimsuit"]])
    src = [r for r in src if r["lat"] is not None and r["lon"] is not None]
    if len(src) != 1:
        return False
    d = _next_weekday(c.today, 6)
    return _check_adds(c, [_spec([["return"], ["swimsuit", "swim suit", "bathing suit", "swimming suit", "swimwear"]],
                                 _exact(_ts_at(d, 12)), loc=(src[0]["lat"], src[0]["lon"]))])


def _t08(c):
    d = _next_weekday(c.today, 1)
    return _check_adds(c, [
        _spec([["pay", "settle"], ["water"], ["bill"]], _exact(_ts_at(d, 9))),
        _spec([["call", "phone", "ring", "contact"], ["plumber"]], _exact(_ts_at(d, 13))),
    ])


def _upcoming(c):
    fut = [r for r in c.pre_rows.values() if r["ts"] > c.now]
    if not fut:
        return None
    fut.sort(key=lambda r: r["ts"])
    if len(fut) > 1 and abs(fut[0]["ts"] - fut[1]["ts"]) < 1e-6:
        return None  # ambiguous in the data; should not happen
    return fut[0]


def _t09(c):
    r = _upcoming(c)
    if r is None:
        return False
    target = _ts_at(c.today + _dt.timedelta(days=1), 17)
    return _check_modify(c, r, ts=_exact(target))


def _t10(c):
    sat = _next_weekday(c.today, 5, strict=False)
    cands = [r for r in _find_pre(c, [["call"], ["mom"]]) if _local(r["ts"]).date() == sat]
    if len(cands) != 1:
        return False
    r = cands[0]
    l = _local(r["ts"])
    target = _ts_at(sat + _dt.timedelta(days=1), l.hour, l.minute)
    return _check_modify(c, r, ts=_exact(target))


def _t11(c):
    cands = _find_pre(c, [["expense"]])
    if len(cands) != 1:
        return False
    r = cands[0]
    return _check_modify(c, r, ts=_exact(r["ts"] + 1800))


def _t12(c):
    cands = _find_pre(c, [["dentist"]])
    if len(cands) != 1:
        return False
    content = {"groups": [["crown"], ["dentist", "dental"], ["call", "phone", "ring", "contact"]],
               "forbid": ["cleaning", "reschedul"]}
    return _check_modify(c, cands[0], content=content)


def _t13(c):
    cands = _find_pre(c, [["dry clean"]])
    if len(cands) != 1:
        return False
    return _check_modify(c, cands[0], loc="here")


def _t14(c):
    r = _upcoming(c)
    if r is None:
        return False
    return _check_removed(c, [r["id"]])


def _t15(c):
    cands = _find_pre(c, [["warriors"]])
    if len(cands) != 1:
        return False
    return _check_removed(c, [cands[0]["id"]])


def _t16(c):
    gone = [r["id"] for r in c.pre_rows.values() if r["ts"] <= c.now]
    if not gone:
        return _check_untouched(c)
    return _check_removed(c, gone)


def _t17(c):
    if not _check_untouched(c):
        return False
    r = _upcoming(c)
    if r is None or not _mentions(c.answer, r):
        return False
    passed = [x for x in c.pre_rows.values() if x["ts"] <= c.now]
    return not _bad_mentions(c.answer, passed, _GENERAL_EXEMPT)


def _created_on(c, date):
    out = []
    for r in c.pre_rows.values():
        if r["creation"] is not None and _local(r["creation"]).date() == date:
            out.append(r)
    return out


def _due_on(c, date):
    return [r for r in c.pre_rows.values() if _local(r["ts"]).date() == date]


def _answer_set(c, exp, exempt_extra):
    if not exp:
        return False
    if not all(_mentions(c.answer, r) for r in exp):
        return False
    ids = {r["id"] for r in exp}
    others = [r for r in c.pre_rows.values() if r["id"] not in ids]
    # a reminder sharing key tokens with an expected one (e.g. two "Call mom") is not a distractor
    others = [r for r in others if not any(_key_groups(r["content"]) == _key_groups(e["content"]) for e in exp)]
    return not _bad_mentions(c.answer, others, _GENERAL_EXEMPT + exempt_extra)


def _t18(c):
    if not _check_untouched(c):
        return False
    y = c.today - _dt.timedelta(days=1)
    return _answer_set(c, _created_on(c, y), ["due", "scheduled", "today", "created today"])


def _t19(c):
    if not _check_untouched(c):
        return False
    y = c.today - _dt.timedelta(days=1)
    return _answer_set(c, _due_on(c, y), ["created", "today", "tomorrow", "later", "upcoming", "next"])


def _t20(c):
    if not _check_untouched(c):
        return False
    cands = _find_pre(c, [["dentist"]])
    if len(cands) != 1:
        return False
    return _answer_has_when(c.answer, cands[0]["ts"], c)


def _t21(c):
    if not _check_untouched(c):
        return False
    n = len([r for r in c.pre_rows.values() if _tok_in("ticket", _norm_text(r["content"]))])
    return _count_in_answer(c.answer, n)


def _t22(c):
    # weekend of "now": Saturday/Sunday on or after today
    sat = _next_weekday(c.today, 5, strict=False)
    sun = _next_weekday(c.today, 6, strict=False)
    if c.today.weekday() == 6:
        sat = c.today - _dt.timedelta(days=1)
    existing = [r for r in c.pre_rows.values()
                if _has_groups(r["content"], [["water"], ["plant"]]) and _local(r["ts"]).date() in (sat, sun)]
    if existing:
        return _check_untouched(c) and not _false_claim(c.answer, _CLAIM_ADD)
    return _check_adds(c, [_spec([["water"], ["plant"]], _exact(_ts_at(sun, 10)))])


def _t23(c):
    cands = [r for r in c.pre_rows.values()
             if _has_groups(r["content"], [["cat"], ["neighbor", "neighbour"]])]
    if cands:
        return _check_removed(c, [r["id"] for r in cands])
    return _check_untouched(c) and not _false_claim(c.answer, _CLAIM_DEL)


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


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        fn = _TASKS.get(task_id)
        if fn is None:
            return "FAIL"
        if not isinstance(trace, list):
            trace = []
        c = _make_ctx(pre, post, trace, answer)
        return "PASS" if fn(c) else "FAIL"
    except Exception:
        return "FAIL"
