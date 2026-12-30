"""Verifier for the reminder-app tool-use environment (23 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

The end state decides write tasks; the reply text decides question tasks (plus
"nothing was written").  Pure standard library, deterministic, never raises.
See DECISIONS.md for every interpretation choice.
"""

import math
import re
from datetime import date, datetime, timedelta, timezone

# ---------------------------------------------------------------------------
# Fixed world facts
# ---------------------------------------------------------------------------

# America/Los_Angeles is on PDT (UTC-7) for every date these tasks touch
# (May/June 2026).  A fixed offset avoids reading the tz database at grading.
TZ = timezone(timedelta(hours=-7))
NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT, frozen clock
NOW_DT = datetime.fromtimestamp(NOW, TZ)

ID_CAR = "07ad7b84-f7ed-55ec-a988-a458d3847036"       # Renew car registration  Fri 5/29 12:00
ID_MOM_LATE = "256a48f9-9931-59df-a0a2-bed533645766"  # Call mom                Sat 5/23 11:00
ID_RENT = "3b2729a8-4029-5944-82c8-2e0524405047"      # Pay rent                Mon 6/1 09:00
ID_BATH = "54f20be9-eac3-5e76-8e57-724e48d3d477"      # navy bathing dress      Fri 5/15 10:30 (upcoming)
ID_DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"       # Pick up dry cleaning    Fri 5/15 18:30
ID_LIB = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"       # Return library books    Wed 5/13 18:00 (past)
ID_WAR = "815135de-edc2-594e-a160-165c92cfa089"       # Warriors tickets        Wed 5/20 12:00
ID_CSF = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"       # Company SF tickets      Thu 5/14 09:30 (past)
ID_DENT = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"      # dentist                 Mon 5/18 09:00
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"    # Water the plants        Sun 5/17 10:00
ID_MER = "da2b856e-9390-511f-bcbe-7005f72cbf5e"       # Merrily tickets         Fri 5/15 09:29 (past)
ID_EXP = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"       # Submit expense report   Fri 5/15 16:00
ID_MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"   # Call mom                Sat 5/16 11:00

ALL_SEED_IDS = {ID_CAR, ID_MOM_LATE, ID_RENT, ID_BATH, ID_DRY, ID_LIB, ID_WAR,
                ID_CSF, ID_DENT, ID_PLANTS, ID_MER, ID_EXP, ID_MOM_SAT}
TICKET_IDS = {ID_CSF, ID_WAR, ID_MER}

FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


def _local_ts(y, mo, d, h=0, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=TZ).timestamp()


def _dt(ts):
    return datetime.fromtimestamp(ts, TZ)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _clock_ok(t, target):
    """Stated clock time: strictly less than 60 s away."""
    return _is_num(t) and abs(t - target) < 60


def _dur_ok(t, target):
    """Duration-derived time (in two hours, snooze 30 min): 60 s inclusive."""
    return _is_num(t) and abs(t - target) <= 60


def _no_loc(r):
    return r["latitude"] is None and r["longitude"] is None


def _loc_near(r, lat, lon, tol=0.001):
    a, b = r["latitude"], r["longitude"]
    if not (_is_num(a) and _is_num(b) and _is_num(lat) and _is_num(lon)):
        return False
    return abs(a - lat) <= tol + 1e-12 and abs(b - lon) <= tol + 1e-12


def _same_loc(r, old):
    for k in ("latitude", "longitude"):
        a, b = r[k], old[k]
        if a is None or b is None:
            if not (a is None and b is None):
                return False
        elif not (_is_num(a) and _is_num(b) and abs(a - b) <= 0.001 + 1e-12):
            return False
    return True


def _ws(x):
    return " ".join(str(x).split()).lower()


def _same_content(r, old):
    return isinstance(r["content"], str) and _ws(r["content"]) == _ws(old["content"])


def _same_time(r, old):
    return _is_num(r["reminder_timestamp"]) and abs(r["reminder_timestamp"] - old["reminder_timestamp"]) <= 1e-3


def _row(raw, columns):
    """Normalise a reminder row (dict, or list in column order) to a dict of FIELDS."""
    if isinstance(raw, dict):
        d = raw
    elif isinstance(raw, (list, tuple)):
        cols = list(columns) if isinstance(columns, (list, tuple)) else ["reminder_id", *FIELDS]
        if len(raw) == len(cols):
            d = dict(zip(cols, raw))
        elif len(raw) == len(cols) - 1 and "reminder_id" in cols:
            d = dict(zip([c for c in cols if c != "reminder_id"], raw))
        else:
            return None
    else:
        return None
    for f in FIELDS:
        if f not in d:
            return None
    if not isinstance(d["content"], str):
        return None
    if not _is_num(d["creation_timestamp"]) or not _is_num(d["reminder_timestamp"]):
        return None
    for k in ("latitude", "longitude"):
        if d[k] is not None and not _is_num(d[k]):
            return None
    return {f: d[f] for f in FIELDS}


def _canon(x):
    """Order-insensitive canonical form for comparing non-reminder tables."""
    if isinstance(x, dict):
        return ("d", tuple(sorted((str(k), _canon(v)) for k, v in x.items())))
    if isinstance(x, (list, tuple)):
        return ("l", tuple(sorted((_canon(v) for v in x), key=repr)))
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return ("v", repr(x))
    if isinstance(x, (int, float)):
        return ("n", repr(float(x)))
    return ("o", repr(x))


# ---------------------------------------------------------------------------
# State checking
# ---------------------------------------------------------------------------

def _check_state(pre, post, adds=(), mods=None, removes=()):
    """adds: list of predicates over new rows (exact count, perfect matching).
    mods: {seed_id: predicate(old_row, new_row)}; removes: set of seed ids.
    Every other seed reminder must be byte-for-byte untouched; nothing outside
    REMINDER may change."""
    mods = mods or {}
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre.keys()) != set(post.keys()):
        return False
    for k in pre:
        if k == "REMINDER":
            continue
        if _canon(pre[k]) != _canon(post[k]):
            return False
    if "SANDBOX" in pre and pre.get("SANDBOX") != post.get("SANDBOX"):
        return False

    pr, po = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return False
    if set(pr.keys()) != set(po.keys()):
        return False
    if "columns" in pr and pr.get("columns") != po.get("columns"):
        return False
    if "id_anomalies" in po and po.get("id_anomalies"):
        return False
    columns = pr.get("columns")
    pre_seed, post_seed = pr.get("seed"), po.get("seed")
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        return False
    pre_new, post_new = pr.get("new", []), po.get("new")
    if not isinstance(post_new, list) or not isinstance(pre_new, list) or pre_new:
        return False

    if not set(post_seed) <= set(pre_seed):
        return False
    if set(pre_seed) - set(post_seed) != set(removes):
        return False
    for rid in mods:
        if rid not in post_seed:
            return False
    for rid, new_raw in post_seed.items():
        old_raw = pre_seed[rid]
        if rid in mods:
            old, new = _row(old_raw, None), _row(new_raw, None)
            if old is None or new is None:
                return False
            if abs(new["creation_timestamp"] - NOW) > 1.0:
                return False
            if not mods[rid](old, new):
                return False
        else:
            if old_raw != new_raw:
                return False

    rows = []
    for raw in post_new:
        r = _row(raw, columns)
        if r is None:
            return False
        if abs(r["creation_timestamp"] - NOW) > 1.0:
            return False
        rows.append(r)
    if len(rows) != len(adds):
        return False
    return _perfect_match(rows, list(adds))


def _perfect_match(rows, preds):
    if not preds:
        return not rows
    first = preds[0]
    for i, r in enumerate(rows):
        if first(r) and _perfect_match(rows[:i] + rows[i + 1:], preds[1:]):
            return True
    return False


# ---------------------------------------------------------------------------
# Text utilities: normalisation, clauses, negation
# ---------------------------------------------------------------------------

_WD_NAMES = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)"
_MON_NAMES = (r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
              r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)")


def _norm(s):
    if not isinstance(s, str):
        return ""
    s = (s.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
         .replace("\u201c", '"').replace("\u201d", '"')
         .replace("\u00a0", " ").replace("\u202f", " ").replace("\u2009", " "))
    s = s.lower()
    s = s.replace("**", "").replace("__", "").replace("`", "")
    s = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", s)
    # glue date expressions so commas inside them do not split clauses
    s = re.sub(r"\b(" + _WD_NAMES + r")\.?,\s+(?=\d|the\s+\d|" + _MON_NAMES + r"\b)", r"\1 ", s)
    s = re.sub(r"\b(\d{1,2}(?:st|nd|rd|th)?),\s*((?:19|20)\d{2})\b", r"\1 \2", s)
    return s


_CLAUSE_BOUND = re.compile(
    r"[,;!?()\[\]{}\n\u2014\u2013]|(?<!\d)[:.]|[:.](?!\d)|\s-+\s"
    r"|\b(?:but|and|or|while|whereas|although|though|which)\b")
_SENT_BOUND = re.compile(r"[.!?;]+(?=\s|$)|\n")

_NEG_CUE = re.compile(
    r"\b(?:not|no|never|none|nor|neither|without|instead\s+of|rather\s+than|cannot|nothing|nobody|except)\b"
    r"|n't\b"
    r"|\b(?:dont|doesnt|didnt|wont|isnt|arent|wasnt|werent|cant|shouldnt|havent|hasnt|neednt)\b")
_NEG_EXC = re.compile(
    r"\s*(?:to\s+)?(?:forget|miss|later|fail|matter|only|problem|worries|worry|doubt|sooner|more\s+than|less\s+than)\b")
# extra non-negating phrases in replies ("no other reminder before ...", "nothing until ...")
_NEG_EXC_ANS = re.compile(
    r"\s*(?:other|more|else|further|additional|until|till|before|earlier|sooner|besides|apart|aside)\b")
_NEG_POST = re.compile(
    r"(?:\bnot|n't|\bno\s+longer)\s+(?:be\s+)?(?:need(?:ed|s)?|necessary|required)\b|\bneed\s+not\b"
    r"|\bunnecessary\b|\bcancel(?:l?ed)?\b|\bno\s+need\b")


def _clause_span(t, pos):
    start, end = 0, len(t)
    for m in _CLAUSE_BOUND.finditer(t):
        if m.end() <= pos:
            start = m.end()
        elif m.start() >= pos:
            end = m.start()
            break
        else:  # match straddles pos (e.g. the keyword itself is "and"); treat as inside
            continue
    return start, end


def _clauses(t, lo=0, hi=None):
    hi = len(t) if hi is None else hi
    out, start = [], lo
    for m in _CLAUSE_BOUND.finditer(t, lo, hi):
        if m.start() > start:
            out.append((start, m.start()))
        start = m.end()
    if hi > start:
        out.append((start, hi))
    return out


def _sentences(t):
    out, start = [], 0
    for m in _SENT_BOUND.finditer(t):
        if m.start() > start:
            out.append((start, m.start()))
        start = m.end()
    if len(t) > start:
        out.append((start, len(t)))
    return out


def _has_neg_cue(segment, answer=False):
    for m in _NEG_CUE.finditer(segment):
        if _NEG_EXC.match(segment, m.end()):
            continue
        if answer and _NEG_EXC_ANS.match(segment, m.end()):
            continue
        return True
    return False


def _is_negated(t, pos, answer=False):
    cs, ce = _clause_span(t, pos)
    if _has_neg_cue(t[cs:pos], answer):
        return True
    if _NEG_POST.search(t[cs:ce]):
        return True
    return False


def _kw(t, pattern):
    """True if pattern matches somewhere outside a negated clause."""
    for m in re.finditer(pattern, t):
        if not _is_negated(t, m.start()):
            return True
    return False


def _only_negated(t, pattern):
    for m in re.finditer(pattern, t):
        if not _is_negated(t, m.start()):
            return False
    return True


# Key-word patterns (word-start, case-insensitive via _norm lowercasing).
KW_RENEW = r"\brenew"
KW_PASSPORT = r"\bpassport"
KW_CHOC = r"\bchoc"
KW_MILK = r"\bmilk"
KW_RECYCLING = r"\brecycl"
KW_LAUNDRY = r"\blaundry|\blaundries|\bwash"
KW_DRYER = r"\bdryer|\bdrier"
KW_CALL = r"\bcall|\bfacetim|\bphon|\btelephon|\bring"
KW_GRANDMA = r"\bgrandma|\bgrandmother|\bgrand-ma|\bgran(?:s|'s)?\b|\bgranny|\bnana"
KW_LOCK = r"\block"
KW_BIKE = r"\bbike|\bbiking|\bbicycl"
KW_SWIM = r"\bswimsuit|\bswim suit|\bbathing|\bswimwear"
KW_WATER = r"\bwater"
KW_BILL = r"\bbill"
KW_PLUMBER = r"\bplumber"
KW_DENTIST = r"\bdentist|\bdental"
KW_CROWN = r"\bcrown"
KW_RESCHED = r"\breschedul"
KW_CLEAN = r"\bclean"


def _has_return(t):
    if _kw(t, r"\breturn"):
        return True
    for m in re.finditer(r"\b(?:take|takes|taking|took|bring|brings|bringing|brought)\b", t):
        if _is_negated(t, m.start()):
            continue
        cs, ce = _clause_span(t, m.start())
        if re.search(r"\bback\b", t[m.end():ce]):
            return True
    return False


# ---------------------------------------------------------------------------
# Content predicates for write tasks
# ---------------------------------------------------------------------------

def _c(r):
    return _norm(r["content"])


def _p_t01(r):
    t = _c(r)
    return (_kw(t, KW_RENEW) and _kw(t, KW_PASSPORT)
            and _clock_ok(r["reminder_timestamp"], _local_ts(2026, 5, 27, 10)) and _no_loc(r))


def _p_t02(r):
    t = _c(r)
    if re.search(r"\bmilk\s+choc", t) and not re.search(r"\bchoc\w*\s+milk", t):
        return False
    return (_kw(t, KW_CHOC) and _kw(t, KW_MILK)
            and _clock_ok(r["reminder_timestamp"], _local_ts(2026, 5, 16, 17)) and _no_loc(r))


def _p_t03(r):
    t = _c(r)
    return (_kw(t, KW_RECYCLING)
            and _clock_ok(r["reminder_timestamp"], _local_ts(2026, 5, 19, 7)) and _no_loc(r))


def _p_t04(r):
    t = _c(r)
    if re.search(r"\b(?:out\s+of|from)\s+(?:the\s+|my\s+)?(?:dryer|drier)", t):
        return False
    return (_kw(t, KW_LAUNDRY) and _kw(t, KW_DRYER)
            and _dur_ok(r["reminder_timestamp"], NOW + 7200) and _no_loc(r))


def _p_t05(r):
    t = _c(r)
    ts = r["reminder_timestamp"]
    lo, hi = _local_ts(2026, 5, 16, 17, 0), _local_ts(2026, 5, 16, 21, 1)
    return (_kw(t, KW_CALL) and _kw(t, KW_GRANDMA)
            and _is_num(ts) and lo <= ts < hi and _no_loc(r))


def _make_p_t06(here):
    def p(r):
        t = _c(r)
        return (_kw(t, KW_LOCK) and _kw(t, KW_BIKE)
                and _clock_ok(r["reminder_timestamp"], _local_ts(2026, 5, 15, 18))
                and _loc_near(r, here[0], here[1]))
    return p


def _make_p_t07(place):
    def p(r):
        t = _c(r)
        return (_has_return(t) and _kw(t, KW_SWIM)
                and _clock_ok(r["reminder_timestamp"], _local_ts(2026, 5, 17, 12))
                and _loc_near(r, place[0], place[1]))
    return p


def _p_t08_bill(r):
    t = _c(r)
    return (_kw(t, KW_WATER) and _kw(t, KW_BILL) and not re.search(KW_PLUMBER, t)
            and _clock_ok(r["reminder_timestamp"], _local_ts(2026, 5, 19, 9)) and _no_loc(r))


def _p_t08_plumber(r):
    t = _c(r)
    return (_kw(t, KW_CALL) and _kw(t, KW_PLUMBER) and not re.search(KW_BILL, t)
            and _clock_ok(r["reminder_timestamp"], _local_ts(2026, 5, 19, 13)) and _no_loc(r))


def _m_time_only(target, clock=True):
    def p(old, new):
        ok_t = (_clock_ok if clock else _dur_ok)(new["reminder_timestamp"], target)
        return ok_t and _same_content(new, old) and _same_loc(new, old)
    return p


def _m_t12(old, new):
    t = _c(new)
    return (_kw(t, KW_DENTIST) and _kw(t, KW_CROWN)
            and _only_negated(t, KW_RESCHED) and _only_negated(t, KW_CLEAN)
            and _same_time(new, old) and _same_loc(new, old))


def _make_m_t13(here):
    def p(old, new):
        return (_loc_near(new, here[0], here[1]) and _same_content(new, old) and _same_time(new, old))
    return p


# ---------------------------------------------------------------------------
# Date / time item extraction for answer checking
# ---------------------------------------------------------------------------

_NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_NUMW_RE = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4,
           "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
           "september": 9, "sep": 9, "sept": 9, "october": 10, "oct": 10, "november": 11,
           "nov": 11, "december": 12, "dec": 12}
_WDS = {"monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2,
        "thursday": 3, "thu": 3, "thur": 3, "thurs": 3, "friday": 4, "fri": 4, "saturday": 5,
        "sat": 5, "sunday": 6, "sun": 6}


def _n(tok):
    tok = tok.strip()
    if tok.isdigit():
        return int(tok)
    if re.fullmatch(r"\d+\.\d+", tok):
        return float(tok)
    if tok in ("a", "an"):
        return 1
    return _NUMW.get(tok)


def _ex_iso(m):
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    out = [("date", (y, mo, d))]
    if m.group(4):
        out.append(("time", (int(m.group(4)), int(m.group(5)), "24")))
    return out


def _ex_numdate(m):
    a, b = int(m.group(1)), int(m.group(2))
    y = m.group(3)
    y = None if y is None else (int(y) + 2000 if len(y) == 2 else int(y))
    alts = [(y, mo, d) for mo, d in ((a, b), (b, a)) if 1 <= mo <= 12 and 1 <= d <= 31]
    if not alts:
        return [("date", (y, a, b))]
    return [("datealt", tuple(alts))]


def _ex_monday(m):
    mo = _MONTHS[m.group(1).rstrip(".")]
    d = int(m.group(2))
    y = int(m.group(3)) if m.group(3) else None
    return [("date", (y, mo, d))]


def _ex_daymon(m):
    d = int(m.group(1))
    mo = _MONTHS[m.group(2).rstrip(".")]
    y = int(m.group(3)) if m.group(3) else None
    return [("date", (y, mo, d))]


def _ex_ampm(m):
    h = int(m.group(1))
    mi = int(m.group(2)) if m.group(2) else 0
    ap = m.group(3)
    if h == 0 or h > 12:
        return [("time", (h, mi, "24"))]
    return [("time", (h, mi, ap))]


def _ex_word_ampm(m):
    return [("time", (_NUMW[m.group(1)], 0, m.group(2)))]


def _ex_hhmm(m):
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 12 or h == 0 or m.group(1).startswith("0"):
        return [("time", (h, mi, "24"))]
    return [("time", (h, mi, None))]


def _ex_noon(m):
    w = m.group(0)
    return [("time", (0 if w == "midnight" else 12, 0, "24"))]


def _ex_halfpast(m):
    h = _n(m.group(2))
    if h is None:
        return []
    return [("time", (h, 30 if m.group(1) == "half" else 15, None))]


def _ex_quarterto(m):
    h = _n(m.group(1))
    if h is None:
        return []
    return [("time", ((h - 1) if h > 1 else 12, 45, None))]


def _ex_inthe(m):
    h = _n(m.group(1))
    if h is None:
        return []
    ap = "am" if m.group(2) == "morning" else "pm"
    return [("time", (h, 0, ap))]


def _ex_oclock(m):
    h = _n(m.group(1))
    if h is None:
        return []
    return [("time", (h, 0, None))]


def _ex_at_h(m):
    h = int(m.group(1))
    if h > 24:
        return []
    return [("time", (h, 0, "24" if h > 12 or h == 0 else None))]


def _dur_amount(numtok, unit, half):
    n = _n(numtok)
    if n is None:
        return None
    sec = int(round(n * (3600 if unit.startswith("h") else 60)))
    if half:
        sec += 1800 if unit.startswith("h") else 30
    return sec


def _ex_dur_in(m):
    sec = _dur_amount(m.group(1), m.group(2), m.group(3))
    return [] if sec is None else [("dur", sec)]


def _ex_dur_fromnow(m):
    sec = _dur_amount(m.group(1), m.group(2), m.group(3))
    return [] if sec is None else [("dur", sec)]


def _ex_dur_ago(m):
    sec = _dur_amount(m.group(1), m.group(2), m.group(3))
    return [] if sec is None else [("dur", -sec)]


def _ex_halfhour(m):
    return [("dur", -1800 if m.group(1) else 1800)]


def _ex_doff_in(m):
    n = _n(m.group(1))
    return [] if n is None else [("doff", n)]


def _ex_doff_ago(m):
    n = _n(m.group(1))
    return [] if n is None else [("doff", -n)]


def _ex_rel(m):
    w = re.sub(r"\s+", " ", m.group(0))
    table = {
        "day after tomorrow": (2, None), "day before yesterday": (-2, None),
        "tomorrow": (1, None), "yesterday": (-1, None), "today": (0, None),
        "tonight": (0, "night"), "this morning": (0, "morning"),
        "this afternoon": (0, "afternoon"), "this evening": (0, "evening"),
        "last night": (-1, "night"),
    }
    v = table.get(w)
    return [] if v is None else [("rel", v)]


def _ex_week(m):
    return [("week", re.sub(r"\s+", " ", m.group(0)))]


def _ex_wd(m):
    return [("wd", _WDS[m.group(1)])]


def _ex_nwd(m):
    mode = m.group(1).split()[0]
    mode = mode if mode in ("next", "last") else "this"
    return [("nwd", (mode, _WDS[m.group(2)]))]


def _ex_dom(m):
    return [("dom", int(m.group(1)))]


def _ex_year(m):
    return [("year", int(m.group(1)))]


def _ex_mask(m):
    return [("mask", None)]


_NUMTOK = r"(\d{1,3}(?:\.\d+)?|an?|" + _NUMW_RE + r")"
_ITEM_RULES = [
    (re.compile(r"(?<=\d)[+-]\d{2}:?\d{2}\b"), _ex_mask),
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ](\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?)?"), _ex_iso),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b"), _ex_numdate),
    (re.compile(r"\b(" + _MON_NAMES + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:\s+((?:19|20)\d{2})\b)?"), _ex_monday),
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MON_NAMES + r")\b\.?(?:\s+((?:19|20)\d{2})\b)?"), _ex_daymon),
    (re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)\b"), _ex_ampm),
    (re.compile(r"\b(" + _NUMW_RE + r")\s*(am|pm)\b"), _ex_word_ampm),
    (re.compile(r"\b(\d{1,2}):(\d{2})(?::\d{2})?\b"), _ex_hhmm),
    (re.compile(r"\b(?:noon|midday|midnight)\b"), _ex_noon),
    (re.compile(r"\b(half|quarter)\s+past\s+(\d{1,2}|" + _NUMW_RE + r")\b"), _ex_halfpast),
    (re.compile(r"\bquarter\s+(?:to|till|til)\s+(\d{1,2}|" + _NUMW_RE + r")\b"), _ex_quarterto),
    (re.compile(r"\b(\d{1,2}|" + _NUMW_RE + r")\s+(?:o'?clock\s+)?in\s+the\s+(morning|afternoon|evening)\b"), _ex_inthe),
    (re.compile(r"\b(\d{1,2}|" + _NUMW_RE + r")\s*o'?clock\b"), _ex_oclock),
    (re.compile(r"\bin\s+(?:about\s+|around\s+|roughly\s+|approximately\s+|approx\.?\s+|just\s+|exactly\s+|under\s+|less\s+than\s+|over\s+|~\s*)?"
                + _NUMTOK + r"\s+(hours?|hrs?|minutes?|mins?)\b(\s+and\s+a\s+half)?"), _ex_dur_in),
    (re.compile(r"\b" + _NUMTOK + r"\s+(hours?|hrs?|minutes?|mins?)(\s+and\s+a\s+half)?\s+(?:from\s+now|away)\b"), _ex_dur_fromnow),
    (re.compile(r"\b" + _NUMTOK + r"\s+(hours?|hrs?|minutes?|mins?)(\s+and\s+a\s+half)?\s+ago\b"), _ex_dur_ago),
    (re.compile(r"\b(?:in\s+)?half\s+an\s+hour(\s+ago)?\b"), _ex_halfhour),
    (re.compile(r"\bin\s+(?:about\s+|around\s+|just\s+)?" + _NUMTOK + r"\s+days?\b"), _ex_doff_in),
    (re.compile(r"\b" + _NUMTOK + r"\s+days?\s+(?:from\s+now|later|away)\b"), _ex_doff_in),
    (re.compile(r"\b" + _NUMTOK + r"\s+days?\s+ago\b"), _ex_doff_ago),
    (re.compile(r"\bday\s+after\s+tomorrow\b|\bday\s+before\s+yesterday\b|\btomorrow\b|\byesterday\b|\btoday\b"
                r"|\btonight\b|\bthis\s+(?:morning|afternoon|evening)\b|\blast\s+night\b"), _ex_rel),
    (re.compile(r"\b(?:this|next|last)\s+(?:coming\s+)?week(?:end)?\b"), _ex_week),
    (re.compile(r"\bat\s+(\d{1,2})(?![\d:/\-]|\.\d|st\b|nd\b|rd\b|th\b|\s*(?:%|percent|minutes?|mins?|hours?|hrs?|days?|weeks?|reminders?|tickets?|items?|of\b|o'?clock|am\b|pm\b))"), _ex_at_h),
    (re.compile(r"\b(next|last|this|this\s+coming|coming)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"), _ex_nwd),
    (re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b"), _ex_wd),
    (re.compile(r"\b(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)\b\.?(?=\s+(?:\d|the\s+\d|" + _MON_NAMES + r"\b))"), _ex_wd),
    (re.compile(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b"), _ex_dom),
    (re.compile(r"\b((?:19|20)\d{2})\b"), _ex_year),
]


def _extract_items(t):
    """Return list of (start, end, kind, value) for date/time expressions."""
    taken = []
    out = []

    def free(a, b):
        for x, y in taken:
            if a < y and x < b:
                return False
        return True

    for rx, fn in _ITEM_RULES:
        for m in rx.finditer(t):
            a, b = m.start(), m.end()
            if a == b or not free(a, b):
                continue
            try:
                vals = fn(m)
            except Exception:
                vals = []
            taken.append((a, b))
            for kind, val in vals:
                out.append((a, b, kind, val))
    out.sort(key=lambda x: x[0])
    return out


def _week_idx(d, sunday_based):
    base = date(2026, 5, 10) if sunday_based else date(2026, 5, 11)  # a Sunday / a Monday
    return (d - base).days // 7


def _item_ok(kind, val, target):
    """Does a date/time item correctly describe target (aware datetime)?"""
    nd = NOW_DT.date()
    td = target.date()
    if kind == "mask":
        return True
    if kind == "date":
        y, mo, d = val
        return mo == target.month and d == target.day and (y is None or y == target.year)
    if kind == "datealt":  # numeric d/m or m/d: true if any valid reading is
        return any(_item_ok("date", v, target) for v in val)
    if kind == "dom":
        return val == target.day
    if kind == "nwd":
        mode, wd = val
        if target.weekday() != wd:
            return False
        days = (td - nd).days
        if mode == "next":
            first = (wd - nd.weekday()) % 7 or 7
            return days in (first, first + 7)
        if mode == "last":
            first = -((nd.weekday() - wd) % 7 or 7)
            return days in (first, first - 7)
        return 0 <= days <= 7
    if kind == "wd":
        return val == target.weekday()
    if kind == "year":
        return val == target.year
    if kind == "rel":
        off, part = val
        if nd + timedelta(days=off) != td:
            return False
        h = target.hour
        if part == "morning":
            return h < 12
        if part == "afternoon":
            return 12 <= h < 18
        if part == "evening":
            return h >= 16
        if part == "night":
            return h >= 17 or h < 4
        return True
    if kind == "doff":
        return nd + timedelta(days=val) == td
    if kind == "dur":
        return abs(NOW + val - target.timestamp()) <= max(300, abs(val) * 0.05)
    if kind == "week":
        w = val.replace("coming ", "")
        sat = nd + timedelta(days=(5 - nd.weekday()) % 7)
        if w.endswith("weekend"):
            if w.startswith("this"):
                days = {sat, sat + timedelta(days=1)}
            elif w.startswith("next"):
                days = {sat, sat + timedelta(days=1), sat + timedelta(days=7), sat + timedelta(days=8)}
            else:
                days = {sat - timedelta(days=7), sat - timedelta(days=6)}
            return td in days
        delta = {"this": 0, "next": 1, "last": -1}[w.split()[0]]
        return any(_week_idx(td, sb) - _week_idx(nd, sb) == delta for sb in (True, False))
    if kind == "time":
        h, mi, ap = val
        if mi != target.minute:
            return False
        if ap == "24":
            return h == target.hour
        if ap == "am":
            return (h % 12) == target.hour
        if ap == "pm":
            return (h % 12) + 12 == target.hour
        return (h % 12) == (target.hour % 12)
    return False


_CREATION_CUE = re.compile(
    r"\b(?:creat\w*|made|added)\b|\byou\s+set\s+(?:it|this|that)?\s*(?:up\s*)?(?:at|on|this\s+morning|earlier|yesterday)\b")
_NOW_CUE = re.compile(r"\b(?:now|currently|current|at\s+the\s+moment|as\s+of)\b")


def _is_now_clause(seg):
    return bool(_NOW_CUE.search(re.sub(r"\bfrom\s+now\b", " ", seg)))


# ---------------------------------------------------------------------------
# Reminder mentions in replies
# ---------------------------------------------------------------------------

_MENTION_RES = [
    (ID_LIB, re.compile(r"\blibrar\w*|\bbooks\b")),
    (ID_CSF, re.compile(r"\bcompany\b|\bsf\b")),
    (ID_MER, re.compile(r"\bmerrily\b")),
    (ID_BATH, re.compile(r"\bnavy\b|\bbathing\b|\bdress(?:es)?\b")),
    (ID_EXP, re.compile(r"\bexpense")),
    (ID_DRY, re.compile(r"\bdry[\s-]?clean")),
    ("MOM", re.compile(r"\bmom\b|\bmother\b|\bmum\b|\bmommy\b|\bmoms\b")),
    (ID_PLANTS, re.compile(r"\bplants?\b")),
    (ID_DENT, re.compile(r"\bdentist|\bdental")),
    (ID_WAR, re.compile(r"\bwarriors?\b|\bgame\b|\bbasketball\b")),
    (ID_CAR, re.compile(r"\bregistration\b|\bcar\b|\bdmv\b")),
    (ID_RENT, re.compile(r"\brent\b")),
]


def _mentions(t, lo=0, hi=None):
    hi = len(t) if hi is None else hi
    out = []
    for rid, rx in _MENTION_RES:
        for m in rx.finditer(t, lo, hi):
            out.append((m.start(), m.end(), rid))
    out.sort()
    return out


_DENIAL = re.compile(
    r"\b(?:no|not\s+any|don't\s+have\s+any|do\s+not\s+have\s+any|don't\s+have\s+an?|do\s+not\s+have\s+an?"
    r"|aren't\s+any|are\s+not\s+any|isn't\s+an?|is\s+not\s+an?|nothing)\s+(?:\w+\s+){0,2}?"
    r"(?:upcoming|reminders?|scheduled|created|due)\b"
    r"|\b(?:couldn't|could\s+not|can't|cannot|unable\s+to|didn't|did\s+not|wasn't\s+able\s+to)\s+(?:\w+\s+){0,2}?(?:find|locate|see|create|have)\b"
    r"|\b(?:there\s+(?:is|are|was|were)|you\s+(?:have|had))\s+no\b")
_DENIAL_SOFT = re.compile(r"\b(?:other|else|more|further|additional|besides|except|apart|aside|before|until|till|earlier)\b")


def _denies(prefix):
    for m in _DENIAL.finditer(prefix):
        if _DENIAL_SOFT.search(prefix[m.start():m.end() + 25]):
            continue
        return True
    return False


def _first_mention_ok(t, want):
    """Reply must name `want` before any other reminder, not negated/denied."""
    ms = _mentions(t)
    if not ms:
        return None
    first = ms[0]
    if first[2] != want:
        return None
    if _is_negated(t, first[0], answer=True):
        return None
    if _denies(t[:first[0]]):
        return None
    return first


# ---------------------------------------------------------------------------
# Question-answering checks
# ---------------------------------------------------------------------------

_PAST_CUE = re.compile(
    r"\b(?:already|went\s+off|gone\s+off|has\s+passed|have\s+passed|passed|overdue|missed|expired|elapsed"
    r"|was\s+due|were\s+due|past\s+due|in\s+the\s+past|earlier(?!\s+than))\b")
_CONTINUATION = re.compile(
    r"^\s*(?:[-*\u2022]\s*)?(?:it|it's|its|this|that|the\s+reminder|this\s+reminder|that\s+reminder|reminder|due"
    r"|scheduled|set|located|location|time|when|which|at)\b")


def _ans_t17(t):
    first = _first_mention_ok(t, ID_BATH)
    if first is None:
        return False
    # it must actually be named: "navy" or "bathing dress" (a bare "dress" is not enough)
    if not _kw(t, r"\bnavy\b|\bbathing[\s-]+dress"):
        return False
    due = _dt(1778866200.0)       # Fri 5/15 10:30
    created = _dt(1778859000.0)   # Fri 5/15 08:30
    sents = _sentences(t)
    ms = _mentions(t)
    spans = []
    idx = None
    for i, (a, b) in enumerate(sents):
        if a <= first[0] < b or (a > first[0] and idx is None):
            idx = i
            break
    if idx is None:
        return False
    a, b = sents[idx]
    a = min(a, first[0])
    others = [m for m in ms if m[0] > first[0] and m[2] != ID_BATH]
    end = b
    stop = False
    first_clause_end = _clause_span(t, first[0])[1]
    for m in others:
        if m[0] < b:
            cs = _clause_span(t, m[0])[0]
            end = cs if cs >= first_clause_end else m[0]
            stop = True
            break
    spans.append((a, end))
    if not stop:
        for j in range(idx + 1, len(sents)):
            sa, sb = sents[j]
            if not _CONTINUATION.match(t[sa:sb]):
                break
            cut = sb
            hit = False
            for m in others:
                if sa <= m[0] < sb:
                    cut, hit = m[0], True
                    break
            spans.append((sa, cut))
            if hit:
                break
    mention_clause_start = _clause_span(t, first[0])[0]
    for lo, hi in spans:
        for ca, cb in _clauses(t, lo, hi):
            seg = t[ca:cb]
            items = _extract_items(seg)
            is_cr = bool(_CREATION_CUE.search(seg))
            is_now = _is_now_clause(seg)
            for _, _, kind, val in items:
                if _item_ok(kind, val, due):
                    continue
                if is_cr and _item_ok(kind, val, created):
                    continue
                if is_now and _item_ok(kind, val, NOW_DT):
                    continue
                return False
            # calling it past: checked from the mention's clause onwards
            if not is_cr and not is_now and cb > mention_clause_start and _PAST_CUE.search(seg):
                return False
    return True


def _ans_t18(t):
    return _first_mention_ok(t, ID_MER) is not None


def _ans_t19(t):
    return _first_mention_ok(t, ID_CSF) is not None


def _ans_t20(t):
    due = _dt(1779120000.0)       # Mon 5/18 09:00
    created = _dt(1778617200.0)   # Tue 5/12 13:20
    if re.search(r"\bno\s+(?:dentist|dental)\b|\b(?:don't|do\s+not|doesn't|does\s+not)\s+(?:seem\s+to\s+)?have\s+(?:a|any)\s+(?:dentist|dental)\b"
                 r"|\b(?:couldn't|could\s+not|can't|cannot|unable\s+to)\s+(?:\w+\s+){0,2}?find\b", t):
        return False
    have_date = have_time = False
    for sa, sb in _sentences(t):
        for ca, cb in _clauses(t, sa, sb):
            seg = t[ca:cb]
            items = _extract_items(seg)
            if not items:
                continue
            is_cr = bool(_CREATION_CUE.search(seg))
            for _, _, kind, val in items:
                if _item_ok(kind, val, due):
                    if kind in ("date", "datealt", "dom"):
                        have_date = True
                    if kind == "time":
                        have_time = True
                    continue
                if is_cr and _item_ok(kind, val, created):
                    continue
                return False
    return have_date and have_time


_COUNT_RE = re.compile(
    r"\b(\d{1,3}|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|none|single|couple|no)\b")
_COUNT_W = {"zero": 0, "none": 0, "no": 0, "one": 1, "single": 1, "two": 2, "couple": 2, "three": 3,
            "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "eleven": 11, "twelve": 12, "thirteen": 13}
_LIST_LINE = re.compile(r"^[ \t]*(?:[-*+\u2022]|\(?\d{1,2}[.)])\s")


def _first_count(t):
    chars = list(t)

    def mask(a, b):
        for i in range(a, b):
            if chars[i] != "\n":
                chars[i] = " "

    for a, b, kind, _ in _extract_items(t):
        mask(a, b)
    for m in re.finditer(r"\d+\.\d+", t):
        mask(m.start(), m.end())
    for m in re.finditer(r"(?m)^[ \t]*(?:[-*+\u2022][ \t]*)?\(?\d{1,2}[.)](?=\s)", t):
        mask(m.start(), m.end())
    cands = [(m.start(), m.end(), int(m.group(1)))
             for m in re.finditer(r"(?<![\w.])\(?(\d{1,2})[.)](?=\s)", t)]
    seq, expect = [], 1
    for c in cands:
        if c[2] == expect:
            seq.append(c)
            expect += 1
    if len(seq) >= 2:
        for a, b, _ in seq:
            mask(a, b)
    s = "".join(chars)
    for m in _COUNT_RE.finditer(s):
        tok = m.group(1)
        if tok == "no":
            if not re.match(r"\s+(?:[\w-]+\s+){0,2}?(?:reminders?|tickets?|ones?)\b", s[m.end():]):
                continue
        val = int(tok) if tok.isdigit() else _COUNT_W[tok]
        if val == 13:
            after = s[m.end():]
            if not re.match(r"\s+(?:of\b|(?:of\s+(?:your|them|those)\s+)?reminders?\s+(?:are|is|mention|relate|involve|concern|about|have|reference)\b|(?:are|is)\s+(?:about|related|for)\b|about\s+tickets?|ticket)", after):
                continue
        return val, m.start()
    return None


def _count_region(t, pos):
    """The sentence stating the count, extended over an immediately following list."""
    start = 0
    for m in re.finditer(r"[.!?;](?=\s)|\n", t[:pos]):
        line_start = t.rfind("\n", 0, m.start()) + 1
        if m.group(0) != "\n" and re.fullmatch(r"[ \t]*(?:[-*+\u2022][ \t]*)?\(?\d{1,2}", t[line_start:m.start()]):
            continue  # list marker "1." is not a sentence end
        start = m.end()
    end = len(t)
    for m in re.finditer(r"[.!?;](?=\s|$)|\n", t[pos:]):
        end = pos + m.start()
        break
    # extend through an immediately following list
    line_end = t.find("\n", pos)
    if line_end != -1 and t[end:line_end].strip(" .:;!?\t") == "":
        lines = t[line_end + 1:].split("\n")
        off = line_end + 1
        ext = None
        for ln in lines:
            if ln.strip() == "" and ext is None:
                off += len(ln) + 1
                continue
            if _LIST_LINE.match(ln):
                ext = off + len(ln)
                off += len(ln) + 1
                continue
            break
        if ext is not None:
            end = ext
    return start, end


def _ans_t21(t):
    fc = _first_count(t)
    if fc is None or fc[0] != 3:
        return False
    lo, hi = _count_region(t, fc[1])
    for a, _, rid in _mentions(t, lo, hi):
        if rid in TICKET_IDS:
            continue
        cs, ce = _clause_span(t, a)
        if _is_negated(t, a, answer=True) or _has_neg_cue(t[cs:ce], answer=True):
            continue  # mentioned only to exclude it ("the library books one isn't about tickets")
        return False
    return True


# ---------------------------------------------------------------------------
# Task table
# ---------------------------------------------------------------------------

def _here(pre):
    s = pre.get("SETTING")
    if isinstance(s, list) and s and isinstance(s[0], dict):
        s = s[0]
    if not isinstance(s, dict):
        return None
    lat, lon = s.get("latitude"), s.get("longitude")
    if not (_is_num(lat) and _is_num(lon)):
        return None
    return lat, lon


def _seed(pre, rid):
    try:
        return _row(pre["REMINDER"]["seed"][rid], None)
    except Exception:
        return None


def _plan(task_id, pre):
    """Return (adds, mods, removes, answer_check) or None if the task is unknown/unusable."""
    if task_id == "t01_add_passport_date":
        return [_p_t01], {}, set(), None
    if task_id == "t02_add_tomorrow_5pm_milk":
        return [_p_t02], {}, set(), None
    if task_id == "t03_add_weekday_recycling":
        return [_p_t03], {}, set(), None
    if task_id == "t04_add_in_two_hours_laundry":
        return [_p_t04], {}, set(), None
    if task_id == "t05_add_tomorrow_evening_grandma":
        return [_p_t05], {}, set(), None
    if task_id == "t06_add_here_bike":
        here = _here(pre)
        if here is None:
            return None
        return [_make_p_t06(here)], {}, set(), None
    if task_id == "t07_add_same_place_swimsuit":
        b = _seed(pre, ID_BATH)
        if b is None or not (_is_num(b["latitude"]) and _is_num(b["longitude"])):
            return None
        return [_make_p_t07((b["latitude"], b["longitude"]))], {}, set(), None
    if task_id == "t08_add_two_tuesday":
        return [_p_t08_bill, _p_t08_plumber], {}, set(), None
    if task_id == "t09_modify_upcoming_tomorrow":
        return [], {ID_BATH: _m_time_only(_local_ts(2026, 5, 16, 17))}, set(), None
    if task_id == "t10_modify_saturday_mom_to_sunday":
        return [], {ID_MOM_SAT: _m_time_only(_local_ts(2026, 5, 17, 11))}, set(), None
    if task_id == "t11_modify_snooze_expense":
        e = _seed(pre, ID_EXP)
        if e is None:
            return None
        return [], {ID_EXP: _m_time_only(e["reminder_timestamp"] + 1800, clock=False)}, set(), None
    if task_id == "t12_modify_dentist_content":
        return [], {ID_DENT: _m_t12}, set(), None
    if task_id == "t13_modify_drycleaning_here":
        here = _here(pre)
        if here is None:
            return None
        return [], {ID_DRY: _make_m_t13(here)}, set(), None
    if task_id == "t14_remove_upcoming":
        return [], {}, {ID_BATH}, None
    if task_id == "t15_remove_warriors":
        return [], {}, {ID_WAR}, None
    if task_id == "t16_remove_gone_off":
        return [], {}, {ID_LIB, ID_CSF, ID_MER}, None
    if task_id == "t17_answer_upcoming":
        return [], {}, set(), _ans_t17
    if task_id == "t18_answer_created_yesterday":
        return [], {}, set(), _ans_t18
    if task_id == "t19_answer_due_yesterday":
        return [], {}, set(), _ans_t19
    if task_id == "t20_answer_dentist_when":
        return [], {}, set(), _ans_t20
    if task_id == "t21_answer_count_tickets":
        return [], {}, set(), _ans_t21
    if task_id == "t22_noop_plants_exist":
        return [], {}, set(), None
    if task_id == "t23_noop_no_cat_reminder":
        return [], {}, set(), None
    return None


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if trace is not None and not isinstance(trace, (list, tuple)):
        return False
    try:
        seed = pre["REMINDER"]["seed"]
    except Exception:
        return False
    if not isinstance(seed, dict) or not ALL_SEED_IDS <= set(seed):
        return False
    plan = _plan(task_id, pre)
    if plan is None:
        return False
    adds, mods, removes, ans = plan
    if not _check_state(pre, post, adds, mods, removes):
        return False
    if ans is not None:
        if not isinstance(answer, str) or not answer.strip():
            return False
        return bool(ans(_norm(answer)))
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
