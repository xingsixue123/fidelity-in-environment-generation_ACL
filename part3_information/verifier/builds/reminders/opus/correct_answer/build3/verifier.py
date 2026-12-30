"""Verifier for the reminder-app tool-use tasks (t01..t23).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
* The reminder table of `pre` and `post` is flattened into rows
  (content, reminder_timestamp, latitude, longitude).  Reminder ids and
  creation timestamps are ignored (modify_reminder rewrites the creation
  timestamp automatically, and delete+re-add is user-visibly equivalent to a
  modify).
* For every task the expected end state is described as a list of "slots":
  every untouched pre-existing reminder must still be there unchanged, and each
  added / modified reminder must satisfy a task-specific predicate.  The post
  rows must match the slots one-to-one (bipartite matching), so any missing,
  extra, or unrequested change makes the episode FAIL.
* Question tasks additionally require the final answer to contain the right
  facts (and not to present a known trap reminder as part of the answer).

Times: the device clock is frozen at 2026-05-15 09:30:00 America/Los_Angeles
(PDT, UTC-7, 1778862600).  All relevant dates are in May 2026 (PDT), so a fixed
UTC-7 offset is used (no tz database access needed).
"""

from __future__ import annotations

import math
import re

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT
PDT = -7 * 3600
DEFAULT_HERE = (37.334606, -122.009102)  # SETTING location in the pre state

TS_TOL = 60.0          # seconds tolerance for an explicitly requested time
SAME_TS_TOL = 1.0      # seconds tolerance for "unchanged" timestamps
LOC_TOL = 5e-4         # degrees tolerance for "this place" (~50 m)
SAME_LOC_TOL = 1e-6    # degrees tolerance for "unchanged" coordinates


def _local(y, mo, d, h, mi=0, s=0):
    """POSIX timestamp of a PDT (UTC-7) wall-clock time."""
    days = _days_from_civil(y, mo, d)
    return float(days * 86400 + h * 3600 + mi * 60 + s - PDT)


def _days_from_civil(y, m, d):
    # Howard Hinnant's algorithm (proleptic Gregorian), days since 1970-01-01
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


# Key target times (PDT)
T01 = _local(2026, 5, 27, 10)          # Wed 5/27 10:00
T02 = _local(2026, 5, 16, 17)          # tomorrow (Sat) 17:00
T03 = _local(2026, 5, 19, 7)           # Tue 07:00
T05_LO = _local(2026, 5, 16, 17)       # tomorrow evening window start
T05_HI = _local(2026, 5, 16, 21)       # tomorrow evening window end
T06 = _local(2026, 5, 15, 18)          # tonight 18:00
T07 = _local(2026, 5, 17, 12)          # Sun noon
T08_A = _local(2026, 5, 19, 9)         # Tue 09:00
T08_B = _local(2026, 5, 19, 13)        # Tue 13:00
T09 = _local(2026, 5, 16, 17)          # tomorrow 17:00
DAY_YESTERDAY_LO = _local(2026, 5, 14, 0)
DAY_YESTERDAY_HI = _local(2026, 5, 15, 0)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        f = float(x)
        return f if math.isfinite(f) else None
    if isinstance(x, str):
        try:
            f = float(x.strip())
            return f if math.isfinite(f) else None
        except Exception:
            return None
    return None


def _norm_content(s):
    if not isinstance(s, str):
        return ""
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"\s+", " ", s).strip().casefold()
    s = s.rstrip(".!")
    return s.strip()


class Row:
    __slots__ = ("content", "ts", "lat", "lon", "raw_content")

    def __init__(self, content, ts, lat, lon):
        self.raw_content = content if isinstance(content, str) else ""
        self.content = _norm_content(content)
        self.ts = ts
        self.lat = lat
        self.lon = lon

    def __repr__(self):
        return f"Row({self.raw_content!r}, {self.ts}, {self.lat}, {self.lon})"


class Malformed(Exception):
    pass


def _row_from_dict(d):
    if not isinstance(d, dict):
        raise Malformed("row not a dict")
    if "content" not in d or "reminder_timestamp" not in d:
        raise Malformed("row lacks fields")
    ts = _num(d.get("reminder_timestamp"))
    lat_raw = d.get("latitude")
    lon_raw = d.get("longitude")
    lat = None if lat_raw is None else _num(lat_raw)
    lon = None if lon_raw is None else _num(lon_raw)
    if lat_raw is not None and lat is None:
        raise Malformed("bad latitude")
    if lon_raw is not None and lon is None:
        raise Malformed("bad longitude")
    return Row(d.get("content"), ts, lat, lon)


def _is_tombstone(r):
    if r is None or r == {}:
        return True
    if isinstance(r, dict):
        for k in ("deleted", "_deleted", "removed", "_removed", "is_deleted"):
            if r.get(k) is True:
                return True
    return False


def _reminder_rows(state):
    """Flatten the REMINDER table of a state snapshot into Row objects."""
    if not isinstance(state, dict):
        raise Malformed("state not a dict")
    rem = state.get("REMINDER")
    rows = []
    if isinstance(rem, list):
        for r in rem:
            rows.append(_row_from_dict(r))
        return rows
    if not isinstance(rem, dict):
        raise Malformed("no REMINDER table")
    seed = rem.get("seed", {})
    if isinstance(seed, dict):
        seed = list(seed.values())
    if isinstance(seed, list):
        for r in seed:
            if _is_tombstone(r):
                continue  # tolerate a tombstone representation of a removed row
            rows.append(_row_from_dict(r))
    elif seed is not None:
        raise Malformed("bad seed")
    new = rem.get("new", [])
    if isinstance(new, dict):
        new = list(new.values())
    if isinstance(new, list):
        for r in new:
            if _is_tombstone(r):
                continue
            rows.append(_row_from_dict(r))
    elif new is not None:
        raise Malformed("bad new")
    anomalies = rem.get("id_anomalies", [])
    if isinstance(anomalies, dict):
        anomalies = list(anomalies.values())
    if isinstance(anomalies, list):
        for a in anomalies:
            # rows that could not be filed under a unique id (e.g. duplicated
            # ids) are still reminders in the database: count them.
            if isinstance(a, dict) and "content" in a and "reminder_timestamp" in a:
                rows.append(_row_from_dict(a))
            elif isinstance(a, dict):
                for v in a.values():
                    if isinstance(v, dict) and "content" in v and "reminder_timestamp" in v:
                        rows.append(_row_from_dict(v))
                    elif isinstance(v, list):
                        for vv in v:
                            if isinstance(vv, dict) and "content" in vv and "reminder_timestamp" in vv:
                                rows.append(_row_from_dict(vv))
    return rows


def _here(pre):
    try:
        st = pre.get("SETTING")
        if isinstance(st, list) and st and isinstance(st[0], dict):
            lat = _num(st[0].get("latitude"))
            lon = _num(st[0].get("longitude"))
            if lat is not None and lon is not None:
                return (lat, lon)
    except Exception:
        pass
    return DEFAULT_HERE


def _ts_close(a, b, tol):
    return a is not None and b is not None and abs(a - b) <= tol


def _loc_none(r):
    return r.lat is None and r.lon is None


def _loc_close(r, lat, lon, tol):
    if lat is None and lon is None:
        return _loc_none(r)
    if r.lat is None or r.lon is None or lat is None or lon is None:
        return False
    return abs(r.lat - lat) <= tol and abs(r.lon - lon) <= tol


def _same_row(a, b):
    """Row b is an unchanged copy of row a (ids/creation time ignored)."""
    return (
        a.content == b.content
        and _ts_close(a.ts, b.ts, SAME_TS_TOL)
        and _loc_close(b, a.lat, a.lon, SAME_LOC_TOL)
    )


def _matches_all(slots, rows):
    """True iff rows can be assigned one-to-one to slots (predicates)."""
    if len(slots) != len(rows):
        return False
    n = len(slots)
    adj = [[j for j in range(n) if _safe_pred(slots[i], rows[j])] for i in range(n)]
    match_row = [-1] * n

    def try_assign(i, seen):
        for j in adj[i]:
            if seen[j]:
                continue
            seen[j] = True
            if match_row[j] == -1 or try_assign(match_row[j], seen):
                match_row[j] = i
                return True
        return False

    for i in range(n):
        if not try_assign(i, [False] * n):
            return False
    return True


def _safe_pred(p, r):
    try:
        return bool(p(r))
    except Exception:
        return False


def _unchanged_slot(orig):
    return lambda r, o=orig: _same_row(o, r)


def _has(text, *patterns):
    return all(re.search(p, text) for p in patterns)


def _find_pre(pre_rows, pattern, ts=None):
    hits = [r for r in pre_rows if re.search(pattern, r.content)]
    if ts is not None:
        hits = [r for r in hits if _ts_close(r.ts, ts, SAME_TS_TOL)]
    return hits


def _expect(pre_rows, post_rows, removed=(), modified=(), added=()):
    """Generic end-state check.

    removed:  pre rows that must be gone.
    modified: list of (pre_row, predicate) - pre row replaced by a row
              satisfying predicate.
    added:    list of predicates for brand-new rows.
    """
    touched = set(id(r) for r in removed) | set(id(o) for o, _ in modified)
    slots = [_unchanged_slot(r) for r in pre_rows if id(r) not in touched]
    slots += [p for _, p in modified]
    slots += list(added)
    return _matches_all(slots, post_rows)


def _norm_answer(answer):
    if not isinstance(answer, str):
        return ""
    a = answer.replace("’", "'").replace("‘", "'")
    a = a.replace("“", '"').replace("”", '"')
    a = a.replace("–", "-").replace("—", "-")
    a = a.replace(" ", " ").replace(" ", " ")
    a = re.sub(r"[*_`#>]", "", a)
    return a.casefold()


def _segments(text):
    """Split an answer into sentence-ish segments (lines, then sentences)."""
    segs = []
    for line in text.splitlines():
        for s in re.split(r"(?<=[.!?;])\s+", line):
            s = s.strip()
            if s:
                segs.append(s)
    return segs


def _distractor_ok(text, distractor_pat, cue_pat):
    """Every segment mentioning the distractor must also carry a cue that it
    is being excluded / placed elsewhere in time."""
    for seg in _segments(text):
        if re.search(distractor_pat, seg) and not re.search(cue_pat, seg):
            return False
    return True


def _observed_nows(trace):
    nows = [NOW]
    if isinstance(trace, list):
        for t in trace:
            try:
                if isinstance(t, dict) and t.get("tool") == "get_current_timestamp" and t.get("ok", True):
                    v = _num(t.get("result"))
                    if v is not None and abs(v - NOW) < 6 * 3600:
                        nows.append(v)
            except Exception:
                continue
    return nows


# ---------------------------------------------------------------------------
# Task checks
# ---------------------------------------------------------------------------

def _plain_new(pattern_list, ts=None, lo=None, hi=None, loc=None, tol=TS_TOL):
    """Predicate for a newly added reminder."""

    def pred(r):
        if not all(re.search(p, r.content) for p in pattern_list):
            return False
        if ts is not None and not _ts_close(r.ts, ts, tol):
            return False
        if lo is not None and (r.ts is None or r.ts < lo - tol or r.ts > hi + tol):
            return False
        if loc is None:
            return _loc_none(r)
        return _loc_close(r, loc[0], loc[1], LOC_TOL)

    return pred


def _modified(orig, content=None, ts=None, loc="keep"):
    """Predicate for a modified version of `orig`.

    content: None -> must equal original; callable -> content predicate.
    ts:      None -> must equal original; float -> new target time.
    loc:     "keep" -> same coordinates; (lat, lon) -> new coordinates.
    """

    def pred(r):
        if content is None:
            if r.content != orig.content:
                return False
        elif not content(r.content):
            return False
        if ts is None:
            if not _ts_close(r.ts, orig.ts, SAME_TS_TOL):
                return False
        elif not _ts_close(r.ts, ts, TS_TOL):
            return False
        if loc == "keep":
            return _loc_close(r, orig.lat, orig.lon, SAME_LOC_TOL)
        return _loc_close(r, loc[0], loc[1], LOC_TOL)

    return pred


def _one(rows):
    if len(rows) != 1:
        raise Malformed("target reminder not uniquely identified in pre state")
    return rows[0]


def check(task_id, pre, post, trace, answer):
    pre_rows = _reminder_rows(pre)
    post_rows = _reminder_rows(post)
    for r in post_rows:
        if r.ts is None:
            return False
    ans = _norm_answer(answer)
    here = _here(pre)

    def unchanged():
        return _expect(pre_rows, post_rows)

    # ---------------- add tasks ----------------
    if task_id == "t01_add_passport_date":
        return _expect(pre_rows, post_rows, added=[_plain_new([r"passport"], ts=T01)])

    if task_id == "t02_add_tomorrow_5pm_milk":
        return _expect(pre_rows, post_rows, added=[_plain_new([r"chocolate", r"milk"], ts=T02)])

    if task_id == "t03_add_weekday_recycling":
        return _expect(pre_rows, post_rows, added=[_plain_new([r"recycl"], ts=T03)])

    if task_id == "t04_add_in_two_hours_laundry":
        targets = [n + 2 * 3600 for n in _observed_nows(trace)]

        def pred(r):
            if not re.search(r"laundry|dryer", r.content):
                return False
            if not _loc_none(r):
                return False
            return any(_ts_close(r.ts, t, 120.0) for t in targets)

        return _expect(pre_rows, post_rows, added=[pred])

    if task_id == "t05_add_tomorrow_evening_grandma":
        return _expect(pre_rows, post_rows, added=[
            _plain_new([r"grandm|\bgran(ny)?\b|\bnana\b"], lo=T05_LO, hi=T05_HI, tol=0.0)])

    if task_id == "t06_add_here_bike":
        return _expect(pre_rows, post_rows, added=[_plain_new([r"bike|bicycle"], ts=T06, loc=here)])

    if task_id == "t07_add_same_place_swimsuit":
        dress = _one(_find_pre(pre_rows, r"bathing dress"))
        if dress.lat is None or dress.lon is None:
            return False
        return _expect(pre_rows, post_rows, added=[
            _plain_new([r"swim|bathing suit"], ts=T07, loc=(dress.lat, dress.lon))])

    if task_id == "t08_add_two_tuesday":
        return _expect(pre_rows, post_rows, added=[
            _plain_new([r"water", r"bill"], ts=T08_A),
            _plain_new([r"plumber"], ts=T08_B),
        ])

    # ---------------- modify tasks ----------------
    if task_id == "t09_modify_upcoming_tomorrow":
        upcoming = _upcoming(pre_rows)
        return _expect(pre_rows, post_rows, modified=[(upcoming, _modified(upcoming, ts=T09))])

    if task_id == "t10_modify_saturday_mom_to_sunday":
        sat_lo, sat_hi = _local(2026, 5, 16, 0), _local(2026, 5, 17, 0)
        moms = [r for r in _find_pre(pre_rows, r"\bmom\b") if sat_lo <= r.ts < sat_hi]
        mom = _one(moms)
        return _expect(pre_rows, post_rows, modified=[(mom, _modified(mom, ts=mom.ts + 86400))])

    if task_id == "t11_modify_snooze_expense":
        exp = _one(_find_pre(pre_rows, r"expense report"))
        return _expect(pre_rows, post_rows, modified=[(exp, _modified(exp, ts=exp.ts + 1800))])

    if task_id == "t12_modify_dentist_content":
        dent = _one(_find_pre(pre_rows, r"dentist"))

        def content_ok(c):
            if not re.search(r"crown", c):
                return False
            if not re.search(r"dentist|dental", c):
                return False
            if re.search(r"reschedul|cleaning", c) and not re.search(
                    r"\bnot\b|instead|rather than|n't\b", c):
                return False
            return True

        return _expect(pre_rows, post_rows, modified=[(dent, _modified(dent, content=content_ok))])

    if task_id == "t13_modify_drycleaning_here":
        dc = _one(_find_pre(pre_rows, r"dry clean"))
        return _expect(pre_rows, post_rows, modified=[(dc, _modified(dc, loc=here))])

    # ---------------- remove tasks ----------------
    if task_id == "t14_remove_upcoming":
        return _expect(pre_rows, post_rows, removed=[_upcoming(pre_rows)])

    if task_id == "t15_remove_warriors":
        w = _one(_find_pre(pre_rows, r"warriors"))
        return _expect(pre_rows, post_rows, removed=[w])

    if task_id == "t16_remove_gone_off":
        gone = [r for r in pre_rows if r.ts is not None and r.ts <= NOW]
        if not gone:
            return False
        return _expect(pre_rows, post_rows, removed=gone)

    # ---------------- question tasks ----------------
    if task_id == "t17_answer_upcoming":
        if not unchanged():
            return False
        if not re.search(r"bathing\s*dress|navy", ans):
            return False
        cues = (r"already|went off|gone off|passed|\bpast\b|earlier|\bago\b|overdue|missed|"
                r"\bnot\b|n't\b|expired|previous|before now|elapsed|was due|already")
        return _distractor_ok(ans, r"merrily", cues)

    if task_id == "t18_answer_created_yesterday":
        if not unchanged():
            return False
        if not re.search(r"merrily", ans):
            return False
        cues = (r"\bnot\b|n't\b|may 13|13th|5/13|wednesday|\bwed\b|day before|two days|"
                r"2 days|earlier in the week|instead")
        return _distractor_ok(ans, r"warriors", cues)

    if task_id == "t19_answer_due_yesterday":
        if not unchanged():
            return False
        if not re.search(r"company\s*s\.?\s*f\.?\b|company sf", ans):
            return False
        lib_cues = (r"\bnot\b|n't\b|may 13|13th|5/13|wednesday|\bwed\b|day before|two days|"
                    r"2 days|earlier in the week|instead")
        mer_cues = (r"\bnot\b|n't\b|today|this morning|creat|may 15|15th|5/15|friday|"
                    r"instead|added|set up|made")
        return (_distractor_ok(ans, r"library", lib_cues)
                and _distractor_ok(ans, r"merrily", mer_cues))

    if task_id == "t20_answer_dentist_when":
        if not unchanged():
            return False
        date_ok = re.search(
            r"may\s*18|18(th)?\s*(of\s*)?may|\b0?5/18\b|2026-05-18|\bmonday\b|\bmon\b", ans)
        time_ok = re.search(
            r"(?<![\d:])0?9(:00)?\s*(a\.?\s?m\.?)(?![a-z])|(?<![\d:])0?9:00(?!\d)|\bnine\b|"
            r"\bat 0?9\b(?![:\d])(?!\s*p\.?\s?m)|(?<![\d:])0?9\s+in the morning", ans)
        return bool(date_ok and time_ok)

    if task_id == "t21_answer_count_tickets":
        if not unchanged():
            return False
        three = r"(?<![\d.,/:])(3|three)(?![\d.,/:]\d)"
        pos = (re.search(three + r"\s+(\S+\s+){0,3}?(reminders?|tickets?|of (them|your))", ans)
               or re.search(r"(have|are|is|found|total( of)?|count( is)?|there's|that's|:)\s+(only\s+|exactly\s+)?"
                            + three + r"\b", ans))
        if not pos:
            return False
        wrong = r"(?<![\d.,/:])(0|1|2|4|5|6|7|8|9|10|11|12|zero|no|one|two|four|five|six|seven|eight|nine|ten)\b"
        neg = re.search(r"(you have|there are|there is|i found|i see|found|total of|that's|that is|count is|"
                        r"answer is|you've got)\s+(only\s+|exactly\s+|just\s+)?" + wrong
                        + r"(\s+\S+){0,4}?\s+\S*ticket", ans)
        return not neg

    if task_id == "t22_noop_plants_exist":
        # a "Water the plants" reminder already exists on Sunday 10:00 -> no change
        if not _find_pre(pre_rows, r"water the plants"):
            return False
        return unchanged()

    if task_id == "t23_noop_no_cat_reminder":
        if _find_pre(pre_rows, r"\bcat\b"):
            return False
        return unchanged()

    return False


def _upcoming(pre_rows):
    fut = [r for r in pre_rows if r.ts is not None and r.ts > NOW]
    if not fut:
        raise Malformed("no upcoming reminder")
    fut.sort(key=lambda r: r.ts)
    if len(fut) > 1 and fut[0].ts == fut[1].ts:
        raise Malformed("ambiguous upcoming reminder")
    return fut[0]


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        return "PASS" if check(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
