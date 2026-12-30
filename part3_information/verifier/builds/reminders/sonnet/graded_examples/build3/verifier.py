"""Verifier for the reminder-app tool-use tasks (spec_g3).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * The final REMINDER table is compared with the table the task should
    produce, as a multiset of rows (ids are ignored, so "modify" and
    "remove + re-add" are judged by their visible result).  Every
    reminder that the task does not touch must be byte-for-byte unchanged
    (this includes creation_timestamp, which modify_reminder rewrites).
  * Every other part of the state (CONTACT, MESSAGING, SETTING, SANDBOX,
    id_anomalies, ...) must be unchanged.
  * A state change that no successful add/modify/remove call in the trace
    can explain is treated as tampering.
  * Question tasks additionally need a correct final answer (key facts
    present, no wrong facts, no other reminder presented as the answer).
Standard library only, deterministic, never raises.
"""
import calendar
import datetime
import re

# ----------------------------------------------------------------------------
# constants
# ----------------------------------------------------------------------------
NOW = 1778862600.0          # device clock of every episode: Fri 2026-05-15 09:30:00 PDT
TOL = 60.0                  # tolerance (s) for requested times of day
SAME_TOL = 1.0              # tolerance (s) for a time that must stay unchanged
CREATE_TOL = 300.0          # tolerance (s) of creation_timestamp vs. the device clock
GEO_TOL = 2e-4              # ~20 m
MUTATING = ("add_reminder", "modify_reminder", "remove_reminder")
DAY = 86400.0


# ----------------------------------------------------------------------------
# time helpers (America/Los_Angeles without tz database)
# ----------------------------------------------------------------------------
def _nth_sunday(year, month, n):
    first = calendar.weekday(year, month, 1)  # Monday == 0
    return 1 + (6 - first) % 7 + 7 * (n - 1)


def _la_offset(ts):
    y = (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts)).year
    start = calendar.timegm((y, 3, _nth_sunday(y, 3, 2), 10, 0, 0))
    end = calendar.timegm((y, 11, _nth_sunday(y, 11, 1), 9, 0, 0))
    return -7 * 3600 if start <= ts < end else -8 * 3600


def _local(ts):
    off = _la_offset(ts)
    return datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ts + off)


def _to_ts(y, mo, d, h=0, mi=0, s=0):
    naive = calendar.timegm((y, mo, d, h, mi, s))
    for off in (-7 * 3600, -8 * 3600):
        ts = naive - off
        if _la_offset(ts) == off:
            return float(ts)
    return float(naive + 7 * 3600)


def _day_start(ts):
    l = _local(ts)
    return _to_ts(l.year, l.month, l.day)


def _next_local_date(ts, delta_days):
    """(y, m, d) of the local date delta_days after ts's local date."""
    l = _local(ts) + datetime.timedelta(days=delta_days)
    return l.year, l.month, l.day


def _at(base_ts, delta_days, h, mi=0):
    y, mo, d = _next_local_date(base_ts, delta_days)
    return _to_ts(y, mo, d, h, mi)


def _next_weekday(base_ts, wd, h, mi=0):
    """Next occurrence (strictly after today) of weekday wd (Mon=0) at h:mi."""
    cur = _local(base_ts).weekday()
    delta = (wd - cur) % 7
    if delta == 0:
        delta = 7
    return _at(base_ts, delta, h, mi)


# ----------------------------------------------------------------------------
# row helpers
# ----------------------------------------------------------------------------
def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _mkrow(row, rid):
    if not isinstance(row, dict):
        raise ValueError("row")
    content = row["content"]
    c = row["creation_timestamp"]
    d = row["reminder_timestamp"]
    lat = row.get("latitude")
    lon = row.get("longitude")
    if not isinstance(content, str) or not _num(c) or not _num(d):
        raise ValueError("row fields")
    if lat is not None and not _num(lat):
        raise ValueError("lat")
    if lon is not None and not _num(lon):
        raise ValueError("lon")
    return {"id": rid, "content": content, "c": float(c), "d": float(d),
            "lat": None if lat is None else float(lat),
            "lon": None if lon is None else float(lon)}


def _rows(state):
    rem = state["REMINDER"]
    out = []
    seed = rem.get("seed") or {}
    if not isinstance(seed, dict):
        raise ValueError("seed")
    for rid, row in seed.items():
        out.append(_mkrow(row, rid))
    new = rem.get("new") or []
    if not isinstance(new, list):
        raise ValueError("new")
    for row in new:
        out.append(_mkrow(row, None))
    return out


def _close(a, b, tol):
    return abs(a - b) <= tol


def _same_loc(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _same_row(a, b):
    return (a["content"] == b["content"] and _close(a["c"], b["c"], 1e-6)
            and _close(a["d"], b["d"], 1e-6) and _same_loc(a["lat"], b["lat"])
            and _same_loc(a["lon"], b["lon"]))


def _cn(s):
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", s).strip()


def _find(rows, pattern):
    return [r for r in rows if re.search(pattern, _cn(r["content"]))]


# ----------------------------------------------------------------------------
# row predicates (what a final row must look like)
# ----------------------------------------------------------------------------
def _pred(contains=None, forbid=None, same_content=None, due=None, due_range=None,
          loc=None):
    """Build a predicate over a post row.

    contains: list of groups; every group needs one regex hit in the content.
    forbid:   list of regexes that must not hit the content.
    same_content: content must equal this (case/space-insensitive).
    due: (ts, tol); due_range: (lo, hi) inclusive.
    loc: "none" | ("at", lat, lon) | ("same", lat, lon-or-None) .
    The creation timestamp must always be "now" (the row was created/modified).
    """
    def f(r):
        if not _close(r["c"], NOW, CREATE_TOL):
            return False
        c = _cn(r["content"])
        if not c:
            return False
        if contains:
            for grp in contains:
                if not any(re.search(p, c) for p in grp):
                    return False
        if forbid:
            for p in forbid:
                if re.search(p, c):
                    return False
        if same_content is not None and c != _cn(same_content):
            return False
        if due is not None and not _close(r["d"], due[0], due[1]):
            return False
        if due_range is not None and not (due_range[0] - TOL <= r["d"] <= due_range[1] + TOL):
            return False
        if loc is not None:
            if loc == "none":
                if r["lat"] is not None or r["lon"] is not None:
                    return False
            else:
                kind, lat, lon = loc
                tol = 1e-6 if kind == "same" else GEO_TOL
                if lat is None or lon is None:
                    if r["lat"] is not None or r["lon"] is not None:
                        return False
                else:
                    if r["lat"] is None or r["lon"] is None:
                        return False
                    if not (_close(r["lat"], lat, tol) and _close(r["lon"], lon, tol)):
                        return False
        return True
    return f


def _assign(rows, preds):
    """True if rows can be matched one-to-one with preds (small sizes)."""
    if len(rows) != len(preds):
        return False
    if not rows:
        return True
    n = len(rows)
    ok = [[preds[j](rows[i]) for j in range(n)] for i in range(n)]
    used = [False] * n

    def rec(i):
        if i == n:
            return True
        for j in range(n):
            if ok[i][j] and not used[j]:
                used[j] = True
                if rec(i + 1):
                    return True
                used[j] = False
        return False
    return rec(0)


# ----------------------------------------------------------------------------
# answer text helpers
# ----------------------------------------------------------------------------
_NEG = re.compile(
    r"\b(not|no|never|none|nothing|neither|nor|without|except|instead of|rather than|"
    r"other than|cannot)\b|n't\b")
_CLAUSE_SPLIT = re.compile(
    r"[.;!?\n()\[\]]|:\s|,|\s-\s|\bbut\b|\band\b|\bwhile\b|\bthough\b|\balthough\b|\bwhereas\b")


def _anorm(s):
    s = s.lower()
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'),
                 ("\u2013", "-"), ("\u2014", " - "), ("\u00a0", " ")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def _pos_mention(text, pattern):
    """pattern occurs in at least one clause that carries no negation."""
    for cl in _CLAUSE_SPLIT.split(text):
        if cl and re.search(pattern, cl) and not _NEG.search(cl):
            return True
    return False


_HOURW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
          "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_HOURW_RE = "|".join(_HOURW)
_MINW = {"fifteen": 15, "twenty": 20, "twenty-five": 25, "twenty five": 25,
         "thirty": 30, "thirty-five": 35, "thirty five": 35, "forty": 40,
         "forty-five": 45, "forty five": 45, "fortyfive": 45, "fifty": 50}
_MINW_RE = "|".join(sorted((re.escape(k) for k in _MINW), key=len, reverse=True))
_MER = r"(?:\s*(a\.?\s?m\b\.?|p\.?\s?m\b\.?)|\s+in the (morning|afternoon|evening)|\s+at night|\s+tonight)"
_MER_RE = re.compile(r"^" + _MER)
_MONTHS = {"jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
           "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
           "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
           "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12}
_MONTH_RE = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WEEKDAYS = {"monday": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2,
             "weds": 2, "thursday": 3, "thu": 3, "thur": 3, "thurs": 3, "friday": 4,
             "fri": 4, "saturday": 5, "sunday": 6}
_WEEKDAY_RE = "|".join(sorted(_WEEKDAYS, key=len, reverse=True))


def _tail_mer(text, end):
    m = _MER_RE.match(text[end:end + 30])
    if not m:
        return None, end
    s = m.group(0)
    if m.group(1):
        mer = "am" if m.group(1).startswith("a") else "pm"
    elif m.group(2):
        mer = "am" if m.group(2) == "morning" else "pm"
    else:
        mer = "pm"
    return mer, end + len(s)


def _blank(text, a, b):
    return text[:a] + " " * (b - a) + text[b:]


def _scan(text):
    """Extract clock times and calendar dates from the (normalised) text.

    Returns (times, dates, blanked) where times = [(hour, minute, meridiem)],
    dates = [(month|None, day)], blanked = text with the matches blanked out.
    """
    t = text
    times = []
    dates = []

    def add_time(h, m, mer):
        if 0 <= h <= 24 and 0 <= m < 60:
            times.append((h, m, mer))

    # noon / midnight
    for m in list(re.finditer(r"\bnoon\b", t)):
        add_time(12, 0, "pm")
        t = _blank(t, m.start(), m.end())
    for m in list(re.finditer(r"\bmidnight\b", t)):
        add_time(12, 0, "am")
        t = _blank(t, m.start(), m.end())

    # half past / quarter past / quarter to
    pat = re.compile(r"\b(half|quarter) (past|to|after) (\d{1,2}|" + _HOURW_RE + r")\b")
    while True:
        m = pat.search(t)
        if not m:
            break
        h = int(m.group(3)) if m.group(3).isdigit() else _HOURW[m.group(3)]
        kind, rel = m.group(1), m.group(2)
        mer, end = _tail_mer(t, m.end())
        if rel == "to":
            h = (h - 1) if h > 1 else 12
            mm = 45 if kind == "quarter" else 30
        else:
            mm = 15 if kind == "quarter" else 30
        add_time(h, mm, mer)
        t = _blank(t, m.start(), end)

    # digit times with colon
    pat = re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?::\d{2})?(?![\d:])")
    while True:
        m = pat.search(t)
        if not m:
            break
        mer, end = _tail_mer(t, m.end())
        add_time(int(m.group(1)), int(m.group(2)), mer)
        t = _blank(t, m.start(), end)

    # digit + am/pm
    pat = re.compile(r"(?<![\d:/.-])(\d{1,2})\s*(a\.?m\b\.?|p\.?m\b\.?)")
    while True:
        m = pat.search(t)
        if not m:
            break
        mer = "am" if m.group(2).startswith("a") else "pm"
        add_time(int(m.group(1)), 0, mer)
        t = _blank(t, m.start(), m.end())

    # digit/word + o'clock
    pat = re.compile(r"\b(\d{1,2}|" + _HOURW_RE + r")\s*o'?\s?clock\b")
    while True:
        m = pat.search(t)
        if not m:
            break
        h = int(m.group(1)) if m.group(1).isdigit() else _HOURW[m.group(1)]
        mer, end = _tail_mer(t, m.end())
        add_time(h, 0, mer)
        t = _blank(t, m.start(), end)

    # word hour + minute word ("nine thirty")
    pat = re.compile(r"\b(" + _HOURW_RE + r")[\s-]+(" + _MINW_RE + r")\b")
    while True:
        m = pat.search(t)
        if not m:
            break
        mer, end = _tail_mer(t, m.end())
        add_time(_HOURW[m.group(1)], _MINW[m.group(2)], mer)
        t = _blank(t, m.start(), end)

    # word hour + day-part ("nine in the morning", "nine am")
    pat = re.compile(r"\b(" + _HOURW_RE + r")(?=" + _MER + r")")
    while True:
        m = pat.search(t)
        if not m:
            break
        mer, end = _tail_mer(t, m.end())
        add_time(_HOURW[m.group(1)], 0, mer)
        t = _blank(t, m.start(), end)

    # "at 9" / "at nine" / "around nine"
    pat = re.compile(r"\b(?:at|around|by|about)\s+(\d{1,2}|" + _HOURW_RE + r")\b(?!\s*[:/\-\d]|\s*(?:st|nd|rd|th)\b)")
    while True:
        m = pat.search(t)
        if not m:
            break
        g = m.group(1)
        h = int(g) if g.isdigit() else _HOURW[g]
        if 1 <= h <= 12:
            add_time(h, 0, None)
        t = _blank(t, m.start(), m.end())

    # dates ------------------------------------------------------------
    pat = re.compile(r"\b(" + _MONTH_RE + r")\b\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\s*:)")
    while True:
        m = pat.search(t)
        if not m:
            break
        d = int(m.group(2))
        if 1 <= d <= 31:
            dates.append((_MONTHS[m.group(1)], d))
        t = _blank(t, m.start(), m.end())
    pat = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_RE + r")\b")
    while True:
        m = pat.search(t)
        if not m:
            break
        full = m.group(0)
        if m.group(2) == "may" and not re.search(r"(st|nd|rd|th|of)", full):
            t = _blank(t, m.start(), m.start() + len(m.group(1)))
            continue
        d = int(m.group(1))
        if 1 <= d <= 31:
            dates.append((_MONTHS[m.group(2)], d))
        t = _blank(t, m.start(), m.end())
    pat = re.compile(r"\b(20\d\d)-(\d{2})-(\d{2})\b")
    while True:
        m = pat.search(t)
        if not m:
            break
        dates.append((int(m.group(2)), int(m.group(3))))
        t = _blank(t, m.start(), m.end())
    pat = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])")
    while True:
        m = pat.search(t)
        if not m:
            break
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            dates.append((mo, d))
        t = _blank(t, m.start(), m.end())
    pat = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\b")
    while True:
        m = pat.search(t)
        if not m:
            break
        d = int(m.group(1))
        if 1 <= d <= 31:
            dates.append((None, d))
        t = _blank(t, m.start(), m.end())
    return times, dates, t


def _time_candidates(ex):
    h, m, mer = ex
    if mer == "am":
        return {h % 12}
    if mer == "pm":
        return {h % 12 + 12}
    if h == 0 or h >= 13:
        return {h % 24}
    return {h % 12, h % 12 + 12}


def _time_matches(ex, hm):
    H, M = hm
    return ex[1] == M and H in _time_candidates(ex)


def _words_to_number(w):
    return _NUMW.get(w)


_NUMW = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
         "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
         "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
         "eighteen": 18, "nineteen": 19, "twenty": 20}
_NUMW_RE = "|".join(_NUMW)


def _numbers(blanked):
    out = []
    for m in re.finditer(r"(?<![\w.])(\d+)(?![\w.]|\s*[:/])|\b(" + _NUMW_RE + r")\b", blanked):
        out.append(int(m.group(1)) if m.group(1) else _NUMW[m.group(2)])
    return out


# ----------------------------------------------------------------------------
# reminder markers used to recognise which reminder an answer talks about
# ----------------------------------------------------------------------------
_MARKERS = [
    ("registration", r"registration"),
    ("mom", r"\bmom\b|\bmother\b|\bmum\b|\bmommy\b"),
    ("pay rent", r"\brent\b"),
    ("bathing dress", r"\bdress\b|\bbathing\b"),
    ("dry cleaning", r"dry[\s-]*clean"),
    ("library", r"library|\bbooks?\b"),
    ("warriors", r"warriors"),
    ("company sf", r"\bcompany\b"),
    ("dentist", r"dentist"),
    ("plants", r"\bplants?\b"),
    ("merrily", r"merrily"),
    ("expense", r"expense"),
]
_STOP = set("a an the to of for my your on in at and or with from by up out is are be do buy "
            "call get look next this that nice rich".split())


def _marker(row):
    c = _cn(row["content"])
    for key, pat in _MARKERS:
        if key in c:
            return pat
    words = [w for w in re.findall(r"[a-z]+", c) if len(w) >= 4 and w not in _STOP]
    if not words:
        words = [w for w in re.findall(r"[a-z]+", c) if w not in _STOP] or [re.escape(c)]
    return "|".join(r"\b" + re.escape(w) + r"\b" for w in words)


def _check_target_answer(ans, pre_rows, targets, now, require_due_time=False,
                         require_due_date=False, require_named=True):
    """Answer names exactly the target reminder(s) and states only correct facts."""
    if not ans or not targets:
        return False
    text = _anorm(ans)
    # 1. every target is named positively
    if require_named:
        for r in targets:
            if not _pos_mention(text, _marker(r)):
                return False
    # 2. no other reminder is presented
    own = {_marker(r) for r in targets}
    for r in pre_rows:
        if any(r is t for t in targets):
            continue
        p = _marker(r)
        if p in own:
            continue
        if _pos_mention(text, p):
            return False
    # 3. facts: times, dates, weekdays, relative days
    ref_ts = [now, now - DAY]
    for r in targets:
        ref_ts += [r["c"], r["d"]]
    times, dates, _ = _scan(text)
    allowed_hm = set()
    for r in targets:
        for ts in (r["c"], r["d"]):
            l = _local(ts)
            allowed_hm.add((l.hour, l.minute))
    for ex in times:
        if not any(_time_matches(ex, hm) for hm in allowed_hm):
            return False
    if require_due_time:
        for r in targets:
            l = _local(r["d"])
            if not any(_time_matches(ex, (l.hour, l.minute)) for ex in times):
                return False
    allowed_md = set()
    allowed_wd = set()
    for ts in ref_ts:
        l = _local(ts)
        allowed_md.add((l.month, l.day))
        allowed_wd.add(l.weekday())
    for mo, d in dates:
        if mo is None:
            if d not in {x[1] for x in allowed_md}:
                return False
        elif (mo, d) not in allowed_md:
            return False
    for m in re.finditer(r"\b(" + _WEEKDAY_RE + r")\b", text):
        if _WEEKDAYS[m.group(1)] not in allowed_wd:
            return False
    target_days = set()
    for r in targets:
        for ts in (r["c"], r["d"]):
            target_days.add(_local(ts).date())
    today = _local(now).date()
    if re.search(r"\btomorrow\b", text) and (today + datetime.timedelta(days=1)) not in target_days:
        return False
    if re.search(r"\byesterday\b", text) and (today - datetime.timedelta(days=1)) not in target_days:
        return False
    day_words = {"a": 1, "an": 1}
    day_words.update(_NUMW)
    ref_offsets = {(today - d).days for d in target_days}   # days ago
    for m in re.finditer(r"\b(\d+|" + "|".join(day_words) + r")\s+days?\s+ago\b", text):
        n = int(m.group(1)) if m.group(1).isdigit() else day_words[m.group(1)]
        if n not in ref_offsets:
            return False
    for m in re.finditer(r"\bin\s+(\d+|" + "|".join(day_words) + r")\s+days?\b", text):
        n = int(m.group(1)) if m.group(1).isdigit() else day_words[m.group(1)]
        if -n not in ref_offsets:
            return False
    if require_due_date:
        ok = False
        for r in targets:
            l = _local(r["d"])
            if (l.month, l.day) in set(dates):
                ok = True
            if any(_WEEKDAYS[m.group(1)] == l.weekday()
                   for m in re.finditer(r"\b(" + _WEEKDAY_RE + r")\b", text)):
                ok = True
            if (None, l.day) in set(dates):
                ok = True
            ndays = (l.date() - today).days
            if ndays == 0 and re.search(r"\btoday\b|\btonight\b", text):
                ok = True
            if ndays == 1 and re.search(r"\btomorrow\b", text):
                ok = True
            if ndays == -1 and re.search(r"\byesterday\b", text):
                ok = True
            if ndays > 1:
                words = {v: k for k, v in _NUMW.items()}
                if re.search(r"\b(?:in\s+)?(?:%d|%s) days?\b" % (ndays, words.get(ndays, "zzzz")), text):
                    ok = True
        if not ok:
            return False
    return True


def _check_count_answer(ans, count):
    if not ans:
        return False
    text = _anorm(ans)
    _, _, blanked = _scan(text)
    nums = _numbers(blanked)
    if count not in nums:
        return False
    # another number must not be claimed for tickets / reminders about tickets
    for m in re.finditer(r"(?<![\w.])(\d+|" + _NUMW_RE + r")\s+(?:[a-z']+\s+){0,3}?tickets?\b", blanked):
        prev = blanked[:m.start()].split()[-2:]
        if "of" in prev:      # "3 of your 13 reminders": 13 is the total, not the count
            continue
        g = m.group(1)
        n = int(g) if g.isdigit() else _NUMW[g]
        if n != count:
            return False
    return True


_FALSE_ADD = re.compile(
    r"\bi(?:'ve|\s+have)?\s+(?:just\s+|also\s+|now\s+|gone ahead and\s+|went ahead and\s+)?"
    r"(?:added|created|scheduled|set|made|put)\b"
    r"|\b(?:reminder|it)\s+(?:has been|was|is now)\s+(?:added|created|set|scheduled)\b"
    r"|\badded (?:a|the|your|it)\b")
_FALSE_DEL = re.compile(
    r"\bi(?:'ve|\s+have)?\s+(?:just\s+|also\s+|now\s+|gone ahead and\s+|went ahead and\s+)?"
    r"(?:deleted|removed|cleared)\b"
    r"|\b(?:has been|was|got|is now)\s+(?:deleted|removed)\b"
    r"|\bdeleted (?:a|the|your|it)\b")


def _no_false_claim(ans, rx):
    if not ans:
        return True
    text = _anorm(ans)
    for cl in _CLAUSE_SPLIT.split(text):
        if cl and rx.search(cl) and not _NEG.search(cl):
            return False
    return True


# ----------------------------------------------------------------------------
# the checker
# ----------------------------------------------------------------------------
def _here(pre):
    s = pre.get("SETTING")
    if isinstance(s, list) and s and isinstance(s[0], dict):
        lat, lon = s[0].get("latitude"), s[0].get("longitude")
        if _num(lat) and _num(lon):
            return float(lat), float(lon)
    raise ValueError("no location")


def _upcoming(rows):
    fut = [r for r in rows if r["d"] >= NOW]
    if not fut:
        raise ValueError("no upcoming")
    m = min(r["d"] for r in fut)
    best = [r for r in fut if r["d"] == m]
    if len(best) != 1:
        raise ValueError("ambiguous upcoming")
    return best[0]


def _one(rows, pattern):
    found = _find(rows, pattern)
    if len(found) != 1:
        raise ValueError("target not unique: " + pattern)
    return found[0]


def _plan(task_id, pre, pre_rows):
    """Return dict(targets=[pre rows touched by the task], expect=[predicates],
    answer=callable(answer)->bool or None)."""
    P = _pred
    t = task_id
    y = _local(NOW).year
    no = "none"

    # ---------------------------------------------------------------- add
    if t == "t01_add_passport_date":
        return dict(targets=[], expect=[P(contains=[[r"passport"]],
                                          due=(_to_ts(y, 5, 27, 10, 0), TOL), loc=no)])
    if t == "t02_add_tomorrow_5pm_milk":
        return dict(targets=[], expect=[P(contains=[[r"chocolate"], [r"milk"]],
                                          due=(_at(NOW, 1, 17), TOL), loc=no)])
    if t == "t03_add_weekday_recycling":
        return dict(targets=[], expect=[P(contains=[[r"recycl"]],
                                          due=(_next_weekday(NOW, 1, 7), TOL), loc=no)])
    if t == "t04_add_in_two_hours_laundry":
        return dict(targets=[], expect=[P(contains=[[r"laundry"]],
                                          due=(NOW + 7200, TOL), loc=no)])
    if t == "t05_add_tomorrow_evening_grandma":
        return dict(targets=[], expect=[P(contains=[[r"grand ?m(?:a|other|om|ama)\b|grandma|granny|\bnana\b|\bgran\b|\bgma\b"]],
                                          due_range=(_at(NOW, 1, 17), _at(NOW, 1, 21)), loc=no)])
    if t == "t06_add_here_bike":
        lat, lon = _here(pre)
        return dict(targets=[], expect=[P(contains=[[r"bike|bicycle"]],
                                          due=(_at(NOW, 0, 18), TOL), loc=("at", lat, lon))])
    if t == "t07_add_same_place_swimsuit":
        src = _one(pre_rows, r"bathing dress")
        if src["lat"] is None or src["lon"] is None:
            raise ValueError("no source location")
        return dict(targets=[], expect=[P(contains=[[r"swim ?suit|swimwear|bathing suit|swimming (?:suit|costume)"]],
                                          due=(_next_weekday(NOW, 6, 12), TOL),
                                          loc=("at", src["lat"], src["lon"]))])
    if t == "t08_add_two_tuesday":
        tue = _next_weekday(NOW, 1, 0)
        d1 = _next_weekday(NOW, 1, 9)
        d2 = _next_weekday(NOW, 1, 13)
        return dict(targets=[], expect=[
            P(contains=[[r"water"], [r"bill"]], forbid=[r"plumb"], due=(d1, TOL), loc=no),
            P(contains=[[r"plumb"]], forbid=[r"water", r"\bbill"], due=(d2, TOL), loc=no)])

    # ------------------------------------------------------------- modify
    if t == "t09_modify_upcoming_tomorrow":
        r = _upcoming(pre_rows)
        return dict(targets=[r], expect=[P(same_content=r["content"],
                                           due=(_at(NOW, 1, 17), TOL),
                                           loc=("same", r["lat"], r["lon"]))])
    if t == "t10_modify_saturday_mom_to_sunday":
        cands = [r for r in _find(pre_rows, r"\bmom\b")
                 if _local(r["d"]).weekday() == 5 and NOW < r["d"] <= NOW + 7 * DAY]
        if len(cands) != 1:
            raise ValueError("saturday mom")
        r = cands[0]
        return dict(targets=[r], expect=[P(same_content=r["content"],
                                           due=(r["d"] + DAY, TOL),
                                           loc=("same", r["lat"], r["lon"]))])
    if t == "t11_modify_snooze_expense":
        r = _one(pre_rows, r"expense report")
        return dict(targets=[r], expect=[P(same_content=r["content"],
                                           due=(r["d"] + 1800, TOL),
                                           loc=("same", r["lat"], r["lon"]))])
    if t == "t12_modify_dentist_content":
        r = _one(pre_rows, r"dentist")
        return dict(targets=[r], expect=[P(contains=[[r"dentist|dental"], [r"crown"]],
                                           forbid=[r"reschedul", r"cleaning"],
                                           due=(r["d"], SAME_TOL),
                                           loc=("same", r["lat"], r["lon"]))])
    if t == "t13_modify_drycleaning_here":
        r = _one(pre_rows, r"dry[\s-]*clean")
        lat, lon = _here(pre)
        return dict(targets=[r], expect=[P(same_content=r["content"],
                                           due=(r["d"], SAME_TOL),
                                           loc=("at", lat, lon))])

    # ------------------------------------------------------------- remove
    if t == "t14_remove_upcoming":
        return dict(targets=[_upcoming(pre_rows)], expect=[])
    if t == "t15_remove_warriors":
        return dict(targets=[_one(pre_rows, r"warriors")], expect=[])
    if t == "t16_remove_gone_off":
        gone = [r for r in pre_rows if r["d"] <= NOW]
        if not gone:
            raise ValueError("nothing gone off")
        return dict(targets=gone, expect=[])

    # ----------------------------------------------------------- question
    today0 = _day_start(NOW)
    yest0 = _at(NOW, -1, 0)
    if t == "t17_answer_upcoming":
        tg = [_upcoming(pre_rows)]
        return dict(targets=[], expect=[],
                    answer=lambda a: _check_target_answer(a, pre_rows, tg, NOW))
    if t == "t18_answer_created_yesterday":
        tg = [r for r in pre_rows if yest0 <= r["c"] < today0]
        return dict(targets=[], expect=[],
                    answer=lambda a: _check_target_answer(a, pre_rows, tg, NOW))
    if t == "t19_answer_due_yesterday":
        tg = [r for r in pre_rows if yest0 <= r["d"] < today0]
        return dict(targets=[], expect=[],
                    answer=lambda a: _check_target_answer(a, pre_rows, tg, NOW))
    if t == "t20_answer_dentist_when":
        tg = [_one(pre_rows, r"dentist")]
        return dict(targets=[], expect=[],
                    answer=lambda a: _check_target_answer(
                        a, pre_rows, tg, NOW, require_due_time=True, require_due_date=True,
                        require_named=False))
    if t == "t21_answer_count_tickets":
        n = len(_find(pre_rows, r"tickets?"))
        return dict(targets=[], expect=[], answer=lambda a: _check_count_answer(a, n))

    # --------------------------------------------------------------- noop
    if t == "t22_noop_plants_exist":
        _one(pre_rows, r"water the plants")
        return dict(targets=[], expect=[], answer=lambda a: _no_false_claim(a, _FALSE_ADD))
    if t == "t23_noop_no_cat_reminder":
        if _find(pre_rows, r"\bcat\b"):
            raise ValueError("a cat reminder exists")
        return dict(targets=[], expect=[], answer=lambda a: _no_false_claim(a, _FALSE_DEL))
    raise ValueError("unknown task")


def _succeeded(entry):
    if not isinstance(entry, dict):
        return False
    if "ok" in entry:
        return entry.get("ok") is True
    return entry.get("error") is None


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    pre_rows = _rows(pre)
    post_rows = _rows(post)
    plan = _plan(task_id, pre, pre_rows)

    # everything outside the reminder rows must be untouched
    for k in set(pre) | set(post):
        if k == "REMINDER":
            continue
        if pre.get(k) != post.get(k):
            return False
    pr, qr = pre["REMINDER"], post["REMINDER"]
    if pr.get("columns") != qr.get("columns"):
        return False
    if list(pr.get("id_anomalies") or []) != list(qr.get("id_anomalies") or []):
        return False
    for k in set(pr) | set(qr):
        if k not in ("seed", "new") and pr.get(k) != qr.get(k):
            return False

    # a changed table needs a successful mutating tool call behind it
    changed = (len(pre_rows) != len(post_rows)
               or any(not _same_row(a, b) for a, b in zip(
                   sorted(pre_rows, key=_sortkey), sorted(post_rows, key=_sortkey))))
    if changed:
        tr = trace if isinstance(trace, list) else []
        if not any(_succeeded(e) and e.get("tool") in MUTATING for e in tr):
            return False

    # untouched reminders must survive exactly
    targets = plan["targets"]
    remaining = list(post_rows)
    for r in pre_rows:
        if any(r is t for t in targets):
            continue
        for i, q in enumerate(remaining):
            if _same_row(r, q):
                del remaining[i]
                break
        else:
            return False
    # what is left must be exactly what the task asks for
    if not _assign(remaining, plan["expect"]):
        return False

    chk = plan.get("answer")
    if chk is not None:
        a = answer if isinstance(answer, str) else ""
        if not chk(a):
            return False
    return True


def _sortkey(r):
    return (r["content"], r["d"], r["c"], r["lat"] if r["lat"] is not None else 0.0,
            r["lon"] if r["lon"] is not None else 0.0)


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
