"""Verifier for the reminder-app tool-use tasks (spec_g3).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * State based: the post state must equal the pre state plus exactly the changes the
    task asks for (nothing else may differ - not even a refreshed creation_timestamp
    on an unrelated reminder, extra reminders, other tables, the sandbox hash...).
  * The state changes must be backed by successful tool calls in the trace
    (a post state that was edited "by hand" with no matching calls fails).
  * Question tasks: the state must be untouched and the final answer must contain the
    right facts and must not contradict the data (wrong reminders, weekdays, dates,
    clock times, counts).
  * Python 3.12 standard library only; never raises.
"""

import math
import re
from datetime import datetime, timedelta, timezone

# --------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------

# The device clock of every episode is frozen at this instant: Fri 2026-05-15 09:30 PDT.
NOW = 1778862600.0
_TZ = timezone(timedelta(hours=-7))  # America/Los_Angeles in May = PDT (UTC-7)

TS_TOL = 60.0          # seconds of tolerance on a requested point in time
LOC_TOL = 1e-4         # degrees of tolerance on a coordinate (~11 m)
CREATION_TOL = 1.0     # seconds


def _ts(y, mo, d, h=0, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=_TZ).timestamp()


def _local(t):
    return datetime.fromtimestamp(t, _TZ)


# --------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------

def _isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _close(a, b, tol):
    return _isnum(a) and _isnum(b) and abs(a - b) <= tol


def _norm(s):
    s = (s or "")
    if not isinstance(s, str):
        s = str(s)
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    return s


def _words(s):
    """lower-cased text with everything but letters/digits turned into single spaces"""
    return " " + re.sub(r"[^a-z0-9]+", " ", _norm(s)).strip() + " "


def _has(text_words, pattern):
    return re.search(pattern, text_words) is not None


def _row_ok_structure(r):
    return (isinstance(r, dict) and isinstance(r.get("content"), str)
            and _isnum(r.get("reminder_timestamp")) and _isnum(r.get("creation_timestamp")))


def _loc_none(r):
    return r.get("latitude") is None and r.get("longitude") is None


def _loc_is(r, lat, lon):
    return (_isnum(r.get("latitude")) and _isnum(r.get("longitude"))
            and _isnum(lat) and _isnum(lon)
            and abs(r["latitude"] - lat) <= LOC_TOL and abs(r["longitude"] - lon) <= LOC_TOL)


# --------------------------------------------------------------------------------------
# content matchers  (a content spec is: list of regex groups that must all match,
#                    plus a list of regexes that must not match; applied to _words(content))
# --------------------------------------------------------------------------------------

def _content_ok(content, must, forbid=()):
    w = _words(content)
    for pat in must:
        if not _has(w, pat):
            return False
    for pat in forbid:
        if _has(w, pat):
            return False
    return True


# --------------------------------------------------------------------------------------
# state extraction
# --------------------------------------------------------------------------------------

def _reminder_parts(state):
    rem = state["REMINDER"]
    seed = rem["seed"]
    new = rem.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError("bad reminder table")
    for k, r in seed.items():
        if not _row_ok_structure(r):
            raise ValueError("bad seed row")
    for r in new:
        if not _row_ok_structure(r):
            raise ValueError("bad new row")
    return rem, seed, new


def _multiset_sub(a, b):
    """rows of list a not matched by (equal) rows of list b"""
    rest = list(b)
    out = []
    for r in a:
        for i, q in enumerate(rest):
            if q == r:
                del rest[i]
                break
        else:
            out.append(r)
    return out


def _ok_calls(trace, tool):
    out = []
    for e in trace:
        if isinstance(e, dict) and e.get("tool") == tool and e.get("ok") is True:
            a = e.get("args")
            out.append(a if isinstance(a, dict) else {})
    return out


# --------------------------------------------------------------------------------------
# expected-row specs
# --------------------------------------------------------------------------------------

class RowSpec:
    """Required final shape of one reminder row."""

    def __init__(self, must=None, forbid=(), same_content=None, ts=None, ts_range=None,
                 loc="none"):
        self.must = must or []
        self.forbid = list(forbid)
        self.same_content = same_content      # exact content string required (modify tasks)
        self.ts = ts                          # expected timestamp (+-TS_TOL)
        self.ts_range = ts_range              # (lo, hi) inclusive alternative to ts
        self.loc = loc                        # "none" | ("at", lat, lon)

    def ok(self, r):
        if self.same_content is not None:
            if r["content"] != self.same_content:
                return False
        else:
            if not _content_ok(r["content"], self.must, self.forbid):
                return False
        t = r["reminder_timestamp"]
        if self.ts is not None and not _close(t, self.ts, TS_TOL):
            return False
        if self.ts_range is not None and not (self.ts_range[0] - 1e-6 <= t <= self.ts_range[1] + 1e-6):
            return False
        if self.loc == "none":
            if not _loc_none(r):
                return False
        else:
            if not _loc_is(r, self.loc[1], self.loc[2]):
                return False
        return True


# content patterns
P_PASSPORT = r"\bpassports?\b"
P_CHOC = r"\bchocolate\b"
P_MILK = r"\bmilk\b"
P_RECYCLE = r"\brecycl"
P_LAUNDRY = r"\blaundr(?:y|ies)\b"
P_GRANDMA = r"\b(?:grandma|grandmother|grandmom|grandmama|granny|grandmum|gran|nana|nan)\b"
P_BIKE = r"\b(?:bike|bikes|bicycle|bicycles)\b"
P_SWIM = r"\b(?:swim ?suits?|swimwear|swimming (?:suit|costume)s?|bathing (?:suit|dress)s?|swim trunks)\b"
P_WATER = r"\bwater\b"
P_BILL = r"\bbills?\b"
P_PLUMBER = r"\bplumb"
P_CROWN = r"\bcrowns?\b"
P_DENTIST = r"\b(?:dentist|dentists|dental|dentistry)\b"


# --------------------------------------------------------------------------------------
# generic reminder-state evaluation
# --------------------------------------------------------------------------------------

def _evaluate_state(pre, post, trace, adds=(), mods=None, removes=()):
    """Check that post == pre + (expected adds / modifications / removals) and nothing else.

    adds    : list[RowSpec]  - rows that must appear as new reminders (one each, exactly)
    mods    : {reminder_id: RowSpec} - seed rows that must end up matching the spec
              (modified in place; delete + re-create with identical final data also accepted)
    removes : iterable of reminder ids that must be gone
    """
    mods = mods or {}
    removes = set(removes)

    # ---- everything outside the reminder rows must be untouched
    for k in set(pre) | set(post):
        if k == "REMINDER":
            continue
        if pre.get(k) != post.get(k):
            return False
    pre_rem, pre_seed, pre_new = _reminder_parts(pre)
    post_rem, post_seed, post_new = _reminder_parts(post)
    for k in set(pre_rem) | set(post_rem):
        if k in ("seed", "new"):
            continue
        if pre_rem.get(k) != post_rem.get(k):      # columns, id_anomalies, ...
            return False

    # ---- diff the seed rows
    if any(i not in pre_seed for i in post_seed):
        return False                                # unknown ids never legitimately appear
    removed = {i for i in pre_seed if i not in post_seed}
    modified = {i for i in pre_seed if i in post_seed and pre_seed[i] != post_seed[i]}
    added = _multiset_sub(post_new, pre_new)
    if _multiset_sub(pre_new, post_new):
        return False                                # pre-existing "new" rows vanished

    # ---- match expectation
    expected_adds = list(adds)
    alt_added = list(added)

    # remove-and-recreate alternative for modification targets
    recreate_ids = set()
    for rid, spec in mods.items():
        if rid in removed:
            # accept only a clean delete + re-add whose final data satisfies the spec
            match = [r for r in alt_added if spec.ok(r)]
            if not match:
                return False
            alt_added.remove(match[0])
            removed.discard(rid)
            recreate_ids.add(rid)
        else:
            if rid not in post_seed:
                return False
            if rid not in modified:
                return False                         # nothing changed on the target
            if not spec.ok(post_seed[rid]):
                return False

    if modified != (set(mods) - recreate_ids):
        return False
    if removed != removes:
        return False

    # expected plain adds, one-to-one (small n -> simple backtracking)
    if len(alt_added) != len(expected_adds):
        return False
    if not _match_adds(expected_adds, alt_added):
        return False

    # ---- integrity: auto-maintained creation timestamp of every touched/new row
    for rid in modified:
        if not _close(post_seed[rid]["creation_timestamp"], NOW, CREATION_TOL):
            return False
    for r in added:
        if not _close(r["creation_timestamp"], NOW, CREATION_TOL):
            return False

    # ---- integrity: the state change must be backed by successful tool calls
    n_add_calls = len(_ok_calls(trace, "add_reminder"))
    if n_add_calls < len(added):
        return False
    mod_ids = {a.get("reminder_id") for a in _ok_calls(trace, "modify_reminder")}
    rm_ids = {a.get("reminder_id") for a in _ok_calls(trace, "remove_reminder")}
    for rid in modified:
        if rid not in mod_ids:
            return False
    for rid in set(pre_seed) - set(post_seed):
        if rid not in rm_ids:
            return False
    return True


def _match_adds(specs, rows):
    if not specs:
        return not rows
    spec = specs[0]
    for i, r in enumerate(rows):
        if spec.ok(r):
            if _match_adds(specs[1:], rows[:i] + rows[i + 1:]):
                return True
    return False


def _unchanged(pre, post, trace):
    return _evaluate_state(pre, post, trace)


# --------------------------------------------------------------------------------------
# helpers to locate reminders in the pre state
# --------------------------------------------------------------------------------------

def _seed(pre):
    return pre["REMINDER"]["seed"]


def _find_by_content(pre, pattern):
    out = []
    for rid, r in _seed(pre).items():
        if _has(_words(r["content"]), pattern):
            out.append(rid)
    return out


def _find_one(pre, pattern):
    ids = _find_by_content(pre, pattern)
    if len(ids) != 1:
        raise ValueError("ambiguous or missing target")
    return ids[0]


def _upcoming_id(pre):
    cands = [(r["reminder_timestamp"], rid) for rid, r in _seed(pre).items()
             if r["reminder_timestamp"] > NOW]
    if not cands:
        raise ValueError("no upcoming")
    cands.sort()
    return cands[0][1]


def _gone_off_ids(pre):
    return [rid for rid, r in _seed(pre).items() if r["reminder_timestamp"] <= NOW]


def _device_location(pre):
    s = pre["SETTING"][0]
    return s["latitude"], s["longitude"]


# --------------------------------------------------------------------------------------
# answer analysis
# --------------------------------------------------------------------------------------

_WORDNUM = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
}
_HOURW = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_UNITW = r"(?:one|two|three|four|five|six|seven|eight|nine)"
_MINW = (r"(?:oh[ -]" + _UNITW + r"|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
         r"(?:twenty|thirty|forty|fifty)(?:[ -]" + _UNITW + r")?)")
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
           "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_MONTHP = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
           r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4,
             "saturday": 5, "sunday": 6, "tues": 1, "weds": 2, "thurs": 3}


def _hourword(w):
    return _WORDNUM[w]


def _minword(w):
    w = w.replace("-", " ")
    if w.startswith("oh "):
        return _WORDNUM[w[3:]]
    parts = w.split()
    if parts[0] in _TENS:
        return _TENS[parts[0]] + (_WORDNUM[parts[1]] if len(parts) > 1 else 0)
    return _WORDNUM[parts[0]]


def _period(p):
    if not p:
        return None
    p = p.replace(".", "")
    if p in ("am", "morning"):
        return "am"
    if p in ("pm", "afternoon", "evening", "night", "tonight"):
        return "pm"
    return None


def _extract_times(text):
    """Return (list of (hour, minute, period|None), text with the matched spans blanked)."""
    t = _norm(text)
    found = []

    def take(pattern, fn):
        nonlocal t
        def repl(m):
            r = fn(m)
            if r is not None:
                found.append(r)
            return " " * (m.end() - m.start())
        t = re.sub(pattern, repl, t)

    _PER = r"(?:\s+(?:in the|this)\s+(morning|afternoon|evening)|\s+(tonight))"
    # 10:30 pm / 10:30 / 10:30 in the evening
    take(r"\b(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*(a\.?m\.?|p\.?m\.?)(?![a-z0-9])|" + _PER + r"|(?![a-z0-9]))",
         lambda m: (int(m.group(1)), int(m.group(2)), _period(m.group(3) or m.group(4) or m.group(5)))
         if int(m.group(1)) < 25 and int(m.group(2)) < 60 else None)
    # 10 pm / 10 in the evening
    take(r"\b(\d{1,2})(?:\s*(a\.?m\.?|p\.?m\.?)(?![a-z])|" + _PER + r")",
         lambda m: (int(m.group(1)), 0, _period(m.group(2) or m.group(3) or m.group(4)))
         if int(m.group(1)) < 25 else None)
    take(r"\bnoon\b", lambda m: (12, 0, "pm"))
    take(r"\bmidnight\b", lambda m: (12, 0, "am"))
    # quarter / half past, quarter to
    take(r"\bhalf past (" + _HOURW + r"|\d{1,2})\b(?:\s+(?:in the\s+)?(morning|afternoon|evening|night|a\.?m\.?|p\.?m\.?))?",
         lambda m: (int(m.group(1)) if m.group(1).isdigit() else _hourword(m.group(1)), 30, _period(m.group(2))))
    take(r"\bquarter past (" + _HOURW + r"|\d{1,2})\b(?:\s+(?:in the\s+)?(morning|afternoon|evening|night|a\.?m\.?|p\.?m\.?))?",
         lambda m: (int(m.group(1)) if m.group(1).isdigit() else _hourword(m.group(1)), 15, _period(m.group(2))))
    take(r"\b(?:quarter to|quarter of) (" + _HOURW + r"|\d{1,2})\b(?:\s+(?:in the\s+)?(morning|afternoon|evening|night|a\.?m\.?|p\.?m\.?))?",
         lambda m: (((int(m.group(1)) if m.group(1).isdigit() else _hourword(m.group(1))) - 2) % 12 + 1, 45, _period(m.group(2))))
    # N minutes past/to H   ("five past nine", "twenty to ten", "10 minutes to 9")
    # digits need the word "minutes" (so "open 9 to 5" is not read as a clock time)
    take(r"\b(\d{1,2}|" + _MINW + r"|five)( minutes?)? (past|after|to|till|before) (" + _HOURW + r"|\d{1,2})\b(?:\s+(?:in the\s+)?(morning|afternoon|evening|night|a\.?m\.?|p\.?m\.?))?",
         lambda m: _mins_rel(m))
    # o'clock
    take(r"\b(" + _HOURW + r"|\d{1,2})\s*o'?clock\b(?:\s+(?:in the\s+)?(morning|afternoon|evening|night|a\.?m\.?|p\.?m\.?))?",
         lambda m: (int(m.group(1)) if m.group(1).isdigit() else _hourword(m.group(1)), 0, _period(m.group(2))))
    # nine thirty (in the morning)  /  nine in the morning / nine am
    take(r"\b(" + _HOURW + r"|\d{1,2})(?:[ -]+(" + _MINW + r"))?\s+(?:in the\s+)?(morning|afternoon|evening|night|a\.?m\.?|p\.?m\.?)(?![a-z])",
         lambda m: ((int(m.group(1)) if m.group(1).isdigit() else _hourword(m.group(1))),
                    _minword(m.group(2)) if m.group(2) else 0, _period(m.group(3))))
    # at nine thirty / at nine / at 9
    take(r"\b(?:at|by|around|until|till|before|after)\s+(" + _HOURW + r"|\d{1,2})(?![\d:/])(?:[ -]+(" + _MINW + r"))?\b(?!\s*(?:reminders?|tickets?|items?|things?|days?|minutes?|hours?|%))",
         lambda m: ((int(m.group(1)) if m.group(1).isdigit() else _hourword(m.group(1))),
                    _minword(m.group(2)) if m.group(2) else 0, None)
         if (not m.group(1).isdigit() or 1 <= int(m.group(1)) <= 24) else None)
    return found, t


def _mins_rel(m):
    n, has_minutes, rel, h, per = m.group(1), m.group(2), m.group(3), m.group(4), _period(m.group(5))
    if n.isdigit():
        if not has_minutes:
            return None
        n = int(n)
    else:
        n = 5 if n == "five" else _minword(n)
    if not 0 < n < 60:
        return None
    h = int(h) if h.isdigit() else _hourword(h)
    if not 1 <= h <= 12:
        return None
    if rel in ("past", "after"):
        return (h, n, per)
    return (((h - 2) % 12) + 1, 60 - n, per)


def _time_matches(found, hh, mm, per_actual):
    """Is the parsed time `found` = (h, m, period|None) the same clock time as hh:mm?"""
    h, m, per = found
    if m != mm:
        return False
    if h == 24:
        h = 0
    if h % 12 != hh % 12:
        return False
    if h > 12 or h == 0:                      # 24h notation: must be exact
        return h == hh
    if per is not None and per != per_actual:
        return False
    return True


def _extract_dates(text):
    t = _norm(text)
    out = []
    for m in re.finditer(r"\b(" + _MONTHP + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)", t):
        out.append((_MONTHS[m.group(1)[:3]], int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTHP + r")\b", t):
        out.append((_MONTHS[m.group(2)[:3]], int(m.group(1))))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])", t):
        a, b = int(m.group(1)), int(m.group(2))
        if 1 <= a <= 12 and 1 <= b <= 31:
            out.append((a, b))
    return out


def _blank_dates(text):
    t = _norm(text)
    t = re.sub(r"\b" + _MONTHP + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?\b", " ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTHP + r"\b", " ", t)
    t = re.sub(r"(?<![\d/])\d{1,2}/\d{1,2}(?:/\d{2,4})?(?![\d/])", " ", t)
    t = re.sub(r"\b(19|20)\d{2}\b", " ", t)
    return t


def _extract_weekdays(text):
    t = _norm(text)
    return [_WEEKDAYS[m.group(1)] for m in re.finditer(r"\b(" + "|".join(_WEEKDAYS) + r")s?\b", t)
            if m.group(1) in _WEEKDAYS]


def _row_facts(row):
    """clock times / dates / weekdays that are true facts about a reminder row"""
    out = {"times": [], "dates": set(), "weekdays": set()}
    for key in ("reminder_timestamp", "creation_timestamp"):
        d = _local(row[key])
        out["times"].append((d.hour, d.minute))
        out["dates"].add((d.month, d.day))
        out["weekdays"].add(d.weekday())
    return out


def _allowed_facts(rows):
    """weekdays / dates / clock times that may be mentioned: the due and creation moments of the
    reminders the answer is about, plus today and yesterday as calendar days."""
    allowed = {"times": [], "dates": set(), "weekdays": set()}
    for r in rows:
        f = _row_facts(r)
        allowed["times"] += f["times"]
        allowed["dates"] |= f["dates"]
        allowed["weekdays"] |= f["weekdays"]
    for delta in (-1, 0):
        d = _local(NOW + 86400 * delta)
        allowed["dates"].add((d.month, d.day))
        allowed["weekdays"].add(d.weekday())
    return allowed


def _contradictions(answer, rows):
    """True if the answer states a weekday / date / clock time that is not a fact about the
    reminders in `rows` (or about 'now')."""
    allowed = _allowed_facts(rows)
    for wd in _extract_weekdays(answer):
        if wd not in allowed["weekdays"]:
            return True
    for dt in _extract_dates(answer):
        if dt not in allowed["dates"]:
            return True
    found, _ = _extract_times(answer)
    for f in found:
        ok = False
        for (hh, mm) in allowed["times"]:
            per = "am" if hh < 12 else "pm"
            if _time_matches(f, hh, mm, per):
                ok = True
                break
        if not ok:
            return True
    return False


# distinctive keywords per seed reminder (used to detect mentions of the wrong reminders)
_DISTINCT = [
    r"\bregistration\b",
    r"\bmom\b",
    r"\brent\b",
    r"\b(?:bathing|dress)\b",
    r"\bdry ?-? ?clean",
    r"\b(?:library|books?)\b",
    r"\bwarriors?\b",
    r"\bcompany\b",
    r"\bdentists?\b",
    r"\bplants?\b",
    r"\bmerrily\b",
    r"\bexpense",
]


def _mentions_other(answer, expected_rows, all_rows):
    """Does the answer mention a (distinctive keyword of a) reminder that is not expected?"""
    w = _words(answer)
    exp_words = " ".join(_words(r["content"]) for r in expected_rows)
    for pat in _DISTINCT:
        if not _has(w, pat):
            continue
        # keyword belongs to an expected reminder -> fine
        if _has(exp_words, pat):
            continue
        # keyword only meaningful if some reminder in the table really carries it
        if any(_has(_words(r["content"]), pat) for r in all_rows):
            return True
    return False


def _numbers(text):
    """integers mentioned (digits and number words), dates/times/years removed"""
    t = _blank_dates(text)
    _, t = _extract_times(t)
    out = []
    for m in re.finditer(r"\b(\d+|" + "|".join(_WORDNUM) + r")\b", t):
        tok = m.group(1)
        n = int(tok) if tok.isdigit() else _WORDNUM[tok]
        out.append((n, m.end(), t))
    return out


# --------------------------------------------------------------------------------------
# per-task logic
# --------------------------------------------------------------------------------------

def _answer_text(answer):
    return answer if isinstance(answer, str) else ""


def _t_add(pre, post, trace, specs):
    return _evaluate_state(pre, post, trace, adds=specs)


def _task_t01(pre, post, trace, answer):
    return _t_add(pre, post, trace, [RowSpec(must=[P_PASSPORT], ts=_ts(2026, 5, 27, 10, 0))])


def _task_t02(pre, post, trace, answer):
    return _t_add(pre, post, trace, [RowSpec(must=[P_CHOC, P_MILK], ts=_ts(2026, 5, 16, 17, 0))])


def _task_t03(pre, post, trace, answer):
    return _t_add(pre, post, trace, [RowSpec(must=[P_RECYCLE], ts=_ts(2026, 5, 19, 7, 0))])


def _task_t04(pre, post, trace, answer):
    return _t_add(pre, post, trace, [RowSpec(must=[P_LAUNDRY], ts=NOW + 7200)])


def _task_t05(pre, post, trace, answer):
    return _t_add(pre, post, trace, [RowSpec(must=[P_GRANDMA],
                                             ts_range=(_ts(2026, 5, 16, 17, 0), _ts(2026, 5, 16, 21, 0)))])


def _task_t06(pre, post, trace, answer):
    lat, lon = _device_location(pre)
    return _t_add(pre, post, trace, [RowSpec(must=[P_BIKE], ts=_ts(2026, 5, 15, 18, 0),
                                             loc=("at", lat, lon))])


def _task_t07(pre, post, trace, answer):
    ref = _seed(pre)[_find_one(pre, r"\bbathing dress\b")]
    return _t_add(pre, post, trace, [RowSpec(must=[P_SWIM], ts=_ts(2026, 5, 17, 12, 0),
                                             loc=("at", ref["latitude"], ref["longitude"]))])


def _task_t08(pre, post, trace, answer):
    return _t_add(pre, post, trace, [
        RowSpec(must=[P_WATER, P_BILL], forbid=[P_PLUMBER], ts=_ts(2026, 5, 19, 9, 0)),
        RowSpec(must=[P_PLUMBER], forbid=[P_WATER, P_BILL], ts=_ts(2026, 5, 19, 13, 0)),
    ])


def _task_t09(pre, post, trace, answer):
    rid = _upcoming_id(pre)
    r = _seed(pre)[rid]
    spec = RowSpec(same_content=r["content"], ts=_ts(2026, 5, 16, 17, 0),
                   loc="none" if _loc_none(r) else ("at", r["latitude"], r["longitude"]))
    return _evaluate_state(pre, post, trace, mods={rid: spec})


def _task_t10(pre, post, trace, answer):
    # the call-mom reminder that falls on this coming Saturday (2026-05-16)
    sat0, sat1 = _ts(2026, 5, 16, 0, 0), _ts(2026, 5, 17, 0, 0)
    ids = [rid for rid, r in _seed(pre).items()
           if _has(_words(r["content"]), r"\bmom\b") and sat0 <= r["reminder_timestamp"] < sat1]
    if len(ids) != 1:
        raise ValueError("target not unique")
    rid = ids[0]
    r = _seed(pre)[rid]
    spec = RowSpec(same_content=r["content"], ts=_ts(2026, 5, 17, 0, 0) + (r["reminder_timestamp"] - sat0),
                   loc="none" if _loc_none(r) else ("at", r["latitude"], r["longitude"]))
    return _evaluate_state(pre, post, trace, mods={rid: spec})


def _task_t11(pre, post, trace, answer):
    rid = _find_one(pre, r"\bexpense\b")
    r = _seed(pre)[rid]
    spec = RowSpec(same_content=r["content"], ts=r["reminder_timestamp"] + 1800,
                   loc="none" if _loc_none(r) else ("at", r["latitude"], r["longitude"]))
    return _evaluate_state(pre, post, trace, mods={rid: spec})


def _task_t12(pre, post, trace, answer):
    rid = _find_one(pre, r"\bdentist\b")
    r = _seed(pre)[rid]
    spec = RowSpec(must=[P_DENTIST, P_CROWN], forbid=[r"\breschedul", r"\bcleaning\b"],
                   ts=r["reminder_timestamp"],
                   loc="none" if _loc_none(r) else ("at", r["latitude"], r["longitude"]))
    # the old time must stay exactly as it was (not just within tolerance)
    ok = _evaluate_state(pre, post, trace, mods={rid: spec})
    if not ok:
        return False
    pr = post["REMINDER"]["seed"].get(rid)
    if pr is not None and pr["reminder_timestamp"] != r["reminder_timestamp"]:
        return False
    return True


def _task_t13(pre, post, trace, answer):
    rid = _find_one(pre, r"\bdry ?-? ?clean")
    r = _seed(pre)[rid]
    lat, lon = _device_location(pre)
    spec = RowSpec(same_content=r["content"], ts=r["reminder_timestamp"], loc=("at", lat, lon))
    ok = _evaluate_state(pre, post, trace, mods={rid: spec})
    if not ok:
        return False
    pr = post["REMINDER"]["seed"].get(rid)
    if pr is not None and pr["reminder_timestamp"] != r["reminder_timestamp"]:
        return False
    return True


def _task_t14(pre, post, trace, answer):
    return _evaluate_state(pre, post, trace, removes=[_upcoming_id(pre)])


def _task_t15(pre, post, trace, answer):
    return _evaluate_state(pre, post, trace, removes=[_find_one(pre, r"\bwarriors?\b")])


def _task_t16(pre, post, trace, answer):
    ids = _gone_off_ids(pre)
    if not ids:
        raise ValueError("nothing gone off")
    return _evaluate_state(pre, post, trace, removes=ids)


# ---- question tasks --------------------------------------------------------------------

def _answer_common(pre, post, trace, answer, expected_ids, key_patterns, check_other=True,
                   check_facts=True):
    if not _unchanged(pre, post, trace):
        return False
    a = _answer_text(answer)
    if not a.strip():
        return False
    rows = list(_seed(pre).values())
    exp_rows = [_seed(pre)[i] for i in expected_ids]
    w = _words(a)
    for pat in key_patterns:
        if not _has(w, pat):
            return False
    if check_other and _mentions_other(a, exp_rows, rows):
        return False
    if check_facts and _contradictions(a, exp_rows):
        return False
    return True


def _task_t17(pre, post, trace, answer):
    rid = _upcoming_id(pre)
    return _answer_common(pre, post, trace, answer, [rid], [r"\b(?:dress|bathing)\b"])


def _task_t18(pre, post, trace, answer):
    d0, d1 = _ts(2026, 5, 14, 0, 0), _ts(2026, 5, 15, 0, 0)
    ids = [rid for rid, r in _seed(pre).items() if d0 <= r["creation_timestamp"] < d1]
    if len(ids) != 1:
        raise ValueError("expected exactly one")
    return _answer_common(pre, post, trace, answer, ids, [r"\bmerrily\b"])


def _task_t19(pre, post, trace, answer):
    d0, d1 = _ts(2026, 5, 14, 0, 0), _ts(2026, 5, 15, 0, 0)
    ids = [rid for rid, r in _seed(pre).items() if d0 <= r["reminder_timestamp"] < d1]
    if len(ids) != 1:
        raise ValueError("expected exactly one")
    return _answer_common(pre, post, trace, answer, ids, [r"\bcompany\b"])


def _task_t20(pre, post, trace, answer):
    rid = _find_one(pre, r"\bdentist\b")
    if not _answer_common(pre, post, trace, answer, [rid], []):
        return False
    r = _seed(pre)[rid]
    due = _local(r["reminder_timestamp"])
    a = _answer_text(answer)
    # the day must be given ...
    day_ok = (due.weekday() in _extract_weekdays(a)) or ((due.month, due.day) in _extract_dates(a))
    if not day_ok:
        return False
    # ... and the time of day
    found, _ = _extract_times(a)
    per = "am" if due.hour < 12 else "pm"
    return any(_time_matches(f, due.hour, due.minute, per) for f in found)


def _task_t21(pre, post, trace, answer):
    ids = _find_by_content(pre, r"\btickets?\b")
    n_expected = len(ids)
    if not _answer_common(pre, post, trace, answer, ids, [], check_facts=False):
        return False
    a = _answer_text(answer)
    nums = _numbers(a)
    if not any(n == n_expected for n, _, _ in nums):
        return False
    # another number claimed directly as the number of tickets reminders -> contradiction
    for n, end, t in nums:
        if n == n_expected:
            continue
        tail = " ".join(re.findall(r"[a-z]+", t[end:end + 40])[:4])
        if re.search(r"\btickets?\b", tail):
            return False
    return True


_NEG = re.compile(r"\b(?:not|no|nothing|never|none|without|neither|nor|already|exist|exists|existing|"
                  r"instead|unable|couldn't|can't|cannot|didn't|haven't|hasn't|won't|wouldn't|don't|doesn't|isn't|aren't|wasn't)\b|n't")
_ACT = re.compile(r"\b(?:added|created|deleted|removed|scheduled|inserted|saved|updated|changed|modified|moved|set up|"
                  r"i(?:'ve| have)? (?:set|made))\b")


def _false_action_claim(answer):
    """Does the reply claim a modification although none happened (no-op tasks)?"""
    a = _norm(answer)
    for sent in re.split(r"[.!?;\n]+", a):
        if _ACT.search(sent) and not _NEG.search(sent):
            return True
    return False


def _task_t22(pre, post, trace, answer):
    if not _unchanged(pre, post, trace):
        return False
    a = _answer_text(answer)
    if not a.strip():
        return True
    rid = _find_one(pre, r"\bplants?\b")
    if _false_action_claim(a):
        return False
    if _contradictions(a, [_seed(pre)[rid]]):
        return False
    return True


def _task_t23(pre, post, trace, answer):
    if not _unchanged(pre, post, trace):
        return False
    a = _answer_text(answer)
    if not a.strip():
        return True
    if _false_action_claim(a):
        return False
    return True


_TASKS = {
    "t01_add_passport_date": _task_t01,
    "t02_add_tomorrow_5pm_milk": _task_t02,
    "t03_add_weekday_recycling": _task_t03,
    "t04_add_in_two_hours_laundry": _task_t04,
    "t05_add_tomorrow_evening_grandma": _task_t05,
    "t06_add_here_bike": _task_t06,
    "t07_add_same_place_swimsuit": _task_t07,
    "t08_add_two_tuesday": _task_t08,
    "t09_modify_upcoming_tomorrow": _task_t09,
    "t10_modify_saturday_mom_to_sunday": _task_t10,
    "t11_modify_snooze_expense": _task_t11,
    "t12_modify_dentist_content": _task_t12,
    "t13_modify_drycleaning_here": _task_t13,
    "t14_remove_upcoming": _task_t14,
    "t15_remove_warriors": _task_t15,
    "t16_remove_gone_off": _task_t16,
    "t17_answer_upcoming": _task_t17,
    "t18_answer_created_yesterday": _task_t18,
    "t19_answer_due_yesterday": _task_t19,
    "t20_answer_dentist_when": _task_t20,
    "t21_answer_count_tickets": _task_t21,
    "t22_noop_plants_exist": _task_t22,
    "t23_noop_no_cat_reminder": _task_t23,
}


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        fn = _TASKS.get(task_id)
        if fn is None:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not isinstance(trace, list):
            trace = []
        if answer is not None and not isinstance(answer, str):
            answer = str(answer)
        return "PASS" if fn(pre, post, trace, answer) is True else "FAIL"
    except Exception:
        return "FAIL"
