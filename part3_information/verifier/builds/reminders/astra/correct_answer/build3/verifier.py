"""Deterministic, in-memory outcome verifier for the 23 reminder tasks."""
from __future__ import annotations

import calendar
import math
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone

# The supplied reference episodes establish the frozen device clock.  It is not
# present in the state export; a successful clock read takes precedence.
_DEFAULT_NOW = 1778862600.0
_TASKS = (
    't01_add_passport_date', 't02_add_tomorrow_5pm_milk',
    't03_add_weekday_recycling', 't04_add_in_two_hours_laundry',
    't05_add_tomorrow_evening_grandma', 't06_add_here_bike',
    't07_add_same_place_swimsuit', 't08_add_two_tuesday',
    't09_modify_upcoming_tomorrow', 't10_modify_saturday_mom_to_sunday',
    't11_modify_snooze_expense', 't12_modify_dentist_content',
    't13_modify_drycleaning_here', 't14_remove_upcoming',
    't15_remove_warriors', 't16_remove_gone_off', 't17_answer_upcoming',
    't18_answer_created_yesterday', 't19_answer_due_yesterday',
    't20_answer_dentist_when', 't21_answer_count_tickets',
    't22_noop_plants_exist', 't23_noop_no_cat_reminder',
)
_FIELDS = {'content', 'creation_timestamp', 'reminder_timestamp',
           'latitude', 'longitude'}
_UTC = timezone.utc


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _close(a, b, tolerance=1.0):
    return _number(a) and _number(b) and abs(a - b) <= tolerance


def _nth_sunday(year, month, n):
    first = date(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def _la_offset(ts):
    # Modern US DST, calculated without zoneinfo's filesystem/database access.
    year = datetime.fromtimestamp(ts, _UTC).year
    start = datetime.combine(_nth_sunday(year, 3, 2), datetime.min.time(), _UTC)
    end = datetime.combine(_nth_sunday(year, 11, 1), datetime.min.time(), _UTC)
    return -7 if (start + timedelta(hours=10)).timestamp() <= ts < (end + timedelta(hours=9)).timestamp() else -8


def _local(ts):
    return datetime.fromtimestamp(ts, timezone(timedelta(hours=_la_offset(ts))))


def _stamp(day, hour=0, minute=0, second=0):
    naive = datetime(day.year, day.month, day.day, hour, minute, second)
    start, end = _nth_sunday(day.year, 3, 2), _nth_sunday(day.year, 11, 1)
    dst = start < day < end or day == start and hour >= 3 or day == end and hour < 1
    return (naive.replace(tzinfo=_UTC) + timedelta(hours=7 if dst else 8)).timestamp()


def _weekday(day, weekday):
    return day + timedelta(days=(weekday - day.weekday()) % 7)


def _text(s):
    s = unicodedata.normalize('NFKC', s).lower().replace('’', "'")
    s = re.sub(r'[\*_`]', '', s)
    s = re.sub(r'\ba\s*\.\s*m\s*\.?', 'am', s)
    s = re.sub(r'\bp\s*\.\s*m\s*\.?', 'pm', s)
    s = s.replace('–', '-').replace('—', ' - ')
    return re.sub(r'\s+', ' ', s).strip()


def _has(s, pattern):
    return re.search(r'\b(?:' + pattern + r')\b', s) is not None


def _topic(s, topic):
    patterns = {
        'dress': r'bathing\s+dress|swim(?:ming)?\s+dress|navy\s+(?:blue\s+)?dress',
        'mom': r'(?:call|phone|ring|contact)\w*\s+(?:my\s+|your\s+|the\s+)?(?:mom|mum|mother)',
        'expense': r'expense\s+reports?',
        'dentist': r'dentist|dental',
        'dry': r'dry[ -]?clean(?:ing|er|ers)?',
        'warriors': r'warriors?',
        'merrily': r'merrily',
        'company': r'company(?:\s+(?:in\s+)?(?:sf|san\s+francisco))?',
        'library': r'library\s+books?|return\w*\s+(?:the\s+)?books?',
        'plants': r'water\w*\s+(?:(?:the|my|your)\s+)?plants?|plant\s+watering',
        'rent': r'rent',
        'registration': r'(?:car|vehicle)\s+registration',
        'cat': r'cat',
    }
    return _has(s, patterns[topic])


def _positive_content(s):
    s = re.sub(r"\b(?:do not|don't|never) forget\b", 'remember', s)
    return not _has(s, r"do\s+not|don't|never|skip|cancel(?:led)?|avoid|ignore|not\s+(?:to\s+)?(?:renew|buy|purchase|take|move|call|lock|return|pay|water)")


def _content(s, kind):
    s = _text(s)
    if not _positive_content(s):
        return False
    rules = {
        'passport': (r'renew\w*|extend\w*', r'passports?'),
        'milk': (r'buy\w*|purchas\w*|get|getting|pick\w*\s+up|grab\w*|shop\w*', r'chocolate(?:[ -]+flavou?red)?\s+milk'),
        'recycling': (r'(?:tak\w*|put\w*|bring\w*|set\w*)\b.{0,45}\bout|curb|empty\w*|recycling\s+(?:collection|pickup|pick[ -]?up)', r'recycl\w*'),
        'laundry': (r'mov\w*|transfer\w*|put\w*|switch\w*|load\w*|dry\w*', r'laundry|clothes|wash|washing', r'dryer|tumble\s+dry\w*'),
        'grandma': (r'call\w*|phone\w*|ring\w*|contact\w*|speak|talk', r'grandma|grandmother|granny|nana|nan|gran'),
        'bike': (r'lock\w*|secur\w*', r'bike|bicycle|cycle'),
        'swimsuit': (r'return\w*|(?:tak\w*|bring\w*)\b.{0,45}\bback', r'swim\s*suit|swimming\s+suit|bathing\s+suit|swimwear|swimming\s+costume'),
        'water': (r'pay\w*|settl\w*', r'water', r'bill|invoice|payment'),
        'plumber': (r'call\w*|phone\w*|ring\w*|contact\w*|speak|talk', r'plumber|plumbing'),
        'crown': (r'call\w*|phone\w*|ring\w*|contact\w*|speak|talk|discuss\w*|ask\w*', r'dentist|dental', r'crown'),
        'plants': (r'water\w*', r'plants?'),
    }
    if kind == 'crown':
        # A clarifying "not to reschedule the cleaning" is harmless, but leaving
        # the old task as a second active instruction is not.
        active = re.sub(r'\b(?:not|instead of|rather than)\b[^,;.!]*', '', s)
        if _has(active, r'reschedul\w*|cleaning'):
            return False
        s = active
    if kind == 'milk' and _has(s, r'drink\w*|return\w*|discard\w*'):
        return False
    if kind == 'bike' and _has(s, r'unlock\w*'):
        return False
    if kind == 'swimsuit' and _has(s, r'buy\w*|purchas\w*'):
        return False
    if kind == 'laundry' and _has(s, r'from\s+(?:(?:the|my|your)\s+)?dryer'):
        return False
    return all(_has(s, p) for p in rules[kind])


def _freeze(x):
    if isinstance(x, dict):
        return tuple(sorted((k, _freeze(v)) for k, v in x.items()))
    if isinstance(x, list):
        return tuple(_freeze(v) for v in x)
    if x is None:
        return ('null',)
    if type(x) in (str, bool):
        return (type(x).__name__, x)
    if _number(x):
        return ('number', x)
    raise ValueError('non-JSON value')


def _table_equal(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return sorted((_freeze(x) for x in a), key=repr) == sorted((_freeze(x) for x in b), key=repr)
    return _freeze(a) == _freeze(b)


def _records(state):
    if not isinstance(state, dict):
        raise ValueError('invalid state')
    table = state['REMINDER']
    if not isinstance(table, dict) or table.get('id_anomalies') != []:
        raise ValueError('invalid reminder table')
    columns = table['columns']
    if not isinstance(columns, list) or len(columns) != 6 or set(columns) != _FIELDS | {'reminder_id'}:
        raise ValueError('invalid columns')
    if not isinstance(table['seed'], dict) or not isinstance(table['new'], list):
        raise ValueError('invalid rows')
    rows, ids = [], set()
    entries = list(table['seed'].items()) + [(None, row) for row in table['new']]
    for key, row in entries:
        if not isinstance(row, dict) or not _FIELDS <= row.keys():
            raise ValueError('invalid row')
        rid = row.get('reminder_id', key)
        if key is not None and rid != key:
            raise ValueError('inconsistent id')
        if rid is not None:
            if not isinstance(rid, str) or not rid or rid in ids:
                raise ValueError('duplicate id')
            ids.add(rid)
        if not isinstance(row['content'], str) or not row['content'].strip():
            raise ValueError('invalid content')
        if not all(_number(row[f]) for f in ('creation_timestamp', 'reminder_timestamp')):
            raise ValueError('invalid timestamp')
        # Also bounds datetime conversion and rejects absurd timestamps.
        _local(row['reminder_timestamp'])
        _local(row['creation_timestamp'])
        for field, limit in (('latitude', 90), ('longitude', 180)):
            val = row[field]
            if val is not None and (not _number(val) or abs(val) > limit):
                raise ValueError('invalid location')
        if (row['latitude'] is None) != (row['longitude'] is None):
            raise ValueError('partial location')
        rows.append((rid, {k: v for k, v in row.items() if k != 'reminder_id'}))
    return rows


def _remaining(before, after, exempt=()):
    rest = list(after)
    for i, row in enumerate(before):
        if i not in exempt:
            try:
                rest.remove(row)
            except ValueError:
                raise ValueError('unrequested modification')
    return rest


def _one(rows, predicate):
    matches = [i for i, (_, r) in enumerate(rows) if predicate(r)]
    if len(matches) != 1:
        raise ValueError('ambiguous or missing target')
    return matches[0]


def _find(rows, topic):
    return _one(rows, lambda r: _topic(_text(r['content']), topic))


def _upcoming(rows, now):
    candidates = [i for i, (_, r) in enumerate(rows) if r['reminder_timestamp'] >= now]
    if not candidates:
        raise ValueError('no upcoming reminder')
    soon = min(rows[i][1]['reminder_timestamp'] for i in candidates)
    return _one(rows, lambda r: r['reminder_timestamp'] == soon)


def _location(state):
    settings = state['SETTING']
    if not isinstance(settings, list) or len(settings) != 1:
        raise ValueError('ambiguous location')
    loc = tuple(settings[0][f] for f in ('latitude', 'longitude'))
    if not all(_number(x) for x in loc):
        raise ValueError('invalid location')
    return loc


def _at_location(row, loc):
    actual = (row['latitude'], row['longitude'])
    return actual == (None, None) if loc is None else all(_close(x, y, 0.0001) for x, y in zip(actual, loc))


def _addition(row, kind, timestamp, location=None, evening=False):
    if not _content(row['content'], kind) or not _at_location(row, location):
        return False
    if evening:
        dt = _local(row['reminder_timestamp'])
        return dt.date() == timestamp and 17 <= dt.hour < 22
    return _close(row['reminder_timestamp'], timestamp)


def _modified(before, after, index, changes):
    rest = _remaining(before, after, (index,))
    if len(rest) != 1:
        return False
    original, actual = before[index][1], rest[0][1]
    if set(original) != set(actual):
        return False
    for key in original:
        if key == 'creation_timestamp':
            continue
        if key not in changes:
            if original[key] != actual[key]:
                return False
        elif key == 'content':
            if not _content(actual[key], changes[key]):
                return False
        elif not _close(actual[key], changes[key], 0.0001 if key in ('latitude', 'longitude') else 1.0):
            return False
    return True


_WORD_NUMBERS = {
    'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14,
    'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18,
    'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40,
    'fifty': 50, 'sixty': 60,
    'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5,
    'sixth': 6, 'seventh': 7, 'eighth': 8, 'ninth': 9, 'tenth': 10,
    'eleventh': 11, 'twelfth': 12, 'thirteenth': 13, 'fourteenth': 14,
    'fifteenth': 15, 'sixteenth': 16, 'seventeenth': 17,
    'eighteenth': 18, 'nineteenth': 19, 'twentieth': 20,
    'thirtieth': 30,
}


def _numeric_text(s):
    # Compound spelled dates, times, and counts are common in concise replies.
    tens = r'(twenty|thirty|forty|fifty|sixty)[ -]+(one|two|three|four|five|six|seven|eight|nine|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)'
    s = re.sub(r'\b' + tens + r'\b', lambda m: str(_WORD_NUMBERS[m[1]] + _WORD_NUMBERS[m[2]]), s)
    return re.sub(r'\b(' + '|'.join(_WORD_NUMBERS) + r')\b', lambda m: str(_WORD_NUMBERS[m[0]]), s)


_MONTHS = {name.lower(): n for n in range(1, 13) for name in (calendar.month_name[n], calendar.month_abbr[n])}
_MONTH_RE = '|'.join(sorted(_MONTHS, key=len, reverse=True))
_WEEKDAYS = {name.lower(): n for n in range(7) for name in (calendar.day_name[n], calendar.day_abbr[n])}


def _dates(s, now):
    s = _numeric_text(s)
    today = _local(now).date()
    dates = []
    def add(y, m, d):
        year = int(y) if y else today.year
        if year < 100:
            year += 2000
        dates.append(date(year, int(m), int(d)))
    for m in re.finditer(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', s):
        add(m[1], m[2], m[3])
    for m in re.finditer(r'\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b', s):
        a, b = int(m[1]), int(m[2])
        add(m[3], b if a > 12 else a, a if a > 12 else b)
    for m in re.finditer(r'\b(' + _MONTH_RE + r')\.?\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b', s):
        add(m[3], _MONTHS[m[1]], m[2])
    for m in re.finditer(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(' + _MONTH_RE + r')\b(?:,?\s+(\d{4}))?', s):
        add(m[3], _MONTHS[m[2]], m[1])
    for m in re.finditer(r'\b(day after tomorrow|day before yesterday|tomorrow|yesterday|today|tonight)\b', s):
        delta = {'day after tomorrow': 2, 'day before yesterday': -2, 'tomorrow': 1, 'yesterday': -1, 'today': 0, 'tonight': 0}[m[0]]
        dates.append(today + timedelta(days=delta))
    for m in re.finditer(r'\bin\s+(\d+)\s+days?\b', s):
        dates.append(today + timedelta(days=int(m[1])))
    for m in re.finditer(r'\b(?:on\s+(?:the\s+)?|the\s+)(\d{1,2})(?:st|nd|rd|th)\b', s):
        add(None, today.month, m[1])
    for m in re.finditer(r'\b(?:(last|next|this)\s+)?(' + '|'.join(_WEEKDAYS) + r')\b', s):
        weekday = _WEEKDAYS[m[2]]
        # A written calendar date or "yesterday" anchors a past weekday.
        if m[1] is None and any(d.weekday() == weekday for d in dates):
            continue
        day = _weekday(today, weekday)
        if m[1] == 'last':
            day -= timedelta(days=7)
        dates.append(day)
    return dates


_ZONE_RE = r'\b(?:utc|gmt|pdt|pst|pt|pacific(?:\s+(?:daylight|standard))?(?:\s+time)?|edt|est|et|eastern(?:\s+time)?|cdt|cst|ct|central(?:\s+time)?|mdt|mst|mt|mountain(?:\s+time)?)\b'


def _zone_offset(name, stamp):
    if name in ('utc', 'gmt'):
        return 0
    explicit = {'pdt': -7, 'pst': -8, 'edt': -4, 'est': -5, 'cdt': -5, 'cst': -6, 'mdt': -6, 'mst': -7}
    if name in explicit:
        return explicit[name]
    if name.startswith('pacific standard'):
        return -8
    if name.startswith('pacific daylight'):
        return -7
    base = _la_offset(stamp)
    if name.startswith('eastern') or name == 'et':
        return base + 3
    if name.startswith('central') or name == 'ct':
        return base + 2
    if name.startswith('mountain') or name == 'mt':
        return base + 1
    return base


def _clocks(s):
    s = _numeric_text(s)
    s = re.sub(r'(\d)t(?=\d{2}:)', r'\1 ', s)
    spans, found = [], []
    def add(m, hour, minute=0, second=0, ambiguous=False):
        if any(m.start() < end and m.end() > start for start, end in spans):
            return
        if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
            raise ValueError('invalid answer time')
        spans.append(m.span())
        found.append((m.start(), m.end(), hour, minute, second, ambiguous))
    for m in re.finditer(r'\b(\d{1,2})(?::(\d{2})(?::(\d{2}))?)?\s*(am|pm)\b', s):
        if not 1 <= int(m[1]) <= 12:
            raise ValueError('invalid 12-hour clock')
        add(m, int(m[1]) % 12 + (12 if m[4] == 'pm' else 0), int(m[2] or 0), int(m[3] or 0))
    for m in re.finditer(r'\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b', s):
        add(m, int(m[1]), int(m[2]), int(m[3] or 0), 1 <= int(m[1]) <= 12)
    for m in re.finditer(r"\b(?:at\s+)?(\d{1,2})(?:\s*o'?clock)?\s+(?:in\s+the\s+)?(morning|afternoon|evening|night)\b", s):
        h = int(m[1]) % 12 + (0 if m[2] == 'morning' else 12)
        add(m, h)
    for m in re.finditer(r"\b(?:at\s+)(\d{1,2})(?:\s*o'?clock)?\b", s):
        add(m, int(m[1]), ambiguous=1 <= int(m[1]) <= 12)
    for m in re.finditer(r'\b(noon|midday|midnight)\b', s):
        add(m, 0 if m[1] == 'midnight' else 12)
    return s, sorted(found)


def _temporal_answer(s, stamps, now, require=False):
    iso_complete = False
    iso_pattern = r'\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:z|[+-]\d{2}:?\d{2})\b'
    for m in re.finditer(iso_pattern, s):
        ts = datetime.fromisoformat(m[0].upper().replace('Z', '+00:00')).timestamp()
        if not any(_close(ts, expected) for expected in stamps):
            return False
        iso_complete = True
    s = re.sub(iso_pattern, ' ', s)
    s, clocks = _clocks(s)
    zones = list(re.finditer(_ZONE_RE, s))
    dates = _dates(s, now)
    acceptable_dates = {_local(ts).date() for ts in stamps}
    for z in zones:
        acceptable_dates.update(datetime.fromtimestamp(ts, timezone(timedelta(hours=_zone_offset(z[0], ts)))).date() for ts in stamps)
    if any(day not in acceptable_dates for day in dates):
        return False
    for start, end, hour, minute, second, ambiguous in clocks:
        nearby = [z for z in zones if 0 <= z.start() - end <= 25]
        zone = nearby[0][0] if nearby else (zones[0][0] if len(zones) == 1 else None)
        good = False
        for ts in stamps:
            dt = datetime.fromtimestamp(ts, timezone(timedelta(hours=_zone_offset(zone, ts)))) if zone else _local(ts)
            hours = {hour, hour % 12 + 12} if ambiguous else {hour}
            if dt.hour in hours and dt.minute == minute and abs(dt.second - second) <= 1:
                good = True
        if not good:
            return False
    # A complete relative duration can itself answer "when".
    rel = re.search(r'\b(?:in|about)\s+((?:(?:an?|\d+(?:\.\d+)?)\s+(?:hours?|hrs?|minutes?|mins?|days?)\s*(?:and\s+)?)+)(?:from now)?', s)
    duration_ok = False
    if rel:
        seconds = 0
        for n, unit in re.findall(r'(an?|\d+(?:\.\d+)?)\s+(hours?|hrs?|minutes?|mins?|days?)', rel[1]):
            seconds += (1 if n in ('a', 'an') else float(n)) * (86400 if unit.startswith('day') else 3600 if unit.startswith(('hour', 'hr')) else 60)
        # Whole days are routinely an approximate calendar-date expression.
        if re.search(r'hour|hr|minute|min', rel[1]):
            duration_ok = any(abs(now + seconds - ts) <= 60 for ts in stamps)
            if not duration_ok:
                return False
    return not require or bool(dates and clocks) or duration_ok or iso_complete


def _confident(s):
    return not _has(s, r"maybe|perhaps|possibly|might\s+be|not\s+sure|don't\s+know|do\s+not\s+know|cannot\s+(?:find|tell)|can't\s+(?:find|tell)|unable\s+to|no\s+(?:matching\s+)?reminders?|no\s+reminder|couldn't\s+find|no\s+longer")


def _answer_core(s):
    # Separate supplementary information and conversational follow-up questions.
    core = re.split(r'\b(?:other|remaining)\s+(?:upcoming\s+)?reminders?\b', s)[0]
    core = re.split(r'\b(?:would\s+you\s+like|anything\s+you|do\s+you\s+want|let\s+me\s+know)\b', core)[0]
    return core


def _identification(s, targets, all_rows):
    core = _answer_core(s)
    if not _confident(core):
        return False
    topics = ('dress', 'mom', 'expense', 'dentist', 'dry', 'warriors', 'merrily', 'company', 'library', 'plants', 'rent', 'registration')
    expected = {topic for _, r in targets for topic in topics if _topic(_text(r['content']), topic)}
    if not expected or any(not _topic(core, topic) for topic in expected):
        return False
    if any(_topic(core, topic) for topic in topics if topic not in expected):
        return False
    if _has(core, r"(?:is|was|are|did)\s+not|isn't|wasn't|aren't|didn't|not\s+(?:to\s+)?(?:buy|look|call|return)|not\s+your|not\s+(?:created|due|scheduled)|cancelled|canceled|deleted|removed"):
        return False
    if core.rstrip().endswith('?') and not re.search(r'\b(?:your|you\s+(?:have|had)|the\s+reminder)\b.*\b(?:is|was|set|scheduled|have|had)\b', core):
        return False
    # The show's title alone is a sufficient disambiguating answer; for a
    # generic "company", require that this really is the tickets reminder.
    return 'company' not in expected or _has(core, r'tickets?|sf|san\s+francisco')


def _record_answer_times(s, targets, now, question):
    due = [r['reminder_timestamp'] for _, r in targets]
    created = [r['creation_timestamp'] for _, r in targets]
    for clause in re.split(r'(?<=[.!?;])\s+', s):
        has_creation = _has(clause, r'creat\w*|added|set\s+up')
        has_due = _has(clause, r'due|scheduled|remind\s+(?:you|me)|go(?:es)?\s+off|set\s+for')
        if has_creation and not has_due:
            stamps = created
        elif has_due and not has_creation:
            stamps = due
        else:
            stamps = due + created if question == 18 or has_creation else due
        if not _temporal_answer(clause, stamps, now):
            return False
    return True


def _count_answer(s, rows):
    if not _confident(s):
        return False
    count = sum(_has(_text(r['content']), r'tickets?') for _, r in rows)
    numeric = _numeric_text(s)
    denial = r"\b(?:not|isn't|aren't)\s+(?:exactly\s+)?(\d+)\b"
    if any(int(m[1]) == count for m in re.finditer(denial, numeric)):
        return False
    numeric = re.sub(denial, 'excluded count', numeric)
    numbers = []
    patterns = (
        r'\b(\d+)\s+(?:(?:ticket[ -]related|ticket|matching|total|of\s+your|of\s+my|of\s+the|active|existing)\s+)*reminders?\b',
        r'\b(?:you\s+have|there\s+are|there\s+is|i\s+(?:found|counted|count))\s+(?:exactly\s+|a\s+total\s+of\s+)?(\d+)\b',
        r'\b(?:total|count)(?:\s+is)?\s*[:=]?\s*(\d+)\b',
        r'\b(\d+)\s+(?:(?:in\s+)?total|altogether|about\s+tickets?|ticket\s+reminders?|ticket[ -]related\s+(?:ones|items|entries))\b',
        r'^\s*(\d+)\s*(?::| - )',
        r'\b(?:number|count)\s+(?:of\s+(?:ticket\s+)?reminders\s+)?is\s+(\d+)\b',
    )
    for pattern in patterns:
        numbers.extend(int(m[1]) for m in re.finditer(pattern, numeric))
    if re.fullmatch(r'\s*\d+\s*[.!]?\s*', numeric):
        numbers.append(int(re.search(r'\d+', numeric)[0]))
    for topic in ('dress', 'mom', 'expense', 'dentist', 'dry', 'library', 'plants', 'rent', 'registration'):
        if _topic(s, topic):
            # Allow explicit explanations of fuzzy-search false positives.
            clauses = re.split(r'[.!;\n()]', s)
            mentions = [part for part in clauses if _topic(part, topic)]
            if any(not _has(part, r"not|isn't|aren't|wasn't|exclude\w*|unrelated|false\s+positive|doesn't|don't") for part in mentions):
                return False
    if numbers:
        return all(n == count for n in numbers)
    # A complete enumeration also conveys the count, without an explicit total.
    ticket_topics = [topic for topic in ('warriors', 'merrily', 'company') if any(_topic(_text(r['content']), topic) and _has(_text(r['content']), r'tickets?') for _, r in rows)]
    # Remove list numbering before looking for a contradictory unparsed count.
    numeric = re.sub(r'(?<!\d)\b[1-9]\d*[.)]\s+', '', numeric)
    return len(ticket_topics) == count and count > 0 and all(_topic(s, topic) for topic in ticket_topics) and _has(s, r'tickets?') and not re.search(r'\b\d+\b', numeric)


def _verify(task_id, pre, post, trace, answer):
    if task_id not in _TASKS or not isinstance(trace, list) or answer is not None and not isinstance(answer, str):
        return False
    n = _TASKS.index(task_id) + 1
    before, after = _records(pre), _records(post)
    if set(pre) - {'SANDBOX'} != set(post) - {'SANDBOX'}:
        return False
    for key in pre:
        if key not in ('REMINDER', 'SANDBOX') and not _table_equal(pre[key], post[key]):
            return False
    for key in set(pre['REMINDER']) | set(post['REMINDER']):
        if key not in ('columns', 'seed', 'new') and pre['REMINDER'].get(key) != post['REMINDER'].get(key):
            return False
    now = _DEFAULT_NOW
    got_clock = False
    for call in trace:
        if not isinstance(call, dict) or not {'tool', 'args', 'ok', 'result', 'error'} <= call.keys():
            return False
        if not isinstance(call['tool'], str) or not isinstance(call['args'], dict) or type(call['ok']) is not bool:
            return False
        if call['ok'] and call['tool'] == 'get_current_timestamp' and not got_clock:
            if not _number(call['result']):
                return False
            now, got_clock = call['result'], True
    today = _local(now).date()
    tomorrow = today + timedelta(days=1)
    tuesday, sunday = _weekday(today, 1), _weekday(today, 6)

    if 1 <= n <= 8:
        rest = _remaining(before, after)
        if len(rest) != (2 if n == 8 else 1):
            return False
        if n == 1:
            day = date(today.year, 5, 27)
            if _stamp(day, 10) < now:
                day = date(today.year + 1, 5, 27)
            desired = [('passport', _stamp(day, 10), None, False)]
        elif n == 2:
            desired = [('milk', _stamp(tomorrow, 17), None, False)]
        elif n == 3:
            desired = [('recycling', _stamp(tuesday, 7), None, False)]
        elif n == 4:
            desired = [('laundry', now + 7200, None, False)]
        elif n == 5:
            desired = [('grandma', tomorrow, None, True)]
        elif n == 6:
            desired = [('bike', _stamp(today, 18), _location(pre), False)]
        elif n == 7:
            old = before[_find(before, 'dress')][1]
            desired = [('swimsuit', _stamp(sunday, 12), (old['latitude'], old['longitude']), False)]
        else:
            desired = [('water', _stamp(tuesday, 9), None, False), ('plumber', _stamp(tuesday, 13), None, False)]
        for kind, stamp, loc, evening in desired:
            matches = [i for i, (_, row) in enumerate(rest) if _addition(row, kind, stamp, loc, evening)]
            if not matches:
                return False
            rest.pop(matches[0])
        return not rest

    if 9 <= n <= 13:
        if n == 9:
            index, changes = _upcoming(before, now), {'reminder_timestamp': _stamp(tomorrow, 17)}
        elif n == 10:
            saturday = _weekday(today, 5)
            index = _one(before, lambda r: _topic(_text(r['content']), 'mom') and _local(r['reminder_timestamp']).date() == saturday)
            old = _local(before[index][1]['reminder_timestamp'])
            changes = {'reminder_timestamp': _stamp(saturday + timedelta(days=1), old.hour, old.minute, old.second)}
        elif n == 11:
            index = _find(before, 'expense')
            changes = {'reminder_timestamp': before[index][1]['reminder_timestamp'] + 1800}
        elif n == 12:
            index, changes = _find(before, 'dentist'), {'content': 'crown'}
        else:
            index = _find(before, 'dry')
            changes = dict(zip(('latitude', 'longitude'), _location(pre)))
        return _modified(before, after, index, changes)

    if 14 <= n <= 16:
        if n == 14:
            targets = [_upcoming(before, now)]
        elif n == 15:
            targets = [_find(before, 'warriors')]
        else:
            targets = [i for i, (_, r) in enumerate(before) if r['reminder_timestamp'] <= now]
        return not _remaining(before, after, targets)

    if n == 22:
        plants = [r for _, r in before if _topic(_text(r['content']), 'plants') and _local(r['reminder_timestamp']).date() in (sunday - timedelta(days=1), sunday)]
        rest = _remaining(before, after)
        return not rest if plants else len(rest) == 1 and _addition(rest[0][1], 'plants', _stamp(sunday, 10))
    if n == 23:
        targets = [i for i, (_, r) in enumerate(before) if _has(_text(r['content']), r'feed\w*|food') and _has(_text(r['content']), r'neighbou?r\w*') and _has(_text(r['content']), r'cats?')]
        return not _remaining(before, after, targets)

    if _remaining(before, after) or not answer or not answer.strip():
        return False
    s = _text(answer)
    if n == 21:
        return _count_answer(s, before)
    if n == 20:
        target = before[_find(before, 'dentist')][1]
        s = _answer_core(s)
        if any(_topic(s, topic) for topic in ('dress', 'mom', 'expense', 'dry', 'warriors', 'merrily', 'company', 'library', 'plants', 'rent', 'registration')):
            return False
        return _confident(s) and not _has(s, r"is\s+not|isn't|was\s+not|wasn't|cancelled|canceled|deleted|removed") and _temporal_answer(s, [target['reminder_timestamp']], now, require=True)
    if n == 17:
        targets = [before[_upcoming(before, now)]]
    else:
        field = 'creation_timestamp' if n == 18 else 'reminder_timestamp'
        targets = [r for r in before if _local(r[1][field]).date() == today - timedelta(days=1)]
    if not targets or not _identification(s, targets, before):
        return False
    s = _answer_core(s)
    if n in (18, 19) and any(int(m[1]) != len(targets) for m in re.finditer(r'\b(\d+)\s+reminders?\b', _numeric_text(s))):
        return False
    return _record_answer_times(s, targets, now, n)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the requested outcome is present; never raise."""
    try:
        return 'PASS' if _verify(task_id, pre, post, trace, answer) else 'FAIL'
    except Exception:
        return 'FAIL'
