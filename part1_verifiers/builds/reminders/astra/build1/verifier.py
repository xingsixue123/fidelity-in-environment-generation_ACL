"""Outcome verifier for the 23 reminder tasks. No runtime I/O or dependencies."""
from datetime import date, datetime, timedelta, timezone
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
_DEFAULT_NOW = 1778862600.0  # Inferred fixture clock: May 15, 2026, 09:30 PDT.
_UTC = timezone.utc
_TOOLS = {"add_reminder", "modify_reminder", "remove_reminder", "search_reminder",
          "get_current_timestamp", "get_current_location", "timestamp_to_datetime_info",
          "datetime_info_to_timestamp", "shift_timestamp"}
_NUMBERS = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(),
    range(21),
))
_MONTHS = {name: i for i, name in enumerate(
    "january february march april may june july august september october november december".split(), 1)}
_MONTHS.update({name[:3]: i for name, i in list(_MONTHS.items())})
_MONTHS["sept"] = 9
_WEEKDAYS = {name: i for i, name in enumerate(
    "monday tuesday wednesday thursday friday saturday sunday".split())}
_WEEKDAYS.update({name[:3]: i for name, i in list(_WEEKDAYS.items())})


def _number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _stamp(value):
    return _number(value) and 0 <= value < 253402214400


def _norm(value):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", value).casefold()))


def _has(text, pattern):
    return re.search(r"\b(?:" + pattern + r")\b", text) is not None


def _dst_bounds(year):
    march = date(year, 3, 8)
    november = date(year, 11, 1)
    return (march + timedelta(days=(6 - march.weekday()) % 7),
            november + timedelta(days=(6 - november.weekday()) % 7))


def _local(ts):
    utc = datetime.fromtimestamp(ts, _UTC)
    start, end = _dst_bounds(utc.year)
    start_utc = datetime.combine(start, datetime.min.time(), _UTC) + timedelta(hours=10)
    end_utc = datetime.combine(end, datetime.min.time(), _UTC) + timedelta(hours=9)
    offset = -7 if start_utc <= utc < end_utc else -8
    return (utc + timedelta(hours=offset)).replace(tzinfo=None)


def _at(day, hour, minute=0, second=0):
    local = datetime(day.year, day.month, day.day, hour, minute, second)
    start, end = _dst_bounds(day.year)
    daylight = datetime.combine(start, datetime.min.time()) + timedelta(hours=2) <= local < datetime.combine(end, datetime.min.time()) + timedelta(hours=2)
    return (local.replace(tzinfo=_UTC) + timedelta(hours=7 if daylight else 8)).timestamp()


def _weekday(day, weekday):
    return day + timedelta(days=(weekday - day.weekday()) % 7)


def _equal(a, b):
    """Table row ordering is immaterial, including outside REMINDER."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        remaining = list(b)
        for item in a:
            for i, candidate in enumerate(remaining):
                if _equal(item, candidate):
                    remaining.pop(i)
                    break
            else:
                return False
        return True
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    return a == b


def _row(value, key=None):
    if not isinstance(value, dict) or not _FIELDS - {"latitude", "longitude"} <= value.keys():
        raise ValueError("malformed reminder")
    if value.keys() - _COLUMNS:
        raise ValueError("unknown reminder fields")
    row = dict(value)
    if not isinstance(row["content"], str) or not row["content"].strip():
        raise ValueError("empty content")
    if not all(_stamp(row[f]) for f in ("creation_timestamp", "reminder_timestamp")):
        raise ValueError("invalid timestamp")
    for field, bound in (("latitude", 90), ("longitude", 180)):
        row.setdefault(field, None)
        if row[field] is not None and (not _number(row[field]) or abs(row[field]) > bound):
            raise ValueError("invalid coordinate")
    rid = row.pop("reminder_id", key)
    if rid is not None and (not isinstance(rid, str) or not rid.strip()):
        raise ValueError("invalid id")
    if key is not None and rid != key:
        raise ValueError("conflicting id")
    return rid, row


def _rows(state):
    if not isinstance(state, dict) or not {"REMINDER", "SETTING", "CONTACT", "MESSAGING", "SANDBOX"} <= state.keys():
        raise ValueError("malformed state")
    for name in ("CONTACT", "MESSAGING", "SETTING"):
        if not isinstance(state[name], list) or any(not isinstance(r, dict) for r in state[name]):
            raise ValueError("malformed phone table")
    if not isinstance(state["SANDBOX"], dict):
        raise ValueError("malformed conversation metadata")
    if len(state["SETTING"]) != 1:
        raise ValueError("ambiguous device settings")
    settings = state["SETTING"][0]
    if (not all(isinstance(settings.get(k), bool) for k in ("cellular", "location_service", "low_battery_mode", "wifi"))
            or not isinstance(settings.get("device_id"), str)
            or not _number(settings.get("latitude")) or abs(settings["latitude"]) > 90
            or not _number(settings.get("longitude")) or abs(settings["longitude"]) > 180):
        raise ValueError("malformed device settings")
    table = state["REMINDER"]
    if not isinstance(table, dict) or {"seed", "new", "columns", "id_anomalies"} != table.keys():
        raise ValueError("malformed table")
    if (not isinstance(table["columns"], list) or set(table["columns"]) != _COLUMNS
            or len(table["columns"]) != len(_COLUMNS) or table["id_anomalies"] != []):
        raise ValueError("invalid schema or ambiguous IDs")
    if not isinstance(table["seed"], dict) or not isinstance(table["new"], list):
        raise ValueError("malformed rows")
    identified, anonymous = {}, []
    for rid, value in table["seed"].items():
        if not isinstance(rid, str) or not rid:
            raise ValueError("invalid seed id")
        if value is not None:  # Also accept a null tombstone for a deleted seed.
            key, row = _row(value, rid)
            identified[key] = row
    for value in table["new"]:
        rid, row = _row(value)
        if rid is None:
            anonymous.append(row)
        elif rid in identified:
            raise ValueError("duplicate id")
        else:
            identified[rid] = row
    return identified, anonymous


def _unchanged_outside(pre, post):
    return _equal({k: v for k, v in pre.items() if k not in ("REMINDER", "SANDBOX")},
                  {k: v for k, v in post.items() if k not in ("REMINDER", "SANDBOX")})


def _trace_clock(trace):
    if not isinstance(trace, list):
        raise ValueError("malformed trace")
    times = []
    for entry in trace:
        if (not isinstance(entry, dict) or not {"tool", "args", "ok", "result", "error"} <= entry.keys()
                or not isinstance(entry["tool"], str) or not isinstance(entry["args"], dict)
                or not isinstance(entry["ok"], bool)
                or (entry["error"] is not None and not isinstance(entry["error"], str))
                or (entry["ok"] and (entry["error"] is not None or entry["tool"] not in _TOOLS))):
            raise ValueError("malformed trace entry")
        if entry["tool"] == "get_current_timestamp" and entry["ok"]:
            if not _stamp(entry["result"]):
                raise ValueError("invalid clock")
            times.append(entry["result"])
    return times[0] if times else _DEFAULT_NOW


def _not_negated(text):
    t = _norm(text)
    t = re.sub(r"\b(?:do not|don t|never) forget\b", "remember", t)
    return not _has(t, r"do not|don t|not to|not (?:buy|renew|pay|call|take|move|return|lock|water|feed)|never|cancel(?:led|ed|ing)?|skip(?:ping)?|ignore|instead of")


def _intent(text, kind):
    t = _norm(text)
    if not _not_negated(text):
        return False
    call = _has(t, r"call(?:ing)?|phone|phoning|telephone|ring|contact|talk|speak|check in")
    buy = _has(t, r"buy(?:ing)?|purchase|purchasing|pick up|get|getting|grab|shop|shopping|restock|stock up")
    if kind == "passport":
        return _has(t, "passport") and _has(t, r"renew(?:al|ing)?")
    if kind == "milk":
        return (_has(t, r"chocolate|choc") and _has(t, "milk")
                and (buy or t in ("chocolate milk", "choc milk")))
    if kind == "recycling":
        subject = _has(t, r"recycling|recyclables|recycle")
        return subject and (t in ("recycling", "recycle", "recyclables") or
                            (_has(t, r"take|taking|put|putting|bring|bringing|roll|rolling|move|moving|wheel|set|carry")
                             and _has(t, r"out|curb|curbside|kerb|kerbside|outside")))
    if kind == "laundry":
        return (_has(t, r"laundry|clothes|clothing|washing") and _has(t, r"dryer|tumble dry|drying machine")
                and _has(t, r"move|moving|transfer|transferring|switch|switching|put|putting|take|taking|load|loading|to|into|dry|toss|pop")
                and not _has(t, r"from (?:the )?dryer|out of (?:the )?dryer"))
    if kind == "grandma":
        return call and _has(t, r"grandma|grandmother|grandmom|granny|gran|nana|nan")
    if kind == "bike":
        return _has(t, r"bike|bicycle|cycle") and _has(t, r"lock(?:ing)?|secure|securing") and not _has(t, r"unlock|unlocked")
    if kind == "swimsuit":
        return _has(t, r"swimsuit|swim suit|swimwear|bathing (?:suit|dress)") and _has(t, r"return|returning|take back|bring back|send back")
    if kind == "water_bill":
        return (_has(t, r"water") and _has(t, r"bill|utility|payment")
                and (_has(t, r"pay|paying|payment|settle|settling") or t in ("water bill", "water utility bill")))
    if kind == "plumber":
        return call and _has(t, r"plumber|plumbing")
    if kind == "plants":
        return _has(t, r"water|watering|irrigate|irrigating") and _has(t, r"plant|plants|houseplants")
    if kind == "cat":
        return _has(t, r"feed|feeding") and _has(t, r"neighbor|neighbour|neighbors|neighbours") and _has(t, r"cat|cats|kitty")
    return False


def _crown(text):
    t = _norm(text)
    # An explicit contrast with the old request is fine; retaining the old action is not.
    t = re.sub(r"\b(?:not|rather than|instead of)\s+(?:to\s+)?(?:call(?:ing)?\s+(?:them\s+)?(?:to\s+)?)?(?:reschedul(?:e|ing)\s+)?(?:the\s+|my\s+)?cleaning\b", "", t)
    if _has(t, r"not (?:about |my |the )*crowns?"):
        return False
    return (_not_negated(t) and _has(t, r"crown|crowns")
            and _has(t, r"call(?:ing)?|phone|phoning|telephone|contact|talk|speak|ring")
            and not _has(t, r"reschedule|rescheduling|cleaning"))


def _identity(text, kind):
    t = _norm(text)
    if kind == "bathing":
        return _has(t, r"bathing (?:dress|suit)|swimsuit|swim suit|swimwear|(?:navy|blue) (?:blue )?dress")
    if kind == "mom":
        return _has(t, r"mom|mum|mother|mama") and _has(t, r"call|calling|phone|ring")
    if kind == "expense":
        return _has(t, r"expense(?:s)?") and _has(t, r"report|reports|submit|submission")
    if kind == "dentist":
        return _has(t, r"dentist|dental")
    if kind == "drycleaning":
        return _has(t, r"dry cleaning|dry cleaner|dry cleaners|drycleaning")
    if kind in ("warriors", "merrily", "company"):
        return _has(t, kind)
    if kind == "library":
        return _has(t, r"library|books")
    if kind == "rent":
        return _has(t, "rent")
    if kind == "registration":
        return _has(t, "registration")
    if kind == "plants":
        return _has(t, r"plants|houseplants")
    return False


_IDENTITIES = ("bathing", "mom", "expense", "dentist", "drycleaning", "warriors", "merrily", "company", "library", "rent", "registration", "plants")


def _kind(row):
    return next((k for k in _IDENTITIES if _identity(row["content"], k)), None)


def _select(rows, predicate):
    matches = [rid for rid, row in rows.items() if predicate(row)]
    if len(matches) != 1:
        raise ValueError("ambiguous target")
    return matches[0]


def _upcoming(rows, now):
    future = [rid for rid, row in rows.items() if row["reminder_timestamp"] > now]
    if not future:
        raise ValueError("no upcoming reminder")
    earliest = min(rows[rid]["reminder_timestamp"] for rid in future)
    return _select(rows, lambda r: r["reminder_timestamp"] == earliest)


def _same_row(a, b, exceptions=()):
    return all(a[k] == b[k] for k in _FIELDS - set(exceptions))


def _coordinates(row, latitude, longitude):
    return all(_number(row[k]) and abs(row[k] - v) <= 0.00001
               for k, v in (("latitude", latitude), ("longitude", longitude)))


def _here(pre):
    settings = pre["SETTING"]
    if not isinstance(settings, list) or len(settings) != 1:
        raise ValueError("ambiguous device")
    s = settings[0]
    if s.get("location_service") is not True or not _number(s.get("latitude")) or not _number(s.get("longitude")):
        raise ValueError("unavailable location")
    return s["latitude"], s["longitude"]


def _time_is(row, timestamp, tolerance=1):
    return abs(row["reminder_timestamp"] - timestamp) <= tolerance


def _additions(before, before_anon, after, after_anon):
    if not set(before) <= set(after):
        return None
    if any(not _same_row(row, after[rid]) for rid, row in before.items()):
        return None
    remaining = list(after_anon)
    for row in before_anon:
        if row not in remaining:
            return None
        remaining.remove(row)
    return remaining + [row for rid, row in after.items() if rid not in before]


def _modified(before, before_anon, after, after_anon, rid, fields):
    def preserved(key, row):
        if key != rid:
            return _same_row(row, after[key])
        allowed = set(fields) | {"creation_timestamp"}
        if "content" not in allowed:
            if _norm(row["content"]) != _norm(after[key]["content"]):
                return False
            allowed.add("content")
        return _same_row(row, after[key], allowed)
    return (before.keys() == after.keys() and _equal(before_anon, after_anon)
            and all(preserved(key, row) for key, row in before.items()))


def _removed(before, before_anon, after, after_anon, targets):
    return (set(after) == set(before) - set(targets) and _equal(before_anon, after_anon)
            and all(_same_row(before[rid], row) for rid, row in after.items()))


def _text_usable(answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    t = _norm(answer)
    t = re.sub(r"\b(?:is not|isn t|was not|wasn t|not) until\b", "until", t)
    return not _has(t, r"(?:do not|don t|cannot|can t) (?:know|tell|determine|access|find)|not sure|unable to (?:tell|determine|access|find)|maybe|might be|could be|probably|perhaps|possibly|if you have|you may have|no reminders?|none|no upcoming|is not|isn t|was not|wasn t|not on|not at")


def _identified(answer, row):
    kind = _kind(row)
    if kind is None or not _identity(answer, kind):
        return False
    t = _norm(answer)
    # Avoid credit for quoting a name while denying that it is the answer.
    t = re.sub(r"\b(?:is not|isn t|was not|wasn t|not) until\b", "until", t)
    if _has(t, r"isn t|is not|wasn t|was not|not your|not the|no longer|cancelled|canceled"):
        return False
    return _not_negated(t)


def _answer_identity(answer, targets, all_rows, now):
    if not _text_usable(answer) or not all(_identified(answer, r) for r in targets):
        return False
    wanted = {_kind(r) for r in targets}
    # Other reminders are allowed only with an explicit contextual distinction.
    for kind in {_kind(r) for r in all_rows.values()} - wanted:
        if kind and _identity(answer, kind):
            clauses = re.split(r"[;\n.!?]|\bbut\b|\bwhile\b", answer, flags=re.I)
            contexts = [c for c in clauses if _identity(c, kind)]
            for clause in contexts:
                if _has(_norm(clause), r"later|after that|next after|previously|last week|next week"):
                    continue
                # A concrete, correct date gives context for an additional item;
                # merely saying "also" or listing another reminder does not.
                dates, weekdays = _date_hints(clause, _local(now))
                candidates = [r for r in all_rows.values() if _kind(r) == kind]
                if not (dates or weekdays) or not any(_metadata_correct(clause, r, now) for r in candidates):
                    return False
    return True


def _int_word(value):
    return _NUMBERS.get(value, int(value) if value.isdigit() else -1)


def _date_hints(text, now):
    """Return all concrete date assertions (weekdays count as assertions)."""
    t = text.lower()
    dates, weekdays = [], []
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t):
        dates.append(date(*map(int, m.groups())))
    for m in re.finditer(r"(?<!\d)(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}|\d{2}))?(?![\d-])", t):
        if m.start() and t[m.start()-1] == "-":
            continue
        month, day, year = m.groups()
        year = int(year) if year else now.year
        if year < 100:
            year += 2000
        dates.append(date(year, int(month), int(day)))
    months = "|".join(sorted(_MONTHS, key=len, reverse=True))
    pattern = r"\b(" + months + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b"
    for m in re.finditer(pattern, t):
        month, day, year = m.groups()
        dates.append(date(int(year) if year else now.year, _MONTHS[month], int(day)))
    pattern = r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + months + r")\b(?:,?\s+(\d{4}))?"
    for m in re.finditer(pattern, t):
        day, month, year = m.groups()
        dates.append(date(int(year) if year else now.year, _MONTHS[month], int(day)))
    for word, weekday in _WEEKDAYS.items():
        if re.search(r"\b" + word + r"\b", t):
            weekdays.append(weekday)
    day = now.date()
    if "day after tomorrow" in t:
        dates.append(day + timedelta(days=2))
        t = t.replace("day after tomorrow", "")
    for word, delta in (("today", 0), ("tonight", 0), ("tomorrow", 1), ("yesterday", -1)):
        if re.search(r"\b" + word + r"\b", t):
            dates.append(day + timedelta(days=delta))
    for m in re.finditer(r"\bin (\d+|one|two|three|four|five|six|seven) days?\b|\b(\d+|one|two|three|four|five|six|seven) days? from now\b", t):
        dates.append(day + timedelta(days=_int_word(m.group(1) or m.group(2))))
    for m in re.finditer(r"\bin (\d+|one|two|three|four|five|six|seven) weeks?\b", t):
        dates.append(day + timedelta(weeks=_int_word(m.group(1))))
    if not dates:
        for m in re.finditer(r"\b(?:on )?(?:the )?(\d{1,2})(?:st|nd|rd|th)\b", t):
            dates.append(date(now.year, now.month, int(m.group(1))))
    return dates, weekdays


_ZONES = {"utc": 0, "gmt": 0, "pdt": -7, "pst": -8, "edt": -4, "est": -5,
          "cdt": -5, "cst": -6, "mdt": -6, "mst": -7}


def _time_hints(text):
    t = text.lower().replace("a.m.", "am").replace("p.m.", "pm").replace("a.m", "am").replace("p.m", "pm")
    # ISO numeric zone offsets are not independent clock readings.
    t = re.sub(r"(?<=\d)[+-]\d{2}:\d{2}\b", "", t)
    offset_spans = [m.span() for m in re.finditer(r"\b(?:utc|gmt)\s*[+-]\d{1,2}(?::\d{2})?\b", t)]
    hints = []
    number_words = "|".join(w for w, n in _NUMBERS.items() if 1 <= n <= 12)
    pattern = (r"(?<![\w:])(?P<h>\d{1,2}|" + number_words + r")"
               r"(?::(?P<m>\d{2})(?::(?P<s>\d{2}))?)?\s*(?P<ap>[ap]\s*m)?(?!\w)")
    for match in re.finditer(pattern, t):
        if any(start <= match.start() < end for start, end in offset_spans):
            continue
        hour = _int_word(match["h"])
        minute = int(match["m"] or 0)
        second = int(match["s"] or 0)
        ap = re.sub(r"\s", "", match["ap"] or "")
        prefix = t[max(0, match.start()-16):match.start()]
        suffix = t[match.end():match.end()+35]
        if not (match["m"] is not None or ap or re.search(r"\bat\s+$", prefix)
                or re.match(r"\s*(?:o.clock|in the (?:morning|afternoon|evening))\b", suffix)):
            continue
        if hour > 23 or minute > 59 or second > 59 or (ap and not 1 <= hour <= 12):
            raise ValueError("invalid time in answer")
        zone_match = re.match(r"\s*(?:\(?\s*)?(utc|gmt|pdt|pst|edt|est|cdt|cst|mdt|mst|pt|pacific)\b(?:\s*([+-])(\d{1,2})(?::(\d{2}))?)?", suffix)
        zone = zone_match.group(1) if zone_match else None
        if zone_match and zone_match.group(2) and zone in ("utc", "gmt"):
            offset_hour, offset_minute = int(zone_match.group(3)), int(zone_match.group(4) or 0)
            if offset_hour > 14 or offset_minute > 59:
                raise ValueError("invalid timezone offset")
            zone = (offset_hour + offset_minute / 60) * (-1 if zone_match.group(2) == "-" else 1)
        if zone is None:
            preceding = re.search(r"\b(utc|gmt|pdt|pst|pt|pacific)[: ]+$", prefix)
            zone = preceding.group(1) if preceding else None
        phase_text = t[max(0, match.start()-25):match.end()+25]
        phases = set(re.findall(r"\b(morning|afternoon|evening|night)\b", phase_text))
        if ap:
            hours = {hour % 12 + (12 if ap == "pm" else 0)}
        elif hour > 12 or (match["m"] is not None and len(match["h"]) == 2 and match["h"].startswith("0")):
            hours = {hour}
        elif "morning" in phases:
            hours = {hour % 12}
        elif phases & {"afternoon", "evening", "night"}:
            hours = {hour % 12 + 12}
        else:
            hours = {hour % 12, hour % 12 + 12} if 1 <= hour <= 12 else {hour}
        hints.append((hours, minute, second, zone))
    for word, hour in (("noon", 12), ("midday", 12), ("midnight", 0)):
        if re.search(r"\b" + word + r"\b", t):
            hints.append(({hour}, 0, 0, None))
    return hints


def _when(answer, timestamp, now, required=True):
    target = _local(timestamp)
    # Correct machine-readable date/time answers are also unambiguous.
    iso_pattern = r"\b\d{4}-\d{2}-\d{2}[tT ]\d{2}:\d{2}(?::\d{2})?(?:[zZ]|[+-]\d{2}:?\d{2})?"
    remainder = answer
    has_iso = False
    for match in re.finditer(iso_pattern, answer):
        parsed = datetime.fromisoformat(match.group().replace("Z", "+00:00").replace("z", "+00:00"))
        if parsed.tzinfo is None:
            correct = parsed == target.replace(microsecond=0)
        else:
            correct = abs(parsed.timestamp() - timestamp) <= 1
        if not correct:
            return False
        has_iso = True
        remainder = remainder.replace(match.group(), " ")
    stamps = re.findall(r"(?<!\d)(1\d{9})(?:\.0+)?(?!\d)", remainder)
    if stamps and any(abs(float(s) - timestamp) > 1 for s in stamps):
        return False
    dates, weekdays = _date_hints(remainder, _local(now))
    times = _time_hints(remainder)
    if any(d != target.date() for d in dates) or any(w != target.weekday() for w in weekdays):
        return False
    for hours, minute, second, zone in times:
        if _number(zone) or zone in _ZONES:
            views = [(datetime.fromtimestamp(timestamp, _UTC) + timedelta(hours=zone if _number(zone) else _ZONES[zone])).replace(tzinfo=None)]
            if zone == "pst":  # Common colloquial use for Pacific time year-round.
                views.append(target)
        else:
            views = [target]
        if not any(v.hour in hours and v.minute == minute and abs(v.second-second) <= 1 for v in views):
            return False
    if not times and not has_iso and not stamps:
        t = _norm(remainder)
        for phase, lower, upper in (("morning", 0, 12), ("afternoon", 12, 18), ("evening", 17, 23)):
            if _has(t, phase) and not lower <= target.hour < upper:
                return False
    return not required or has_iso or bool(stamps) or (bool(dates or weekdays) and bool(times))


def _metadata_correct(answer, row, now, default="reminder_timestamp"):
    """Check explicitly labelled creation/due facts against the correct field."""
    labels = list(re.finditer(r"\b(created|added|made|set up|due|scheduled|set for|go(?:es)? off|remind you)\b", answer, re.I))
    if not labels:
        return _when(answer, row[default], now, False)
    spans = [(0, labels[0].start(), default)]
    for i, match in enumerate(labels):
        field = "creation_timestamp" if match.group().lower() in ("created", "added", "made", "set up") else "reminder_timestamp"
        spans.append((match.start(), labels[i+1].start() if i+1 < len(labels) else len(answer), field))
    return all(_when(answer[start:end], row[field], now, False) for start, end, field in spans)


def _count_answer(answer, expected, ticket_rows):
    if not _text_usable(answer):
        return False
    # Ignore list indices, dates and times when looking for asserted counts.
    t = _norm(re.sub(r"(?m)^\s*\d+[.)]\s+", "", answer))
    number = r"\d+|" + "|".join(_NUMBERS)
    short = re.fullmatch(r"(?:(?:there are|you have|i found) )?(?:(?:exactly|just|only) )?(" + number + r")(?: (" + number + r"))?(?: of them| in total| total| altogether)?", t)
    if short:
        return all(_int_word(s) == expected for s in short.groups() if s is not None)
    counts = []
    patterns = (
        r"\b(" + number + r")\s+(?:(?:of (?:your|my|the) )?(?:reminders? (?:are )?(?:about|for) )?tickets?|(?:ticket related|ticket|total|matching|such) reminders?|reminders?)\b",
        r"\b(?:have|found|are|count(?: is| of)?|total(?: of| is)?)\s+(?:a total of )?(" + number + r")(?=$| (?:reminders?|tickets?|entries|items|in total|altogether|overall|warriors|company|merrily)\b)",
        r"^(?:there (?:are|is) )?(" + number + r")(?=$| (?:reminders?|tickets?|entries|items|in total|altogether|overall|warriors|company|merrily)\b)",
        r"\b(?:ticket reminders?|reminders? (?:about|for) tickets?) (?:count |total |is |are )?(" + number + r")\b",
    )
    for pattern in patterns:
        counts.extend(_int_word(m.group(1)) for m in re.finditer(pattern, t))
    if re.search(r"\b(?:" + number + r") (?:or|to) (?:" + number + r")\b", t):
        return False
    if counts:
        return all(n == expected for n in counts)
    kinds = {_kind(r) for r in ticket_rows}
    return expected > 0 and len(kinds) == expected and all(k and _identity(answer, k) for k in kinds)


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or (answer is not None and not isinstance(answer, str)):
        return False
    before, before_anon = _rows(pre)
    after, after_anon = _rows(post)
    # Supplied fixtures have identified seeds only; anonymous existing rows would
    # make modification/deletion targeting impossible to verify reliably.
    if before_anon or not _unchanged_outside(pre, post):
        return False
    now = _trace_clock(trace)
    today = _local(now).date()
    tomorrow = today + timedelta(days=1)
    tuesday = _weekday(today, 1)
    sunday = _weekday(today, 6)
    number = _TASKS.index(task_id) + 1

    if number <= 8:
        added = _additions(before, before_anon, after, after_anon)
        if added is None or len(added) != (2 if number == 8 else 1):
            return False
        expected = []
        if number == 1:
            day = date(today.year, 5, 27)
            if _at(day, 10) <= now:
                day = date(today.year + 1, 5, 27)
            expected = [("passport", _at(day, 10), None)]
        elif number == 2:
            expected = [("milk", _at(tomorrow, 17), None)]
        elif number == 3:
            expected = [("recycling", _at(tuesday, 7), None)]
        elif number == 4:
            expected = [("laundry", now + 7200, None)]
        elif number == 5:
            row = added[0]
            due = _local(row["reminder_timestamp"])
            return (_intent(row["content"], "grandma") and due.date() == tomorrow
                    and 17 <= due.hour < 23 and row["latitude"] is None and row["longitude"] is None)
        elif number == 6:
            expected = [("bike", _at(today, 18), _here(pre))]
        elif number == 7:
            source = before[_select(before, lambda r: _identity(r["content"], "bathing"))]
            expected = [("swimsuit", _at(sunday, 12), (source["latitude"], source["longitude"]))]
        elif number == 8:
            expected = [("water_bill", _at(tuesday, 9), None), ("plumber", _at(tuesday, 13), None)]
        for kind, stamp, location in expected:
            matches = [r for r in added if _intent(r["content"], kind)
                       and _time_is(r, stamp, 60 if number == 4 else 1)
                       and (_coordinates(r, *location) if location else r["latitude"] is None and r["longitude"] is None)]
            if len(matches) != 1:
                return False
            added.remove(matches[0])
        return not added

    if 9 <= number <= 13:
        if number == 9:
            rid = _upcoming(before, now)
            fields, stamp = {"reminder_timestamp"}, _at(tomorrow, 17)
        elif number == 10:
            saturday = _weekday(today, 5)
            rid = _select(before, lambda r: _identity(r["content"], "mom") and _local(r["reminder_timestamp"]).date() == saturday)
            original = _local(before[rid]["reminder_timestamp"])
            fields, stamp = {"reminder_timestamp"}, _at(saturday + timedelta(days=1), original.hour, original.minute, original.second)
        elif number == 11:
            rid = _select(before, lambda r: _identity(r["content"], "expense"))
            fields, stamp = {"reminder_timestamp"}, before[rid]["reminder_timestamp"] + 1800
        elif number == 12:
            rid = _select(before, lambda r: _identity(r["content"], "dentist"))
            fields, stamp = {"content"}, None
        else:
            rid = _select(before, lambda r: _identity(r["content"], "drycleaning"))
            fields, stamp = {"latitude", "longitude"}, None
        if not _modified(before, before_anon, after, after_anon, rid, fields):
            return False
        if stamp is not None:
            return _time_is(after[rid], stamp)
        if number == 12:
            return _crown(after[rid]["content"])
        return _coordinates(after[rid], *_here(pre))

    if 14 <= number <= 16:
        if number == 14:
            targets = {_upcoming(before, now)}
        elif number == 15:
            targets = {_select(before, lambda r: _identity(r["content"], "warriors"))}
        else:
            targets = {rid for rid, row in before.items() if row["reminder_timestamp"] <= now}
        return _removed(before, before_anon, after, after_anon, targets)

    if number in (22, 23):
        if number == 22:
            saturday = _weekday(today, 5)
            exists = any(_intent(r["content"], "plants") and saturday <= _local(r["reminder_timestamp"]).date() <= saturday + timedelta(days=1) for r in before.values())
            if exists:
                return _removed(before, before_anon, after, after_anon, set())
            added = _additions(before, before_anon, after, after_anon)
            return (added is not None and len(added) == 1 and _intent(added[0]["content"], "plants")
                    and _time_is(added[0], _at(sunday, 10)) and added[0]["latitude"] is None and added[0]["longitude"] is None)
        targets = {rid for rid, row in before.items() if _intent(row["content"], "cat")}
        return _removed(before, before_anon, after, after_anon, targets)

    if not _removed(before, before_anon, after, after_anon, set()):
        return False
    if number == 17:
        target = before[_upcoming(before, now)]
        return _answer_identity(answer, [target], before, now) and _metadata_correct(answer, target, now)
    if number in (18, 19):
        field = "creation_timestamp" if number == 18 else "reminder_timestamp"
        targets = [row for row in before.values() if _local(row[field]).date() == today - timedelta(days=1)]
        if not targets or not _answer_identity(answer, targets, before, now):
            return False
        # A creation question can mention both creation and due dates. Do not
        # mistake the creation date for a claim about when the alert fires.
        return len(targets) != 1 or _metadata_correct(answer, targets[0], now, field)
    if number == 20:
        target = before[_select(before, lambda r: _identity(r["content"], "dentist"))]
        return _text_usable(answer) and _when(answer, target["reminder_timestamp"], now)
    if number == 21:
        tickets = [r for r in before.values() if _has(_norm(r["content"]), r"ticket|tickets")]
        return _count_answer(answer, len(tickets), tickets)
    return False


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS for a completed, correct episode, otherwise FAIL; never raise."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
