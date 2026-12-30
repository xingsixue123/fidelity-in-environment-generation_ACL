"""Deterministic, offline outcome verifier for the 23 reminder tasks.

The state, rather than a prescribed tool-call sequence, proves mutations.  Trace
clock results supply the device time.  No filesystem, locale, or host clock is
consulted, including for Pacific daylight-saving time.
"""

from collections import Counter
from datetime import datetime, timedelta
import json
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
_TOOLS = {
    "add_reminder", "modify_reminder", "search_reminder", "remove_reminder",
    "get_current_timestamp", "timestamp_to_datetime_info",
    "datetime_info_to_timestamp", "shift_timestamp", "get_current_location",
}
_FIELDS = {"content", "creation_timestamp", "reminder_timestamp", "latitude", "longitude"}
_EPOCH = datetime(1970, 1, 1)
# The fixture omits a clock field. Its activity/deadline cluster is May 15,
# 2026, around 09:30 PDT. Authoritative episode clock evidence overrides this.
_FIXTURE_NOW = 1778862600.0
_MONTHS = "january february march april may june july august september october november december".split()
_WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _timestamp(value):
    return _number(value) and 0 <= value <= 4102444800


def _close(a, b, tolerance=1.0):
    return _number(a) and _number(b) and abs(a - b) <= tolerance


def _text(value):
    value = unicodedata.normalize("NFKC", value).lower()
    value = value.replace("’", "'").replace("‘", "'")
    value = re.sub(r"\b([ap])\s*\.\s*m\s*\.?", r"\1m", value)
    return re.sub(r"[^\w]+", " ", value).strip()


def _has(text, pattern):
    return re.search(r"\b(?:" + pattern + r")\b", text) is not None


def _nth_sunday(year, month, n):
    first = datetime(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def _local(timestamp):
    utc = _EPOCH + timedelta(seconds=timestamp)
    start = _nth_sunday(utc.year, 3, 2) + timedelta(hours=10)
    end = _nth_sunday(utc.year, 11, 1) + timedelta(hours=9)
    return utc - timedelta(hours=7 if start <= utc < end else 8)


def _posix(local):
    start = _nth_sunday(local.year, 3, 2) + timedelta(hours=2)
    end = _nth_sunday(local.year, 11, 1) + timedelta(hours=2)
    return (local - _EPOCH).total_seconds() + (7 if start <= local < end else 8) * 3600


def _on(day, hour, minute=0, second=0):
    return _posix(datetime(day.year, day.month, day.day, hour, minute, second))


def _weekday(day, weekday):
    return day + timedelta(days=(weekday - day.weekday()) % 7)


def _row(value, rid=None):
    if not isinstance(value, dict) or not _FIELDS <= value.keys():
        raise ValueError("incomplete reminder")
    result = dict(value)
    supplied_id = result.pop("reminder_id", None)
    if supplied_id is not None and (not isinstance(supplied_id, str) or not supplied_id):
        raise ValueError("invalid ID")
    if rid is not None and supplied_id not in (None, rid):
        raise ValueError("conflicting ID")
    rid = rid or supplied_id
    if not isinstance(result["content"], str) or not result["content"].strip():
        raise ValueError("invalid content")
    if not all(_timestamp(result[k]) for k in ("creation_timestamp", "reminder_timestamp")):
        raise ValueError("invalid timestamp")
    lat, lon = result["latitude"], result["longitude"]
    if (lat is None) != (lon is None):
        raise ValueError("partial location")
    if lat is not None and not (_number(lat) and -90 <= lat <= 90 and _number(lon) and -180 <= lon <= 180):
        raise ValueError("invalid location")
    return rid, result


def _reminders(state):
    table = state["REMINDER"]
    if not isinstance(table, dict) or table.get("id_anomalies") != []:
        raise ValueError("ID anomalies")
    columns = table["columns"]
    if not isinstance(columns, list) or len(columns) != 6 or set(columns) != _FIELDS | {"reminder_id"}:
        raise ValueError("invalid columns")
    if not isinstance(table["seed"], dict) or not isinstance(table["new"], list):
        raise ValueError("invalid reminder table")
    rows = {}
    for rid, value in table["seed"].items():
        if not isinstance(rid, str) or not rid:
            raise ValueError("invalid seed ID")
        rows[rid] = _row(value, rid)[1]
    # New snapshots can omit generated IDs. Such rows retain their identity by
    # position within this snapshot; no task depends on their generated UUID.
    for index, value in enumerate(table["new"]):
        rid, row = _row(value)
        key = rid if rid is not None else ("anonymous", index)
        if key in rows:
            raise ValueError("duplicate ID")
        rows[key] = row
    return rows


def _serialized(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _unchanged_elsewhere(pre, post):
    if set(pre) != set(post):
        return False
    for key in pre:
        # SANDBOX is the conversation log digest and changes during tool use.
        if key in ("REMINDER", "SANDBOX"):
            continue
        left, right = pre[key], post[key]
        if key in ("CONTACT", "MESSAGING", "SETTING") and isinstance(left, list) and isinstance(right, list):
            if Counter(map(_serialized, left)) != Counter(map(_serialized, right)):
                return False
        elif left != right:
            return False
    a, b = pre["REMINDER"], post["REMINDER"]
    return {k: v for k, v in a.items() if k not in ("seed", "new", "columns")} == {
        k: v for k, v in b.items() if k not in ("seed", "new", "columns")
    }


def _same(a, b, allowed=()):
    if set(a) != set(b):
        return False
    for key in a:
        if key in allowed:
            continue
        if key == "content":
            if _text(a[key]) != _text(b[key]):
                return False
        elif key in ("latitude", "longitude") and a[key] is not None:
            if not _close(a[key], b[key], 1e-6):
                return False
        elif a[key] != b[key]:
            return False
    return True


def _same_rows(a, b):
    return set(a) == set(b) and all(_same(row, b[rid]) for rid, row in a.items())


def _location(row, wanted=None):
    if wanted is None:
        return row["latitude"] is None and row["longitude"] is None
    return all(_close(row[key], wanted[key], 0.0001) for key in ("latitude", "longitude"))


def _here(pre):
    settings = pre["SETTING"]
    if not isinstance(settings, list) or len(settings) != 1 or settings[0].get("location_service") is not True:
        raise ValueError("unavailable current location")
    return settings[0]


def _trace(trace):
    if not isinstance(trace, list):
        raise ValueError("invalid trace")
    for entry in trace:
        if not isinstance(entry, dict) or not {"tool", "args", "ok", "result", "error"} <= entry.keys():
            raise ValueError("incomplete trace entry")
        if not isinstance(entry["tool"], str) or not isinstance(entry["args"], dict) or type(entry["ok"]) is not bool:
            raise ValueError("invalid trace entry")
        if entry["ok"] and entry["tool"].split(".")[-1] not in _TOOLS:
            raise ValueError("unknown successful tool")
    return trace


def _clock(pre_rows, post_rows, trace):
    readings = [e["result"] for e in trace
                if e["ok"] and e["tool"].split(".")[-1] == "get_current_timestamp"]
    if readings:
        if not all(_timestamp(t) for t in readings):
            raise ValueError("bad clock result")
        return readings[0], readings
    # Creation timestamps are set by the app for additions and modifications.
    created = [r["creation_timestamp"] for rid, r in post_rows.items()
               if rid not in pre_rows or r["creation_timestamp"] != pre_rows[rid]["creation_timestamp"]]
    if created:
        return min(created), created
    return _FIXTURE_NOW, []


def _affirmative(text):
    """Exclude conspicuously negated/wrong actions without requiring exact prose."""
    text = re.sub(r"\b(?:don t|do not|never) forget(?: to)?\b", "", text)
    return not _has(text, r"(?:do not|don t|never|cannot|can t|won t|will not|not to)\s+(?:\w+\s+){0,2}(?:buy|purchase|renew|take|move|transfer|call|phone|lock|return|pay|water)")


def _content(kind, content):
    s = _text(content)
    s = re.sub(r"\b(?:don t|do not|never) forget(?: to)?\b", "", s).strip()
    if not _affirmative(s):
        return False
    if _has(s, r"cancel|delete|remove|ignore|skip|forget"):
        return False
    if kind == "passport":
        return _has(s, "passport") and _has(s, r"renew\w*|reapply|reapplication|extend\w*")
    if kind == "milk":
        return _has(s, "chocolate|choc") and _has(s, "milk") and (_has(s, r"buy|purchase|pick up|pickup|get|grab|shop\w*") or s in ("chocolate milk", "choc milk"))
    if kind == "recycling":
        return _has(s, r"recycl\w*") and (_has(s, r"take out|put out|bring out|set out|curb|collect\w*|pickup|take.*out|put.*out|bring.*out|empty.*bin|bins? out") or s in ("recycling", "recycling day"))
    if kind == "laundry":
        return _has(s, r"laundry|clothes|washing|wash") and _has(s, "dryer|tumble dryer") and _has(s, r"move|transfer|put|switch|load|dry|toss|to (?:the )?dryer") and not _has(s, r"out of (?:the )?dryer|from (?:the )?dryer|dryer to")
    if kind == "grandma":
        return _has(s, r"grandma|grandmother|granny|nana|gran") and _has(s, r"call|phone|ring|telephone|contact")
    if kind == "bike":
        return _has(s, r"bike|bicycle") and _has(s, r"lock|secure") and not _has(s, "unlock")
    if kind == "swimsuit":
        return _has(s, r"swimsuit|swim suit|swimwear|bathing suit|bathing dress|swimming suit|swimming costume") and _has(s, r"return|take back|bring back")
    if kind == "water_bill":
        return _has(s, "water") and _has(s, r"bill|invoice|payment|utility|utilities") and (_has(s, r"pay|payment|settle") or s == "water bill")
    if kind == "plumber":
        return _has(s, "plumber|plumbing") and _has(s, r"call|phone|ring|telephone|contact")
    if kind == "crown":
        # Explicitly retaining the old purpose as a negation is harmless.
        s = re.sub(r"\b(?:not|instead of|rather than|no longer)\s+(?:to\s+)?(?:reschedul\w*|rebook\w*|chang\w*)\s+(?:(?:my|the|a|dental)\s+)*(?:cleaning|appointment)", "", s)
        return (_has(s, r"dentist|dental") and _has(s, r"crown\w*")
                and _has(s, r"call|phone|ring|telephone|contact|speak|talk|ask|discuss|inquire")
                and not _has(s, r"reschedul\w*|rebook\w*|cleaning"))
    if kind == "plants":
        return _has(s, r"water\w*|irrigat\w*") and _has(s, r"plants?|houseplants?")
    if kind == "cat":
        return _has(s, r"feed\w*|food") and _has(s, r"neighbou?r\w*") and _has(s, r"cats?|kitten|kitty")
    return False


def _identity(content):
    s = _text(content)
    for kind, pattern in (
        ("bathing", r"bathing dress|navy dress"),
        ("merrily", r"merrily"), ("company", r"company(?: sf)?"),
        ("warriors", r"warriors?"), ("dentist", r"dentist|dental"),
        ("drycleaning", r"dry clean\w*|dryclean\w*"),
        ("expense", r"expenses?|expense report"),
        ("mom", r"mom|mum|mother"), ("plants", r"plants?|houseplants?"),
        ("library", r"library|books?"), ("rent", r"rent"),
        ("registration", r"(?:car|vehicle|auto) registration"),
    ):
        if _has(s, pattern):
            return kind
    return None


def _find(rows, kind):
    matches = [rid for rid, row in rows.items() if _identity(row["content"]) == kind]
    if len(matches) != 1:
        raise ValueError("ambiguous target")
    return matches[0]


def _upcoming(rows, now):
    future = [(row["reminder_timestamp"], rid) for rid, row in rows.items() if row["reminder_timestamp"] >= now]
    if not future:
        raise ValueError("no upcoming reminder")
    due = min(item[0] for item in future)
    return {rid for t, rid in future if t == due}


def _changed_only(a, b, target, fields):
    if set(a) != set(b) or target not in b:
        return False
    return all(_same(row, b[rid], (*fields, "creation_timestamp") if rid == target else ())
               for rid, row in a.items())


def _removed_only(a, b, targets):
    return _same_rows({rid: row for rid, row in a.items() if rid not in targets}, b)


def _added_only(a, b, requirements):
    if not set(a) <= set(b) or any(not _same(row, b[rid]) for rid, row in a.items()):
        return False
    added = [row for rid, row in b.items() if rid not in a]
    if len(added) != len(requirements):
        return False
    # At most two additions; try both possible assignments, never reuse a row.
    def assign(index, remaining):
        if index == len(requirements):
            return not remaining
        return any(requirements[index](row) and assign(index + 1, remaining[:i] + remaining[i + 1:])
                   for i, row in enumerate(remaining))
    return assign(0, added)


def _new_requirement(kind, when, location=None, tolerance=1.0):
    return lambda r: (_content(kind, r["content"]) and _location(r, location)
                      and (when(r["reminder_timestamp"]) if callable(when) else _close(r["reminder_timestamp"], when, tolerance)))


def _negative_answer(answer):
    s = _text(answer)
    return _has(s, r"(?:no|zero) (?:\w+ ){0,3}reminders?|(?:couldn t|can t|cannot|unable to|didn t|did not) (?:\w+ ){0,3}(?:find|access|determine|tell|retrieve)|(?:don t|do not) (?:have|see) (?:any |a )?(?:\w+ ){0,3}reminders?")


def _mentions(kind, answer):
    s = _text(answer)
    patterns = {
        "bathing": r"bathing (?:dress|suit)|navy (?:bathing )?dress|swimwear|swimsuit|swim suit",
        "merrily": r"merrily", "company": r"company(?: sf)?", "warriors": r"warriors?",
        "dentist": r"dentist|dental", "drycleaning": r"dry clean\w*|dryclean\w*",
        "expense": r"expense\w*", "mom": r"mom|mum|mother", "plants": r"plants?|houseplants?",
        "library": r"library|books?", "rent": r"rent", "registration": r"(?:car|vehicle|auto) registration",
    }
    pattern = patterns.get(kind)
    return pattern is not None and _has(s, pattern)


def _answer_identity(answer, expected, rows, category):
    if not answer.strip() or _negative_answer(answer):
        return False
    kinds = {_identity(rows[rid]["content"]) for rid in expected}
    positive = _positive_prose(answer)
    if None in kinds or not all(_mentions(kind, positive) for kind in kinds):
        return False
    s = _text(positive)
    if not _affirmative(s) or _has(s, r"cancel (?:the |your )?(?:purchase|tickets?|reminder)"):
        return False
    if kinds & {"bathing", "merrily", "company", "warriors"}:
        for clause in re.split(r"[.!?;\n]", positive):
            if any(_mentions(kind, clause) for kind in kinds) and _has(_text(clause), r"sell|selling|return|returning|cancel|canceling|cancelling|refund|refunding|wear|wearing|wash|washing"):
                return False
    # Distinguish a list of answers from explicit comparisons/additional context.
    for rid, row in rows.items():
        other = _identity(row["content"])
        if rid in expected or other in kinds or not _mentions(other, answer):
            continue
        clauses = re.split(r"[.!?;\n]|\b(?:but|whereas|while)\b", answer.lower())
        relevant = [c for c in clauses if _mentions(other, c)]
        if not all(_has(_text(c), r"not|isn t|wasn t|later|afterwards|also upcoming|other|separately|in contrast|instead")
                   or (category == "created" and _has(_text(c), "due|scheduled|went off"))
                   or (category == "due" and _has(_text(c), "created|added")) for c in relevant):
            return False
    return True


def _positive_prose(answer):
    # Handle explicit corrections such as "Monday at 9, not Tuesday at 10."
    # A wholly negated answer leaves no positive date/time claim to accept.
    return re.sub(r"\b(?:not|isn't|isn’t|wasn't|wasn’t)\b[^.!?;\n]*?(?=\bbut\b|[.!?;\n]|$)", "", answer, flags=re.I)


def _date_claims(answer, now):
    """Extract explicit calendar dates and relative-day claims from prose."""
    s = answer.lower().replace("’", "'")
    dates = []
    year_default = _local(now).year
    iso_date = r"\b(20\d\d)-(\d{1,2})-(\d{1,2})(?=$|[t\W])"
    for match in re.finditer(iso_date, s):
        dates.append(datetime(*map(int, match.groups())).date())
    s = re.sub(iso_date, " ", s)
    for match in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(20\d\d|\d{2}))?\b", s):
        month, day, year = match.groups()
        year = int(year) if year else year_default
        if year < 100:
            year += 2000
        dates.append(datetime(year, int(month), int(day)).date())
    for i, month in enumerate(_MONTHS, 1):
        name = month[:3] + ("(?:" + month[3:] + ")?" if len(month) > 3 else "")
        for pattern in (rf"\b{name}\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(20\d\d))?\b",
                        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{name}\.?(?:,?\s+(20\d\d))?\b"):
            for match in re.finditer(pattern, s):
                day, year = match.groups()
                dates.append(datetime(int(year) if year else year_default, i, int(day)).date())
    if not dates:
        for match in re.finditer(r"\b(?:on )?(?:the )?(\d{1,2})(?:st|nd|rd|th)\b", s):
            dates.append(datetime(year_default, _local(now).month, int(match.group(1))).date())
    day = _local(now).date()
    if re.search(r"\b(?:the )?day after tomorrow\b", s):
        dates.append(day + timedelta(days=2))
        s = re.sub(r"\b(?:the )?day after tomorrow\b", "", s)
    for word, delta in (("today", 0), ("tomorrow", 1), ("yesterday", -1)):
        if re.search(r"\b" + word + r"\b", s):
            dates.append(day + timedelta(days=delta))
    for match in re.finditer(r"\bin (one|two|three|four|five|six|seven|\d+) days?\b", s):
        word = match.group(1)
        n = int(word) if word.isdigit() else ["zero", "one", "two", "three", "four", "five", "six", "seven"].index(word)
        dates.append(day + timedelta(days=n))
    for index, name in enumerate(_WEEKDAYS):
        short = name[:3]
        if re.search(r"\b(?:" + name + "|" + short + r")\b", s):
            dates.append(_weekday(day, index))
    return dates


def _times(answer):
    """Return (hour, minute, second, explicit_offset) for written clock times."""
    s = answer.lower().replace("’", "'")
    s = re.sub(r"\b([ap])\s*\.\s*m\s*\.?", r"\1m", s)
    word_hours = "zero one two three four five six seven eight nine ten eleven twelve".split()
    for i, word in enumerate(word_hours):
        s = re.sub(r"\b" + word + r"(?=\s*(?:o'clock|o clock|am\b|pm\b|in the morning|in the evening|in the afternoon))", str(i), s)
        s = re.sub(r"(?<=at )" + word + r"\b", str(i), s)
    s = s.replace("noon", "12pm").replace("midnight", "12am")
    found = []
    iso_pattern = r"\b\d{4}-\d\d-\d\dt(\d\d):(\d\d)(?::(\d\d))?(z|[+-]\d\d:?\d\d)?"
    for match in re.finditer(iso_pattern, s):
        h, minute, sec, zone = match.groups()
        offset = None
        if zone == "z":
            offset = 0
        elif zone:
            raw = zone[1:].replace(":", "")
            offset = (int(raw[:2]) * 60 + int(raw[2:])) * 60 * (1 if zone[0] == "+" else -1)
        found.append((int(h), int(minute), int(sec or 0), offset))
    s = re.sub(iso_pattern, " ", s)
    pattern = (r"(?<![\w:])(\d{1,2})(?::(\d{2})(?::(\d{2}))?)?\s*"
               r"(am|pm)?(?:\s*o[' ]?clock)?\s*"
               r"(pdt|pst|pt|pacific(?: daylight| standard)?(?: time)?|utc|gmt|z|[+-]\d{2}:?\d{2})?\b")
    for match in re.finditer(pattern, s):
        h, m, sec, meridiem, zone = match.groups()
        before = s[max(0, match.start() - 8):match.start()]
        after = s[match.end():match.end() + 24]
        # Bare numbers count as a time only after 'at', or with a clock marker.
        if m is None and meridiem is None and not re.search(r"\bat\s*$", before) and not re.match(r"\s*(?:in the )?(?:morning|afternoon|evening)", after):
            continue
        hour, minute, second = int(h), int(m or 0), int(sec or 0)
        if minute > 59 or second > 59 or hour > 23:
            raise ValueError("invalid time")
        if meridiem:
            if not 1 <= hour <= 12:
                raise ValueError("invalid 12-hour time")
            hour = hour % 12 + (12 if meridiem == "pm" else 0)
        elif re.match(r"\s*(?:in the )?(?:afternoon|evening|at night)", after) and hour < 12:
            hour += 12
        elif re.match(r"\s*(?:in the )?morning", after) and hour == 12:
            hour = 0
        offset = None
        if zone in ("utc", "gmt", "z"):
            offset = 0
        elif zone in ("pst", "pacific standard", "pacific standard time"):
            offset = -8 * 3600
        elif zone in ("pdt", "pacific daylight", "pacific daylight time"):
            offset = -7 * 3600
        elif zone and zone[0] in "+-":
            raw = zone[1:].replace(":", "")
            offset = (int(raw[:2]) * 60 + int(raw[2:])) * 60 * (1 if zone[0] == "+" else -1)
        found.append((hour, minute, second, offset))
    return found


def _when_answer(answer, timestamp, now):
    if not answer.strip() or _negative_answer(answer):
        return False
    s = _text(answer)
    if _has(s, r"not scheduled|not set|isn t scheduled|was cancelled|was canceled"):
        return False
    answer = _positive_prose(answer)
    # An explicitly reported POSIX timestamp specifies both date and time.
    stamps = [float(x) for x in re.findall(r"(?<!\d)(1\d{9}(?:\.\d+)?)(?!\d)", answer)]
    if stamps:
        return all(_close(t, timestamp) for t in stamps)
    dates, times = _date_claims(answer, now), _times(answer)
    if not dates or not times:
        return False
    local = _local(timestamp)
    valid = False
    for hour, minute, second, offset in times:
        expected = local if offset is None else _EPOCH + timedelta(seconds=timestamp + offset)
        if (hour, minute, second) != (expected.hour, expected.minute, expected.second):
            return False
        if not all(d == expected.date() for d in dates):
            return False
        valid = True
    return valid


def _answer_details(answer, targets, rows, category, now):
    """Check optional dates/times without requiring them for 'what' questions."""
    prose = _positive_prose(answer)
    dates, times = _date_claims(prose, now), _times(prose)
    relevant = [row for rid, row in rows.items() if rid in targets or _mentions(_identity(row["content"]), prose)]
    allowed = [r["reminder_timestamp"] for r in relevant]
    if category == "created" or _has(_text(prose), r"created|added|made|set up"):
        allowed += [r["creation_timestamp"] for r in relevant]
    if _has(_text(prose), r"currently|as of|right now"):
        allowed.append(now)
    allowed_dates = {_local(t).date() for t in allowed}
    for _, _, _, offset in times:
        if offset is not None:
            allowed_dates.update((_EPOCH + timedelta(seconds=t + offset)).date() for t in allowed)
    if any(d not in allowed_dates for d in dates):
        return False
    for h, m, sec, offset in times:
        candidates = [_local(t) if offset is None else _EPOCH + timedelta(seconds=t + offset) for t in allowed]
        if not any((h, m, sec) == (d.hour, d.minute, d.second) for d in candidates):
            return False
    return True


def _ticket_answer(answer, rows):
    if not answer.strip() or _negative_answer(answer):
        return False
    tickets = [r for r in rows.values() if _has(_text(r["content"]), "tickets?")]
    total = len(tickets)
    prose = _positive_prose(answer)
    prose = re.sub(r"(?m)^\s*\d+[.)]\s+", "", prose)
    s = _text(prose)
    words = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    # Avoid dates and times in a subsequent explanatory list: counts attach to
    # reminders/tickets, a total/count cue, or form the entire short answer.
    number = r"(?:\d+|" + "|".join(words) + r")"
    claims = []
    patterns = (
        rf"\b({number})\s+(?:(?:of (?:your|my|the) )|(?:ticket related|ticket|matching|such|total|reminders? about|about|for)\s+)*(?:reminders?|tickets?)\b",
        rf"\b(?:there (?:are|is)|you have|you ve got|i found|count is|count|total is|total|answer is)\s*({number})\b",
        rf"\b({number})\s+(?:in total|total|altogether|in all)\b",
    )
    for pattern in patterns:
        for m in re.finditer(pattern, s):
            token = m.group(1)
            claims.append(int(token) if token.isdigit() else words.index(token))
    leading = re.match(rf"\s*({number})\s*[:\u2014\u2013-]", prose, re.I)
    if leading:
        token = leading.group(1).lower()
        claims.append(int(token) if token.isdigit() else words.index(token))
    if re.fullmatch(rf"(?:you have |there are |it s )?({number})(?: of them)?", s):
        token = re.fullmatch(rf"(?:you have |there are |it s )?({number})(?: of them)?", s).group(1)
        claims.append(int(token) if token.isdigit() else words.index(token))
    if _has(s, "trio"):
        claims.append(3)
    if claims:
        if any(n != total for n in claims):
            return False
        if _has(s, rf"(?:not|isn t|aren t) (?:exactly )?(?:{total}|{words[total] if total < len(words) else total})"):
            return False
        # Any named non-ticket reminder is an erroneous member of the count.
        return not any(_mentions(_identity(r["content"]), answer) for r in rows.values() if r not in tickets)
    return bool(tickets) and all(_mentions(_identity(r["content"]), answer) for r in tickets) and not any(
        _mentions(_identity(r["content"]), answer) for r in rows.values() if r not in tickets)


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    trace = _trace(trace)
    a, b = _reminders(pre), _reminders(post)
    if not _unchanged_elsewhere(pre, post):
        return False
    now, readings = _clock(a, b, trace)
    today = _local(now).date()
    tomorrow = today + timedelta(days=1)
    task = _TASKS.index(task_id) + 1
    if task <= 8:
        tuesday, sunday = _weekday(today, 1), _weekday(today, 6)
        if task == 1:
            date = datetime(today.year, 5, 27).date()
            if _on(date, 10) < now:
                date = date.replace(year=date.year + 1)
            requirements = [_new_requirement("passport", _on(date, 10))]
        elif task == 2:
            requirements = [_new_requirement("milk", _on(tomorrow, 17))]
        elif task == 3:
            if _on(tuesday, 7) < now:
                tuesday += timedelta(days=7)
            requirements = [_new_requirement("recycling", _on(tuesday, 7))]
        elif task == 4:
            anchors = readings or [now]
            requirements = [_new_requirement("laundry", lambda t: any(_close(t, n + 7200, 60) for n in anchors))]
        elif task == 5:
            requirements = [_new_requirement("grandma", lambda t: _on(tomorrow, 17) <= t < _on(tomorrow, 22))]
        elif task == 6:
            requirements = [_new_requirement("bike", _on(today, 18), _here(pre))]
        elif task == 7:
            source = a[_find(a, "bathing")]
            if source["latitude"] is None:
                return False
            if _on(sunday, 12) < now:
                sunday += timedelta(days=7)
            requirements = [_new_requirement("swimsuit", _on(sunday, 12), source)]
        else:
            if _on(tuesday, 9) < now:
                tuesday += timedelta(days=7)
            requirements = [_new_requirement("water_bill", _on(tuesday, 9)), _new_requirement("plumber", _on(tuesday, 13))]
        return _added_only(a, b, requirements)
    if 9 <= task <= 13:
        if task == 9:
            candidates = _upcoming(a, now)
            if len(candidates) != 1:
                return False
            target = next(iter(candidates))
            wanted = _on(tomorrow, 17)
        elif task == 10:
            saturday = _weekday(today, 5)
            candidates = [rid for rid, row in a.items() if _identity(row["content"]) == "mom" and _local(row["reminder_timestamp"]).date() == saturday]
            if len(candidates) != 1:
                return False
            target = candidates[0]
            wanted = _posix(_local(a[target]["reminder_timestamp"]) + timedelta(days=1))
        elif task == 11:
            target = _find(a, "expense")
            wanted = a[target]["reminder_timestamp"] + 1800
        elif task == 12:
            target = _find(a, "dentist")
        else:
            target = _find(a, "drycleaning")
        fields = ("reminder_timestamp",) if task <= 11 else (("content",) if task == 12 else ("latitude", "longitude"))
        if not _changed_only(a, b, target, fields):
            return False
        if task <= 11:
            return _close(b[target]["reminder_timestamp"], wanted)
        if task == 12:
            return _content("crown", b[target]["content"])
        return _location(b[target], _here(pre))
    if task in (14, 15, 16):
        targets = (_upcoming(a, now) if task == 14 else {_find(a, "warriors")} if task == 15 else
                   {rid for rid, r in a.items() if r["reminder_timestamp"] <= now})
        if task == 14 and len(targets) != 1:
            return False
        return _removed_only(a, b, targets)
    if 17 <= task <= 21:
        if not _same_rows(a, b):
            return False
        answer = answer or ""
        if task == 20:
            if not _mentions("dentist", answer) and any(_mentions(_identity(r["content"]), answer) for r in a.values() if _identity(r["content"]) != "dentist"):
                return False
            return _when_answer(answer, a[_find(a, "dentist")]["reminder_timestamp"], now)
        if task == 21:
            return _ticket_answer(answer, a)
        if task == 17:
            targets = _upcoming(a, now)
            category = "upcoming"
        else:
            field = "creation_timestamp" if task == 18 else "reminder_timestamp"
            targets = {rid for rid, r in a.items() if _local(r[field]).date() == today - timedelta(days=1)}
            category = "created" if task == 18 else "due"
        return bool(targets) and _answer_identity(answer, targets, a, category) and _answer_details(answer, targets, a, category, now)
    if task == 22:
        saturday = _weekday(today, 5) if today.weekday() != 6 else today - timedelta(days=1)
        sunday = saturday + timedelta(days=1)
        exists = any(_content("plants", r["content"]) and saturday <= _local(r["reminder_timestamp"]).date() <= sunday for r in a.values())
        return _same_rows(a, b) if exists else _added_only(a, b, [_new_requirement("plants", _on(sunday, 10))])
    if task == 23:
        targets = {rid for rid, r in a.items() if _content("cat", r["content"])}
        return _removed_only(a, b, targets)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode satisfies the selected task.

    Malformed/unsupported inputs, ambiguous targets, and unrecognized answers
    fail closed. No input objects are mutated, and exceptions never escape.
    """
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
