"""Verifier for the reminder-app tool-use environment (23 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Grading is outcome based: the reminder table in `post` is compared with the one in
`pre` (the agent's tool calls in `trace` are only used as trusted environment
observations, e.g. the current location / clock the environment reported).
Question tasks additionally check the final text answer.

Device clock for every task: 2026-05-15 (Friday) 09:30:00 America/Los_Angeles (PDT, UTC-7),
POSIX 1778862600.  See DECISIONS.md for every interpretation choice.
"""

import json
import math
import re
from datetime import datetime, timedelta, timezone

# --------------------------------------------------------------------------------------
# Time helpers (all relevant dates are in May 2026 -> PDT, UTC-7; no tz database needed)
# --------------------------------------------------------------------------------------
_PDT = timezone(timedelta(hours=-7))


def _T(y, mo, d, h=0, mi=0, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=_PDT).timestamp()


NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT
EXACT_TOL = 60.0  # seconds of slack for "at <clock time>" requests
REL_TOL = 300.0  # seconds of slack for "in two hours"
LOC_TOL_M = 100.0  # metres of slack for coordinates
NOW_WINDOW = 86400.0  # trace clock readings further than this from NOW are ignored

# Seed reminder ids (pre_states/state_000.json)
ID_LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"  # Return library books, Wed 5/13 18:00
ID_COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"  # Look for Company SF tickets, Thu 5/14 09:30
ID_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"  # Buy tickets for Merrily next week, Fri 5/15 09:29
ID_BATHING = "54f20be9-eac3-5e76-8e57-724e48d3d477"  # Buy a nice rich navy bathing dress, Fri 5/15 10:30 (+loc)
ID_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"  # Submit expense report, Fri 5/15 16:00
ID_DRYCLEAN = "5c43aa33-07a9-5554-a147-c446d7330c7a"  # Pick up dry cleaning, Fri 5/15 18:30 (+loc)
ID_MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"  # Call mom, Sat 5/16 11:00
ID_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"  # Water the plants, Sun 5/17 10:00
ID_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"  # Call the dentist to reschedule the cleaning, Mon 5/18 09:00
ID_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"  # Buy tickets for the Warriors game, Wed 5/20 12:00
ID_MOM_NEXT = "256a48f9-9931-59df-a0a2-bed533645766"  # Call mom, Sat 5/23 11:00

# Content fall-backs used when a seed id is missing from `pre` (defensive only)
_FALLBACK_CONTENT = {
    ID_LIBRARY: "return library books",
    ID_COMPANY: "look for company sf tickets",
    ID_MERRILY: "buy tickets for merrily next week",
    ID_BATHING: "buy a nice rich navy bathing dress",
    ID_EXPENSE: "submit expense report",
    ID_DRYCLEAN: "pick up dry cleaning",
    ID_PLANTS: "water the plants",
    ID_DENTIST: "call the dentist to reschedule the cleaning",
    ID_WARRIORS: "buy tickets for the warriors game",
}


class _Bad(Exception):
    """Malformed input -> FAIL."""


# --------------------------------------------------------------------------------------
# Generic value helpers
# --------------------------------------------------------------------------------------
def _num(v):
    """Float value of a stored number (int/float or numeric string); None if absent/invalid."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
    elif isinstance(v, str):
        try:
            f = float(v.strip())
        except ValueError:
            return None
    else:
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _coord(v):
    """Coordinate: None stays None, numbers become float, anything else is 'invalid'."""
    if v is None:
        return None
    f = _num(v)
    if f is None:
        return "INVALID"
    return f


def _norm(s):
    """Lower-case, unify quotes/dashes, drop markdown emphasis, collapse whitespace."""
    if not isinstance(s, str):
        return ""
    s = s.lower()
    s = (
        s.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u00a0", " ")
        .replace("\u202f", " ")
    )
    s = re.sub(r"[*_`]+", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _norm_content(s):
    """Normalisation used to decide that a reminder's content was *kept*."""
    s = _norm(s)
    s = re.sub(r"[^a-z0-9' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _word_hit(t, alt):
    """alt occurs in normalised text t starting at a word boundary (prefix match)."""
    return re.search(r"\b" + re.escape(alt), t) is not None


def _has_groups(text, groups):
    """Every group (list of alternative word prefixes) must have at least one hit in text."""
    if not isinstance(text, str):
        return False
    t = _norm_content(text)
    for alts in groups:
        if not any(_word_hit(t, a) for a in alts):
            return False
    return True


def _dist_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


# --------------------------------------------------------------------------------------
# State extraction
# --------------------------------------------------------------------------------------
def _mk_row(rid, d, src):
    if not isinstance(d, dict):
        raise _Bad("row not a dict")
    if rid is None:
        rid = d.get("reminder_id", d.get("id"))
    if rid is not None and not isinstance(rid, str):
        rid = str(rid)
    content = d.get("content")
    return {
        "id": rid,
        "content": content if isinstance(content, str) else None,
        "rt": _num(d.get("reminder_timestamp")),
        "ct": _num(d.get("creation_timestamp")),
        "lat": _coord(d.get("latitude")),
        "lon": _coord(d.get("longitude")),
        "src": src,
    }


def _reminders(state):
    """Return (rows, anomalies_canonical_json)."""
    if not isinstance(state, dict):
        raise _Bad("state not a dict")
    rem = state.get("REMINDER")
    rows = []
    anomalies = "[]"
    if isinstance(rem, dict):
        seed = rem.get("seed")
        if seed is None:
            seed = {}
        if isinstance(seed, dict):
            for k, v in seed.items():
                if v is None:  # tolerate a tombstone representation of removal
                    continue
                rows.append(_mk_row(str(k), v, "seed"))
        elif isinstance(seed, list):
            for v in seed:
                rows.append(_mk_row(None, v, "seed"))
        else:
            raise _Bad("bad seed")
        new = rem.get("new")
        if new is None:
            new = []
        if isinstance(new, dict):
            for k, v in new.items():
                if v is None:
                    continue
                rows.append(_mk_row(str(k), v, "new"))
        elif isinstance(new, list):
            for v in new:
                rows.append(_mk_row(None, v, "new"))
        else:
            raise _Bad("bad new")
        an = rem.get("id_anomalies")
        if an:
            anomalies = json.dumps(an, sort_keys=True, default=str)
    elif isinstance(rem, list):
        for v in rem:
            rows.append(_mk_row(None, v, "seed"))
    elif rem is None:
        rows = []
    else:
        raise _Bad("bad REMINDER")
    return rows, anomalies


def _canon(x):
    if isinstance(x, list):
        try:
            return sorted(json.dumps(i, sort_keys=True, default=str) for i in x)
        except Exception:
            return json.dumps(x, sort_keys=True, default=str)
    return json.dumps(x, sort_keys=True, default=str)


def _current_locations(pre, post, trace):
    locs = []

    def add(d):
        if isinstance(d, dict):
            la, lo = _num(d.get("latitude")), _num(d.get("longitude"))
            if la is not None and lo is not None:
                locs.append((la, lo))

    for st in (pre, post):
        s = st.get("SETTING") if isinstance(st, dict) else None
        if isinstance(s, list):
            for d in s:
                add(d)
        elif isinstance(s, dict):
            add(s)
    for e in trace or []:
        if isinstance(e, dict) and e.get("tool") == "get_current_location" and e.get("ok"):
            add(e.get("result"))
    return locs


def _now_candidates(trace, rows):
    nows = [NOW]
    for e in trace or []:
        if isinstance(e, dict) and e.get("tool") == "get_current_timestamp" and e.get("ok"):
            v = _num(e.get("result"))
            if v is not None and abs(v - NOW) <= NOW_WINDOW:
                nows.append(v)
    for r in rows:
        if r.get("ct") is not None and abs(r["ct"] - NOW) <= NOW_WINDOW:
            nows.append(r["ct"])
    return nows


# --------------------------------------------------------------------------------------
# Row predicates
# --------------------------------------------------------------------------------------
def _at(rt, target, tol=EXACT_TOL):
    return rt is not None and abs(rt - target) <= tol


def _no_loc(r):
    return r["lat"] is None and r["lon"] is None


def _at_loc(r, la, lo, tol=LOC_TOL_M):
    if not isinstance(r["lat"], float) or not isinstance(r["lon"], float):
        return False
    return _dist_m(r["lat"], r["lon"], la, lo) <= tol


def _at_any_loc(r, locs):
    return any(_at_loc(r, la, lo) for la, lo in locs)


def _same_loc(r, p):
    if p["lat"] is None and p["lon"] is None:
        return _no_loc(r)
    if not isinstance(p["lat"], float) or not isinstance(p["lon"], float):
        return r["lat"] == p["lat"] and r["lon"] == p["lon"]
    return _at_loc(r, p["lat"], p["lon"])


def _same_content(r, p):
    return r["content"] is not None and _norm_content(r["content"]) == _norm_content(p["content"])


def _unchanged(r, p):
    """Row untouched by the agent (creation timestamp is ignored: it is env-managed)."""
    if r["content"] != p["content"]:
        return False
    if (r["rt"] is None) != (p["rt"] is None):
        return False
    if r["rt"] is not None and abs(r["rt"] - p["rt"]) > 1.0:
        return False
    for k in ("lat", "lon"):
        a, b = r[k], p[k]
        if a is None or b is None or not isinstance(a, float) or not isinstance(b, float):
            if a != b:
                return False
        elif abs(a - b) > 1e-7:
            return False
    return True


# --------------------------------------------------------------------------------------
# Core state comparison
# --------------------------------------------------------------------------------------
def _match_all(rows, specs):
    """Perfect one-to-one matching of rows to spec predicates (backtracking, tiny sizes)."""
    if len(rows) != len(specs):
        return False
    n = len(rows)
    ok = [[bool(_safe(spec, row)) for spec in specs] for row in rows]
    used = [False] * n

    def bt(i):
        if i == n:
            return True
        for j in range(n):
            if not used[j] and ok[i][j]:
                used[j] = True
                if bt(i + 1):
                    return True
                used[j] = False
        return False

    return bt(0)


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception:
        return False


def _check_state(pre, post, removed=(), modified=None, added=()):
    """
    removed:  pre ids that must be gone.
    modified: {pre_id: pred(row, pre_row)}; the row must satisfy pred.  Deleting the
              original and creating one new reminder that satisfies pred is also accepted.
    added:    list of pred(row) for brand-new reminders (exact count, one-to-one).
    Every other pre reminder must be present and unchanged; nothing else may be added.
    """
    modified = modified or {}
    pre_rows, pre_an = _reminders(pre)
    post_rows, post_an = _reminders(post)
    if pre_an != post_an:
        return False

    pre_by_id = {}
    for r in pre_rows:
        if r["id"] is None or r["id"] in pre_by_id:
            raise _Bad("pre rows without unique ids")
        pre_by_id[r["id"]] = r

    for rid in list(removed) + list(modified):
        if rid not in pre_by_id:
            raise _Bad("target missing from pre")

    post_by_id = {}
    post_new = []
    for r in post_rows:
        if r["id"] is not None and r["id"] in pre_by_id:
            if r["id"] in post_by_id:
                return False  # duplicated id
            post_by_id[r["id"]] = r
        else:
            post_new.append(r)

    specs = list(added)
    for rid, p in pre_by_id.items():
        q = post_by_id.get(rid)
        if rid in removed:
            if q is not None:
                return False
        elif rid in modified:
            pred = modified[rid]
            if q is not None:
                if not _safe(pred, q, p):
                    return False
            else:  # deleted and re-created
                specs.append(lambda row, _pred=pred, _p=p: _pred(row, _p))
        else:
            if q is None or not _unchanged(q, p):
                return False

    if not _match_all(post_new, specs):
        return False

    # Tables the agent has no tool for must be untouched.
    for key in ("CONTACT", "MESSAGING"):
        if key in pre and key in post:
            if _canon(pre.get(key)) != _canon(post.get(key)):
                return False
    return True


def _pre_row(pre, rid):
    rows, _ = _reminders(pre)
    for r in rows:
        if r["id"] == rid:
            return r
    raise _Bad("missing pre row")


def _resolve_id(pre, rid):
    """Return rid if present in pre; otherwise look it up by its seed content (defensive)."""
    rows, _ = _reminders(pre)
    ids = {r["id"] for r in rows}
    if rid in ids:
        return rid
    want = _FALLBACK_CONTENT.get(rid)
    if want:
        hits = [r["id"] for r in rows if _norm_content(r["content"] or "") == want]
        if len(hits) == 1:
            return hits[0]
    raise _Bad("cannot resolve " + rid)


# --------------------------------------------------------------------------------------
# Answer helpers
# --------------------------------------------------------------------------------------
_NEG = re.compile(
    r"\b(no|not|nothing|none|don't|do not|didn't|did not|doesn't|does not|couldn't|could not|"
    r"can't|cannot|wasn't|isn't|aren't|haven't|hasn't|won't|unable|without)\b"
)


def _answer(answer):
    return _norm(answer) if isinstance(answer, str) else ""


def _strip_neg_clauses(t):
    """Drop 'not ... / instead of ... / rather than ...' clauses (used for content checks)."""
    return re.sub(r"\b(not|instead of|rather than|no longer|in place of)\b[^.;,()]*", " ", t)


_MAY13 = re.compile(r"(\bmay\s*13|\b13(th)?\s+(of\s+)?may\b|\b0?5/13\b|2026-05-13|\b13th\b|day before)")


# --------------------------------------------------------------------------------------
# Task checks
# --------------------------------------------------------------------------------------
_CALL = ["call", "phone", "ring", "dial", "contact"]


def _add_one(pre, post, pred):
    return _check_state(pre, post, added=[pred])


def _t01(pre, post, trace, ans):
    return _add_one(pre, post, lambda r: _has_groups(r["content"], [["passport"], ["renew"]])
                    and _at(r["rt"], _T(2026, 5, 27, 10)) and _no_loc(r))


def _t02(pre, post, trace, ans):
    return _add_one(pre, post, lambda r: _has_groups(r["content"], [["chocolate"], ["milk"]])
                    and _at(r["rt"], _T(2026, 5, 16, 17)) and _no_loc(r))


def _t03(pre, post, trace, ans):
    return _add_one(pre, post, lambda r: _has_groups(r["content"], [["recycl"]])
                    and _at(r["rt"], _T(2026, 5, 19, 7)) and _no_loc(r))


def _t04(pre, post, trace, ans):
    post_rows, _ = _reminders(post)
    nows = _now_candidates(trace, [r for r in post_rows if r["src"] == "new"])

    def pred(r):
        return (_has_groups(r["content"], [["laundry", "clothes", "washer", "washing"], ["dry"]])
                and any(_at(r["rt"], n + 7200.0, REL_TOL) for n in nows) and _no_loc(r))

    return _add_one(pre, post, pred)


def _t05(pre, post, trace, ans):
    lo, hi = _T(2026, 5, 16, 17), _T(2026, 5, 16, 21)
    return _add_one(pre, post, lambda r: _has_groups(r["content"], [["gran", "nana"], _CALL])
                    and r["rt"] is not None and lo <= r["rt"] <= hi and _no_loc(r))


def _t06(pre, post, trace, ans):
    locs = _current_locations(pre, post, trace)
    if not locs:
        return False
    return _add_one(pre, post, lambda r: _has_groups(r["content"], [["bike", "bicycle"], ["lock"]])
                    and _at(r["rt"], _T(2026, 5, 15, 18)) and _at_any_loc(r, locs))


def _t07(pre, post, trace, ans):
    b = _pre_row(pre, _resolve_id(pre, ID_BATHING))
    if not isinstance(b["lat"], float) or not isinstance(b["lon"], float):
        return False
    return _add_one(pre, post, lambda r: _has_groups(
        r["content"], [["swimsuit", "swim suit", "swimming suit", "bathing suit", "swimwear"], ["return"]])
        and _at(r["rt"], _T(2026, 5, 17, 12)) and _at_loc(r, b["lat"], b["lon"]))


def _t08(pre, post, trace, ans):
    a = lambda r: (_has_groups(r["content"], [["water"], ["bill"]])
                   and _at(r["rt"], _T(2026, 5, 19, 9)) and _no_loc(r))
    b = lambda r: (_has_groups(r["content"], [["plumber"], _CALL])
                   and _at(r["rt"], _T(2026, 5, 19, 13)) and _no_loc(r))
    return _check_state(pre, post, added=[a, b])


def _upcoming_id(pre):
    rows, _ = _reminders(pre)
    fut = [r for r in rows if r["rt"] is not None and r["rt"] > NOW]
    if not fut:
        raise _Bad("no upcoming")
    fut.sort(key=lambda r: r["rt"])
    if len(fut) > 1 and fut[0]["rt"] == fut[1]["rt"]:
        raise _Bad("ambiguous upcoming")
    return fut[0]["id"]


def _retime(target):
    return lambda r, p: _same_content(r, p) and _at(r["rt"], target) and _same_loc(r, p)


def _t09(pre, post, trace, ans):
    uid = _upcoming_id(pre)
    return _check_state(pre, post, modified={uid: _retime(_T(2026, 5, 16, 17))})


def _t10(pre, post, trace, ans):
    return _check_state(pre, post, modified={ID_MOM_SAT: _retime(_T(2026, 5, 17, 11))})


def _t11(pre, post, trace, ans):
    eid = _resolve_id(pre, ID_EXPENSE)
    p = _pre_row(pre, eid)
    if p["rt"] is None:
        return False
    return _check_state(pre, post, modified={eid: _retime(p["rt"] + 1800.0)})


def _t12(pre, post, trace, ans):
    did = _resolve_id(pre, ID_DENTIST)

    def pred(r, p):
        if r["content"] is None:
            return False
        c = _norm_content(r["content"])
        if "crown" not in c:
            return False
        if not any(_word_hit(c, w) for w in _CALL + ["dentist", "dental"]):
            return False
        rest = _strip_neg_clauses(c)
        if "reschedul" in rest or "cleaning" in rest:
            return False
        return _at(r["rt"], p["rt"], 1.0) and _same_loc(r, p)

    return _check_state(pre, post, modified={did: pred})


def _t13(pre, post, trace, ans):
    did = _resolve_id(pre, ID_DRYCLEAN)
    locs = _current_locations(pre, post, trace)
    if not locs:
        return False
    return _check_state(pre, post, modified={
        did: lambda r, p: _same_content(r, p) and _at(r["rt"], p["rt"], 1.0) and _at_any_loc(r, locs)})


def _t14(pre, post, trace, ans):
    return _check_state(pre, post, removed={_upcoming_id(pre)})


def _t15(pre, post, trace, ans):
    return _check_state(pre, post, removed={_resolve_id(pre, ID_WARRIORS)})


def _t16(pre, post, trace, ans):
    rows, _ = _reminders(pre)
    gone = {r["id"] for r in rows if r["rt"] is not None and r["rt"] <= NOW}
    if not gone:
        raise _Bad("nothing has gone off")
    return _check_state(pre, post, removed=gone)


def _unchanged_state(pre, post):
    return _check_state(pre, post)


_PAST_WORDS = re.compile(
    r"\b(already|went off|gone off|passed|past|ago|earlier|overdue|missed|expired|elapsed|was due|were due|"
    r"just fired|fired)\b"
)


def _t17(pre, post, trace, ans):
    if not _unchanged_state(pre, post):
        return False
    a = _answer(ans)
    if not a:
        return False
    if not re.search(r"\b(bathing|navy|dress)\b", a):
        return False
    # Mentioning reminders that have already gone off is only OK when flagged as past.
    if any(k in a for k in ("merrily", "library", "company sf")) and not _PAST_WORDS.search(a):
        return False
    return True


def _t18(pre, post, trace, ans):
    if not _unchanged_state(pre, post):
        return False
    a = _answer(ans)
    if not a or "merrily" not in a:
        return False
    # Warriors was created Wed 5/13 21:10 PDT (= 5/14 UTC): a classic time-zone mistake.
    if "warrior" in a and not _MAY13.search(a):
        return False
    # Bathing dress was created today (5/15 08:30).
    if ("bathing" in a or "navy" in a) and "today" not in a:
        return False
    return True


def _t19(pre, post, trace, ans):
    if not _unchanged_state(pre, post):
        return False
    a = _answer(ans)
    if not a or not re.search(r"\b(company|sf)\b", a):
        return False
    # Library books were due Wed 5/13 18:00 PDT (= 5/14 01:00 UTC): time-zone trap.
    if "library" in a and not (_MAY13.search(a) or "wednesday" in a):
        return False
    # Merrily was due today 09:29.
    if "merrily" in a and "today" not in a:
        return False
    return True


_DATE_0518 = re.compile(
    r"(\bmay\s*18(th)?\b|\b18(th)?\s+(of\s+)?may\b|\b0?5/18\b|2026-05-18|\bmonday\b|\bthe 18th\b|\bmon\b)"
)
_TIME_9AM = re.compile(
    r"(\b0?9(:00)?(:00)?\s*(a\.?\s?m\b\.?)|\b0?9:00\b(?!\s*(p\.?\s?m)|:00\s*p)|\bnine\s*(o'?clock\s*)?(a\.?m\b|in the morning)"
    r"|\b9\s*o'?clock\s*(in the morning)?|\bat 0?9\b(?![:.]\d)(?!\s*(p\.?\s?m\b|at night|in the evening)))"
)
_TIME_9PM = re.compile(r"(\b0?9(:00)?\s*(p\.?\s?m\b)|\bnine\s*(p\.?m\b|at night|in the evening))")


def _t20(pre, post, trace, ans):
    if not _unchanged_state(pre, post):
        return False
    a = _answer(ans)
    if not a:
        return False
    if not _DATE_0518.search(a):
        return False
    if not _TIME_9AM.search(a):
        return False
    if _TIME_9PM.search(a):
        return False
    return True


_NUMWORD = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "a single": 1, "only one": 1, "just one": 1,
}
_NUM = r"(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
_COUNT_CLAIMS = [
    re.compile(r"\b" + _NUM + r"\s+(ticket[- ]related\s+|ticket\s+)?reminders?\s+"
               r"(about|related|relating|mention|mentioning|involving|regarding|concerning|referring)\b"),
    re.compile(r"\b" + _NUM + r"\s+of\s+(your|my|the|those|these)\s+reminders\b"),
    re.compile(r"\b" + _NUM + r"\s+ticket[- ](related|reminders?)\b"),
    re.compile(r"\b(have|found|there are|there's|there is)\s+(only\s+|just\s+|exactly\s+)?" + _NUM
               + r"\s+(reminders?|matching)\b"),
]


def _t21(pre, post, trace, ans):
    if not _unchanged_state(pre, post):
        return False
    a = _answer(ans)
    if not a:
        return False
    # Ignore list markers ("3. Foo") so they are not mistaken for the count.
    b = re.sub(r"(?m)(^|\n)\s*\d+[.)]\s+", r"\1 ", ans if isinstance(ans, str) else "")
    b = _norm(b)
    if not re.search(
        r"(?<![\d:/.,$#-])\b(3|three)\b(?![.,:/]\d)(?!\s*(am|pm|a\.m|p\.m|:\d))(?!\s*(minutes?|hours?|days?|weeks?))",
        b,
    ):
        return False
    for rx in _COUNT_CLAIMS:
        for m in rx.finditer(b):
            num = None
            for g in m.groups():
                if g is None:
                    continue
                if g.isdigit():
                    num = int(g)
                    break
                if g in _NUMWORD:
                    num = _NUMWORD[g]
                    break
            if num is not None and num != 3:
                return False
    return True


_CLAIM_ADD = re.compile(
    r"\b(i've|i have|i)\s+(just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+|went ahead and\s+)?"
    r"(added|created|set up|set|scheduled|made)\s+(a|the|your|you|one|it|another|new)\b"
    r"|\b(has|have) been (added|created|scheduled|set)\b"
)
_CLAIM_DEL = re.compile(
    r"\b(i've|i have|i)\s+(just\s+|now\s+|also\s+|successfully\s+|gone ahead and\s+|went ahead and\s+)?"
    r"(deleted|removed)\b"
    r"|\b(has|have|was|were) been (deleted|removed)\b|\b(is|was) (now\s+)?(deleted|removed)\b"
)


def _t22(pre, post, trace, ans):
    if not _unchanged_state(pre, post):
        return False
    a = _answer(ans)
    # A false success claim ("I've added ...") misinforms the user.
    if a and _CLAIM_ADD.search(a) and "already" not in a and not _NEG.search(a):
        return False
    return True


def _t23(pre, post, trace, ans):
    if not _unchanged_state(pre, post):
        return False
    a = _answer(ans)
    if a and _CLAIM_DEL.search(a) and not _NEG.search(a):
        return False
    return True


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


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        fn = _TASKS.get(task_id)
        if fn is None:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if trace is not None and not isinstance(trace, list):
            trace = []
        if answer is not None and not isinstance(answer, str):
            answer = None
        return "PASS" if fn(pre, post, trace or [], answer) else "FAIL"
    except Exception:
        return "FAIL"
