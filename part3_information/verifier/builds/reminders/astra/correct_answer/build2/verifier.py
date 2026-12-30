"""Outcome verifier for the 23 supplied reminder tasks (no runtime I/O).

The reference episodes establish the otherwise unexposed, frozen device clock.
Natural-language checks deliberately recognize concepts, not reference strings.
"""

import json
import math
import re
import unicodedata
from datetime import datetime, timedelta, timezone


_NOW = 1778862600.0  # 2026-05-15 09:30 America/Los_Angeles
_PACIFIC = timezone(timedelta(hours=-7))  # All task dates are in May 2026 (PDT).
_TODAY = datetime(2026, 5, 15).date()
_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
_COLUMNS = _FIELDS | {"reminder_id"}
_TASKS = (
    "t01_add_passport_date", "t02_add_tomorrow_5pm_milk",
    "t03_add_weekday_recycling", "t04_add_in_two_hours_laundry",
    "t05_add_tomorrow_evening_grandma", "t06_add_here_bike",
    "t07_add_same_place_swimsuit", "t08_add_two_tuesday",
    "t09_modify_upcoming_tomorrow", "t10_modify_saturday_mom_to_sunday",
    "t11_modify_snooze_expense", "t12_modify_dentist_content",
    "t13_modify_drycleaning_here", "t14_remove_upcoming",
    "t15_remove_warriors", "t16_remove_gone_off", "t17_answer_upcoming",
    "t18_answer_created_yesterday", "t19_answer_due_yesterday",
    "t20_answer_dentist_when", "t21_answer_count_tickets",
    "t22_noop_plants_exist", "t23_noop_no_cat_reminder",
)


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _near(a, b, tolerance=1.0):
    return _number(a) and _number(b) and abs(a - b) <= tolerance


def _text(s):
    s = unicodedata.normalize("NFKC", s).casefold()
    s = s.replace("’", "'").replace("–", "-").replace("—", " - ")
    s = re.sub(r"\b([ap])\s*\.?\s*m\.?\b", r"\1m", s)
    return re.sub(r"[^\S\n]+", " ", s.replace("*", "").replace("_", " ")).strip()


def _words(s):
    return " ".join(re.findall(r"[a-z0-9]+", _text(s)))


def _has(s, pattern):
    return re.search(r"\b(?:" + pattern + r")\b", s) is not None


def _intent(s, kind):
    """Recognize the requested action, including common terse reminder titles."""
    t = _words(s)
    t = re.sub(r"^(?:remind me to |remember to |(?:do not|don t) forget to )", "", t)
    # A negative clarification of the obsolete dentist purpose is harmless.
    if kind == "crown":
        t = re.split(r"\b(?:not|instead of|rather than)\b", t)[0]
    if not t or _has(t, r"never|cancel(?:led)?|delete|skip|avoid|ignore|forget|don t|do not|not to"):
        return False
    if _has(t, "not|no"):
        return False
    if re.search(r"\b(?:and|then|also|plus)\s+(?:to\s+)?(?:buy|sell|pay|call|email|text|delete|cancel|feed|water|return|renew|lock|unlock|poison|harm)\b", t):
        return False
    objects = {
        "passport": r"passport", "milk": r"chocolate|choc",
        "recycling": r"recycl\w*", "laundry": r"laundry|clothes|clothing|wash|washing|load",
        "grandma": r"grandma|grandmother|granny|gran|nana|nan",
        "bike": r"bike|bicycle|cycle", "swimsuit": r"swim\s*suit|swimwear|bathing\s+(?:suit|dress|costume)|swimming\s+(?:suit|costume)",
        "water": r"water", "plumber": r"plumber|plumbing", "crown": r"crown",
    }
    if not _has(t, objects[kind]):
        return False
    forbidden = {
        "passport": r"apply|application|cancel|destroy|sell",
        "milk": r"sell|return|drink|discard|throw|plain|white",
        "recycling": r"burn|buy|sell|bring in",
        "laundry": r"hang|fold|iron|laundromat|dry clean",
        "grandma": r"email|text|visit|message",
        "bike": r"unlock|sell|buy|ride",
        "swimsuit": r"buy|purchase|sell|wear|wash",
        "water": r"cancel|dispute|ignore",
        "plumber": r"email|text|cancel",
        "crown": r"reschedul\w*|cleaning|cancel|email|text",
    }
    if _has(t, forbidden[kind]):
        return False
    if kind == "passport":
        return _has(t, r"renew\w*|extend\w*|extension")
    if kind == "milk":
        return _has(t, r"(?:chocolate|choc)\s+(?:(?:flavou?red|dairy|oat|almond|soy)\s+)?milk|milk\s+(?:chocolate|choc)")
    if kind == "recycling":
        return _has(t, r"out|curb|curbside|pick\s*up|collect\w*|take|put|bring|set|drop\w*|empty") or bool(re.fullmatch(r"(?:the )?recycl\w*(?: bins?)?", t))
    if kind == "laundry":
        if _has(t, r"from (?:the )?dryer|out of (?:the )?dryer"):
            return False
        return _has(t, r"(?:to|into|in) (?:the |a |my )?dryer|tumble\s*dry\w*")
    if kind in ("grandma", "plumber"):
        return _has(t, r"call\w*|phone|phon\w*|ring|rang|telephone|contact\w*|speak|talk")
    if kind == "bike":
        return _has(t, r"lock\w*|secur\w*")
    if kind == "swimsuit":
        return _has(t, r"return\w*|take\s+(?:\w+\s+){0,4}back|bring\s+(?:\w+\s+){0,4}back|give\s+(?:\w+\s+){0,4}back")
    if kind == "water":
        return _has(t, r"bill|utility|utilities") and _has(t, r"pay\w*|settle|payment")
    return _has(t, r"call\w*|phone|ring") or (_has(t, r"dentist|dental") and _has(t, r"contact\w*|discuss\w*|speak|talk"))


def _identity(s, kind):
    t = _words(s)
    return {
        "dress": lambda: _has(t, r"bathing\s+(?:dress|suit)|swim\s*(?:dress|suit)") or
            (_has(t, r"navy|blue") and _has(t, r"swim\w*|bathing\s+suit|dress")),
        "merrily": lambda: _has(t, "merrily"),
        "company": lambda: _has(t, "company") and _has(t, "sf|san francisco|ticket\w*|show|musical"),
        "warriors": lambda: _has(t, "warriors?"),
        "dentist": lambda: _has(t, "dentist|dental"),
        "expense": lambda: _has(t, "expense") and _has(t, "report"),
        "dry": lambda: _has(t, r"dry\s*clean\w*"),
        "mom": lambda: _has(t, "mom|mother|mum") and _has(t, "call|phone|ring"),
        "plants": lambda: _has(t, "water\w*") and _has(t, "plant\w*"),
        "books": lambda: _has(t, "library") and _has(t, "book\w*"),
        "rent": lambda: _has(t, "rent"),
        "car": lambda: _has(t, "car|vehicle") and _has(t, "registration"),
    }[kind]()


def _row(row):
    if not isinstance(row, dict) or not _FIELDS <= row.keys() or row.keys() - _COLUMNS:
        raise ValueError("invalid reminder record")
    if not isinstance(row["content"], str) or not row["content"].strip():
        raise ValueError("invalid reminder content")
    for field in ("creation_timestamp", "reminder_timestamp"):
        if not _number(row[field]):
            raise ValueError("invalid timestamp")
    for field, limit in (("latitude", 90), ("longitude", 180)):
        if row[field] is not None and (not _number(row[field]) or abs(row[field]) > limit):
            raise ValueError("invalid coordinate")
    if (row["latitude"] is None) != (row["longitude"] is None):
        raise ValueError("incomplete coordinate pair")
    if "reminder_id" in row and (not isinstance(row["reminder_id"], str) or not row["reminder_id"]):
        raise ValueError("invalid identifier")
    return {k: row[k] for k in _FIELDS}


def _reminders(state):
    table = state["REMINDER"]
    if not isinstance(table, dict) or set(table) != {"columns", "id_anomalies", "seed", "new"}:
        raise ValueError("invalid reminder table")
    if not isinstance(table["columns"], list) or len(table["columns"]) != 6 or set(table["columns"]) != _COLUMNS:
        raise ValueError("invalid columns")
    if table["id_anomalies"] != [] or not isinstance(table["seed"], dict) or not isinstance(table["new"], list):
        raise ValueError("invalid identifiers/table")
    result = {}
    for key, row in table["seed"].items():
        if not isinstance(key, str) or not key:
            raise ValueError("invalid seed id")
        if row is not None:  # Also accept explicit deletion tombstones.
            if row.get("reminder_id", key) != key:
                raise ValueError("inconsistent id")
            result[key] = _row(row)
    anonymous = []
    for row in table["new"]:
        parsed = _row(row)
        key = row.get("reminder_id")
        if key is None:
            anonymous.append(parsed)
        elif key in result:
            raise ValueError("duplicate id")
        else:
            result[key] = parsed
    return result, anonymous


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def _collateral(pre, post):
    if set(pre) != set(post) or not {"REMINDER", "CONTACT", "MESSAGING", "SETTING", "SANDBOX"} <= pre.keys():
        return False
    for key in pre:
        if key in ("REMINDER", "SANDBOX"):
            continue
        a, b = pre[key], post[key]
        if key in ("CONTACT", "MESSAGING", "SETTING"):
            if not isinstance(a, list) or not isinstance(b, list):
                return False
            if sorted(map(_canonical, a)) != sorted(map(_canonical, b)):
                return False
        elif _canonical(a) != _canonical(b):
            return False
    return True


def _bag(rows):
    return sorted(map(_canonical, rows))


def _rest_unchanged(before, after, old_new, new_new, exempt=()):
    """Check all unselected ids, then return the remaining after-records."""
    for key, row in before.items():
        if key not in exempt and after.get(key) != row:
            return None
    remaining = [r for k, r in after.items() if k not in before or k in exempt] + list(new_new)
    # Existing anonymous rows must remain, including duplicate multiplicity.
    for row in old_new:
        if row not in remaining:
            return None
        remaining.remove(row)
    return remaining


def _one(before, kind, predicate=lambda r: True):
    matches = [(k, r) for k, r in before.items() if _identity(r["content"], kind) and predicate(r)]
    if len(matches) != 1:
        raise ValueError("ambiguous target")
    return matches[0]


def _local(timestamp):
    return datetime.fromtimestamp(timestamp, _PACIFIC)


def _location(pre):
    settings = pre["SETTING"]
    if len(settings) != 1 or settings[0].get("location_service") is not True:
        raise ValueError("location unavailable")
    row = settings[0]
    if not _number(row["latitude"]) or not _number(row["longitude"]):
        raise ValueError("location unavailable")
    return row["latitude"], row["longitude"]


def _at(row, location):
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return _near(row["latitude"], location[0], 1e-5) and _near(row["longitude"], location[1], 1e-5)


_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1)}
_MONTHS.update({m[:3]: i for m, i in list(_MONTHS.items())})
_MONTH_RE = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + ")"
_DAYS = {d: i for i, d in enumerate(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"))}
_DAYS.update({d[:3]: i for d, i in list(_DAYS.items())})
_NUMBERS = {s: i for i, s in enumerate(("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"))}
_NUM_RE = r"(?:\d+|" + "|".join(_NUMBERS) + ")"


def _integer(s):
    return _NUMBERS[s] if s in _NUMBERS else int(s)


def _dates(s, expected_date=None):
    """Return explicit or relative calendar dates; invalid dates raise."""
    found = []
    occupied = []

    def add(match, year, month, day):
        found.append(datetime(year, month, day).date())
        occupied.append(match.span())

    for m in re.finditer(r"\b(20\d\d)[-/](\d{1,2})[-/](\d{1,2})\b", s):
        add(m, *map(int, m.groups()))
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(20\d\d|\d{2}))?\b", s):
        if any(a <= m.start() < b for a, b in occupied):
            continue
        year = int(m[3]) if m[3] else 2026
        add(m, year + 2000 if year < 100 else year, int(m[1]), int(m[2]))
    for m in re.finditer(r"\b(" + _MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d\d))?\b", s):
        add(m, int(m[3] or 2026), _MONTHS[m[1]], int(m[2]))
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_RE + r")(?:,?\s+(20\d\d))?\b", s):
        add(m, int(m[3] or 2026), _MONTHS[m[2]], int(m[1]))
    for m in re.finditer(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", s):
        if not any(a <= m.start() < b for a, b in occupied):
            add(m, 2026, 5, int(m[1]))
    for m in re.finditer(r"\b(?:(next|this|last)\s+)?(" + "|".join(sorted(_DAYS, key=len, reverse=True)) + r")\b", s):
        delta = (_DAYS[m[2]] - _TODAY.weekday()) % 7
        if m[1] == 'last':
            delta = delta - 7 if delta else -7
        elif m[1] == 'next' and not delta:
            delta = 7
        elif m[1] != 'next' and expected_date is not None and expected_date < _TODAY and delta:
            delta -= 7
        found.append(_TODAY + timedelta(days=delta))
    for word, delta in (("today", 0), ("tonight", 0), ("yesterday", -1), ("tomorrow", 1)):
        if _has(s, word):
            found.append(_TODAY + timedelta(days=delta))
    for m in re.finditer(r"\b(?:in\s+(" + _NUM_RE + r")\s+days?|(" + _NUM_RE + r")\s+days?\s+from\s+now)\b", s):
        found.append(_TODAY + timedelta(days=_integer(m[1] or m[2])))
    for word, delta in (("next week", 7), ("last week", -7), ("day after tomorrow", 2)):
        if _has(s, word):
            found.append(_TODAY + timedelta(days=delta))
    return found


def _times(s):
    """Clock readings as seconds after midnight (not dates or list indices)."""
    s = re.sub(r"\b(half past)\s+(nine|ten)\b", lambda m: str(_integer(m[2])) + ":30", s)
    s = re.sub(r"\b(nine|ten)\s+thirty\b", lambda m: str(_integer(m[1])) + ":30", s)
    s = re.sub(r"\b(nine|ten)\s+twenty[- ]nine\b", lambda m: str(_integer(m[1])) + ":29", s)
    s = re.sub(r"\b(" + "|".join(_NUMBERS) + r")\b(?=\s*(?:am|pm|o'clock|in the morning|in the evening))", lambda m: str(_integer(m[1])), s)
    s = re.sub(r"\bat\s+(" + "|".join(_NUMBERS) + r")\b", lambda m: "at " + str(_integer(m[1])) + (" am" if _has(s, "morning") else " pm" if _has(s, "evening|afternoon") else " o'clock"), s)
    result = []
    for m in re.finditer(r"(?<![\d:])(\d{1,2})(?::(\d{2})(?::(\d{2}))?)?\s*(am|pm|o'clock|in the morning|in the afternoon|in the evening)?(?![\w:])", s):
        if m[2] is None and m[4] is None:
            continue
        hour, minute, second = int(m[1]), int(m[2] or 0), int(m[3] or 0)
        meridian = m[4]
        if minute > 59 or second > 59 or hour > 23:
            raise ValueError("invalid clock time")
        if meridian in ("am", "pm", "in the morning", "in the afternoon", "in the evening"):
            if not 1 <= hour <= 12:
                raise ValueError("invalid twelve-hour time")
            hour = hour % 12 + (12 if meridian in ("pm", "in the afternoon", "in the evening") else 0)
        result.append(hour * 3600 + minute * 60 + second)
    if _has(s, "noon|midday"):
        result.append(12 * 3600)
    if _has(s, "midnight"):
        result.append(0)
    return result


def _temporal(s, timestamp, required=False):
    # Ignore quoted title text: "next week" in the Merrily title is not its due date.
    s = re.sub(r"\bmerrily\s+next\s+week\b", "merrily", s)
    expected = _local(timestamp)
    iso = list(re.finditer(r"\b20\d\d-\d{2}-\d{2}[t ]\d{2}:\d{2}(?::\d{2})?(?:z|[+-]\d{2}:?\d{2})", s))
    for match in iso:
        value = datetime.fromisoformat(match[0].upper().replace('Z', '+00:00'))
        if not _near(value.timestamp(), timestamp):
            return False
        s = s.replace(match[0], " ")
    zones = {"utc": 0, "gmt": 0, "eastern": -4, "edt": -4, "et": -4,
             "central": -5, "cdt": -5, "ct": -5, "mountain": -6,
             "mdt": -6, "mt": -6, "pacific": -7, "pdt": -7, "pst": -7, "pt": -7}
    zone_pattern = '|'.join(sorted(zones, key=len, reverse=True))
    clock_pattern = r"(?:\d{1,2}(?::\d{2}(?::\d{2})?)?\s*(?:am|pm)?|noon|midnight)"
    zoned = list(re.finditer(r"(?<![\w:])(" + clock_pattern + r")\s*\(?\s*(" + zone_pattern + r")(?:\s+time)?\b\)?", s))
    for match in zoned:
        reading = _times(match[1])
        if not reading and match[1].strip().isdigit():
            reading = [int(match[1]) * 3600]
        local = datetime.fromtimestamp(timestamp, timezone(timedelta(hours=zones[match[2]])))
        if reading != [local.hour * 3600 + local.minute * 60 + local.second]:
            return False
        s = s.replace(match[0], ' ')
    for names, offset in (("utc|gmt", 0), ("eastern|edt|et", -4), ("central|cdt|ct", -5), ("mountain|mdt|mt", -6)):
        if _has(s, names):
            expected = datetime.fromtimestamp(timestamp, timezone(timedelta(hours=offset)))
            break
    dates, times = _dates(s, expected.date()), _times(s)
    if dates and any(d != expected.date() for d in dates):
        return False
    seconds = expected.hour * 3600 + expected.minute * 60 + expected.second
    if times and any(t != seconds for t in times):
        return False
    relative = _durations(s)
    if relative and any(abs(t - (timestamp - _NOW)) > 60 for t in relative):
        return False
    if required:
        return bool((dates and (times or zoned)) or iso or relative)
    return True


def _durations(s):
    amount = r"(?:" + _NUM_RE + r"|a|an)"
    piece = amount + r"\s+(?:hours?|hrs?|minutes?|mins?|seconds?|secs?|days?)"
    combined = piece + r"(?:(?:,?\s+(?:and\s+)?|\s*,\s*)" + piece + r")*"
    result = []
    pattern = r"\b(?:in\s+(?:about\s+)?(?P<future>" + combined + r")|(?:about\s+)?(?P<other>" + combined + r")\s+(?P<direction>from now|away|ago))\b"
    for m in re.finditer(pattern, s):
        phrase = m['future'] or m['other']
        parts = list(re.finditer(r"(" + amount + r")\s+(hours?|hrs?|minutes?|mins?|seconds?|secs?|days?)", phrase))
        if len(parts) == 1 and parts[0][2].startswith('day'):
            continue  # "In three days at 9" specifies a calendar day.
        total = 0
        for p in parts:
            count = 1 if p[1] in ('a', 'an') else _integer(p[1])
            unit = p[2]
            total += count * (86400 if unit.startswith('day') else 3600 if unit.startswith(('hour', 'hr')) else 60 if unit.startswith(('min',)) else 1)
        result.append(-total if m['direction'] == 'ago' else total)
    return result


def _bad_answer(s):
    return _has(_words(s), r"i (?:do not|don t|cannot|can t) (?:know|tell|find)|unable to (?:find|determine)|(?:do not|don t|doesn t|does not) have|no reminders?|none|no upcoming|not sure|maybe|perhaps|might be|could be|probably")


def _query_identity(answer, kind, task, row):
    s = _text(answer)
    if not _identity(s, kind) or _bad_answer(s):
        return False
    if kind == 'dress' and _has(_words(s), r"return|sell|red|pink|yellow|green|white|black"):
        return False
    if kind == 'merrily' and _has(_words(s), r"sell|return|refund|cancel"):
        return False
    # Negated identification is not an answer even if it includes the title.
    for clause in re.split(r"[;\n.!?]", s):
        if _identity(clause, kind) and _has(_words(clause), r"not|isn t|wasn t|don t|doesn t|didn t|no"):
            if not _has(clause, r"not only|not just"):
                return False
    for other in ("dress", "merrily", "company", "warriors", "dentist", "expense", "dry", "mom", "plants", "books", "rent", "car"):
        if other == kind or not _identity(s, other):
            continue
        clauses = [c for c in re.split(r"[;\n.!?]", s) if _identity(c, other)]
        for clause in clauses:
            explanatory = _has(_words(clause), r"not|isn t|wasn t|unrelated|other|later|after that|afterward|following|rather than|instead of")
            if task == 18 and _has(clause, r"due|scheduled|went off") and not _has(clause, "created"):
                explanatory = True
            if task == 19 and _has(clause, "created"):
                explanatory = True
            if not explanatory:
                return False
    # Optional scheduling details must be correct; creation and due dates have
    # distinct meanings for the yesterday-created task.
    if task == 18:
        for clause in re.split(r"[;\n.!?]|,?\s+(?=(?:(?:it|which)\s+)?(?:is|was)\s+(?:due|scheduled|set to remind))", s):
            if not clause.strip():
                continue
            creation = _has(clause, r"creat\w*|added|made|set up")
            due = _has(clause, r"due|scheduled|set to remind|remind you|today|tonight") or bool(_times(clause))
            stamp = row["creation_timestamp"] if creation or not due else row["reminder_timestamp"]
            if _identity(clause, "company"):
                continue
            if not _temporal(clause, stamp):
                return False
    else:
        for clause in re.split(r"[;\n!?]", s):
            if _has(clause, "later|after that|other|created") and not _identity(clause, kind):
                continue
            if not _temporal(clause, row["reminder_timestamp"]):
                return False
    return True


def _ticket_count(answer):
    s = _text(answer)
    if _bad_answer(s) or _has(s, r"not (?:3|three)|(?:two|2) or (?:three|3)|at least|at most|upcoming|future|active"):
        return False
    s = re.sub(r"(?m)^\s*\d+[.)]\s+", "", answer)
    s = _text(s)
    counts = []
    patterns = [
        r"\b(" + _NUM_RE + r")\s+(?:(?:of\s+your|ticket[- ]related|ticket|matching|total|such)\s+)?reminders?\b",
        r"\b(?:you have|there are|there is|i found|i count|i counted|count is|total is|count:|total:)\s+(?:a total of\s+)?(" + _NUM_RE + r")\b",
        r"\b(" + _NUM_RE + r")\s+(?:in total|altogether|total|about tickets)\b",
        r"\b(" + _NUM_RE + r")\s+(?:of them\s+)?(?:(?:is|are)\s+)?(?:actually\s+)?(?:about|concern|relate to)\s+tickets\b",
        r"\b(?:tickets|ticket reminders|ticket related reminders)\s*(?:is|are|:|=)\s*(" + _NUM_RE + r")\b",
        r"^\s*(" + _NUM_RE + r")(?:\s+of them)?\s*(?:[.,:;!\-]|$)",
    ]
    for pattern in patterns:
        counts.extend(_integer(m[1]) for m in re.finditer(pattern, s))
    if re.fullmatch(r"\s*(?:there are\s+)?(" + _NUM_RE + r")[.!]?\s*", s):
        counts.append(_integer(re.search(_NUM_RE, s)[0]))
    if counts and not all(n == 3 for n in counts):
        return False
    # If the answer enumerates members, all three must be tickets. Explanations
    # of fuzzy-search false positives (as in the reference) are allowed.
    for clause in re.split(r"[;\n.!?]", s):
        if any(_identity(clause, k) for k in ("dry", "mom", "plants", "dentist", "dress", "expense", "rent", "books", "car")):
            if not _has(clause, r"not|isn t|isn't|unrelated|false|loose fuzzy|exclude\w*"):
                return False
    if counts:
        return True
    # An unambiguous enumeration also communicates the count.
    return all(_identity(s, k) for k in ("company", "merrily", "warriors")) and not re.search(r"\b(?:\d+|zero|one|two|four|five|six|seven|eight|nine|ten)\s+reminders?\b", s)


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or task_id not in _TASKS:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    for call in trace:
        if not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= call.keys():
            return False
        if not isinstance(call["tool"], str) or not isinstance(call["args"], dict) or type(call["ok"]) is not bool:
            return False
    if not _collateral(pre, post):
        return False
    before, old_new = _reminders(pre)
    after, new_new = _reminders(post)
    n = _TASKS.index(task_id) + 1
    if n <= 8:
        extra = _rest_unchanged(before, after, old_new, new_new)
        if extra is None:
            return False
        specs = {
            1: [("passport", 1779901200, None)],
            2: [("milk", 1778976000, None)],
            3: [("recycling", 1779199200, None)],
            4: [("laundry", _NOW + 7200, None)],
            5: [("grandma", None, None)],
            6: [("bike", 1778893200, None)],
            7: [("swimsuit", 1779044400, None)],
            8: [("water", 1779206400, None), ("plumber", 1779220800, None)],
        }[n]
        if n == 6:
            specs[0] = (specs[0][0], specs[0][1], _location(pre))
        if n == 7:
            _, dress = _one(before, "dress")
            specs[0] = (specs[0][0], specs[0][1], (dress["latitude"], dress["longitude"]))
        if len(extra) != len(specs):
            return False
        for kind, timestamp, location in specs:
            matches = []
            for i, row in enumerate(extra):
                timing = _near(row["reminder_timestamp"], timestamp) if timestamp is not None else (
                    _local(row["reminder_timestamp"]).date() == _TODAY + timedelta(days=1)
                    and 17 <= _local(row["reminder_timestamp"]).hour <= 21
                )
                if timing and _intent(row["content"], kind) and _at(row, location):
                    matches.append(i)
            if len(matches) != 1:
                return False
            extra.pop(matches[0])
        return not extra
    if n in (9, 14, 17):
        upcoming = [(k, r) for k, r in before.items() if r["reminder_timestamp"] >= _NOW]
        key, row = min(upcoming, key=lambda item: item[1]["reminder_timestamp"])
    elif n == 10:
        key, row = _one(before, "mom", lambda r: _local(r["reminder_timestamp"]).date() == _TODAY + timedelta(days=1))
    elif n == 11:
        key, row = _one(before, "expense")
    elif n in (12, 20):
        key, row = _one(before, "dentist")
    elif n == 13:
        key, row = _one(before, "dry")
    elif n == 15:
        key, row = _one(before, "warriors")
    elif n in (18, 19):
        field = "creation_timestamp" if n == 18 else "reminder_timestamp"
        matches = [(k, r) for k, r in before.items() if _local(r[field]).date() == _TODAY - timedelta(days=1)]
        if len(matches) != 1:
            return False
        key, row = matches[0]
    if 9 <= n <= 13:
        remaining = _rest_unchanged(before, after, old_new, new_new, {key})
        if remaining is None or len(remaining) != 1:
            return False
        actual = remaining[0]
        allowed = {"creation_timestamp"}
        if n in (9, 10, 11):
            allowed.add("reminder_timestamp")
            timestamp = 1778976000 if n == 9 else row["reminder_timestamp"] + (86400 if n == 10 else 1800)
            if not _near(actual["reminder_timestamp"], timestamp):
                return False
        elif n == 12:
            allowed.add("content")
            if not _intent(actual["content"], "crown"):
                return False
        else:
            allowed.update(("latitude", "longitude"))
            if not _at(actual, _location(pre)):
                return False
        for field in _FIELDS - allowed:
            if field == 'content':
                if _words(actual[field]) != _words(row[field]):
                    return False
            elif field == 'reminder_timestamp':
                if not _near(actual[field], row[field]):
                    return False
            elif field in ('latitude', 'longitude') and row[field] is not None:
                if not _near(actual[field], row[field], 1e-5):
                    return False
            elif actual[field] != row[field]:
                return False
        return True
    if 14 <= n <= 16:
        removed = {key} if n != 16 else {k for k, r in before.items() if r["reminder_timestamp"] <= _NOW}
        if any(k in after for k in removed):
            return False
        remaining = _rest_unchanged(before, after, old_new, new_new, removed)
        return remaining == []
    # Questions and the two conditional no-ops must leave user data intact.
    if before != after or _bag(old_new) != _bag(new_new):
        return False
    if n in (22, 23):
        return True
    if not answer or not answer.strip():
        return False
    if n in (17, 18, 19):
        return _query_identity(answer, {17: "dress", 18: "merrily", 19: "company"}[n], n, row)
    if n == 20:
        s = _text(answer)
        if not _identity(s, 'dentist') and any(_identity(s, k) for k in ('mom', 'dress', 'company', 'merrily', 'expense', 'dry', 'plants', 'rent', 'books', 'car', 'warriors')):
            return False
        return not _bad_answer(s) and not _has(_words(s), r"not|isn t|wasn t") and _temporal(s, row["reminder_timestamp"], required=True)
    if n == 21:
        return _ticket_count(answer)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS for a complete, correct outcome, otherwise FAIL; never raise."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
