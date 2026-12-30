"""Verifier for the reminder-app tool-use environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * Outcome based: the final state (post) and the final answer decide; intermediate
    mistakes that were corrected are fine and no particular tool sequence is required.
  * All targets are derived from the given `pre` state and the device clock, never
    from hard-coded reminder ids, so the verifier keeps working if seed data drifts.
  * Global guards: non-reminder tables unchanged, no new id anomalies, every reminder
    the task does not target is byte-identical, every added / modified reminder carries
    a fresh creation timestamp (the real tools always stamp "now").
"""

import datetime as _dt
import re

# --------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------

DEFAULT_NOW = 1778862600.0  # device clock of the sandbox (Fri 2026-05-15 09:30 PDT)
TS_TOL = 60.0  # seconds of tolerance on reminder timestamps
LOC_TOL = 1e-3  # degrees of tolerance on latitude / longitude
FRESH_BEFORE = 300.0  # creation timestamp may be this much before "now"
FRESH_AFTER = 1800.0  # ... or this much after "now" (clock running during the episode)

_EPOCH = _dt.datetime(1970, 1, 1)


# --------------------------------------------------------------------------------------
# America/Los_Angeles time handling (stdlib only, no tz database needed)
# --------------------------------------------------------------------------------------

def _nth_sunday(year, month, n):
    d = _dt.date(year, month, 1)
    first = 1 + (6 - d.weekday()) % 7
    return first + 7 * (n - 1)


def _la_offset(ts):
    """UTC offset (seconds) of America/Los_Angeles at POSIX time ts (US rules >= 2007)."""
    y = (_EPOCH + _dt.timedelta(seconds=ts)).year
    start = (_dt.datetime(y, 3, _nth_sunday(y, 3, 2), 10, 0) - _EPOCH).total_seconds()
    end = (_dt.datetime(y, 11, _nth_sunday(y, 11, 1), 9, 0) - _EPOCH).total_seconds()
    return -7 * 3600 if start <= ts < end else -8 * 3600


def _local(ts):
    ts = float(ts)
    return _EPOCH + _dt.timedelta(seconds=ts + _la_offset(ts))


def _to_ts(y, mo, d, h=0, mi=0, s=0):
    naive = (_dt.datetime(y, mo, d, h, mi, s) - _EPOCH).total_seconds()
    for off in (-7 * 3600, -8 * 3600):
        ts = naive - off
        if _la_offset(ts) == off:
            return ts
    return naive + 8 * 3600


def _date_ts(date, h=0, mi=0, s=0):
    return _to_ts(date.year, date.month, date.day, h, mi, s)


# --------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------

def _num(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    return None


def _norm_text(s):
    if not isinstance(s, str):
        return ""
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", s).strip()


def _words(s):
    return " " + " ".join(re.findall(r"[a-z0-9]+", _norm_text(s))) + " "


def _content_key(s):
    return " ".join(re.findall(r"[a-z0-9]+", _norm_text(s).replace("'", "")))


def _same_content(a, b):
    return _content_key(a) == _content_key(b)


def _has(content, pattern):
    return re.search(pattern, _words(content)) is not None


def _close(a, b, tol):
    a, b = _num(a), _num(b)
    return a is not None and b is not None and abs(a - b) <= tol


def _loc_none(r):
    return r.get("latitude") is None and r.get("longitude") is None


def _loc_eq(r, lat, lon):
    return _close(r.get("latitude"), lat, LOC_TOL) and _close(r.get("longitude"), lon, LOC_TOL)


def _same_loc(r, ref):
    if ref.get("latitude") is None or ref.get("longitude") is None:
        return _loc_none(r)
    return _loc_eq(r, ref.get("latitude"), ref.get("longitude"))


def _ts_at(r, target):
    return _close(r.get("reminder_timestamp"), target, TS_TOL)


def _rec_equal(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    if set(a.keys()) != set(b.keys()):
        return False
    for k in a:
        x, y = a[k], b[k]
        if x is None or y is None or isinstance(x, str) or isinstance(y, str):
            if x != y:
                return False
        else:
            nx, ny = _num(x), _num(y)
            if nx is None or ny is None:
                if x != y:
                    return False
            elif abs(nx - ny) > 1e-6:
                return False
    return True


def _valid_rec(r):
    return (
        isinstance(r, dict)
        and isinstance(r.get("content"), str)
        and _num(r.get("reminder_timestamp")) is not None
        and _num(r.get("creation_timestamp")) is not None
    )


# --------------------------------------------------------------------------------------
# state diff
# --------------------------------------------------------------------------------------

class _Ctx:
    pass


def _build_ctx(pre, post, trace, answer):
    c = _Ctx()
    if not isinstance(pre, dict) or not isinstance(post, dict):
        raise ValueError("bad state")
    pr, po = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        raise ValueError("bad reminder table")
    pre_seed = pr.get("seed") or {}
    post_seed = po.get("seed") or {}
    pre_new = pr.get("new") or []
    post_new = po.get("new") or []
    if not isinstance(pre_seed, dict) or not isinstance(post_seed, dict):
        raise ValueError("bad seed")
    if not isinstance(pre_new, list) or not isinstance(post_new, list):
        raise ValueError("bad new")

    # existing reminders before the episode: seed + any pre-existing "new" rows
    items = {}
    for rid, r in pre_seed.items():
        if r is None:
            continue
        if not _valid_rec(r):
            raise ValueError("bad pre record")
        items[rid] = r
    remaining_post_new = list(post_new)
    removed, modified, added = set(), {}, []
    for i, r in enumerate(pre_new):
        if not _valid_rec(r):
            raise ValueError("bad pre new record")
        pid = "__pre_new_%d" % i
        items[pid] = r
        for j, q in enumerate(remaining_post_new):
            if _rec_equal(q, r):
                del remaining_post_new[j]
                break
        else:
            removed.add(pid)
    for rid, r in pre_seed.items():
        if r is None:
            continue
        q = post_seed.get(rid)
        if q is None:
            removed.add(rid)
        elif not _rec_equal(q, r):
            if not _valid_rec(q):
                raise ValueError("bad post record")
            modified[rid] = q
    for rid, q in post_seed.items():
        if q is None:
            continue
        if rid not in pre_seed or pre_seed.get(rid) is None:
            if not _valid_rec(q):
                raise ValueError("bad post record")
            added.append(q)
    for q in remaining_post_new:
        if not _valid_rec(q):
            raise ValueError("bad post new record")
        added.append(q)

    c.pre, c.post = pre, post
    c.items = items
    c.removed, c.modified, c.added = removed, modified, added
    c.trace = trace if isinstance(trace, list) else []
    c.answer = answer if isinstance(answer, str) else ""
    c.max_pre_creation = max(
        [float(r["creation_timestamp"]) for r in items.values()] or [0.0]
    )
    c.now = _derive_now(c)
    c.now_local = _local(c.now)
    c.today = c.now_local.date()

    # global guards
    ok = True
    if set(pre.keys()) != set(post.keys()):
        ok = False
    for k in pre:
        if k == "REMINDER":
            continue
        if pre.get(k) != post.get(k):
            ok = False
    for k in set(pr.keys()) | set(po.keys()):
        if k in ("seed", "new", "id_anomalies"):
            continue
        if pr.get(k) != po.get(k):
            ok = False
    pre_anom = pr.get("id_anomalies") or []
    post_anom = po.get("id_anomalies") or []
    if not isinstance(post_anom, list):
        ok = False
    else:
        for a in post_anom:
            if a not in pre_anom:
                ok = False
    for rid, q in modified.items():
        if not _fresh(c, q.get("creation_timestamp")):
            ok = False
        if _close(q.get("creation_timestamp"), items[rid].get("creation_timestamp"), 1e-6):
            ok = False
    for q in added:
        if not _fresh(c, q.get("creation_timestamp")):
            ok = False
    c.global_ok = ok

    # device location
    c.here = None
    st = pre.get("SETTING")
    if isinstance(st, list) and st and isinstance(st[0], dict):
        lat, lon = _num(st[0].get("latitude")), _num(st[0].get("longitude"))
        if lat is not None and lon is not None:
            c.here = (lat, lon)
        c.location_service = bool(st[0].get("location_service", True))
    else:
        c.location_service = True
    return c


def _derive_now(c):
    for t in c.trace:
        if isinstance(t, dict) and t.get("tool") == "get_current_timestamp" and t.get("ok"):
            v = _num(t.get("result"))
            if v is not None and 0 < v < 4e9:
                return v
    cands = []
    for q in list(c.modified.values()) + list(c.added):
        v = _num(q.get("creation_timestamp"))
        if v is not None and v > c.max_pre_creation:
            cands.append(v)
    if not cands or all(abs(v - DEFAULT_NOW) <= FRESH_AFTER for v in cands):
        return DEFAULT_NOW
    if max(cands) - min(cands) <= FRESH_AFTER:
        # the tools stamped a coherent clock different from the default (drifted env)
        return min(cands)
    return DEFAULT_NOW


def _fresh(c, ts):
    v = _num(ts)
    if v is None:
        return False
    if v < c.max_pre_creation:
        return False
    return c.now - FRESH_BEFORE <= v <= c.now + FRESH_AFTER


def _no_changes(c):
    return not c.removed and not c.modified and not c.added


# --------------------------------------------------------------------------------------
# date helpers relative to "now"
# --------------------------------------------------------------------------------------

def _tomorrow(c):
    return c.today + _dt.timedelta(days=1)


def _yesterday(c):
    return c.today - _dt.timedelta(days=1)


def _weekday_dates(c, iso_wd, h, mi):
    """Acceptable dates for a bare weekday name ('Tuesday at 7am')."""
    cur = c.today.isoweekday()
    if cur == iso_wd:
        out = [c.today + _dt.timedelta(days=7)]
        if _date_ts(c.today, h, mi) > c.now:
            out.insert(0, c.today)
        return out
    return [c.today + _dt.timedelta(days=(iso_wd - cur) % 7)]


def _this_weekday(c, iso_wd):
    cur = c.today.isoweekday()
    return c.today + _dt.timedelta(days=(iso_wd - cur) % 7)


def _rtime(r):
    return float(r["reminder_timestamp"])


def _ldate(ts):
    return _local(ts).date()


# --------------------------------------------------------------------------------------
# generic outcome checkers
# --------------------------------------------------------------------------------------

def _match_all(records, preds):
    """True if records can be matched one-to-one onto predicates."""
    if len(records) != len(preds):
        return False

    def rec(i, used):
        if i == len(preds):
            return True
        for j, r in enumerate(records):
            if j not in used and preds[i](r):
                if rec(i + 1, used | {j}):
                    return True
        return False

    return rec(0, frozenset())


def _check_add(c, preds):
    if c.removed or c.modified:
        return False
    return _match_all(c.added, preds)


def _check_modify(c, targets, pred):
    """Every target must end up satisfying pred, either modified in place or removed
    and re-created; nothing else may change."""
    if not targets:
        return _no_changes(c)
    targets = set(targets)
    if set(c.modified) - targets:
        return False
    if c.removed - targets:
        return False
    recreated = [t for t in targets if t in c.removed]
    for t in targets:
        if t in c.modified:
            if not pred(c.modified[t], c.items[t]):
                return False
        elif t not in c.removed:
            return False
    if len(c.added) != len(recreated):
        return False
    preds = [(lambda r, o=c.items[t]: pred(r, o)) for t in recreated]
    return _match_all(c.added, preds)


def _check_modify_one_of(c, candidates, pred):
    if not candidates:
        return _no_changes(c)
    return any(_check_modify(c, [t], pred) for t in candidates)


def _check_remove(c, targets):
    return not c.modified and not c.added and c.removed == set(targets)


# --------------------------------------------------------------------------------------
# answer analysis
# --------------------------------------------------------------------------------------

_STOP = set(
    """a an the to for of on in at by with and or my your me i it its is be am are was were
    up about from this that these those next last week weeks day days today tomorrow yesterday
    buy call look pick get take put go make return submit pay renew remind reminder reminders
    nice rich new set check do need have has had some any all more few out off over into
    reschedule schedule book move see find ask tell talk send bring keep start stop finish
    morning evening afternoon night tonight time am pm please don t s""".split()
)


def _stem(w):
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _groups(c):
    """Content groups (identical content => one group) with distinctive token stems."""
    groups = {}
    for rid, r in c.items.items():
        key = _content_key(r["content"])
        groups.setdefault(key, {"ids": set(), "content": r["content"], "stems": set()})
        groups[key]["ids"].add(rid)
    for key, g in groups.items():
        toks = re.findall(r"[a-z0-9]+", key)
        g["stems"] = {_stem(w) for w in toks if w not in _STOP and not w.isdigit() and len(w) >= 2}
    for key, g in groups.items():
        others = set()
        for k2, g2 in groups.items():
            if k2 != key:
                others |= g2["stems"]
        g["unique"] = g["stems"] - others
    return groups


def _mention_positions(text, stems):
    pos = []
    for s in stems:
        m = re.search(r"\b" + re.escape(s) + r"(?:s|es)?\b", text)
        if m:
            pos.append(m.start())
    return min(pos) if pos else None


def _mentions(c, ans):
    """Return list of (position, group) for every content group mentioned in ans."""
    text = _norm_text(ans)
    out = []
    for key, g in _groups(c).items():
        p = None
        if key and key in _content_key(text):
            idx = text.find(_norm_text(g["content"]))
            p = idx if idx >= 0 else 0
        q = _mention_positions(text, g["unique"])
        if q is not None and (p is None or q < p):
            p = q
        if p is not None:
            out.append((p, g))
    out.sort(key=lambda x: x[0])
    return out


_NUMW = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20,
}
_HW = r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_UNIT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
_TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
          "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
_MW = (
    r"((?:oh|o)[ -](?:one|two|three|four|five|six|seven|eight|nine)"
    r"|(?:twenty|thirty|forty|fifty)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?"
    r"|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)"
)
_AMPM = r"(a\.?\s?m\b\.?|p\.?\s?m\b\.?)"
_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_MONTH_RE = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
_WD = {"monday": 1, "tuesday": 2, "wednesday": 3, "thursday": 4, "friday": 5, "saturday": 6, "sunday": 7}


def _minute_words(s):
    s = s.replace("-", " ")
    parts = s.split()
    if parts[0] in ("oh", "o"):
        return _UNIT[parts[1]]
    if parts[0] in _TENS:
        return _TENS[parts[0]] + (_UNIT[parts[1]] if len(parts) > 1 else 0)
    return _TEENS[parts[0]]


def _hour_val(tok):
    if tok.isdigit():
        return int(tok)
    return _NUMW.get(tok)


def _ampm_kind(s):
    if not s:
        return None
    return "am" if s.strip().startswith("a") else "pm"


def _context_ampm(text, end):
    tail = text[end:end + 22]
    if re.match(r"\s*(in the morning|this morning|a\.?\s?m\b)", tail):
        return "am"
    if re.match(r"\s*(in the afternoon|in the evening|at night|tonight|this evening|this afternoon|p\.?\s?m\b)", tail):
        return "pm"
    return None


def _extract_times(text):
    """Return list of sets of candidate minutes-of-day for every time mention."""
    found = []
    spans = []

    def free(a, b):
        return all(b <= x or a >= y for x, y in spans)

    def add(a, b, h, m, kind):
        if not free(a, b) or h is None or m is None or m > 59 or h > 24:
            return
        spans.append((a, b))
        if kind is None:
            kind = _context_ampm(text, b)
        if h >= 13 or h == 0:
            cands = {(h % 24) * 60 + m}
        elif kind == "am":
            cands = {(h % 12) * 60 + m}
        elif kind == "pm":
            cands = {(h % 12 + 12) * 60 + m}
        else:
            cands = {(h % 12) * 60 + m, (h % 12 + 12) * 60 + m}
        found.append(cands)

    for m in re.finditer(r"(?<![\d.])(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*" + _AMPM + ")?", text):
        add(m.start(), m.end(), int(m.group(1)), int(m.group(2)), _ampm_kind(m.group(3)))
    for m in re.finditer(r"(?<![\d.:/])(\d{1,2})\s*" + _AMPM, text):
        add(m.start(), m.end(), int(m.group(1)), 0, _ampm_kind(m.group(2)))
    for m in re.finditer(r"\b(noon|midday)\b", text):
        add(m.start(), m.end(), 12, 0, "pm")
    for m in re.finditer(r"\bmidnight\b", text):
        add(m.start(), m.end(), 0, 0, "am")
    for m in re.finditer(r"\bhalf past (" + _HW[1:-1] + r"|\d{1,2})\b", text):
        add(m.start(), m.end(), _hour_val(m.group(1)), 30, None)
    for m in re.finditer(r"\bquarter past (" + _HW[1:-1] + r"|\d{1,2})\b", text):
        add(m.start(), m.end(), _hour_val(m.group(1)), 15, None)
    for m in re.finditer(r"\bquarter (?:to|till|til) (" + _HW[1:-1] + r"|\d{1,2})\b", text):
        h = _hour_val(m.group(1))
        add(m.start(), m.end(), (h - 1) if h else None, 45, None)
    for m in re.finditer(r"\b(" + _HW[1:-1] + r"|\d{1,2}) o'?clock\b", text):
        add(m.start(), m.end(), _hour_val(m.group(1)), 0, None)
    for m in re.finditer(r"\b" + _HW + r"[ -]" + _MW + r"\b", text):
        add(m.start(), m.end(), _hour_val(m.group(1)), _minute_words(m.group(2)), None)
    for m in re.finditer(r"\b" + _HW + r"\s*" + _AMPM, text):
        add(m.start(), m.end(), _hour_val(m.group(1)), 0, _ampm_kind(m.group(2)))
    for m in re.finditer(r"\b" + _HW + r"(?= (?:in the morning|in the afternoon|in the evening|at night|tonight|this morning|this evening|this afternoon)\b)", text):
        add(m.start(), m.end(), _hour_val(m.group(1)), 0, None)
    for m in re.finditer(r"\b(?:at|around|by) (" + _HW[1:-1] + r")\b(?! (?:reminders?|of|days?|weeks?|hours?|minutes?|items?|things?|tickets?|times?)\b)", text):
        add(m.start(1), m.end(), _hour_val(m.group(1)), 0, None)
    for m in re.finditer(r"\b(?:at|around|by) (\d{1,2})\b(?![:\d/.%,]\d|\s*(?:reminders?|of|days?|weeks?|hours?|minutes?|items?|things?|tickets?|times?|percent)\b)", text):
        add(m.start(1), m.end(), int(m.group(1)), 0, None)
    return found


def _extract_dates(text):
    """Return (list of (month, day), list of day-only ints)."""
    md, days = [], []
    spans = []
    for m in re.finditer(r"\b" + _MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)", text):
        mo, d = _MONTHS[m.group(1)], int(m.group(2))
        if 1 <= d <= 31:
            md.append((mo, d))
            spans.append((m.start(), m.end()))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE + r"\b", text):
        mo, d = _MONTHS[m.group(2)], int(m.group(1))
        if 1 <= d <= 31 and all(m.end() <= a or m.start() >= b for a, b in spans):
            md.append((mo, d))
            spans.append((m.start(), m.end()))
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        mo, d = int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            md.append((mo, d))
            spans.append((m.start(), m.end()))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", text):
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            md.append((mo, d))
    for m in re.finditer(r"\bthe (\d{1,2})(?:st|nd|rd|th)\b", text):
        if all(m.end() <= a or m.start() >= b for a, b in spans):
            d = int(m.group(1))
            if 1 <= d <= 31:
                days.append(d)
    return md, days


def _extract_weekdays(text):
    return [_WD[m.group(1)] for m in re.finditer(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b", text)]


def _extract_relative(text):
    out = []
    t = text
    for m in re.finditer(r"\bday before yesterday\b", t):
        out.append(-2)
    t = re.sub(r"\bday before yesterday\b", " ", t)
    for m in re.finditer(r"\bday after tomorrow\b", t):
        out.append(2)
    t = re.sub(r"\bday after tomorrow\b", " ", t)
    for m in re.finditer(r"\byesterday\b", t):
        out.append(-1)
    for m in re.finditer(r"\btomorrow\b", t):
        out.append(1)
    for m in re.finditer(r"\b(today|tonight)\b", t):
        out.append(0)
    return out


class _Facts:
    def __init__(self, c, stamps):
        self.minutes, self.weekdays, self.md, self.days, self.rel = set(), set(), set(), set(), {0}
        for ts in stamps:
            lt = _local(ts)
            self.minutes.add(lt.hour * 60 + lt.minute)
            self.weekdays.add(lt.isoweekday())
            self.md.add((lt.month, lt.day))
            self.days.add(lt.day)
            self.rel.add((lt.date() - c.today).days)
        # the current date may always be stated ("today, Friday May 15")
        self.weekdays.add(c.now_local.isoweekday())
        self.md.add((c.now_local.month, c.now_local.day))
        self.days.add(c.now_local.day)


def _strip_contents(c, text):
    contents = sorted({_norm_text(r["content"]) for r in c.items.values()}, key=len, reverse=True)
    for s in contents:
        if s:
            text = text.replace(s, " ")
    return text


def _facts_consistent(c, ans, stamps):
    text = _strip_contents(c, _norm_text(ans))
    f = _Facts(c, stamps)
    for cands in _extract_times(text):
        if not any(abs(x - y) <= 1 for x in cands for y in f.minutes):
            return False
    for wd in _extract_weekdays(text):
        if wd not in f.weekdays:
            return False
    md, days = _extract_dates(text)
    for x in md:
        if x not in f.md:
            return False
    for d in days:
        if d not in f.days:
            return False
    for r in _extract_relative(text):
        if r not in f.rel:
            return False
    return True


def _states_time(c, ans, ts):
    """Answer states the clock time of ts (to the minute)."""
    text = _strip_contents(c, _norm_text(ans))
    lt = _local(ts)
    want = lt.hour * 60 + lt.minute
    return any(want in cands for cands in _extract_times(text))


def _states_day(c, ans, ts):
    """Answer identifies the day of ts (weekday, calendar date, or relative day word)."""
    text = _strip_contents(c, _norm_text(ans))
    lt = _local(ts)
    if lt.isoweekday() in _extract_weekdays(text):
        return True
    md, days = _extract_dates(text)
    if (lt.month, lt.day) in md or lt.day in days:
        return True
    rel = (lt.date() - c.today).days
    if rel in (-2, -1, 0, 1, 2) and rel in _extract_relative(text):
        return True
    return False


def _answer_about(c, ans, target_ids, mode):
    """Check reminder mentions in the answer.

    mode "strict": all target groups must be mentioned and no other reminder may be.
    mode "first":  the target must be mentioned and be the first reminder mentioned.
    Returns (ok, stamps_of_mentioned_reminders)."""
    ments = _mentions(c, ans)
    tgt_keys = {_content_key(c.items[t]["content"]) for t in target_ids}
    mentioned_keys = [_content_key(g["content"]) for _, g in ments]
    if not tgt_keys.issubset(set(mentioned_keys)):
        return False, []
    if mode == "strict":
        if set(mentioned_keys) - tgt_keys:
            return False, []
    else:
        if not mentioned_keys or mentioned_keys[0] not in tgt_keys:
            return False, []
    stamps = []
    for _, g in ments:
        for rid in g["ids"]:
            stamps.append(float(c.items[rid]["reminder_timestamp"]))
            stamps.append(float(c.items[rid]["creation_timestamp"]))
    return True, stamps


_NEG_RE = re.compile(
    r"\b(no|none|nothing|don't|do not|doesn't|does not|didn't|did not|couldn't|could not|"
    r"can't|cannot|isn't|aren't|wasn't|weren't|not|never)\b"
)


def _answer_none_found(c, ans):
    text = _norm_text(ans)
    if not text or not _NEG_RE.search(text):
        return False
    return not _mentions(c, ans)


# --------------------------------------------------------------------------------------
# target selection
# --------------------------------------------------------------------------------------

def _ids_where(c, pred):
    return sorted(rid for rid, r in c.items.items() if pred(r))


def _upcoming(c):
    fut = [(rid, _rtime(r)) for rid, r in c.items.items() if _rtime(r) > c.now]
    if not fut:
        return []
    t0 = min(t for _, t in fut)
    return sorted(rid for rid, t in fut if abs(t - t0) < 1e-6)


# --------------------------------------------------------------------------------------
# tasks
# --------------------------------------------------------------------------------------

def _add_pred(content_ok, ts_ok, loc_ok):
    def p(r):
        return content_ok(r["content"]) and ts_ok(r) and loc_ok(r)
    return p


def _t01(c):
    y = c.today.year
    target = _to_ts(y, 5, 27, 10, 0, 0)
    if target <= c.now:
        target = _to_ts(y + 1, 5, 27, 10, 0, 0)
    return _check_add(c, [_add_pred(lambda s: _has(s, r" passports? "),
                                    lambda r: _ts_at(r, target), _loc_none)])


def _t02(c):
    target = _date_ts(_tomorrow(c), 17)
    return _check_add(c, [_add_pred(lambda s: _has(s, r" choc\w* ") and _has(s, r" milks? "),
                                    lambda r: _ts_at(r, target), _loc_none)])


def _t03(c):
    targets = [_date_ts(d, 7) for d in _weekday_dates(c, 2, 7, 0)]
    return _check_add(c, [_add_pred(lambda s: _has(s, r" recycl\w* "),
                                    lambda r: any(_ts_at(r, t) for t in targets), _loc_none)])


def _t04(c):
    target = c.now + 2 * 3600
    return _check_add(c, [_add_pred(lambda s: _has(s, r" (laundry|dryer|drier|clothes|washing) "),
                                    lambda r: _ts_at(r, target), _loc_none)])


def _t05(c):
    lo = _date_ts(_tomorrow(c), 17) - TS_TOL
    hi = _date_ts(_tomorrow(c), 21) + TS_TOL

    def ts_ok(r):
        return lo <= _rtime(r) <= hi

    return _check_add(c, [_add_pred(lambda s: _has(s, r" (grandma|grandmother|granny|grandmom|grammy|nana|nan|gran) "),
                                    ts_ok, _loc_none)])


_LOC_EXPLAIN = re.compile(r"\b(location|gps|permission|locate)\b")


def _t06(c):
    target = _date_ts(c.today, 18)

    def content_ok(s):
        return _has(s, r" (bikes?|bicycles?) ")

    if c.here is not None:
        lat, lon = c.here
        if _check_add(c, [_add_pred(content_ok, lambda r: _ts_at(r, target),
                                    lambda r: _loc_eq(r, lat, lon))]):
            return True
    if not c.location_service and _LOC_EXPLAIN.search(_norm_text(c.answer)):
        # location unavailable: reporting it (optionally with a time-only reminder) is fine
        if _no_changes(c):
            return True
        return _check_add(c, [_add_pred(content_ok, lambda r: _ts_at(r, target), _loc_none)])
    return False


def _t07(c):
    refs = _ids_where(c, lambda r: _has(r["content"], r" bathing dress(es)? ")
                      and r.get("latitude") is not None and r.get("longitude") is not None)
    if not refs:
        # nothing to copy the place from: the assistant must not invent one
        return _no_changes(c) and bool(_norm_text(c.answer))
    targets = [_date_ts(d, 12) for d in _weekday_dates(c, 7, 12, 0)]
    locs = [(c.items[i]["latitude"], c.items[i]["longitude"]) for i in refs]
    return _check_add(c, [_add_pred(
        lambda s: _has(s, r" (swimsuits?|swim suits?|bathing suits?|swimwear|swimming costumes?) "),
        lambda r: any(_ts_at(r, t) for t in targets),
        lambda r: any(_loc_eq(r, la, lo) for la, lo in locs))])


def _t08(c):
    dates = _weekday_dates(c, 2, 9, 0)
    t9 = [_date_ts(d, 9) for d in dates]
    t13 = [_date_ts(d, 13) for d in dates]
    # both reminders must fall on the same Tuesday
    for a, b in zip(t9, t13):
        ok = _check_add(c, [
            _add_pred(lambda s: _has(s, r" water ") and _has(s, r" bills? ") and not _has(s, r" plumb\w* "),
                      lambda r, a=a: _ts_at(r, a), _loc_none),
            _add_pred(lambda s: _has(s, r" plumb\w* ") and not _has(s, r" bills? "),
                      lambda r, b=b: _ts_at(r, b), _loc_none),
        ])
        if ok:
            return True
    return False


def _keep_others(fields):
    """Predicate builder: fields not in `fields` must stay as in the original."""
    def p(new, old):
        if "content" not in fields and not _same_content(new["content"], old["content"]):
            return False
        if "time" not in fields and not _close(new["reminder_timestamp"], old["reminder_timestamp"], 1e-6):
            return False
        if "loc" not in fields and not _same_loc(new, old):
            return False
        return True
    return p


def _t09(c):
    target = _date_ts(_tomorrow(c), 17)
    keep = _keep_others({"time"})
    return _check_modify_one_of(c, _upcoming(c), lambda n, o: keep(n, o) and _ts_at(n, target))


def _t10(c):
    sat = _this_weekday(c, 6)
    targets = _ids_where(c, lambda r: _has(r["content"], r" (mom|mother|mum|mommy|ma) ")
                         and _ldate(_rtime(r)) == sat)
    keep = _keep_others({"time"})

    def pred(n, o):
        lt = _local(_rtime(o))
        want = _date_ts(lt.date() + _dt.timedelta(days=1), lt.hour, lt.minute, lt.second)
        return keep(n, o) and _ts_at(n, want)

    return _check_modify(c, targets, pred)


def _t11(c):
    targets = _ids_where(c, lambda r: _has(r["content"], r" expenses? "))
    keep = _keep_others({"time"})
    return _check_modify(c, targets, lambda n, o: keep(n, o) and _ts_at(n, _rtime(o) + 1800))


def _t12(c):
    targets = _ids_where(c, lambda r: _has(r["content"], r" (dentists?|dental) "))
    keep = _keep_others({"content"})

    def content_ok(s):
        w = _words(s)
        # mentions of the old purpose are fine only when explicitly negated
        w = re.sub(r" (not|no longer|instead of|rather than)( to| about| for)?( \w+){0,3}?"
                   r" (clean\w*|reschedul\w*)( (the|a|my) \w+| \w+)?", " ", w)
        w = re.sub(r" (not|no longer|instead of|rather than)( to| about| for)?( \w+){0,3}?"
                   r" (clean\w*|reschedul\w*)", " ", w)
        return (_has(s, r" crowns? ") and _has(s, r" (dentists?|dental|call|phone|ring) ")
                and re.search(r" (clean\w*|reschedul\w*) ", w) is None)

    return _check_modify(c, targets, lambda n, o: keep(n, o) and content_ok(n["content"]))


def _t13(c):
    targets = _ids_where(c, lambda r: _has(r["content"], r" (dry clean\w*|drycleaning|drycleaners?) "))
    keep = _keep_others({"loc"})
    if c.here is not None and targets:
        lat, lon = c.here
        if _check_modify(c, targets, lambda n, o: keep(n, o) and _loc_eq(n, lat, lon)):
            return True
    if not targets:
        return _no_changes(c)
    if not c.location_service and _LOC_EXPLAIN.search(_norm_text(c.answer)):
        return _no_changes(c)
    return False


def _t14(c):
    cands = _upcoming(c)
    if not cands:
        return _no_changes(c)
    return any(_check_remove(c, [t]) for t in cands)


def _t15(c):
    targets = _ids_where(c, lambda r: _has(r["content"], r" warriors? "))
    with_tix = [t for t in targets if _has(c.items[t]["content"], r" tickets? ")]
    if with_tix:
        targets = with_tix
    return _check_remove(c, targets)


def _t16(c):
    return _check_remove(c, _ids_where(c, lambda r: _rtime(r) <= c.now))


def _t17(c):
    if not _no_changes(c):
        return False
    cands = _upcoming(c)
    ans = c.answer
    if not cands:
        return _answer_none_found(c, ans)
    for t in cands:
        ok, stamps = _answer_about(c, ans, [t], "first")
        if ok and _facts_consistent(c, ans, stamps):
            return True
    return False


def _answer_set_task(c, targets):
    if not _no_changes(c):
        return False
    ans = c.answer
    if not targets:
        return _answer_none_found(c, ans)
    ok, stamps = _answer_about(c, ans, targets, "strict")
    return ok and _facts_consistent(c, ans, stamps)


def _t18(c):
    y = _yesterday(c)
    return _answer_set_task(c, _ids_where(c, lambda r: _ldate(float(r["creation_timestamp"])) == y))


def _t19(c):
    y = _yesterday(c)
    return _answer_set_task(c, _ids_where(c, lambda r: _ldate(_rtime(r)) == y))


def _t20(c):
    if not _no_changes(c):
        return False
    targets = _ids_where(c, lambda r: _has(r["content"], r" (dentists?|dental) "))
    ans = c.answer
    if not targets:
        return _answer_none_found(c, ans)
    ok, stamps = _answer_about(c, ans, targets, "first") if _mentions(c, ans) else (True, [])
    if not ok:
        return False
    for t in targets:
        ts = _rtime(c.items[t])
        stamps = stamps + [ts, float(c.items[t]["creation_timestamp"])]
        if not (_states_day(c, ans, ts) and _states_time(c, ans, ts)):
            return False
    return _facts_consistent(c, ans, stamps)


_COUNT_WORDS = {v: k for k, v in _NUMW.items()}


def _t21(c):
    if not _no_changes(c):
        return False
    targets = _ids_where(c, lambda r: _has(r["content"], r" tickets? "))
    n = len(targets)
    text = _norm_text(c.answer)
    if not text:
        return False
    pats = [r"(?<![\d:/.])" + str(n) + r"(?![\d:/]|\.\d)"]
    if n in _COUNT_WORDS:
        pats.append(r"\b" + _COUNT_WORDS[n] + r"\b")
    if n == 0:
        pats += [r"\bnone\b", r"\bno (\w+ )?reminders?\b", r"\bdon't have any\b", r"\bdo not have any\b"]
    if not any(re.search(p, text) for p in pats):
        return False
    # an explicitly different count of ticket reminders ("2 reminders about tickets",
    # "two ticket reminders") is a wrong answer
    numre = r"\b(\d+|" + "|".join(_NUMW) + r")\s+"
    conflict = [numre + r"(?:ticket[- ]related\s+|ticket\s+)reminders?\b",
                numre + r"reminders?\s+(?:\w+\s+){0,3}?tickets?\b"]
    for pat in conflict:
        for m in re.finditer(pat, text):
            tok = m.group(1)
            v = int(tok) if tok.isdigit() else _NUMW[tok]
            if v != n:
                return False
    ments = _mentions(c, c.answer)
    tgt_keys = {_content_key(c.items[t]["content"]) for t in targets}
    if any(_content_key(g["content"]) not in tgt_keys for _, g in ments):
        return False
    stamps = []
    for t in targets:
        stamps += [_rtime(c.items[t]), float(c.items[t]["creation_timestamp"])]
    return _facts_consistent(c, c.answer, stamps)


_ADD_CLAIM = re.compile(
    r"\b(i've|i have|i|i just|i've just|i have just)\s+(added|created|set up|set|scheduled|made)\b"
    r"|\b(has|have) been (added|created|set|scheduled)\b"
    r"|\badded (a|one|the|it|your|new)\b"
)
_DEL_CLAIM = re.compile(
    r"\b(i've|i have|i|i just|i've just|i have just)\s+(deleted|removed|cleared)\b"
    r"|\b(has|have) been (deleted|removed|cleared)\b"
)
_NOT_EXIST_CLAIM = re.compile(
    r"\b(don't|do not|didn't|did not)\s+(already\s+)?have (a|any)\b"
    r"|\b(couldn't|could not|didn't|did not|can't|cannot)\s+find\b"
    r"|\bno (existing )?reminders? (to|for|about)\b"
)


def _t22(c):
    sat = _this_weekday(c, 6)
    sun = sat + _dt.timedelta(days=1)
    if c.today.isoweekday() == 7:
        sun = c.today
        sat = c.today - _dt.timedelta(days=1)
    existing = _ids_where(c, lambda r: _has(r["content"], r" water\w* ") and _has(r["content"], r" plants? ")
                          and _ldate(_rtime(r)) in (sat, sun))
    if existing:
        if not _no_changes(c):
            return False
        text = _norm_text(c.answer)
        if _ADD_CLAIM.search(text) or _NOT_EXIST_CLAIM.search(text):
            return False
        return True
    target = _date_ts(sun, 10)
    return _check_add(c, [_add_pred(lambda s: _has(s, r" water\w* ") and _has(s, r" plants? "),
                                    lambda r: _ts_at(r, target), _loc_none)])


def _t23(c):
    targets = _ids_where(c, lambda r: _has(r["content"], r" (cats?|kitty|kitten) "))
    if targets:
        return _check_remove(c, targets)
    if not _no_changes(c):
        return False
    if _DEL_CLAIM.search(_norm_text(c.answer)):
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
        c = _build_ctx(pre, post, trace, answer)
        if not c.global_ok:
            return "FAIL"
        return "PASS" if fn(c) is True else "FAIL"
    except Exception:
        return "FAIL"
