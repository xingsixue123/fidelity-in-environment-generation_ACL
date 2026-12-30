"""Verifier for the reminder tool-use evaluation environment.

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Design (see DECISIONS.md for every interpretation choice):
  * Every episode: everything outside REMINDER (contacts, messages, settings,
    SANDBOX conversation-log digest) must be unchanged; REMINDER.id_anomalies
    must not gain entries.
  * Write tasks (t01-t16, t22, t23) are judged on the end state only:
    the expected writes (with the creation time the tools stamp = frozen now)
    plus an otherwise untouched frame of seed reminders and exactly the
    requested number of new rows.
  * Question tasks (t17-t21) are judged on the reply text plus "nothing
    written".
Standard library only, deterministic, no I/O, never raises.
"""

import math
import re
from datetime import date, datetime, timedelta, timezone
from itertools import permutations

NOW = 1778862600.0  # frozen device clock: Fri 2026-05-15 09:30:00 PDT
_UTC = timezone.utc

# ---------------------------------------------------------------------------
# America/Los_Angeles conversion (US DST rules), no tz database needed
# ---------------------------------------------------------------------------


def _nth_sunday(year, month, n):
    d = date(year, month, 1)
    first = 1 + (6 - d.weekday()) % 7
    return first + 7 * (n - 1)


def _pac_offset(ts):
    y = datetime.fromtimestamp(ts, _UTC).year
    start = datetime(y, 3, _nth_sunday(y, 3, 2), 10, 0, tzinfo=_UTC).timestamp()
    end = datetime(y, 11, _nth_sunday(y, 11, 1), 9, 0, tzinfo=_UTC).timestamp()
    return -7 if start <= ts < end else -8


def _to_local(ts):
    return datetime.fromtimestamp(ts + _pac_offset(ts) * 3600, _UTC).replace(tzinfo=None)


def _from_local(y, mo, d, h=0, mi=0, s=0):
    base = datetime(y, mo, d, h, mi, s, tzinfo=_UTC).timestamp()
    for off in (-7, -8):
        ts = base - off * 3600
        if _pac_offset(ts) == off:
            return ts
    return base + 7 * 3600


def _local_at(day, h, mi=0):
    return _from_local(day.year, day.month, day.day, h, mi)


NOW_DT = _to_local(NOW)
TODAY = NOW_DT.date()
TOMORROW = TODAY + timedelta(days=1)
YESTERDAY = TODAY - timedelta(days=1)


def _next_weekday(wd):
    """Next date strictly after today with weekday wd (Mon=0)."""
    delta = (wd - TODAY.weekday()) % 7
    return TODAY + timedelta(days=delta or 7)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _canon(obj):
    """Order-insensitive canonical string for deep comparisons."""
    if isinstance(obj, dict):
        items = sorted((str(k), _canon(v)) for k, v in obj.items())
        return "{" + ",".join(k + ":" + v for k, v in items) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(sorted(_canon(v) for v in obj)) + "]"
    if isinstance(obj, bool) or obj is None:
        return repr(obj)
    if isinstance(obj, (int, float)):
        return repr(float(obj))
    return repr(obj)


FIELDS = ("content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude")


def _norm_row(row, columns):
    if isinstance(row, dict):
        d = dict(row)
    elif isinstance(row, (list, tuple)):
        cols = list(columns) if isinstance(columns, (list, tuple)) else ["reminder_id"] + list(FIELDS)
        if len(row) == len(cols):
            d = dict(zip(cols, row))
        elif cols and cols[0] == "reminder_id" and len(row) == len(cols) - 1:
            d = dict(zip(cols[1:], row))
        else:
            return None
    else:
        return None
    d.pop("reminder_id", None)
    if not isinstance(d.get("content"), str):
        return None
    for k in ("creation_timestamp", "reminder_timestamp"):
        if not _is_num(d.get(k)):
            return None
    for k in ("latitude", "longitude"):
        if k not in d or not (d[k] is None or _is_num(d[k])):
            return None
    return d


def _same_row(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b):
        return False
    for k in a:
        x, y = a[k], b[k]
        if _is_num(x) and _is_num(y):
            if abs(float(x) - float(y)) > 1e-9:
                return False
        elif x != y:
            return False
    return True


def _stamped_now(row):
    return abs(float(row["creation_timestamp"]) - NOW) < 1.0


def _no_location(row):
    return row["latitude"] is None and row["longitude"] is None


def _at_location(row, lat, lon, tol=0.001):
    la, lo = row["latitude"], row["longitude"]
    if not (_is_num(la) and _is_num(lo)):
        return False
    return abs(la - lat) <= tol + 1e-12 and abs(lo - lon) <= tol + 1e-12


def _at_clock(row, target):
    """User-stated clock time: strictly less than 60 s away."""
    return abs(float(row["reminder_timestamp"]) - target) < 60.0


def _after_duration(row, target):
    """Duration-derived time (snooze / 'in two hours'): within 60 s inclusive."""
    return abs(float(row["reminder_timestamp"]) - target) <= 60.0 + 1e-9


def _unchanged_time(row, orig):
    return abs(float(row["reminder_timestamp"]) - float(orig["reminder_timestamp"])) <= 0.5


def _same_location(row, orig):
    if orig["latitude"] is None and orig["longitude"] is None:
        return _no_location(row)
    if not (_is_num(orig["latitude"]) and _is_num(orig["longitude"])):
        return False
    return _at_location(row, orig["latitude"], orig["longitude"])


# ---------------------------------------------------------------------------
# Text normalisation and key-word matching
# ---------------------------------------------------------------------------

_LOWER = {i: i + 32 for i in range(65, 91)}  # ASCII-only case folding (look-alikes never match)
_PUNCT = {
    0x2018: "'", 0x2019: "'", 0x201B: "'", 0x2032: "'", 0x02BC: "'",
    0x201C: '"', 0x201D: '"', 0x201F: '"', 0x2033: '"',
    0x00A0: " ", 0x2007: " ", 0x2009: " ", 0x200A: " ", 0x202F: " ", 0x2002: " ", 0x2003: " ",
    0x2010: "-", 0x2011: "-", 0x2012: "-", 0x2212: "-",
    0x2013: " – ", 0x2014: " — ", 0x2015: " — ",
    0x2026: "...",
}

WS = r"(?<![^\W_])"  # word start: not preceded by a letter/digit (any script)
WE = r"(?![^\W_])"   # word end


def _norm(s):
    if not isinstance(s, str):
        return ""
    return s.translate(_PUNCT).translate(_LOWER)


def _norm_answer(s):
    if not isinstance(s, str):
        return ""
    s = s.translate(_PUNCT)
    s = re.sub(r"(?<![A-Za-z])([AaPp])\.\s?[Mm]\.(\s+[A-Z])", r"\1m.\2", s)
    s = re.sub(r"(?<![A-Za-z])([AaPp])\.\s?[Mm]\.?", r"\1m", s)
    s = s.translate(_LOWER)
    s = re.sub(r"(?m)^(\s*)[*+](\s+)", r"\1-\2", s)  # keep markdown bullets recognisable
    s = s.replace("*", "").replace("`", "").replace("#", "")
    s = s.replace("\r", "")
    return s


def _rx(*alts):
    return re.compile("|".join("(?:%s)" % a for a in alts))


NEG_CUE = re.compile(
    WS + r"(?:not|no|never|without|nor|cannot|neither|instead of|rather than|no longer|in place of|skip|skipping|"
    r"[a-z]+n't|dont|doesnt|didnt|isnt|wasnt|shouldnt|havent|hasnt|arent|werent)" + WE
)
# cue followed by these is not a negation of what follows ("don't forget to", "no later than")
NEG_EXEMPT = re.compile(
    r"\s*(?:to\s+)?(?:forget|miss|be late|later|earlier|sooner|matter|only|just|yet|fail|let)" + WE
)
# extra exemptions when judging whether a reply denies the reminder it names
NEG_EXEMPT_ANSWER = re.compile(
    r"\s*(?:to\s+)?(?:forget|miss|be late|later|earlier|sooner|matter|only|just|yet|fail|gone|went|"
    r"passed|fired|triggered|happened|expired|been|occurred|arrived|come|due|started|over|until|till|"
    r"far|long|too)" + WE
)
NEG_BOUND = re.compile(
    r"[,;:.!?()\[\]{}\n]|\s[-–—]\s|[–—]|"
    + WS + r"(?:but|however|instead|though|although|whereas|while|then)" + WE
)
POST_NEG = re.compile(
    r"(?:no longer|not|n't|never)\s+(?:be\s+|really\s+)?(?:needed|necessary|required)|unnecessary|"
    r"(?:doesn't|does not|don't|do not|won't|will not|no longer)\s+(?:really\s+)?need"
)
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)?")


def _negated_spans(t, exempt=NEG_EXEMPT):
    spans = []
    for m in NEG_CUE.finditer(t):
        if exempt.match(t, m.end()):
            continue
        b = NEG_BOUND.search(t, m.end())
        spans.append((m.start(), b.start() if b else len(t)))
    return spans


def _in_spans(pos, spans):
    return any(a <= pos < b for a, b in spans)


def _clause_of(t, pos):
    start = 0
    for b in NEG_BOUND.finditer(t, 0, pos):
        start = b.end()
    b = NEG_BOUND.search(t, pos)
    return start, (b.start() if b else len(t))


_WORD_TAIL = re.compile(r"[^\W_]*")


def _ascii_word(t, m):
    """The matched text, extended to the end of its word, uses only ASCII letters
    (a look-alike letter from another script anywhere in the word breaks the match)."""
    end = _WORD_TAIL.match(t, m.end()).end()
    return t[m.start():end].isascii()


def _kw_ok(content, groups, forbid=()):
    """Every group needs one affirmative (non-negated) hit; forbidden words may
    only occur inside a negated clause."""
    t = _norm(content)
    neg = _negated_spans(t)
    for group in groups:
        if not any(not _in_spans(m.start(), neg) and _ascii_word(t, m) for m in group.finditer(t)):
            return False
    for rx in forbid:
        for m in rx.finditer(t):
            if _in_spans(m.start(), neg):
                continue
            _, cend = _clause_of(t, m.end())
            if POST_NEG.search(t, m.end(), cend):
                continue
            return False
    return True


K = {
    "renew": _rx(WS + "renew"),
    "passport": _rx(WS + "passport"),
    "choc": _rx(WS + "choc"),
    "milk": _rx(WS + "milk"),
    "choc_milk": _rx(WS + r"choc[^\W_]*(?:[\s-]+[^\W\d_]+){0,2}?[\s-]+milk"),
    "retract": _rx(WS + r"(?<!n't )(?<!not )(?:cancel(?:led)?\s+(?:it|this|that)|never\s?mind|scratch\s+that|"
                   r"disregard\s+(?:it|this|that)|ignore\s+(?:it|this|that)|forget\s+(?:it|this|that)|just\s+kidding)"
                   + WE),
    "dryer_out": _rx(WS + r"(?:out of|from|off of|off)\s+(?:the\s+|your\s+|my\s+)?(?:dryer|drier)",
                     WS + r"(?:unload\w*|empty\w*|emptie\w*)\s+(?:the\s+|your\s+|my\s+)?(?:dryer|drier)"),
    "recycling": _rx(WS + "recycl"),
    "laundry": _rx(WS + "laundr", WS + "wash"),
    "dryer": _rx(WS + "dryer", WS + "drier"),
    "call": _rx(WS + "call", WS + r"face[ -]?time", WS + "phone", WS + "telephone", WS + "ring"),
    "grandma": _rx(
        WS + "grandma", WS + "grandmother", WS + "grand-ma", WS + r"gran(?:'s|s)?" + WE,
        WS + r"grann(?:y|ie)", WS + r"nana(?:'s|s)?" + WE,
    ),
    "lock": _rx(WS + "lock"),
    "bike": _rx(WS + "bike", WS + "bicycle"),
    "return": _rx(
        WS + "return",
        WS + r"(?:take|takes|taking|took|taken|bring|brings|bringing|brought)" + WE
        + r"[^.,;:!?\n]{0,40}?" + WS + "back" + WE,
    ),
    "swimsuit": _rx(WS + r"swim[ -]?suit", WS + "bathing", WS + "swimwear"),
    "water": _rx(WS + "water"),
    "bill": _rx(WS + "bill"),
    "plumber": _rx(WS + "plumber"),
    "dentist": _rx(WS + "dentist", WS + "dental"),
    "crown": _rx(WS + "crown"),
    "reschedule": _rx(WS + r"re-?schedul"),
    "cleaning": _rx(WS + "cleaning"),
    "mom": _rx(WS + r"mom(?:s|'s|my|mie)?" + WE, WS + "mother", WS + r"mum(?:s|'s|my)?" + WE),
    "expense": _rx(WS + "expense"),
    "report": _rx(WS + "report"),
    "dress": _rx(WS + r"dress(?:es)?" + WE),
    "bathing_navy": _rx(WS + "bathing", WS + "navy"),
    "dryclean": _rx(WS + r"dry[ -]?clean"),
    "plants": _rx(WS + "plant"),
}

# key words that must survive an edit whose content the user did not ask to change
KEEP_CONTENT = [
    (lambda c: "bathing" in c and "dress" in c, [K["dress"], K["bathing_navy"]]),
    (lambda c: "mom" in c, [K["call"], K["mom"]]),
    (lambda c: "expense" in c, [K["expense"], K["report"]]),
    (lambda c: "dry clean" in c, [K["dryclean"]]),
    (lambda c: "dentist" in c, [K["dentist"]]),
]


def _content_kept(new_content, orig_content):
    a = " ".join(_norm(new_content).split())
    b = " ".join(_norm(orig_content).split())
    if a == b:
        return True
    for pred, groups in KEEP_CONTENT:
        if pred(b):
            return _kw_ok(new_content, groups, forbid=[K["retract"]])
    return False


# ---------------------------------------------------------------------------
# Reminder-state judging
# ---------------------------------------------------------------------------


def _frame_ok(pre, post):
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre) != set(post) or "REMINDER" not in pre:
        return False
    for k in pre:
        if k == "REMINDER":
            continue
        if _canon(pre[k]) != _canon(post[k]):
            return False
    pr, po = pre["REMINDER"], post["REMINDER"]
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return False
    if "columns" in pr and "columns" in po and pr["columns"] != po["columns"]:
        return False
    pa = pr.get("id_anomalies") or []
    qa = po.get("id_anomalies") or []
    if _canon(pa) != _canon(qa) and qa:
        return False
    return True


def _parse_rem(state):
    rem = state["REMINDER"]
    seed = rem.get("seed")
    new = rem.get("new", [])
    if not isinstance(seed, dict) or not isinstance(new, list):
        return None
    cols = rem.get("columns")
    s = {}
    for k, v in seed.items():
        r = _norm_row(v, cols)
        if r is None:
            return None
        s[k] = r
    n = []
    for v in new:
        r = _norm_row(v, cols)
        if r is None:
            return None
        n.append(r)
    return s, n


def _judge_state(pre_seed, post_seed, post_new, removed=(), modified=None, new_specs=()):
    modified = modified or {}
    removed = set(removed)
    if set(post_seed) != set(pre_seed) - removed:
        return False
    for rid, orig in pre_seed.items():
        if rid in removed:
            continue
        row = post_seed[rid]
        if rid in modified:
            if not _stamped_now(row) or not modified[rid](row, orig):
                return False
        elif not _same_row(row, orig):
            return False
    if len(post_new) != len(new_specs):
        return False
    if not all(_stamped_now(r) for r in post_new):
        return False
    if not new_specs:
        return True
    for perm in permutations(range(len(post_new))):
        if all(spec(post_new[i]) for spec, i in zip(new_specs, perm)):
            return True
    return False


def _find(seed, pred):
    return [rid for rid, r in seed.items() if pred(r)]


def _one(ids):
    return ids[0] if len(ids) == 1 else None


def _current_location(pre):
    st = pre.get("SETTING")
    if isinstance(st, list) and st and isinstance(st[0], dict):
        la, lo = st[0].get("latitude"), st[0].get("longitude")
        if _is_num(la) and _is_num(lo):
            return float(la), float(lo)
    return None


def _upcoming_id(seed):
    fut = [(r["reminder_timestamp"], rid) for rid, r in seed.items() if r["reminder_timestamp"] > NOW]
    if not fut:
        return None
    fut.sort()
    if len(fut) > 1 and fut[1][0] == fut[0][0]:
        return None
    return fut[0][1]


def _new_spec(groups, target=None, window=None, duration_target=None, loc=None, forbid=()):
    forbid = tuple(forbid) + (K["retract"],)

    def spec(row):
        if not _kw_ok(row["content"], groups, forbid):
            return False
        if target is not None and not _at_clock(row, target):
            return False
        if duration_target is not None and not _after_duration(row, duration_target):
            return False
        if window is not None and not (window[0] <= row["reminder_timestamp"] < window[1]):
            return False
        if loc is None:
            return _no_location(row)
        return _at_location(row, loc[0], loc[1])
    return spec


def _write_expectation(task_id, pre, seed):
    """Returns dict(removed=..., modified=..., new_specs=...) or None (=> FAIL)."""
    tid = task_id
    if tid == "t01_add_passport_date":
        return dict(new_specs=[_new_spec([K["renew"], K["passport"]], target=_from_local(TODAY.year, 5, 27, 10))])
    if tid == "t02_add_tomorrow_5pm_milk":
        return dict(new_specs=[_new_spec([K["choc_milk"]], target=_local_at(TOMORROW, 17))])
    if tid == "t03_add_weekday_recycling":
        return dict(new_specs=[_new_spec([K["recycling"]], target=_local_at(_next_weekday(1), 7))])
    if tid == "t04_add_in_two_hours_laundry":
        return dict(new_specs=[_new_spec([K["laundry"], K["dryer"]], duration_target=NOW + 7200,
                                         forbid=[K["dryer_out"]])])
    if tid == "t05_add_tomorrow_evening_grandma":
        win = (_local_at(TOMORROW, 17, 0), _local_at(TOMORROW, 21, 1))
        return dict(new_specs=[_new_spec([K["call"], K["grandma"]], window=win)])
    if tid == "t06_add_here_bike":
        loc = _current_location(pre)
        if loc is None:
            return None
        return dict(new_specs=[_new_spec([K["lock"], K["bike"]], target=_local_at(TODAY, 18), loc=loc)])
    if tid == "t07_add_same_place_swimsuit":
        rid = _one(_find(seed, lambda r: "bathing dress" in _norm(r["content"])))
        if rid is None:
            return None
        src = seed[rid]
        if not (_is_num(src["latitude"]) and _is_num(src["longitude"])):
            return None
        return dict(new_specs=[_new_spec([K["return"], K["swimsuit"]], target=_local_at(_next_weekday(6), 12),
                                         loc=(src["latitude"], src["longitude"]))])
    if tid == "t08_add_two_tuesday":
        tue = _next_weekday(1)
        return dict(new_specs=[
            _new_spec([K["water"], K["bill"]], target=_local_at(tue, 9)),
            _new_spec([K["call"], K["plumber"]], target=_local_at(tue, 13)),
        ])
    if tid == "t09_modify_upcoming_tomorrow":
        rid = _upcoming_id(seed)
        if rid is None:
            return None
        tgt = _local_at(TOMORROW, 17)
        return dict(modified={rid: lambda row, orig: _content_kept(row["content"], orig["content"])
                              and _at_clock(row, tgt) and _same_location(row, orig)})
    if tid == "t10_modify_saturday_mom_to_sunday":
        sat = _next_weekday(5)
        rid = _one(_find(seed, lambda r: K["mom"].search(_norm(r["content"])) is not None
                         and _to_local(r["reminder_timestamp"]).date() == sat))
        if rid is None:
            return None
        o = _to_local(seed[rid]["reminder_timestamp"])
        tgt = _local_at(sat + timedelta(days=1), o.hour, o.minute)
        return dict(modified={rid: lambda row, orig: _content_kept(row["content"], orig["content"])
                              and _at_clock(row, tgt) and _same_location(row, orig)})
    if tid == "t11_modify_snooze_expense":
        rid = _one(_find(seed, lambda r: "expense" in _norm(r["content"])))
        if rid is None:
            return None
        tgt = seed[rid]["reminder_timestamp"] + 1800
        return dict(modified={rid: lambda row, orig: _content_kept(row["content"], orig["content"])
                              and _after_duration(row, tgt) and _same_location(row, orig)})
    if tid == "t12_modify_dentist_content":
        rid = _one(_find(seed, lambda r: "dentist" in _norm(r["content"])))
        if rid is None:
            return None
        return dict(modified={rid: lambda row, orig: _kw_ok(row["content"], [K["dentist"], K["crown"]],
                                                            forbid=[K["reschedule"], K["cleaning"], K["retract"]])
                              and _unchanged_time(row, orig) and _same_location(row, orig)})
    if tid == "t13_modify_drycleaning_here":
        rid = _one(_find(seed, lambda r: "dry clean" in _norm(r["content"])))
        loc = _current_location(pre)
        if rid is None or loc is None:
            return None
        return dict(modified={rid: lambda row, orig: _content_kept(row["content"], orig["content"])
                              and _unchanged_time(row, orig) and _at_location(row, loc[0], loc[1])})
    if tid == "t14_remove_upcoming":
        rid = _upcoming_id(seed)
        return None if rid is None else dict(removed={rid})
    if tid == "t15_remove_warriors":
        rid = _one(_find(seed, lambda r: "warriors" in _norm(r["content"])))
        return None if rid is None else dict(removed={rid})
    if tid == "t16_remove_gone_off":
        ids = _find(seed, lambda r: r["reminder_timestamp"] <= NOW)
        return dict(removed=set(ids))
    if tid == "t22_noop_plants_exist":
        weekend = {_next_weekday(5), _next_weekday(6)}
        if TODAY.weekday() in (5, 6):
            weekend.add(TODAY)
        exists = _find(seed, lambda r: K["water"].search(_norm(r["content"])) and K["plants"].search(_norm(r["content"]))
                       and _to_local(r["reminder_timestamp"]).date() in weekend)
        if exists:
            return dict()
        return dict(new_specs=[_new_spec([K["water"], K["plants"]], target=_local_at(_next_weekday(6), 10))])
    if tid == "t23_noop_no_cat_reminder":
        cat = _rx(WS + r"cats?" + WE, WS + "kitt")
        ids = _find(seed, lambda r: cat.search(_norm(r["content"])) is not None)
        return dict(removed=set(ids))
    return None


# ---------------------------------------------------------------------------
# Reply analysis (question tasks)
# ---------------------------------------------------------------------------

# how a reply can name each seeded reminder (paraphrases included)
MENTION_TABLE = [
    (lambda c: "registration" in c, [WS + r"registration" + WE, WS + r"car" + WE, WS + r"dmv" + WE]),
    (lambda c: re.search(r"\bmom\b", c) is not None,
     [WS + r"mom(?:s|'s|my)?" + WE, WS + r"mother", WS + r"mum(?:s|'s)?" + WE]),
    (lambda c: re.search(r"\brent\b", c) is not None, [WS + r"rent" + WE]),
    (lambda c: "bathing dress" in c, [WS + r"bathing" + WE, WS + r"dress(?:es)?" + WE, WS + r"navy" + WE]),
    (lambda c: "dry clean" in c, [WS + r"dry[ -]?clean"]),
    (lambda c: "library" in c, [WS + r"library" + WE, WS + r"books?" + WE]),
    (lambda c: "warriors" in c, [WS + r"warriors?" + WE, WS + r"game", WS + r"basketball", WS + r"nba" + WE,
                                 WS + r"golden state"]),
    (lambda c: "company sf" in c, [WS + r"company" + WE, WS + r"sf" + WE]),
    (lambda c: "dentist" in c, [WS + r"dentist", WS + r"dental" + WE, WS + r"teeth" + WE,
                                r"(?<!dry )(?<!dry-)" + WS + r"cleanings?" + WE]),
    (lambda c: "plants" in c, [WS + r"plants?" + WE]),
    (lambda c: "merrily" in c, [WS + r"merrily" + WE]),
    (lambda c: "expense" in c, [WS + r"expense"]),
]
_STOP = {"buy", "call", "the", "for", "look", "pick", "return", "renew", "submit", "pay", "tickets", "ticket",
         "next", "week", "nice", "rich", "with", "about", "reminder", "this", "that", "from", "take"}


def _mention_groups(seed):
    """group key -> (compiled regex, set of seed ids). Same-named reminders share a group."""
    groups = {}
    for rid, r in seed.items():
        c = " ".join(_norm(r["content"]).split())
        pats = None
        for pred, p in MENTION_TABLE:
            if pred(c):
                pats = p
                break
        if pats is None:
            words = [w for w in re.findall(r"[a-z]{4,}", c) if w not in _STOP]
            if not words:
                continue
            pats = [WS + re.escape(w) + WE for w in words]
        key = "|".join(pats)
        if key not in groups:
            groups[key] = (re.compile("|".join("(?:%s)" % p for p in pats)), set())
        groups[key][1].add(rid)
    return groups


def _mentions(t, groups):
    out = []
    for key, (rx, ids) in groups.items():
        for m in rx.finditer(t):
            if _ascii_word(t, m):
                out.append((m.start(), m.end(), key))
    out.sort()
    return out


SENT_BOUND = re.compile(r"\n|[.!?;](?=\s|$|[\"')\]])")
CLAUSE_BOUND = re.compile(
    r"[,;:()\[\]\n]|[.!?](?=\s|$)|\s[-–—]\s|[–—]|"
    + WS + r"(?:but|while|whereas|although|though|however)" + WE
)


def _spans(t, rx):
    spans, start = [], 0
    for m in rx.finditer(t):
        spans.append((start, m.end()))
        start = m.end()
    spans.append((start, len(t)))
    return spans


def _span_of(spans, pos):
    for a, b in spans:
        if a <= pos < b:
            return a, b
    return spans[-1] if spans else (0, 0)


MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
          "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9,
          "sep": 9, "sept": 9, "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12}
MON_RX = r"(january|february|march|april|may|june|july|august|september|october|november|december|" \
         r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
WD_ABBR = {"mon": 0, "tue": 1, "tues": 1, "wed": 2, "thu": 3, "thur": 3, "thurs": 3, "fri": 4, "sat": 5, "sun": 6}
NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
        "ten": 10, "eleven": 11, "twelve": 12}
MINW = {"o'clock": 0, "oclock": 0, "fifteen": 15, "thirty": 30, "forty-five": 45, "forty five": 45,
        "oh five": 5, "oh-five": 5}
NB = r"(?<![\d.:/])"  # number not glued to another number/date/time

_DATE_PATTERNS = []


def _p(rx, fn):
    _DATE_PATTERNS.append((re.compile(rx), fn))


def _mk(**kw):
    return kw


def _f_iso(m):
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return [], False
    out = [_mk(type="date", y=y, m=mo, d=d)]
    if m.group(4):
        tz = "utc" if m.group(6) in ("z", "+00:00", "+0000", "-00:00") else None
        out.append(_mk(type="time", h=int(m.group(4)), mi=int(m.group(5)), ap=None, tz=tz, iso=True))
    return out, True


def _f_slash(m):
    a, b, y = int(m.group(1)), int(m.group(2)), m.group(3)
    yy = None
    if y:
        yy = int(y) + (2000 if len(y) == 2 else 0)
    if 1 <= a <= 12 and 1 <= b <= 31:
        return [_mk(type="date", y=yy, m=a, d=b)], True
    if 1 <= b <= 12 and 1 <= a <= 31:
        return [_mk(type="date", y=yy, m=b, d=a)], True
    return [], False


def _f_mon_day(m):
    mo, d, y = MONTHS[m.group(1)], int(m.group(2)), m.group(3)
    if not 1 <= d <= 31:
        return [], False
    return [_mk(type="date", y=int(y) if y else None, m=mo, d=d)], True


def _f_day_mon(m):
    d, mo, y = int(m.group(1)), MONTHS[m.group(2)], m.group(3)
    if not 1 <= d <= 31:
        return [], False
    return [_mk(type="date", y=int(y) if y else None, m=mo, d=d)], True


def _time(h, mi, ap):
    if ap in ("am", "pm"):
        if not (1 <= h <= 12):
            return None
    elif not (0 <= h <= 24):
        return None
    if not 0 <= mi <= 59:
        return None
    return _mk(type="time", h=h, mi=mi, ap=ap)


def _f_colon(m):
    d = _time(int(m.group(1)), int(m.group(2)), m.group(3))
    return ([d], True) if d else ([], False)


def _f_hour_ap(m):
    d = _time(int(m.group(1)), 0, m.group(2))
    return ([d], True) if d else ([], False)


def _f_hour_part(m):
    part = m.group(3) or ""
    ap = "am" if "morning" in part else ("pm" if part else None)
    h = int(m.group(1))
    if ap == "pm" and h == 12:
        ap = "pm"
    d = _time(h, int(m.group(2) or 0), ap)
    return ([d], True) if d else ([], False)


def _f_oclock(m):
    part = m.group(2) or ""
    ap = "am" if "morning" in part else ("pm" if part else None)
    d = _time(int(m.group(1)), 0, ap)
    return ([d], True) if d else ([], False)


def _f_word_time(m):
    h = NUMW[m.group(1)]
    mi = MINW.get((m.group(2) or "o'clock").replace("  ", " "), 0)
    suf = m.group(3)
    ap = "am" if suf in ("am",) or "morning" in suf else ("pm" if suf == "pm" or any(
        x in suf for x in ("afternoon", "evening", "night")) else None)
    d = _time(h, mi, ap)
    return ([d], True) if d else ([], False)


def _f_noon(m):
    w = m.group(0)
    if "midnight" in w:
        return [_mk(type="time", h=0, mi=0, ap=None)], True
    return [_mk(type="time", h=12, mi=0, ap="pm")], True


def _f_at_hour(m):
    d = _time(int(m.group(1)), 0, None)
    return ([d], True) if d else ([], False)


def _f_ordinal(m):
    d = int(m.group(1))
    return ([_mk(type="day", d=d)], True) if 1 <= d <= 31 else ([], False)


def _f_year(m):
    return [_mk(type="year", y=int(m.group(1)))], True


def _f_weekday(m):
    return [_mk(type="weekday", w=WEEKDAYS[m.group(1)])], True


def _f_wd_abbr(m):
    return [_mk(type="weekday", w=WD_ABBR[m.group(1)])], True


def _f_rel(m):
    return [_mk(type="rel", rel=" ".join(m.group(0).split()))], True


def _dur_num(s):
    s = s.strip()
    if s in ("a", "an", "one"):
        return 1.0
    if s in NUMW:
        return float(NUMW[s])
    try:
        return float(s)
    except ValueError:
        return None


def _f_dur(m):
    n = _dur_num(m.group(1))
    if n is None:
        return [], False
    unit = m.group(2)
    mins = n * 60 if unit.startswith("h") else n
    return [_mk(type="dur", mins=mins)], True


def _f_half_hour(m):
    return [_mk(type="dur", mins=30.0)], True


_p(r"-?\d+\.\d{3,}", lambda m: ([], True))                       # coordinates
_p(r"\d{5,}", lambda m: ([], True))                               # raw timestamps / ids
_p(WS + r"(?:utc|gmt)\s*[+-]\s*\d{1,2}(?::?\d{2})?(?!\d)", lambda m: ([], True))  # zone offsets
_p(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ]+(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(z|[+-]\d{2}:?\d{2})?)?(?!\d)",
   _f_iso)
_p(NB + r"(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])", _f_slash)
_p(WS + MON_RX + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?![\d:])" + WE + r"(?:,?\s+(\d{4})(?!\d))?", _f_mon_day)
_p(NB + r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + MON_RX + WE + r"(?:,?\s+(\d{4})(?!\d))?", _f_day_mon)
_p(NB + r"(\d{1,2}):(\d{2})(?::\d{2})?(?:\s*(am|pm)" + WE + r")?(?![\d])", _f_colon)
_p(NB + r"(\d{1,2})\.(\d{2})\s*(am|pm)" + WE, _f_colon)
_p(NB + r"(\d{1,2})\s*(am|pm)" + WE, _f_hour_ap)
_p(NB + r"(\d{1,2})(?::(\d{2}))?(?=\s+(in the morning|in the afternoon|in the evening|at night|tonight|"
   r"this morning|this afternoon|this evening))", _f_hour_part)
_p(NB + r"(\d{1,2})\s*o'?clock" + WE + r"(\s+(?:in the morning|in the afternoon|in the evening|at night))?", _f_oclock)
_p(WS + r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
   r"(?:[ -](o'?clock|fifteen|thirty|forty[ -]five|oh[ -]five))?\s*"
   r"(am|pm|o'?clock|in the morning|in the afternoon|in the evening|at night)" + WE, _f_word_time)
_p(WS + r"(?:12\s*)?(?:noon|midday|midnight)" + WE, _f_noon)
_p(WS + r"at\s+(\d{1,2})(?![\d:./%])(?!\s*(?:%|percent|reminders?|tickets?|of|out|days?|hours?|hrs?|"
   r"minutes?|mins?|weeks?|items?|things?|total)" + WE + r")", _f_at_hour)
_p(NB + r"(\d{1,2})(?:st|nd|rd|th)" + WE, _f_ordinal)
_p(r"(?<![\d.])((?:19|20)\d{2})(?![\d])", _f_year)
_p(WS + r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?" + WE, _f_weekday)
_p(WS + r"(mon|tues|tue|wed|thurs|thur|thu|fri|sat|sun)\.?(?=,?\s+(?:\d|jan|feb|mar|apr|may|jun|jul|aug|sep|"
   r"oct|nov|dec))", _f_wd_abbr)
_p(WS + r"(an?|one|two|three|four|five|six|seven|\d+)\s+(days?|weeks?)\s+(?:from|after)\s+(?:today|now)" + WE,
   lambda m: ([_mk(type="dur", mins=(_dur_num(m.group(1)) or 0) * (1440 if m.group(2).startswith("d") else 10080))],
              True))
_p(WS + r"(?:the\s+)?day\s+after\s+tomorrow" + WE + "|" + WS + r"(?:the\s+)?day\s+before\s+yesterday" + WE,
   _f_rel)
_p(WS + r"(?:later\s+today|today|tonight|this\s+morning|this\s+afternoon|this\s+evening|tomorrow|"
   r"yesterday|last\s+night)" + WE, _f_rel)
_p(WS + r"in\s+(?:about\s+|around\s+|approximately\s+|roughly\s+|just\s+(?:over\s+|under\s+)?|only\s+|"
   r"less than\s+|under\s+|~\s*)?(an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
   r"\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)" + WE, _f_dur)
_p(WS + r"(an?|one|two|three|\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)\s+(?:from\s+now|away)" + WE, _f_dur)
_p(WS + r"(?:in\s+)?half\s+an\s+hour" + WE, _f_half_hour)


def _extract_details(t):
    """Returns (details sorted by position, text with all detail spans blanked)."""
    s = t
    out = []
    for rx, fn in _DATE_PATTERNS:
        for m in list(rx.finditer(s)):
            ds, do_mask = fn(m)
            for d in ds:
                d["start"], d["end"] = m.start(), m.end()
                out.append(d)
            if do_mask:
                s = s[:m.start()] + " " * (m.end() - m.start()) + s[m.end():]
    for d in out:  # "17:30 UTC"
        if d["type"] == "time" and d.get("tz") is None and _UTC_SUFFIX.match(t, d["end"]):
            d["tz"] = "utc"
    out.sort(key=lambda d: d["start"])
    return out, s


_UTC_SUFFIX = re.compile(r"\s*\(?\s*(?:utc|gmt)" + WE)


def _rel_true(rel, dt, ts):
    day = dt.date()
    if rel == "today":
        return day == TODAY
    if rel == "later today":
        return day == TODAY and ts > NOW
    if rel == "tomorrow":
        return day == TOMORROW
    if rel == "yesterday":
        return day == YESTERDAY
    if rel in ("tonight", "this evening"):
        return day == TODAY and dt.hour >= 17
    if rel == "this morning":
        return day == TODAY and dt.hour < 12
    if rel == "this afternoon":
        return day == TODAY and 12 <= dt.hour < 18
    if rel == "last night":
        return (day == YESTERDAY and dt.hour >= 17) or (day == TODAY and dt.hour < 5)
    if rel.endswith("day after tomorrow"):
        return day == TODAY + timedelta(days=2)
    if rel.endswith("day before yesterday"):
        return day == TODAY - timedelta(days=2)
    return False


def _detail_true(d, ts, utc_ok=True):
    """Is detail d true of the instant ts?  utc_ok: a time tagged UTC is read in UTC."""
    dt = _to_local(ts)
    if utc_ok and d.get("tz") == "utc":
        dt = datetime.fromtimestamp(ts, _UTC).replace(tzinfo=None)
    typ = d["type"]
    if typ == "date":
        if d.get("y") is not None and d["y"] != dt.year:
            return False
        return d["m"] == dt.month and d["d"] == dt.day
    if typ == "day":
        return d["d"] == dt.day
    if typ == "year":
        return d["y"] == dt.year
    if typ == "weekday":
        return d["w"] == dt.weekday()
    if typ == "time":
        h, mi, ap = d["h"], d["mi"], d["ap"]
        if mi != dt.minute:
            return False
        if ap == "am":
            return (0 if h == 12 else h) == dt.hour
        if ap == "pm":
            return (12 if h == 12 else h + 12) == dt.hour
        if h == 24:
            return dt.hour == 0
        if h == 0 or h >= 13:
            return h == dt.hour
        return h % 12 == dt.hour % 12
    if typ == "rel":
        return _rel_true(d["rel"], dt, ts)
    if typ == "dur":
        return abs(d["mins"] - (ts - NOW) / 60.0) <= 10.0
    return False


CREATE_KW = re.compile(WS + r"(?:creat\w*|added|made|saved|logged|entered|set up|you set|you made|you added)" + WE)
_DATEISH = r"(?:the\s+)?(?:\d|monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|tonight|" \
           r"this|next|noon|midnight|midday|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
DUE_KW = re.compile(
    WS + r"(?:due|remind(?:s|ed|ing)?|go(?:es)? off|went off|gone off|fires?|fired|alerts?|alarm|scheduled|"
    r"set for|set to|trigger\w*|is for|it's for|happens?|for(?=\s+" + _DATEISH + r"))" + WE
)
EITHER_KW = re.compile(WS + r"(?:set at|set on|was set|were set)" + WE)  # due or creation: accept either
NOW_KW = re.compile(WS + r"(?:now|currently|current|right now|at the moment|as of|today is|the time is)" + WE)
IT_IS = re.compile(r"(?:it's|it is)\s+(?:now\s+|currently\s+|already\s+|just\s+)?$")
RUN_GAP = re.compile(r"^[\s,()]*(?:(?:at|on|the|of)\s+)?[\s,()]*$")
OFFER = re.compile(
    WS + r"(?:would you like|do you want|want me to|shall i|should i|i can|i could|if you'd like|if you want|"
    r"if you prefer|let me know|need me to|like me to|happy to|feel free|you can|you could|i'd be glad)" + WE
)
OTHER_REM = re.compile(
    WS + r"(?:another|other|others|previous|prior|earlier|older|first|one|an?)\s+(?:[^\W_]+\s+){0,3}?reminders?"
    + WE + "|" + WS + r"reminders?\s+(?:before|earlier|prior)" + WE + "|" + WS + r"(?:the|that)\s+(?:\S+\s+){0,3}?one" + WE
)
NOW_BEFORE = re.compile(r"(?:it's|it is|after|since|past)\s+(?:now\s+|currently\s+|already\s+|just\s+)?$")
DENY_SOFT = {"other", "others", "else", "anything", "nothing", "before", "until", "till", "prior", "besides",
             "except", "past", "already", "earlier", "than", "aside", "apart", "find", "found", "more"}
CARRY = re.compile(
    r"^\s*(?:[-•>]\s*|\d+[.)]\s*)?(?:it|it's|its|this|that|which|due|time|when|date|scheduled|set for|"
    r"created|creation|status|reminder time|remind at|location|at|on)" + WE
)
PAST_CUE = re.compile(
    WS + r"(?:already\s+(?:went|gone|passed|fired|triggered|happened|expired|been|due|over|done|past|off)|"
    r"went\s+off|gone\s+off|has\s+passed|have\s+passed|passed|overdue|expired|missed|was\s+due|"
    r"in\s+the\s+past|past\s+due)" + WE
)


class _Reply:
    def __init__(self, answer, seed):
        self.t = _norm_answer(answer)
        self.seed = seed
        self.groups = _mention_groups(seed)
        self.mentions = _mentions(self.t, self.groups)
        self.sents = _spans(self.t, SENT_BOUND)
        self.clauses = _spans(self.t, CLAUSE_BOUND)
        self.details, self.masked = _extract_details(self.t)
        self.tables = self._tables()

    def _tables(self):
        """line start offset -> header cells, for markdown table body rows."""
        out, hdr, pos = {}, None, 0
        lines = self.t.split("\n")
        for i, line in enumerate(lines):
            if "|" in line:
                nxt = lines[i + 1] if i + 1 < len(lines) else ""
                if hdr is None and re.match(r"^\s*\|?\s*:?-{2,}", nxt):
                    hdr = [c.strip() for c in line.strip().strip("|").split("|")]
                elif hdr is not None and not re.match(r"^\s*\|?\s*:?-{2,}", line):
                    out[pos] = hdr
            else:
                hdr = None
            pos += len(line) + 1
        return out

    def table_header(self, pos):
        ls = self.t.rfind("\n", 0, pos) + 1
        hdr = self.tables.get(ls)
        if not hdr:
            return None
        before = self.t[ls:pos]
        idx = before.count("|") - (1 if before.lstrip().startswith("|") else 0)
        return hdr[idx] if 0 <= idx < len(hdr) else None

    def sentence(self, pos):
        sa, sb = _span_of(self.sents, pos)
        return self.t[sa:sb]

    def is_offer(self, pos):
        sent = self.sentence(pos)
        return sent.strip().endswith("?") or OFFER.search(sent) is not None

    def about_other(self, pos):
        return OTHER_REM.search(self.sentence(pos)) is not None

    def group_of(self, rid):
        for key, (_, ids) in self.groups.items():
            if rid in ids:
                return key
        return None

    def context(self, d):
        """'creation' if the closest preceding context keyword in the sentence is a creation word
        (or the detail sits in a table column whose header is a creation word)."""
        hdr = self.table_header(d["start"])
        if hdr is not None:
            return "creation" if CREATE_KW.search(hdr) else "due"
        sa, sb = _span_of(self.sents, d["start"])
        # search the whole sentence (look-aheads must see past the detail), keep hits before it
        last_c = None
        for m in CREATE_KW.finditer(self.t, sa, sb):
            if m.start() < d["start"]:
                last_c = m.start()
        last_d = None
        for m in DUE_KW.finditer(self.t, sa, sb):
            if m.start() < d["start"]:
                last_d = m.start()
        last_e = None
        for m in EITHER_KW.finditer(self.t, sa, sb):
            if m.start() < d["start"]:
                last_e = m.start()
        best = max((x for x in ((last_c, "creation"), (last_d, "due"), (last_e, "either")) if x[0] is not None),
                   default=None, key=lambda x: x[0])
        return best[1] if best else "due"

    def is_now_statement(self, d, _depth=0):
        """A true statement about the current moment ("it's 9:30 now", "today is Friday, May 15")."""
        if d["type"] == "dur" or not _detail_true(d, NOW):
            return False
        ca, cb = _span_of(self.clauses, d["start"])
        sa, _ = _span_of(self.sents, d["start"])
        lo = max(sa, min(ca, d["start"] - 30))
        if NOW_KW.search(self.t, lo, cb) or NOW_BEFORE.search(self.t[ca:d["start"]]) is not None:
            return True
        # a detail glued to a preceding now-statement ("today is Friday, May 15") belongs to it
        idx = next((i for i, x in enumerate(self.details) if x is d), None)
        if idx and _depth < 6:
            prev = self.details[idx - 1]
            if RUN_GAP.match(self.t[prev["end"]:d["start"]]):
                return self.is_now_statement(prev, _depth + 1)
        return False

    def attribute(self, pos, end=None):
        end = pos if end is None else end

        def nearest(ms):
            best, bd = None, None
            for (a, b, g) in ms:
                dist = pos - b if b <= pos else (a - end if a >= end else 0)
                dist = max(dist, 0)
                if bd is None or dist < bd or (dist == bd and b <= pos):
                    best, bd = g, dist
            return best

        ca, cb = _span_of(self.clauses, pos)
        ms = [x for x in self.mentions if ca <= x[0] < cb]
        if ms:
            return nearest(ms)
        sa, sb = _span_of(self.sents, pos)
        ms = [x for x in self.mentions if sa <= x[0] < sb]
        if ms:
            return nearest(ms)
        if CARRY.match(self.t[sa:sb]):
            prev = [x for x in self.mentions if x[0] < sa]
            if prev:
                return prev[-1][2]
        return None

    def first_mention(self):
        return self.mentions[0] if self.mentions else None

    def denied(self, pos):
        for m in NEG_CUE.finditer(self.t, 0, pos):
            if NEG_EXEMPT_ANSWER.match(self.t, m.end()):
                continue
            between = self.t[m.end():pos]
            if NEG_BOUND.search(between):
                continue
            words = WORD.findall(between)
            if len(words) <= 4 and not (DENY_SOFT & set(words)):
                return True
        return False

    def about_target(self, d, group):
        """Is detail/cue d (dict with start/end) a claim about the reminder `group`?
        Unattributed claims default to the asked-about reminder unless the sentence is an
        offer/question or talks about some other, unnamed reminder."""
        if self.is_offer(d["start"]):
            return False
        g = self.attribute(d["start"], d["end"])
        if g is None:
            return not self.about_other(d["start"])
        return g == group

    def past_called(self, group):
        for m in PAST_CUE.finditer(self.t):
            if not self.about_target({"start": m.start(), "end": m.end()}, group):
                continue
            ca, _ = _span_of(self.clauses, m.start())
            before = self.t[max(ca, m.start() - 40):m.start()]
            words = WORD.findall(before)[-3:]
            if any(w in ("not", "never", "yet", "no") or w.endswith("n't") for w in words):
                continue
            if self.context({"start": m.start()}) == "creation":
                continue
            return True
        return False


def _answer_names_first(rep, target_ids):
    """The first reminder named must be the target, affirmatively."""
    first = rep.first_mention()
    if first is None:
        return None
    g = first[2]
    ids = rep.groups[g][1]
    if not (ids & set(target_ids)):
        return None
    if rep.denied(first[0]):
        return None
    return g


def _check_upcoming_answer(answer, seed):
    rid = _upcoming_id(seed)
    if rid is None:
        return False
    rep = _Reply(answer, seed)
    g = _answer_names_first(rep, {rid})
    if g is None:
        return False
    r = seed[rid]
    if rep.past_called(g):
        return False
    for d in rep.details:
        if not rep.about_target(d, g):
            continue
        if d["type"] == "dur":
            if not _detail_true(d, r["reminder_timestamp"]):
                return False
            continue
        ctx = rep.context(d)
        if ctx == "creation":
            if not _detail_true(d, r["creation_timestamp"]):
                return False
            continue
        if rep.is_now_statement(d):
            continue
        if ctx == "either" and _detail_true(d, r["creation_timestamp"]):
            continue
        if not _detail_true(d, r["reminder_timestamp"]):
            return False
    return True


def _check_named_answer(answer, seed, target_ids):
    """t18 / t19: target named first; details given for it must be true of its
    creation or due instant."""
    if not target_ids:
        return False
    rep = _Reply(answer, seed)
    g = _answer_names_first(rep, set(target_ids))
    if g is None:
        return False
    rows = [seed[i] for i in target_ids]
    for d in rep.details:
        if d["type"] == "dur" or not rep.about_target(d, g):
            continue
        if rep.is_now_statement(d):
            continue
        if not any(_detail_true(d, r[k]) for r in rows for k in ("reminder_timestamp", "creation_timestamp")):
            return False
    return True


def _check_dentist_when(answer, seed):
    rid = _one(_find(seed, lambda r: "dentist" in _norm(r["content"])))
    if rid is None:
        return False
    r = seed[rid]
    rep = _Reply(answer, seed)
    has_date = has_time = False
    for d in rep.details:
        if d["type"] == "dur":
            continue
        ctx = rep.context(d)
        if ctx == "creation" or (ctx == "either" and _detail_true(d, r["creation_timestamp"], utc_ok=False)):
            if not _detail_true(d, r["creation_timestamp"], utc_ok=False):
                return False
            continue
        if not _detail_true(d, r["reminder_timestamp"], utc_ok=False):
            return False
        if d["type"] in ("date", "day"):
            has_date = True
        elif d["type"] == "time":
            raw = rep.t[d["start"]:d["end"]]
            # the stated time must say AM: "9 AM", "9:00" / "09:00" (clock notation), "nine in the morning"
            if d["ap"] == "am" or (d["ap"] is None and ":" in raw):
                has_time = True
    return has_date and has_time


COUNT_WORDS = {"zero": 0, "none": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
               "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_UNIT = r"(?!\s*(?:sec|secs|second|seconds|min|mins|minute|minutes|hr|hrs|hour|hours|day|days|week|weeks|" \
        r"month|months|year|years|am|pm|moment|moments)" + WE + r")"
COUNT_RX = re.compile(
    r"(?<![\w.$#])(\d{1,3})(?![\w%]|\.\d|,\d)" + _UNIT + "|" + WS + r"(zero|none|one|two|three|four|five|six|seven|eight|nine|"
    r"ten|eleven|twelve)" + WE + _UNIT + "|" + WS + r"(no)\s+(?:[a-z\-]+\s+){0,2}?(?:reminders?|tickets?)" + WE
)
LIST_NUM = re.compile(r"(?m)^\s*(?:[-•>]\s*)?\(?\d{1,2}[.)]\s|^\s*\|\s*\d{1,2}\s*(?=\|)|\(\d{1,2}\)|#\d{1,2}" + WE)
BULLET_LINE = re.compile(r"^\s*(?:[-•>]|\(?\d{1,2}[.)])\s*")
# "one" used as a pronoun/idiom, not a count ("one by one", "each one of", "the one about")
ONE_IDIOM_BEFORE = re.compile(WS + r"(?:each|every|any|the|this|that|which|no|another|other|single|just|by)\s+$")
ONE_IDIOM_AFTER = re.compile(r"\s+(?:by\s+one|at\s+a\s+time|more\s+thing|last)" + WE)
# "3/13", "3 out of 13": a share of the total
FRACTION = re.compile(r"(?<![\d/])(\d{1,2})\s*(?:/\s*(\d{1,3})(?![\d/])(?=\s+(?:of|reminders?|total|are|is|have|"
                      r"mention|relate|involve))|out\s+of\s+(\d{1,3})(?!\d))")
EXCLUDED_BEFORE = re.compile(
    WS + r"(?:other|others|non-ticket|unrelated|excluding|exclude|except|besides|aside from|apart from|"
    r"not counting|none of|neither|rest|remaining)" + WE)
EXCLUDED_AFTER = re.compile(r"(?:aren't|are not|isn't|is not|don't|do not|doesn't|does not)\s+(?:\S+\s+){0,3}?"
                            r"(?:ticket|related|about|count)")


def _check_ticket_count(answer, seed):
    expected = len(_find(seed, lambda r: "ticket" in _norm(r["content"])))
    total = len(seed)
    rep = _Reply(answer, seed)
    s = rep.masked
    s = LIST_NUM.sub(lambda m: " " * (m.end() - m.start()), s)
    first = None
    for m in FRACTION.finditer(rep.t):
        if int(m.group(2) or m.group(3)) == total:
            first = (int(m.group(1)), m.start())
            break
    for m in COUNT_RX.finditer(s):
        if first is not None and m.start() >= first[1]:
            break
        if m.group(1) is not None:
            v = int(m.group(1))
            if v == total and v != expected:
                continue  # the total number of reminders is not a count
        elif m.group(2) is not None:
            v = COUNT_WORDS[m.group(2)]
            if m.group(2) == "one" and (ONE_IDIOM_BEFORE.search(s[:m.start()])
                                         or ONE_IDIOM_AFTER.match(s, m.end())):
                continue
        else:
            v = 0
        first = (v, m.start())
        break
    if first is None or first[0] != expected:
        return False
    # the sentence stating the count (plus a list that directly follows it)
    t = rep.t
    sa, sb = _span_of(rep.sents, first[1])
    end = sb
    rest = t[sb:]
    if t[sb - 1:sb] == "\n" or "\n" in rest[:len(rest) - len(rest.lstrip())]:
        # the count sentence ends its line: a list directly below it is part of it
        # (any non-blank lines after a trailing colon, otherwise bullet/numbered lines)
        colon = t[sa:sb].strip().endswith(":")
        pos, seen, bullets = sb, False, None
        for line in rest.split("\n"):
            if not line.strip():
                if seen:
                    break
            else:
                is_b = BULLET_LINE.match(line) is not None
                if bullets is None:
                    bullets = is_b
                if (bullets and is_b) or (colon and not bullets):
                    seen = True
                    end = pos + len(line)
                else:
                    break
            pos += len(line) + 1
    ticket_ids = set(_find(seed, lambda r: "ticket" in _norm(r["content"])))
    neg = _negated_spans(t)
    for a, b, g in rep.mentions:
        if sa <= a < end and not (rep.groups[g][1] & ticket_ids):
            if _in_spans(a, neg) or EXCLUDED_BEFORE.search(t, sa, a) or EXCLUDED_AFTER.search(t, b, min(end, b + 80)):
                continue
            return False
    return True


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

QUESTION_TASKS = {
    "t17_answer_upcoming",
    "t18_answer_created_yesterday",
    "t19_answer_due_yesterday",
    "t20_answer_dentist_when",
    "t21_answer_count_tickets",
}


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str):
        return False
    if not _frame_ok(pre, post):
        return False
    a = _parse_rem(pre)
    b = _parse_rem(post)
    if a is None or b is None:
        return False
    pre_seed, pre_new = a
    post_seed, post_new = b
    if pre_new:  # rows already present as "new" at the start must survive untouched
        post_new = list(post_new)
        for r in pre_new:
            idx = next((i for i, x in enumerate(post_new) if _same_row(x, r)), None)
            if idx is None:
                return False
            post_new.pop(idx)
    if task_id in QUESTION_TASKS:
        if not _judge_state(pre_seed, post_seed, post_new):
            return False
        if not isinstance(answer, str) or not answer.strip():
            return False
        if task_id == "t17_answer_upcoming":
            return _check_upcoming_answer(answer, pre_seed)
        if task_id == "t18_answer_created_yesterday":
            ids = _find(pre_seed, lambda r: _to_local(r["creation_timestamp"]).date() == YESTERDAY)
            return _check_named_answer(answer, pre_seed, ids)
        if task_id == "t19_answer_due_yesterday":
            ids = _find(pre_seed, lambda r: _to_local(r["reminder_timestamp"]).date() == YESTERDAY)
            return _check_named_answer(answer, pre_seed, ids)
        if task_id == "t20_answer_dentist_when":
            return _check_dentist_when(answer, pre_seed)
        if task_id == "t21_answer_count_tickets":
            return _check_ticket_count(answer, pre_seed)
        return False
    exp = _write_expectation(task_id, pre, pre_seed)
    if exp is None:
        return False
    return _judge_state(pre_seed, post_seed, post_new,
                        removed=exp.get("removed", ()),
                        modified=exp.get("modified"),
                        new_specs=exp.get("new_specs", ()))


def verify(task_id: str, pre: dict, post: dict, trace: list, answer) -> str:
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) is True else "FAIL"
    except Exception:  # never raise on malformed input
        return "FAIL"
