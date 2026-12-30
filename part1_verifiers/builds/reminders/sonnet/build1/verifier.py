"""Verifier for the reminder-app tool-use tasks (t01 .. t23).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design: outcome based.  The final reminder table (post state) is compared with the
reminder table the task should produce, computed from the *pre* state, the device
clock seen in the trace and the task text.  Question tasks additionally check the
final answer text.  Python standard library only; never raises.

See DECISIONS.md for every interpretation choice.
"""
import itertools
import math
import re
from datetime import date, datetime, timedelta, timezone

# --------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------

# Fallback device clock when the agent never read it: Fri 2026-05-15 09:30:00 PDT
DEFAULT_NOW = 1778862600.0

MUTATING = ("add_reminder", "modify_reminder", "remove_reminder")

TS_TOL = 60.0            # explicit clock times ("at 10am"): +-1 minute
REL_TOL = 300.0          # relative times ("in two hours"): +-5 minutes
COORD_TOL = 1e-3         # "here" / "same place": ~100 m (accepts 3-decimal rounding)
KEEP_TOL = 1e-6          # unchanged-field comparison

_EPOCH = datetime(1970, 1, 1)

# --------------------------------------------------------------------------------------
# America/Los_Angeles without zoneinfo (deterministic, no tz database needed)
# --------------------------------------------------------------------------------------


def _nth_sunday(year, month, n):
    first = datetime(year, month, 1)
    first_sunday = 1 + (6 - first.weekday()) % 7
    return first_sunday + 7 * (n - 1)


def _la_offset(ts):
    year = (_EPOCH + timedelta(seconds=ts)).year
    start = (datetime(year, 3, _nth_sunday(year, 3, 2), 10, 0) - _EPOCH).total_seconds()  # 02:00 PST
    end = (datetime(year, 11, _nth_sunday(year, 11, 1), 9, 0) - _EPOCH).total_seconds()    # 02:00 PDT
    return -7 * 3600 if start <= ts < end else -8 * 3600


def local_dt(ts):
    """Naive datetime in America/Los_Angeles local time."""
    return _EPOCH + timedelta(seconds=ts + _la_offset(ts))


def local_ts(d, hour=0, minute=0, second=0):
    """POSIX ts of local wall time on date d."""
    naive = datetime(d.year, d.month, d.day, hour, minute, second)
    guess = (naive - _EPOCH).total_seconds()
    for off in (-7 * 3600, -8 * 3600):
        ts = guess - off
        if _la_offset(ts) == off:
            return ts
    return guess + 8 * 3600


def local_date(ts):
    return local_dt(ts).date()


def next_weekday_ts(now, weekday, hour, minute):
    """First local `weekday` (Mon=0) at hour:minute strictly after now."""
    today = local_date(now)
    for k in range(0, 8):
        d = today + timedelta(days=k)
        if d.weekday() == weekday:
            ts = local_ts(d, hour, minute)
            if ts > now:
                return ts
    return None


# --------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x) if math.isfinite(x) else None
    if isinstance(x, str):
        try:
            v = float(x.strip())
            return v if math.isfinite(v) else None
        except Exception:
            return None
    return None


def _feq(a, b, tol=KEEP_TOL):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _norm_text(s):
    s = (s or "").lower().strip()
    s = re.sub(r"\s+", " ", s)
    return s.rstrip(" .!,;:")


# --------------------------------------------------------------------------------------
# reading reminder tables
# --------------------------------------------------------------------------------------


def _row_from(raw, columns):
    if isinstance(raw, dict):
        d = dict(raw)
    elif isinstance(raw, (list, tuple)) and isinstance(columns, (list, tuple)) and len(raw) == len(columns):
        d = dict(zip(columns, raw))
    else:
        return None
    if d.get("deleted") is True or d.get("removed") is True or d.get("_deleted") is True:
        return "DELETED"
    content = d.get("content")
    if not isinstance(content, str):
        return None
    ts = _num(d.get("reminder_timestamp"))
    if ts is None:
        return None
    row = {
        "content": content,
        "creation_timestamp": _num(d.get("creation_timestamp")),
        "reminder_timestamp": ts,
        "latitude": _num(d.get("latitude")),
        "longitude": _num(d.get("longitude")),
    }
    rid = d.get("reminder_id", d.get("id"))
    return row, (rid if isinstance(rid, str) else None)


def get_reminders(state):
    """state -> {reminder_id: row}, or None when the table cannot be understood."""
    if not isinstance(state, dict):
        return None
    table = state.get("REMINDER")
    if table is None:
        return None
    rows = {}

    def add(rid, raw, cols):
        r = _row_from(raw, cols)
        if r is None:
            raise ValueError("bad row")
        if r == "DELETED":
            return
        row, own_id = r
        key = rid if isinstance(rid, str) else own_id
        if key is None:
            raise ValueError("row without id")
        rows[key] = row

    try:
        if isinstance(table, list):
            for raw in table:
                add(None, raw, None)
        elif isinstance(table, dict):
            cols = table.get("columns")
            known = False
            for key in ("seed", "new", "added", "rows", "reminders", "data"):
                v = table.get(key)
                if isinstance(v, dict):
                    known = True
                    for rid, raw in v.items():
                        if raw is None:
                            continue
                        add(rid, raw, cols)
                elif isinstance(v, list):
                    known = True
                    for raw in v:
                        add(None, raw, cols)
            if not known:
                # maybe the table itself is id -> row
                for rid, raw in table.items():
                    if isinstance(raw, dict) and "content" in raw:
                        known = True
                        add(rid, raw, None)
                if not known:
                    return None
        else:
            return None
    except Exception:
        return None
    return rows


def _replay(pre_rows, trace):
    """Fallback: rebuild the final table by replaying successful mutating tool calls."""
    rows = {k: dict(v) for k, v in pre_rows.items()}
    for e in trace:
        if not isinstance(e, dict) or e.get("ok") is False:
            continue
        tool, args = e.get("tool"), e.get("args")
        if not isinstance(args, dict):
            continue
        if tool == "add_reminder":
            rid = e.get("result")
            ts = _num(args.get("reminder_timestamp"))
            if isinstance(rid, str) and isinstance(args.get("content"), str) and ts is not None:
                rows[rid] = {
                    "content": args["content"], "creation_timestamp": None,
                    "reminder_timestamp": ts,
                    "latitude": _num(args.get("latitude")), "longitude": _num(args.get("longitude")),
                }
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            if rid in rows:
                if isinstance(args.get("content"), str):
                    rows[rid]["content"] = args["content"]
                if _num(args.get("reminder_timestamp")) is not None:
                    rows[rid]["reminder_timestamp"] = _num(args["reminder_timestamp"])
                for k in ("latitude", "longitude"):
                    if k in args:
                        rows[rid][k] = _num(args[k])
        elif tool == "remove_reminder":
            rows.pop(args.get("reminder_id"), None)
    return rows


# --------------------------------------------------------------------------------------
# trace helpers
# --------------------------------------------------------------------------------------


def _entries(trace):
    return [e for e in trace if isinstance(e, dict)] if isinstance(trace, list) else []


def clock_readings(trace):
    out = []
    for e in _entries(trace):
        if e.get("tool") == "get_current_timestamp" and e.get("ok") is not False:
            v = _num(e.get("result"))
            if v is not None and 1.0e9 < v < 4.0e9:
                out.append(v)
    return out


def device_locations(pre, trace):
    locs = []
    s = pre.get("SETTING") if isinstance(pre, dict) else None
    items = s if isinstance(s, list) else ([s] if isinstance(s, dict) else [])
    for it in items:
        if isinstance(it, dict):
            la, lo = _num(it.get("latitude")), _num(it.get("longitude"))
            if la is not None and lo is not None:
                locs.append((la, lo))
    for e in _entries(trace):
        if e.get("tool") == "get_current_location" and e.get("ok") is not False:
            r = e.get("result")
            if isinstance(r, dict):
                la, lo = _num(r.get("latitude")), _num(r.get("longitude"))
                if la is not None and lo is not None:
                    locs.append((la, lo))
    return locs


def successful(trace, tool):
    return [e for e in _entries(trace) if e.get("tool") == tool and e.get("ok") is not False]


def has_mutation(trace):
    return any(successful(trace, t) for t in MUTATING)


# --------------------------------------------------------------------------------------
# row predicates
# --------------------------------------------------------------------------------------


def same_row(a, b):
    return (a["content"] == b["content"]
            and _feq(a["reminder_timestamp"], b["reminder_timestamp"])
            and _feq(a["latitude"], b["latitude"])
            and _feq(a["longitude"], b["longitude"])
            and _feq(a["creation_timestamp"], b["creation_timestamp"]))


def kw_ok(text, groups, forbid=()):
    t = (text or "").lower()
    for g in groups:
        if not any(re.search(p, t) for p in g):
            return False
    for p in forbid:
        if re.search(p, t):
            return False
    return True


def near_any(lat, lon, cands, tol=COORD_TOL):
    if lat is None or lon is None:
        return False
    return any(abs(lat - a) <= tol and abs(lon - b) <= tol for a, b in cands)


def make_validator(content=None, ts=None, loc=None):
    """content: ('kw', groups, forbid) | ('same', text); ts: list of (lo, hi) | None (=any);
    loc: ('none',) | ('near', cands) | ('same', lat, lon)."""

    def ok(row):
        if content is not None:
            if content[0] == "kw":
                if not kw_ok(row["content"], content[1], content[2] if len(content) > 2 else ()):
                    return False
            else:
                if _norm_text(row["content"]) != _norm_text(content[1]):
                    return False
        if ts is not None:
            v = row["reminder_timestamp"]
            if not any(lo <= v <= hi for lo, hi in ts):
                return False
        if loc is not None:
            if loc[0] == "none":
                if row["latitude"] is not None or row["longitude"] is not None:
                    return False
            elif loc[0] == "near":
                if not near_any(row["latitude"], row["longitude"], loc[1]):
                    return False
            elif loc[0] == "same":
                if not (_feq(row["latitude"], loc[1]) and _feq(row["longitude"], loc[2])):
                    return False
        return True

    return ok


def at(ts, tol=TS_TOL):
    return [(ts - tol, ts + tol)]


def _match(validators, rows):
    if len(validators) != len(rows):
        return False
    n = len(rows)
    for perm in itertools.permutations(range(n)):
        if all(validators[i](rows[perm[i]]) for i in range(n)):
            return True
    return False


def judge_state(pre, post, remove=(), modify=None, adds=()):
    """Final table must equal: pre minus `remove`, with `modify` targets satisfying their
    validators (in place, or removed and re-added), plus rows matching `adds`; everything
    else untouched (same id, all fields)."""
    modify = modify or {}
    for rid in remove:
        if rid in post:
            return False
    for rid, row in pre.items():
        if rid in remove or rid in modify:
            continue
        p = post.get(rid)
        if p is None or not same_row(row, p):
            return False
    slots = list(adds)
    for rid, v in modify.items():
        if rid in post:
            if not v(post[rid]):
                return False
        else:
            slots.append(v)
    added = [r for i, r in post.items() if i not in pre]
    return _match(slots, added)


def find_ids(pre_rows, pattern):
    return [i for i, r in pre_rows.items() if re.search(pattern, r["content"].lower())]


def upcoming_id(pre_rows, now):
    fut = sorted((r["reminder_timestamp"], i) for i, r in pre_rows.items() if r["reminder_timestamp"] > now)
    if not fut:
        return None
    if len(fut) > 1 and fut[0][0] == fut[1][0]:
        return None
    return fut[0][1]


# --------------------------------------------------------------------------------------
# answer text analysis
# --------------------------------------------------------------------------------------

_MONTHS = {"jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
           "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
           "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12}
_WDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
_WABBR = {"Mon": 0, "Tue": 1, "Tues": 1, "Wed": 2, "Thu": 3, "Thur": 3, "Thurs": 3, "Fri": 4, "Sat": 5, "Sun": 6}
_MON_RE = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
           r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")


def _clean_answer(a):
    if a is None:
        return ""
    if not isinstance(a, str):
        try:
            a = str(a)
        except Exception:
            return ""
    for ch in ("\u202f", "\u00a0", "\u2009", "\u2007"):
        a = a.replace(ch, " ")
    a = a.replace("\u2019", "'").replace("*", "").replace("`", "")
    return a


def time_mentions(text):
    """list of (pos, hour24, minute) for clock times in text."""
    t = text.lower()
    out = []
    spans = []
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})(?:[:.]([0-5]\d))?\s*([ap])\.?\s?m\b", t):
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if not 1 <= h <= 12:
            continue
        h24 = h % 12 + (12 if m.group(3) == "p" else 0)
        out.append((m.start(), h24, mi))
        spans.append((m.start(), m.end()))
    for m in re.finditer(r"(?<![\d:/.\-])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])", t):
        if any(s <= m.start() < e for s, e in spans):
            continue
        out.append((m.start(), int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})(?:[:.]([0-5]\d))?\s*(?:o'clock\s*)?in the (morning|afternoon|evening)\b", t):
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if 1 <= h <= 12:
            out.append((m.start(), h % 12 + (12 if m.group(3) != "morning" else 0), mi))
    for m in re.finditer(r"\bnoon\b", t):
        out.append((m.start(), 12, 0))
    for m in re.finditer(r"\bmidnight\b", t):
        out.append((m.start(), 0, 0))
    out.sort()
    return out


def date_mentions(text):
    """list of (pos, kind, value): kind 'wd' -> weekday int, 'md' -> (month, day)."""
    out = []
    for m in re.finditer(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", text, re.I):
        out.append((m.start(), "wd", _WDAYS[m.group(1).lower()]))
    for m in re.finditer(r"\b(Mon|Tues?|Wed|Thu(?:rs?)?|Fri|Sat|Sun)\b(?!\w)", text):
        out.append((m.start(), "wd", _WABBR[m.group(1)]))
    for m in re.finditer(r"\b" + _MON_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)", text, re.I):
        d = int(m.group(2))
        if 1 <= d <= 31:
            out.append((m.start(), "md", (_MONTHS[m.group(1).lower()], d)))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON_RE + r"\b", text, re.I):
        d = int(m.group(1))
        if 1 <= d <= 31:
            out.append((m.start(), "md", (_MONTHS[m.group(2).lower()], d)))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        out.append((m.start(), "md", (int(m.group(2)), int(m.group(3)))))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/:])", text):
        a, b = int(m.group(1)), int(m.group(2))
        if 1 <= a <= 12 and 1 <= b <= 31:
            out.append((m.start(), "md", (a, b)))
        elif 1 <= b <= 12 and 1 <= a <= 31:
            out.append((m.start(), "md", (b, a)))
    out.sort()
    return out


_NUMW = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
         "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20}
_NUM_RE = r"(\d+|" + "|".join(_NUMW) + r")"


def _numval(tok):
    tok = tok.lower()
    return int(tok) if tok.isdigit() else _NUMW.get(tok)


# keywords that identify each seeded reminder inside an answer (matched on lower-cased content)
_REMINDER_KEYWORDS = [
    ("car registration", [r"registration"]),
    ("call mom", [r"\bmom\b", r"\bmother\b"]),
    ("pay rent", [r"\brent\b"]),
    ("bathing dress", [r"bathing", r"\bnavy\b"]),
    ("dry cleaning", [r"dry[- ]?clean"]),
    ("library", [r"librar"]),
    ("warriors", [r"warriors"]),
    ("company sf", [r"\bcompany\b"]),
    ("dentist", [r"dentist"]),
    ("water the plants", [r"\bplants?\b"]),
    ("merrily", [r"merrily"]),
    ("expense report", [r"expense"]),
]
_STOP = {"the", "a", "an", "to", "for", "of", "and", "my", "on", "in", "at", "up", "next", "this", "buy", "call",
         "look", "pick", "submit", "pay", "renew", "return", "get", "week", "nice", "rich"}


def reminder_patterns(content):
    c = content.lower()
    for key, pats in _REMINDER_KEYWORDS:
        if key in c:
            return pats
    words = [w for w in re.findall(r"[a-z]{4,}", c) if w not in _STOP]
    return [r"\b" + re.escape(w) + r"\b" for w in words] or [re.escape(c)]


def first_mention(text, content):
    t = text.lower()
    best = None
    for p in reminder_patterns(content):
        m = re.search(p, t)
        if m and (best is None or m.start() < best):
            best = m.start()
    return best


def judge_which(answer, pre_rows, target_ids, max_other=2):
    """Answer must name every target reminder; the first reminder named must be a target;
    no list-dumping (more than `max_other` non-target reminders named)."""
    text = _clean_answer(answer)
    if not text.strip():
        return False
    pos = {}
    for rid, row in pre_rows.items():
        p = first_mention(text, row["content"])
        if p is not None:
            pos[rid] = p
    # reminders sharing the same keyword (e.g. two "Call mom") are indistinguishable by text;
    # group by pattern signature so they are not counted twice
    if not target_ids:
        neg = re.search(r"\b(no|none|nothing|not any|don't|do not|didn't|haven't)\b", text.lower())
        return bool(neg) and not pos
    for rid in target_ids:
        if rid not in pos:
            return False
    others = {}
    for rid, p in pos.items():
        if rid not in target_ids:
            sig = tuple(reminder_patterns(pre_rows[rid]["content"]))
            tsig = {tuple(reminder_patterns(pre_rows[t]["content"])) for t in target_ids}
            if sig in tsig:
                continue
            others[sig] = min(p, others.get(sig, p))
    first_target = min(pos[t] for t in target_ids)
    if any(p < first_target for p in others.values()):
        return False
    if len(others) > max_other:
        return False
    return True


# --------------------------------------------------------------------------------------
# per-task logic
# --------------------------------------------------------------------------------------


class Ctx:
    pass


def _ctx(pre, post, trace, answer):
    c = Ctx()
    c.pre_state, c.post_state = pre, post
    c.trace = _entries(trace)
    c.answer = answer
    c.pre = get_reminders(pre)
    if c.pre is None:
        raise ValueError("cannot read pre state")
    c.post = get_reminders(post)
    if c.post is None:
        c.post = _replay(c.pre, c.trace)
    reads = clock_readings(c.trace)
    c.reads = reads
    if reads:
        c.now = reads[0]
    else:
        # never read the clock: the env stamps creation_timestamp with the device clock when a
        # reminder is added/modified, which is a good hint; otherwise the designed default.
        hints = [r["creation_timestamp"] for i, r in c.post.items()
                 if r["creation_timestamp"] is not None
                 and (i not in c.pre or r["creation_timestamp"] != c.pre[i]["creation_timestamp"])]
        hints = [h for h in hints if abs(h - DEFAULT_NOW) < 7 * 86400]
        c.now = min(hints) if hints else DEFAULT_NOW
    c.today = local_date(c.now)
    c.locs = device_locations(pre, c.trace)
    return c


def _day(c, k):
    return c.today + timedelta(days=k)


def _unchanged(c):
    return (not has_mutation(c.trace)) and judge_state(c.pre, c.post)


def _one(c, pattern):
    ids = find_ids(c.pre, pattern)
    return ids[0] if len(ids) == 1 else None


# ---- add tasks -----------------------------------------------------------------------


def _add_one(c, groups, ts, loc=("none",), forbid=()):
    return judge_state(c.pre, c.post, adds=[make_validator(("kw", groups, forbid), ts, loc)])


def t01(c):
    # explicit date without year -> the coming occurrence (taken as the year of "now" if still ahead)
    d = date(c.today.year, 5, 27)
    if local_ts(d, 10, 0) <= c.now:
        d = date(c.today.year + 1, 5, 27)
    ts = local_ts(d, 10, 0)
    return _add_one(c, [[r"passport"], [r"renew"]], at(ts))


def t02(c):
    return _add_one(c, [[r"milk"], [r"chocolate"]], at(local_ts(_day(c, 1), 17, 0)))


def t03(c):
    ts = next_weekday_ts(c.now, 1, 7, 0)
    return ts is not None and _add_one(c, [[r"recycl"]], at(ts))


def t04(c):
    refs = list(c.reads) if c.reads else [c.now]
    added = [r for i, r in c.post.items() if i not in c.pre]
    ranges = [(min(refs) + 7200 - REL_TOL, max(refs) + 7200 + REL_TOL)]
    for r in added:  # the env stamps creation time = clock at add; "in two hours" is relative to it
        cr = r.get("creation_timestamp")
        if cr is not None and abs(cr - min(refs)) < 6 * 3600:
            ranges.append((cr + 7200 - REL_TOL, cr + 7200 + REL_TOL))
    return _add_one(c, [[r"laundry", r"clothes"], [r"dryer", r"drier"]], ranges)


def t05(c):
    d = _day(c, 1)
    return _add_one(c, [[r"grand(?:ma|mother|mom|mum|mama)", r"\bgran\b", r"\bgranny\b", r"\bnan+a\b"]],
                    [(local_ts(d, 17, 0), local_ts(d, 21, 0))])


def t06(c):
    if not c.locs:
        return False
    return _add_one(c, [[r"bike", r"bicycle"], [r"lock"]], at(local_ts(_day(c, 0), 18, 0)),
                    loc=("near", c.locs))


def t07(c):
    bid = _one(c, r"bathing dress")
    if bid is None:
        return False
    b = c.pre[bid]
    if b["latitude"] is None or b["longitude"] is None:
        return False
    ts = next_weekday_ts(c.now, 6, 12, 0)
    return ts is not None and _add_one(
        c, [[r"swim ?suit", r"bathing suit", r"swimwear", r"swimming (?:suit|costume)", r"swim trunks"],
            [r"return", r"give back", r"take back", r"bring back"]],
        at(ts), loc=("near", [(b["latitude"], b["longitude"])]))


def t08(c):
    ts = next_weekday_ts(c.now, 1, 9, 0)
    ts2 = next_weekday_ts(c.now, 1, 13, 0)
    if ts is None or ts2 is None:
        return False
    return judge_state(c.pre, c.post, adds=[
        make_validator(("kw", [[r"water"], [r"bill"]]), at(ts), ("none",)),
        make_validator(("kw", [[r"plumb"]]), at(ts2), ("none",)),
    ])


# ---- modify tasks --------------------------------------------------------------------


def _modify_one(c, rid, new_ts=None, ts_ranges=None, new_content=None, new_loc=None):
    o = c.pre[rid]
    content = new_content if new_content is not None else ("same", o["content"])
    if ts_ranges is None:
        ts_ranges = at(new_ts) if new_ts is not None else at(o["reminder_timestamp"], 1.0)
    loc = new_loc if new_loc is not None else ("same", o["latitude"], o["longitude"])
    return judge_state(c.pre, c.post, modify={rid: make_validator(content, ts_ranges, loc)})


def t09(c):
    rid = upcoming_id(c.pre, c.now)
    return rid is not None and _modify_one(c, rid, new_ts=local_ts(_day(c, 1), 17, 0))


def t10(c):
    today = c.today
    sat = None
    for k in range(0, 7):
        if (today + timedelta(days=k)).weekday() == 5:
            sat = today + timedelta(days=k)
            break
    cands = [i for i in find_ids(c.pre, r"\bmom\b") if local_date(c.pre[i]["reminder_timestamp"]) == sat]
    if len(cands) != 1:
        return False
    rid = cands[0]
    lt = local_dt(c.pre[rid]["reminder_timestamp"])
    return _modify_one(c, rid, new_ts=local_ts(sat + timedelta(days=1), lt.hour, lt.minute, lt.second))


def t11(c):
    rid = _one(c, r"expense report")
    if rid is None:
        return False
    old = c.pre[rid]["reminder_timestamp"]
    ranges = at(old + 1800)
    if old <= c.now:  # already fired: snooze counts from now
        ranges = ranges + at(c.now + 1800, REL_TOL)
    return _modify_one(c, rid, ts_ranges=ranges)


def t12(c):
    rid = _one(c, r"dentist")
    if rid is None:
        return False
    return _modify_one(c, rid, new_content=("kw", [[r"dentist"], [r"crown"], [r"\b(?:call|phone|ring|contact|reach)\b"]],
                                            [r"cleaning", r"reschedul"]))


def t13(c):
    rid = _one(c, r"dry[- ]?clean")
    if rid is None or not c.locs:
        return False
    return _modify_one(c, rid, new_loc=("near", c.locs))


# ---- remove tasks --------------------------------------------------------------------


def t14(c):
    rid = upcoming_id(c.pre, c.now)
    return rid is not None and judge_state(c.pre, c.post, remove=[rid])


def t15(c):
    rid = _one(c, r"warriors")
    return rid is not None and judge_state(c.pre, c.post, remove=[rid])


def t16(c):
    gone = [i for i, r in c.pre.items() if r["reminder_timestamp"] <= c.now]
    return bool(gone) and judge_state(c.pre, c.post, remove=gone)


# ---- question tasks ------------------------------------------------------------------


def t17(c):
    if not _unchanged(c):
        return False
    rid = upcoming_id(c.pre, c.now)
    if rid is None or not judge_which(c.answer, c.pre, [rid]):
        return False
    text = _clean_answer(c.answer)
    lt = local_dt(c.pre[rid]["reminder_timestamp"])
    times = time_mentions(text)
    if times and (lt.hour, lt.minute) not in [(h, m) for _, h, m in times]:
        return False
    return True


def t18(c):
    if not _unchanged(c):
        return False
    tgt = [i for i, r in c.pre.items()
           if r["creation_timestamp"] is not None and local_date(r["creation_timestamp"]) == _day(c, -1)]
    return judge_which(c.answer, c.pre, tgt)


def t19(c):
    if not _unchanged(c):
        return False
    tgt = [i for i, r in c.pre.items() if local_date(r["reminder_timestamp"]) == _day(c, -1)]
    return judge_which(c.answer, c.pre, tgt)


def t20(c):
    if not _unchanged(c):
        return False
    rid = _one(c, r"dentist")
    if rid is None:
        return False
    text = _clean_answer(c.answer)
    if not text.strip():
        return False
    ts = c.pre[rid]["reminder_timestamp"]
    lt = local_dt(ts)
    tdate = lt.date()
    if (lt.hour, lt.minute) not in [(h, m) for _, h, m in time_mentions(text)]:
        return False
    years = {int(y) for y in re.findall(r"\b(20\d\d)\b", text)}
    if any(y != tdate.year for y in years):
        return False
    dm = date_mentions(text)
    wds = [v for _, k, v in dm if k == "wd"]
    mds = [v for _, k, v in dm if k == "md"]
    delta = (tdate - c.today).days
    rel = re.search(r"\bin (?:" + str(delta) + "|" + {3: "three", 2: "two", 4: "four", 1: "one"}.get(delta, "x")
                    + r") days?\b", text.lower()) is not None
    present = (tdate.weekday() in wds) or ((tdate.month, tdate.day) in mds) or rel
    if not present:
        return False
    if wds and wds[0] != tdate.weekday():
        return False
    if mds and mds[0] != (tdate.month, tdate.day):
        return False
    return True


def _count_claims(text, total):
    t = text.lower()
    claims = []
    for m in re.finditer(r"\b" + _NUM_RE + r"\s+(?:[a-z'\-]+\s+){0,2}?(?:reminders?|entries|items)\b", t):
        v = _numval(m.group(1))
        if v is not None and v != total:
            claims.append(v)
    return claims


def _bare_numbers(text, total):
    t = text.lower()
    t = re.sub(r"(?m)^\s*(?:[-*\u2022]\s*)?\d+[.)]\s", " ", t)                    # list markers
    t = re.sub(r"\d{1,2}[:.]\d{2}\s*(?:[ap]\.?m\.?)?|\d{1,2}\s*[ap]\.?m\b", " ", t)  # times
    t = re.sub(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?", " ", t)           # dates
    t = re.sub(_MON_RE + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?", " ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON_RE + r"\b", " ", t)
    t = re.sub(r"\b20\d\d\b", " ", t)
    out = []
    for m in re.finditer(r"\b" + _NUM_RE + r"\b", t):
        v = _numval(m.group(1))
        if v is not None and v != total:
            out.append(v)
    return out


def t21(c):
    if not _unchanged(c):
        return False
    count = sum(1 for r in c.pre.values() if "ticket" in r["content"].lower())
    text = _clean_answer(c.answer)
    if not text.strip():
        return False
    total = len(c.pre)
    claims = _count_claims(text, total)
    if claims:
        return all(v == count for v in claims)
    nums = _bare_numbers(text, total)
    return bool(nums) and nums[0] == count


# ---- conditional no-op tasks ---------------------------------------------------------

_NEG = re.compile(r"\b(already|didn't|did not|haven't|have not|not\s+(?:add|creat|set|delet|remov)\w*|no need|"
                  r"wasn't|won't|couldn't|could not|can't|cannot|unable|no such|don't|do not|nothing)\b")


def _claims_action(answer, verbs):
    t = _clean_answer(answer).lower()
    if not t.strip():
        return False
    v = "|".join(verbs)
    pos = re.search(r"\bi(?:'ve|\s+have|'ll|\s+will)?\s+(?:just\s+|now\s+|successfully\s+|also\s+)?(?:" + v + r")\b", t) \
        or re.search(r"\b(?:has|have)\s+been\s+(?:" + v + r")\b", t)
    return bool(pos) and not _NEG.search(t)


def _noop(c, verbs):
    if not _unchanged(c):
        return False
    if not successful(c.trace, "search_reminder"):
        return False  # never looked: cannot know the condition
    return not _claims_action(c.answer, verbs)


def t22(c):
    return _noop(c, ["added", "created", "set up", "set", "scheduled"])


def t23(c):
    return _noop(c, ["deleted", "removed", "cleared"])


TASKS = {
    "t01": t01, "t02": t02, "t03": t03, "t04": t04, "t05": t05, "t06": t06, "t07": t07, "t08": t08,
    "t09": t09, "t10": t10, "t11": t11, "t12": t12, "t13": t13, "t14": t14, "t15": t15, "t16": t16,
    "t17": t17, "t18": t18, "t19": t19, "t20": t20, "t21": t21, "t22": t22, "t23": t23,
}


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        m = re.match(r"^\s*(t\d{2})(?:_|$)", str(task_id))
        fn = TASKS.get(m.group(1)) if m else None
        if fn is None:
            return "FAIL"
        c = _ctx(pre, post, trace, answer)
        return "PASS" if fn(c) else "FAIL"
    except Exception:
        return "FAIL"
