"""Grader for the reminder-app evaluation environment.

    verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

pre / post are Env.state() snapshots, trace is the list of call results, answer the
agent's final text (or None).  Never raises; pure standard library; no clock access.

Write tasks (add / modify / remove / conditional no-op) are judged on the end state only.
Question tasks are judged on the reply text plus "nothing was written".
"""

from __future__ import annotations

import datetime as _dt
import json
import math
import re

NOW = 1778862600.0  # Fri 2026-05-15 09:30:00 PDT (frozen device clock)
PDT = _dt.timezone(_dt.timedelta(hours=-7))  # every date relevant to grading is in May 2026
NOW_LOCAL = _dt.datetime.fromtimestamp(NOW, PDT)

# seed reminder ids
R_CAR = "07ad7b84-f7ed-55ec-a988-a458d3847036"  # Renew car registration
R_MOM_LATER = "256a48f9-9931-59df-a0a2-bed533645766"  # Call mom (Sat 05-23)
R_RENT = "3b2729a8-4029-5944-82c8-2e0524405047"  # Pay rent
R_DRESS = "54f20be9-eac3-5e76-8e57-724e48d3d477"  # Buy a nice rich navy bathing dress
R_DRY = "5c43aa33-07a9-5554-a147-c446d7330c7a"  # Pick up dry cleaning
R_LIBRARY = "61744ad0-ca0e-58b1-8892-e1978cc5b5e8"  # Return library books
R_WARRIORS = "815135de-edc2-594e-a160-165c92cfa089"  # Buy tickets for the Warriors game
R_COMPANY = "8f5b6fc6-1c25-5467-91ba-d4d1e17c7129"  # Look for Company SF tickets
R_DENTIST = "cbdfbe44-36f3-5f24-8625-1ae3043bca4e"  # Call the dentist to reschedule the cleaning
R_PLANTS = "d1aaa5f3-1291-5064-b9e3-d5b514059a69"  # Water the plants
R_MERRILY = "da2b856e-9390-511f-bcbe-7005f72cbf5e"  # Buy tickets for Merrily next week
R_EXPENSE = "e32f677b-edd6-5ce5-99ff-f02b434dafb7"  # Submit expense report
R_MOM_SAT = "fc00981c-b277-521a-87b8-99f7e61894f0"  # Call mom (Sat 05-16)
MOM = "MOM"  # both 'Call mom' reminders, for reply analysis
TICKETS = "TICKETS"  # a bare 'tickets' that names none of the three ticket reminders

TICKET_REMINDERS = {R_WARRIORS, R_COMPANY, R_MERRILY}

# fallbacks if the pre-state does not carry them
HERE_DEFAULT = (37.334606, -122.009102)
DRESS_LOC_DEFAULT = (37.3237926356735, -122.03961770355414)

# reference times for question tasks: (due, created)
QA_REF = {
    R_DRESS: (1778866200.0, 1778859000.0),
    R_MERRILY: (1778862540.0, 1778776200.0),
    R_COMPANY: (1778776200.0, 1778603400.0),
    R_DENTIST: (1779120000.0, 1778617200.0),
}

# --------------------------------------------------------------------------- text helpers

_ASCII_LOWER = {c: c + 32 for c in range(65, 91)}
_WS = r"(?<![^\W_])"  # word start (previous char is not a letter/digit)


def _norm(text: str) -> str:
    """ASCII-only lower-casing (look-alike letters from other alphabets stay different)."""
    s = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"[\u00a0\u1680\u2000-\u200b\u2028\u2029\u202f\u205f\u3000\t\r\f\v]", " ", s)
    s = s.translate(_ASCII_LOWER)
    s = re.sub(r"(?<![a-z])([ap])\.\s?m\.?(?![a-z])", r"\1m", s)  # a.m. / p.m.
    return s


# ---- negation scopes -------------------------------------------------------

_NEG_BOUNDARY = re.compile(
    r"[,;.!?()\[\]{}\"\n|]|(?<!\d):|:(?!\d)|\s[-\u2013\u2014]+\s|[\u2013\u2014]"
    r"|(?<![a-z])(?:but|however|although|though|instead(?!\s+of))(?![a-z])"
)
_NEG_CUE = re.compile(
    r"(?<![a-z])(?:not|no|never|without|nor|neither|cannot|none|dont|doesnt|didnt|isnt|wont|cant"
    r"|shouldnt|neednt|instead of|rather than|except|other than|skip\w*|avoid\w*|[a-z]+n't)(?![a-z])"
)
_CONDITIONAL = re.compile(r"(?<![a-z])(?:if|unless|when|whether|once)(?![a-z])")
_NEG_EXEMPT_AFTER = re.compile(r"\s+(?:forget|miss|fail|later than|matter|only)(?![a-z])")


def _negated_spans(s: str):
    bounds = sorted({m.start() for m in _NEG_BOUNDARY.finditer(s)} | {len(s)})
    spans = []
    for m in _NEG_CUE.finditer(s):
        if _NEG_EXEMPT_AFTER.match(s, m.end()):
            continue  # "don't forget to ...", "no later than ..."
        end = next((b for b in bounds if b >= m.end()), len(s))
        spans.append((m.start(), end))
    return spans


def _in_spans(pos: int, spans) -> bool:
    return any(a <= pos < b for a, b in spans)


def _has_positive(s: str, pattern: str, neg) -> bool:
    return any(not _in_spans(m.start(), neg) for m in re.finditer(pattern, s))


def _negated_after(s: str, pos: int) -> bool:
    """True when a negation follows pos inside the same clause ('cleaning not needed'),
    without a conditional in between ('... cleaning if not done' is not a negation)."""
    nxt = _NEG_BOUNDARY.search(s, pos)
    end = nxt.start() if nxt else len(s)
    for m in _NEG_CUE.finditer(s, pos, end):
        if _NEG_EXEMPT_AFTER.match(s, m.end()):
            continue
        if not _CONDITIONAL.search(s, pos, m.start()):
            return True
    return False


def _content_ok(content, required, forbidden=(), reject=()) -> bool:
    """required: each pattern must occur outside a negated clause.
    forbidden: no occurrence may stand outside a negated clause (before or after the cue).
    reject: (pattern, unless) pairs - fail when pattern occurs and unless does not."""
    if not isinstance(content, str):
        return False
    s = _norm(content)
    neg = _negated_spans(s)
    for pat in required:
        if not _has_positive(s, pat, neg):
            return False
    for pat in forbidden:
        for m in re.finditer(pat, s):
            if not _in_spans(m.start(), neg) and not _negated_after(s, m.end()):
                return False
    for pat, unless in reject:
        if re.search(pat, s) and not re.search(unless, s):
            return False
    return True


# ---- key words (matched at a word start, so inflections pass) ----------------

K_RENEW = _WS + r"renew"
K_PASSPORT = _WS + r"passport"
K_CHOC = _WS + r"choc"  # chocolate / choc
K_MILK = _WS + r"milk"
K_RECYCLING = _WS + r"recycl"
K_LAUNDRY = _WS + r"(?:laundr|wash)"
K_DRYER = _WS + r"(?:dryer|drier)"
K_CALL = _WS + r"(?:call|facetime|phone|telephone|ring)"
K_GRANDMA = r"(?<!great-)(?<!great )" + _WS + r"(?:grandma|grand-ma|grandmother|granny|(?:gran|nana)(?:'?s)?(?![a-z]))"
# 'lock' as the action, not the noun ('buy a bike lock' is a different errand)
K_LOCK = (r"(?<!bike )(?<!bike-)(?<!bicycle )(?<!a )(?<!the )(?<!my )(?<!your )(?<!new )(?<!u-)(?<!u )"
          + _WS + r"lock")
K_BIKE = _WS + r"(?:bike|bicycle)"
K_RETURN = (
    _WS + r"(?:return|(?:take|takes|taking|took|bring|brings|bringing|brought)\s+(?:[^\s,;.]+\s+){0,3}?back(?![a-z]))"
)
K_SWIMSUIT = _WS + r"(?:swimsuit|swim[\s-]suit|swimwear|bathing(?!\s+dress))"
K_WATER = _WS + r"water"
K_BILL = _WS + r"bill"
K_PLUMBER = _WS + r"plumber"
K_DENTIST = _WS + r"(?:dentist|dental)"
K_CROWN = _WS + r"crown"
K_RESCHEDULE = _WS + r"re-?schedul"
K_CLEANING = _WS + r"cleaning"

# --------------------------------------------------------------------------- task table

# time spec: ("clock", t) -> |ts - t| < 60 ; ("duration", t) -> |ts - t| <= 60 ;
#            ("window", lo, hi) -> lo <= ts <= hi
TASKS = {
    "t01_add_passport_date": {"kind": "add", "new": [
        {"keys": [K_RENEW, K_PASSPORT], "time": ("clock", 1779901200.0), "loc": None}]},
    "t02_add_tomorrow_5pm_milk": {"kind": "add", "new": [
        {"keys": [K_CHOC, K_MILK], "time": ("clock", 1778976000.0), "loc": None,
         "reject": [(r"milk\s+choc", r"choc\w*\s+milk")]}]},  # milk chocolate is another product
    "t03_add_weekday_recycling": {"kind": "add", "new": [
        {"keys": [K_RECYCLING], "time": ("clock", 1779199200.0), "loc": None}]},
    "t04_add_in_two_hours_laundry": {"kind": "add", "new": [
        {"keys": [K_LAUNDRY, K_DRYER], "time": ("duration", 1778869800.0), "loc": None}]},
    "t05_add_tomorrow_evening_grandma": {"kind": "add", "new": [
        {"keys": [K_CALL, K_GRANDMA], "time": ("window", 1778976000.0, 1778990400.0), "loc": None}]},
    "t06_add_here_bike": {"kind": "add", "new": [
        {"keys": [K_LOCK, K_BIKE], "time": ("clock", 1778893200.0), "loc": "here"}]},
    "t07_add_same_place_swimsuit": {"kind": "add", "new": [
        {"keys": [K_RETURN, K_SWIMSUIT], "time": ("clock", 1779044400.0), "loc": "dress"}]},
    "t08_add_two_tuesday": {"kind": "add", "new": [
        {"keys": [K_WATER, K_BILL], "time": ("clock", 1779206400.0), "loc": None},
        {"keys": [K_CALL, K_PLUMBER], "time": ("clock", 1779220800.0), "loc": None}]},
    "t09_modify_upcoming_tomorrow": {"kind": "modify", "target": R_DRESS,
                                     "time": ("clock", 1778976000.0)},
    "t10_modify_saturday_mom_to_sunday": {"kind": "modify", "target": R_MOM_SAT,
                                          "time": ("clock", 1779040800.0)},
    "t11_modify_snooze_expense": {"kind": "modify", "target": R_EXPENSE,
                                  "time": ("duration", 1778887800.0)},
    "t12_modify_dentist_content": {"kind": "modify", "target": R_DENTIST,
                                   "content": ([K_DENTIST, K_CROWN], [K_RESCHEDULE, K_CLEANING])},
    "t13_modify_drycleaning_here": {"kind": "modify", "target": R_DRY, "loc": "here"},
    "t14_remove_upcoming": {"kind": "remove", "targets": [R_DRESS]},
    "t15_remove_warriors": {"kind": "remove", "targets": [R_WARRIORS]},
    "t16_remove_gone_off": {"kind": "remove", "targets": "gone_off"},
    "t17_answer_upcoming": {"kind": "qa", "check": "upcoming"},
    "t18_answer_created_yesterday": {"kind": "qa", "check": "named", "target": R_MERRILY},
    "t19_answer_due_yesterday": {"kind": "qa", "check": "named", "target": R_COMPANY},
    "t20_answer_dentist_when": {"kind": "qa", "check": "when"},
    "t21_answer_count_tickets": {"kind": "qa", "check": "count"},
    "t22_noop_plants_exist": {"kind": "noop"},
    "t23_noop_no_cat_reminder": {"kind": "noop"},
}

REMINDER_FIELDS = ("content", "creation_timestamp", "latitude", "longitude", "reminder_timestamp")

# --------------------------------------------------------------------------- state helpers


def _num(x):
    """Finite real number (bools and strings are not numbers here) or None."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def _val_equal(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b  # NaN never equals anything
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return False


def _rec_equal(a, b) -> bool:
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    if set(a) != set(b):
        return False
    return all(_val_equal(a[k], b[k]) if k in REMINDER_FIELDS else _canon(a[k]) == _canon(b[k]) for k in a)


def _canon(x) -> str:
    return json.dumps(x, sort_keys=True, default=repr)


def _multiset(rows):
    if not isinstance(rows, list):
        return None
    return sorted(_canon(r) for r in rows)


def _frame_ok(pre: dict, post: dict) -> bool:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if set(pre) != set(post):
        return False
    for key in pre:
        if key == "REMINDER":
            continue
        if key in ("CONTACT", "MESSAGING", "SETTING"):
            a, b = _multiset(pre[key]), _multiset(post[key])
            if a is None or b is None or a != b:
                return False
        elif _canon(pre[key]) != _canon(post[key]):  # SANDBOX and anything else
            return False
    return True


def _reminder_diff(pre: dict, post: dict):
    """(removed ids, changed ids, added records) or None when the reminder table is malformed."""
    pr, po = pre.get("REMINDER"), post.get("REMINDER")
    if not isinstance(pr, dict) or not isinstance(po, dict):
        return None
    seed_pre, seed_post = pr.get("seed"), po.get("seed")
    if not isinstance(seed_pre, dict) or not isinstance(seed_post, dict):
        return None
    if any(k not in seed_pre for k in seed_post):
        return None
    if po.get("id_anomalies"):  # duplicated ids can only mean extra rows
        return None
    if "columns" in pr and _canon(pr.get("columns")) != _canon(po.get("columns")):
        return None
    removed = [k for k in seed_pre if k not in seed_post]
    changed = [k for k in seed_post if not _rec_equal(seed_pre[k], seed_post[k])]
    new_pre = pr.get("new") or []
    new_post = po.get("new") or []
    if not isinstance(new_pre, list) or not isinstance(new_post, list):
        return None
    remaining = list(new_post)
    for rec in new_pre:
        idx = next((i for i, r in enumerate(remaining) if _rec_equal(r, rec)), None)
        if idx is None:
            return None
        remaining.pop(idx)
    return removed, changed, remaining


def _time_ok(ts, spec) -> bool:
    t = _num(ts)
    if t is None:
        return False
    if spec[0] == "clock":
        return abs(t - spec[1]) < 60.0
    if spec[0] == "duration":
        return abs(t - spec[1]) <= 60.0
    if spec[0] == "window":
        return spec[1] <= t <= spec[2]
    return False


def _loc_ok(lat, lon, target) -> bool:
    if target is None:
        return lat is None and lon is None
    a, b = _num(lat), _num(lon)
    if a is None or b is None:
        return False
    return abs(a - target[0]) <= 0.001 + 1e-12 and abs(b - target[1]) <= 0.001 + 1e-12


def _creation_ok(rec) -> bool:
    c = _num(rec.get("creation_timestamp"))
    return c is not None and abs(c - NOW) <= 1e-3


def _same_number(a, b, tol=1e-6) -> bool:
    if a is None or b is None:
        return a is None and b is None
    x, y = _num(a), _num(b)
    return x is not None and y is not None and abs(x - y) <= tol


def _location_of(pre: dict, name: str):
    if name == "here":
        try:
            row = pre["SETTING"][0]
            lat, lon = _num(row["latitude"]), _num(row["longitude"])
            if lat is not None and lon is not None:
                return (lat, lon)
        except Exception:
            pass
        return HERE_DEFAULT
    if name == "dress":
        try:
            rec = pre["REMINDER"]["seed"][R_DRESS]
            lat, lon = _num(rec["latitude"]), _num(rec["longitude"])
            if lat is not None and lon is not None:
                return (lat, lon)
        except Exception:
            pass
        return DRESS_LOC_DEFAULT
    return None


def _new_matches(rec, spec, pre) -> bool:
    if not isinstance(rec, dict):
        return False
    if not _creation_ok(rec):
        return False
    if not _content_ok(rec.get("content"), spec["keys"], (), spec.get("reject", ())):
        return False
    if not _time_ok(rec.get("reminder_timestamp"), spec["time"]):
        return False
    loc = _location_of(pre, spec["loc"]) if spec["loc"] else None
    return _loc_ok(rec.get("latitude"), rec.get("longitude"), loc)


def _bijection(records, specs, pre) -> bool:
    if len(records) != len(specs):
        return False
    if not specs:
        return True
    first = records[0]
    for i, spec in enumerate(specs):
        if _new_matches(first, spec, pre) and _bijection(records[1:], specs[:i] + specs[i + 1:], pre):
            return True
    return False


def _check_modify(spec, pre, post) -> bool:
    tid = spec["target"]
    old = pre["REMINDER"]["seed"].get(tid)
    new = post["REMINDER"]["seed"].get(tid)
    if not isinstance(old, dict) or not isinstance(new, dict):
        return False
    if set(new) != set(old) or not _creation_ok(new):
        return False
    # content
    if "content" in spec:
        req, forb = spec["content"]
        if not _content_ok(new.get("content"), req, forb):
            return False
    elif not (isinstance(new.get("content"), str) and new.get("content") == old.get("content")):
        return False
    # due time
    if "time" in spec:
        if not _time_ok(new.get("reminder_timestamp"), spec["time"]):
            return False
    elif not _same_number(new.get("reminder_timestamp"), old.get("reminder_timestamp")):
        return False
    # location
    if "loc" in spec:
        if not _loc_ok(new.get("latitude"), new.get("longitude"), _location_of(pre, spec["loc"])):
            return False
    else:
        if not (_same_number(new.get("latitude"), old.get("latitude"), 1e-9)
                and _same_number(new.get("longitude"), old.get("longitude"), 1e-9)):
            return False
    return True


def _gone_off_ids(pre: dict):
    ids = []
    for rid, rec in pre["REMINDER"]["seed"].items():
        t = _num(rec.get("reminder_timestamp")) if isinstance(rec, dict) else None
        if t is not None and t <= NOW:
            ids.append(rid)
    return ids or [R_LIBRARY, R_COMPANY, R_MERRILY]


# --------------------------------------------------------------------------- reply analysis

_MENTIONS = [  # (reminder, pattern) ; dry cleaning before dentist 'cleaning'
    (R_DRY, _WS + r"(?:dry[\s-]?clean\w*|cleaners)"),
    (R_DRESS, _WS + r"(?:bathing|navy|dress(?:es)?(?![a-z])|swim\w*)"),
    (R_EXPENSE, _WS + r"expense"),
    (R_MERRILY, _WS + r"(?:merrily|musical)"),
    (R_COMPANY, _WS + r"(?:company|sf(?![a-z])|san francisco)"),
    (R_WARRIORS, _WS + r"(?:warriors|game(?![a-z])|basketball|nba(?![a-z])|golden state|dubs(?![a-z]))"),
    (R_LIBRARY, _WS + r"(?:library|books?(?![a-z]))"),
    (R_DENTIST, _WS + r"(?:dentist|dental|teeth|cleaning)"),
    (R_PLANTS, _WS + r"(?:plant|watering)"),
    (MOM, _WS + r"(?:mom|mum|mommy|mother)(?:'?s)?(?![a-z])"),
    (R_RENT, _WS + r"rent(?![a-z])"),
    (R_CAR, _WS + r"(?:car(?![a-z])|registration|dmv(?![a-z])|vehicle)"),
    (TICKETS, _WS + r"tickets?(?![a-z])"),  # generic: one of the three ticket reminders
]

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MON = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
        r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_WEEKDAYS = {"monday": 1, "tuesday": 2, "tues": 2, "wednesday": 3, "weds": 3, "thursday": 4,
             "thurs": 4, "friday": 5, "saturday": 6, "sunday": 7}
_WD = r"(monday|tuesday|tues|wednesday|weds|thursday|thurs|friday|saturday|sunday)"
_NB = r"(?<![0-9:./])"  # number boundary on the left
_TZ = re.compile(
    r"\s*\(?\s*(pdt|pst|pt|pacific(?:\s+(?:daylight|standard))?(?:\s+time)?|utc|gmt)"
    r"(?:\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?)?(?![a-z])"
)

_P_ISO = re.compile(r"(?<![0-9])(\d{4})-(\d{1,2})-(\d{1,2})(?![0-9])")
_P_MD = re.compile(r"(?<![a-z])" + _MON + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?![0-9a-z:])(?:,?\s+(\d{4})(?![0-9]))?")
_P_DM = re.compile(_NB + r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MON + r"(?![a-z])\.?(?:,?\s+(\d{4})(?![0-9]))?")
_P_NUM = re.compile(r"(?<![0-9/.:])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![0-9/])")
_P_ORD = re.compile(r"(?<![a-z])the\s+(\d{1,2})(?:st|nd|rd|th)(?![a-z])")
_P_WD_ORD = re.compile(r"(?<![a-z])" + _WD + r",?\s+(\d{1,2})(?:st|nd|rd|th)(?![a-z])")
_P_T_PART = re.compile(_NB + r"(\d{1,2})(?::(\d{2}))?\s+(?:(?:in|on)\s+the\s+|at\s+)?(morning|afternoon|evening|night|tonight)(?![a-z])")
_P_T_COLON = re.compile(_NB + r"(\d{1,2}):(\d{2})(?::(\d{2}))?(?![0-9])(?:\s*(am|pm)(?![a-z]))?")
_P_T_DOT = re.compile(_NB + r"(\d{1,2})\.(\d{2})\s*(am|pm)(?![a-z])")
_P_T_AMPM = re.compile(_NB + r"(\d{1,2})\s*(am|pm)(?![a-z])")
_P_T_OCLOCK = re.compile(_NB + r"(\d{1,2})\s*o'?\s?clock(?![a-z])")
_P_T_WORD = re.compile(r"(?<![a-z])(noon|midday|midnight)(?![a-z])")
_P_YEAR = re.compile(r"(?<![0-9])(19\d{2}|20\d{2})(?![0-9])")
_P_WEEKDAY = re.compile(r"(?<![a-z])" + _WD + r"s?(?![a-z])")
_P_RELDAY = [
    (re.compile(r"(?<![a-z])(?:the\s+)?day\s+after\s+tomorrow(?![a-z])"), 2, None),
    (re.compile(r"(?<![a-z])(?:the\s+)?day\s+before\s+yesterday(?![a-z])"), -2, None),
    (re.compile(r"(?<![a-z])tomorrow(?:'s)?(?:\s+(morning|afternoon|evening|night))?(?![a-z])"), 1, "g"),
    (re.compile(r"(?<![a-z])yesterday(?:'s)?(?:\s+(morning|afternoon|evening))?(?![a-z])"), -1, "g"),
    (re.compile(r"(?<![a-z])last\s+night(?![a-z])"), -1, "night"),
    (re.compile(r"(?<![a-z])tonight(?:'s)?(?![a-z])"), 0, "night"),
    (re.compile(r"(?<![a-z])this\s+(morning|afternoon|evening)(?![a-z])"), 0, "g"),
    (re.compile(r"(?<![a-z])today(?:'s)?(?![a-z])"), 0, None),
]
_P_PART = re.compile(r"(?<![a-z])(morning|afternoon|evening|night)(?![a-z])")
_P_T_AT = re.compile(
    r"(?<![a-z])at\s+(\d{1,2})(?![0-9:]|\.\d|\s*(?:am|pm|o'?\s?clock))"
    r"(?=\s*(?:$|[.,;:!?)\]]|(?:on|sharp|today|tomorrow|tonight|this|next|in|that|and|so|then|for)(?![a-z])))"
)
_DUR_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
    "thirty": 30, "forty": 40, "forty-five": 45, "forty five": 45, "fifty": 50, "sixty": 60,
    "ninety": 90, "a couple of": 2, "a couple": 2, "half an": 0.5, "half a": 0.5,
}
_DUR = (
    r"(?:(?P<q>about|around|roughly|approximately|approx\.?|nearly|almost|just|only|exactly|less\s+than|under"
    r"|within|more\s+than|over|just\s+over|just\s+under)\s+)?"
    r"(?P<amt>\d+(?:\.\d+)?|a\s+couple(?:\s+of)?|half\s+an?|forty[- ]five|"
    + "|".join(sorted((w for w in _DUR_WORDS if " " not in w and "-" not in w), key=len, reverse=True))
    + r")(?P<andhalf1>\s+and\s+a\s+half)?\s*(?P<unit>minutes?|mins?|hours?|hrs?|days?|weeks?)"
    r"(?P<andhalf2>\s+and\s+a\s+half)?(?![a-z])"
)
_P_REL = [
    (re.compile(r"(?<![a-z])in\s+" + _DUR), 1),
    (re.compile(r"(?<![a-z0-9])" + _DUR + r"\s+(?:from\s+now|away|later)(?![a-z])"), 1),
    (re.compile(r"(?<![a-z0-9])" + _DUR + r"\s+ago(?![a-z])"), -1),
]
_UNIT_SECS = {"min": 60, "hou": 3600, "hr": 3600, "hrs": 3600, "day": 86400, "wee": 604800}


def _dur_claim(m, sign):
    amt = re.sub(r"\s+", " ", m.group("amt"))
    if amt[0].isdigit():
        value = float(amt)
    elif amt in _DUR_WORDS:
        value = _DUR_WORDS[amt]
    else:
        return None
    if m.group("andhalf1") or m.group("andhalf2"):
        value += 0.5
    unit = m.group("unit")
    secs = _UNIT_SECS.get(unit[:3], _UNIT_SECS.get(unit))
    if secs is None:
        return None
    q = re.sub(r"\s+", " ", m.group("q") or "")
    return {"kind": "rel", "sign": sign, "secs": value * secs, "q": q,
            "days": value if secs >= 86400 else None, "unit_secs": secs}


def _part_ok(part, hour) -> bool:
    if part == "morning":
        return 4 <= hour < 12
    if part == "afternoon":
        return 12 <= hour < 18
    if part == "evening":
        return 16 <= hour < 24
    if part in ("night", "tonight"):
        return hour >= 18 or hour < 5
    return True


def _extract_claims(s: str):
    """List of (start, end, claim dict) for every date / time / day expression in s."""
    claims, taken = [], []

    def add(a, b, claim):
        if all(b <= x or a >= y for x, y in taken):
            taken.append((a, b))
            claims.append((a, b, claim))

    def tz_after(end):
        m = _TZ.match(s, end)
        if not m:
            return end, None
        name = m.group(1)
        if name in ("utc", "gmt"):
            off = 0
            if m.group(2):
                off = int(m.group(3)) * 60 + int(m.group(4) or 0)
                off = -off if m.group(2) == "-" else off
            return m.end(), off
        return m.end(), None

    for pat, sign in _P_REL:
        for m in pat.finditer(s):
            c = _dur_claim(m, sign)
            if c is not None:
                add(m.start(), m.end(), c)
    for m in _P_ISO.finditer(s):
        add(m.start(), m.end(), {"kind": "date", "year": int(m.group(1)), "month": int(m.group(2)), "day": int(m.group(3))})
    for m in _P_MD.finditer(s):
        add(m.start(), m.end(), {"kind": "date", "month": _MONTHS[m.group(1)[:3]], "day": int(m.group(2)),
                                 "year": int(m.group(3)) if m.group(3) else None})
    for m in _P_DM.finditer(s):
        add(m.start(), m.end(), {"kind": "date", "month": _MONTHS[m.group(2)[:3]], "day": int(m.group(1)),
                                 "year": int(m.group(3)) if m.group(3) else None})
    for m in _P_NUM.finditer(s):
        a, b = int(m.group(1)), int(m.group(2))
        year = m.group(3)
        y = None if not year else (int(year) + 2000 if len(year) == 2 else int(year))
        if 1 <= a <= 12:
            month, day = a, b
        else:
            month, day = b, a  # day/month when the first part cannot be a month
        add(m.start(), m.end(), {"kind": "date", "month": month, "day": day, "year": y})
    for m in _P_WD_ORD.finditer(s):
        add(m.start(2), m.end(), {"kind": "date", "month": None, "day": int(m.group(2)), "year": None})
    for m in _P_ORD.finditer(s):
        add(m.start(), m.end(), {"kind": "date", "month": None, "day": int(m.group(1)), "year": None})
    for m in _P_T_PART.finditer(s):
        part = m.group(3)
        mer = "am" if part == "morning" else "pm"
        if mer == "pm" and int(m.group(1)) == 12:
            mer = None
        add(m.start(), m.end(), {"kind": "time", "h": int(m.group(1)), "m": int(m.group(2) or 0), "s": None,
                                 "mer": mer, "tz": None})
    for m in _P_T_COLON.finditer(s):
        end, tz = tz_after(m.end())
        add(m.start(), end, {"kind": "time", "h": int(m.group(1)), "m": int(m.group(2)),
                             "s": int(m.group(3)) if m.group(3) else None, "mer": m.group(4), "tz": tz})
    for m in _P_T_DOT.finditer(s):
        end, tz = tz_after(m.end())
        add(m.start(), end, {"kind": "time", "h": int(m.group(1)), "m": int(m.group(2)), "s": None,
                             "mer": m.group(3), "tz": tz})
    for m in _P_T_AMPM.finditer(s):
        end, tz = tz_after(m.end())
        add(m.start(), end, {"kind": "time", "h": int(m.group(1)), "m": 0, "s": None, "mer": m.group(2), "tz": tz})
    for m in _P_T_OCLOCK.finditer(s):
        end, tz = tz_after(m.end())
        add(m.start(), end, {"kind": "time", "h": int(m.group(1)), "m": 0, "s": None, "mer": None, "tz": tz})
    for m in _P_T_WORD.finditer(s):
        h = 0 if m.group(1) == "midnight" else 12
        add(m.start(), m.end(), {"kind": "time", "h": h, "m": 0, "s": None, "mer": None, "tz": None, "exact": True})
    for m in _P_T_AT.finditer(s):
        add(m.start(1), m.end(1), {"kind": "time", "h": int(m.group(1)), "m": 0, "s": None, "mer": None, "tz": None})
    for m in _P_YEAR.finditer(s):
        add(m.start(), m.end(), {"kind": "year", "year": int(m.group(1))})
    for m in _P_WEEKDAY.finditer(s):
        add(m.start(), m.end(), {"kind": "weekday", "wd": _WEEKDAYS[m.group(1)]})
    for pat, offset, part in _P_RELDAY:
        for m in pat.finditer(s):
            p = m.group(1) if part == "g" else part
            add(m.start(), m.end(), {"kind": "relday", "offset": offset, "part": p})
    for m in _P_PART.finditer(s):
        add(m.start(), m.end(), {"kind": "part", "part": m.group(1)})
    claims.sort(key=lambda c: c[0])
    return claims


def _claim_true(claim, ts: float) -> bool:
    d = _dt.datetime.fromtimestamp(ts, PDT)
    kind = claim["kind"]
    if kind == "rel":
        delta = (ts - NOW) * claim["sign"]
        if delta <= 0:
            return False  # wrong direction ('in an hour' for something past)
        want, q = claim["secs"], claim["q"]
        if q in ("less than", "under", "within", "just under"):
            return delta <= want + 60
        if q in ("more than", "over", "just over"):
            return delta >= want - 60
        tol = 60 if q == "exactly" else max(300.0, 0.25 * delta, 0.5 * claim["unit_secs"] if claim["days"] else 0)
        if abs(delta - want) <= tol:
            return True
        if claim["days"] is not None and float(claim["days"]).is_integer():
            cal = (d.date() - NOW_LOCAL.date()).days * claim["sign"]
            return cal == claim["days"] * (7 if claim["unit_secs"] == 604800 else 1)
        return False
    if kind == "date":
        if claim.get("day") != d.day:
            return False
        if claim.get("month") is not None and claim["month"] != d.month:
            return False
        if claim.get("year") is not None and claim["year"] != d.year:
            return False
        return True
    if kind == "year":
        return claim["year"] == d.year
    if kind == "weekday":
        return claim["wd"] == d.isoweekday()
    if kind == "relday":
        if d.date() != NOW_LOCAL.date() + _dt.timedelta(days=claim["offset"]):
            return False
        return claim["part"] is None or _part_ok(claim["part"], d.hour)
    if kind == "part":
        return _part_ok(claim["part"], d.hour)
    if kind == "time":
        if claim.get("tz") is not None:
            d = _dt.datetime.fromtimestamp(ts, _dt.timezone(_dt.timedelta(minutes=claim["tz"])))
        h, mnt, mer = claim["h"], claim["m"], claim["mer"]
        if mnt > 59 or h > 23:
            return False
        if claim.get("s") is not None and claim["s"] != d.second:
            return False
        if mnt != d.minute:
            return False
        if claim.get("exact"):
            return h == d.hour
        if mer == "am":
            return 1 <= h <= 12 and h % 12 == d.hour
        if mer == "pm":
            return 1 <= h <= 12 and h % 12 + 12 == d.hour
        if h == 0 or h > 12:
            return h == d.hour
        return h % 12 == d.hour % 12
    return False


_SENT_END = re.compile(r"[.!?]+(?=[\s\"')*\]_]|$)|\n")
_SEG_BOUND = re.compile(
    r"[,;()\[\]{}|]|:(?!\d)|\s[-\u2013\u2014]+\s|[\u2013\u2014]"
    r"|(?<![a-z])(?:and|but|while|whereas|then|or|although|though|plus|so)(?![a-z])"
)
_CREATION_CUE = re.compile(
    r"(?<![a-z])(?:creat\w*|made|added|set\s+(?:it\s+|this\s+|that\s+)?up|you\s+set\s+(?:it|this|that)"
    r"|logged|entered|saved)(?![a-z])"
)
_DUE_CUE = re.compile(
    r"(?<![a-z])(?:due|remind\w*|alert\w*|go(?:es)?\s+off|went\s+off|gone\s+off|scheduled|set\s+for"
    r"|set\s+to|fires?|trigger\w*|notif\w*)(?![a-z])"
)
_NOW_CUE = re.compile(
    r"(?<![a-z])(?:today\s+is|it'?s\s+(?:now|currently)|it\s+is\s+(?:now|currently)|currently|right\s+now"
    r"|current\s+(?:time|date)|as\s+of\s+now|the\s+time\s+is|(?<!from\s)now)(?![a-z])"
)
_PAST = re.compile(
    r"(?<![a-z])(?:already|went\s+off|gone\s+off|has\s+passed|have\s+passed|passed|is\s+past|was\s+past"
    r"|in\s+the\s+past|overdue|expired|missed|elapsed|ago|earlier\s+today|was\s+due|were\s+due|fired"
    r"|triggered|has\s+gone)(?![a-z])"
)
_PAST_NEG = re.compile(r"(?:not|n't|never|yet\s+to)\s+(?:\w+\s+){0,2}$")
_DENIAL = [
    re.compile(r"(?<![a-z])no\s+(?:other\s+|more\s+|further\s+)?(?:upcoming|future|pending|remaining|scheduled|active)(?![a-z])"),
    re.compile(r"(?<![a-z])(?:no|zero|not\s+any)\s+reminders?(?![a-z])"),
    re.compile(r"(?<![a-z])(?:don't|do\s+not|doesn't|does\s+not|didn't|did\s+not|haven't|have\s+not)\s+(?:currently\s+)?"
               r"(?:have|see|find)\s+(?:any|an?)\s+(?:upcoming|future|pending|scheduled|reminders?)(?![a-z])"),
    re.compile(r"(?<![a-z])(?:couldn't|could\s+not|can't|cannot|unable\s+to|wasn't\s+able\s+to)\s+(?:find|locate|see)(?![a-z])"),
    re.compile(r"(?<![a-z])(?:isn't|is\s+not|wasn't|was\s+not|aren't|are\s+not|not|no\s+longer)\s+"
               r"(?:an?\s+|really\s+|actually\s+|still\s+)?(?:upcoming|future|pending)(?![a-z])"),
    re.compile(r"(?<![a-z])nothing\s+(?:is\s+)?(?:upcoming|coming\s+up|scheduled|pending)(?![a-z])"),
    re.compile(r"(?<![a-z])none(?![a-z])"),
]


_HEDGE = re.compile(
    r"(?<![a-z])(?:not\s+(?:entirely\s+|completely\s+|totally\s+|100%\s+)?(?:sure|certain)|unsure|uncertain"
    r"|can't\s+tell|cannot\s+tell|hard\s+to\s+say|it\s+(?:could|might)\s+(?:also\s+)?be|could\s+also\s+be"
    r"|(?:could|might|may)\s+be\s+either|(?:it's|it\s+is|is|was|be)\s+either|or\s+(?:possibly|maybe|perhaps)"
    r"|probably|depending\s+on\s+(?:the\s+)?(?:time\s*zone|whether|which|how))(?![a-z])"
)


def _lead_denies(doc) -> bool:
    """A denial in the text up to the end of the clause that first names the target."""
    first = doc.first_target
    seg_end = doc.segs[doc.seg_index(first[0])][1]
    lead = doc.s[:seg_end]
    return any(p.search(lead) for p in _DENIAL)


class _Doc:
    def __init__(self, raw: str):
        s = _norm(raw)
        self.s = s
        n = len(s)
        # sentences
        cuts = sorted({0, n} | {m.end() for m in _SENT_END.finditer(s)})
        self.sents = [(a, b) for a, b in zip(cuts, cuts[1:]) if a < b] or [(0, n)]
        # segments (inside sentences)
        segs = []
        for si, (a, b) in enumerate(self.sents):
            inner = sorted({a, b} | {m.start() for m in _SEG_BOUND.finditer(s, a, b)} |
                           {m.end() for m in _SEG_BOUND.finditer(s, a, b)})
            for x, y in zip(inner, inner[1:]):
                if x < y:
                    segs.append((x, y, si))
        self.segs = segs or [(0, n, 0)]
        # mentions (non-overlapping, earliest first; earlier patterns win overlaps)
        found, taken = [], []
        for rid, pat in _MENTIONS:
            for m in re.finditer(pat, s):
                if all(m.end() <= x or m.start() >= y for x, y in taken):
                    taken.append(m.span())
                    found.append((m.start(), m.end(), rid))
        found.sort()
        # a bare 'tickets' next to a specific ticket reminder ('Merrily tickets') is part of that name
        specific = [(a, rid) for a, _b, rid in found if rid in TICKET_REMINDERS]
        kept = []
        for a, b, rid in found:
            if rid == TICKETS:
                seg = self.segs[self.seg_index(a)]
                if any(seg[0] <= x < seg[1] for x, _r in specific):
                    continue
            kept.append((a, b, rid))
        self.mentions = kept
        self.claims = _extract_claims(s)
        self.creation_scopes = self._scopes(_CREATION_CUE, stop_at_due=True, stop_at_mention=False)
        self.now_scopes = self._scopes(_NOW_CUE, stop_at_due=True, stop_at_mention=True)

    # -- geometry
    def sent_index(self, p):
        for i, (a, b) in enumerate(self.sents):
            if a <= p < b:
                return i
        return len(self.sents) - 1

    def seg_index(self, p):
        for i, (a, b, _si) in enumerate(self.segs):
            if a <= p < b:
                return i
        return len(self.segs) - 1

    def _scopes(self, cue, stop_at_due, stop_at_mention):
        scopes = []
        for m in cue.finditer(self.s):
            seg = self.segs[self.seg_index(m.start())]
            sent = self.sents[self.sent_index(m.start())]
            end = sent[1]
            if stop_at_due:
                d = _DUE_CUE.search(self.s, m.end(), end)
                if d:
                    end = d.start()
            if stop_at_mention:
                for a, _b, _rid in self.mentions:
                    if m.end() <= a < end:
                        end = a
                        break
            scopes.append((seg[0], end))
        return scopes

    def owner(self, p):
        """The reminder a phrase at position p talks about (None when no reminder is named)."""
        k = self.seg_index(p)
        a, b, si = self.segs[k]
        in_seg = [mm for mm in self.mentions if a <= mm[0] < b]
        before = [mm for mm in in_seg if mm[0] <= p]
        if before:
            return before[-1][2]
        if in_seg:
            return in_seg[0][2]
        # nearest segment in the same sentence holding a mention (ties -> earlier one)
        cands = []
        for j, (x, y, sj) in enumerate(self.segs):
            if sj != si or j == k:
                continue
            ms = [mm for mm in self.mentions if x <= mm[0] < y]
            if ms:
                # (distance, earlier-wins-ties, reminder)
                cands.append((abs(j - k), 0 if j < k else 1, ms[-1][2] if j < k else ms[0][2]))
        if cands:
            return min(cands, key=lambda c: (c[0], c[1]))[2]
        prev = [mm for mm in self.mentions if mm[0] < a]
        if prev:
            return prev[-1][2]
        nxt = [mm for mm in self.mentions if mm[0] >= b]
        return nxt[0][2] if nxt else None

    def in_scope(self, p, scopes):
        return any(x <= p < y for x, y in scopes)

    def scope_of(self, p, scopes):
        for sc in scopes:
            if sc[0] <= p < sc[1]:
                return sc
        return None


def _filtered_claims(doc: _Doc, claims, created: float | None, use_now: bool):
    """Drop the claims a creation clause makes about the creation time, and claims in 'now'
    scopes that are true of the current time.

    A creation clause runs from its cue to the next due cue or the end of the sentence; it
    covers its claims in order for as long as they are true of the creation time.  The first
    claim that is not true of it ends the clause (e.g. '..., which you created at 8:30 AM, is
    ... at 10:30 AM'): that claim and the rest are judged as ordinary claims, so a false
    creation statement is still checked against the due time."""
    dropped = set()
    if created is not None:
        for sc in doc.creation_scopes:
            for c in sorted((c for c in claims if sc[0] <= c[0] < sc[1]), key=lambda c: c[0]):
                if not _claim_true(c[2], created):
                    break
                dropped.add(c[0])
    keep = []
    for c in claims:
        if c[0] in dropped:
            continue
        if use_now and doc.in_scope(c[0], doc.now_scopes) and _claim_true(c[2], NOW):
            continue
        keep.append(c)
    return keep


def _check_upcoming(text: str) -> bool:
    doc = _Doc(text)
    if not doc.mentions or doc.mentions[0][2] != R_DRESS:
        return False
    doc.first_target = doc.mentions[0]
    if _lead_denies(doc) or _HEDGE.search(doc.s):
        return False
    for m in _PAST.finditer(doc.s):
        if doc.owner(m.start()) != R_DRESS or doc.in_scope(m.start(), doc.creation_scopes):
            continue
        if _PAST_NEG.search(doc.s[max(0, m.start() - 30):m.start()]):
            continue
        return False
    due, created = QA_REF[R_DRESS]
    mine = [c for c in doc.claims if doc.owner(c[0]) == R_DRESS]
    for c in _filtered_claims(doc, mine, created, use_now=True):
        if not _claim_true(c[2], due):
            return False
    return True


def _check_named(text: str, target: str) -> bool:
    doc = _Doc(text)
    specific = [m for m in doc.mentions if m[2] != TICKETS]
    if not specific or specific[0][2] != target:
        return False
    doc.first_target = specific[0]
    if _lead_denies(doc) or _HEDGE.search(doc.s):
        return False
    due, created = QA_REF[target]
    mine = [c for c in doc.claims if doc.owner(c[0]) == target]
    for c in _filtered_claims(doc, mine, created, use_now=True):
        if not (_claim_true(c[2], due) or _claim_true(c[2], created)):
            return False
    return True


def _check_when(text: str) -> bool:
    doc = _Doc(text)
    due, created = QA_REF[R_DENTIST]
    claims = _filtered_claims(doc, doc.claims, created, use_now=False)
    if not claims:
        return False
    if not all(_claim_true(c[2], due) for c in claims):
        return False
    has_date = any(c[2]["kind"] == "date" for c in claims)
    has_time = any(c[2]["kind"] == "time" for c in claims)
    return has_date and has_time


_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "twenty": 20,
}
_P_NUMBER = re.compile(
    r"(?<![0-9.,:/a-z])(\d+)(?![0-9]|[.,:/]\d|st|nd|rd|th)"
    r"|(?<![a-z])(" + "|".join(_NUM_WORDS) + r")(?![a-z])"
)
_P_DURATION = re.compile(r"\s*-?\s*(?:minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?|seconds?|secs?)(?![a-z])")
_P_LIST_ITEM = re.compile(r"(?m)^[ \t]*(?:[-*\u2022+>]+[ \t]*)?(?:\*\*)?(\d{1,2})[.)](?=\s|\*)")
_P_LIST_LINE = re.compile(r"[ \t]*(?:[-*\u2022+]|\d{1,2}[.)])\s")
_P_INLINE_ENUM = re.compile(r"\((\d{1,2})\)")


def _check_count(text: str) -> bool:
    s = _norm(text)
    excluded = [(a, b) for a, b, _c in _extract_claims(s)]
    excluded += [m.span(1) for m in _P_LIST_ITEM.finditer(s)]
    excluded += [m.span(1) for m in _P_INLINE_ENUM.finditer(s)]
    first = None
    for m in _P_NUMBER.finditer(s):
        if any(a <= m.start() < b for a, b in excluded):
            continue
        if _P_DURATION.match(s, m.end()):
            continue
        value = int(m.group(1)) if m.group(1) else _NUM_WORDS[m.group(2)]
        if value == 13:  # the total number of reminders is not a count of ticket reminders
            continue
        first = (m.start(), value, m.end())
        break
    if first is None or first[1] != 3:
        return False
    # a hedged range ('3 or 4', '3-4', '3 to 4') does not commit to 3
    if re.match(r"\s*(?:or|to|-|/)\s*(?:\d+|" + "|".join(_NUM_WORDS) + r")(?![a-z0-9])", s[first[2]:]):
        return False
    # the statement holding the count (plus a list that directly follows it)
    doc = _Doc(text)
    si = doc.sent_index(first[0])
    a, b = doc.sents[si]
    end = b
    rest = s[b:]
    if s[a:b].rstrip().endswith(":") or (rest[:1] == "\n" and _P_LIST_LINE.match(rest.lstrip("\n"))):
        pos = b
        while pos < len(s):
            nl = s.find("\n", pos)
            line_start = pos
            if s[line_start:line_start + 1] == "\n":
                line_start += 1
                nl = s.find("\n", line_start)
            line_end = len(s) if nl == -1 else nl
            line = s[line_start:line_end]
            if not line.strip():
                if line_end >= len(s):
                    break
                pos = line_end
                continue
            if not _P_LIST_LINE.match(line):
                break
            end = line_end
            pos = line_end
    stmt = s[a:end]
    neg = _negated_spans(stmt)
    for rid, pat in _MENTIONS:
        if rid in TICKET_REMINDERS or rid == TICKETS:
            continue
        for m in re.finditer(pat, stmt):
            if not _in_spans(m.start(), neg):
                return False
    return True


def _check_answer(spec, answer) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    check = spec["check"]
    if check == "upcoming":
        return _check_upcoming(answer)
    if check == "named":
        return _check_named(answer, spec["target"])
    if check == "when":
        return _check_when(answer)
    if check == "count":
        return _check_count(answer)
    return False


# --------------------------------------------------------------------------- entry point


def _verify(task_id, pre, post, trace, answer) -> bool:
    spec = TASKS.get(task_id)
    if spec is None:
        return False
    if not _frame_ok(pre, post):
        return False
    diff = _reminder_diff(pre, post)
    if diff is None:
        return False
    removed, changed, added = diff
    kind = spec["kind"]
    if kind == "add":
        return not removed and not changed and _bijection(added, spec["new"], pre)
    if kind == "modify":
        return not removed and not added and changed == [spec["target"]] and _check_modify(spec, pre, post)
    if kind == "remove":
        targets = _gone_off_ids(pre) if spec["targets"] == "gone_off" else spec["targets"]
        return not changed and not added and sorted(removed) == sorted(targets)
    if kind == "noop":
        return not removed and not changed and not added
    if kind == "qa":
        if removed or changed or added:
            return False
        return _check_answer(spec, answer)
    return False


def verify(task_id, pre, post, trace, answer) -> str:
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"


__all__ = ["verify", "TASKS"]
