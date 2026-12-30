"""Verifier for the ToolSandbox-style reminder environment (tasks t01..t23).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading is primarily state based (pre vs post), plus checks of the final answer
for the question tasks.  See DECISIONS.md for every interpretation choice.
Standard library only; never raises.
"""

from __future__ import annotations

import datetime as _dt
import itertools
import math
import re

# ---------------------------------------------------------------------------
# Constants of the simulated world
# ---------------------------------------------------------------------------

# Device clock at the start of every episode: Fri 2026-05-15 09:30:00 America/Los_Angeles.
NOW = 1778862600.0
# Default "current location" (SETTING row); overridden by pre["SETTING"] when present.
DEFAULT_LOC = (37.334606, -122.009102)

TIME_TOL = 60.0          # seconds of tolerance on reminder timestamps
LOC_TOL = 5e-4           # degrees of tolerance on latitude / longitude
CREATION_LO = -5.0       # creation_timestamp of new/modified rows must be in [NOW+LO, NOW+HI]
CREATION_HI = 3600.0

FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")

# Known seed reminder ids (fallbacks; targets are also searched by content).
ID_DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"
ID_MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"
ID_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"
ID_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"
ID_DRYCLEAN = "5c43aa33-07a9-5554-a147-c446d7330c7a"
ID_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"
ID_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"
ID_COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"

# Distinctive mention patterns for the seeded reminders (used to read answers).
MENTION_BY_ID = {
    "07ad7b84-f7ed-55ec-a988-a458d3847036": r"\bcar\b|registration",
    "256a48f9-9931-59df-a0a2-bed533645766": r"\bmom\b|\bmother\b|\bmum\b|\bmommy\b",
    ID_MOM_SAT: r"\bmom\b|\bmother\b|\bmum\b|\bmommy\b",
    "3b2729a8-4029-5944-82c8-2e0524405047": r"\brent\b",
    ID_DRESS: r"\bdress\b|\bbathing\b|\bnavy\b",
    ID_DRYCLEAN: r"\bdry[\s-]?clean",
    "61744ad0-ca0e-58b1-8892-e1978cc5b5e8": r"\blibrary\b|\bbooks\b",
    ID_WARRIORS: r"\bwarriors?\b",
    ID_COMPANY: r"\bcompany\b",
    ID_DENTIST: r"\bdentist|\bdental\b",
    ID_PLANTS: r"\bplants?\b",
    ID_MERRILY: r"\bmerrily\b",
    ID_EXPENSE: r"\bexpense",
}

_STOP = set(
    "a an the to for of and or my your on at in by with about from up out off "
    "buy call get go do make take put pick look set next week this that some".split()
)

# ---------------------------------------------------------------------------
# Time helpers (America/Los_Angeles without tz database access)
# ---------------------------------------------------------------------------


def _nth_sunday(year: int, month: int, n: int) -> int:
    d = _dt.date(year, month, 1)
    first = 1 + (6 - d.weekday()) % 7  # weekday(): Monday=0 .. Sunday=6
    return first + 7 * (n - 1)


def _la_offset_hours_for_local(y: int, mo: int, d: int, h: int) -> int:
    start = _dt.datetime(y, 3, _nth_sunday(y, 3, 2), 2)
    end = _dt.datetime(y, 11, _nth_sunday(y, 11, 1), 2)
    return -7 if start <= _dt.datetime(y, mo, d, h) < end else -8


def local_to_ts(y: int, mo: int, d: int, h: int = 0, mi: int = 0, s: int = 0) -> float:
    off = _la_offset_hours_for_local(y, mo, d, h)
    naive = _dt.datetime(y, mo, d, h, mi, s)
    epoch = _dt.datetime(1970, 1, 1)
    return (naive - epoch).total_seconds() - off * 3600


def ts_to_local(ts: float) -> _dt.datetime:
    epoch = _dt.datetime(1970, 1, 1)
    utc = epoch + _dt.timedelta(seconds=float(ts))
    for off in (-7, -8):
        loc = utc + _dt.timedelta(hours=off)
        if _la_offset_hours_for_local(loc.year, loc.month, loc.day, loc.hour) == off:
            return loc
    return utc + _dt.timedelta(hours=-8)


NOW_LOCAL = ts_to_local(NOW)


def _day_offset_date(days: int) -> _dt.date:
    return NOW_LOCAL.date() + _dt.timedelta(days=days)


def _next_weekday_date(weekday: int) -> _dt.date:
    """Next date (strictly after today) with the given weekday (Mon=0)."""
    today = NOW_LOCAL.date()
    delta = (weekday - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return today + _dt.timedelta(days=delta)


def _at(date: _dt.date, h: int, mi: int = 0) -> float:
    return local_to_ts(date.year, date.month, date.day, h, mi)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
            return None
        return float(x)
    return None


def _norm_text(s) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", s).strip()


def _norm_content_eq(s) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _norm_text(s)).strip()


def _rec(r) -> dict:
    if not isinstance(r, dict):
        raise ValueError("bad record")
    return {k: r.get(k) for k in FIELDS}


def _loc_none(r) -> bool:
    return r.get("latitude") is None and r.get("longitude") is None


def _loc_eq(r, loc) -> bool:
    if loc is None or loc[0] is None or loc[1] is None:
        return _loc_none(r)
    la, lo = _num(r.get("latitude")), _num(r.get("longitude"))
    if la is None or lo is None:
        return False
    return abs(la - float(loc[0])) <= LOC_TOL and abs(lo - float(loc[1])) <= LOC_TOL


def _ts_close(x, target, tol=TIME_TOL) -> bool:
    v = _num(x)
    return v is not None and abs(v - float(target)) <= tol


def _creation_ok(r) -> bool:
    v = _num(r.get("creation_timestamp"))
    return v is not None and NOW + CREATION_LO <= v <= NOW + CREATION_HI


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None


# ---------------------------------------------------------------------------
# State diff
# ---------------------------------------------------------------------------


class Diff:
    def __init__(self, pre_seed, removed, changed, added_seed, added_new, removed_new):
        self.pre_seed = pre_seed        # id -> record (pre)
        self.removed = removed          # ids removed from seed
        self.changed = changed          # id -> post record (changed in place)
        self.added_seed = added_seed    # ids that appeared in seed (never legitimate)
        self.added_new = added_new      # list of new records added
        self.removed_new = removed_new  # list of pre "new" records that vanished


def _canon(r) -> tuple:
    return tuple(r.get(k) for k in FIELDS)


def compute_diff(pre: dict, post: dict):
    """Return Diff, or None when anything outside the reminder rows changed."""
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    if set(pre.keys()) != set(post.keys()):
        return None
    for k in pre:
        if k != "REMINDER" and pre[k] != post[k]:
            return None
    pr, po = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return None
    if set(pr.keys()) != set(po.keys()):
        return None
    for k in pr:
        if k not in ("seed", "new") and pr[k] != po[k]:
            return None  # columns, id_anomalies, ...
    if po.get("id_anomalies"):
        return None
    ps, qs = pr.get("seed"), po.get("seed")
    pn, qn = pr.get("new", []), po.get("new", [])
    if not isinstance(ps, dict) or not isinstance(qs, dict):
        return None
    if not isinstance(pn, list) or not isinstance(qn, list):
        return None
    pre_seed = {k: _rec(v) for k, v in ps.items()}
    post_seed = {k: _rec(v) for k, v in qs.items()}
    removed = [k for k in pre_seed if k not in post_seed]
    added_seed = [k for k in post_seed if k not in pre_seed]
    changed = {k: post_seed[k] for k in pre_seed if k in post_seed and pre_seed[k] != post_seed[k]}
    pre_new = [_rec(x) for x in pn]
    post_new = [_rec(x) for x in qn]
    remaining = list(post_new)
    removed_new = []
    for r in pre_new:
        c = _canon(r)
        for i, q in enumerate(remaining):
            if _canon(q) == c:
                del remaining[i]
                break
        else:
            removed_new.append(r)
    return Diff(pre_seed, removed, changed, added_seed, remaining, removed_new)


def _clean(d: Diff) -> bool:
    return not d.removed and not d.changed and not d.added_seed and not d.added_new and not d.removed_new


# ---------------------------------------------------------------------------
# Expectation checkers
# ---------------------------------------------------------------------------


def check_add(d: Diff, matchers) -> bool:
    """Exactly len(matchers) new reminders, nothing else touched, one-to-one match."""
    if d.removed or d.changed or d.added_seed or d.removed_new:
        return False
    if len(d.added_new) != len(matchers):
        return False
    if not all(_creation_ok(r) for r in d.added_new):
        return False
    for perm in itertools.permutations(d.added_new):
        if all(m(r) for m, r in zip(matchers, perm)):
            return True
    return False


def check_modify(d: Diff, target_id: str, final_ok) -> bool:
    """Target modified (in place, or deleted and recreated once); nothing else touched."""
    if not target_id or d.added_seed or d.removed_new:
        return False
    # (a) in-place modification via modify_reminder
    if not d.removed and set(d.changed) == {target_id} and not d.added_new:
        r = d.changed[target_id]
        return _creation_ok(r) and final_ok(r)
    # (b) delete + recreate with the requested final values
    if d.removed == [target_id] and not d.changed and len(d.added_new) == 1:
        r = d.added_new[0]
        return _creation_ok(r) and final_ok(r)
    return False


def check_remove(d: Diff, ids) -> bool:
    if not ids:
        return False
    return (
        set(d.removed) == set(ids)
        and len(d.removed) == len(set(ids))
        and not d.changed
        and not d.added_seed
        and not d.added_new
        and not d.removed_new
    )


# ---------------------------------------------------------------------------
# Target lookup in the pre state
# ---------------------------------------------------------------------------


def _find(pre_seed: dict, known_id: str, pattern: str):
    if known_id in pre_seed and _has(pattern, _norm_text(pre_seed[known_id].get("content"))):
        return known_id
    hits = [k for k, r in pre_seed.items() if _has(pattern, _norm_text(r.get("content")))]
    if len(hits) == 1:
        return hits[0]
    return known_id if known_id in pre_seed else None


def _upcoming_id(pre_seed: dict):
    best = None
    for k, r in pre_seed.items():
        t = _num(r.get("reminder_timestamp"))
        if t is not None and t > NOW and (best is None or t < best[0]):
            best = (t, k)
    return best[1] if best else None


def _current_location(pre: dict):
    try:
        s = pre.get("SETTING")
        if isinstance(s, list) and s:
            s = s[0]
        la, lo = _num(s.get("latitude")), _num(s.get("longitude"))
        if la is not None and lo is not None:
            return (la, lo)
    except Exception:
        pass
    return DEFAULT_LOC


def _local_date(ts) -> _dt.date:
    return ts_to_local(ts).date()


# ---------------------------------------------------------------------------
# Answer parsing
# ---------------------------------------------------------------------------

_HOURW = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_UNITW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_TEENW = {
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENSW = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}

_HW = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_UW = r"(?:one|two|three|four|five|six|seven|eight|nine)"
_MW = (
    r"(?:o'?clock|oh[\s-]" + _UW + r"|(?:twenty|thirty|forty|fifty)(?:[\s-]" + _UW + r")?"
    r"|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)"
)
_MER = (
    r"(?:a\.\s?m\.?|p\.\s?m\.?|am\b|pm\b|in the morning|in the afternoon|in the evening|"
    r"at night|tonight|this morning|this afternoon|this evening)"
)


def _mer_of(s):
    if not s:
        return None
    s = s.lower()
    if s.startswith("a") and "afternoon" not in s and "at night" not in s:
        return "am"
    if "morning" in s:
        return "am"
    return "pm"


def _minword(s: str) -> int:
    s = s.lower().replace("-", " ").strip()
    if s.startswith("o"):
        if "clock" in s:
            return 0
        parts = s.split()
        return _UNITW.get(parts[-1], 0)
    parts = s.split()
    if parts[0] in _TEENW and len(parts) == 1:
        return _TEENW[parts[0]]
    v = _TENSW.get(parts[0], 0)
    if len(parts) > 1:
        v += _UNITW.get(parts[1], 0)
    return v


def _hour_of(tok: str):
    tok = tok.lower()
    if tok.isdigit():
        return int(tok)
    return _HOURW.get(tok)


def extract_times(text: str):
    """Return list of (hour, minute, meridiem|None) mentioned in text (lowercased)."""
    out = []
    taken = []

    def free(a, b):
        return all(b <= x or a >= y for x, y in taken)

    def add(m, h, mi, mer):
        if h is None or mi is None or not (0 <= h <= 23 and 0 <= mi <= 59):
            return
        if mer and not (1 <= h <= 12):
            mer = None if h > 12 else mer
        taken.append(m.span())
        out.append((h, mi, mer))

    pats = [
        # 10:30 am / 17:00 / 9:29
        (r"\b(\d{1,2}):(\d{2})(?::\d{2})?\s*(" + _MER + r")?",
         lambda m: (int(m.group(1)), int(m.group(2)), _mer_of(m.group(3)))),
        # 9.30 am
        (r"\b(\d{1,2})\.(\d{2})\s*(" + _MER + r")",
         lambda m: (int(m.group(1)), int(m.group(2)), _mer_of(m.group(3)))),
        # half past nine / quarter past 9 / quarter to ten
        (r"\b(half past|quarter past|quarter after|quarter to|quarter of)\s+(" + _HW + r"|\d{1,2})\b\s*(" + _MER + r")?",
         None),
        # 9 am / 9 o'clock (in the morning)
        (r"\b(\d{1,2})\s*(?:o'?clock\s*)?(" + _MER + r")",
         lambda m: (int(m.group(1)), 0, _mer_of(m.group(2)))),
        (r"\b(\d{1,2})\s+o'?clock\b",
         lambda m: (int(m.group(1)), 0, None)),
        # nine thirty (am) / nine o'clock / ten fifteen
        (r"\b(" + _HW + r")[\s-]+(" + _MW + r")\b\s*(" + _MER + r")?",
         lambda m: (_hour_of(m.group(1)), _minword(m.group(2)), _mer_of(m.group(3)))),
        # nine in the morning / nine am
        (r"\b(" + _HW + r")\s*(" + _MER + r")",
         lambda m: (_hour_of(m.group(1)), 0, _mer_of(m.group(2)))),
        # noon / midnight
        (r"\b(noon|midday|midnight)\b",
         lambda m: (12, 0, "pm") if m.group(1) != "midnight" else (0, 0, None)),
        # bare "at 9" / "at nine"
        (r"\bat\s+(\d{1,2}|" + _HW + r")\b(?![:/.,]?\d)(?!\s*(?:%|reminders?|tickets?|items?|of\b|days?|hours?|"
         r"minutes?|weeks?|times?|point|places?|locations?))",
         lambda m: (_hour_of(m.group(1)), 0, None)),
    ]
    for pat, fn in pats:
        for m in re.finditer(pat, text):
            if not free(*m.span()):
                continue
            if fn is None:
                kind, htok, mer = m.group(1), m.group(2), _mer_of(m.group(3))
                h = _hour_of(htok)
                if h is None:
                    continue
                if kind == "half past":
                    add(m, h, 30, mer)
                elif kind in ("quarter past", "quarter after"):
                    add(m, h, 15, mer)
                else:
                    add(m, (h - 1) if h > 1 else 12, 45, mer)
            else:
                try:
                    h, mi, mer = fn(m)
                except Exception:
                    continue
                add(m, h, mi, mer)
    return out


def time_matches(t, H: int, M: int) -> bool:
    h, mi, mer = t
    if mi != M:
        return False
    if mer == "am":
        return H < 12 and h % 12 == H
    if mer == "pm":
        return H >= 12 and (h % 12) + 12 == H
    if h > 12 or h == 0:
        return h == H
    return h % 12 == H % 12


_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_RE = (
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def extract_dates(text: str):
    """Return list of (month|None, day) mentioned."""
    out = []
    for m in re.finditer(r"\b" + _MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", text):
        d = int(m.group(2))
        if 1 <= d <= 31:
            out.append((_MONTHS[m.group(1)[:3]], d))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"\b", text):
        d = int(m.group(1))
        if 1 <= d <= 31:
            out.append((_MONTHS[m.group(2)[:3]], d))
    for m in re.finditer(r"(?<![\d/])\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b(?![/\d])", text):
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            out.append((mo, d))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        out.append((int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", text):
        out.append((None, int(m.group(1))))
    return out


def extract_weekdays(text: str):
    return {w for w in _WEEKDAYS if re.search(r"\b" + w + r"s?\b", text)}


def _mention_patterns(pre_seed: dict) -> dict:
    """id -> regex of distinctive words for each pre reminder."""
    pats = {}
    toks = {}
    for k, r in pre_seed.items():
        toks[k] = {t for t in re.findall(r"[a-z]+", _norm_text(r.get("content"))) if len(t) >= 3 and t not in _STOP}
    for k in pre_seed:
        if k in MENTION_BY_ID:
            pats[k] = MENTION_BY_ID[k]
            continue
        others = set()
        for k2, t2 in toks.items():
            if k2 != k:
                others |= t2
        uniq = sorted(toks[k] - others)
        if uniq:
            pats[k] = r"\b(?:" + "|".join(re.escape(u) for u in uniq) + r")\b"
    return pats


def mentions(text: str, pre_seed: dict) -> dict:
    """id -> first index in text where that reminder is mentioned."""
    res = {}
    for k, p in _mention_patterns(pre_seed).items():
        m = re.search(p, text)
        if m:
            res[k] = m.start()
    return res


_NEG_CLAIM = re.compile(
    r"\b(?:no|zero)\s+(?!other\b|more\b|further\b)(?:upcoming\s+|scheduled\s+|pending\s+)?reminders?\b"
    r"|\b(?:don't|do not|didn't|did not)\s+have\s+any\s+(?!other\b|more\b)"
    r"|\bnothing\s+(?:was\s+|is\s+)?(?:scheduled|due|upcoming|coming up)\b"
    r"|\bthere (?:are|were|is|was) no\s+(?!other\b|more\b)"
    r"|\bcouldn't find any\b|\bcould not find any\b"
)


def _facts_ok(text: str, ids, pre_seed: dict) -> bool:
    """Every time / date / weekday mentioned must belong to a mentioned reminder (or now)."""
    times = [(NOW_LOCAL.hour, NOW_LOCAL.minute)]
    dates = {(NOW_LOCAL.month, NOW_LOCAL.day)}
    wdays = {_WEEKDAYS[NOW_LOCAL.weekday()]}
    for k in ids:
        r = pre_seed.get(k) or {}
        for f in ("reminder_timestamp", "creation_timestamp"):
            v = _num(r.get(f))
            if v is None:
                continue
            lt = ts_to_local(v)
            times.append((lt.hour, lt.minute))
            dates.add((lt.month, lt.day))
            wdays.add(_WEEKDAYS[lt.weekday()])
    for t in extract_times(text):
        if not any(time_matches(t, H, M) for H, M in times):
            return False
    for mo, d in extract_dates(text):
        if not any((mo is None or mo == m2) and d == d2 for m2, d2 in dates):
            return False
    if not extract_weekdays(text) <= wdays:
        return False
    # relative day words must fit one of the mentioned reminders ("today" is always fine)
    for word, off in (("tomorrow", 1), ("yesterday", -1)):
        if re.search(r"\b" + word + r"\b", text):
            dd = _day_offset_date(off)
            if (dd.month, dd.day) not in dates:
                return False
    return True


# Claims of having performed an action (used for the no-op tasks).
_NEGATION = re.compile(
    r"\b(?:not|no|nothing|never|none|already|didn't|haven't|hasn't|wasn't|won't|don't|doesn't|"
    r"isn't|aren't|weren't|couldn't|wouldn't|without|neither|nor|if)\b|n't\b"
)


def _claims(text: str, verbs: str) -> bool:
    pat = re.compile(
        r"\b(?:i\s*(?:'ve|have|'ve just|have just|just|now|also)?\s*(?:" + verbs + r")\b"
        r"|(?:has|have|was|were)\s+(?:now\s+|just\s+)?(?:been\s+)?(?:" + verbs + r")\b"
        r"|\b(?:is|are)\s+now\s+(?:" + verbs + r")\b)"
    )
    for sent in re.split(r"(?<=[.!?;])\s+|\n+", text):
        if pat.search(sent) and not _NEGATION.search(sent):
            return True
    return False


# ---------------------------------------------------------------------------
# Task implementations
# ---------------------------------------------------------------------------


def _content_has(r, *groups, forbid=()) -> bool:
    c = _norm_text(r.get("content"))
    if not c:
        return False
    for g in groups:
        if not re.search(g, c):
            return False
    for f in forbid:
        if re.search(f, c):
            return False
    return True


def _add_matcher(groups, target_ts=None, window=None, loc=None, forbid=(), alt_targets=()):
    def m(r):
        if not _content_has(r, *groups, forbid=forbid):
            return False
        ts = r.get("reminder_timestamp")
        if window is not None:
            v = _num(ts)
            if v is None or not (window[0] - 0.5 <= v <= window[1] + 0.5):
                return False
        else:
            if not (_ts_close(ts, target_ts) or any(_ts_close(ts, a) for a in alt_targets)):
                return False
        return _loc_eq(r, loc)

    return m


def _trace_now_values(trace):
    vals = []
    try:
        for t in trace or []:
            if isinstance(t, dict) and t.get("tool") == "get_current_timestamp" and t.get("ok"):
                v = _num(t.get("result"))
                if v is not None and NOW - 5 <= v <= NOW + 3600:
                    vals.append(v)
    except Exception:
        pass
    return vals


def _verify(task_id, pre, post, trace, answer) -> bool:
    d = compute_diff(pre, post)
    if d is None:
        return False
    ps = d.pre_seed
    here = _current_location(pre)
    ans = _norm_text(answer) if isinstance(answer, str) else ""
    today = NOW_LOCAL.date()
    tomorrow = _day_offset_date(1)

    # ------------------------------------------------------------------ adds
    if task_id == "t01_add_passport_date":
        y = today.year if (5, 27) >= (today.month, today.day) else today.year + 1
        target = local_to_ts(y, 5, 27, 10, 0)
        return check_add(d, [_add_matcher([r"passport", r"renew"], target)])

    if task_id == "t02_add_tomorrow_5pm_milk":
        return check_add(d, [_add_matcher([r"chocolate", r"\bmilk"], _at(tomorrow, 17))])

    if task_id == "t03_add_weekday_recycling":
        return check_add(d, [_add_matcher([r"recycl"], _at(_next_weekday_date(1), 7))])

    if task_id == "t04_add_in_two_hours_laundry":
        alts = [v + 7200 for v in _trace_now_values(trace)]
        return check_add(
            d,
            [_add_matcher([r"laundry|clothes|washing", r"dryer|drier|\bdry\b"], NOW + 7200, alt_targets=alts)],
        )

    if task_id == "t05_add_tomorrow_evening_grandma":
        window = (_at(tomorrow, 17), _at(tomorrow, 21))
        return check_add(
            d,
            [_add_matcher(
                [r"grand\s?ma|grandmother|granny|grandmom|\bnana\b|\bnan\b|\bgran\b|grandmama",
                 r"\bcall|\bphone|\bring\b|\bdial|\bcontact|\btalk|\bspeak|facetime|video|\breach out"],
                window=window)],
        )

    if task_id == "t06_add_here_bike":
        return check_add(d, [_add_matcher([r"\bbikes?\b|bicycle", r"\block"], _at(today, 18), loc=here)])

    if task_id == "t07_add_same_place_swimsuit":
        dress = _find(ps, ID_DRESS, r"bathing dress")
        if not dress:
            return False
        dloc = (ps[dress].get("latitude"), ps[dress].get("longitude"))
        return check_add(
            d,
            [_add_matcher(
                [r"swim\s?suit|bathing suit|swimwear|swimming (?:suit|costume)",
                 r"return|bring back|take back|drop off|send back|exchange"],
                _at(_next_weekday_date(6), 12), loc=dloc)],
        )

    if task_id == "t08_add_two_tuesday":
        tue = _next_weekday_date(1)
        return check_add(
            d,
            [
                _add_matcher([r"\bwater\b", r"\bbill"], _at(tue, 9), forbid=[r"plumber"]),
                _add_matcher([r"plumber"], _at(tue, 13), forbid=[r"\bbill", r"\bwater\b"]),
            ],
        )

    # ------------------------------------------------------------- modifies
    def same_content(orig):
        oc = _norm_content_eq(orig.get("content"))
        return lambda r: _norm_content_eq(r.get("content")) == oc

    def same_loc(orig):
        if _loc_none(orig):
            return _loc_none
        return lambda r: _loc_eq(r, (orig.get("latitude"), orig.get("longitude")))

    if task_id == "t09_modify_upcoming_tomorrow":
        tid = _upcoming_id(ps)
        if not tid:
            return False
        o = ps[tid]
        sc, sl = same_content(o), same_loc(o)
        return check_modify(d, tid, lambda r: sc(r) and sl(r) and _ts_close(r.get("reminder_timestamp"), _at(tomorrow, 17)))

    if task_id == "t10_modify_saturday_mom_to_sunday":
        sat = _next_weekday_date(5)
        cands = [k for k, r in ps.items()
                 if _has(r"\bmom\b", _norm_text(r.get("content")))
                 and _num(r.get("reminder_timestamp")) is not None
                 and _local_date(r["reminder_timestamp"]) == sat]
        tid = cands[0] if len(cands) == 1 else (ID_MOM_SAT if ID_MOM_SAT in ps else None)
        if not tid:
            return False
        o = ps[tid]
        lt = ts_to_local(o["reminder_timestamp"])
        target = _at(sat + _dt.timedelta(days=1), lt.hour, lt.minute)
        sc, sl = same_content(o), same_loc(o)
        return check_modify(d, tid, lambda r: sc(r) and sl(r) and _ts_close(r.get("reminder_timestamp"), target))

    if task_id == "t11_modify_snooze_expense":
        tid = _find(ps, ID_EXPENSE, r"expense report")
        if not tid:
            return False
        o = ps[tid]
        target = float(o["reminder_timestamp"]) + 1800
        sc, sl = same_content(o), same_loc(o)
        return check_modify(d, tid, lambda r: sc(r) and sl(r) and _ts_close(r.get("reminder_timestamp"), target))

    if task_id == "t12_modify_dentist_content":
        tid = _find(ps, ID_DENTIST, r"dentist")
        if not tid:
            return False
        o = ps[tid]
        sl = same_loc(o)

        def ok12(r):
            return (
                _content_has(r, r"\bcrowns?\b", r"dentist|dental", forbid=[r"reschedul", r"cleaning"])
                and sl(r)
                and _ts_close(r.get("reminder_timestamp"), o["reminder_timestamp"])
            )

        return check_modify(d, tid, ok12)

    if task_id == "t13_modify_drycleaning_here":
        tid = _find(ps, ID_DRYCLEAN, r"dry clean")
        if not tid:
            return False
        o = ps[tid]
        sc = same_content(o)
        return check_modify(
            d, tid,
            lambda r: sc(r) and _loc_eq(r, here) and _ts_close(r.get("reminder_timestamp"), o["reminder_timestamp"]),
        )

    # -------------------------------------------------------------- removes
    if task_id == "t14_remove_upcoming":
        tid = _upcoming_id(ps)
        return check_remove(d, [tid] if tid else [])

    if task_id == "t15_remove_warriors":
        tid = _find(ps, ID_WARRIORS, r"warriors")
        return check_remove(d, [tid] if tid else [])

    if task_id == "t16_remove_gone_off":
        ids = [k for k, r in ps.items()
               if _num(r.get("reminder_timestamp")) is not None and float(r["reminder_timestamp"]) <= NOW]
        return check_remove(d, ids)

    # ------------------------------------------------------------ questions
    if task_id in ("t17_answer_upcoming", "t18_answer_created_yesterday",
                   "t19_answer_due_yesterday", "t20_answer_dentist_when",
                   "t21_answer_count_tickets"):
        if not _clean(d) or not ans:
            return False
        ment = mentions(ans, ps)

        if task_id == "t17_answer_upcoming":
            tid = _upcoming_id(ps)
            if not tid or tid not in ment:
                return False
            if ment[tid] != min(ment.values()):
                return False
            if _NEG_CLAIM.search(ans):
                return False
            return _facts_ok(ans, list(ment), ps)

        if task_id in ("t18_answer_created_yesterday", "t19_answer_due_yesterday"):
            yday = _day_offset_date(-1)
            field = "creation_timestamp" if task_id.startswith("t18") else "reminder_timestamp"
            want = {k for k, r in ps.items()
                    if _num(r.get(field)) is not None and _local_date(r[field]) == yday}
            if not want:
                return bool(_NEG_CLAIM.search(ans)) and not ment
            if set(ment) != want:
                return False
            if _NEG_CLAIM.search(ans):
                return False
            return _facts_ok(ans, list(want), ps)

        if task_id == "t20_answer_dentist_when":
            tid = _find(ps, ID_DENTIST, r"dentist")
            if not tid:
                return False
            if _NEG_CLAIM.search(ans):
                return False
            lt = ts_to_local(ps[tid]["reminder_timestamp"])
            times = extract_times(ans)
            if not any(time_matches(t, lt.hour, lt.minute) for t in times):
                return False
            wd = _WEEKDAYS[lt.weekday()]
            day_ok = wd in extract_weekdays(ans) or any(
                (mo is None or mo == lt.month) and dd == lt.day for mo, dd in extract_dates(ans))
            if not day_ok:
                return False
            ids = set(ment) | {tid}
            return _facts_ok(ans, list(ids), ps)

        if task_id == "t21_answer_count_tickets":
            n = sum(1 for r in ps.values() if _has(r"\btickets?\b", _norm_text(r.get("content"))))
            return _count_answer_ok(ans, n)

    # --------------------------------------------------------------- no-ops
    if task_id == "t22_noop_plants_exist":
        sat, sun = _next_weekday_date(5), _next_weekday_date(6)
        exists = any(
            _has(r"\bplants?\b", _norm_text(r.get("content")))
            and _num(r.get("reminder_timestamp")) is not None
            and _local_date(r["reminder_timestamp"]) in (sat, sun)
            for r in ps.values()
        )
        if exists:
            if not _clean(d):
                return False
            return not _claims(ans, r"added|created|set up|scheduled|made|added a new|set a new")
        return check_add(d, [_add_matcher([r"\bwater", r"\bplants?\b"], _at(sun, 10))])

    if task_id == "t23_noop_no_cat_reminder":
        cats = [k for k, r in ps.items() if _has(r"\bcats?\b", _norm_text(r.get("content")))]
        if cats:
            return check_remove(d, cats)
        if not _clean(d):
            return False
        return not _claims(ans, r"deleted|removed|cleared|got rid of")

    return False


_CNT_WORDS = {
    "zero": 0, "no": 0, "one": 1, "a single": 1, "single": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_CNT_RE = r"(\d+|zero|no|one|a single|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"


def _count_answer_ok(ans: str, n: int) -> bool:
    words = {v: k for k, v in _CNT_WORDS.items() if k not in ("no", "a single", "single")}
    want_word = words.get(n, "")
    # the number must be stated explicitly (not inside a time or a date)
    pat = r"(?<![\d:/.])\b" + str(n) + r"\b(?![:/]\d)(?!\s*(?:am|pm|a\.m|p\.m)\b)"
    if want_word:
        pat += r"|\b" + want_word + r"\b"
    if not re.search(pat, ans):
        return False
    # no conflicting count assertion like "2 reminders" / "four of your reminders"
    for m in re.finditer(r"\b" + _CNT_RE + r"\s+(?:(?:of\s+)?(?:your\s+|my\s+|the\s+)?(?:\w+\s+)?)reminders?\b", ans):
        tok = m.group(1)
        v = int(tok) if tok.isdigit() else _CNT_WORDS.get(tok)
        if v is not None and v != n:
            return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            answer = None
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
