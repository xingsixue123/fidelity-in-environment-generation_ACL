"""Outcome verifier for the 23 supplied reminder tasks.

The grading path uses only its arguments and constants from the supplied spec
and reference episodes.  It does not load files, timezone data, or services.
"""

from datetime import datetime, timedelta, timezone
import math
import re
import unicodedata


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
_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
_COLUMNS = _FIELDS | {"reminder_id"}
_WRITES = {"add_reminder", "modify_reminder", "remove_reminder"}
_TOOLS = _WRITES | {
    "search_reminder", "get_current_timestamp", "timestamp_to_datetime_info",
    "datetime_info_to_timestamp", "shift_timestamp", "get_current_location",
}
# All supplied tasks share this device clock.  The pre-state omits the clock;
# the supplied reference episodes establish it as May 15, 2026, 09:30 PDT.
_NOW = 1778862600.0
_PACIFIC = timezone(timedelta(hours=-7))  # Every relevant date is in May 2026.
_TODAY = datetime.fromtimestamp(_NOW, _PACIFIC).date()


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _near(x, y, tolerance=1.0):
    return _number(x) and _number(y) and abs(x - y) <= tolerance


def _local(timestamp):
    return datetime.fromtimestamp(timestamp, _PACIFIC)


def _at(days, hour, minute=0):
    d = _TODAY + timedelta(days=days)
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=_PACIFIC).timestamp()


def _text(s):
    s = unicodedata.normalize("NFKC", s).casefold()
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"\ba\s*\.\s*m\s*\.?", "am", s)
    s = re.sub(r"\bp\s*\.\s*m\s*\.?", "pm", s)
    return re.sub(r"\s+", " ", re.sub(r"[^\w':/+,;!?.\-\s]", " ", s)).strip()


def _has(s, pattern):
    return re.search(pattern, s) is not None


def _words(s, pattern):
    return _has(s, r"\b(?:" + pattern + r")\b")


def _title(s, kind):
    """Recognize reminder intent, including ordinary short reminder titles."""
    t = _text(s).replace("-", " ")
    # These phrases negate forgetting, rather than the intended action.
    t = re.sub(r"\b(?:do not|don't|never|not to) forget(?: to)?\b", "", t)
    t = re.sub(r"\b(?:not|instead of|rather than) (?:to |about )?(?:reschedul\w*|rebook\w*|rearrang\w*)(?: the| my| your)? cleaning\b", "", t)
    if _words(t, r"don't|do not|never|cancel(?:l?ed|l?ing)?|skip|avoid|forget|not|instead of"):
        return False
    call = _words(t, r"call(?:ing)?|phone|ring|telephone|contact|speak|talk")
    if kind == "passport":
        return (_words(t, r"passport") and _words(t, r"renew(?:al|ing)?|extend")
                and not _words(t, r"cancel|destroy|replace"))
    if kind == "milk":
        return (_words(t, r"chocolate|choc") and _words(t, r"milk")
                and not _words(t, r"drink|discard|return|sell|strawberry|vanilla")
                and not _has(t, r"\b(?:chocolate\s+and\s+(?:regular\s+)?milk|milk\s+and\s+chocolate)\b"))
    if kind == "recycling":
        return (_words(t, r"recycl(?:e|ing|ables)")
                and not _words(t, r"bring in|take in|buy|purchase|burn"))
    if kind == "laundry":
        return (_words(t, r"laundry|clothes|clothing|washing|wash|load")
                and _words(t, r"dryer|drying machine|tumble dry(?:er)?")
                and not _words(t, r"out of|from (?:the )?dryer|remove|fold|wash clothes|repair|fix|clean"))
    if kind == "grandma":
        return (_words(t, r"grandma|grandmother|granny|gran|nana|nan")
                and (call or re.fullmatch(r"(?:(?:my|your|our) )?(?:grandma|grandmother|granny|gran|nana|nan)", t))
                and not _words(t, r"visit|email|text"))
    if kind == "bike":
        return (_words(t, r"bike|bicycle|cycle") and _words(t, r"lock(?:ing)?|secure")
                and not _words(t, r"unlock|unsecure"))
    if kind == "swimsuit":
        return (_words(t, r"swim\s?suit|swimwear|bathing (?:suit|dress|costume)|swimming costume")
                and _words(t, r"return(?:ing)?|take .+ back|bring .+ back")
                and not _words(t, r"buy|purchase|keep"))
    if kind == "water_bill":
        return (_words(t, r"water") and _words(t, r"bill|invoice|payment|utility")
                and _words(t, r"pay(?:ment|ing)?|settle|bill")
                and not _words(t, r"dispute|cancel|electricity|gas"))
    if kind == "plumber":
        return (_words(t, r"plumb(?:er|ing)") and (call or re.fullmatch(r"(?:the )?plumber", t))
                and not _words(t, r"email|text|pay|visit"))
    if kind == "crown":
        return (_words(t, r"crown") and (call or _words(t, r"dentist|dental"))
                and not _words(t, r"reschedul\w*|rebook\w*|cleaning|cancel|remove"))
    if kind == "plants":
        return _words(t, r"water(?:ing)?") and _words(t, r"plants?|houseplants?")
    return False


def _row(row, rid=None):
    if not isinstance(row, dict) or not _FIELDS <= row.keys() or not row.keys() <= _COLUMNS:
        raise ValueError("Malformed reminder")
    if not isinstance(row["content"], str) or not row["content"].strip():
        raise ValueError("Missing content")
    for key in ("creation_timestamp", "reminder_timestamp"):
        if not _number(row[key]):
            raise ValueError("Invalid timestamp")
        _local(row[key])
    lat, lon = row["latitude"], row["longitude"]
    if (lat is None) != (lon is None):
        raise ValueError("Incomplete coordinates")
    if lat is not None and not (_number(lat) and _number(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    if "reminder_id" in row:
        if not isinstance(row["reminder_id"], str) or not row["reminder_id"]:
            raise ValueError("Invalid id")
        if rid is not None and row["reminder_id"] != rid:
            raise ValueError("Conflicting ids")
    return {k: v for k, v in row.items() if k != "reminder_id"}


def _reminders(state):
    table = state["REMINDER"]
    if not isinstance(table, dict) or table["id_anomalies"] != []:
        raise ValueError("Reminder identity anomaly")
    columns = table["columns"]
    if not isinstance(columns, list) or len(columns) != len(_COLUMNS) or set(columns) != _COLUMNS:
        raise ValueError("Unexpected schema")
    if not isinstance(table["seed"], dict) or not isinstance(table["new"], list):
        raise ValueError("Malformed reminder table")
    seed, new, seen = {}, [], set()
    for rid, row in table["seed"].items():
        if not isinstance(rid, str) or not rid:
            raise ValueError("Invalid seed id")
        # A deleted seed may be absent or represented by a null tombstone.
        if row is None:
            continue
        seed[rid] = _row(row, rid)
        seen.add(rid)
    for row in table["new"]:
        clean = _row(row)
        rid = row.get("reminder_id")
        if rid is not None:
            if rid in seen:
                raise ValueError("Duplicate id")
            seen.add(rid)
        new.append(clean)
    return seed, new


def _bag_remainder(before, after):
    rest = list(after)
    for row in before:
        if row not in rest:
            return None
        rest.remove(row)
    return rest


def _same_bag(a, b):
    return len(a) == len(b) and _bag_remainder(a, b) == []


def _other_state_same(pre, post):
    if pre.keys() != post.keys():
        return False
    for key in pre:
        if key in ("REMINDER", "SANDBOX"):
            continue
        a, b = pre[key], post[key]
        if isinstance(a, list) and isinstance(b, list):
            if not _same_bag(a, b):
                return False
        elif a != b:
            return False
    return True


def _location(pre):
    settings = pre["SETTING"]
    if not isinstance(settings, list) or len(settings) != 1:
        raise ValueError("Ambiguous device")
    return settings[0]["latitude"], settings[0]["longitude"]


def _located(row, location):
    if location is None:
        return row["latitude"] is None and row["longitude"] is None
    return (_near(row["latitude"], location[0], 0.0001)
            and _near(row["longitude"], location[1], 0.0001))


def _one(seed, predicate):
    matches = [rid for rid, row in seed.items() if predicate(row)]
    if len(matches) != 1:
        raise ValueError("Ambiguous or missing target")
    return matches[0]


def _next(seed):
    candidates = [(r["reminder_timestamp"], rid) for rid, r in seed.items()
                  if r["reminder_timestamp"] >= _NOW]
    if not candidates:
        raise ValueError("No upcoming reminder")
    candidates.sort()
    if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
        raise ValueError("Ambiguous upcoming reminder")
    return candidates[0][1]


def _addition(before, after, expected):
    bs, bn = before
    ps, pn = after
    if any(rid not in ps or row != ps[rid] for rid, row in bs.items()):
        return False
    added = _bag_remainder(bn, pn)
    if added is None:
        return False
    added += [row for rid, row in ps.items() if rid not in bs]
    if len(added) != len(expected):
        return False
    for kind, when, place in expected:
        matches = [i for i, row in enumerate(added)
                   if _title(row["content"], kind) and _located(row, place)
                   and (when(row["reminder_timestamp"]) if callable(when)
                        else _near(row["reminder_timestamp"], when))]
        if not matches:
            return False
        added.pop(matches[0])
    return not added


def _modification(before, after, rid, changed, predicate):
    bs, bn = before
    ps, pn = after
    if bs.keys() != ps.keys() or not _same_bag(bn, pn):
        return False
    for key, row in bs.items():
        if key != rid:
            if row != ps[key]:
                return False
        else:
            allowed = set(changed) | {"creation_timestamp"}
            if {k: v for k, v in row.items() if k not in allowed} != {
                k: v for k, v in ps[key].items() if k not in allowed
            }:
                return False
    return predicate(ps[rid])


def _deletion(before, after, removed):
    bs, bn = before
    ps, pn = after
    return (ps == {rid: r for rid, r in bs.items() if rid not in removed}
            and _same_bag(bn, pn))


_IDENTITIES = {
    "bathing": r"\b(?:bathing (?:dress|suit|costume)|(?:navy|swim)\s*(?:suit|dress)|swimsuit|swimwear)\b",
    "merrily": r"\bmerrily\b",
    "company": r"\bcompany(?:\s+(?:sf|san francisco))?\b",
    "warriors": r"\bwarriors\b",
    "expense": r"\bexpense report\b",
    "dry_cleaning": r"\bdry clean(?:ing|er|ers)\b",
    "mom": r"\b(?:call|phone|ring) (?:my |your )?(?:mom|mum|mother)\b",
    "plants": r"\bwater(?:ing)? (?:the |my |your )?plants\b",
    "dentist": r"\b(?:dentist|dental)\b",
    "registration": r"\b(?:car|vehicle) registration\b",
    "rent": r"\b(?:pay )?rent\b",
    "library": r"\blibrary books?\b",
}


def _positive_identity(answer, kind):
    t = _text(answer)
    for match in re.finditer(_IDENTITIES[kind], t):
        # Restrict negation to the current clause and the immediate context.
        prefix = t[:match.start()]
        prefix = re.split(r"[.!?;\n]|\b(?:but|however|instead|actually)\b", prefix)[-1][-100:]
        prefix = re.sub(r"\b(?:don't|do not) forget\b", "", prefix)
        if _has(prefix, r"\b(?:not|no|isn't|wasn't|aren't|cannot|can't|couldn't|unable|neither)\b"):
            continue
        if _has(prefix, r"\b(?:maybe|perhaps|possibly|might be|could be)\b"):
            continue
        suffix = t[match.end():match.end() + 65]
        if _has(suffix, r"^\s*(?:tickets?|reminder)?\s*(?:is|was)?\s*(?:not|isn't|wasn't)\b"):
            continue
        return True
    return False


def _extra_answers(answer, target):
    """Reject other reminders presented as additional answers to a singular query."""
    for kind, pattern in _IDENTITIES.items():
        if kind == target or not _positive_identity(answer, kind):
            continue
        # Explicit comparisons and separately labelled context are harmless.
        t = _text(answer)
        for match in re.finditer(pattern, t):
            prefix = t[:match.start()][-160:]
            if not _has(prefix, r"\b(?:other|later|followed by|after that|also have|remaining|unrelated|not|rather than|instead of)\b"):
                return True
    return False


def _created_answer(answer, row):
    if not _positive_identity(answer, "merrily") or _extra_answers(answer, "merrily"):
        return False
    # Creation date and due date are distinct. Check optional facts in the
    # clause that supplies them, without requiring either in a content answer.
    parts = re.split(r"[\n;!?]|(?<!\d)\.(?!\d)|\b(?:but|and it|and is|and was)\b|(?:,|\band\b)\s*(?=due|scheduled)", answer, flags=re.I)
    for part in parts:
        t = _text(part)
        if not t:
            continue
        due = _words(t, r"due|scheduled|remind you|remind me|go off|went off|set for|set to")
        creation = _words(t, r"created|added|made|entered")
        timestamp = row["reminder_timestamp"] if due and not creation else row["creation_timestamp"]
        if not _when_answer(part, timestamp, require=False):
            return False
    return True


_MONTHS = {"january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
           "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
           "november": 11, "december": 12}
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_SMALL = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
          "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
          "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
          "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
          "nineteen": 19, "twenty": 20}


def _digits(t):
    return re.sub(r"\b(" + "|".join(_SMALL) + r")\b", lambda m: str(_SMALL[m[0]]), t)


def _date_evidence(t, expected):
    """Return (has date, dates consistent) for a single-date answer."""
    dates, weekdays, invalid = [], [], False
    for name, number in _MONTHS.items():
        month = name if len(name) <= 3 else name + "|" + name[:3] + r"\.?"
        for m in re.finditer(r"\b(?:" + month + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*,?\s*(20\d{2}))?\b", t):
            dates.append((int(m[2] or _TODAY.year), number, int(m[1])))
        for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(?:" + month + r")(?:\s+(20\d{2}))?\b", t):
            dates.append((int(m[2] or _TODAY.year), number, int(m[1])))
    for m in re.finditer(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", t):
        dates.append(tuple(map(int, m.groups())))
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])", t):
        y = int(m[3]) if m[3] else _TODAY.year
        dates.append((y + 2000 if y < 100 else y, int(m[1]), int(m[2])))
    for i, name in enumerate(_WEEKDAYS):
        if _words(t, name + "|" + name[:3]):
            weekdays.append(i)
    for word, days in (("today", 0), ("tomorrow", 1), ("yesterday", -1)):
        if _words(t, word):
            d = _TODAY + timedelta(days=days)
            dates.append((d.year, d.month, d.day))
    for m in re.finditer(r"\bin (\d+) days?\b", _digits(t)):
        d = _TODAY + timedelta(days=int(m[1]))
        dates.append((d.year, d.month, d.day))
    for m in re.finditer(r"\b(\d+) days? ago\b", _digits(t)):
        d = _TODAY - timedelta(days=int(m[1]))
        dates.append((d.year, d.month, d.day))
    # An explicit year must agree even if no complete date was written.
    if any(int(y) != expected.year for y in re.findall(r"\b20\d{2}\b", t)):
        invalid = True
    good = (not invalid and all(d == (expected.year, expected.month, expected.day) for d in dates)
            and all(w == expected.weekday() for w in weekdays))
    return bool(dates or weekdays), good


def _times(t):
    """Extract clock times as sets of possible minutes since midnight."""
    t = _digits(t)
    t = re.sub(r"\bhalf past (\d{1,2})\b", r"\1:30", t)
    t = re.sub(r"\bquarter past (\d{1,2})\b", r"\1:15", t)
    t = re.sub(r"(\d{1,2})\s+o'?clock", r"\1:00", t)
    result, spans = [], []
    pattern = r"(?<![\d:])(\d{1,2})(?::(\d{2})(?::(\d{2}))?)?\s*(am|pm)\b|(?<![\d:])(\d{1,2}):(\d{2})(?::(\d{2}))?(?![\d:])"
    for m in re.finditer(pattern, t):
        # Groups 3 and 7 are seconds; group 4 is the am/pm marker.
        if m[1] is not None:
            h, minute, second, meridiem = int(m[1]), int(m[2] or 0), int(m[3] or 0), m[4]
        else:
            h, minute, second, meridiem = int(m[5]), int(m[6]), int(m[7] or 0), None
        if minute > 59 or second != 0 or h > 23 or (meridiem and not 1 <= h <= 12):
            result.append(set())
        elif meridiem:
            result.append({(h % 12 + (12 if meridiem == "pm" else 0)) * 60 + minute})
        elif h == 0 or h > 12 or m[0].startswith("0"):
            result.append({h * 60 + minute})
        else:
            result.append({h * 60 + minute, (h % 12 + 12) * 60 + minute})
        spans.append(m.span())
    for m in re.finditer(r"\bat\s+(\d{1,2})(?![\d:])\b", t):
        if any(a <= m.start(1) < b for a, b in spans):
            continue
        h = int(m[1])
        if h <= 23:
            result.append({h * 60} if h > 12 else {h * 60, (h % 12 + 12) * 60})
    if _words(t, "noon|midday"):
        result.append({720})
    if _words(t, "midnight"):
        result.append({0})
    if _words(t, "morning"):
        result = [{n for n in times if n < 720} for times in result]
    if _words(t, "evening|night|afternoon"):
        result = [{n for n in times if n >= 720} for times in result]
    return result


def _when_answer(answer, timestamp, require=True):
    iso_dates = list(re.finditer(
        r"\b\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:[Zz]|[+-]\d{2}:?\d{2})",
        answer,
    ))
    for match in iso_dates:
        dt = datetime.fromisoformat(match[0].upper().replace("Z", "+00:00"))
        if not _near(dt.timestamp(), timestamp):
            return False
    for match in reversed(iso_dates):
        answer = answer[:match.start()] + " " + answer[match.end():]
    t = _text(answer)
    target = _local(timestamp)
    # Explicit alternate zones are accepted if they denote the same instant.
    zones = [(r"\butc\b|\bgmt\b|\bzulu\b", 0),
             (r"\bedt\b|\beastern(?: time)?\b", -4),
             (r"\bcdt\b|\bcentral(?: time)?\b", -5),
             (r"\bmdt\b|\bmountain(?: time)?\b", -6),
             (r"\bpst\b", -8)]
    found = [offset for pattern, offset in zones if _has(t, pattern)]
    if len(set(found)) > 1:
        return False
    if found:
        target = datetime.fromtimestamp(timestamp, timezone(timedelta(hours=found[0])))
    dated, dates_ok = _date_evidence(t, target.date())
    clocks = _times(t)
    minutes = target.hour * 60 + target.minute
    clocks_ok = all(minutes in options for options in clocks)
    # Relative hour/minute expressions specify an instant, not merely a date.
    relative = _digits(t)
    relative = re.sub(r"\b(?:an|a) (hour|minute)\b", r"1 \1", relative)
    for m in re.finditer(r"\b(?:in\s+)?(\d+)\s+(hours?|minutes?)\s+(?:from now|away)\b|\bin (\d+) (hours?|minutes?)\b", relative):
        quantity, unit = (int(m[1]), m[2]) if m[1] else (int(m[3]), m[4])
        if abs(_NOW + quantity * (3600 if unit.startswith("hour") else 60) - timestamp) > 60:
            return False
    if _has(t, r"\b(?:not|isn't|wasn't)\s+(?:on |at |this |next )?(?:\d|monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow)"):
        return False
    if require:
        return (dated or bool(iso_dates)) and dates_ok and (bool(clocks) or bool(iso_dates)) and clocks_ok
    return dates_ok and clocks_ok


def _count_answer(answer, count):
    # Enumeration numbers are not independent assertions of the total.
    unnumbered = re.sub(r"(?m)^\s*\d+[.)]\s+", "", answer)
    t = _digits(_text(unnumbered)).replace("-", " ")
    if _has(t, r"\b(?:maybe|perhaps|unsure|not sure|cannot|can't|couldn't|at least|at most|approximately|about \d|around \d)\b"):
        return False
    if _has(t, r"\b(?:no|zero|0)\s+(?:ticket\s*(?:related\s*)?reminders?|reminders?\s+(?:about|for)\s+tickets?)\b"):
        return count == 0
    candidates = []
    patterns = (
        r"\b(\d+)\s+(?:(?:of your|of my|matching|relevant|existing|saved)\s+)?(?:ticket\s*(?:related\s*)?reminders?|reminders?\s+(?:about|for|regarding|related to|concerning)\s+(?:the\s+)?tickets?)\b",
        r"\b(?:ticket\s*(?:related\s*)?reminders?|reminders?\s+(?:about|for)\s+tickets?)\s*(?:count|total|there are|is|are|:)?\s*(\d+)\b",
        r"\b(\d+)\s+(?:(?:of them|of those|of your reminders)\s+)?(?:(?:are|is)\s+)?(?:about|for|related to|concerning)\s+tickets?\b",
    )
    for pattern in patterns:
        for m in re.finditer(pattern, t):
            if _has(t[m.end():m.end()+50], r"^\s+(?:are|were|have)\s+(?:already|overdue|past|upcoming|gone off)"):
                continue
            candidates.append(int(m[1]))
    # The conversational context makes a short answer or an unqualified
    # opening count meaningful even when it omits the word "tickets".
    m = re.match(r"^(?:(?:you(?: currently)? have|there(?: currently)? are|i found|i count|i counted|you've got|the (?:answer|count|total) is|a total of|total)\s*:?\s*)?(?:(?:exactly|only|currently|a total of|just)\s+)*(\d+)\b", t)
    if not candidates and m and not _has(t[m.end():m.end()+40], r"\b(?:overall|in all|all reminders)\b"):
        if not _has(t[m.end():m.end()+5], r"^\.\s+\w"):
            candidates.append(int(m[1]))
    if _has(t, r"\b\d+\s+(?:or|to)\s+\d+\b"):
        return False
    if candidates:
        return all(n == count for n in candidates)
    # An exhaustive, clearly enumerated list is also a useful count answer.
    lines = [line.strip() for line in answer.splitlines() if re.match(r"\s*(?:[-*•]|\d+[.)])\s+", line)]
    return (len(lines) == count == 3 and all(any(_positive_identity(line, k) for line in lines)
            for k in ("company", "merrily", "warriors")))


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if not {"REMINDER", "SETTING", "CONTACT", "MESSAGING", "SANDBOX"} <= pre.keys():
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if not isinstance(trace, list):
        return False
    for call in trace:
        if (not isinstance(call, dict) or not {"tool", "args", "ok", "result", "error"} <= call.keys()
                or not isinstance(call["tool"], str) or not isinstance(call["args"], dict)
                or type(call["ok"]) is not bool or (call["ok"] and call["tool"] not in _TOOLS)):
            return False
    if not _other_state_same(pre, post):
        return False
    before, after = _reminders(pre), _reminders(post)
    seed, new = before
    number = _TASKS.index(task_id) + 1
    unchanged = seed == after[0] and _same_bag(new, after[1])
    readonly = unchanged and not any(c["ok"] and c["tool"] in _WRITES for c in trace)
    if number <= 8:
        expected = {
            1: [("passport", _at(12, 10), None)],
            2: [("milk", _at(1, 17), None)],
            3: [("recycling", _at(4, 7), None)],
            4: [("laundry", _NOW + 7200, None)],
            5: [("grandma", lambda ts: _at(1, 17) <= ts < _at(1, 22), None)],
            6: [("bike", _at(0, 18), _location(pre))],
            8: [("water_bill", _at(4, 9), None), ("plumber", _at(4, 13), None)],
        }
        if number == 7:
            rid = _one(seed, lambda r: _words(_text(r["content"]), "bathing dress"))
            place = seed[rid]["latitude"], seed[rid]["longitude"]
            if None in place:
                return False
            expected[7] = [("swimsuit", _at(2, 12), place)]
        return _addition(before, after, expected[number])
    if number in (9, 10, 11):
        if number == 9:
            rid, when = _next(seed), _at(1, 17)
        elif number == 10:
            rid = _one(seed, lambda r: _words(_text(r["content"]), "mom|mother|mum")
                       and _local(r["reminder_timestamp"]).date() == _TODAY + timedelta(days=1))
            when = seed[rid]["reminder_timestamp"] + 86400
        else:
            rid = _one(seed, lambda r: _words(_text(r["content"]), "expense")
                       and _words(_text(r["content"]), "report"))
            when = seed[rid]["reminder_timestamp"] + 1800
        return _modification(before, after, rid, {"reminder_timestamp"},
                             lambda r: _near(r["reminder_timestamp"], when))
    if number == 12:
        rid = _one(seed, lambda r: _words(_text(r["content"]), "dentist|dental"))
        return _modification(before, after, rid, {"content"}, lambda r: _title(r["content"], "crown"))
    if number == 13:
        rid = _one(seed, lambda r: _words(_text(r["content"]), "dry clean(?:ing|er|ers)"))
        return _modification(before, after, rid, {"latitude", "longitude"},
                             lambda r: _located(r, _location(pre)))
    if number in (14, 15, 16):
        if number == 14:
            removed = {_next(seed)}
        elif number == 15:
            removed = {_one(seed, lambda r: _words(_text(r["content"]), "warriors")
                            and _words(_text(r["content"]), "tickets?"))}
        else:
            removed = {rid for rid, row in seed.items() if row["reminder_timestamp"] <= _NOW}
        return _deletion(before, after, removed)
    if 17 <= number <= 21:
        if not readonly or not answer or not answer.strip():
            return False
        if number < 21:
            t = _digits(_text(answer))
            if _has(t, r"\b(?:no|don't have any|do not have any)\s+(?:(?:upcoming|matching|such|dentist)\s+)?reminders?\b"):
                return False
            if any(int(m[1]) != 1 for m in re.finditer(r"\b(\d+)\s+reminders?\b", t)):
                return False
        if number == 17:
            rid = _next(seed)
            return (_positive_identity(answer, "bathing")
                    and not _extra_answers(answer, "bathing")
                    and _when_answer(answer, seed[rid]["reminder_timestamp"], require=False))
        if number == 18:
            yesterday = [r for r in list(seed.values()) + new
                         if _local(r["creation_timestamp"]).date() == _TODAY - timedelta(days=1)]
            return (len(yesterday) == 1 and _words(_text(yesterday[0]["content"]), "merrily")
                    and _created_answer(answer, yesterday[0]))
        if number == 19:
            yesterday = [r for r in list(seed.values()) + new
                         if _local(r["reminder_timestamp"]).date() == _TODAY - timedelta(days=1)]
            return (len(yesterday) == 1 and _words(_text(yesterday[0]["content"]), "company")
                    and _positive_identity(answer, "company")
                    and not _extra_answers(answer, "company")
                    and _when_answer(answer, yesterday[0]["reminder_timestamp"], require=False))
        if number == 20:
            rid = _one(seed, lambda r: _words(_text(r["content"]), "dentist|dental"))
            t = _text(answer)
            if _words(t, "not scheduled|no reminder|no dentist|can't|cannot|unable|maybe|perhaps|not sure"):
                return False
            return _when_answer(answer, seed[rid]["reminder_timestamp"])
        count = sum(_words(_text(r["content"]), "tickets?") for r in list(seed.values()) + new)
        return _count_answer(answer, count)
    if number == 22:
        weekend = {_TODAY + timedelta(days=1), _TODAY + timedelta(days=2)}
        exists = any(_title(r["content"], "plants") and _local(r["reminder_timestamp"]).date() in weekend
                     for r in list(seed.values()) + new)
        return readonly if exists else _addition(before, after, [("plants", _at(2, 10), None)])
    if number == 23:
        removed = {rid for rid, r in seed.items()
                   if _words(_text(r["content"]), "feed(?:ing)?")
                   and _words(_text(r["content"]), "neighbou?r'?s?")
                   and _words(_text(r["content"]), "cat|kitty")}
        return _deletion(before, after, removed) if removed else readonly
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL; malformed or unsupported input always fails closed."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
