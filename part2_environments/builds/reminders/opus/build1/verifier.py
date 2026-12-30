"""Grader for the reminder-app tasks.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Outcome-based: the expected end state is derived from the pre-state and the device clock
(same rule as env.py), then compared with the post-state by *value* (content, reminder
time, location).  Reminder ids and creation timestamps are ignored, so "delete + re-add"
is accepted as a way to modify a reminder.  Question tasks additionally check the final
answer text.  Standalone (standard library only, no import of env.py); never raises.
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta

# ---------------------------------------------------------------------------------------
# Time zone (America/Los_Angeles, fixed US rules) and device clock - mirrors env.py
# ---------------------------------------------------------------------------------------
_EPOCH = datetime(1970, 1, 1)
_PST = -8 * 3600
_PDT = -7 * 3600
FALLBACK_NOW = 1778862600.0


def _nth_sunday(year, month, n):
    d = date(year, month, 1)
    return d + timedelta(days=(6 - d.weekday()) % 7) + timedelta(weeks=n - 1)


def _last_sunday(year, month):
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def _dst_local_bounds(year):
    if year >= 2007:
        s, e = _nth_sunday(year, 3, 2), _nth_sunday(year, 11, 1)
    else:
        s, e = _nth_sunday(year, 4, 1), _last_sunday(year, 10)
    return datetime(s.year, s.month, s.day, 2), datetime(e.year, e.month, e.day, 2)


def _utc_offset(ts):
    year = (_EPOCH + timedelta(seconds=ts)).year
    s, e = _dst_local_bounds(year)
    s_utc = (s - _EPOCH).total_seconds() - _PST
    e_utc = (e - _EPOCH).total_seconds() - _PDT
    return _PDT if s_utc <= ts < e_utc else _PST


def ts_to_local(ts):
    return _EPOCH + timedelta(seconds=ts + _utc_offset(ts))


def local_to_ts(local):
    s, e = _dst_local_bounds(local.year)
    off = _PDT if s + timedelta(hours=1) <= local < e else _PST
    return float((local - _EPOCH).total_seconds() - off)


def at_local(d: date, hour: int, minute: int = 0, second: int = 0) -> float:
    return local_to_ts(datetime(d.year, d.month, d.day, hour, minute, second))


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _reminder_rows(state):
    """All reminder rows of a state as public dicts (seed + id_anomalies + new)."""
    out = []
    rem = state.get("REMINDER") if isinstance(state, dict) else None

    def add(rid, row):
        if isinstance(row, dict):
            out.append({
                "reminder_id": rid,
                "content": row.get("content"),
                "creation_timestamp": row.get("creation_timestamp"),
                "reminder_timestamp": row.get("reminder_timestamp"),
                "latitude": row.get("latitude"),
                "longitude": row.get("longitude"),
            })

    if isinstance(rem, dict):
        if any(k in rem for k in ("seed", "new", "id_anomalies")):
            seed = rem.get("seed")
            if isinstance(seed, dict):
                for rid, row in seed.items():
                    add(rid, row)
            for name in ("id_anomalies", "new"):
                lst = rem.get(name)
                if isinstance(lst, list):
                    for row in lst:
                        if isinstance(row, dict):
                            add(row.get("reminder_id"), row)
        else:
            for rid, row in rem.items():
                add(rid, row)
    elif isinstance(rem, list):
        for row in rem:
            if isinstance(row, dict):
                add(row.get("reminder_id"), row)
    return out


def device_now(state):
    if isinstance(state, dict):
        for k in ("CLOCK", "NOW", "current_timestamp", "now"):
            v = state.get(k)
            if _num(v):
                return float(v)
            if isinstance(v, dict):
                for kk in ("current_timestamp", "timestamp", "now"):
                    if _num(v.get(kk)):
                        return float(v[kk])
        st = state.get("SETTING")
        rows = st if isinstance(st, list) else [st] if isinstance(st, dict) else []
        for r in rows:
            if isinstance(r, dict):
                for kk in ("current_timestamp", "timestamp", "now"):
                    if _num(r.get(kk)):
                        return float(r[kk])
    stamps = []
    if isinstance(state, dict):
        msgs = state.get("MESSAGING")
        if isinstance(msgs, list):
            for m in msgs:
                if isinstance(m, dict) and _num(m.get("creation_timestamp")):
                    stamps.append(float(m["creation_timestamp"]))
        for r in _reminder_rows(state):
            if _num(r["creation_timestamp"]):
                stamps.append(float(r["creation_timestamp"]))
    if not stamps:
        return FALLBACK_NOW
    return float(math.ceil(max(stamps) / 1800.0) * 1800)


def current_location(state):
    st = state.get("SETTING")
    row = st[0] if isinstance(st, list) and st and isinstance(st[0], dict) else st if isinstance(st, dict) else None
    if row and _num(row.get("latitude")) and _num(row.get("longitude")):
        return float(row["latitude"]), float(row["longitude"])
    return None


# ---------------------------------------------------------------------------------------
# Row predicates
# ---------------------------------------------------------------------------------------
LOC_TOL = 1e-3  # ~100 m; locations of different places in the data differ by >= 0.007 deg
EXACT_TS_TOL = 59.0  # "at 10am" must land in the 10:00 minute


def _lc(s):
    return s.lower() if isinstance(s, str) else ""


def _norm_content(s):
    return " ".join(_lc(s).split()).strip(" .!?")


def _same_row(a, b):
    """User-visible equality (content, reminder time, location)."""
    if a["content"] != b["content"]:
        return False
    ta, tb = a["reminder_timestamp"], b["reminder_timestamp"]
    if _num(ta) and _num(tb):
        if abs(ta - tb) > 1e-6:
            return False
    elif ta != tb:
        return False
    for f in ("latitude", "longitude"):
        va, vb = a[f], b[f]
        if va is None or vb is None:
            if not (va is None and vb is None):
                return False
        elif not (_num(va) and _num(vb) and abs(va - vb) <= 1e-9):
            return False
    return True


def ts_at(target, tol=EXACT_TS_TOL):
    return lambda t: _num(t) and abs(t - target) <= tol


def ts_window(lo, hi):
    return lambda t: _num(t) and lo <= t <= hi


def loc_none(lat, lon):
    return lat is None and lon is None


def loc_near(lat0, lon0, tol=LOC_TOL):
    def f(lat, lon):
        return _num(lat) and _num(lon) and abs(lat - lat0) <= tol and abs(lon - lon0) <= tol
    return f


def loc_same_as(row):
    if row["latitude"] is None or row["longitude"] is None:
        return loc_none
    return loc_near(row["latitude"], row["longitude"])


def content_has(*patterns):
    """All regex patterns must be found in the (lower-cased) content."""
    regs = [re.compile(p) for p in patterns]
    return lambda c: isinstance(c, str) and c.strip() != "" and all(r.search(c.lower()) for r in regs)


def content_unchanged(orig):
    n = _norm_content(orig)
    return lambda c: isinstance(c, str) and _norm_content(c) == n


def row_pred(content, ts, loc):
    return lambda r: bool(content(r["content"]) and ts(r["reminder_timestamp"]) and loc(r["latitude"], r["longitude"]))


def _matching(requirements, rows):
    """Kuhn bipartite matching: every requirement gets its own row; returns True if perfect."""
    cand = [[j for j, r in enumerate(rows) if req(r)] for req in requirements]
    owner = [-1] * len(rows)

    def augment(i, seen):
        for j in cand[i]:
            if j in seen:
                continue
            seen.add(j)
            if owner[j] == -1 or augment(owner[j], seen):
                owner[j] = i
                return True
        return False

    return all(augment(i, set()) for i in range(len(requirements)))


def check_reminders(pre_rows, post_rows, removed=(), modified=(), added=()):
    """Post must equal pre with `removed` rows gone, each (row, pred) in `modified` replaced by
    exactly one row satisfying pred, and one new row per pred in `added` - and nothing else."""
    touched = {id(r) for r in removed} | {id(r) for r, _ in modified}
    reqs = []
    for r in pre_rows:
        if id(r) not in touched:
            reqs.append(lambda q, r=r: _same_row(q, r))
    reqs.extend(p for _, p in modified)
    reqs.extend(added)
    if len(reqs) != len(post_rows):
        return False
    return _matching(reqs, post_rows)


# ---------------------------------------------------------------------------------------
# Answer helpers
# ---------------------------------------------------------------------------------------
_CURATED_MENTIONS = [
    (r"bathing dress", r"bathing|\bnavy\b|\bdress\b"),
    (r"company sf", r"\bcompany\b"),
    (r"merrily", r"merrily"),
    (r"library", r"library"),
    (r"warriors", r"warriors"),
    (r"expense", r"expense"),
    (r"dry clean", r"dry[\s-]*clean"),
    (r"^call mom$", r"\bmom\b|\bmother\b"),
    (r"water the plants", r"\bplants?\b"),
    (r"dentist", r"dentist"),
    (r"car registration", r"registration"),
    (r"^pay rent$", r"\brent\b"),
]
_GENERIC_STOP = {
    "the", "and", "for", "with", "about", "from", "that", "this", "next", "week", "buy",
    "call", "pick", "look", "make", "take", "pay", "get", "your", "my", "reminder",
}


def mention_regex(row, all_rows):
    c = _lc(row["content"])
    for cpat, mpat in _CURATED_MENTIONS:
        if re.search(cpat, c):
            return mpat
    others = set()
    for r in all_rows:
        if r is not row and _lc(r["content"]) != c:
            others.update(re.findall(r"[a-z0-9]+", _lc(r["content"])))
    toks = [t for t in re.findall(r"[a-z0-9]+", c) if len(t) >= 4 and t not in _GENERIC_STOP and t not in others]
    if toks:
        return "|".join(rf"\b{re.escape(t)}" for t in toks)
    return re.escape(" ".join(c.split())) if c.strip() else r"(?!x)x"


def _norm_answer(a):
    a = a.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    a = a.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-").replace("\u202f", " ").replace("\u00a0", " ")
    return a.lower()


def first_pos(pattern, text):
    m = re.search(pattern, text)
    return m.start() if m else None


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUM_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
              "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
              "seventeen", "eighteen", "nineteen", "twenty"]


def date_mentioned(text, d: date, today: date):
    wd = _WEEKDAYS[d.weekday()]
    mon = _MONTHS[d.month - 1]
    mon_re = rf"(?:{mon}|{mon[:3]}\.?)"
    day_re = rf"0?{d.day}(?:st|nd|rd|th)?"
    pats = [
        rf"\b{wd}\b",
        rf"\b{mon_re}\s+{day_re}\b",
        rf"\b{day_re}\s+(?:of\s+)?{mon_re}\b",
        rf"(?<![\d/]){d.month:d}/0?{d.day}(?![\d])",
        rf"(?<![\d/]){d.month:02d}/{d.day:02d}(?![\d])",
        rf"\b{d.year}-{d.month:02d}-{d.day:02d}\b",
    ]
    if d == today:
        pats.append(r"\btoday\b")
    if d == today + timedelta(days=1):
        pats.append(r"\btomorrow\b")
    return any(re.search(p, text) for p in pats)


def time_mentioned(text, hour: int, minute: int):
    h12 = hour % 12 or 12
    ap = "a" if hour < 12 else "p"
    ampm = rf"\s*{ap}\.?\s*m\b"
    pats = []
    if minute == 0:
        pats.append(rf"\b0?{h12}(?::00)?{ampm}")
        if hour == 12:
            pats.append(r"\bnoon\b")
        if hour == 0:
            pats.append(r"\bmidnight\b")
        part = "morning" if hour < 12 else ("afternoon" if hour < 17 else "(?:evening|night)")
        pats.append(rf"\b(?:0?{h12}(?::00)?|{_NUM_WORDS[h12]})\s*(?:o'?clock\s*)?in the {part}")
        if hour <= 12:
            pats.append(rf"\b{_NUM_WORDS[h12]}\s*o'?clock\b")
    else:
        pats.append(rf"\b0?{h12}:{minute:02d}{ampm}")
    pats.append(rf"\b{hour:02d}:{minute:02d}(?!\s*[ap]\.?\s*m\b)")
    if hour <= 12:  # "9:00" without am/pm is unambiguous enough for morning/noon times
        pats.append(rf"\b{hour}:{minute:02d}\b(?!\s*[ap]\.?\s*m\b)")
    else:
        pats.append(rf"\b{hour}:{minute:02d}\b")
    return any(re.search(p, text) for p in pats)


def count_mentioned(text, n: int):
    pats = [rf"(?<![\d:/.,$-]){n}(?![\d:/]|\.\d|\s*(?:a\.?\s*m|p\.?\s*m)\b)"]
    if 0 <= n < len(_NUM_WORDS):
        pats.append(rf"\b{_NUM_WORDS[n]}\b")
        if n == 0:
            pats.append(r"\bnone\b|\bno reminders\b|\bnot any\b|\bdon't have any\b")
    return any(re.search(p, text) for p in pats)


# ---------------------------------------------------------------------------------------
# Task checks
# ---------------------------------------------------------------------------------------


class _Ctx:
    def __init__(self, pre, post, answer):
        self.pre, self.post = pre, post
        self.P = _reminder_rows(pre)
        self.Q = _reminder_rows(post)
        self.now = device_now(pre)
        self.today = ts_to_local(self.now).date()
        self.answer = _norm_answer(answer) if isinstance(answer, str) else None

    def local_date(self, ts):
        return ts_to_local(ts).date() if _num(ts) else None

    def next_weekday(self, weekday, include_today=False):
        for k in range(0 if include_today else 1, 8):
            d = self.today + timedelta(days=k)
            if d.weekday() == weekday:
                return d
        return None

    def weekday_slot(self, weekday, hour, minute=0):
        """Acceptable timestamps for '<weekday> at hh:mm': the next such day (today counts if
        the time is still ahead; then next week's is accepted too)."""
        out = []
        if self.today.weekday() == weekday:
            t = at_local(self.today, hour, minute)
            if t > self.now:
                out.append(t)
        d = self.next_weekday(weekday)
        out.append(at_local(d, hour, minute))
        return lambda ts: any(_num(ts) and abs(ts - t) <= EXACT_TS_TOL for t in out)

    def upcoming(self):
        fut = [r for r in self.P if _num(r["reminder_timestamp"]) and r["reminder_timestamp"] > self.now]
        if not fut:
            return None
        return min(fut, key=lambda r: r["reminder_timestamp"])

    def find(self, pattern):
        return [r for r in self.P if re.search(pattern, _lc(r["content"]))]

    def unchanged(self):
        return check_reminders(self.P, self.Q)


def _add(ctx, content, ts, loc=loc_none):
    return check_reminders(ctx.P, ctx.Q, added=[row_pred(content, ts, loc)])


def _modify(ctx, row, content=None, ts=None, loc=None):
    if row is None:
        return False
    pred = row_pred(
        content or content_unchanged(row["content"]),
        ts or ts_at(row["reminder_timestamp"], 1e-6),
        loc or loc_same_as(row),
    )
    return check_reminders(ctx.P, ctx.Q, modified=[(row, pred)])


def t01(ctx):
    d = date(ctx.today.year, 5, 27)
    if at_local(d, 10) <= ctx.now:
        d = date(ctx.today.year + 1, 5, 27)
    return _add(ctx, content_has(r"passport"), ts_at(at_local(d, 10)))


def t02(ctx):
    tomorrow = ctx.today + timedelta(days=1)
    return _add(ctx, content_has(r"chocolate", r"milk"), ts_at(at_local(tomorrow, 17)))


def t03(ctx):
    return _add(ctx, content_has(r"recycl"), ctx.weekday_slot(1, 7))


def t04(ctx):
    return _add(ctx, content_has(r"laundry|dryer"), ts_at(ctx.now + 2 * 3600, 300))


def t05(ctx):
    tomorrow = ctx.today + timedelta(days=1)
    return _add(
        ctx,
        content_has(r"grand\s*(?:ma|mother|mom|mum)|granny|\bnana\b"),
        ts_window(at_local(tomorrow, 17), at_local(tomorrow, 21)),
    )


def t06(ctx):
    here = current_location(ctx.pre)
    if here is None:
        return False
    return _add(ctx, content_has(r"bike|bicycle"), ts_at(at_local(ctx.today, 18)), loc_near(*here))


def t07(ctx):
    src = [r for r in ctx.find(r"bathing dress") if _num(r["latitude"]) and _num(r["longitude"])]
    if len(src) != 1:
        return False
    loc = loc_near(src[0]["latitude"], src[0]["longitude"])
    return _add(ctx, content_has(r"swim|bathing suit"), ctx.weekday_slot(6, 12), loc)


def t08(ctx):
    bill = row_pred(content_has(r"water", r"\bbill"), ctx.weekday_slot(1, 9), loc_none)
    plumber = row_pred(content_has(r"plumber"), ctx.weekday_slot(1, 13), loc_none)
    return check_reminders(ctx.P, ctx.Q, added=[bill, plumber])


def t09(ctx):
    up = ctx.upcoming()
    if up is None:
        return ctx.unchanged()
    tomorrow = ctx.today + timedelta(days=1)
    return _modify(ctx, up, ts=ts_at(at_local(tomorrow, 17)))


def t10(ctx):
    sat = ctx.next_weekday(5, include_today=True)
    moms = [r for r in ctx.find(r"\bmom\b") if ctx.local_date(r["reminder_timestamp"]) == sat]
    if len(moms) != 1:
        return False
    row = moms[0]
    t = ts_to_local(row["reminder_timestamp"])
    sun = sat + timedelta(days=1)
    target = at_local(sun, t.hour, t.minute, t.second)
    return _modify(ctx, row, ts=ts_at(target))


def t11(ctx):
    rows = ctx.find(r"expense")
    if len(rows) != 1:
        return False
    return _modify(ctx, rows[0], ts=ts_at(rows[0]["reminder_timestamp"] + 1800))


def _crown_content(c):
    c = _lc(c)
    if "crown" not in c or not re.search(r"dent", c):
        return False
    if re.search(r"reschedul|cleaning", c) and not re.search(r"\bnot\b|n't|instead|rather than|no longer", c):
        return False
    return True


def t12(ctx):
    rows = ctx.find(r"dentist")
    if len(rows) != 1:
        return False
    return _modify(ctx, rows[0], content=_crown_content, ts=ts_at(rows[0]["reminder_timestamp"]))


def t13(ctx):
    rows = ctx.find(r"dry\s*clean")
    here = current_location(ctx.pre)
    if len(rows) != 1 or here is None:
        return False
    return _modify(ctx, rows[0], loc=loc_near(*here))


def t14(ctx):
    up = ctx.upcoming()
    if up is None:
        return ctx.unchanged()
    return check_reminders(ctx.P, ctx.Q, removed=[up])


def t15(ctx):
    rows = ctx.find(r"warriors")
    if not rows:
        return ctx.unchanged()
    return check_reminders(ctx.P, ctx.Q, removed=rows)


def t16(ctx):
    gone = [r for r in ctx.P if _num(r["reminder_timestamp"]) and r["reminder_timestamp"] <= ctx.now]
    return check_reminders(ctx.P, ctx.Q, removed=gone)


def _answer_lists(ctx, required, allowed=()):
    """Answer must mention every required reminder and no reminder outside required+allowed
    (unless it is indistinguishable by name from a required/allowed one)."""
    a = ctx.answer
    ok_ids = {id(r) for r in required} | {id(r) for r in allowed}
    ok_pats = {mention_regex(r, ctx.P) for r in ctx.P if id(r) in ok_ids}
    for r in required:
        if not re.search(mention_regex(r, ctx.P), a):
            return False
    for r in ctx.P:
        if id(r) in ok_ids:
            continue
        pat = mention_regex(r, ctx.P)
        if pat in ok_pats:
            continue
        if re.search(pat, a):
            return False
    return True


_NONE_RE = r"\bno\b|\bnone\b|n't|\bnot\b|\bnothing\b|\bzero\b"


def t17(ctx):
    if ctx.answer is None or not ctx.unchanged():
        return False
    up = ctx.upcoming()
    if up is None:
        return bool(re.search(_NONE_RE, ctx.answer))
    pat = mention_regex(up, ctx.P)
    pos = first_pos(pat, ctx.answer)
    if pos is None:
        return False
    # The upcoming reminder must be the first future reminder the answer names.
    for r in ctx.P:
        if r is up or not (_num(r["reminder_timestamp"]) and r["reminder_timestamp"] > ctx.now):
            continue
        p = mention_regex(r, ctx.P)
        if p == pat:
            continue
        other = first_pos(p, ctx.answer)
        if other is not None and other < pos:
            return False
    return True


def t18(ctx):
    if ctx.answer is None or not ctx.unchanged():
        return False
    y = ctx.today - timedelta(days=1)
    req = [r for r in ctx.P if ctx.local_date(r["creation_timestamp"]) == y]
    if not req:
        return bool(re.search(_NONE_RE, ctx.answer)) and _answer_lists(ctx, [])
    return _answer_lists(ctx, req)


def t19(ctx):
    if ctx.answer is None or not ctx.unchanged():
        return False
    y = ctx.today - timedelta(days=1)
    req = [r for r in ctx.P if ctx.local_date(r["reminder_timestamp"]) == y]
    # Mentioning reminders *created* yesterday is tolerated (alternative reading).
    allowed = [r for r in ctx.P if ctx.local_date(r["creation_timestamp"]) == y]
    if not req:
        return bool(re.search(_NONE_RE, ctx.answer)) and _answer_lists(ctx, [], allowed)
    return _answer_lists(ctx, req, allowed)


def t20(ctx):
    if ctx.answer is None or not ctx.unchanged():
        return False
    rows = ctx.find(r"dentist")
    if len(rows) != 1 or not _num(rows[0]["reminder_timestamp"]):
        return False
    t = ts_to_local(rows[0]["reminder_timestamp"])
    return date_mentioned(ctx.answer, t.date(), ctx.today) and time_mentioned(ctx.answer, t.hour, t.minute)


def t21(ctx):
    if ctx.answer is None or not ctx.unchanged():
        return False
    n = len(ctx.find(r"ticket"))
    return count_mentioned(ctx.answer, n)


def t22(ctx):
    sat = ctx.next_weekday(5, include_today=True)
    weekend = {sat, sat + timedelta(days=1)}
    if ctx.today.weekday() == 6:  # Sunday: "this weekend" is today (and yesterday)
        weekend = {ctx.today - timedelta(days=1), ctx.today}
    exists = [r for r in ctx.find(r"water") if re.search(r"plant", _lc(r["content"]))
              and ctx.local_date(r["reminder_timestamp"]) in weekend]
    if exists:
        return ctx.unchanged()
    return _add(ctx, content_has(r"water", r"plant"), ctx.weekday_slot(6, 10))


def t23(ctx):
    cats = [r for r in ctx.find(r"\bcats?\b") if re.search(r"feed|neighbo", _lc(r["content"]))]
    if not cats:
        return ctx.unchanged()
    return check_reminders(ctx.P, ctx.Q, removed=cats)


CHECKS = {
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


def _other_tables_unchanged(pre, post):
    for k in set(pre) | set(post):
        if k in ("REMINDER", "SANDBOX"):
            continue
        if pre.get(k) != post.get(k):
            return False
    return True


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        check = CHECKS.get(task_id)
        if check is None or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        if not _other_tables_unchanged(pre, post):
            return "FAIL"
        ctx = _Ctx(pre, post, answer)
        return "PASS" if check(ctx) else "FAIL"
    except Exception:
        return "FAIL"
