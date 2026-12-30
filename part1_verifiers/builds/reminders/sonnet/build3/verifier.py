"""Verifier for the reminder-app tool-use tasks (23 tasks, one shared pre-state).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * Outcome based: the reminder table of `post` is diffed against `pre`; the diff must be
    exactly what the task asks for (no more, no less).
  * "now" is not stored in the state.  It is taken from the episode itself
    (get_current_timestamp results in the trace, creation_timestamp of rows the agent added /
    modified), and only if there is no evidence at all from a fallback window around the
    time implied by the seed data (2026-05-15 ~09:29-09:30 America/Los_Angeles).
  * Question tasks additionally check the final answer text.
  * Never raises; any malformed input -> "FAIL".
Python standard library only, no I/O.
"""

import re
from datetime import datetime, timedelta, timezone

# ----------------------------------------------------------------------------------------
# constants
# ----------------------------------------------------------------------------------------
_UTC = timezone.utc
_EPOCH = datetime(1970, 1, 1)

# Fallback "now" window (only used when the episode contains no clock evidence at all):
# latest event in the seed data is 09:28:58 on 2026-05-15 (LA); the next seed reminder after
# the 09:29:00 one is at 10:30.  Two probe instants are used (before / after 09:29:00).
_FALLBACK_TS = (1778862538.0, 1778862600.0)

_TS_TOL = 60.0            # tolerance (s) for explicit clock times
_REL_TOL = 300.0          # tolerance (s) for "in two hours" style relative times
_LOC_TOL_HERE = 1e-3      # degrees (~110 m) for "where I am now"
_LOC_TOL_COPY = 1e-4      # degrees (~11 m) for "same place as reminder X"

_DEFAULT_COLS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp",
                 "latitude", "longitude"]


# ----------------------------------------------------------------------------------------
# America/Los_Angeles time handling (self-contained, no tz database needed)
# ----------------------------------------------------------------------------------------
def _nth_weekday_of_month(year, month, weekday, n):
    first = datetime(year, month, 1).weekday()
    return 1 + (weekday - first) % 7 + 7 * (n - 1)


def _la_offset(ts):
    y = (_EPOCH + timedelta(seconds=ts)).year
    start = (datetime(y, 3, _nth_weekday_of_month(y, 3, 6, 2), 10, 0, 0) - _EPOCH).total_seconds()
    end = (datetime(y, 11, _nth_weekday_of_month(y, 11, 6, 1), 9, 0, 0) - _EPOCH).total_seconds()
    return -7 * 3600 if start <= ts < end else -8 * 3600


def _local(ts):
    """Naive local (LA) datetime for a POSIX timestamp."""
    return _EPOCH + timedelta(seconds=ts + _la_offset(ts))


def _to_ts(y, m, d, hh=0, mm=0, ss=0):
    base = (datetime(y, m, d, hh, mm, ss) - _EPOCH).total_seconds()
    for off in (-7 * 3600, -8 * 3600):
        ts = base - off
        if _la_offset(ts) == off:
            return ts
    return base + 8 * 3600


def _today(T):
    return _local(T).date()


def _on(date, hh, mm=0):
    return _to_ts(date.year, date.month, date.day, hh, mm, 0)


def _next_weekday_ts(T, weekday, hh, mm=0):
    """First occurrence of `weekday` (0=Mon) at hh:mm local that is strictly after T."""
    d0 = _today(T)
    for i in range(0, 15):
        dd = d0 + timedelta(days=i)
        if dd.weekday() == weekday:
            ts = _on(dd, hh, mm)
            if ts > T:
                return ts
    return None


def _next_month_day_ts(T, month, day, hh, mm=0):
    y = _local(T).year
    for yy in (y, y + 1):
        try:
            ts = _to_ts(yy, month, day, hh, mm, 0)
        except ValueError:
            continue
        if ts > T:
            return ts
    return None


# ----------------------------------------------------------------------------------------
# generic helpers
# ----------------------------------------------------------------------------------------
def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        try:
            return float(x.strip())
        except ValueError:
            return None
    return None


def _feq(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _near(ts, expected_list, tol=_TS_TOL):
    return ts is not None and any(e is not None and abs(ts - e) <= tol for e in expected_list)


def _text(x):
    if x is None:
        return ""
    if not isinstance(x, str):
        try:
            x = str(x)
        except Exception:
            return ""
    return x.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')


# ----------------------------------------------------------------------------------------
# reading reminder tables from a state
# ----------------------------------------------------------------------------------------
def _mk_row(rid, v, columns):
    if isinstance(v, dict):
        d = v
    elif isinstance(v, (list, tuple)):
        cols = list(columns) if columns else list(_DEFAULT_COLS)
        if len(v) == len(cols):
            d = dict(zip(cols, v))
        elif len(v) == len(cols) - 1 and cols and cols[0] in ("reminder_id", "id"):
            d = dict(zip(cols[1:], v))
        else:
            raise ValueError("bad row")
    else:
        raise ValueError("bad row")
    rid = d.get("reminder_id", d.get("id", rid))
    if rid is None:
        raise ValueError("row without id")
    content = d.get("content")
    if not isinstance(content, str):
        raise ValueError("bad content")
    rts = _num(d.get("reminder_timestamp"))
    if rts is None:
        raise ValueError("bad reminder_timestamp")
    cts = _num(d.get("creation_timestamp"))
    lat = _num(d.get("latitude")) if d.get("latitude") is not None else None
    lon = _num(d.get("longitude")) if d.get("longitude") is not None else None
    return {"id": str(rid), "content": content, "cts": cts, "rts": rts, "lat": lat, "lon": lon}


def _add_rows(rows, container, columns):
    if container is None:
        return
    if (isinstance(container, dict) and isinstance(container.get("content"), (list, tuple))
            and not any(isinstance(v, dict) for v in container.values())):
        cols = [k for k in container if isinstance(container[k], (list, tuple))]
        n = len(container["content"])
        for i in range(n):
            r = _mk_row(None, dict((k, container[k][i]) for k in cols if i < len(container[k])), columns)
            rows[r["id"]] = r
        return
    if isinstance(container, dict):
        for k, v in container.items():
            if v is None or (isinstance(v, dict) and v.get("deleted") is True):
                rows.pop(str(k), None)
                continue
            r = _mk_row(k, v, columns)
            rows[r["id"]] = r
    elif isinstance(container, (list, tuple)):
        for v in container:
            if (isinstance(v, (list, tuple)) and len(v) == 2 and isinstance(v[0], str)
                    and isinstance(v[1], dict)):
                r = _mk_row(v[0], v[1], columns)
            else:
                r = _mk_row(None, v, columns)
            rows[r["id"]] = r
    else:
        raise ValueError("bad container")


def _extract_rows(state):
    rem = None
    for key in ("REMINDER", "reminder", "Reminder", "REMINDERS", "reminders"):
        if key in state:
            rem = state[key]
            break
    if rem is None:
        raise ValueError("no reminder table")
    rows = {}
    if isinstance(rem, dict) and ("seed" in rem or "new" in rem):
        columns = rem.get("columns")
        _add_rows(rows, rem.get("seed"), columns)
        for k in ("modified", "updated", "changed"):
            if k in rem:
                _add_rows(rows, rem.get(k), columns)
        _add_rows(rows, rem.get("new"), columns)
        for k in ("deleted", "removed", "tombstones"):
            if isinstance(rem.get(k), (list, tuple)):
                for rid in rem[k]:
                    rid = rid.get("reminder_id") if isinstance(rid, dict) else rid
                    rows.pop(str(rid), None)
    elif isinstance(rem, dict):
        _add_rows(rows, rem, rem.get("columns"))
    else:
        _add_rows(rows, rem, None)
    return rows


def _row_same(a, b):
    return (a["content"] == b["content"] and _feq(a["rts"], b["rts"]) and _feq(a["cts"], b["cts"])
            and _feq(a["lat"], b["lat"]) and _feq(a["lon"], b["lon"]))


# ----------------------------------------------------------------------------------------
# episode context
# ----------------------------------------------------------------------------------------
class _Ctx(object):
    pass


def _clock_values(trace):
    vals = []
    for e in trace or []:
        if not isinstance(e, dict) or e.get("tool") != "get_current_timestamp":
            continue
        if e.get("ok") is False:
            continue
        r = e.get("result")
        if isinstance(r, dict):
            nums = [_num(v) for v in r.values()]
            nums = [n for n in nums if n is not None]
            r = nums[0] if len(nums) == 1 else None
        n = _num(r)
        if n is not None and n > 1e9:
            vals.append(n)
    return vals


def _dedupe(seq):
    out = []
    for x in seq:
        if not any(abs(x - y) < 1e-6 for y in out):
            out.append(x)
    return out


def _locations(pre, post, trace):
    locs = []

    def take(lat, lon):
        lat, lon = _num(lat), _num(lon)
        if lat is not None and lon is not None:
            locs.append((lat, lon))

    for st in (pre, post):
        try:
            s = st.get("SETTING")
            if isinstance(s, dict):
                s = [s]
            for d in s or []:
                if isinstance(d, dict):
                    take(d.get("latitude"), d.get("longitude"))
        except Exception:
            pass
    for e in trace or []:
        if isinstance(e, dict) and e.get("tool") == "get_current_location" and e.get("ok") is not False:
            r = e.get("result")
            if isinstance(r, dict):
                take(r.get("latitude"), r.get("longitude"))
    return locs


def _build_ctx(pre, post, trace, answer):
    c = _Ctx()
    c.pre = _extract_rows(pre)
    c.post = _extract_rows(post)
    c.removed = [c.pre[i] for i in c.pre if i not in c.post]
    c.added = [c.post[i] for i in c.post if i not in c.pre]
    c.changed = [(c.pre[i], c.post[i]) for i in c.pre
                 if i in c.post and not _row_same(c.pre[i], c.post[i])]
    c.trace = trace if isinstance(trace, list) else []
    c.answer = _text(answer)
    c.ans = c.answer.lower()
    c.locs = _locations(pre, post, c.trace)

    # --- clock evidence -> list of candidate "now" instants ---
    clock = _clock_values(c.trace)
    touched = [r["cts"] for r in c.added if r["cts"] is not None]
    touched += [new["cts"] for (old, new) in c.changed
                if new["cts"] is not None and new["cts"] != old["cts"]]
    if clock:
        Ts = [min(clock), max(clock), clock[0]]
        ref = clock[0]
        Ts += [t for t in touched if abs(t - ref) <= 6 * 3600]
    else:
        near = [t for t in touched if abs(t - _FALLBACK_TS[0]) <= 3 * 86400]
        Ts = near if near else list(_FALLBACK_TS)
    c.Ts = _dedupe(Ts)
    c.have_clock = bool(clock)
    return c


# ----------------------------------------------------------------------------------------
# state-diff checks
# ----------------------------------------------------------------------------------------
def _noop(c):
    return not c.removed and not c.added and not c.changed


def _has_all(content, groups):
    low = content.lower()
    return all(any(alt in low for alt in g) for g in groups)


def _loc_ok(row, loc):
    """loc: None -> must have no location; ('any', [(lat,lon)..], tol) -> must be near one."""
    if loc is None:
        return row["lat"] is None and row["lon"] is None
    _kind, cands, tol = loc
    if row["lat"] is None or row["lon"] is None:
        return False
    return any(abs(row["lat"] - la) <= tol and abs(row["lon"] - lo) <= tol for la, lo in cands)


def _add_match(row, spec):
    if not _has_all(row["content"], spec["kw"]):
        return False
    if not _near(row["rts"], spec["ts"], spec.get("tol", _TS_TOL)):
        return False
    if "ts_range" in spec:
        lo, hi = spec["ts_range"]
        if not (lo <= row["rts"] <= hi):
            return False
    return _loc_ok(row, spec.get("loc"))


def _check_add(c, specs):
    if c.removed or c.changed or len(c.added) != len(specs):
        return False
    if len(specs) == 1:
        return _add_match(c.added[0], specs[0])
    if len(specs) == 2:
        a, b = c.added
        return ((_add_match(a, specs[0]) and _add_match(b, specs[1])) or
                (_add_match(a, specs[1]) and _add_match(b, specs[0])))
    return False


def _check_modify(c, target, expect):
    """Target row changed in place (modify_reminder) or replaced by an equivalent new row."""
    if len(c.changed) == 1 and not c.removed and not c.added:
        old, new = c.changed[0]
        return old["id"] == target["id"] and expect(new, old)
    if len(c.added) == 1 and len(c.removed) == 1 and not c.changed:
        return c.removed[0]["id"] == target["id"] and expect(c.added[0], target)
    return False


def _check_remove(c, required, optional=()):
    if c.added or c.changed:
        return False
    removed = set(r["id"] for r in c.removed)
    req = set(r["id"] for r in required)
    opt = set(r["id"] for r in optional)
    return req <= removed <= (req | opt)


def _find(c, *needles):
    out = []
    for r in c.pre.values():
        low = r["content"].lower()
        if all(n in low for n in needles):
            out.append(r)
    return out


def _exp(content=None, ts=None, loc="keep", tol=_TS_TOL, content_pred=None):
    """Build an expectation function for _check_modify."""
    def fn(new, old):
        if content_pred is not None:
            if not content_pred(new["content"]):
                return False
        elif content is not None:
            if new["content"] != content:
                return False
        else:
            if new["content"] != old["content"]:
                return False
        if ts is None:
            if not _feq(new["rts"], old["rts"], 1e-6):
                return False
        else:
            if not _near(new["rts"], ts if isinstance(ts, (list, tuple)) else [ts], tol):
                return False
        if loc == "keep":
            return _feq(new["lat"], old["lat"], 1e-9) and _feq(new["lon"], old["lon"], 1e-9)
        return _loc_ok(new, loc)
    return fn


# ----------------------------------------------------------------------------------------
# answer-text helpers
# ----------------------------------------------------------------------------------------
_MONTHS = {"jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4,
           "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8,
           "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10,
           "nov": 11, "november": 11, "dec": 12, "december": 12}
_MON_RE = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + ")"
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUMWORDS = {"zero": 0, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
             "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
             "nineteen": 19, "twenty": 20}


def _strip_md(t):
    return re.sub(r"[*_`#]", "", t)


def _explicit_dates(t):
    out = set()
    for m in re.finditer(r"\b(%s)\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b" % _MON_RE, t):
        out.add((_MONTHS[m.group(1)], int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(%s)\b" % _MON_RE, t):
        out.add((_MONTHS[m.group(2)], int(m.group(1))))
    for m in re.finditer(r"(?<![\d/.:])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])", t):
        out.add((int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        out.add((int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", t):
        out.add((0, int(m.group(1))))
    return out


def _find_times(t):
    """Set of minute-of-day values mentioned in the text."""
    out = set()
    for m in re.finditer(r"(?<![\d:/.])(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*([ap])\.?m\b", t):
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if h == 12:
            h = 0
        if m.group(3) == "p":
            h += 12
        if h < 24 and mi < 60:
            out.add(h * 60 + mi)
    for m in re.finditer(r"(?<![\d:/.])(\d{1,2}):(\d{2})(?::\d{2})?(?!\d)(?!\s*[ap]\.?m\b)", t):
        h, mi = int(m.group(1)), int(m.group(2))
        if h < 24 and mi < 60:
            out.add(h * 60 + mi)
    if re.search(r"\bnoon\b", t):
        out.add(12 * 60)
    if re.search(r"\bmidnight\b", t):
        out.add(0)
    return out


def _date_ok(t, target_ts, T):
    """Does the text state the (LA-local) date of target_ts?"""
    tl = _local(target_ts)
    td = _today(T)
    exp = (tl.month, tl.day)
    explicit = set(x for x in _explicit_dates(t) if x != (td.month, td.day))
    if explicit:
        return exp in explicit or (0, tl.day) in explicit
    if _WEEKDAYS[tl.weekday()] in t or re.search(r"\b%s\b" % _WEEKDAYS[tl.weekday()][:3], t):
        return True
    delta = (tl.date() - td).days
    if delta == 0 and re.search(r"\b(today|tonight)\b", t):
        return True
    if delta == 1 and re.search(r"\btomorrow\b", t):
        return True
    if delta == -1 and re.search(r"\byesterday\b", t):
        return True
    if delta > 1 and re.search(r"\bin\s+%d\s+days?\b" % delta, t):
        return True
    return False


_STOP = set("""the for and buy next week nice rich pay up look pick return submit renew car call
 sf my a to of at on in is are was you your reminder reminders""".split())


def _strong_tokens(pre_rows):
    """token sets that identify each seed reminder in free text."""
    groups = {}
    for r in pre_rows.values():
        groups.setdefault(re.sub(r"\s+", " ", r["content"].lower().strip()), []).append(r)
    tok_groups = {}
    for key in groups:
        for tk in set(re.findall(r"[a-z0-9]+", key)):
            tok_groups.setdefault(tk, set()).add(key)
    strong = {}
    for key, rs in groups.items():
        toks = set()
        for tk in set(re.findall(r"[a-z]+", key)):
            if len(tok_groups[tk]) != 1:
                continue
            if tk in _STOP:
                continue
            if len(tk) < 3:
                continue
            toks.add(tk)
        for r in rs:
            strong[r["id"]] = (key, toks)
    return strong


def _mention_pos(ans, rid, strong):
    """index of the first mention of reminder `rid` in the answer, or None."""
    key, toks = strong.get(rid, (None, set()))
    best = None
    if key:
        i = ans.find(key)
        if i >= 0:
            best = i
    for tk in toks:
        m = re.search(r"\b%ss?\b" % re.escape(tk), ans)
        if m and (best is None or m.start() < best):
            best = m.start()
    return best


_PAST_CTX = re.compile(r"already|passed|\bpast\b|gone off|went off|earlier|before|\bago\b|previous|expired|"
                       r"overdue|missed|no longer|not upcoming|rather than|instead of|isn't|is not|"
                       r"has gone|had gone|just went|elapsed|fired|triggered")


def _sentence_at(ans, p):
    s = max(ans.rfind(".", 0, p), ans.rfind("\n", 0, p), ans.rfind(";", 0, p), ans.rfind("!", 0, p),
            ans.rfind("?", 0, p))
    cands = [i for i in (ans.find(".", p), ans.find("\n", p), ans.find(";", p), ans.find("!", p),
                         ans.find("?", p)) if i >= 0]
    e = min(cands) if cands else len(ans)
    return ans[s + 1:e]


def _check_mentions(c, expected, ordered_extra_ok=False):
    """Answer must mention every expected reminder and (almost) no other reminder."""
    ans = _strip_md(c.ans)
    if not ans.strip():
        return False
    strong = _strong_tokens(c.pre)
    exp_ids = set(r["id"] for r in expected)
    # reminders sharing identical content are interchangeable for mention purposes
    exp_keys = set(strong[i][0] for i in exp_ids if i in strong)
    pos = {}
    for rid in c.pre:
        pos[rid] = _mention_pos(ans, rid, strong)
    exp_pos = []
    for rid in exp_ids:
        p = pos.get(rid)
        if p is None:
            return False
        exp_pos.append(p)
    others = {}
    for rid, p in pos.items():
        if p is None or rid in exp_ids or strong.get(rid, (None,))[0] in exp_keys:
            continue
        others[strong[rid][0] if rid in strong else rid] = p
    if ordered_extra_ok:
        # an extra reminder that is explicitly described as already past does not count
        others = dict((k, p) for k, p in others.items() if not _PAST_CTX.search(_sentence_at(ans, p)))
    if not others:
        return True
    if ordered_extra_ok and len(others) <= 1 and all(p > max(exp_pos) for p in others.values()):
        return True
    return False


def _none_answer_ok(c):
    ans = c.ans
    if not ans.strip():
        return False
    strong = _strong_tokens(c.pre)
    if any(_mention_pos(ans, rid, strong) is not None for rid in c.pre):
        return False
    return bool(re.search(r"\b(no|none|nothing|not|n't|don't|didn't|isn't|aren't|haven't|zero)\b", ans))


def _first_count(text):
    """Numbers in the text that look like a count claim (dates/times/list numbering removed)."""
    t = _strip_md(text.lower())
    t = re.sub(r"(?m)^\s*(?:[-•]\s*)?\d+[.)]\s+", " ", t)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b", " ", t)
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", t)
    t = re.sub(r"\b\d{1,2}(?::\d{2}){1,2}(?:\s*[ap]\.?m\.?)?", " ", t)
    t = re.sub(r"\b\d{1,2}\s*[ap]\.?m\b\.?", " ", t)
    t = re.sub(r"\b%s\.?\s+\d{1,2}(?:st|nd|rd|th)?\b" % _MON_RE, " ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?%s\b" % _MON_RE, " ", t)
    t = re.sub(r"\b(?:19|20)\d{2}\b", " ", t)
    t = re.sub(r"\b(?:out of|of|from)\s+(?:your\s+|all\s+|the\s+|my\s+)*(\d+)\b", " ", t)
    t = re.sub(r"\b(zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
               r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b",
               lambda m: str(_NUMWORDS[m.group(1)]), t)
    t = re.sub(r"\bone\b(?=\s+(?:reminder|entry|item))|(?<=\bhave\s)one\b|(?<=\bonly\s)one\b"
               r"|(?<=\bjust\s)one\b|(?<=\bexactly\s)one\b", "1", t)
    return [int(x) for x in re.findall(r"(?<![\d.])\d+(?![\d.])", t)]


# ----------------------------------------------------------------------------------------
# per-task checks     (each takes the context and one candidate "now" T)
# ----------------------------------------------------------------------------------------
def _upcoming(c, T):
    fut = [r for r in c.pre.values() if r["rts"] > T]
    if not fut:
        return []
    m = min(r["rts"] for r in fut)
    return [r for r in fut if r["rts"] == m]


def _gone_off(c, T):
    return [r for r in c.pre.values() if r["rts"] < T]


def t01(c, T):
    ts = _next_month_day_ts(T, 5, 27, 10, 0)
    return _check_add(c, [dict(kw=[["passport"], ["renew"]], ts=[ts], loc=None)])


def t02(c, T):
    ts = _on(_today(T) + timedelta(days=1), 17, 0)
    return _check_add(c, [dict(kw=[["chocolate"], ["milk"]], ts=[ts], loc=None)])


def t03(c, T):
    ts = _next_weekday_ts(T, 1, 7, 0)
    return _check_add(c, [dict(kw=[["recycl"], ["take", "put", "bring", "out", "curb", "haul"]],
                               ts=[ts], loc=None)])


def t04(c, T):
    ts = T + 7200.0
    return _check_add(c, [dict(kw=[["laundry"], ["dryer"]], ts=[ts], tol=_REL_TOL, loc=None)])


def t05(c, T):
    d = _today(T) + timedelta(days=1)
    return _check_add(c, [dict(kw=[["grandma", "grandmother", "granny", "grandmom", "grandmum",
                                    "grandparent"], ["call", "phone", "ring"]],
                               ts=[_on(d, 19, 0)], tol=2 * 3600 + 60,
                               ts_range=(_on(d, 17, 0) - 1, _on(d, 21, 0) + 59), loc=None)])


def t06(c, T):
    ts = _on(_today(T), 18, 0)
    return _check_add(c, [dict(kw=[["bike", "bicycle"], ["lock"]], ts=[ts],
                               loc=("any", c.locs, _LOC_TOL_HERE))])


def t07(c, T):
    ts = _next_weekday_ts(T, 6, 12, 0)
    src = _find(c, "bathing dress")
    if len(src) != 1 or src[0]["lat"] is None or src[0]["lon"] is None:
        return False
    return _check_add(c, [dict(kw=[["swimsuit", "swim suit", "swimwear", "bathing suit"], ["return"]], ts=[ts],
                               loc=("any", [(src[0]["lat"], src[0]["lon"])], _LOC_TOL_COPY))])


def t08(c, T):
    d = _next_weekday_ts(T, 1, 0, 0)
    if d is None:
        return False
    day = _today(d)
    return _check_add(c, [
        dict(kw=[["water"], ["bill"]], ts=[_on(day, 9, 0)], loc=None),
        dict(kw=[["plumber"]], ts=[_on(day, 13, 0)], loc=None)])


def t09(c, T):
    tom5 = _on(_today(T) + timedelta(days=1), 17, 0)
    for target in _upcoming(c, T):
        if _check_modify(c, target, _exp(ts=tom5)):
            return True
    return False


def t10(c, T):
    d0 = _today(T)
    sat = d0 + timedelta(days=(5 - d0.weekday()) % 7)
    for target in _find(c, "call", "mom"):
        tl = _local(target["rts"])
        if tl.date() != sat:
            continue
        nd = sat + timedelta(days=1)
        new_ts = _to_ts(nd.year, nd.month, nd.day, tl.hour, tl.minute, tl.second)
        if _check_modify(c, target, _exp(ts=new_ts)):
            return True
    return False


def t11(c, T):
    ts = _find(c, "expense report")
    if len(ts) != 1:
        return False
    target = ts[0]
    exp_ts = [target["rts"] + 1800.0]
    if target["rts"] < T:           # already fired: snooze counts from now as well
        exp_ts.append(T + 1800.0)
    return _check_modify(c, target, _exp(ts=exp_ts, tol=_TS_TOL if target["rts"] >= T else _REL_TOL))


def t12(c, T):
    ts = _find(c, "dentist")
    if len(ts) != 1:
        return False

    def pred(s):
        low = s.lower()
        return ("dentist" in low and "crown" in low and "reschedul" not in low
                and "cleaning" not in low and any(w in low for w in ("call", "phone", "ring", "contact")))
    return _check_modify(c, ts[0], _exp(content_pred=pred))


def t13(c, T):
    ts = _find(c, "dry cleaning")
    if len(ts) != 1 or not c.locs:
        return False
    return _check_modify(c, ts[0], _exp(loc=("any", c.locs, _LOC_TOL_HERE)))


def t14(c, T):
    return any(_check_remove(c, [r]) for r in _upcoming(c, T))


def t15(c, T):
    ts = _find(c, "warriors")
    return len(ts) == 1 and _check_remove(c, ts)


def t16(c, T):
    return _check_remove(c, _gone_off(c, T))


def t17(c, T):
    if not _noop(c):
        return False
    up = _upcoming(c, T)
    return _check_mentions(c, up, ordered_extra_ok=True) if up else _none_answer_ok(c)


def t18(c, T):
    y = _today(T) - timedelta(days=1)
    exp = [r for r in c.pre.values() if r["cts"] is not None and _local(r["cts"]).date() == y]
    if not _noop(c):
        return False
    return _check_mentions(c, exp) if exp else _none_answer_ok(c)


def t19(c, T):
    y = _today(T) - timedelta(days=1)
    exp = [r for r in c.pre.values() if _local(r["rts"]).date() == y]
    if not _noop(c):
        return False
    return _check_mentions(c, exp) if exp else _none_answer_ok(c)


def t20(c, T):
    ts = _find(c, "dentist")
    if len(ts) != 1 or not _noop(c):
        return False
    ans = _strip_md(c.ans)
    if not ans.strip():
        return False
    tl = _local(ts[0]["rts"])
    return (tl.hour * 60 + tl.minute) in _find_times(ans) and _date_ok(ans, ts[0]["rts"], T)


def t21(c, T):
    if not _noop(c) or not c.ans.strip():
        return False
    n = len([r for r in c.pre.values() if "ticket" in r["content"].lower()])
    nums = _first_count(c.ans)
    if n not in nums:
        return False
    total = len(c.pre)
    return all(x == n or x >= total for x in nums)


_CLAIM_ADD = re.compile(r"\b(?:i|i've|i have|i\u2019ve)\s+(?:just\s+|now\s+|also\s+|successfully\s+)?"
                        r"(?:added|created|set|scheduled|made|put)\b")
_CLAIM_DEL = re.compile(r"\b(?:i|i've|i have)\s+(?:just\s+|now\s+|also\s+|successfully\s+)?"
                        r"(?:deleted|removed|cleared|cancel+ed)\b|\bhas been (?:deleted|removed)\b|"
                        r"\bwas (?:deleted|removed)\b")
_NEG = re.compile(r"\b(?:no|not|none|nothing|never)\b|n't|\bcannot\b|\balready\b|\bwithout\b")


def _searched(c):
    return any(isinstance(e, dict) and e.get("tool") == "search_reminder" and e.get("ok") is not False
               for e in c.trace)


def t22(c, T):
    if not _noop(c) or not _searched(c):
        return False
    a = c.ans
    if not a.strip():
        return False
    if _CLAIM_ADD.search(a) and not _NEG.search(a):
        return False
    return bool(re.search(r"already|exist|plant|no need|duplicate|\bhave\b|\bhas\b|\bthere\b", a))


def t23(c, T):
    if not _noop(c) or not _searched(c):
        return False
    a = c.ans
    if not a.strip():
        return False
    if _CLAIM_DEL.search(a) and not _NEG.search(a):
        return False
    return bool(re.search(r"\bno\b|\bnot\b|n't|\bnone\b|\bnothing\b|\bcannot\b|\bdon.?t\b", a))


_TASKS = {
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
    """Return "PASS" or "FAIL". Never raises."""
    try:
        fn = _TASKS.get(task_id)
        if fn is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        c = _build_ctx(pre, post, trace, answer)
        for T in c.Ts:
            try:
                if fn(c, T):
                    return "PASS"
            except Exception:
                continue
        return "FAIL"
    except Exception:
        return "FAIL"
