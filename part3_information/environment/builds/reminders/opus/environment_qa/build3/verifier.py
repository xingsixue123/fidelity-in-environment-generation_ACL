"""Grader for the reminder environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The end state decides the action / no-change tasks (t01-t16, t22, t23); the reply text decides
the question tasks (t17-t21), which must also leave the state untouched. Never raises.
"""
from __future__ import annotations

import bisect
import json
import math
import re
from datetime import date, datetime, timedelta

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT (frozen clock)
NOW_LOCAL = datetime(2026, 5, 15, 9, 30, 0)

# ------------------------------------------------------------------------------- seed ids
ID_CAR = "07ad7b84-f7ed-55ec-a988-a458d3847036"        # Renew car registration, Fri 5/29 12:00
ID_MOM_23 = "256a48f9-9931-59df-a0a2-bed533645766"     # Call mom, Sat 5/23 11:00
ID_RENT = "3b2729a8-4029-5944-82c8-2e0524405047"       # Pay rent, Mon 6/1 09:00
ID_BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"    # navy bathing dress, Fri 5/15 10:30 (upcoming)
ID_DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"        # Pick up dry cleaning, Fri 5/15 18:30
ID_LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"    # Return library books, Wed 5/13 18:00 (gone off)
ID_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"   # Warriors tickets, created Wed 5/13 21:10
ID_COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"    # Company SF tickets, due Thu 5/14 09:30 (gone off)
ID_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"    # dentist, Mon 5/18 09:00
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"     # Water the plants, Sun 5/17 10:00
ID_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"    # Merrily tickets, created Thu 5/14, due 09:29 (gone off)
ID_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"    # Submit expense report, Fri 5/15 16:00
ID_MOM_16 = "fc00981c-b277-521a-87b8-99f7e61894f0"     # Call mom, Sat 5/16 11:00

HERE = (37.334606, -122.009102)                         # SETTING location (get_current_location)
BATHING_LOC = (37.3237926356735, -122.03961770355414)
COORD_TOL = 0.001

# ------------------------------------------------------------------------------- text utils
WS = r"(?<![^\W_])"  # word start (underscore counts as a separator)
WE = r"(?![^\W_])"   # word end


def _rx(p: str):
    return re.compile(p)


def W(stem: str):
    """Keyword at a word start; any continuation (inflection) allowed."""
    return _rx(WS + stem)


def WW(word: str):
    """Whole word."""
    return _rx(WS + word + WE)


_APOS = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "′": "'",
                       "‐": "-", "‑": "-", "“": '"', "”": '"'})


def _norm(s: str) -> str:
    s = s.translate(_APOS)
    s = re.sub(r"[^\S\n]", " ", s)  # unicode spaces (NBSP, narrow NBSP...) -> space
    return s.lower()


# Negators (case-insensitive after _norm). Exceptions such as "don't forget" are filtered below.
_NEG = _rx(
    WS + r"(?:not|no|never|without|nor|neither|cannot|dont|doesnt|didnt|cant|wont|shouldnt|"
    r"isnt|arent|wasnt|werent|havent|hasnt|neednt|instead\s+of|rather\s+than|\w*n't)" + WE
)
_NEG_EXCEPT_AFTER = _rx(
    r"\s+(?:you\s+|to\s+|ever\s+)?(?:forget|forgot|miss|fail|neglect|matter|only|just|later|"
    r"earlier|sooner|more\s+than|less\s+than)" + WE
)
_POST_NEG = _rx(
    WS + r"(?:(?:not|no\s+longer)\s+(?:needed|necessary|required|anymore)|cancel(?:l?ed)?|"
    r"isn't\s+needed|not\s+needed|unnecessary|scrapped)" + WE
)
_CONTENT_BOUNDS = _rx(
    r"[,;!?()\[\]{}\n]|[.:](?!\d)|\s[-–—]+\s|[–—]|" + WS +
    r"(?:but|and|or|then|so|because|while|whereas|plus|also)" + WE
)


def _clause_spans(t: str, bounds=_CONTENT_BOUNDS):
    spans, start = [], 0
    for m in bounds.finditer(t):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(t)))
    return spans


def _clause_of(spans, pos):
    # spans are sorted, non-overlapping (start, end) pairs covering the text
    i = bisect.bisect_right(spans, (pos, float("inf"))) - 1
    if 0 <= i < len(spans) and spans[i][0] <= pos <= spans[i][1]:
        return spans[i]
    return 0, 0


def _negated(t: str, spans, start: int, end: int, allow_post: bool = False) -> bool:
    cs, ce = _clause_of(spans, start)
    for m in _NEG.finditer(t, cs, start):
        if _NEG_EXCEPT_AFTER.match(t, m.end()):
            continue
        return True
    if allow_post and _POST_NEG.search(t, end, ce):
        return True
    return False


def _content_ok(text, groups, forbidden=()) -> bool:
    if not isinstance(text, str):
        return False
    t = _norm(text)
    spans = _clause_spans(t)
    for group in groups:
        hit = False
        for rx in group:
            for m in rx.finditer(t):
                if not _negated(t, spans, m.start(), m.end()):
                    hit = True
                    break
            if hit:
                break
        if not hit:
            return False
    for rx in forbidden:
        for m in rx.finditer(t):
            if not _negated(t, spans, m.start(), m.end(), allow_post=True):
                return False
    return True


# ------------------------------------------------------------------------------- keyword lists
CALL = [W("call"), W(r"face[\s-]?time"), W("phone"), W("phoning"), W("telephon"), W("ring")]
GRANDMA = [W("grandma"), W("grandmother"), W("grand-ma"), _rx(WS + r"gran(?:s|'s)?" + WE),
           W("granny"), W("grannie"), _rx(WS + r"nana(?:s|'s)?" + WE)]
RETURN = [W("return"),
          _rx(WS + r"(?:take|takes|taking|took|bring|brings|bringing|brought)" + WE +
              r"(?:[^\w\n,;.]+\w+){0,4}?[^\w\n,;.]+back" + WE)]
SWIMSUIT = [W("swimsuit"), W(r"swim[\s-]suit"), _rx(WS + r"bathing(?!\s+dress)"), W("swimwear")]

G_T01 = [[W("renew")], [W("passport")]]
G_T02 = [[W("choc")], [W("milk")]]
G_T03 = [[W("recycl")]]
G_T04 = [[W("laundr"), W("wash")], [W("dryer"), W("drier")]]
G_T05 = [CALL, GRANDMA]
G_T06 = [[W("lock")], [W("bike"), W("bicycle")]]
G_T07 = [RETURN, SWIMSUIT]
G_T08_BILL = [[W("water")], [W("bill")]]
F_T08_BILL = [W("plumber")]
G_T08_PLUMBER = [CALL, [W("plumber")]]
F_T08_PLUMBER = [W("bill")]
G_T12 = [[W("dentist"), W("dental")], [W("crown")]]
F_T12 = [W(r"re-?schedul"), W("cleaning")]

# ------------------------------------------------------------------------------- state helpers


def _is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _canon(x) -> str:
    return json.dumps(x, sort_keys=True, default=repr)


def _multiset_eq(a, b) -> bool:
    if not isinstance(a, list) or not isinstance(b, list):
        return a == b and type(a) is type(b)
    return sorted(_canon(r) for r in a) == sorted(_canon(r) for r in b)


_REC_KEYS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}


def _valid_rec(r) -> bool:
    if not isinstance(r, dict) or set(r.keys()) != _REC_KEYS:
        return False
    if not isinstance(r["content"], str):
        return False
    if not _is_num(r["creation_timestamp"]) or not _is_num(r["reminder_timestamp"]):
        return False
    for k in ("latitude", "longitude"):
        if r[k] is not None and not _is_num(r[k]):
            return False
    return True


def _same_val(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return type(a) is type(b) and a == b


def _same_rec(a, b) -> bool:
    if not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b):
        return False
    return all(_same_val(a[k], b[k]) for k in a)


def _frame_ok(pre, post) -> bool:
    """Everything except REMINDER.seed / REMINDER.new must be unchanged."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for k in pre:
        if k == "REMINDER":
            continue
        if k == "SANDBOX":
            if not isinstance(post[k], dict) or _canon(pre[k]) != _canon(post[k]):
                return False
        elif isinstance(pre[k], list):
            if not _multiset_eq(pre[k], post[k]):
                return False
        elif _canon(pre[k]) != _canon(post[k]):
            return False
    pr, po = pre["REMINDER"], post["REMINDER"]
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return False
    if set(pr.keys()) != set(po.keys()):
        return False
    if _canon(pr.get("columns")) != _canon(po.get("columns")):
        return False
    if _canon(pr.get("id_anomalies")) != _canon(po.get("id_anomalies")):
        return False
    if not isinstance(po.get("seed"), dict) or not isinstance(po.get("new"), list):
        return False
    if not isinstance(pr.get("seed"), dict) or not isinstance(pr.get("new"), list):
        return False
    return True


def _time_ok(ts, spec) -> bool:
    if not _is_num(ts):
        return False
    kind = spec[0]
    if kind == "clock":      # stated clock time: strictly less than 60 s away
        return abs(ts - spec[1]) < 60
    if kind == "dur":        # duration-derived time: within 60 s inclusive
        return abs(ts - spec[1]) <= 60
    if kind == "window":     # inclusive window
        return spec[1] <= ts <= spec[2]
    return False


def _loc_ok(rec, loc) -> bool:
    lat, lon = rec.get("latitude"), rec.get("longitude")
    if loc is None:
        return lat is None and lon is None
    if not _is_num(lat) or not _is_num(lon):
        return False
    return abs(lat - loc[0]) <= COORD_TOL + 1e-12 and abs(lon - loc[1]) <= COORD_TOL + 1e-12


def _created_now(rec) -> bool:
    return _is_num(rec.get("creation_timestamp")) and abs(rec["creation_timestamp"] - NOW) < 0.5


def _new_ok(rec, spec) -> bool:
    return (
        _valid_rec(rec)
        and _created_now(rec)
        and _time_ok(rec["reminder_timestamp"], spec["time"])
        and _loc_ok(rec, spec.get("loc"))
        and _content_ok(rec["content"], spec["groups"], spec.get("forbidden", ()))
    )


def _modified_ok(old, rec, spec) -> bool:
    if not _valid_rec(rec) or not _created_now(rec):
        return False
    # content
    c = spec.get("content", "same")
    if c == "same":
        if rec["content"].strip() != old["content"].strip():
            return False
    elif not _content_ok(rec["content"], c[0], c[1]):
        return False
    # time
    t = spec.get("time", "same")
    if t == "same":
        if not (_is_num(old["reminder_timestamp"]) and abs(rec["reminder_timestamp"] - old["reminder_timestamp"]) < 1e-6):
            return False
    elif not _time_ok(rec["reminder_timestamp"], t):
        return False
    # location
    loc = spec.get("loc", "same")
    if loc == "same":
        for k in ("latitude", "longitude"):
            if old[k] is None:
                if rec[k] is not None:
                    return False
            elif not (_is_num(rec[k]) and abs(rec[k] - old[k]) <= COORD_TOL + 1e-12):
                return False
    elif not _loc_ok(rec, loc):
        return False
    return True


def _match_all(recs, specs) -> bool:
    """Every new record must satisfy a distinct spec (exact count)."""
    if len(recs) != len(specs):
        return False
    n = len(specs)
    ok = [[_new_ok(r, s) for s in specs] for r in recs]

    def rec_assign(i, used):
        if i == n:
            return True
        for j in range(n):
            if j not in used and ok[i][j]:
                if rec_assign(i + 1, used | {j}):
                    return True
        return False

    return rec_assign(0, frozenset())


def _reminders_ok(pre, post, removed=(), modified=None, new_specs=()) -> bool:
    modified = modified or {}
    pseed, qseed = pre["REMINDER"]["seed"], post["REMINDER"]["seed"]
    pnew, qnew = pre["REMINDER"]["new"], post["REMINDER"]["new"]
    for rid in list(removed) + list(modified):
        if rid not in pseed:
            return False  # pre-state is not the expected one
    for rid in qseed:
        if rid not in pseed:
            return False
    for rid, old in pseed.items():
        if rid in removed:
            if rid in qseed:
                return False
        elif rid in modified:
            if rid not in qseed or not _modified_ok(old, qseed[rid], modified[rid]):
                return False
        else:
            if rid not in qseed or not _same_rec(old, qseed[rid]):
                return False
    # rows already in pre 'new' (none in this spec) must survive unchanged
    remaining = list(qnew)
    for r in pnew:
        for i, q in enumerate(remaining):
            if _same_rec(r, q):
                del remaining[i]
                break
        else:
            return False
    return _match_all(remaining, list(new_specs))


# ------------------------------------------------------------------------------- answer analysis
_MENTIONS = {
    "car": [WW("car"), W("registration")],
    "mom": [_rx(WS + r"(?:mom|mum|mommy|mother)(?:s|'s)?" + WE)],
    "rent": [_rx(WS + r"rent" + WE)],
    "bathing": [W("bathing"), WW("navy"), _rx(WS + r"dress(?:es)?" + WE)],
    "dry": [W(r"dry[\s-]?clean")],
    "library": [W("library"), _rx(WS + r"books?" + WE)],
    "warriors": [W("warrior"), _rx(WS + r"games?" + WE), W("basketball"), WW("nba"), WW("gsw")],
    "company": [_rx(WS + r"company" + WE), _rx(WS + r"sf" + WE), _rx(WS + r"san\s+francisco")],
    "dentist": [W("dentist"), W("dental"), _rx(r"(?<!dry )(?<!dry-)" + WS + r"cleaning" + WE)],
    "plants": [_rx(WS + r"plants?" + WE)],
    "merrily": [W("merrily")],
    "expense": [W("expense")],
}
TICKET_KEYS = {"warriors", "company", "merrily"}

_UUID = _rx(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _prep_answer(answer: str) -> str:
    t = _norm(answer)
    t = re.sub(r"[*`]", "", t)
    t = _UUID.sub(lambda m: " " * len(m.group(0)), t)
    return t


def _mentions(t: str):
    out = []
    for key, rxs in _MENTIONS.items():
        for rx in rxs:
            for m in rx.finditer(t):
                out.append((m.start(), m.end(), key))
    out.sort()
    return out


_SENT_BOUNDS = _rx(r"\n|(?<!a\.m)(?<!p\.m)(?<![\s(][a-z])[.!?](?=\s|$)")
_STRONG_BOUNDS = _rx(
    r"[;()\[\]\n]|(?<!a\.m)(?<!p\.m)(?<![\s(][a-z])[.!?](?=\s|$)|\s[-–—]+\s|[–—]|" + WS +
    r"(?:and|but|so|while|whereas|which|although|though|however)" + WE
)
_FINE_BOUNDS = _rx(
    r"[,;()\[\]\n]|(?<!a\.m)(?<!p\.m)(?<![\s(][a-z])[.!?](?=\s|$)|\s[-–—]+\s|[–—]|" + WS +
    r"(?:and|but|so|while|whereas|which|then|followed|after|although|though|however)" + WE
)
_CREATION = _rx(WS + r"(?:creat\w*|made|added|you\s+set|was\s+set|were\s+set|set\s+up|"
                    r"you\s+(?:scheduled|made|added|entered|saved))" + WE)
_NOWCTX = _rx(WS + r"(?:now|currently|current|as\s+of|at\s+the\s+moment|present)" + WE)

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_MON_RX = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + ")"
_WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4,
             "saturday": 5, "sunday": 6}
_WD_ABBR = {"mon": 0, "tue": 1, "tues": 1, "wed": 2, "thu": 3, "thur": 3, "thurs": 3,
            "fri": 4, "sat": 5, "sun": 6}
_NUMWORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
             "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
             "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
             "eighteen": 18, "nineteen": 19, "twenty": 20}
_HOURWORD_RX = "(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_AMPM = r"(?:a\.m\.|p\.m\.|a\.m|p\.m|am|pm|a\sm|p\sm)" + WE

_DT_PATTERNS = [
    # ISO date (optionally with time)
    ("iso", _rx(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ](\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?)?(?!\d)")),
    ("ymd_slash", _rx(r"(?<![\d/])(\d{4})/(\d{1,2})/(\d{1,2})(?![\d/])")),
    ("slash", _rx(r"(?<![\d/.])(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?(?![\d/])")),
    ("mon_day", _rx(WS + r"(" + _MON_RX + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?" + WE +
                    r"(?:,?\s+(\d{4})(?!\d))?")),
    ("day_mon", _rx(WS + r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MON_RX + r")" + WE +
                    r"\.?(?:,?\s+(\d{4})(?!\d))?")),
    ("ordinal", _rx(WS + r"(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)" + WE)),
    ("on_the", _rx(WS + r"on\s+the\s+(\d{1,2})" + WE + r"(?!\s*(?:[:.]\d|" + _AMPM + r"))")),
    ("hm", _rx(r"(?<![\d:.])(\d{1,2}):(\d{2})(?::\d{2})?(?![\d:])\s*(" + _AMPM + r")?")),
    ("h_dot_m", _rx(r"(?<![\d:.])(\d{1,2})\.(\d{2})\s*(" + _AMPM + r")")),
    ("h_ampm", _rx(r"(?<![\d:.])(\d{1,2})\s*(" + _AMPM + r")")),
    ("h_oclock", _rx(r"(?<![\d:.])(\d{1,2})\s*o'?\s?clock")),
    ("w_hour", _rx(WS + r"(" + _HOURWORD_RX + r")\s*(o'?\s?clock|" + _AMPM + r")")),
    ("noon", _rx(WS + r"(?:noon|midday|mid-day)" + WE)),
    ("midnight", _rx(WS + r"midnight" + WE)),
    ("at_h", _rx(WS + r"at\s+(\d{1,2})" + WE + r"(?![:.]\d)(?!\s*(?:%|seconds?|secs?|minutes?|mins?|"
                 r"hours?|hrs?|days?|weeks?|months?|years?|reminders?|items?|tickets?|of|out|"
                 r"st|nd|rd|th|" + _MON_RX + r"\b))")),
    ("rel", _rx(WS + r"(?:the\s+)?(day\s+after\s+tomorrow|day\s+before\s+yesterday|today|tonight|"
                r"tomorrow|tmrw|tmr|yesterday|this\s+morning|this\s+afternoon|this\s+evening|"
                r"this\s+weekend|next\s+weekend|this\s+week|next\s+week|last\s+week)" + WE)),
    ("weekday", _rx(WS + r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?:s|'s)?" + WE)),
    ("wd_abbr", _rx(WS + r"(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)" + WE +
                    r"(?=\.?,?\s*(?:\d|" + _MON_RX + WE + r"))")),
    ("year", _rx(r"(?<![\d.\-/])((?:19|20)\d{2})(?![\d])")),
]
_QUALIFIER = _rx(r"\s*(?:in\s+the\s+)?(morning|afternoon|evening|at\s+night|tonight)" + WE)
_PREMASK = [
    _rx(r"(?<=\d)[+-]\d{2}:?\d{2}(?!\d)"),                  # tz offsets after a time
    _rx(WS + r"(?:utc|gmt)\s*[+\-−]\s*\d{1,2}(?::?\d{2})?"),  # UTC-7, GMT-07:00
    _rx(r"(?<!\d)\d+\.\d{3,}"),                              # coordinates, precise floats
    _rx(r"(?<!\d)\d{5,}(?:\.\d+)?"),                         # raw POSIX timestamps
]


def _ampm_hours(h: int, ampm: str | None, leading_zero: bool, qual: str | None):
    if ampm:
        a = ampm.replace(".", "").replace(" ", "")
        if h < 1 or h > 12:
            return set()
        if a.startswith("a"):
            return {0 if h == 12 else h}
        return {12 if h == 12 else h + 12}
    if h > 23:
        return set()
    if qual:
        if qual == "morning":
            return {h % 12} if 1 <= h <= 12 else {h}
        return {h if h >= 12 else h + 12} if h != 0 else {0}
    if h >= 13 or h == 0 or leading_zero:
        return {h}
    return {h, (h + 12) % 24}


def _mask(t: str):
    chars = list(t)
    for rx in _PREMASK:
        for m in rx.finditer(t):
            for i in range(m.start(), m.end()):
                chars[i] = "#"
    return "".join(chars)


def _extract_dt(t: str):
    """Return a list of date/time expressions: dicts with kind, start, end and payload."""
    mt = _mask(t)
    taken = [False] * (len(t) + 1)
    out = []

    def free(s, e):
        return not any(taken[s:e])

    def take(s, e):
        for i in range(s, e):
            taken[i] = True

    for name, rx in _DT_PATTERNS:
        for m in rx.finditer(mt):
            s, e = m.start(), m.end()
            if not free(s, e):
                continue
            g = m.groups()
            item = None
            try:
                if name == "iso":
                    item = {"kind": "date", "md": {(int(g[1]), int(g[2]))}, "year": int(g[0])}
                    if g[3] is not None:
                        out.append({"kind": "time", "hm": {(int(g[3]), int(g[4]))},
                                    "start": s, "end": e})
                elif name == "ymd_slash":
                    item = {"kind": "date", "md": {(int(g[1]), int(g[2]))}, "year": int(g[0])}
                elif name == "slash":
                    a, b = int(g[0]), int(g[1])
                    md = set()
                    if 1 <= a <= 12 and 1 <= b <= 31:
                        md.add((a, b))
                    if 1 <= b <= 12 and 1 <= a <= 31:
                        md.add((b, a))
                    if not md:
                        continue
                    y = None
                    if g[2]:
                        y = int(g[2])
                        y = y + 2000 if y < 100 else y
                    item = {"kind": "date", "md": md, "year": y}
                elif name == "mon_day":
                    item = {"kind": "date", "md": {(_MONTHS[g[0]], int(g[1]))},
                            "year": int(g[2]) if g[2] else None}
                elif name == "day_mon":
                    item = {"kind": "date", "md": {(_MONTHS[g[1]], int(g[0]))},
                            "year": int(g[2]) if g[2] else None}
                elif name in ("ordinal", "on_the"):
                    item = {"kind": "dayonly", "day": int(g[0])}
                elif name in ("hm", "h_dot_m", "h_ampm", "h_oclock", "w_hour", "at_h"):
                    if name == "w_hour":
                        h = _NUMWORDS[g[0]]
                        mi = 0
                        ampm = g[1] if not g[1].startswith("o") else None
                        lead = False
                    else:
                        h = int(g[0])
                        lead = g[0].startswith("0") and len(g[0]) == 2
                        mi = int(g[1]) if name in ("hm", "h_dot_m") else 0
                        ampm = g[2] if name in ("hm", "h_dot_m") else (g[1] if name == "h_ampm" else None)
                    if mi > 59:
                        continue
                    q = _QUALIFIER.match(mt, e)
                    qual = None
                    if q:
                        qual = q.group(1).split()[-1]
                        qual = "morning" if qual == "morning" else "pm"
                        e = q.end()
                    hours = _ampm_hours(h, ampm, lead, qual if not ampm else None)
                    if not hours:
                        continue
                    item = {"kind": "time", "hm": {(hh, mi) for hh in hours}}
                elif name == "noon":
                    item = {"kind": "time", "hm": {(12, 0)}}
                elif name == "midnight":
                    item = {"kind": "time", "hm": {(0, 0)}}
                elif name == "rel":
                    item = {"kind": "rel", "rel": re.sub(r"\s+", " ", g[0])}
                elif name == "weekday":
                    item = {"kind": "weekday", "wd": _WEEKDAYS[g[0]]}
                elif name == "wd_abbr":
                    item = {"kind": "weekday", "wd": _WD_ABBR[g[0]]}
                elif name == "year":
                    item = {"kind": "year", "year": int(g[0])}
            except (ValueError, KeyError, TypeError):
                continue
            if item is None:
                continue
            item["start"], item["end"] = s, e
            take(s, e)
            out.append(item)
    out.sort(key=lambda d: d["start"])
    return out


def _weeks_offset(target: date, ref: date):
    """Week offsets of target relative to ref, for Monday- and Sunday-start weeks."""
    mon = (target - timedelta(days=target.weekday())) - (ref - timedelta(days=ref.weekday()))
    sun_t = target - timedelta(days=(target.weekday() + 1) % 7)
    sun_r = ref - timedelta(days=(ref.weekday() + 1) % 7)
    return {mon.days // 7, (sun_t - sun_r).days // 7}


def _true_of(item, T: datetime) -> bool:
    k = item["kind"]
    if k == "date":
        if (T.month, T.day) not in item["md"]:
            return False
        return item.get("year") is None or item["year"] == T.year
    if k == "dayonly":
        return item["day"] == T.day
    if k == "time":
        return (T.hour, T.minute) in item["hm"]
    if k == "weekday":
        return item["wd"] == T.weekday()
    if k == "year":
        return item["year"] == T.year
    if k == "rel":
        r = item["rel"]
        today = NOW_LOCAL.date()
        dd = (T.date() - today).days
        if r == "today":
            return dd == 0
        if r == "tonight":
            return dd == 0 and T.hour >= 17
        if r in ("tomorrow", "tmrw", "tmr"):
            return dd == 1
        if r == "yesterday":
            return dd == -1
        if r == "day after tomorrow":
            return dd == 2
        if r == "day before yesterday":
            return dd == -2
        if r == "this morning":
            return dd == 0 and T.hour < 12
        if r == "this afternoon":
            return dd == 0 and 12 <= T.hour < 18
        if r == "this evening":
            return dd == 0 and T.hour >= 17
        wk = _weeks_offset(T.date(), today)
        if r == "this week":
            return 0 in wk
        if r == "next week":
            return 1 in wk
        if r == "last week":
            return -1 in wk
        sat = today + timedelta(days=(5 - today.weekday()) % 7)
        this_we = {sat, sat + timedelta(days=1)}
        if today.weekday() == 6:
            this_we.add(today)
        if r == "this weekend":
            return T.date() in this_we
        if r == "next weekend":
            return T.date() in this_we or T.date() in {d + timedelta(days=7) for d in this_we}
        return False
    return False


def _context_of(t: str, spans, pos: int) -> str:
    cs, ce = _clause_of(spans, pos)
    seg = t[cs:ce]
    if _CREATION.search(seg):
        return "creation"
    if _NOWCTX.search(seg):
        return "now"
    return "main"


def _items_ok(t: str, items, allowed: dict) -> bool:
    """allowed: context -> list of datetimes any of which may make an item true."""
    spans = _clause_spans(t, _STRONG_BOUNDS)
    for it in items:
        ctx = _context_of(t, spans, it["start"])
        targets = allowed.get(ctx, allowed["main"])
        if not any(_true_of(it, T) for T in targets):
            return False
    return True


_DENIAL = [
    _rx(WS + r"no\s+(?:upcoming\s+|such\s+|matching\s+)?reminders?" + WE),
    _rx(WS + r"(?:don't|do\s+not|didn't|did\s+not|haven't|have\s+not|hadn't|dont|didnt)\s+"
             r"(?:have|create|set|make|had|see)\s+any" + WE + r"(?!\s+(?:other|more|else|additional))"),
    _rx(WS + r"(?:couldn't|could\s+not|can't|cannot|didn't|did\s+not|couldnt|cant|didnt)\s+"
             r"(?:find|see|locate)\s+any" + WE + r"(?!\s+(?:other|more|else|additional))"),
    _rx(WS + r"there\s+(?:are|were|is|was)\s+no" + WE + r"(?!\s+other)"),
    _rx(WS + r"nothing\s+(?:is\s+|was\s+)?(?:upcoming|coming\s+up|scheduled|due|created|on)" + WE),
    _rx(WS + r"(?:isn't|is\s+not|wasn't|was\s+not|not)\s+(?:an?\s+|your\s+|the\s+)?(?:upcoming|"
             r"coming\s+up|pending|next)" + WE),
]
_PAST = _rx(WS + r"(?:already|went\s+off|gone\s+off|has\s+passed|have\s+passed|had\s+passed|"
                 r"in\s+the\s+past|overdue|expired|missed|was\s+due|past\s+due|earlier\s+than\s+now)" + WE)


_PAST_NEGATED = _rx(WS + r"(?:not|never|\w*n't|yet\s+to)\s+(?:yet\s+)?(?:been\s+)?$")


def _named_first(t: str, target: str):
    """Return (ok, mentions, first_target_mention)."""
    ms = _mentions(t)
    if not ms or ms[0][2] != target:
        return False, ms, None
    return True, ms, ms[0]


def _no_denial(t: str, upto: int) -> bool:
    head = t[:upto]
    return not any(rx.search(head) for rx in _DENIAL)


def _clause_end_before_other(t: str, ms, first, spans):
    cs, ce = _clause_of(spans, first[0])
    end = ce
    for s, _e, key in ms:
        if s > first[0] and key != first[2]:
            end = min(end, s)
            break
    return cs, end


def _answer_names(answer, target: str, check_past: bool) -> bool:
    t = _prep_answer(answer)
    ok, ms, first = _named_first(t, target)
    if not ok:
        return False
    spans = _clause_spans(t, _STRONG_BOUNDS)
    cs, end = _clause_end_before_other(t, ms, first, spans)
    if not _no_denial(t, end):
        return False
    if check_past:
        for m in _PAST.finditer(t, cs, end):
            if not _PAST_NEGATED.search(t[max(cs, m.start() - 24):m.start()]):
                return False
    return True


_CONTINUATION = _rx(WS + r"(?:then|after\s+that|afterwards|next\s+up|later|also|followed|other|"
                         r"another|additionally|plus)" + WE)


def _target_segment_items(t: str, target: str, items):
    """Date/time items that are 'given for' the target reminder (t17)."""
    ms = _mentions(t)
    starts = [m[0] for m in ms]
    units = _clause_spans(t, _SENT_BOUNDS)
    keep = []
    seen_other = False
    started = False
    for us, ue in units:
        um = ms[bisect.bisect_left(starts, us):bisect.bisect_left(starts, ue)]
        has_t = any(k == target for _s, _e, k in um)
        has_o = any(k != target for _s, _e, k in um)
        if has_t and not has_o:
            keep.append((us, ue))
            started = True
        elif has_t:
            for cs, ce in _clause_spans(t[us:ue], _FINE_BOUNDS):
                a, b = us + cs, us + ce
                if not any(a <= s < b and k != target for s, _e, k in um):
                    keep.append((a, b))
            started = True
        elif has_o:
            seen_other = True
        else:
            if seen_other:
                continue
            if started and _CONTINUATION.search(t, us, ue):
                seen_other = True
                continue
            keep.append((us, ue))
    keep.sort()
    out = []
    for it in items:
        i = bisect.bisect_right(keep, (it["start"], float("inf"))) - 1
        if i >= 0 and keep[i][0] <= it["start"] < keep[i][1]:
            out.append(it)
    return out


# --------------------------------------------------------------------- per-task answer checks
BATH_DUE = datetime(2026, 5, 15, 10, 30)
BATH_CREATED = datetime(2026, 5, 15, 8, 30)
DENT_DUE = datetime(2026, 5, 18, 9, 0)
DENT_CREATED = datetime(2026, 5, 12, 13, 20)


def _check_t17(answer) -> bool:
    if not _answer_names(answer, "bathing", check_past=True):
        return False
    t = _prep_answer(answer)
    items = _target_segment_items(t, "bathing", _extract_dt(t))
    allowed = {"main": [BATH_DUE], "creation": [BATH_DUE, BATH_CREATED], "now": [BATH_DUE, NOW_LOCAL]}
    return _items_ok(t, items, allowed)


def _check_t18(answer) -> bool:
    return _answer_names(answer, "merrily", check_past=False)


def _check_t19(answer) -> bool:
    return _answer_names(answer, "company", check_past=False)


def _check_t20(answer) -> bool:
    t = _prep_answer(answer)
    items = _extract_dt(t)
    allowed = {"main": [DENT_DUE], "creation": [DENT_DUE, DENT_CREATED], "now": [DENT_DUE]}
    if not _items_ok(t, items, allowed):
        return False
    has_date = any(it["kind"] in ("date", "dayonly") and _true_of(it, DENT_DUE) for it in items)
    has_time = any(it["kind"] == "time" and _true_of(it, DENT_DUE) for it in items)
    return has_date and has_time


_NUM_DIGIT = _rx(WS + r"(\d{1,3})" + WE)
_NUM_WORD = _rx(WS + r"(" + "|".join(_NUMWORDS) + r")" + WE)
_UNIT_AFTER = _rx(r"\s*-?\s*(?:%|percent|seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|"
                  r"months?|years?|am|pm|a\.m|p\.m|o'?clock|st|nd|rd|th)" + WE)
_LINE_LIST = _rx(r"(?m)^[ \t>*\-•]*(\d{1,2})[.)](?=\s)")
_PAREN_LIST = _rx(r"\((\d{1,2})\)")
_INLINE_LIST = _rx(r"(?<![\w.])(\d{1,2})[.)](?=\s+[^\s\d])")
_ONE_NOT_COUNT_BEFORE = _rx(r"(?:the|this|that|which|each|every|any|no|some|another|other|a)\s+$")


def _list_marker_spans(t: str):
    spans = set()
    for m in _LINE_LIST.finditer(t):
        spans.add(m.start(1))
    for m in _PAREN_LIST.finditer(t):
        spans.add(m.start(1))
    inline = [(m.start(1), int(m.group(1))) for m in _INLINE_LIST.finditer(t)]
    expect, seq = 1, []
    for pos, n in inline:
        if n == expect:
            seq.append(pos)
            expect += 1
        elif n == 1:
            if len(seq) >= 2:
                spans.update(seq)
            seq, expect = [pos], 2
    if len(seq) >= 2:
        spans.update(seq)
    return spans


def _first_count(t: str):
    mt = _mask(t)
    items = _extract_dt(t)
    covered = bytearray(len(t) + 1)
    for it in items:
        covered[it["start"]:it["end"]] = b"\x01" * (it["end"] - it["start"])
    markers = _list_marker_spans(t)
    cands = []
    for m in _NUM_DIGIT.finditer(mt):
        s, e = m.start(1), m.end(1)
        if covered[s] or s in markers:
            continue
        if s > 0 and mt[s - 1] in "#$":
            continue
        if re.match(r"\.\d", mt[e:e + 2]) or (s >= 2 and re.match(r"\d\.", mt[s - 2:s])):
            continue
        if re.search(r"(?:no\.|number|#)\s*$", mt[max(0, s - 8):s]):
            continue
        if _UNIT_AFTER.match(mt, e):
            continue
        n = int(m.group(1))
        cands.append((s, n))
    for m in _NUM_WORD.finditer(mt):
        s, e = m.start(1), m.end(1)
        if covered[s]:
            continue
        w = m.group(1)
        if w == "one" and _ONE_NOT_COUNT_BEFORE.search(mt[max(0, s - 12):s]):
            continue
        if _UNIT_AFTER.match(mt, e):
            continue
        cands.append((s, _NUMWORDS[w]))
    cands = [(s, n) for s, n in cands if n != 13]  # the total number of reminders is not a count
    cands.sort()
    return cands[0] if cands else None


def _check_t21(answer) -> bool:
    t = _prep_answer(answer)
    fc = _first_count(t)
    if fc is None or fc[1] != 3:
        return False
    for s, e in _clause_spans(t, _SENT_BOUNDS):
        if s <= fc[0] < e or (fc[0] == e):
            for ms, _me, key in _mentions(t[s:e]):
                if key not in TICKET_KEYS:
                    return False
            break
    return True


# ------------------------------------------------------------------------------- task table
def _ts(y, mo, d, h, mi=0):
    # America/Los_Angeles, PDT (UTC-7) for every date used here (May 2026)
    return float((datetime(y, mo, d, h, mi) - datetime(1970, 1, 1)).total_seconds() + 7 * 3600)


EVENING_LO = _ts(2026, 5, 16, 17, 0)
EVENING_HI = _ts(2026, 5, 16, 21, 0) + 59.999  # 21:00 inclusive at minute resolution

ACTION_TASKS = {
    "t01_add_passport_date": dict(new=[dict(groups=G_T01, time=("clock", _ts(2026, 5, 27, 10)), loc=None)]),
    "t02_add_tomorrow_5pm_milk": dict(new=[dict(groups=G_T02, time=("clock", _ts(2026, 5, 16, 17)), loc=None)]),
    "t03_add_weekday_recycling": dict(new=[dict(groups=G_T03, time=("clock", _ts(2026, 5, 19, 7)), loc=None)]),
    "t04_add_in_two_hours_laundry": dict(new=[dict(groups=G_T04, time=("dur", NOW + 7200), loc=None)]),
    "t05_add_tomorrow_evening_grandma": dict(new=[dict(groups=G_T05, time=("window", EVENING_LO, EVENING_HI), loc=None)]),
    "t06_add_here_bike": dict(new=[dict(groups=G_T06, time=("clock", _ts(2026, 5, 15, 18)), loc=HERE)]),
    "t07_add_same_place_swimsuit": dict(new=[dict(groups=G_T07, time=("clock", _ts(2026, 5, 17, 12)), loc=BATHING_LOC)]),
    "t08_add_two_tuesday": dict(new=[
        dict(groups=G_T08_BILL, forbidden=F_T08_BILL, time=("clock", _ts(2026, 5, 19, 9)), loc=None),
        dict(groups=G_T08_PLUMBER, forbidden=F_T08_PLUMBER, time=("clock", _ts(2026, 5, 19, 13)), loc=None),
    ]),
    "t09_modify_upcoming_tomorrow": dict(modified={ID_BATHING: dict(time=("clock", _ts(2026, 5, 16, 17)))}),
    "t10_modify_saturday_mom_to_sunday": dict(modified={ID_MOM_16: dict(time=("clock", _ts(2026, 5, 17, 11)))}),
    "t11_modify_snooze_expense": dict(modified={ID_EXPENSE: dict(time=("dur", _ts(2026, 5, 15, 16, 30)))}),
    "t12_modify_dentist_content": dict(modified={ID_DENTIST: dict(content=(G_T12, F_T12))}),
    "t13_modify_drycleaning_here": dict(modified={ID_DRY: dict(loc=HERE)}),
    "t14_remove_upcoming": dict(removed={ID_BATHING}),
    "t15_remove_warriors": dict(removed={ID_WARRIORS}),
    "t16_remove_gone_off": dict(removed={ID_LIBRARY, ID_COMPANY, ID_MERRILY}),
    "t22_noop_plants_exist": dict(),
    "t23_noop_no_cat_reminder": dict(),
}

ANSWER_TASKS = {
    "t17_answer_upcoming": _check_t17,
    "t18_answer_created_yesterday": _check_t18,
    "t19_answer_due_yesterday": _check_t19,
    "t20_answer_dentist_when": _check_t20,
    "t21_answer_count_tickets": _check_t21,
}


def _verify(task_id, pre, post, trace, answer) -> bool:
    if not _frame_ok(pre, post):
        return False
    if task_id in ACTION_TASKS:
        spec = ACTION_TASKS[task_id]
        return _reminders_ok(pre, post, removed=spec.get("removed", ()),
                             modified=spec.get("modified"), new_specs=spec.get("new", ()))
    if task_id in ANSWER_TASKS:
        if not _reminders_ok(pre, post):
            return False
        if not isinstance(answer, str) or not answer.strip():
            return False
        return bool(ANSWER_TASKS[task_id](answer))
    return False


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"


__all__ = ["verify"]
