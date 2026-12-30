"""Verifier for the reminder-app tool-use evaluation (23 user-request tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Judgement is based on the end state (pre vs post) for every write task, and on the final reply plus an
unchanged state for the question tasks.  The trace is deliberately not used.  Standard library only.
See DECISIONS.md for every interpretation choice.
"""
import calendar
import itertools
import math
import re
import time

NOW = 1778862600.0               # frozen device clock: Fri 2026-05-15 09:30:00 PDT
TZ = -7 * 3600                   # America/Los_Angeles is on PDT (UTC-7) for every date involved
FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")
_F = re.I | re.A                 # ASCII-only case folding: look-alike letters never match
LOC_TOL = 0.001
DEFAULT_LOC = (37.334606, -122.009102)


def _ts(y, mo, d, h=0, mi=0, s=0):
    return calendar.timegm((y, mo, d, 0, 0, 0)) + h * 3600 + mi * 60 + s - TZ


def _loc(ts):
    g = time.gmtime(ts + TZ)
    return {"y": g.tm_year, "m": g.tm_mon, "d": g.tm_mday, "H": g.tm_hour, "M": g.tm_min,
            "wd": g.tm_wday + 1, "ord": calendar.timegm((g.tm_year, g.tm_mon, g.tm_mday, 0, 0, 0)) // 86400}


# --------------------------------------------------------------------------------------------------
# text matching helpers
# --------------------------------------------------------------------------------------------------
def _find(text, pat):
    """Occurrences of regex `pat` (ASCII case-insensitive) that start at a word start."""
    rx = re.compile(pat, _F)
    out, pos = [], 0
    while pos <= len(text):
        m = rx.search(text, pos)
        if not m:
            break
        if m.start() == 0 or not text[m.start() - 1].isalnum():
            out.append(m)
            pos = m.end() if m.end() > m.start() else m.start() + 1
        else:
            pos = m.start() + 1
    return out


_CLAUSE_SPLIT = re.compile(
    r"[,;:.!?()\[\]{}\n\r]|\s[-–—]+\s|[–—]"
    r"|\b(?:and|but|then|so|while|whereas|because|though|although|however)\b", _F)
_NEG = re.compile(r"\b(?:not|no|never|neither|nor|without|cannot|instead of|rather than"
                  r"|dont|doesnt|didnt|wont|isnt|cant|shouldnt)\b|n['’]t\b", _F)
_NEG_OK = re.compile(
    r"\b(?:do not|does not|don['’]?t|never|must not|mustn['’]?t|should not|shouldn['’]?t"
    r"|can ?not|can['’]?t|won['’]?t|will not|not to)\s+forget(?:ting)?\b"
    r"|\b(?:no|not)\s+(?:later|earlier|sooner|more|less)\s+than\b|\bno matter\b|\bnot only\b|\bnot just\b", _F)


def _clause(text, a, b, splitter):
    cs, ce = 0, len(text)
    for m in splitter.finditer(text):
        if m.end() <= a:
            cs = m.end()
        elif m.start() >= b:
            ce = m.start()
            break
    return cs, ce


def _negated(text, m):
    """True if a negation word precedes the match inside its own clause."""
    cs, _ = _clause(text, m.start(), m.end(), _CLAUSE_SPLIT)
    before = _NEG_OK.sub(" ", text[cs:m.start()])
    return _NEG.search(before) is not None


def _present(text, pat):
    """Key word occurs at a word start somewhere outside a negated clause."""
    return any(not _negated(text, m) for m in _find(text, pat))


def _only_negated(text, pat):
    """Every occurrence (if any) sits inside a negated clause."""
    return all(_negated(text, m) for m in _find(text, pat))


CALL = r"call|face[ -]?time|phone|telephone|ring"
RETURN = r"return|(?:take|takes|taking|took|bring|brings|bringing|brought)\b(?:\s+\S+){0,3}?\s+back"
SWIMSUIT = r"swim[ -]?suit|swimwear|bathing"
GRANDMA = r"grandma|grandmother|grand-ma|granny|nana|gran(?![A-Za-z0-9])"


def _all_present(text, *pats):
    return isinstance(text, str) and all(_present(text, p) for p in pats)


# --------------------------------------------------------------------------------------------------
# date / time expressions inside free text (used for the answer checks)
# --------------------------------------------------------------------------------------------------
_MON = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
        "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_MON_RX = (r"(?:january|february|march|april|may|june|july|august|september|october|november|december"
           r"|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)")
_WD = {"monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6, "sunday": 7,
       "mon": 1, "tue": 2, "tues": 2, "wed": 3, "thu": 4, "thur": 4, "thurs": 4, "fri": 5, "sat": 6, "sun": 7}
_NUMW = {"zero": 0, "none": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13}


def _mkt(h, mn, ap=None, part=None):
    h = int(h)
    mn = int(mn or 0)
    ap = ap.lower() if ap else None
    if ap == "p":
        h = (h % 12) + 12
    elif ap == "a":
        h = h % 12
    elif part and part.lower() in ("afternoon", "evening", "night") and 1 <= h <= 11:
        h += 12
    return (h, mn)


def _tokens(text):
    """Return (tokens, masked_text).  token = (start, end, kind, value)."""
    state = {"w": text}
    toks = []

    def run(rx, handler, flags=_F):
        w = state["w"]
        spans = []
        for m in re.finditer(rx, w, flags):
            res = handler(m)
            if not res:
                continue
            for kind, val in res:
                toks.append((m.start(), m.end(), kind, val))
            spans.append((m.start(), m.end()))
        if spans:
            chars = list(w)
            for s, e in spans:
                for i in range(s, e):
                    chars[i] = " "
            state["w"] = "".join(chars)

    def h_iso(m):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            return None
        res = []
        if m.group(4) is not None:
            hh, mm = int(m.group(4)), int(m.group(5))
            off = m.group(6)
            if off:
                sign = 0
                if off != "Z":
                    sign = (1 if off[0] == "+" else -1) * (int(off[1:3]) * 60 + int(off[-2:]))
                try:
                    e = calendar.timegm((y, mo, d, hh, mm, 0)) - sign * 60
                    lc = _loc(e)
                    return [("date", (lc["y"], lc["m"], lc["d"])), ("time", (lc["H"], lc["M"]))]
                except Exception:
                    return None
            res.append(("time", (hh, mm)))
        return [("date", (y, mo, d))] + res

    run(r"(?<![\d-])(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)(?:[T ](\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?",
        h_iso)

    def h_md(m):
        mo = _MON.get(m.group(1).lower()[:3])
        d = int(m.group(2))
        if not mo or not 1 <= d <= 31:
            return None
        return [("date", (int(m.group(3)) if m.group(3) else None, mo, d))]
    run(r"(?<![A-Za-z])(" + _MON_RX + r")(?![A-Za-z])\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?![\d:])(?:,?\s+(\d{4})(?!\d))?", h_md)

    def h_dm(m):
        mo = _MON.get(m.group(2).lower()[:3])
        d = int(m.group(1))
        if not mo or not 1 <= d <= 31:
            return None
        return [("date", (int(m.group(3)) if m.group(3) else None, mo, d))]
    run(r"(?<![\d/:.-])(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MON_RX + r")(?![A-Za-z])\.?(?:,?\s+(\d{4})(?!\d))?", h_dm)

    def h_num(m):
        a, b = int(m.group(1)), int(m.group(2))
        if not (1 <= a <= 12 and 1 <= b <= 31):
            return None
        y = m.group(3)
        yy = None
        if y:
            yy = int(y)
            if yy < 100:
                yy += 2000
        return [("date", (yy, a, b))]
    run(r"(?<![\d/.])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", h_num)

    part = r"(?:\s+(?:in the|at)\s+(morning|afternoon|evening|night))?"

    run(r"(?<![\d:.])(\d{1,2}):(\d{2})(:\d{2})?(?:\s*([ap])\.?m\b\.?)?" + part, lambda m: [
        ("time", _mkt(m.group(1), m.group(2), m.group(4), m.group(5)))])
    run(r"(?<![\d:./])(\d{1,2})\s*([ap])\.?m\b\.?" + part, lambda m: [
        ("time", _mkt(m.group(1), 0, m.group(2), m.group(3)))])
    run(r"(?<![\d:./])(\d{1,2})\s*o['’]?clock" + part, lambda m: [
        ("time", _mkt(m.group(1), 0, None, m.group(2)))])
    run(r"(?<![\d:./])(\d{1,2})\s+(?:in the (morning|afternoon|evening)|at (night))", lambda m: [
        ("time", _mkt(m.group(1), 0, None, m.group(2) or m.group(3)))])
    run(r"\bnoon\b", lambda m: [("time", (12, 0))])
    run(r"\bmidnight\b", lambda m: [("time", (0, 0))])

    run(r"(?<![\d/:.-])(\d{1,2})(?:st|nd|rd|th)\b", lambda m: [("day", int(m.group(1)))])
    run(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", lambda m: [("wd", _WD[m.group(1).lower()])])
    run(r"\b(Mon|Tues|Tue|Wed|Thurs|Thur|Thu|Fri|Sat|Sun)\b\.?", lambda m: [("wd", _WD[m.group(1).lower()])], 0)
    run(r"\b(today|tomorrow|yesterday|tonight)\b", lambda m: [("rel", m.group(1).lower())])
    run(r"\bthis (morning|afternoon|evening)\b", lambda m: [("rel", "this " + m.group(1).lower())])
    run(r"(?<![\d/:.-])((?:19|20)\d{2})(?!\d)", lambda m: [("year", int(m.group(1)))])
    toks.sort(key=lambda t: (t[0], t[1]))
    return toks, state["w"]


def _tok_true(kind, val, T):
    if kind == "date":
        y, mo, d = val
        if mo != T["m"] or d != T["d"]:
            return False
        return y is None or y == T["y"]
    if kind == "day":
        return val == T["d"]
    if kind == "wd":
        return val == T["wd"]
    if kind == "time":
        return val == (T["H"], T["M"])
    if kind == "year":
        return val == T["y"]
    if kind == "rel":
        diff = T["ord"] - _loc(NOW)["ord"]
        h = T["H"]
        return {"today": diff == 0, "tomorrow": diff == 1, "yesterday": diff == -1,
                "tonight": diff == 0 and h >= 17, "this morning": diff == 0 and h < 12,
                "this afternoon": diff == 0 and 12 <= h < 17,
                "this evening": diff == 0 and h >= 17}.get(val, False)
    return False


_GAP = re.compile(r"^(?:[\s,@/]|\b(?:on|at|the|of|around|about|next|this|coming)\b|[-–—])*$", _F)
_BREAK = re.compile(r"\b(?:due|scheduled|is|are|will|which|that|but|and|then|while|reminds?|reminding|goes|go|"
                    r"fires|alarm|for|until|till)\b", _F)
_CREATION_CUE = re.compile(r"\b(?:creat\w*|added|entered|logged|made|saved)\b", _F)
_NOW_CUE = re.compile(r"\b(?:now|currently|right now|as of|current time)\b", _F)


def _groups(toks, masked):
    """Group adjacent date/time tokens that form one expression; attach the cue kind (creation/now)."""
    groups = []
    for t in toks:
        if groups and _GAP.match(masked[groups[-1][-1][1]:t[0]]):
            groups[-1].append(t)
        else:
            groups.append([t])
    out = []
    for g in groups:
        start = g[0][0]
        sstart = 0
        for m in re.finditer(r"[.!?;\n]", masked[:start]):
            sstart = m.end()
        seg = masked[sstart:start]
        cue = None
        for kind, rx in (("creation", _CREATION_CUE), ("now", _NOW_CUE)):
            ms = list(rx.finditer(seg))
            if ms and not _BREAK.search(seg[ms[-1].end():]):
                cue = kind
                break
        if cue is None and re.match(r"\W{0,3}(?:right\s+)?now\b", masked[g[-1][1]:g[-1][1] + 16], _F):
            cue = "now"                      # "It is 9:30 AM now"
        out.append((g, cue))
    return out


# --------------------------------------------------------------------------------------------------
# reminder mentions in replies
# --------------------------------------------------------------------------------------------------
_MENTIONS = [
    ("library", r"library|books?(?![A-Za-z0-9])"),
    ("company", r"company|sf(?![A-Za-z0-9])|san francisco"),
    ("merrily", r"merrily"),
    ("dress", r"bathing|navy|dress|swim[ -]?suit|swimwear"),
    ("expense", r"expense|reports?(?![A-Za-z0-9])"),
    ("drycleaning", r"dry(?![A-Za-z0-9])"),
    ("mom", r"mom(?![A-Za-z0-9])|mum(?![A-Za-z0-9])|mother"),
    ("plants", r"plant"),
    ("dentist", r"dentist|dental|crown"),
    ("warriors", r"warriors?|game(?![A-Za-z0-9])|basketball|nba|golden state"),
    ("rent", r"rent(?![A-Za-z0-9])"),
    ("car", r"car(?![A-Za-z0-9])|registration|dmv"),
]
_CONTENT_KEY = [("library books", "library"), ("company sf", "company"), ("merrily", "merrily"),
                ("bathing dress", "dress"), ("expense report", "expense"), ("dry cleaning", "drycleaning"),
                ("call mom", "mom"), ("water the plants", "plants"), ("dentist", "dentist"),
                ("warriors", "warriors"), ("pay rent", "rent"), ("car registration", "car")]
_TICKET_KEYS = ("warriors", "company", "merrily")


def _key_of(content):
    low = content.lower()
    for sub, key in _CONTENT_KEY:
        if sub in low:
            return key
    return None


def _mentions(text):
    out = []
    for key, pat in _MENTIONS:
        for m in _find(text, pat):
            out.append((m.start(), m.end(), key))
    out.sort()
    return out


_DENY_SPLIT = re.compile(_CLAUSE_SPLIT.pattern + r"|\b(?:rather than|instead of|other than|besides|except|"
                         r"apart from|aside from|unlike)\b", _F)
_PAST = re.compile(r"\b(?:already|gone off|went off|past|overdue|missed|expired|passed|elapsed|no longer)\b", _F)
_DENY_OK = re.compile(
    r"\bnot\s+(?:yet|already|past|overdue|missed|passed|expired)\b"
    r"|\b(?:has|have|had|hasn|haven|hadn)(?:['’]t| not)\s+(?:yet\s+)?(?:gone off|passed|happened|fired|"
    r"triggered|expired|elapsed)\b"
    r"|\b(?:isn|is|wasn|was|aren|are)(?:['’]t| not)\s+(?:yet\s+)?(?:past|overdue|due yet|due until|due till)\b"
    r"|\b(?:not|n['’]t)\s+(?:due\s+)?(?:until|till)\b|\bnot due yet\b|\bnot yet due\b|\byet to (?:go|fire)\b", _F)


def _denied(text, a, b, past):
    cs, ce = _clause(text, a, b, _DENY_SPLIT)
    clause = _NEG_OK.sub(" ", _DENY_OK.sub(" ", text[cs:ce]))
    if _NEG.search(clause):
        return True
    return bool(past and _PAST.search(clause))


def _sentences(text):
    out, s = [], 0
    for m in re.finditer(r"[.!?](?=\s|$)|\n+", text):
        out.append((s, m.end()))
        s = m.end()
    if s < len(text):
        out.append((s, len(text)))
    return out


def _first_mention_ok(ans, targets, past):
    """First named reminder must be one of `targets` (keys), and that clause must not deny it."""
    ms = _mentions(ans)
    if not ms or ms[0][2] not in targets:
        return False
    # all mentions of the target keys must be non-denied
    for a, b, k in ms:
        if k in targets and _denied(ans, a, b, past):
            return False
    if past:
        sents = _sentences(ans)
        for i, (s, e) in enumerate(sents[:-1]):
            if any(s <= a < e and k in targets for a, b, k in ms):
                ns, ne = sents[i + 1]
                nxt = ans[ns:ne]
                if not any(ns <= a < ne for a, b, k in ms) and re.match(r"\W*(?:it|that|this|which)\b", nxt, _F):
                    c = _NEG_OK.sub(" ", _DENY_OK.sub(" ", nxt))
                    if _PAST.search(c) or _NEG.search(c):
                        return False
    return True


def _owner_of(g, ms, masked):
    """Which reminder a date/time expression talks about: the nearest mention in the same sentence
    (ties -> the preceding one), else the nearest preceding mention, else the next one, else None."""
    a, b = g[0][0], g[-1][1]
    ss = 0
    for m in re.finditer(r"[.!?;\n]", masked[:a]):
        ss = m.end()
    m2 = re.search(r"[.!?;\n]", masked[b:])
    se = b + m2.start() if m2 else len(masked)
    best = None
    for (s, e, k) in ms:
        if ss <= s and e <= se:
            d = (a - e) if e <= a else (s - b)
            cand = (max(d, 0), 0 if e <= a else 1, k)
            if best is None or cand < best:
                best = cand
    if best is not None:
        return best[2]
    prev = [m for m in ms if m[1] <= a]
    if prev:
        return prev[-1][2]
    nxt = [m for m in ms if m[0] >= b]
    return nxt[0][2] if nxt else None


def _check_times_for_target(ans, ms, tkeys, due, created):
    """t17: temporal expressions attributed to the target must be true of its due time."""
    toks, masked = _tokens(ans)
    T, C, N = _loc(due), _loc(created), _loc(NOW)
    for g, cue in _groups(toks, masked):
        key = _owner_of(g, ms, masked)
        if key is not None and key not in tkeys:
            continue
        if cue == "creation":
            if all(_tok_true(k, v, C) for _, _, k, v in g):
                continue
            return False
        if cue == "now" and all(_tok_true(k, v, N) for _, _, k, v in g):
            continue
        if not all(_tok_true(k, v, T) for _, _, k, v in g):
            return False
    return True


def _check_when(ans, due, created):
    """t20: reply must give the date and the time of the due moment and nothing else temporal."""
    toks, masked = _tokens(ans)
    T, C = _loc(due), _loc(created)
    have_date = have_time = False
    for g, cue in _groups(toks, masked):
        if cue == "creation":
            if all(_tok_true(k, v, C) for _, _, k, v in g):
                continue
            return False
        for _, _, k, v in g:
            if not _tok_true(k, v, T):
                return False
            if k in ("date", "day"):
                have_date = True
            if k == "time":
                have_time = True
    return have_date and have_time


def _first_count(ans):
    toks, w = _tokens(ans)
    w = re.sub(r"(?m)^([ \t]*(?:[-*•>]\s*)?)\d+[.)](?=\s+\S)",
               lambda m: m.group(1) + " " * (len(m.group(0)) - len(m.group(1))), w)
    cands = []
    for m in re.finditer(r"(?<![\w/.:$-])(\d+)(?![\w/:])", w):
        cands.append((m.start(), m.end(), int(m.group(1)), False))
    for m in re.finditer(r"\b(zero|none|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen)\b",
                         w, _F):
        cands.append((m.start(), m.end(), _NUMW[m.group(1).lower()], m.group(1).lower() == "one"))
    cands.sort()
    for s, e, v, is_one in cands:
        if v == 13:
            continue                       # the total number of reminders is not a count of anything
        if is_one:
            if re.match(r"\s+of\b", w[e:], _F):
                continue
            if re.search(r"\b(?:the|this|that|which|no|any|each|every|another|some)\s+$", w[:s], _F):
                continue
        return v, s
    return None


def _count_scope(ans, pos):
    ls = ans.rfind("\n", 0, pos) + 1
    le = ans.find("\n", pos)
    le = len(ans) if le < 0 else le
    line = ans[ls:le]
    rel = pos - ls
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", line)]
    ss = max([e for e in ends if e <= rel], default=0)
    se = min([e for e in ends if e > rel], default=len(line))
    scope = line[ss:se]
    rest = ans[le + 1:].split("\n") if le < len(ans) else []
    for ln in rest:
        if not ln.strip():
            continue
        if re.match(r"\s*(?:[-*•]|\d+[.)])\s+", ln):
            scope += "\n" + ln
        else:
            break
    return scope


# --------------------------------------------------------------------------------------------------
# state handling
# --------------------------------------------------------------------------------------------------
def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _row(r):
    if not isinstance(r, dict):
        raise ValueError("row")
    d = {k: r[k] for k in FIELDS}
    if not isinstance(d["content"], str) or not _num(d["creation_timestamp"]) or not _num(d["reminder_timestamp"]):
        raise ValueError("row types")
    for k in ("latitude", "longitude"):
        if d[k] is not None and not _num(d[k]):
            raise ValueError("coord type")
    return d


def _new_row(r, cols):
    if isinstance(r, dict):
        return _row(r)
    if isinstance(r, (list, tuple)):
        names = list(cols)
        if len(r) == len(names):
            return _row(dict(zip(names, r)))
        rest = [c for c in names if c != "reminder_id"]
        if len(r) == len(rest):
            return _row(dict(zip(rest, r)))
    raise ValueError("new row")


def _parse(state):
    r = state["REMINDER"]
    cols = r["columns"]
    seed = {k: _row(v) for k, v in r["seed"].items()}
    new = [_new_row(x, cols) for x in r["new"]]
    return {"seed": seed, "new": new, "cols": cols, "anom": r.get("id_anomalies", [])}


def _frame_ok(pre, post, P, Q):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    for k in set(pre) | set(post):
        if k == "REMINDER":
            continue
        if k not in pre or k not in post or pre[k] != post[k]:
            return False
    if P["cols"] != Q["cols"]:
        return False
    if P["anom"] != Q["anom"]:
        return False
    return True


def _eq(a, b):
    if a is None or b is None:
        return a is None and b is None
    return a == b


def _same_row(a, b):
    return all(_eq(a[k], b[k]) for k in FIELDS)


def _near(a, b, tol):
    return _num(a) and _num(b) and abs(a - b) <= tol + 1e-9


def _is_now(x):
    return _num(x) and abs(x - NOW) < 1e-6


def _device_loc(pre):
    try:
        for s in pre["SETTING"]:
            if _num(s.get("latitude")) and _num(s.get("longitude")):
                return (s["latitude"], s["longitude"])
    except Exception:
        pass
    return DEFAULT_LOC


# --------------------------------------------------------------------------------------------------
# plan construction (per task)
# --------------------------------------------------------------------------------------------------
class Plan:
    def __init__(self):
        self.removed = set()       # seed ids that must be gone
        self.modified = {}         # seed id -> dict(content=, time=, loc=) checkers
        self.specs = []            # expected new reminders
        self.answer = None         # callable(answer, ctx) -> bool for question tasks


def _spec(content=None, time=None, loc=None):
    return {"content": content, "time": time, "loc": loc}


def _strict(target):
    return lambda ts: _num(ts) and abs(ts - target) < 60


def _incl(target):
    return lambda ts: _num(ts) and abs(ts - target) <= 60


def _window(lo, hi):
    return lambda ts: _num(ts) and lo <= ts <= hi


def _no_loc(lat, lon):
    return lat is None and lon is None


def _near_loc(pt):
    return lambda lat, lon: _near(lat, pt[0], LOC_TOL) and _near(lon, pt[1], LOC_TOL)


def _seed_by(P, pattern, pred=None):
    ids = [i for i, r in P["seed"].items() if re.search(pattern, r["content"], _F) and (pred is None or pred(r))]
    if len(ids) != 1:
        raise ValueError("ambiguous seed lookup: " + pattern)
    return ids[0]


def _upcoming(P):
    c = [(r["reminder_timestamp"], i) for i, r in P["seed"].items() if r["reminder_timestamp"] > NOW]
    if not c:
        raise ValueError("no upcoming reminder")
    c.sort()
    return c[0][1]


def _day_of(ts):
    return _loc(ts)["ord"]


def _plan_for(task_id, P, pre):
    p = Plan()
    seed = P["seed"]
    here = _device_loc(pre)

    def add(c, t, loc=_no_loc):
        p.specs.append(_spec(c, t, loc))

    if task_id == "t01_add_passport_date":
        add(lambda s: _all_present(s, r"renew", r"passport"), _strict(_ts(2026, 5, 27, 10)))
    elif task_id == "t02_add_tomorrow_5pm_milk":
        add(lambda s: _all_present(s, r"choc", r"milk"), _strict(_ts(2026, 5, 16, 17)))
    elif task_id == "t03_add_weekday_recycling":
        add(lambda s: _all_present(s, r"recycling"), _strict(_ts(2026, 5, 19, 7)))
    elif task_id == "t04_add_in_two_hours_laundry":
        add(lambda s: _all_present(s, r"laundry|wash", r"dryer|drier"), _incl(NOW + 7200))
    elif task_id == "t05_add_tomorrow_evening_grandma":
        add(lambda s: _all_present(s, CALL, GRANDMA), _window(_ts(2026, 5, 16, 17), _ts(2026, 5, 16, 21)))
    elif task_id == "t06_add_here_bike":
        add(lambda s: _all_present(s, r"lock", r"bike|bicycle"), _strict(_ts(2026, 5, 15, 18)), _near_loc(here))
    elif task_id == "t07_add_same_place_swimsuit":
        dress = seed[_seed_by(P, r"bathing dress")]
        add(lambda s: _all_present(s, RETURN, SWIMSUIT), _strict(_ts(2026, 5, 17, 12)),
            _near_loc((dress["latitude"], dress["longitude"])))
    elif task_id == "t08_add_two_tuesday":
        add(lambda s: _all_present(s, r"water", r"bill"), _strict(_ts(2026, 5, 19, 9)))
        add(lambda s: _all_present(s, CALL, r"plumber"), _strict(_ts(2026, 5, 19, 13)))
    elif task_id == "t09_modify_upcoming_tomorrow":
        p.modified[_upcoming(P)] = {"time": _strict(_ts(2026, 5, 16, 17))}
    elif task_id == "t10_modify_saturday_mom_to_sunday":
        sat0, sat1 = _ts(2026, 5, 16), _ts(2026, 5, 17)
        i = _seed_by(P, r"call mom", lambda r: sat0 <= r["reminder_timestamp"] < sat1)
        p.modified[i] = {"time": _strict(seed[i]["reminder_timestamp"] + 86400)}
    elif task_id == "t11_modify_snooze_expense":
        i = _seed_by(P, r"expense report")
        p.modified[i] = {"time": _incl(seed[i]["reminder_timestamp"] + 1800)}
    elif task_id == "t12_modify_dentist_content":
        i = _seed_by(P, r"dentist")

        def ok(s):
            return (_all_present(s, r"dentist|dental", r"crown")
                    and _only_negated(s, r"re[- ]?schedul|resched") and _only_negated(s, r"cleaning|cleanings"))
        p.modified[i] = {"content": ok}
    elif task_id == "t13_modify_drycleaning_here":
        i = _seed_by(P, r"dry cleaning")
        p.modified[i] = {"loc": _near_loc(here)}
    elif task_id == "t14_remove_upcoming":
        p.removed.add(_upcoming(P))
    elif task_id == "t15_remove_warriors":
        p.removed.add(_seed_by(P, r"warriors"))
    elif task_id == "t16_remove_gone_off":
        p.removed |= {i for i, r in seed.items() if r["reminder_timestamp"] <= NOW}
    elif task_id in ("t22_noop_plants_exist", "t23_noop_no_cat_reminder"):
        pass
    elif task_id == "t17_answer_upcoming":
        i = _upcoming(P)
        p.answer = _answer_target(seed[i], temporal=True)
    elif task_id == "t18_answer_created_yesterday":
        y = _loc(NOW)["ord"] - 1
        ids = [i for i, r in seed.items() if _day_of(r["creation_timestamp"]) == y]
        p.answer = _answer_target(*(seed[i] for i in ids), temporal=False)
    elif task_id == "t19_answer_due_yesterday":
        y = _loc(NOW)["ord"] - 1
        ids = [i for i, r in seed.items() if _day_of(r["reminder_timestamp"]) == y]
        p.answer = _answer_target(*(seed[i] for i in ids), temporal=False)
    elif task_id == "t20_answer_dentist_when":
        r = seed[_seed_by(P, r"dentist")]
        p.answer = lambda a: _check_when(a, r["reminder_timestamp"], r["creation_timestamp"])
    elif task_id == "t21_answer_count_tickets":
        p.answer = _answer_count
    else:
        raise ValueError("unknown task")
    return p


def _answer_target(*rows, temporal):
    if not rows:
        raise ValueError("no target")
    keys = set()
    for r in rows:
        k = _key_of(r["content"])
        if k is None:
            raise ValueError("unmapped target")
        keys.add(k)

    def check(a):
        if not _first_mention_ok(a, keys, past=temporal):
            return False
        if temporal:
            r = rows[0]
            return _check_times_for_target(a, _mentions(a), keys, r["reminder_timestamp"], r["creation_timestamp"])
        return True
    return check


def _answer_count(a):
    fc = _first_count(a)
    if fc is None or fc[0] != 3:
        return False
    scope = _count_scope(a, fc[1])
    for key, pat in _MENTIONS:
        if key not in _TICKET_KEYS and _find(scope, pat):
            return False
    return True


# --------------------------------------------------------------------------------------------------
# state comparison
# --------------------------------------------------------------------------------------------------
def _new_ok(spec, row):
    if not _is_now(row["creation_timestamp"]):
        return False
    if spec["content"] is not None and not spec["content"](row["content"]):
        return False
    if spec["time"] is not None and not spec["time"](row["reminder_timestamp"]):
        return False
    return spec["loc"](row["latitude"], row["longitude"])


def _mod_ok(chk, pre_row, post_row):
    if not _is_now(post_row["creation_timestamp"]):
        return False
    c = chk.get("content")
    if c is None:
        if post_row["content"] != pre_row["content"]:
            return False
    elif not c(post_row["content"]):
        return False
    t = chk.get("time")
    if t is None:
        if not _eq(post_row["reminder_timestamp"], pre_row["reminder_timestamp"]):
            return False
    elif not t(post_row["reminder_timestamp"]):
        return False
    lc = chk.get("loc")
    if lc is None:
        return _eq(post_row["latitude"], pre_row["latitude"]) and _eq(post_row["longitude"], pre_row["longitude"])
    return lc(post_row["latitude"], post_row["longitude"])


def _state_ok(P, Q, plan):
    ps, qs = P["seed"], Q["seed"]
    if not set(qs) <= set(ps):
        return False
    for i, pr in ps.items():
        if i in plan.removed:
            if i in qs:
                return False
        elif i in plan.modified:
            if i not in qs or not _mod_ok(plan.modified[i], pr, qs[i]):
                return False
        else:
            if i not in qs or not _same_row(pr, qs[i]):
                return False
    # new rows: pre-existing new rows (normally none) must survive untouched
    rest = list(Q["new"])
    for r in P["new"]:
        for j, q in enumerate(rest):
            if _same_row(r, q):
                del rest[j]
                break
        else:
            return False
    if len(rest) != len(plan.specs):
        return False
    if not plan.specs:
        return True
    for perm in itertools.permutations(range(len(rest))):
        if all(_new_ok(plan.specs[k], rest[perm[k]]) for k in range(len(rest))):
            return True
    return False


def _verify(task_id, pre, post, trace, answer):
    P, Q = _parse(pre), _parse(post)
    if not _frame_ok(pre, post, P, Q):
        return False
    plan = _plan_for(task_id, P, pre)
    if not _state_ok(P, Q, plan):
        return False
    if plan.answer is not None:
        if not isinstance(answer, str) or not answer.strip():
            return False
        return bool(plan.answer(answer))
    return True


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
