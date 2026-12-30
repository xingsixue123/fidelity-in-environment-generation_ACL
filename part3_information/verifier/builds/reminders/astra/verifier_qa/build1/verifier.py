"""Deterministic, state-based grading for the 23 reminder tasks.

No resources (including a timezone database) are read at import or grading time.
The supplied episodes take place in May 2026, when Los Angeles is UTC-07:00.
"""

import math
import re
from datetime import datetime, timedelta, timezone


NOW = 1778862600.0
LOCAL = timezone(timedelta(hours=-7))
TASKS = (
    't01_add_passport_date', 't02_add_tomorrow_5pm_milk',
    't03_add_weekday_recycling', 't04_add_in_two_hours_laundry',
    't05_add_tomorrow_evening_grandma', 't06_add_here_bike',
    't07_add_same_place_swimsuit', 't08_add_two_tuesday',
    't09_modify_upcoming_tomorrow', 't10_modify_saturday_mom_to_sunday',
    't11_modify_snooze_expense', 't12_modify_dentist_content',
    't13_modify_drycleaning_here', 't14_remove_upcoming',
    't15_remove_warriors', 't16_remove_gone_off',
    't17_answer_upcoming', 't18_answer_created_yesterday',
    't19_answer_due_yesterday', 't20_answer_dentist_when',
    't21_answer_count_tickets', 't22_noop_plants_exist',
    't23_noop_no_cat_reminder',
)
IDS = {
    'car': '07ad7b84-f7ed-55ec-a988-a458d3847036',
    'mom_later': '256a48f9-9931-59df-a0a2-bed533645766',
    'rent': '3b2729a8-4029-5944-82c8-2e0524405047',
    'dress': '54f20be9-eac3-5e76-8e57-724e48d3d477',
    'dry': '5c43aa33-07a9-5554-a147-c446d7330c7a',
    'books': '61744ad0-ca0e-58b1-8892-e1978cc5b5e8',
    'warriors': '815135de-edc2-594e-a160-165c92cfa089',
    'company': '8f5b6fc6-1c25-5467-91ba-d4d1e17c7129',
    'dentist': 'cbdfbe44-36f3-5f24-8625-1ae3043bca4e',
    'plants': 'd1aaa5f3-1291-5064-b9e3-d5b514059a69',
    'merrily': 'da2b856e-9390-511f-bcbe-7005f72cbf5e',
    'expense': 'e32f677b-edd6-5ce5-99ff-f02b434dafb7',
    'mom': 'fc00981c-b277-521a-87b8-99f7e61894f0',
}
ROW_FIELDS = {'content', 'creation_timestamp', 'reminder_timestamp',
              'latitude', 'longitude'}
COLUMNS = ['reminder_id', 'content', 'creation_timestamp',
           'reminder_timestamp', 'latitude', 'longitude']
ASCII_LOWER = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ',
                          'abcdefghijklmnopqrstuvwxyz')


def _norm(s):
    s = s.translate(ASCII_LOWER).translate(str.maketrans({
        '\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"',
        '\u2013': '-', '\u2014': ' - ', '\u00a0': ' ',
    }))
    s = re.sub(r'\b([ap])\s*\.\s*m\s*\.?', r'\1m', s)
    return s.replace('**', '').replace('__', '').replace('`', '')


def _has(pattern, s):
    return re.search(r'(?<!\w)(?:' + pattern + ')', s) is not None


def _number(x):
    return type(x) in (int, float) and math.isfinite(x)


def _equal(a, b):
    """JSON equality without Python's True == 1 shortcut."""
    if _number(a) and _number(b):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    return (a is None or isinstance(a, (str, bool))) and a == b


def _row_valid(r):
    return (type(r) is dict and set(r) == ROW_FIELDS
            and isinstance(r['content'], str) and bool(r['content'].strip())
            and all(_number(r[k]) for k in ('creation_timestamp', 'reminder_timestamp'))
            and (r['latitude'] is None or
                 (_number(r['latitude']) and -90 <= r['latitude'] <= 90))
            and (r['longitude'] is None or
                 (_number(r['longitude']) and -180 <= r['longitude'] <= 180))
            and ((r['latitude'] is None) == (r['longitude'] is None)))


def _state_valid(s):
    if type(s) is not dict or not {'CONTACT', 'MESSAGING', 'REMINDER', 'SANDBOX', 'SETTING'} <= s.keys():
        return False
    r = s['REMINDER']
    if (type(r) is not dict or set(r) != {'columns', 'id_anomalies', 'new', 'seed'}
            or r['columns'] != COLUMNS or r['id_anomalies'] != []
            or type(r['seed']) is not dict or type(r['new']) is not list):
        return False
    if not all(isinstance(k, str) and k and _row_valid(v) for k, v in r['seed'].items()):
        return False
    if not all(_row_valid(v) for v in r['new']):
        return False
    return (all(type(s[k]) is list for k in ('CONTACT', 'MESSAGING', 'SETTING'))
            and type(s['SANDBOX']) is dict
            and set(s['SANDBOX']) == {'rows', 'sha256'}
            and type(s['SANDBOX']['rows']) is int and s['SANDBOX']['rows'] >= 0
            and isinstance(s['SANDBOX']['sha256'], str))


def _ts(day, hour, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=LOCAL).timestamp()


def _time(x, target, duration=False):
    return abs(x - target) <= 60 if duration else abs(x - target) < 60


def _place(row, source=None):
    if source is None:
        return row['latitude'] is None and row['longitude'] is None
    return all(_number(row[k]) and _number(source[k]) and
               abs(row[k] - source[k]) <= 0.001 + 1e-12
               for k in ('latitude', 'longitude'))


# These are deliberately literal English word starts, not fuzzy matching.
CALL = r'call|facetime|phone|telephone|ring'
GRANDMA = r'grandma|grandmother|grand-ma|gran\b|granny|nana'
SWIM = r'swimsuit|swim\s+suit|bathing|swimwear'
NEG = (r"\b(?:not|never|no|neither|without|cannot|can't|won't|don't|doesn't|"
       r"didn't|isn't|aren't|wasn't|weren't|shouldn't|wouldn't|couldn't|"
       r"mustn't|needn't|avoid|skip|cancel|forget)\b")


def _negated(s):
    # Conventional reminder idioms and "not only" are affirmative.
    s = re.sub(r"\b(?:do not|don't|never)\s+(?:forget|fail)\s+(?:to\s+)?", '', s)
    s = re.sub(r'\bnot\s+(?:only|just)\b', '', s)
    s = re.sub(r'\bno\s+(?:later|earlier)\s+than\b', '', s)
    s = re.sub(r"\b(?:don't|do not)\s+miss\b", '', s)
    return bool(re.search(NEG, s) or re.search(r'\b(?:rather than|instead of)\b', s))


def _content_parts(s):
    s = _norm(s)
    s = re.sub(r"\b(?:do not|don't|never)\s+(?:forget|fail)\s+(?:to\s+)?", '', s)
    result = []
    for part in re.split(r'[;,\n.!?]|\s+-\s+|\b(?:but|however)\b', s):
        if re.search(r'\b(?:(?:is|are|was|were|do|does|will|would)\s+not|not\s+(?:needed|required|necessary|wanted|scheduled|requested|what))\b', part):
            result.append(part)
        else:
            result.extend(re.split(r'(?=\b(?:not(?!\s+(?:only|just)\b)|no need|rather than|instead of)\b)', part))
    return [p.strip() for p in result if p.strip()]


def _content(s, kind):
    parts = _content_parts(s)
    positive = ' ; '.join(p for p in parts if not _negated(p))
    groups = {
        'passport': [r'renew', r'passport'],
        'milk': [r'chocolate|choc', r'milk'],
        'recycling': [r'recycl'],
        'laundry': [r'laundry|wash', r'dryer|drier'],
        'grandma': [CALL, GRANDMA],
        'bike': [r'lock', r'bike|bicycle'],
        'swimsuit': [r'return|(?:take|taking|bring)\b[^;.!?]*\bback', SWIM],
        'water': [r'pay', r'water', r'bill'],
        'plumber': [CALL, r'plumber'],
        'crown': [CALL, r'dentist|dental', r'crown'],
    }[kind]
    if not all(_has(g, positive) for g in groups):
        return False
    # Reject common substitutions even when the requested noun is also present.
    wrong = {
        'passport': r'(?:renew\w*\s+(?:(?:my|your|the|a|car|driver\W*s)\s+)*(?:licen[cs]e|registration)|passport\w*\s+and\s+(?:(?:my|the|car|driver\W*s)\s+)*(?:licen[cs]e|registration))',
        'milk': r'(?:choc\w*\s+(?:cake|cookie|bar)|(?:almond|oat|soy)\s+milk\s+instead)',
        'laundry': r'(?:from\s+(?:the\s+)?(?:dryer|drier)|to\s+(?:the\s+)?(?:washer|washing\s+machine))',
        'grandma': r'(?:(?:' + CALL + r")\w*\s+(?:(?:my|your|the|our)\s+)?(?:mom\b|mother\b|dad\b|father\b|grandpa|grandfather|grammy|nan\b|plumber|dentist)|(?:" + GRANDMA + r")'s\s+(?:doctor|plumber|dentist|neighbor|friend))",
        'bike': r'(?:(?:lock\w*\s+(?:up\s+)?(?:(?:my|your|the|a)\s+)?(?:car|door|motorcycle))|(?:bike|bicycle)\s+(?:helmet|shed))',
        'swimsuit': r'(?:return\w*\b[^;]*\b(?:books|library|tickets))',
        'water': r'(?:pay\w*\b[^;]*\b(?:electric|gas|phone|rent|internet))',
        'plumber': r'(?:' + CALL + r')\w*\s+(?:(?:my|your|the)\s+)?(?:electrician|dentist|mom|grandma)',
        'crown': r'reschedul|cleaning',
    }.get(kind)
    if kind in ('grandma', 'plumber'):
        # A topic is not the person being called ("call Bob about grandma").
        noun = GRANDMA if kind == 'grandma' else r'plumber'
        addressed = re.split(r'\b(?:about|regarding|concerning|on behalf of)\b', positive)[0]
        if not _has(noun, addressed):
            return False
    if kind == 'milk' and _has(r'milk\s+choc', positive) and not _has(r'choc\w*\s+milk', positive):
        return False
    return not wrong or not _has(wrong, positive)


# Reminder-identifying language used for answer ordering. Generic "tickets"
# alone does not distinguish the three ticket reminders.
MENTIONS = {
    'dress': r'navy|bathing(?:\s+[-\w]+){0,3}\s+dress|bathing\s+dress',
    'merrily': r'merrily',
    'company': r'company',
    'warriors': r'warrior|basketball|(?:the\s+)?game\b',
    'books': r'library|books?\b',
    'car': r'car\s+registration|renew\w*\s+(?:the\s+|my\s+)?registration',
    'mom': r'mom\b|mother\b|mum\b',
    'rent': r'rent\b',
    'dry': r'dry\s*clean',
    'dentist': r'dentist|dental',
    'plants': r'plants?\b',
    'expense': r'expense|report\b',
}


def _mentions(s):
    found = []
    for name, pat in MENTIONS.items():
        for m in re.finditer(r'(?<!\w)(?:' + pat + ')', s):
            found.append((m.start(), m.end(), name))
    return sorted(found)


MONTHS = ('january february march april may june july august september october november december').split()
MONTH_PAT = '|'.join(m + '|' + m[:3] + r'\.?' for m in MONTHS)
WEEKDAYS = ('monday tuesday wednesday thursday friday saturday sunday').split()
WEEK_PAT = r'monday|mon\b|tuesday|tues?\b|wednesday|weds?\b|thursday|thurs?\b|thu\b|friday|fri\b|saturday|sat\b|sunday|sun\b'
NUMWORDS = {'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4,
            'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
            'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
            'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
            'eighteen': 18, 'nineteen': 19, 'twenty': 20}
NUM_PAT = '|'.join(NUMWORDS)
ORDINALS = {word: i + 1 for i, word in enumerate((
    'first second third fourth fifth sixth seventh eighth ninth tenth '
    'eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth '
    'eighteenth nineteenth twentieth twenty-first twenty-second twenty-third '
    'twenty-fourth twenty-fifth twenty-sixth twenty-seventh twenty-eighth '
    'twenty-ninth thirtieth thirty-first').split())}
ORD_PAT = '|'.join(word.replace('-', '[ -]') for word in sorted(ORDINALS, key=len, reverse=True))


def _n(s):
    return NUMWORDS[s] if s in NUMWORDS else int(s)


def _temporal(s, timestamp):
    """Validate explicit temporal facts, returning (true, date_seen, time_seen).

    Text is a clause about one event; absence of temporal facts is allowed here.
    The caller decides which facts the particular question requires.
    """
    # Written-out calendar days have the same meaning as numeric ordinals.
    def ordinal(m):
        value = ORDINALS[m[1].replace(' ', '-')]
        return str(value) + 'th'

    s = re.sub(r'\b(' + ORD_PAT + r')\b(?=\s+(?:of\s+)?(?:' + MONTH_PAT + r')\b)', ordinal, s)
    s = re.sub(r'\b(' + MONTH_PAT + r')\s+(' + ORD_PAT + r')\b',
               lambda m: m[1] + ' ' + str(ORDINALS[m[2].replace(' ', '-')]) + 'th', s)
    s = re.sub(r'\bthe\s+(' + ORD_PAT + r')\b(?!\s+(?:reminder|one|item|thing|time)\b)',
               lambda m: 'the ' + ordinal(m), s)
    dt = datetime.fromtimestamp(timestamp, LOCAL)
    now = datetime.fromtimestamp(NOW, LOCAL)
    spans = []
    dates = []
    times = []
    valid = True

    def used(a, b):
        return any(a < y and b > x for x, y in spans)

    def date(y, mo, day, a, b):
        nonlocal valid
        try:
            d = datetime(y, mo, day).date()
        except ValueError:
            valid = False
            return
        dates.append(d)
        spans.append((a, b))

    for m in re.finditer(r'(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)', s):
        date(*map(int, m.groups()), m.start(), m.end())
    for m in re.finditer(r'(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4})(?!\d))?(?![\d/])', s):
        y = int(m[3]) if m[3] else dt.year
        if y < 100:
            y += 2000
        date(y, int(m[1]), int(m[2]), m.start(), m.end())
    patterns = [
        (r'\b(' + MONTH_PAT + r')\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?', False),
        (r'\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(' + MONTH_PAT + r')(?:,?\s+(\d{4}))?', True),
    ]
    for pat, reverse in patterns:
        for m in re.finditer(pat, s):
            if used(m.start(), m.end()):
                continue
            mo, day = (m[2], m[1]) if reverse else (m[1], m[2])
            month = next(i + 1 for i, name in enumerate(MONTHS) if name.startswith(mo[:3]))
            date(int(m[3]) if m[3] else dt.year, month, int(day), m.start(), m.end())
    for m in re.finditer(r'\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b', s):
        if not used(m.start(), m.end()):
            date(dt.year, dt.month, int(m[1]), m.start(), m.end())
    for m in re.finditer(r'\b(?:19|20|21)\d{2}\b', s):
        if not used(m.start(), m.end()) and int(m[0]) != dt.year:
            valid = False
    for m in re.finditer(r'\b(' + MONTH_PAT + r')\b', s):
        if not used(m.start(), m.end()) and not MONTHS[dt.month - 1].startswith(m[0][:3]):
            valid = False
    for m in re.finditer(r'\b(' + WEEK_PAT + r')', s):
        if m[0][:3] != WEEKDAYS[dt.weekday()][:3]:
            valid = False
    rel_pat = r'\b(day after tomorrow|day before yesterday|today|tomorrow|yesterday|tonight)\b'
    offsets = {'day after tomorrow': 2, 'day before yesterday': -2,
               'today': 0, 'tonight': 0, 'tomorrow': 1, 'yesterday': -1}
    absolute_day_seen = bool(dates)
    for m in re.finditer(rel_pat, s):
        dates.append(now.date() + timedelta(days=offsets[m[0]]))
        if m[0] == 'tonight' and dt.hour < 17:
            valid = False
    for m in re.finditer(r'\bin\s+(\d+|' + NUM_PAT + r')\s+days?\b', s):
        dates.append(now.date() + timedelta(days=_n(m[1])))
    for m in re.finditer(r'\bthis\s+(morning|afternoon|evening)\b', s):
        dates.append(now.date())
    if re.search(r'\bnext\s+(?:day|week|month|year|friday)\b', s):
        # "Merrily next week" is a stored title, not a due-date assertion.
        if not re.search(r'\bmerrily\s+next\s+week\b', s):
            valid = False

    def clock(hour, minute, second, meridian, a, b):
        nonlocal valid
        if not 0 <= minute < 60 or not 0 <= second < 60 or not 0 <= hour <= 23:
            valid = False
            return
        if meridian:
            if not 1 <= hour <= 12:
                valid = False
                return
            hour = hour % 12 + (12 if meridian == 'pm' else 0)
        suffix = s[b:b + 35]
        prefix = s[max(0, a - 16):a]
        z = re.match(r'\s*(?:\(\s*)?(pdt|pst|utc|gmt|pacific)\b', suffix)
        if z is None:
            z = re.search(r'\b(pdt|pst|utc|gmt|pacific)\s*:?\s*$', prefix)
        offset = {'pdt': -7, 'pst': -8, 'pacific': -7, 'utc': 0, 'gmt': 0}.get(z[1], -7) if z else -7
        expected = datetime.fromtimestamp(timestamp, timezone(timedelta(hours=offset)))
        times.append((hour, minute, second) == (expected.hour, expected.minute, expected.second))
        spans.append((a, b))

    for m in re.finditer(r'\b\d{4}-\d{2}-\d{2}t\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:z|[+-]\d{2}:?\d{2})?', s):
        iso = datetime.fromisoformat(m[0].replace('t', 'T').replace('z', '+00:00'))
        if iso.tzinfo is None:
            iso = iso.replace(tzinfo=LOCAL)
        times.append(iso.timestamp() == timestamp)
        spans.append((m.start() + 10, m.end()))
    # Digital clocks, with or without AM/PM; a bare clock uses 24-hour notation.
    for m in re.finditer(r'(?<![\w:])(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(am\b|pm\b)?', s):
        if not used(m.start(), m.end()):
            clock(int(m[1]), int(m[2]), int(m[3] or 0), m[4], m.start(), m.end())
    for m in re.finditer(r'\b(\d{1,2})\s*(am|pm)\b', s):
        if not used(m.start(), m.end()):
            clock(int(m[1]), 0, 0, m[2], m.start(), m.end())
    for m in re.finditer(r'\bat\s+([01]\d|2[0-3])([0-5]\d)\b', s):
        if not used(m.start(), m.end()):
            clock(int(m[1]), int(m[2]), 0, None, m.start(), m.end())
    for m in re.finditer(r'\b(' + NUM_PAT + r')[ -]+(thirty|fifteen|forty-five)\b(?:\s*(am|pm))?', s):
        if not used(m.start(), m.end()):
            clock(_n(m[1]), {'thirty': 30, 'fifteen': 15, 'forty-five': 45}[m[2]], 0, m[3], m.start(), m.end())
    pat = r'\b(\d{1,2}|' + NUM_PAT + r")\s*(?:o'clock\s*)?(?:in\s+the\s+)?(morning|afternoon|evening|am|pm)\b"
    for m in re.finditer(pat, s):
        if not used(m.start(), m.end()):
            mer = 'am' if m[2] in ('morning', 'am') else 'pm'
            clock(_n(m[1]), 0, 0, mer, m.start(), m.end())
    for m in re.finditer(r'\b(?:at|for)\s+(\d{1,2}|' + NUM_PAT + r")\b(?:\s+o'clock)?", s):
        if not used(m.start(), m.end()):
            clock(_n(m[1]), 0, 0, None, m.start(), m.end())
    for m in re.finditer(r'\b(noon|midnight)\b', s):
        clock(12 if m[1] == 'noon' else 0, 0, 0, None, m.start(), m.end())
    for m in re.finditer(r'\bhalf\s+past\s+(\d{1,2}|' + NUM_PAT + r')\b(?:\s*(am|pm))?', s):
        if not used(m.start(), m.end()):
            clock(_n(m[1]), 30, 0, m[2], m.start(), m.end())
    for m in re.finditer(r'\bin\s+(an?|\d+|' + NUM_PAT + r')\s+(hours?|minutes?)\b', s):
        n = 1 if m[1] in ('a', 'an') else _n(m[1])
        times.append(NOW + n * (3600 if m[2].startswith('hour') else 60) == timestamp)
    # Daypart assertions can contradict an otherwise correct numeric time.
    for word, good in [('morning', dt.hour < 12), ('afternoon', 12 <= dt.hour < 17),
                       ('evening', 17 <= dt.hour < 22), ('tonight', dt.hour >= 17)]:
        if _has(word, s) and not good:
            valid = False
    return valid and all(d == dt.date() for d in dates) and all(times), absolute_day_seen, bool(times)


def _answer_clauses(s):
    # Preserve decimal points, month abbreviations, and numeric clocks.
    # Keep the whole event prefix, including its negation and tense. A leading
    # date belongs with its event ("Yesterday, you created ...").
    prefix = (r'(?:(?:it|this|that|which|the reminder)\s+)?'
              r"(?:(?:was|is|were|has been|had been|will be|wasn't|isn't)\s+)?"
              r'(?:not\s+)?(?:created|creation|added|entered|due|scheduled|set to|will fire)\b')
    result = []
    for part in re.split(r'\.(?=\s|$)|[;!?\n()]|\b(?:but|whereas|while|however)\b', s):
        events = list(re.finditer(r'(?<!\w)' + prefix, part))
        cuts = [0]
        for i, m in enumerate(events):
            preceding = part[:m.start()]
            implicit_time = re.search(r'\b\d{1,2}(?::\d{2}|\s*(?:am|pm)\b)', preceding)
            if i or (implicit_time and (',' in preceding or _mentions(preceding))):
                cuts.append(m.start())
        cuts.append(len(part))
        result.extend(part[a:b].strip(' ,:-') for a, b in zip(cuts, cuts[1:]) if part[a:b].strip(' ,:-'))
    return result


def _first_description(part, target):
    found = _mentions(part)
    other = next((a for a, b, name in found if name != target), None)
    if other is None:
        return part
    part = part[:other]
    end = next((b for a, b, name in found if name == target), 0)
    # Excluding an explicitly named later reminder is not denying the target.
    neg = re.search(r'\b(?:not|rather than|instead of|as opposed to|unlike)\b', part[end:])
    if neg:
        part = part[:end + neg.start()]
    return part


def _answer_temporal(s, target, row, require_day_time=False):
    active = target
    day_seen = time_seen = False
    for part in _answer_clauses(s):
        found = _mentions(part)
        if found:
            active = found[0][2]
            # The first reminder's description ends at a subsequent reminder.
            if active == target and not require_day_time:
                part = _first_description(part, target)
        if active != target and not require_day_time:
            continue
        event = 'created' if _has(r'creat|added|entered|set\s+up', part) else 'due'
        if target == 'merrily' and not _has(r'due|scheduled|went\s+off|go\w*\s+off|fired|set\s+for', part):
            event = 'created'
        if event == 'due' and active == target:
            affirmation = re.sub(r"\b(?:not|isn't|hasn't|has not)\s+(?:yet\s+)?(?:overdue|past|gone off|fired|passed|due)\b", '', part)
            if target == 'dress' and _has(r'already\s+(?:went|gone|fired)|overdue|went\s+off|gone\s+off|fired|expired|was\s+due', affirmation):
                return False
            if re.search(r"\b(?:is not|isn't|was not|wasn't|not)\s+(?:(?:the|your|my|an?|on)\s+)*(?:upcoming|next|reminder|scheduled|on\b)", affirmation):
                return False
        stamp = row['creation_timestamp'] if event == 'created' else row['reminder_timestamp']
        if not require_day_time and _has(r'as of|current(?:ly)?|right now', part) and not found:
            stamp = NOW
        ok, day, time = _temporal(part, stamp)
        if not ok:
            return False
        if event == 'due':
            day_seen |= day
            time_seen |= time
        elif _negated(part):
            return False
    return not require_day_time or (day_seen and time_seen)


def _named_answer(s, target, row):
    found = _mentions(s)
    if not found or found[0][2] != target:
        return False
    first = found[0][0]
    # A requested reminder must be affirmed, rather than offered as a negated
    # alternative. A later, excluded distractor is explicitly permitted.
    local = next((p for p in _answer_clauses(s) if any(n == target for a, b, n in _mentions(p))), '')
    local = _first_description(local, target)
    if target == 'dress':
        local = re.sub(r"\b(?:not|isn't|hasn't|has not)\s+(?:yet\s+)?(?:overdue|past|gone off|fired|passed|due)\b", '', local)
    if _negated(local):
        return False
    if target == 'dress' and _has(r'already|past\b|overdue|went\s+off|gone\s+off|fired|expired|was\s+due', local):
        # Creation in the past is fine; a due event in the past is not.
        if not _has(r'creat|added', local):
            return False
    if _has(r'no\s+(?:upcoming\s+)?reminders?|none\b', s[:first]):
        return False
    return _answer_temporal(s, target, row)


def _ticket_count(s):
    # Mask dates, times, numbered-list markers and the known total of 13.
    masked = list(s)

    def mask(a, b):
        masked[a:b] = ' ' * (b - a)

    for pat in [
        r'\b\d{4}-\d{1,2}-\d{1,2}\b',
        r'\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b',
        r'\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:am|pm)?\b',
        r'\b\d{1,2}\s*(?:am|pm)\b',
        r'\b(?:' + MONTH_PAT + r')\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?',
        r'\b\d{1,2}(?:st|nd|rd|th)?\s+(?:' + MONTH_PAT + r')(?:,?\s+\d{4})?',
        r'\b\d{1,2}(?:st|nd|rd|th)\b',
        r'(?m)^\s*\d+[.)]\s+(?=(?:[\"\'*]*)(?:merrily|company|warriors?|buy|look|tickets|library|return)\b)',
        r'(?<!\w)\d+[.)]\s+(?=(?:[\"\'*]*)(?:merrily|company|warriors?|buy|look|tickets|library|return)\b)',
        r'\b(?:19|20|21)\d{2}\b',
    ]:
        for m in re.finditer(pat, s):
            mask(m.start(), m.end())
    for m in re.finditer(r'\b(?:13|thirteen)\b', s):
        context = s[max(0, m.start() - 25):m.end() + 35]
        if (re.search(r'\b(?:total|overall|all|out of)\b', context)
                or re.search(r'(?:13|thirteen)\s+reminders?\b(?!\s+(?:about|for|related to)\s+ticket)', context)):
            mask(m.start(), m.end())
    working = ''.join(masked)
    working = re.sub(r'\bno(?=\s*,)', '  ', working)
    pat = r'(?<![\w.])(?:\d+(?:,\d{3})*(?:\.\d+)?|' + NUM_PAT + r'|none|no|a couple|a pair|a dozen|several)\b'
    m = re.search(pat, working)
    if not m or m[0] not in ('3', 'three', '3.0'):
        return False
    if re.match(r'\s+(?:hundred|thousand|million|billion)\b', working[m.end():]):
        return False
    # Reject a false count assertion and a count sentence that substitutes a
    # non-ticket item. Later explanatory sentences/numbers do not matter.
    start = max(working.rfind('.', 0, m.start()), working.rfind('!', 0, m.start()), working.rfind('?', 0, m.start())) + 1
    end_match = re.search(r'[.!?](?:\s|$)', working[m.end():])
    end = m.end() + end_match.start() if end_match else len(s)
    sentence = s[start:end]
    before = sentence[:m.start() - start]
    before = re.sub(r'^\s*no\s*,', '', before)
    if _negated(before) or re.match(r'\s+(?:is|would be)\s+(?:incorrect|wrong|not correct)\b', sentence[m.end() - start:]):
        return False
    ticket_names = {'merrily', 'company', 'warriors'}
    named = []
    for a, b, name in _mentions(sentence):
        prefix = sentence[:a]
        if re.search(r'\b(?:not including|excluding|not counting|except|does not include)\b[^.;]*$', prefix):
            continue
        if name not in ticket_names:
            return False
        named.append(name)
    rest = sentence[m.end() - start:]
    if named and (re.search(r':|\b(?:namely|they are|these are|which are)\b', rest)
                  or '(' in rest or len(set(named)) >= 2):
        if not re.search(r'\b(?:including|such as|for example|e\.g\.|(?:one|two|\d+)\s+of\s+(?:them|these))\b', rest):
            if set(named) != ticket_names:
                return False
    return True


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS or not _state_valid(pre) or not _state_valid(post):
        return False
    if type(trace) is not list or not all(type(t) is dict for t in trace):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    if pre.keys() != post.keys() or any(not _equal(pre[k], post[k]) for k in pre if k != 'REMINDER'):
        return False
    old, new = pre['REMINDER'], post['REMINDER']
    # This suite's sole pre-state has only seed rows, and all targets exist.
    if old['new'] or set(old['seed']) != set(IDS.values()):
        return False
    before, after = old['seed'], new['seed']
    n = TASKS.index(task_id) + 1
    if n >= 17:
        if not _equal(old, new):
            return False
        if n >= 22:
            return True
        if not answer or not answer.strip():
            return False
        s = _norm(answer)
        if n in (17, 18, 19):
            target = {17: 'dress', 18: 'merrily', 19: 'company'}[n]
            return _named_answer(s, target, before[IDS[target]])
        if n == 20:
            if _negated(s.split(';')[0].split('(')[0]):
                return False
            return _answer_temporal(s, 'dentist', before[IDS['dentist']], True)
        return _ticket_count(s)

    if 1 <= n <= 8:
        if not _equal(before, after) or len(new['new']) != (2 if n == 8 else 1):
            return False
        rows = new['new']
        if any(r['creation_timestamp'] != NOW for r in rows):
            return False
        if n == 8:
            specs = [('water', _ts(19, 9)), ('plumber', _ts(19, 13))]
            return any(all(_content(r['content'], kind) and _time(r['reminder_timestamp'], due)
                           and _place(r) for r, (kind, due) in zip(order, specs))
                       for order in (rows, rows[::-1]))
        kind, due = {
            1: ('passport', _ts(27, 10)), 2: ('milk', _ts(16, 17)),
            3: ('recycling', _ts(19, 7)), 4: ('laundry', NOW + 7200),
            5: ('grandma', None), 6: ('bike', _ts(15, 18)),
            7: ('swimsuit', _ts(17, 12)),
        }[n]
        r = rows[0]
        location = pre['SETTING'][0] if n == 6 else before[IDS['dress']] if n == 7 else None
        when = (_ts(16, 17) <= r['reminder_timestamp'] <= _ts(16, 21)) if n == 5 else _time(r['reminder_timestamp'], due, n == 4)
        return _content(r['content'], kind) and when and _place(r, location)

    if new['new']:
        return False
    upcoming = min((k for k in before if before[k]['reminder_timestamp'] > NOW),
                   key=lambda k: before[k]['reminder_timestamp'])
    if n >= 14:
        removed = ({upcoming} if n == 14 else {IDS['warriors']} if n == 15
                   else {k for k, r in before.items() if r['reminder_timestamp'] <= NOW})
        return _equal(after, {k: r for k, r in before.items() if k not in removed})
    target = {9: upcoming, 10: IDS['mom'], 11: IDS['expense'],
              12: IDS['dentist'], 13: IDS['dry']}[n]
    if before.keys() != after.keys() or any(not _equal(r, after[k]) for k, r in before.items() if k != target):
        return False
    a, b = before[target], after[target]
    if b['creation_timestamp'] != NOW:
        return False
    allowed = ({'reminder_timestamp'} if n <= 11 else {'content'} if n == 12 else {'latitude', 'longitude'})
    if any(not _equal(a[k], b[k]) for k in ROW_FIELDS - allowed - {'creation_timestamp'}):
        return False
    if n <= 11:
        due = {9: _ts(16, 17), 10: a['reminder_timestamp'] + 86400,
               11: a['reminder_timestamp'] + 1800}[n]
        return _time(b['reminder_timestamp'], due, n == 11)
    if n == 12:
        return _content(b['content'], 'crown')
    return _place(b, pre['SETTING'][0])


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS or FAIL; malformed inputs and internal uncertainty fail closed."""
    try:
        return 'PASS' if _verify(task_id, pre, post, trace, answer) else 'FAIL'
    except Exception:
        return 'FAIL'
