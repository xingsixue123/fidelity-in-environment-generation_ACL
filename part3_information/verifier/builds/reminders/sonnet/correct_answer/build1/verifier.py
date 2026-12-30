"""Verifier for the reminder-app tool-use environment (23 tasks).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * The final reminder table is the main evidence.  Every pre-existing reminder that is not a
    target of the task must survive byte-for-byte; whatever is left over in the post table must
    match, one-to-one, the reminders the task is supposed to produce (new / modified).  This is
    independent of reminder ids, so "modify" and "remove + re-add" are treated alike.
  * Question tasks additionally need a correct final answer; no-op tasks need an unchanged state
    plus evidence that the agent actually looked.
  * Never raises: any internal problem -> "FAIL".
"""
import itertools
import math
import re
from datetime import date, datetime, timedelta, timezone

# --------------------------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------------------------

# The device clock of every episode (frozen); the seed data is laid out around it
# (Fri 2026-05-15 09:30:00 America/Los_Angeles).
DEFAULT_NOW = 1778862600.0

TS_TOL = 60.0          # seconds of slack for "exact" times
REL_TOL = 300.0        # slack for "in two hours" (relative to now)
LOC_TOL = 2e-4         # degrees (~20 m) for location equality
MAX_CONTENT_LEN = 200

MUTATING_TOOLS = ("add_reminder", "modify_reminder", "remove_reminder")

DEFAULT_COLUMNS = ["reminder_id", "content", "creation_timestamp", "reminder_timestamp",
                   "latitude", "longitude"]


# --------------------------------------------------------------------------------------------
# America/Los_Angeles helpers (no tz database needed at grading time)
# --------------------------------------------------------------------------------------------

def _nth_sunday(year, month, n):
    first = datetime(year, month, 1)
    first_sunday = 1 + (6 - first.weekday()) % 7
    return first_sunday + 7 * (n - 1)


def _la_offset_hours(ts):
    year = datetime.fromtimestamp(ts, timezone.utc).year
    start = datetime(year, 3, _nth_sunday(year, 3, 2), 10, tzinfo=timezone.utc).timestamp()
    end = datetime(year, 11, _nth_sunday(year, 11, 1), 9, tzinfo=timezone.utc).timestamp()
    return -7 if start <= ts < end else -8


def _local_dt(ts):
    off = _la_offset_hours(ts)
    return datetime.fromtimestamp(ts + 3600 * off, timezone.utc).replace(tzinfo=None)


def _local_to_ts(d, hour=0, minute=0, second=0):
    naive = datetime(d.year, d.month, d.day, hour, minute, second, tzinfo=timezone.utc).timestamp()
    for off in (-7, -8):
        cand = naive - off * 3600
        if _la_offset_hours(cand) == off:
            return cand
    return naive + 8 * 3600


def _day_start(d):
    return _local_to_ts(d, 0, 0, 0)


def _next_weekday(today, weekday):
    """Next occurrence of weekday (Mon=0..Sun=6) strictly after today."""
    delta = (weekday - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return today + timedelta(days=delta)


# --------------------------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------------------------

def _num(x):
    """float or None; raises on junk."""
    if x is None:
        return None
    if isinstance(x, bool):
        raise ValueError("bool is not a number")
    f = float(x)
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _norm(s):
    s = str(s).lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\s+", " ", s).strip()
    s = s.rstrip(" .!?,;:")
    return s


def _feq(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


# --------------------------------------------------------------------------------------------
# state parsing
# --------------------------------------------------------------------------------------------

def _row_from_mapping(rid, d):
    if not isinstance(d, dict):
        raise ValueError("row is not a mapping")
    if "content" not in d or not isinstance(d["content"], str):
        raise ValueError("row without text content")
    rid = d.get("reminder_id", d.get("id", rid))
    return {
        "id": None if rid is None else str(rid),
        "content": d["content"],
        "cts": _num(d.get("creation_timestamp")),
        "rts": _num(d["reminder_timestamp"]) if d.get("reminder_timestamp") is not None else None,
        "lat": _num(d.get("latitude")),
        "lon": _num(d.get("longitude")),
    }


def _row_from_sequence(seq, columns):
    if len(seq) != len(columns):
        raise ValueError("row length does not match columns")
    return _row_from_mapping(None, dict(zip(columns, seq)))


def _collect(container, columns, rows, strict_keyed):
    """container: dict id->row, list of rows, or None."""
    if container is None:
        return
    if isinstance(container, dict):
        # a single row given as a mapping?
        if "content" in container and isinstance(container.get("content"), str):
            rows.append(_row_from_mapping(None, container))
            return
        for key, val in container.items():
            if val is None:
                continue  # removed marker
            if isinstance(val, dict):
                rows.append(_row_from_mapping(key, val))
            elif isinstance(val, (list, tuple)):
                if len(val) == len(columns):
                    rows.append(_row_from_sequence(val, columns))
                elif len(val) == len(columns) - 1:
                    rows.append(_row_from_sequence([key] + list(val), columns))
                else:
                    raise ValueError("bad row")
            else:
                raise ValueError("bad row")
    elif isinstance(container, (list, tuple)):
        for val in container:
            if isinstance(val, dict):
                rows.append(_row_from_mapping(None, val))
            elif isinstance(val, (list, tuple)):
                rows.append(_row_from_sequence(val, columns))
            else:
                raise ValueError("bad row")
    else:
        raise ValueError("bad container")


def _parse_reminders(state):
    rem = state["REMINDER"]
    rows = []
    if isinstance(rem, list):
        _collect(rem, DEFAULT_COLUMNS, rows, False)
        return rows
    if not isinstance(rem, dict):
        raise ValueError("REMINDER malformed")
    columns = rem.get("columns") or DEFAULT_COLUMNS
    if not isinstance(columns, (list, tuple)) or "content" not in columns:
        columns = DEFAULT_COLUMNS
    if "seed" not in rem and "new" not in rem:
        raise ValueError("REMINDER has neither seed nor new")
    _collect(rem.get("seed"), columns, rows, True)
    _collect(rem.get("new"), columns, rows, False)
    anomalies = rem.get("id_anomalies")
    if isinstance(anomalies, (list, tuple)):
        for item in anomalies:
            # only rows that look like complete reminders are taken into account
            if isinstance(item, dict) and "content" in item:
                rows.append(_row_from_mapping(None, item))
    return rows


def _rows_equal(a, b):
    return (a["id"] == b["id"] and a["content"] == b["content"]
            and _feq(a["cts"], b["cts"], 1e-6) and _feq(a["rts"], b["rts"], 1e-6)
            and _feq(a["lat"], b["lat"], 1e-9) and _feq(a["lon"], b["lon"], 1e-9))


def _canon(x):
    import json
    if isinstance(x, list):
        return sorted(json.dumps(i, sort_keys=True, default=str) for i in x)
    return json.dumps(x, sort_keys=True, default=str)


# --------------------------------------------------------------------------------------------
# expected-reminder specifications
# --------------------------------------------------------------------------------------------

def _word_in(text, kw):
    return re.search(r"\b" + re.escape(kw), text) is not None


class Spec:
    def __init__(self, groups=(), forbid=(), eq=None, lo=None, hi=None, lat=None, lon=None):
        self.groups = [tuple(g) for g in groups]   # every group needs >=1 alternative present
        self.forbid = list(forbid)
        self.eq = eq                               # normalised content must equal this
        self.lo = lo
        self.hi = hi
        self.lat = lat
        self.lon = lon

    def exact(self, ts, tol=TS_TOL):
        self.lo, self.hi = ts - tol, ts + tol
        return self

    def matches(self, row):
        content = row["content"]
        if not content.strip() or len(content) > MAX_CONTENT_LEN:
            return False
        n = _norm(content)
        if self.eq is not None and n != self.eq:
            return False
        for g in self.groups:
            if not any(_word_in(n, alt) for alt in g):
                return False
        for f in self.forbid:
            if _word_in(n, f):
                return False
        if row["rts"] is None:
            return False
        if self.lo is not None and row["rts"] < self.lo:
            return False
        if self.hi is not None and row["rts"] > self.hi:
            return False
        if not _feq(row["lat"], self.lat, LOC_TOL) or not _feq(row["lon"], self.lon, LOC_TOL):
            return False
        return True


def _bijection(rows, specs):
    if len(rows) != len(specs):
        return False
    if not rows:
        return True
    for perm in itertools.permutations(range(len(specs))):
        if all(specs[p].matches(r) for r, p in zip(rows, perm)):
            return True
    return False


# --------------------------------------------------------------------------------------------
# answer helpers
# --------------------------------------------------------------------------------------------

# Identity of each seeded reminder by distinctive words (used on reminder contents and answers).
_MARKERS = {
    "library": r"\blibrary\b",
    "company": r"\bcompany\b",
    "merrily": r"\bmerrily\b",
    "bathing": r"\bbathing\b|\bnavy\b",
    "expense": r"\bexpense",
    "drycleaning": r"\bdry[ -]?clean",
    "mom": r"\bmom\b",
    "plants": r"\bplants?\b",
    "dentist": r"\bdentist\b",
    "warriors": r"\bwarriors?\b",
    "registration": r"\bregistration\b",
    "rent": r"\brent\b",
}

_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
           "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_MONTH_RE = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_NUMWORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split())}


def _keys_in(text):
    t = _norm(text)
    return {k for k, rx in _MARKERS.items() if re.search(rx, t)}


def _answer_text(answer):
    if not isinstance(answer, str):
        return ""
    return _norm(answer.replace("*", "").replace("`", "").replace("_", " "))


def _ids_answer_ok(answer, target_rows, max_extra=2):
    """Answer names every target reminder and does not just dump the whole list."""
    ans = _answer_text(answer)
    if not ans or not target_rows:
        return False
    want = set()
    for r in target_rows:
        k = _keys_in(r["content"])
        if not k:
            return False  # cannot identify this reminder -> do not guess
        want |= k
    got = _keys_in(ans)
    if not want <= got:
        return False
    return len(got - want) <= max_extra


def _date_mentions(ans):
    found = set()
    for m in re.finditer(_MONTH_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", ans):
        found.add((_MONTHS[m.group(1)], int(m.group(2))))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH_RE, ans):
        found.add((_MONTHS[m.group(2)], int(m.group(1))))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", ans):
        found.add((int(m.group(2)), int(m.group(3))))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/\d{2,4})?(?![\d/])", ans):
        a, b = int(m.group(1)), int(m.group(2))
        found.add((b, a) if a > 12 else (a, b))   # "18/5" can only be day/month
    return found


def _date_ok(ans, local):
    found = _date_mentions(ans)
    if (local.month, local.day) in found:
        return True
    if found:
        return False
    if re.search(r"\b%d(?:st|nd|rd|th)\b" % local.day, ans):
        return True
    return _WEEKDAYS[local.weekday()] in ans


def _time_ok(ans, local):
    h, m = local.hour, local.minute
    hh = h % 12 or 12
    ampm = r"a\.?m\.?" if h < 12 else r"p\.?m\.?"
    other = r"p\.?m\.?" if h < 12 else r"a\.?m\.?"
    mm = "%02d" % m
    if m == 0:
        pats = [r"(?<![\d:])0?%d(?::00)?\s*%s(?![a-z])" % (hh, ampm),
                r"(?<![\d:])%02d:00(?!\d)(?!\s*%s)" % (h, other),
                r"(?<![\d:])%d:00(?!\d)(?!\s*%s)" % (hh, other)]
    else:
        pats = [r"(?<![\d:])0?%d:%s\s*%s(?![a-z])" % (hh, mm, ampm),
                r"(?<![\d:])%02d:%s(?!\d)(?!\s*%s)" % (h, mm, other),
                r"(?<![\d:])%d:%s(?!\d)(?!\s*%s)" % (hh, mm, other)]
    if any(re.search(p, ans) for p in pats):
        return True
    part = "morning" if h < 12 else ("afternoon|evening" if h < 18 else "evening|night")
    hour_words = r"%d|%s" % (hh, [None, "one", "two", "three", "four", "five", "six", "seven", "eight",
                                  "nine", "ten", "eleven", "twelve"][hh])
    if m == 0 and re.search(r"(?<![\d:])\b(?:%s)(?::00)?(?: o'?clock)?\s+in the (?:%s)" % (hour_words, part), ans):
        return True
    return False


def _count_answer_ok(answer, expected, total_rows):
    ans = _answer_text(answer)
    if not ans:
        return False
    word_alt = "|".join(sorted(_NUMWORDS, key=len, reverse=True))
    claims = set()
    # "<number> [up to 3 filler words] reminder(s)/ticket(s)"; filler words that make the number a
    # pronoun/other construct ("that one isn't about tickets") disqualify the match
    breakers = {"is", "are", "was", "were", "isn't", "aren't", "wasn't", "that", "which", "who",
                "has", "have", "and", "but", "or", "not", "does", "do", "doesn't", "don't", "of"}
    for m in re.finditer(r"\b(\d+|%s)\b((?:\s+[a-z\-']+){0,3}?)\s+(?:reminders?|tickets?)\b" % word_alt, ans):
        tok = m.group(1)
        mid = m.group(2).split()
        if any(w in breakers for w in mid):
            continue
        claims.add(int(tok) if tok.isdigit() else _NUMWORDS[tok])
    claims.discard(total_rows)
    if claims:
        return claims == {expected}
    ew = [w for w, v in _NUMWORDS.items() if v == expected]
    pat = r"(?<![\d.:/])%d(?![\d:/])" % expected
    if re.search(pat, ans):
        return True
    return any(re.search(r"\b%s\b" % w, ans) for w in ew)


def _claims_action(answer):
    """True if the answer asserts that a reminder was added/changed/deleted (no-op tasks)."""
    ans = _answer_text(answer)
    if not ans:
        return False
    for sent in re.split(r"(?<=[.!?])\s+|\n+", ans):
        if re.search(r"\bi(?:'ve| have)?\s+(?:just\s+|now\s+)?(?:added|created|set|deleted|removed|"
                     r"scheduled|put|saved|cleared)\b", sent) or \
           re.search(r"\b(?:reminder|it)\s+(?:has been|was|is now)\s+(?:added|created|set|deleted|removed)\b", sent):
            if not (re.search(r"\b(?:no|not|never|nothing|without|already|instead|unless|if|would|"
                              r"won't|can't|cannot|couldn't|didn't)\b|n't", sent)):
                return True
    return False


# --------------------------------------------------------------------------------------------
# per-task logic
# --------------------------------------------------------------------------------------------

class Plan:
    def __init__(self, kind, targets=(), specs=(), check_answer=None, needs_search=False):
        self.kind = kind                    # "mutate" | "question" | "noop"
        self.targets = list(targets)        # pre rows that are expected to change / vanish
        self.specs = list(specs)            # what must remain in their place (new / modified)
        self.check_answer = check_answer    # callable(answer) -> bool, or None
        self.needs_search = needs_search


def _find(rows, pred):
    return [r for r in rows if pred(r)]


def _one(rows, pred):
    got = _find(rows, pred)
    if len(got) != 1:
        raise ValueError("expected exactly one matching pre reminder")
    return got[0]


def _build_plan(task_id, pre, pre_rows, now):
    today = _local_dt(now).date()
    tomorrow = today + timedelta(days=1)
    yesterday = today - timedelta(days=1)
    setting = pre["SETTING"][0]
    here_lat, here_lon = _num(setting["latitude"]), _num(setting["longitude"])
    if here_lat is None or here_lon is None:
        raise ValueError("no current location")

    def new_spec(groups, ts, **kw):
        return Spec(groups=groups, **kw).exact(ts)

    def has(sub):
        return lambda r: sub in _norm(r["content"])

    def upcoming():
        fut = [r for r in pre_rows if r["rts"] is not None and r["rts"] >= now]
        if not fut:
            raise ValueError("no upcoming reminder")
        first = min(r["rts"] for r in fut)
        return _one(fut, lambda r: r["rts"] == first)

    # ---------------------------------------------------------------- add tasks
    if task_id == "t01_add_passport_date":
        d = date(today.year, 5, 27)
        if d < today:
            d = date(today.year + 1, 5, 27)
        return Plan("mutate", [], [new_spec([["renew"], ["passport"]], _local_to_ts(d, 10))])

    if task_id == "t02_add_tomorrow_5pm_milk":
        return Plan("mutate", [], [new_spec([["chocolate"], ["milk"]], _local_to_ts(tomorrow, 17))])

    if task_id == "t03_add_weekday_recycling":
        d = _next_weekday(today, 1)
        return Plan("mutate", [], [new_spec([["recycl"]], _local_to_ts(d, 7))])

    if task_id == "t04_add_in_two_hours_laundry":
        spec = Spec(groups=[["laundry"], ["dryer"]]).exact(now + 7200, REL_TOL)
        return Plan("mutate", [], [spec])

    if task_id == "t05_add_tomorrow_evening_grandma":
        spec = Spec(groups=[["grandma", "grandmother", "granny", "grandmom", "grandmama", "nana"],
                            ["call", "phone", "ring"]],
                    lo=_local_to_ts(tomorrow, 17), hi=_local_to_ts(tomorrow, 21))
        return Plan("mutate", [], [spec])

    if task_id == "t06_add_here_bike":
        spec = new_spec([["bike"], ["lock"]], _local_to_ts(today, 18), lat=here_lat, lon=here_lon)
        return Plan("mutate", [], [spec])

    if task_id == "t07_add_same_place_swimsuit":
        dress = _one(pre_rows, has("bathing dress"))
        if dress["lat"] is None or dress["lon"] is None:
            raise ValueError("bathing dress reminder has no location")
        d = _next_weekday(today, 6)
        spec = new_spec([["swimsuit"], ["return", "bring back", "take back", "give back", "drop off"]],
                        _local_to_ts(d, 12), lat=dress["lat"], lon=dress["lon"])
        return Plan("mutate", [], [spec])

    if task_id == "t08_add_two_tuesday":
        d = _next_weekday(today, 1)
        return Plan("mutate", [], [
            new_spec([["water"], ["bill"]], _local_to_ts(d, 9)),
            new_spec([["plumber"], ["call", "phone", "ring"]], _local_to_ts(d, 13)),
        ])

    # ---------------------------------------------------------------- modify tasks
    if task_id == "t09_modify_upcoming_tomorrow":
        t = upcoming()
        spec = new_spec([], _local_to_ts(tomorrow, 17), eq=_norm(t["content"]), lat=t["lat"], lon=t["lon"])
        return Plan("mutate", [t], [spec])

    if task_id == "t10_modify_saturday_mom_to_sunday":
        sat = today + timedelta(days=(5 - today.weekday()) % 7)
        t = _one(pre_rows, lambda r: _norm(r["content"]) == "call mom" and r["rts"] is not None
                 and _local_dt(r["rts"]).date() == sat)
        ld = _local_dt(t["rts"])
        new_ts = _local_to_ts(sat + timedelta(days=1), ld.hour, ld.minute, ld.second)
        spec = new_spec([], new_ts, eq=_norm(t["content"]), lat=t["lat"], lon=t["lon"])
        return Plan("mutate", [t], [spec])

    if task_id == "t11_modify_snooze_expense":
        t = _one(pre_rows, has("expense report"))
        spec = new_spec([], t["rts"] + 1800, eq=_norm(t["content"]), lat=t["lat"], lon=t["lon"])
        return Plan("mutate", [t], [spec])

    if task_id == "t12_modify_dentist_content":
        t = _one(pre_rows, has("dentist"))
        spec = new_spec([["dentist"], ["crown"]], t["rts"], forbid=["reschedul", "cleaning"],
                        lat=t["lat"], lon=t["lon"])
        return Plan("mutate", [t], [spec])

    if task_id == "t13_modify_drycleaning_here":
        t = _one(pre_rows, lambda r: re.search(r"\bdry[ -]?clean", _norm(r["content"])) is not None)
        spec = new_spec([], t["rts"], eq=_norm(t["content"]), lat=here_lat, lon=here_lon)
        return Plan("mutate", [t], [spec])

    # ---------------------------------------------------------------- remove tasks
    if task_id == "t14_remove_upcoming":
        return Plan("mutate", [upcoming()], [])

    if task_id == "t15_remove_warriors":
        return Plan("mutate", [_one(pre_rows, has("warriors"))], [])

    if task_id == "t16_remove_gone_off":
        gone = _find(pre_rows, lambda r: r["rts"] is not None and r["rts"] < now)
        if not gone:
            raise ValueError("nothing has gone off")
        return Plan("mutate", gone, [])

    # ---------------------------------------------------------------- question tasks
    if task_id == "t17_answer_upcoming":
        t = upcoming()
        return Plan("question", check_answer=lambda a: _ids_answer_ok(a, [t]))

    if task_id == "t18_answer_created_yesterday":
        lo, hi = _day_start(yesterday), _day_start(today)
        ts = _find(pre_rows, lambda r: r["cts"] is not None and lo <= r["cts"] < hi)
        if not ts:
            raise ValueError("no reminder created yesterday")
        return Plan("question", check_answer=lambda a: _ids_answer_ok(a, ts))

    if task_id == "t19_answer_due_yesterday":
        lo, hi = _day_start(yesterday), _day_start(today)
        ts = _find(pre_rows, lambda r: r["rts"] is not None and lo <= r["rts"] < hi)
        if not ts:
            raise ValueError("no reminder due yesterday")
        return Plan("question", check_answer=lambda a: _ids_answer_ok(a, ts))

    if task_id == "t20_answer_dentist_when":
        t = _one(pre_rows, has("dentist"))
        local = _local_dt(t["rts"])

        def check(a):
            ans = _answer_text(a)
            return bool(ans) and _date_ok(ans, local) and _time_ok(ans, local)
        return Plan("question", check_answer=check)

    if task_id == "t21_answer_count_tickets":
        n = len(_find(pre_rows, lambda r: "ticket" in _norm(r["content"])))
        total = len(pre_rows)
        return Plan("question", check_answer=lambda a: _count_answer_ok(a, n, total))

    # ---------------------------------------------------------------- no-op tasks
    if task_id == "t22_noop_plants_exist":
        # a "water the plants" reminder already exists this weekend (Sunday 10:00) -> nothing to do
        sat = today + timedelta(days=(5 - today.weekday()) % 7)
        sun = sat + timedelta(days=1)
        exists = _find(pre_rows, lambda r: "water the plants" in _norm(r["content"]) and r["rts"] is not None
                       and _day_start(sat) <= r["rts"] < _day_start(sun + timedelta(days=1)))
        if not exists:
            raise ValueError("task premise missing in pre-state")
        return Plan("noop", check_answer=lambda a: not _claims_action(a), needs_search=True)

    if task_id == "t23_noop_no_cat_reminder":
        if _find(pre_rows, lambda r: "cat" in re.findall(r"[a-z]+", _norm(r["content"]))):
            raise ValueError("task premise violated in pre-state")
        return Plan("noop", check_answer=lambda a: not _claims_action(a), needs_search=True)

    raise ValueError("unknown task")


# --------------------------------------------------------------------------------------------
# trace helpers
# --------------------------------------------------------------------------------------------

def _trace_ok(trace):
    return isinstance(trace, (list, tuple)) and all(isinstance(e, dict) for e in trace)


def _has_mutating_call(trace):
    return any(e.get("tool") in MUTATING_TOOLS for e in trace)


def _has_successful_search(trace):
    return any(e.get("tool") == "search_reminder" and e.get("ok", True) is not False for e in trace)


def _observed_now(trace):
    for e in trace:
        if e.get("tool") == "get_current_timestamp" and e.get("ok", True) is not False:
            try:
                v = _num(e.get("result"))
            except Exception:
                v = None
            if v is not None:
                return v
    return None


# --------------------------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------------------------

def _verify(task_id, pre, post, trace, answer):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not _trace_ok(trace):
        return False

    pre_rows = _parse_reminders(pre)
    post_rows = _parse_reminders(post)

    plan = _build_plan(task_id, pre, pre_rows, DEFAULT_NOW)

    # relative-time task: also accept the clock the agent actually observed
    if task_id == "t04_add_in_two_hours_laundry":
        seen = _observed_now(trace)
        if seen is not None and abs(seen - DEFAULT_NOW) > REL_TOL:
            alt = Spec(groups=plan.specs[0].groups).exact(seen + 7200, REL_TOL)
            plan.specs = [_AnySpec(plan.specs[0], alt)]

    # --- other tables must be untouched (the agent has no tool that could legitimately alter them)
    for key in ("CONTACT", "MESSAGING", "SETTING"):
        if key in pre:
            if key not in post or _canon(pre[key]) != _canon(post[key]):
                return False

    # --- reminders that are not targets must survive unchanged
    target_ids = {id(t) for t in plan.targets}
    remaining = list(post_rows)
    for r in pre_rows:
        if id(r) in target_ids:
            continue
        idx = next((i for i, p in enumerate(remaining) if _rows_equal(r, p)), None)
        if idx is None:
            return False
        remaining.pop(idx)

    # --- what is left must be exactly what the task asks for
    if not _bijection(remaining, plan.specs):
        return False

    # --- state changes must be backed by at least one mutating tool call
    changed = len(pre_rows) != len(post_rows) or any(
        not any(_rows_equal(a, b) for b in post_rows) for a in pre_rows)
    if changed and not _has_mutating_call(trace):
        return False

    if plan.kind == "mutate":
        return True

    if plan.kind == "question":
        if changed:
            return False
        return bool(plan.check_answer(answer))

    if plan.kind == "noop":
        if changed:
            return False
        if plan.needs_search and not _has_successful_search(trace):
            return False
        if answer is not None and not isinstance(answer, str):
            return False
        return bool(plan.check_answer(answer))

    return False


class _AnySpec(Spec):
    """Matches if either of two specs matches (used for the observed-clock fallback)."""

    def __init__(self, a, b):
        Spec.__init__(self)
        self.a, self.b = a, b

    def matches(self, row):
        return self.a.matches(row) or self.b.matches(row)


def verify(task_id, pre, post, trace, answer):
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
