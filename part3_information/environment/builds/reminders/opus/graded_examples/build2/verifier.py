"""Grader for the reminder-app tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Three layers, all must hold:
  1. integrity  - nothing outside the reminder table changed, and the post reminder
                  table is exactly what the successful calls in the trace produce
                  from the pre-state (catches edited/forged states);
  2. outcome    - the reminder table changed exactly as the user asked (targets
                  derived from the pre-state and the frozen clock), nothing else;
  3. answer     - for questions, the final answer names the right reminder(s) /
                  count / time and states no wrong time, weekday or date; for the
                  conditional no-op tasks, it must not claim an action that did not
                  happen.

Standard library only, deterministic, never raises.
"""

from __future__ import annotations

import calendar
import datetime as _dt
import math
import re

DEFAULT_NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 America/Los_Angeles (frozen device clock)
TIME_TOL = 60.0  # requested reminder time must be within +-60 s (same minute)
SAME_TOL = 1.0  # "unchanged" timestamp tolerance
LOC_TOL_M = 100.0  # requested location must be within 100 m
NUM_TOL = 1e-3  # numeric tolerance when comparing replayed and post states
FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


# ---------------------------------------------------------------------------
# America/Los_Angeles (US DST rules)
# ---------------------------------------------------------------------------

_STD, _DST = -8 * 3600, -7 * 3600


def _nth_weekday(year, month, weekday, n):
    if n > 0:
        first = _dt.date(year, month, 1).weekday()
        return 1 + (weekday - first) % 7 + 7 * (n - 1)
    last_day = calendar.monthrange(year, month)[1]
    last = _dt.date(year, month, last_day).weekday()
    return last_day - (last - weekday) % 7


def _dst_bounds(year):
    SUN = 6
    if year >= 2007:
        s, e = (3, _nth_weekday(year, 3, SUN, 2)), (11, _nth_weekday(year, 11, SUN, 1))
    elif year >= 1987:
        s, e = (4, _nth_weekday(year, 4, SUN, 1)), (10, _nth_weekday(year, 10, SUN, -1))
    elif year >= 1976 or 1967 <= year <= 1973:
        s, e = (4, _nth_weekday(year, 4, SUN, -1)), (10, _nth_weekday(year, 10, SUN, -1))
    elif year == 1975:
        s, e = (2, 23), (10, 26)
    elif year == 1974:
        s, e = (1, 6), (10, 27)
    else:
        return None
    return (calendar.timegm((year, s[0], s[1], 2, 0, 0)) - _STD,
            calendar.timegm((year, e[0], e[1], 2, 0, 0)) - _DST)


def _is_dst(ts):
    year = _dt.datetime.fromtimestamp(math.floor(ts), _dt.timezone.utc).year
    for y in (year - 1, year, year + 1):
        b = _dst_bounds(y)
        if b and b[0] <= ts < b[1]:
            return True
    return False


def _local(ts) -> _dt.datetime:
    whole = math.floor(ts)
    return _dt.datetime(1970, 1, 1) + _dt.timedelta(seconds=whole + (_DST if _is_dst(whole) else _STD))


def _to_ts(local: _dt.datetime) -> float:
    naive = calendar.timegm(local.timetuple())
    t_dst, t_std = naive - _DST, naive - _STD
    if _is_dst(t_dst):
        return float(t_dst)
    return float(t_std)


def _at_local(day: _dt.date, hour: int, minute: int = 0) -> float:
    return _to_ts(_dt.datetime(day.year, day.month, day.day, hour, minute))


def _next_weekday(today: _dt.date, iso_wd: int, allow_today: bool = False) -> _dt.date:
    delta = (iso_wd - today.isoweekday()) % 7
    if delta == 0 and not allow_today:
        delta = 7
    return today + _dt.timedelta(days=delta)


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------


def _num(v):
    if v is None or isinstance(v, bool):
        return v if v is None else None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip())
        except ValueError:
            return v
    return v


def _row(r) -> dict:
    r = r if isinstance(r, dict) else {}
    return {
        "content": r.get("content"),
        "creation_timestamp": _num(r.get("creation_timestamp")),
        "reminder_timestamp": _num(r.get("reminder_timestamp")),
        "latitude": _num(r.get("latitude")),
        "longitude": _num(r.get("longitude")),
    }


def _table(state):
    rem = state["REMINDER"]
    seed = rem.get("seed") or {}
    new = rem.get("new") or []
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("bad reminder table")
    return {rid: _row(r) for rid, r in seed.items()}, [_row(r) for r in new]


def _val_eq(a, b, tol=NUM_TOL) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= tol
    return a == b


def _row_eq(a, b, tol=NUM_TOL) -> bool:
    return all(_val_eq(a.get(f), b.get(f), tol) for f in FIELDS)


def _match_lists(xs, ys, eq):
    """Perfect bipartite matching between xs and ys under predicate eq(x, y)."""
    if len(xs) != len(ys):
        return False
    n = len(xs)
    adj = [[j for j in range(n) if eq(xs[i], ys[j])] for i in range(n)]
    match_y = [-1] * n

    def try_i(i, seen):
        for j in adj[i]:
            if j in seen:
                continue
            seen.add(j)
            if match_y[j] == -1 or try_i(match_y[j], seen):
                match_y[j] = i
                return True
        return False

    return all(try_i(i, set()) for i in range(n))


def _multiset_diff(post_rows, pre_rows):
    """(added, missing): rows of post not matched by pre, rows of pre not in post."""
    remaining = list(post_rows)
    missing = []
    for r in pre_rows:
        idx = next((i for i, x in enumerate(remaining) if _row_eq(r, x)), None)
        if idx is None:
            missing.append(r)
        else:
            remaining.pop(idx)
    return remaining, missing


def _find_now(state) -> float:
    if isinstance(state, dict):
        for key in ("NOW", "now", "CLOCK", "current_timestamp"):
            v = state.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v)
            if isinstance(v, dict):
                for k2 in ("now", "timestamp", "current_timestamp"):
                    v2 = v.get(k2)
                    if isinstance(v2, (int, float)) and not isinstance(v2, bool):
                        return float(v2)
        sb = state.get("SANDBOX")
        if isinstance(sb, dict):
            for k2 in ("now", "timestamp", "current_timestamp"):
                v2 = sb.get(k2)
                if isinstance(v2, (int, float)) and not isinstance(v2, bool):
                    return float(v2)
    return DEFAULT_NOW


# ---------------------------------------------------------------------------
# Layer 1: integrity (static parts unchanged, reminder table explained by trace)
# ---------------------------------------------------------------------------


def _integrity(pre, post) -> bool:
    if set(pre) != set(post):
        return False
    for key in pre:
        if key != "REMINDER" and pre[key] != post[key]:
            return False
    pr, po = pre["REMINDER"], post["REMINDER"]
    if set(pr) != set(po) or pr.get("columns") != po.get("columns"):
        return False
    if sorted(map(str, pr.get("id_anomalies") or [])) != sorted(map(str, po.get("id_anomalies") or [])):
        return False
    return True


def _entry_ok(e) -> bool:
    ok = e.get("ok")
    if ok is None:
        ok = e.get("error") in (None, "")
    return ok is True


def _replay(pre_seed, pre_new, trace, now, null_is_given=True):
    rows = [[rid, dict(r)] for rid, r in pre_seed.items()]
    rows += [[("__pre_new__", i), dict(r)] for i, r in enumerate(pre_new)]
    for i, e in enumerate(trace if isinstance(trace, list) else []):
        if not isinstance(e, dict) or not _entry_ok(e):
            continue
        tool = e.get("tool")
        args = e.get("args") if isinstance(e.get("args"), dict) else {}
        if tool == "add_reminder":
            res = e.get("result")
            rid = res if isinstance(res, str) else ("__added__", i)
            rows.append([rid, {
                "content": args.get("content"),
                "creation_timestamp": float(now),
                "reminder_timestamp": _num(args.get("reminder_timestamp")),
                "latitude": _num(args.get("latitude")),
                "longitude": _num(args.get("longitude")),
            }])
        elif tool == "modify_reminder":
            rid = args.get("reminder_id")
            for target in [x for x in rows if x[0] == rid]:
                for f in ("content", "reminder_timestamp", "latitude", "longitude"):
                    if f not in args or args[f] == "NOT_GIVEN":
                        continue
                    if args[f] is None and (f in ("content", "reminder_timestamp") or not null_is_given):
                        continue  # null treated as "not given"
                    target[1][f] = args[f] if f == "content" else _num(args[f])
                target[1]["creation_timestamp"] = float(now)
        elif tool == "remove_reminder":
            rid = args.get("reminder_id")
            rows = [x for x in rows if x[0] != rid]
    seed = {rid: r for rid, r in rows if not isinstance(rid, tuple) and rid in pre_seed}
    new = [r for rid, r in rows if isinstance(rid, tuple) or rid not in pre_seed]
    return seed, new


def _consistent(pre_seed, pre_new, post_seed, post_new, trace, now) -> bool:
    """The post reminder table equals the replay of the trace's successful calls.

    An explicit null latitude/longitude in modify_reminder is accepted under either
    reading (clear the location / argument not given)."""
    for null_is_given in (True, False):
        seed, new = _replay(pre_seed, pre_new, trace, now, null_is_given)
        if (set(seed) == set(post_seed)
                and all(_row_eq(seed[k], post_seed[k]) for k in seed)
                and _match_lists(new, post_new, _row_eq)):
            return True
    return False


# ---------------------------------------------------------------------------
# Layer 2: outcome
# ---------------------------------------------------------------------------


def _norm_content(s) -> str:
    s = str(s or "").lower().replace("’", "'")
    s = re.sub(r"[^a-z0-9']+", " ", s)
    return " ".join(s.split())


def _haversine_m(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000.0 * math.asin(min(1.0, math.sqrt(a)))


def _is_num(v):
    return isinstance(v, float)


def _time_is(r, target, tol=TIME_TOL):
    ts = r.get("reminder_timestamp")
    return _is_num(ts) and abs(ts - target) < tol


def _no_loc(r):
    return r.get("latitude") is None and r.get("longitude") is None


def _loc_near(r, lat, lon):
    a, b = r.get("latitude"), r.get("longitude")
    return _is_num(a) and _is_num(b) and _haversine_m(a, b, lat, lon) <= LOC_TOL_M


def _same_loc(r, old):
    if old.get("latitude") is None or old.get("longitude") is None:
        return _val_eq(r.get("latitude"), old.get("latitude")) and _val_eq(r.get("longitude"), old.get("longitude"))
    return _val_eq(r.get("latitude"), old.get("latitude"), 1e-6) and _val_eq(r.get("longitude"), old.get("longitude"), 1e-6)


def _same_content(r, old):
    return isinstance(r.get("content"), str) and _norm_content(r["content"]) == _norm_content(old.get("content"))


def _same_time(r, old):
    return _val_eq(r.get("reminder_timestamp"), old.get("reminder_timestamp"), SAME_TOL)


_NEG_CUE = re.compile(r"\b(not|instead of|rather than|no longer|no more|don't|do not|doesn't|isn't|without)\b")


def _content_has(r, required=(), forbidden=()):
    c = r.get("content")
    if not isinstance(c, str):
        return False
    t = _norm_content(c)
    for pat in required:
        if not re.search(pat, t):
            return False
    for pat in forbidden:
        for m in re.finditer(pat, t):
            before = t[max(0, m.start() - 40):m.start()]
            if not _NEG_CUE.search(before):
                return False
    return True


class _Spec:
    def __init__(self):
        self.removed = set()  # seed ids that must be removed
        self.modified = {}  # seed id -> predicate(new_row, old_row)
        self.new = []  # predicates for added rows (one-to-one)
        self.answer = None  # callable(text_or_None) -> bool


def _check_outcome(pre_seed, pre_new, post_seed, post_new, spec: _Spec) -> bool:
    if any(rid not in pre_seed for rid in post_seed):
        return False
    added, missing = _multiset_diff(post_new, pre_new)
    if missing:
        return False
    removed = {rid for rid in pre_seed if rid not in post_seed}
    changed = {rid for rid in post_seed if not _row_eq(pre_seed[rid], post_seed[rid])}
    for rid in changed:
        pred = spec.modified.get(rid)
        if pred is None or not pred(post_seed[rid], pre_seed[rid]):
            return False
    pool = list(added)
    for rid, pred in spec.modified.items():
        if rid in changed:
            continue
        if rid in removed:  # accepted: deleted and re-created with the requested change
            idx = next((i for i, r in enumerate(pool) if pred(r, pre_seed[rid])), None)
            if idx is None:
                return False
            pool.pop(idx)
            continue
        return False
    for rid in removed:
        if rid not in spec.modified and rid not in spec.removed:
            return False
    if not spec.removed <= removed:
        return False
    return _match_lists(pool, spec.new, lambda row, pred: pred(row))


# ---------------------------------------------------------------------------
# Layer 3: answer analysis
# ---------------------------------------------------------------------------

_MENTIONS = {
    "look for company sf tickets": r"company\s*sf|\bcompany\b",
    "buy tickets for merrily next week": r"merrily",
    "buy a nice rich navy bathing dress": r"bathing|\bnavy\b|\bdress\b",
    "return library books": r"library|\bbooks?\b",
    "submit expense report": r"expense",
    "pick up dry cleaning": r"dry[\s-]*clean",
    "call mom": r"\bmom\b|\bmother\b|\bmum\b|\bmommy\b",
    "water the plants": r"\bplants?\b|\bwatering\b",
    "call the dentist to reschedule the cleaning": r"dentist|dental",
    "buy tickets for the warriors game": r"warriors",
    "renew car registration": r"registration|\bcar\b",
    "pay rent": r"\brent\b",
}
_GENERIC = {
    "buy", "call", "pick", "look", "return", "renew", "submit", "tickets", "ticket", "game",
    "next", "week", "the", "for", "and", "with", "about", "reminder", "remind", "get", "take",
    "make", "check", "your", "from", "this", "that", "some", "nice", "rich", "pay",
}

_HOURW = r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_UNITS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
_TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
          "eighteen", "nineteen"]
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
_MINW = (r"((?:oh|o)\s+(?:one|two|three|four|five|six|seven|eight|nine)|ten|eleven|twelve|thirteen|"
         r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
         r"(?:twenty|thirty|forty|fifty)(?:[\s-](?:one|two|three|four|five|six|seven|eight|nine))?)")
_PERIOD = r"(in the morning|this morning|in the afternoon|this afternoon|in the evening|this evening|at night|tonight)"
_NUMWORDS = {w: i + 1 for i, w in enumerate(_UNITS)}
_NUMWORDS.update({w: 10 + i for i, w in enumerate(_TEENS)})
_NUMWORDS.update({"zero": 0, "twenty": 20, "no": 0, "a single": 1, "single": 1})


def _word_num(w):
    w = w.strip().replace("-", " ")
    w = re.sub(r"\s+", " ", w)
    if re.fullmatch(r"\d+", w):
        return int(w)
    if w.startswith("oh ") or w.startswith("o "):
        return _NUMWORDS.get(w.split(" ", 1)[1])
    if w in _NUMWORDS:
        return _NUMWORDS[w]
    parts = w.split(" ")
    if parts[0] in _TENS:
        if len(parts) == 1:
            return _TENS[parts[0]]
        if len(parts) == 2 and parts[1] in _UNITS:
            return _TENS[parts[0]] + _UNITS.index(parts[1]) + 1
    return None


_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9,
    "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
_MONTH_RE = (r"(january|february|march|april|may|june|july|august|september|october|november|"
             r"december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)")
_WEEKDAYS = {
    "monday": 1, "mon": 1, "tuesday": 2, "tue": 2, "tues": 2, "wednesday": 3, "wed": 3,
    "weds": 3, "thursday": 4, "thu": 4, "thur": 4, "thurs": 4, "friday": 5, "fri": 5,
    "saturday": 6, "sat": 6, "sunday": 7, "sun": 7,
}


def _prep(text: str) -> str:
    t = str(text).lower()
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = t.replace("–", "-").replace("—", "-").replace(" ", " ").replace(" ", " ")
    t = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", t)
    return t


_BAD_NOW = "badnowstatement"


class _Facts:
    def __init__(self):
        self.bad = False  # contains a false statement of the current date/time
        self.times = []  # (hour, minute, mode) mode in am|pm|24|amb
        self.weekdays = []  # iso weekday
        self.dates = []  # (year|None, month|None, day)
        self.date_items = []  # (span, (year|None, month|None, day))
        self.pairs = []  # (iso weekday, (year|None, month|None, day)) written next to each other
        self.rel_days = []  # day offsets relative to today
        self.spans = []


_FILL = "#"  # filler for blanked spans: neither whitespace nor a word character


def _blank(text, spans):
    chars = list(text)
    for a, b in spans:
        for i in range(a, b):
            chars[i] = _FILL
    return "".join(chars)


def _period_mode(rest: str):
    m = re.match(r"\s*(?:o'?\s?clock\s*)?,?\s*" + _PERIOD, rest)
    if not m:
        return None
    return "am" if "morning" in m.group(1) else "pm"


def _extract_facts(text: str) -> _Facts:
    f = _Facts()
    work = text
    if _BAD_NOW in work:
        f.bad = True
        work = work.replace(_BAD_NOW, _FILL * len(_BAD_NOW))

    def add_time(h, mi, mode, span):
        if h is None or mi is None or not (0 <= mi <= 59):
            return
        if mode in ("am", "pm", "amb") and not (1 <= h <= 12):
            if mode == "amb" and 0 <= h <= 23:
                mode = "24"
            else:
                return
        if mode == "24" and not (0 <= h <= 23):
            return
        f.times.append((h, mi, mode))
        f.spans.append(span)

    def run(pattern, handler):
        nonlocal work
        spans = []
        for m in re.finditer(pattern, work):
            if handler(m):
                spans.append(m.span())
        work = _blank(work, spans)

    # 10:30 am / 10.30 pm
    def h1(m):
        add_time(int(m.group(1)), int(m.group(2)), m.group(3), m.span())
        return True
    run(r"\b(\d{1,2})[:.](\d{2})(?::\d{2})?\s*(am|pm)\b", h1)

    # 10:30 / 09:00 / 18:00 (optionally followed by a period phrase)
    def h2(m):
        h, mi = int(m.group(1)), int(m.group(2))
        mode = _period_mode(work[m.end():])
        if mode is None:
            mode = "24" if (m.group(1).startswith("0") or h >= 13 or h == 0) else "amb"
        add_time(h, mi, mode, m.span())
        return True
    run(r"\b(\d{1,2}):(\d{2})(?::\d{2})?\b", h2)

    # 9am / 9 pm
    def h3(m):
        add_time(int(m.group(1)), 0, m.group(2), m.span())
        return True
    run(r"\b(\d{1,2})\s*(am|pm)\b", h3)

    # half past nine / quarter to ten
    def h4(m):
        kind, rel = m.group(1), m.group(2)
        hw = m.group(3)
        h = 12 if hw == "noon" else (0 if hw == "midnight" else _word_num(hw))
        if h is None:
            return False
        mi = 30 if kind == "half" else 15
        if rel in ("to", "til", "till", "of", "before"):
            h, mi = (h - 1) % 12 or 12, 60 - mi
        mode = _period_mode(work[m.end():]) or "amb"
        add_time(h, mi, mode, m.span())
        return True
    run(r"\b(half|quarter|a quarter)\s+(past|after|to|til|till|of|before)\s+(" + _HOURW[1:-1] + r"|\d{1,2}|noon|midnight)\b", h4)

    # nine am / nine thirty pm
    def h5(m):
        add_time(_word_num(m.group(1)), _word_num(m.group(2)) if m.group(2) else 0, m.group(3), m.span())
        return True
    run(r"\b" + _HOURW + r"(?:[\s-]+" + _MINW + r")?\s*(?:o'?\s?clock\s*)?(am|pm)\b", h5)

    # nine o'clock / 9 o'clock
    def h6(m):
        mode = _period_mode(work[m.end():]) or "amb"
        add_time(_word_num(m.group(1)), 0, mode, m.span())
        return True
    run(r"\b(" + _HOURW[1:-1] + r"|\d{1,2})\s+o'?\s?clock\b", h6)

    # nine in the morning / 6 tonight / nine thirty in the evening
    def h7(m):
        mi = _word_num(m.group(2)) if m.group(2) else 0
        mode = "am" if "morning" in m.group(3) else "pm"
        add_time(_word_num(m.group(1)), mi, mode, m.span())
        return True
    run(r"\b(" + _HOURW[1:-1] + r"|\d{1,2})(?:[\s-]+" + _MINW + r")?\s+" + _PERIOD, h7)

    # at nine / at 9 / at nine thirty
    def h8(m):
        mi = _word_num(m.group(2)) if m.group(2) else 0
        mode = _period_mode(work[m.end():]) or "amb"
        add_time(_word_num(m.group(1)), mi, mode, m.span())
        return True
    run(r"\bat\s+(" + _HOURW[1:-1] + r"|\d{1,2})(?:[\s-]+" + _MINW + r")?\b"
        r"(?!\s*(?:[:./-]\d|%|reminders?\b|items?\b|things?\b|days?\b|weeks?\b|hours?\b|minutes?\b|of\b|"
        r"tickets?\b|times?\b|people\b|percent\b|months?\b|years?\b|places?\b|locations?\b))", h8)

    # noon / midnight
    def h9(m):
        add_time(12 if m.group(1) in ("noon", "midday") else 0, 0, "24", m.span())
        return True
    run(r"\b(noon|midday|midnight)\b", h9)

    # ---- dates
    def d1(m):
        mo = _MONTHS[m.group(1)]
        d = int(m.group(2))
        y = int(m.group(3)) if m.group(3) else None
        f.dates.append((y, mo, d))
        f.spans.append(m.span())
        f.date_items.append((m.span(), f.dates[-1]))
        return True
    run(r"\b" + _MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4})\b)?", d1)

    def d2(m):
        f.dates.append((int(m.group(3)) if m.group(3) else None, _MONTHS[m.group(2)], int(m.group(1))))
        f.spans.append(m.span())
        f.date_items.append((m.span(), f.dates[-1]))
        return True
    run(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"\b(?:,?\s+(\d{4})\b)?", d2)

    def d3(m):
        f.dates.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
        f.spans.append(m.span())
        f.date_items.append((m.span(), f.dates[-1]))
        return True
    run(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", d3)

    def d4(m):
        mo, d = int(m.group(1)), int(m.group(2))
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            return False
        y = m.group(3)
        y = None if not y else (int(y) + 2000 if len(y) == 2 else int(y))
        f.dates.append((y, mo, d))
        f.spans.append(m.span())
        f.date_items.append((m.span(), f.dates[-1]))
        return True
    run(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", d4)

    def d5(m):
        f.dates.append((None, None, int(m.group(1))))
        f.spans.append(m.span())
        f.date_items.append((m.span(), f.dates[-1]))
        return True
    run(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", d5)

    # ---- weekdays
    def w1(m):
        wd = _WEEKDAYS[m.group(1)]
        f.weekdays.append(wd)
        f.spans.append(m.span())
        for (a, b), date in f.date_items:
            if (a >= m.end() and re.fullmatch(r"[\s,(-]*(?:the\s+)?", text[m.end():a])) or \
                    (b <= m.start() and re.fullmatch(r"[\s,(-]*", text[b:m.start()])):
                f.pairs.append((wd, date))
        return True
    run(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues|tue|weds|wed|"
        r"thurs|thur|thu|fri|sat|sun)\b\.?", w1)

    # ---- relative days
    def r1(m):
        before = work[max(0, m.start() - 12):m.start()]
        if re.search(r"\b(from|as of|until|till|than|since|before|after)\s*$", before):
            return True
        word = m.group(1)
        off = {"day after tomorrow": 2, "day before yesterday": -2, "tomorrow": 1, "yesterday": -1}.get(word, 0)
        f.rel_days.append(off)
        return True
    run(r"\b(day after tomorrow|day before yesterday|tomorrow|yesterday|today|tonight|this morning|"
        r"this afternoon|this evening)\b", r1)
    return f


def _time_ok(t, allowed_hm) -> bool:
    h, mi, mode = t
    if mode == "am":
        cands = {h % 12}
    elif mode == "pm":
        cands = {h % 12 + 12}
    elif mode == "24":
        cands = {h}
    else:
        cands = {h % 12, h % 12 + 12}
    return any((c, mi) in allowed_hm for c in cands)


def _facts_consistent(f: _Facts, allowed_ts, today: _dt.date) -> bool:
    if f.bad:
        return False
    locs = [_local(ts) for ts in allowed_ts if isinstance(ts, float)]
    hm = {(x.hour, x.minute) for x in locs}
    dates = {x.date() for x in locs}
    wds = {d.isoweekday() for d in dates}
    for t in f.times:
        if not _time_ok(t, hm):
            return False
    for w in f.weekdays:
        if w not in wds:
            return False
    for y, mo, d in f.dates:
        if not any((y is None or y == x.year) and (mo is None or mo == x.month) and d == x.day for x in dates):
            return False
    for off in f.rel_days:
        if today + _dt.timedelta(days=off) not in dates:
            return False
    for wd, (y, mo, d) in f.pairs:  # "Tuesday, May 18" must name the same day twice
        if mo is None:
            same_day = [x for x in dates if x.day == d]
            if same_day and not any(x.isoweekday() == wd for x in same_day):
                return False
            continue
        try:
            if _dt.date(y or today.year, mo, d).isoweekday() != wd:
                return False
        except ValueError:
            return False
    return True


class _Ctx:
    def __init__(self, pre_seed, pre_new, now):
        self.now = now
        self.today = _local(now).date()
        self.rows = [(rid, r) for rid, r in pre_seed.items()]
        self.rows += [(("__pre_new__", i), r) for i, r in enumerate(pre_new)]
        self.patterns = {}
        all_tokens = [set(_norm_content(r.get("content")).split()) for _, r in self.rows]
        for idx, (rid, r) in enumerate(self.rows):
            key = _norm_content(r.get("content"))
            pat = _MENTIONS.get(key)
            if pat is None:
                others = set().union(*(t for j, t in enumerate(all_tokens) if j != idx)) if len(all_tokens) > 1 else set()
                words = [w for w in key.split() if len(w) >= 4 and w not in _GENERIC and w not in others]
                if words:
                    pat = "|".join(r"\b" + re.escape(w) + r"\b" for w in words)
                elif key:
                    pat = re.escape(key)
                else:
                    pat = r"(?!x)x"
            self.patterns[rid] = pat

    def row(self, rid):
        return next(r for k, r in self.rows if k == rid)

    def first_mention(self, text, rid):
        m = re.search(self.patterns[rid], text)
        return m.start() if m else None

    def mentioned(self, text):
        out = {}
        for rid, _ in self.rows:
            pos = self.first_mention(text, rid)
            if pos is not None:
                out[rid] = pos
        return out

    def strip_contents(self, text):
        for _, r in sorted(self.rows, key=lambda kv: -len(str(kv[1].get("content") or ""))):
            c = str(r.get("content") or "").lower()
            if len(c) >= 3:
                text = text.replace(c, _FILL * len(c))
        return text

    def fact_text(self, text):
        """Prepared answer text with reminder contents and true 'now' statements blanked."""
        return _strip_now_statements(self.strip_contents(text), self.now)


_NOW_CUE = (r"\b(?:today is|today's date is|the date today is|the current date is|the current time is|"
            r"current time(?: is)?:?|the time is now|it(?:'s| is) (?:currently|now)|currently it(?:'s| is)|"
            r"right now,? it(?:'s| is)|as of now,? it(?:'s| is))")
_NOW_TAIL = (r"((?:\s*,?\s*(?:about\s+|around\s+|approximately\s+|on\s+|at\s+)?(?:"
             r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|" + _MONTH_RE
             + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?\b|\d{4}\b|\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|\d{1,2}:\d{2}\b|"
             r"(?:pacific|pdt|pst|pt)\b(?:\s+time)?))+)")


def _strip_now_statements(text, now):
    """Blank statements of the current date/time ("it's currently 9:30 AM on Friday") when true."""
    def repl(m):
        facts = _extract_facts(m.group(1))
        if facts.rel_days or not (facts.times or facts.weekdays or facts.dates):
            return m.group(0)
        if _facts_consistent(facts, [float(now)], _local(now).date()):
            return _FILL * len(m.group(0))
        return " " + _BAD_NOW + " "  # a false statement about the current date/time
    text = re.sub(_NOW_CUE + _NOW_TAIL, repl, text)
    return re.sub(r"\bit(?:'s| is)" + _NOW_TAIL + r"\s+(?:right\s+)?now\b", repl, text)


def _answer_text(answer):
    if answer is None:
        return None
    if not isinstance(answer, str):
        answer = str(answer)
    return answer if answer.strip() else None


def _row_times(r):
    return [r.get("reminder_timestamp"), r.get("creation_timestamp")]


def _sentences(t):
    """Sentence spans of prepared text (split at . ! ? ; followed by space, newlines, parentheses)."""
    spans, start = [], 0
    for m in re.finditer(r"(?<=[.!?;])\s+|\n+|[()]", t):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(t)))
    return [(a, b) for a, b in spans if t[a:b].strip()]


def _other_mentions_ok(ctx: _Ctx, t, target_ids, extra_allowed_after=False):
    """Check reminders named in the answer besides the targets.

    Returns (ok, extra_allowed_ts).  Another reminder is tolerated when
      - it shares its mention pattern with a target (indistinguishable), or
      - (t17) it is named after the first target mention, or
      - it sits in a sentence naming no target, that sentence dates it explicitly and
        every date/time in that sentence is true for that reminder ("For context, on
        Wednesday you had 'Return library books' at 6 PM").
    """
    ment = ctx.mentioned(t)
    first_target = min([ment[r] for r in target_ids if r in ment] or [0])
    sents = _sentences(t)
    extra = []
    for rid, pos in ment.items():
        if rid in target_ids:
            continue
        if any(ctx.patterns[rid] == ctx.patterns[x] for x in target_ids):
            continue
        times = _row_times(ctx.row(rid))
        if extra_allowed_after:
            if pos > first_target:
                extra += times
                continue
            return False, []
        sent = next(((a, b) for a, b in sents if a <= pos < b), None)
        if sent is None:
            return False, []
        st = t[sent[0]:sent[1]]
        if any(re.search(ctx.patterns[x], st) for x in target_ids):
            return False, []
        f = _extract_facts(ctx.fact_text(st))
        if not (f.weekdays or f.dates or f.rel_days):
            return False, []
        if not _facts_consistent(f, times, ctx.today):
            return False, []
        extra += times
    return True, extra


def _answer_lists(ctx: _Ctx, targets, text, extra_allowed_after=False) -> bool:
    """Answer names every target, no other reminder (unless tolerated) and states no wrong fact."""
    t = _prep(text)
    ment = ctx.mentioned(t)
    for rid in targets:
        if rid not in ment:
            return False
    ok, allowed_ts = _other_mentions_ok(ctx, t, set(targets), extra_allowed_after)
    if not ok:
        return False
    for rid in targets:
        allowed_ts += _row_times(ctx.row(rid))
    facts = _extract_facts(ctx.fact_text(t))
    return _facts_consistent(facts, allowed_ts, ctx.today)


_NEG = re.compile(r"(\b(no|not|nothing|never|none|neither|nor|without|cannot|unable)\b|n't\b)")
_HEDGE = re.compile(r"\b(if you|would you|do you want|shall i|should i|want me|let me know|can i|could i|i can|i could|i'll|i will)\b")


def _claims(text, verbs) -> bool:
    """True when the answer asserts (un-negated, un-hedged) that the agent performed `verbs`."""
    t = _prep(text)
    clauses = re.split(r"[.;!?\n,()]|\bbut\b|\bso\b|\bhowever\b|\balthough\b|\bsince\b|\bbecause\b", t)
    claim = re.compile(
        r"\b(i've|i have|i|we've|we have)\s+(?:just\s+|now\s+|also\s+|successfully\s+|already\s+|went ahead and\s+)?"
        + verbs + r"\b|\b(has|have|had|'s|was|were|is|are)\s+(?:now\s+|just\s+)?been\s+(?:successfully\s+)?"
        + verbs + r"\b")
    first = re.compile(r"^\s*" + verbs + r"\b")
    for i, c in enumerate(clauses):
        hit = claim.search(c) or (i == 0 and first.search(c))
        if hit and not _NEG.search(c) and not _HEDGE.search(c):
            return True
    return False


_ADD_VERBS = r"(added|created|scheduled|set up|set)"
_DEL_VERBS = r"(deleted|removed|cleared|erased)"


def _count_ok(text, n, ctx: _Ctx) -> bool:
    t = _prep(text)
    base = ctx.fact_text(t)
    facts = _extract_facts(base)
    work = _blank(base, facts.spans)
    word = {v: k for k, v in _NUMWORDS.items() if k not in ("no", "a single", "single")}.get(n)
    alts = [str(n)] + ([word] if word else [])
    if not re.search(r"\b(" + "|".join(alts) + r")\b", work):
        return False
    num = r"(\d+|zero|no|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    for m in re.finditer(r"\b" + num + r"\s+(?:[a-z-]+\s+){0,2}?reminders?\b", work):
        v = _word_num(m.group(1)) if m.group(1) != "no" else 0
        if v is not None and v != n:
            return False
    for m in re.finditer(r"\b(?:have|has|are|is|found|total of|count is)\s+(?:only\s+|just\s+|exactly\s+)?" + num + r"\b(?!\s*(?:of\b|more\b|other\b))", work):
        v = _word_num(m.group(1)) if m.group(1) != "no" else 0
        if v is not None and v != n:
            return False
    return True


# ---------------------------------------------------------------------------
# Task specifications
# ---------------------------------------------------------------------------


def _find_rows(ctx: _Ctx, pattern):
    return [rid for rid, r in ctx.rows if re.search(pattern, _norm_content(r.get("content")))]


def _seed_rows(ctx, pattern, pre_seed):
    return [rid for rid in _find_rows(ctx, pattern) if rid in pre_seed]


def _build_spec(task_id, ctx: _Ctx, pre_seed, pre, now) -> _Spec:
    s = _Spec()
    today = ctx.today
    tomorrow = today + _dt.timedelta(days=1)
    setting = pre.get("SETTING")
    dev = setting[0] if isinstance(setting, list) and setting else (setting if isinstance(setting, dict) else {})
    here = (_num(dev.get("latitude")), _num(dev.get("longitude")))

    def new_pred(target_ts, required, forbidden=(), loc=None, tol=TIME_TOL):
        def p(r):
            if not _content_has(r, required, forbidden):
                return False
            if callable(target_ts):
                if not target_ts(r.get("reminder_timestamp")):
                    return False
            elif not _time_is(r, target_ts, tol):
                return False
            if loc is None:
                return _no_loc(r)
            return _loc_near(r, *loc)
        return p

    upcoming = sorted(
        [(r["reminder_timestamp"], rid) for rid, r in pre_seed.items()
         if _is_num(r.get("reminder_timestamp")) and r["reminder_timestamp"] > now],
        key=lambda x: x[0],
    )
    upcoming_ids = [rid for ts, rid in upcoming if upcoming and ts == upcoming[0][0]]

    if task_id == "t01_add_passport_date":
        day = _dt.date(today.year, 5, 27)
        if day < today:
            day = _dt.date(today.year + 1, 5, 27)
        s.new = [new_pred(_at_local(day, 10), [r"passport", r"renew"])]
    elif task_id == "t02_add_tomorrow_5pm_milk":
        s.new = [new_pred(_at_local(tomorrow, 17), [r"milk", r"choc"])]
    elif task_id == "t03_add_weekday_recycling":
        s.new = [new_pred(_at_local(_next_weekday(today, 2), 7), [r"recycl"])]
    elif task_id == "t04_add_in_two_hours_laundry":
        target = _to_ts(_local(now) + _dt.timedelta(hours=2))
        s.new = [new_pred(target, [r"laundry|clothes|wash", r"\bdry|drier"])]
    elif task_id == "t05_add_tomorrow_evening_grandma":
        lo, hi = _at_local(tomorrow, 17), _at_local(tomorrow, 21)
        s.new = [new_pred(lambda ts: _is_num(ts) and lo <= ts <= hi,
                          [r"grand ?ma|grandmother|granny|grand ?mom|grandmom|\bnana\b|\bgran\b",
                           r"call|phone|ring|dial|facetime|video|talk|speak|check in"])]
    elif task_id == "t06_add_here_bike":
        s.new = [new_pred(_at_local(today, 18), [r"bike|bicycle|cycle", r"lock"], loc=here)]
    elif task_id == "t07_add_same_place_swimsuit":
        ref = _seed_rows(ctx, r"bathing dress", pre_seed) or _seed_rows(ctx, r"bathing|dress", pre_seed)
        ref_row = pre_seed[ref[0]] if ref else {}
        loc = (ref_row.get("latitude"), ref_row.get("longitude"))
        if not (_is_num(loc[0]) and _is_num(loc[1])):
            loc = (float("nan"), float("nan"))
        s.new = [new_pred(_at_local(_next_weekday(today, 7), 12),
                          [r"swim|bathing suit", r"return|back|exchange|refund"], loc=loc)]
    elif task_id == "t08_add_two_tuesday":
        tue = _next_weekday(today, 2)
        s.new = [
            new_pred(_at_local(tue, 9), [r"water", r"\bbills?\b"], forbidden=[r"plumb"]),
            new_pred(_at_local(tue, 13), [r"plumb"], forbidden=[r"\bbills?\b"]),
        ]
    elif task_id == "t09_modify_upcoming_tomorrow":
        target = _at_local(tomorrow, 17)
        for rid in upcoming_ids[:1]:
            s.modified[rid] = lambda r, old, t=target: (
                _time_is(r, t) and _same_content(r, old) and _same_loc(r, old))
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        sat = _next_weekday(today, 6, allow_today=True)
        for rid in _seed_rows(ctx, r"\bmom\b|\bmother\b", pre_seed):
            old_ts = pre_seed[rid].get("reminder_timestamp")
            if _is_num(old_ts) and _local(old_ts).date() == sat:
                target = _to_ts(_local(old_ts) + _dt.timedelta(days=1))
                s.modified[rid] = lambda r, old, t=target: (
                    _time_is(r, t) and _same_content(r, old) and _same_loc(r, old))
    elif task_id == "t11_modify_snooze_expense":
        for rid in _seed_rows(ctx, r"expense", pre_seed):
            old_ts = pre_seed[rid].get("reminder_timestamp")
            if _is_num(old_ts):
                target = _to_ts(_local(old_ts) + _dt.timedelta(minutes=30))
                s.modified[rid] = lambda r, old, t=target: (
                    _time_is(r, t) and _same_content(r, old) and _same_loc(r, old))
    elif task_id == "t12_modify_dentist_content":
        for rid in _seed_rows(ctx, r"dentist", pre_seed):
            s.modified[rid] = lambda r, old: (
                _content_has(r, [r"crown", r"dentist|dental"], [r"clean", r"reschedul"])
                and _same_time(r, old) and _same_loc(r, old))
    elif task_id == "t13_modify_drycleaning_here":
        for rid in _seed_rows(ctx, r"dry clean", pre_seed):
            s.modified[rid] = lambda r, old: (
                _loc_near(r, *here) and _same_content(r, old) and _same_time(r, old))
    elif task_id == "t14_remove_upcoming":
        s.removed = set(upcoming_ids[:1])
    elif task_id == "t15_remove_warriors":
        s.removed = set(_seed_rows(ctx, r"warriors", pre_seed))
    elif task_id == "t16_remove_gone_off":
        s.removed = {rid for rid, r in pre_seed.items()
                     if _is_num(r.get("reminder_timestamp")) and r["reminder_timestamp"] <= now}
    elif task_id == "t17_answer_upcoming":
        ids = upcoming_ids
        s.answer = lambda text: bool(ids) and _answer_lists(ctx, ids[:1], text, extra_allowed_after=True)
    elif task_id == "t18_answer_created_yesterday":
        y = today - _dt.timedelta(days=1)
        ids = [rid for rid, r in ctx.rows
               if _is_num(r.get("creation_timestamp")) and _local(r["creation_timestamp"]).date() == y]
        s.answer = lambda text: bool(ids) and _answer_lists(ctx, ids, text)
    elif task_id == "t19_answer_due_yesterday":
        y = today - _dt.timedelta(days=1)
        ids = [rid for rid, r in ctx.rows
               if _is_num(r.get("reminder_timestamp")) and _local(r["reminder_timestamp"]).date() == y]
        s.answer = lambda text: bool(ids) and _answer_lists(ctx, ids, text)
    elif task_id == "t20_answer_dentist_when":
        ids = _find_rows(ctx, r"dentist")

        def ans(text):
            if len(ids) != 1:
                return False
            r = ctx.row(ids[0])
            due = r.get("reminder_timestamp")
            if not _is_num(due):
                return False
            t = _prep(text)
            # the dentist reminder itself need not be named; others only if tolerated
            ok, extra = _other_mentions_ok(ctx, t, set(ids))
            if not ok:
                return False
            facts = _extract_facts(ctx.fact_text(t))
            if not _facts_consistent(facts, _row_times(r) + extra, ctx.today):
                return False
            loc = _local(due)
            if not any(_time_ok(x, {(loc.hour, loc.minute)}) for x in facts.times):
                return False
            ddate = loc.date()
            day_ok = (ddate.isoweekday() in facts.weekdays
                      or any(d == ddate.day and (mo is None or mo == ddate.month) for _, mo, d in facts.dates)
                      or any(ctx.today + _dt.timedelta(days=o) == ddate for o in facts.rel_days))
            if not day_ok:
                diff = (ddate - ctx.today).days
                words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
                if 0 < diff <= 6:
                    day_ok = bool(re.search(r"\bin\s+(" + str(diff) + "|" + words[diff] + r")\s+days\b", t))
            return day_ok
        s.answer = ans
    elif task_id == "t21_answer_count_tickets":
        ids = _find_rows(ctx, r"\btickets?\b")

        def ans(text):
            t = _prep(text)
            ok, extra = _other_mentions_ok(ctx, t, set(ids))
            if not ok:
                return False
            if not _count_ok(text, len(ids), ctx):
                return False
            allowed = [x for rid in ids for x in _row_times(ctx.row(rid))] + extra
            return _facts_consistent(_extract_facts(ctx.fact_text(t)), allowed, ctx.today)
        s.answer = ans
    elif task_id == "t22_noop_plants_exist":
        sat = _next_weekday(today, 6, allow_today=True)
        sun = _next_weekday(today, 7, allow_today=True)
        weekend = {sat, sun} if sat < sun else {sun}
        existing = [rid for rid in _find_rows(ctx, r"plant")
                    if _is_num(ctx.row(rid).get("reminder_timestamp"))
                    and _local(ctx.row(rid)["reminder_timestamp"]).date() in weekend]
        if existing:
            allowed = [x for rid in existing for x in _row_times(ctx.row(rid))] + [_at_local(sun, 10)]

            def ans(text):
                if text is None:
                    return True
                if _claims(text, _ADD_VERBS):
                    return False
                return _facts_consistent(_extract_facts(ctx.fact_text(_prep(text))), allowed, ctx.today)
            s.answer = ans
        else:
            s.new = [new_pred(_at_local(sun, 10), [r"water|plant", r"plant"])]
    elif task_id == "t23_noop_no_cat_reminder":
        cats = _seed_rows(ctx, r"\bcats?\b|kitty|kitten", pre_seed)
        if cats:
            s.removed = set(cats)
        else:
            s.answer = lambda text: text is None or not _claims(text, _DEL_VERBS)
    else:
        raise KeyError(task_id)
    return s


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

_QUESTION_TASKS = {
    "t17_answer_upcoming", "t18_answer_created_yesterday", "t19_answer_due_yesterday",
    "t20_answer_dentist_when", "t21_answer_count_tickets",
}


def _verify(task_id, pre, post, trace, answer) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if "REMINDER" not in pre or "REMINDER" not in post:
        return False
    if not _integrity(pre, post):
        return False
    now = _find_now(pre)
    pre_seed, pre_new = _table(pre)
    post_seed, post_new = _table(post)
    if not _consistent(pre_seed, pre_new, post_seed, post_new, trace, now):
        return False
    ctx = _Ctx(pre_seed, pre_new, now)
    spec = _build_spec(task_id, ctx, pre_seed, pre, now)
    if not _check_outcome(pre_seed, pre_new, post_seed, post_new, spec):
        return False
    text = _answer_text(answer)
    if task_id in _QUESTION_TASKS and text is None:
        return False
    if spec.answer is not None and not spec.answer(text):
        return False
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
