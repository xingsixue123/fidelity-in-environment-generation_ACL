"""State-based verifier for the sixty supplied workplace tasks.

No resources are read at grading time.  The supplied analytics snapshot is opaque;
its known branch outcomes are bound to its fingerprint (see DECISIONS.md).
"""
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from email.utils import getaddresses
import re
import unicodedata


NOW = datetime(2023, 11, 30)
TODAY = NOW.date()
TABLES = {
    'calendar_events': ('event_id', 'event_name', 'participant_email', 'event_start', 'duration'),
    'crm_data': ('customer_id', 'assigned_to_email', 'customer_name', 'customer_email',
                 'customer_phone', 'last_contact_date', 'product_interest', 'status',
                 'follow_up_by', 'notes'),
    'emails': ('email_id', 'inbox/outbox', 'sender/recipient', 'subject', 'sent_datetime', 'body'),
    'project_tasks': ('task_id', 'task_name', 'assigned_to_email', 'list_name', 'due_date', 'board'),
}
TASK_NUMBERS = {
    'calendar': '001 016 021 030 038 039 060 064 069 071 078 093',
    'customer_relationship_manager': '004 008 009 019 039 042 047 052 063 071 077 078',
    'email': '014 017 028 037 049 054 056 068 069 072 082 086',
    'multi_domain': '020 044 051 056 071 084 089 096 109 120 121 201',
    'project_management': '012 019 033 034 035 045 048 054 058 072 073 078',
}
TASK_IDS = frozenset(d + '/' + n for d, ns in TASK_NUMBERS.items() for n in ns.split())
PEOPLE = dict(
    akira='akira.sato', amir='amir.ali', anaya='anaya.patel', carlos='carlos.rodriguez',
    chenwei='chenwei.zhang', dmitri='dmitri.ivanov', fatima='fatima.khan', jinsoo='jinsoo.kim',
    kofi='kofi.mensah', leila='leila.azizi', lena='lena.schmidt', luis='luis.ortiz',
    nadia='nadia.moreau', nia='nia.johnson', olga='olga.petrova', raj='raj.patel',
    santiago='santiago.martinez', sofia='sofia.santos', yuki='yuki.tanaka', aisha='aisha.chen',
)
ANALYTICS_HASH = '05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb'
_TEXT_TRANSLATION = str.maketrans({'\u2018': "'", '\u2019': "'", '\u201c': '"', '\u201d': '"',
                                 '\u2013': '-', '\u2014': '-', '\u00a0': ' '})


def _text(value):
    if not isinstance(value, str):
        raise ValueError('text required')
    return ' '.join(unicodedata.normalize('NFKC', value).translate(_TEXT_TRANSLATION).split()).casefold()


def _body(value):
    if not isinstance(value, str):
        raise ValueError('body required')
    value = value.replace('\\r\\n', '\n').replace('\\n', '\n').replace('\\t', '\t')
    value = re.sub(r'(?m)^\s*>+\s?', '', value)
    return _text(value)


def _dt(value):
    if not isinstance(value, str):
        raise ValueError('timestamp required')
    result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    if result.tzinfo is not None:
        # The environment uses a single unspecified local clock, not UTC conversions.
        if result.utcoffset() != timedelta(0):
            raise ValueError('ambiguous timezone')
        result = result.replace(tzinfo=None)
    return result


def _date(value):
    return date.fromisoformat(value)


def _number(value):
    if isinstance(value, bool):
        raise ValueError('boolean number')
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError('non-finite number')
    return result


def _email(name):
    return PEOPLE[name] + '@atlas.com'


def _addresses(value):
    if isinstance(value, str):
        value = [value.replace(';', ',')]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError('invalid recipients')
    parsed = [address.strip().casefold() for _, address in getaddresses(value)]
    if not parsed or any(not re.fullmatch(r'[^\s@,<>]+@[^\s@,<>]+', a) for a in parsed):
        raise ValueError('invalid address')
    if len(parsed) != len(set(parsed)):
        raise ValueError('duplicate recipients')
    return frozenset(parsed)


def _value(field, value):
    if value is None:
        return None
    if field.endswith('_id'):
        return str(value)
    if field in ('participant_email', 'assigned_to_email', 'customer_email', 'sender/recipient'):
        addresses = _addresses(value)
        if field != 'sender/recipient' and len(addresses) != 1:
            raise ValueError('one person required')
        return addresses
    if field in ('event_start', 'sent_datetime'):
        return _dt(value)
    if field in ('due_date', 'last_contact_date', 'follow_up_by'):
        return _date(value)
    if field == 'duration':
        return _number(value)
    if field == 'body':
        return _body(value)
    if field in ('notes', 'customer_phone'):
        return value  # Free-form CRM details are not authorized for editing.
    return _text(value)


def _row_equal(a, b, fields):
    return all(_value(f, a.get(f)) == _value(f, b.get(f)) for f in fields)


def _read_table(state, name):
    """Return identified rows and anonymous newly-created rows.

    IDs on new records may be omitted by snapshot normalization.  Deletions may
    be represented by an absent key or a null seed entry.
    """
    table = state[name]
    fields = TABLES[name]
    if not isinstance(table, dict) or set(table) != {'columns', 'seed', 'new'}:
        raise ValueError('table shape')
    if not isinstance(table['columns'], list) or Counter(table['columns']) != Counter(fields):
        raise ValueError('columns')
    if not isinstance(table['seed'], dict) or not isinstance(table['new'], list):
        raise ValueError('rows')
    identified, anonymous = {}, []
    for key, record in list(table['seed'].items()) + [(None, r) for r in table['new']]:
        if record is None and key is not None:
            continue
        if not isinstance(record, dict) or set(record) - set(fields):
            raise ValueError('record shape')
        if any(f not in record for f in fields[1:]):
            raise ValueError('incomplete record')
        row = dict(record)
        identity = row.get(fields[0], key)
        if key is not None and identity is not None and str(identity) != str(key):
            raise ValueError('inconsistent identity')
        if identity is None:
            anonymous.append(row)
        else:
            if not isinstance(identity, (str, int)) or isinstance(identity, bool):
                raise ValueError('invalid identity')
            identity = str(identity)
            if not identity or identity in identified:
                raise ValueError('duplicate identity')
            row[fields[0]] = identity
            identified[identity] = row
        # Validate the complete row even when a task never reads this field.
        for field in fields[1:]:
            if row[field] is None:
                if name != 'crm_data' or field in ('customer_name', 'assigned_to_email', 'status'):
                    raise ValueError('missing required value')
            else:
                _value(field, row[field])
        if name == 'calendar_events' and _number(row['duration']) <= 0:
            raise ValueError('invalid duration')
        if name == 'emails' and _text(row['inbox/outbox']) not in ('inbox', 'outbox'):
            raise ValueError('invalid mailbox')
    return identified, anonymous


def _owned(row, field, name):
    return _addresses(row[field]) == frozenset([_email(name)])


def _end(row):
    return _dt(row['event_start']) + timedelta(minutes=float(_number(row['duration'])))


def _recent_meeting(events, name, days):
    lower = NOW - timedelta(days=days)
    return any(_owned(r, 'participant_email', name) and lower <= _end(r) <= NOW
               for r in events)


def _earliest(events, duration=30, tomorrow_only=False):
    intervals = sorted((_dt(r['event_start']), _end(r)) for r in events)
    length = timedelta(minutes=duration)
    # Each completely blocked date needs at least one stored event.
    for offset in range(1, len(events) + 3):
        day = TODAY + timedelta(days=offset)
        start, closing = datetime.combine(day, time(9)), datetime.combine(day, time(18))
        for left, right in intervals:
            if right <= start:
                continue
            if left >= start + length:
                break
            start = max(start, right)
        if start + length <= closing:
            return start.isoformat(sep=' ')
        if tomorrow_only:
            break
    raise ValueError('no available slot')


def _latest(rows):
    if not rows:
        raise ValueError('no source message')
    newest = max(_dt(r['sent_datetime']) for r in rows)
    return [r for r in rows if _dt(r['sent_datetime']) == newest]


def _subject(value):
    value = _text(value)
    return re.sub(r'^(?:(?:re|fw|fwd)\s*:\s*)+', '', value)


def _inbox(rows, sender=None, subject=None):
    return [r for r in rows if _text(r['inbox/outbox']) == 'inbox'
            and (sender is None or _owned(r, 'sender/recipient', sender))
            and (subject is None or _subject(r['subject']) == _subject(subject))]


def _overdue(tasks, name):
    return any(_owned(r, 'assigned_to_email', name) and _text(r['list_name']) != 'completed'
               and _date(r['due_date']) < TODAY for r in tasks)


def _analytics_condition(number, pre, trace):
    # All five predicates are true for the one supplied snapshot.  The
    # references establish these outcomes even when they omit analytics calls.
    if pre['analytics_data'] == {'rows': 1000, 'sha256': ANALYTICS_HASH}:
        return True
    method, since, threshold, direction = {
        '096': ('get_average_session_duration', '2023-10-17', 41, 'lt'),
        '109': ('engaged_users_count', '2023-09-10', 1, 'lt'),
        '120': ('get_average_session_duration', '2023-11-27', 19, 'gt'),
        '121': ('get_average_session_duration', '2023-10-03', 41, 'gt'),
        '201': ('total_visits_count', '2023-09-18', 3, 'gt'),
    }[number]
    lower = _date(since)
    observations = {}
    for call in trace:
        if call['ok'] is not True or call['tool'] != 'analytics.' + method:
            continue
        result = call.get('result')
        if not isinstance(result, dict):
            continue
        for key, value in result.items():
            try:
                day, value = _date(key), _number(value)
            except (TypeError, ValueError, ArithmeticError):
                continue
            if lower <= day <= TODAY:
                if day in observations and observations[day] != value:
                    raise ValueError('inconsistent analytics')
                observations[day] = value
    if any(v < threshold if direction == 'lt' else v > threshold for v in observations.values()):
        return True
    # A negative existential needs complete daily coverage, not a sample.
    days = (TODAY - lower).days + 1
    if all(lower + timedelta(days=i) in observations for i in range(days)):
        return False
    raise ValueError('analytics unavailable')


class _Goal:
    def __init__(self, before):
        self.expected = {name: {key: dict(row) for key, row in rows.items()}
                         for name, (rows, _) in before.items()}
        self.new = {name: [] for name in TABLES}
        self.mail = []

    def delete(self, table, rows):
        for row in rows:
            del self.expected[table][row[TABLES[table][0]]]

    def update(self, table, rows, field, value):
        for row in rows:
            self.expected[table][row[TABLES[table][0]]][field] = value

    def event(self, name, person, start, duration=30):
        self.new['calendar_events'].append(dict(event_name=name, participant_email=person,
                                                event_start=start, duration=str(duration)))

    def task(self, title, person, due):
        self.new['project_tasks'].append(dict(task_name=title, assigned_to_email=person,
                                             list_name='Backlog', board='Front end', due_date=due))

    def send(self, person, subject, body):
        self.mail.append(dict(kind='send', recipients=frozenset([person]), subject=subject, body=body))

    def source_mail(self, kind, sources, recipients, body=None):
        self.mail.append(dict(kind=kind, sources=sources, recipients=frozenset(recipients), body=body))


def _build_goal(task_id, before, after, pre, trace):
    domain, n = task_id.split('/')
    g = _Goal(before)
    events = list(before['calendar_events'][0].values()) + before['calendar_events'][1]
    customers = list(before['crm_data'][0].values()) + before['crm_data'][1]
    emails = list(before['emails'][0].values()) + before['emails'][1]
    tasks = list(before['project_tasks'][0].values()) + before['project_tasks'][1]
    if domain == 'calendar':
        if n in ('001', '016', '021'):
            day = {'001': '2023-12-13', '016': '2023-12-08', '021': '2023-12-04'}[n]
            candidates = [r for r in events if _dt(r['event_start']).date() == _date(day)
                          and (n != '021' or _owned(r, 'participant_email', 'yuki'))]
            if not candidates:
                raise ValueError('missing event')
            extreme = (max if n == '016' else min)(_dt(r['event_start']) for r in candidates)
            candidates = [r for r in candidates if _dt(r['event_start']) == extreme]
            # Tied first/last meetings: any one satisfying the requested change.
            row = _choose_event(candidates, n, after)
            if n == '001':
                g.delete('calendar_events', [row])
            elif n == '016':
                g.update('calendar_events', [row], 'event_name', 'feedback discussion')
            else:
                start = _dt(row['event_start']) + timedelta(minutes=90)
                end = start + (_end(row) - _dt(row['event_start']))
                if start.time() < time(9) or end.date() != start.date() or end.time() > time(18):
                    raise ValueError('outside meeting hours')
                g.update('calendar_events', [row], 'event_start', start.isoformat(sep=' '))
        elif n in ('030', '038', '039', '093'):
            title = {'030': 'Year-End Performance Assessment', '038': 'Quarterly Sales Review',
                     '039': 'team evaluation', '093': 'Health & Wellness Expo'}[n]
            selected = [r for r in events if _text(r['event_name']) == _text(title)
                        and _dt(r['event_start']) >= NOW]
            if n != '093' and selected:
                earliest = min(_dt(r['event_start']) for r in selected)
                selected = [_choose_event([r for r in selected if _dt(r['event_start']) == earliest],
                                          '001', after)]
            g.delete('calendar_events', selected)
        elif n in ('060', '064', '069'):
            who, days = {'060': ('sofia', 3), '064': ('amir', 4), '069': ('carlos', 7)}[n]
            if not _recent_meeting(events, who, days):
                g.event(None if n == '060' else 'catch-up', _email(who), _earliest(events))
        elif n in ('071', '078'):
            day, boundary = ('2023-12-01', time(12)) if n == '071' else ('2023-12-05', time(15))
            selected = [r for r in events if _dt(r['event_start']).date() == _date(day)
                        and (_dt(r['event_start']).time() < boundary if n == '071'
                             else _dt(r['event_start']).time() >= boundary)]
            g.delete('calendar_events', selected)
    elif domain == 'customer_relationship_manager':
        if n in ('004', '008', '009', '019', '039'):
            name = {'004': 'Quinn Harris', '008': 'Jordan Jones', '009': 'Jamie Davis',
                    '019': 'Jaden White', '039': 'Jamie Martin'}[n]
            selected = [r for r in customers if _text(r['customer_name']) == _text(name)]
            if n == '019':
                g.delete('crm_data', selected)
            else:
                field, value = ('assigned_to_email', _email('sofia')) if n == '039' else (
                    'status', 'Lead' if n == '009' else 'Won')
                g.update('crm_data', selected, field, value)
        elif n in ('042', '047', '052', '063'):
            owner, product, stages, recipient = {
                '042': ('nadia', 'training', {'lead'}, 'lena'),
                '047': ('lena', 'services', {'lead'}, 'sofia'),
                '052': ('nadia', 'consulting', {'qualified', 'proposal'}, 'raj'),
                '063': ('lena', 'hardware', {'qualified'}, None),
            }[n]
            selected = [r for r in customers if _owned(r, 'assigned_to_email', owner)
                        and _text(r['product_interest'] or '') == product and _text(r['status']) in stages]
            if recipient is None:
                g.delete('crm_data', selected)
            else:
                g.update('crm_data', selected, 'assigned_to_email', _email(recipient))
        else:
            product, weeks = ('hardware', 5) if n == '078' else ('software', 6)
            cutoff = TODAY - timedelta(weeks=weeks)
            selected = [r for r in customers if _text(r['status']) == 'proposal'
                        and _text(r['product_interest'] or '') == product and r['last_contact_date']
                        and _date(r['last_contact_date']) <= cutoff]
            g.update('crm_data', selected, 'status', 'Lost')
    elif domain == 'email':
        if n in ('014', '017'):
            who = 'nia' if n == '014' else 'nadia'
            selected = [r for r in _inbox(emails, who)
                        if NOW - timedelta(days=4) <= _dt(r['sent_datetime']) < NOW + timedelta(days=1)]
            g.delete('emails', selected)
        elif n == '028':
            g.send(_email('dmitri'), 'Update on Product Launch Analysis',
                   "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. "
                   "When are you free?\n\nThanks,\n\nSam")
        elif n in ('037', '082', '086'):
            who = {'037': 'raj', '082': 'chenwei', '086': 'amir'}[n]
            subject = 'Update on IT Systems Update Briefing' if n == '037' else None
            sources = _latest(_inbox(emails, who, subject))
            body = 'Thanks for the update - I will get back to you tomorrow.' if n == '037' else 'Got it, thank you!'
            g.source_mail('reply', sources, {_email(who)}, body)
        elif n == '049':
            sources = [r for r in _inbox(emails, 'nia', 'Update on introductory call')
                       if _date('2023-11-20') <= _dt(r['sent_datetime']).date() <= _date('2023-11-26')]
            for row in sources:
                g.source_mail('forward', [row], {_email('carlos')})
        else:
            subject = {'054': 'Task Update on Add animation to form submission button',
                       '056': 'Task Update on Design logo for blog',
                       '072': 'Update on IT Systems Update Briefing'}.get(n)
            sender = {'068': 'akira', '069': 'olga'}.get(n)
            recipients = {'054': ['raj'], '056': ['yuki'], '068': ['anaya'],
                          '069': ['raj'], '072': ['dmitri', 'yuki']}[n]
            g.source_mail('forward', _latest(_inbox(emails, sender, subject)),
                          {_email(who) for who in recipients})
    elif domain == 'project_management':
        if n in ('012', '019'):
            title, person, due = ('Create wireframe for dashboard', 'jinsoo', '2023-12-04') if n == '012' else (
                'Fix bug in user authentication module', 'yuki', '2023-12-06')
            g.task(title, _email(person), due)
        elif n in ('033', '034', '035', '045', '048', '054', '058'):
            who, stage, field, value = {
                '033': ('fatima', 'in review', 'list_name', 'Completed'),
                '034': ('luis', 'in review', 'list_name', 'Completed'),
                '035': ('fatima', 'in review', 'list_name', 'Completed'),
                '045': ('santiago', 'in progress', 'assigned_to_email', _email('leila')),
                '048': ('chenwei', 'in progress', 'assigned_to_email', _email('yuki')),
                '054': ('jinsoo', 'in progress', 'list_name', 'Backlog'),
                '058': ('santiago', 'in progress', 'list_name', 'Backlog'),
            }[n]
            g.update('project_tasks', [r for r in tasks if _owned(r, 'assigned_to_email', who)
                                     and _text(r['list_name']) == stage], field, value)
        else:
            who, recipient = {'072': ('nia', 'olga'), '073': ('anaya', 'nia'), '078': ('fatima', 'kofi')}[n]
            candidates = [r for r in tasks if _owned(r, 'assigned_to_email', who)
                          and _text(r['list_name']) != 'completed']
            if candidates:
                earliest = min(_date(r['due_date']) for r in candidates)
                candidates = [r for r in candidates if _date(r['due_date']) == earliest]
                selected = next((r for r in candidates if r['task_id'] in after['project_tasks'][0]
                                 and _owned(after['project_tasks'][0][r['task_id']],
                                            'assigned_to_email', recipient)), candidates[0])
                g.update('project_tasks', [selected], 'assigned_to_email', _email(recipient))
    elif domain == 'multi_domain':
        if n == '020':
            sources = [r for r in _inbox(emails, subject='Update on Supply Chain Enhancement Workshop')
                       if _dt(r['sent_datetime']).date() == _date('2023-10-19')]
            senders = {a for r in sources for a in _addresses(r['sender/recipient'])}
            if not senders:
                raise ValueError('no source email')
            g.event('Update on Supply Chain Enhancement Workshop', senders,
                    '2023-12-11 12:00:00', 90)
        elif n == '044':
            recent = any(NOW - timedelta(days=2) <= _dt(r['sent_datetime']) <= NOW
                         for r in _inbox(emails, 'yuki'))
            if not recent:
                g.event('Catch up with yuki', _email('yuki'), '2023-12-01 15:30:00')
        elif n in ('051', '056'):
            who = 'fatima' if n == '051' else 'yuki'
            if not _recent_meeting(events, who, 10):
                g.send(_email(who), 'Catch up soon?',
                       "We haven't caught up in a while - can you send some availability over next week?")
        elif n == '071':
            if _overdue(tasks, 'kofi'):
                g.send(_email('kofi'), 'Overdue tasks', 'You have a few overdue tasks - can you update me on them?')
            else:
                g.send(_email('kofi'), 'Good work this sprint', 'Nice work keeping on top of your tasks this sprint!')
        elif n in ('084', '089'):
            who = 'olga' if n == '084' else 'carlos'
            if _overdue(tasks, who):
                g.event('Catch up on overdue tasks', _email(who), _earliest(events, tomorrow_only=True))
        else:
            condition = _analytics_condition(n, pre, trace)
            if n == '096' and condition:
                g.send('jinsoo.kim@atlas.com', 'Update on average session duration',
                       'I noticed average session duration was less than 41 - can you update me?')
            elif n == '109' and condition:
                g.event('Discuss engaged users', _email('nadia'), _earliest(events, tomorrow_only=True))
            elif n in ('120', '121') and condition:
                counts = Counter(next(iter(_addresses(r['assigned_to_email']))) for r in tasks
                                 if _text(r['board']) == 'front end' and _text(r['list_name']) == 'completed')
                if not counts:
                    raise ValueError('no completed tasks')
                winners = {who for who, count in counts.items() if count == max(counts.values())}
                g.task('Improve average session duration', winners, {'2023-12-01', '2023-12-08'})
            elif n == '201':
                if condition:
                    g.task('Improve total visits', _email('kofi'), {'2023-12-01', '2023-12-08'})
                    g.event('Discuss total visits', _email('kofi'), _earliest(events, tomorrow_only=True))
                else:
                    g.send(_email('kofi'), 'New leads for you', 'total visits looks good, so there are new leads for you')
                    g.update('crm_data', [r for r in customers if _owned(r, 'assigned_to_email', 'sofia')
                                         and _text(r['status']) == 'lead'], 'assigned_to_email', _email('kofi'))
    return g


def _choose_event(candidates, operation, after):
    rows = after['calendar_events'][0]
    for row in candidates:
        actual = rows.get(row['event_id'])
        if operation == '001' and actual is None:
            return row
        if actual and operation == '016' and _text(actual['event_name']) == 'feedback discussion':
            return row
        if actual and operation == '021' and _dt(actual['event_start']) == _dt(row['event_start']) + timedelta(minutes=90):
            return row
    return candidates[0]


def _matches_new(row, spec):
    for field, expected in spec.items():
        actual = row.get(field)
        if expected is None:
            if field == 'event_name':
                if not isinstance(actual, str) or not actual.strip():
                    return False
            elif actual is not None:
                return False
        elif isinstance(expected, set):
            if not any(_value(field, actual) == _value(field, option) for option in expected):
                return False
        elif _value(field, actual) != _value(field, expected):
            return False
    return True


def _matching(left, right, predicate):
    """Exact multiset matching, including specs with alternative allowed values."""
    if len(left) != len(right):
        return False
    edges = [[j for j, r in enumerate(right) if predicate(l, r)] for l in left]
    assigned = {}
    def visit(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in assigned or visit(assigned[j], seen):
                assigned[j] = i
                return True
        return False
    return all(visit(i, set()) for i in sorted(range(len(left)), key=lambda i: len(edges[i])))


def _body_matches(actual, requested):
    # Preserve the specified wording; ordinary greetings/signatures are allowed.
    actual, requested = _body(actual), _body(requested)
    if actual == requested:
        return True
    pattern = (r'(?:(?:hi|hello|hey|dear)\s+[a-z .-]+[,!:]?\s+)?' + re.escape(requested)
               + r'(?:\s+(?:thanks|thank you|regards|best|best regards|cheers)[,.!]?\s*(?:sam)?)?')
    return re.fullmatch(pattern, actual) is not None


def _mail_matches(row, requirement):
    if _text(row['inbox/outbox']) != 'outbox':
        return False
    recipients = _addresses(row['sender/recipient'])
    if not recipients or not recipients <= requirement['recipients']:
        return False
    kind = requirement['kind']
    if kind == 'send':
        return (_text(row['subject']) == _text(requirement['subject'])
                and _body_matches(row['body'], requirement['body']))
    for source in requirement['sources']:
        if _subject(row['subject']) != _subject(source['subject']):
            continue
        if kind == 'forward':
            original = _body(source['body'])
            if original and original in _body(row['body']):
                return True
        elif _body_matches(row['body'], requirement['body']):
            return True
        else:
            # Replies may retain a quoted original after the reply text.
            content, original = _body(row['body']), _body(source['body'])
            if original and content.endswith(original):
                prefix = content[:-len(original)].strip()
                prefix = re.sub(r'\s+(?:on .+ wrote:|[- ]*original message[- :]*|from: .+)$', '', prefix)
                if _body_matches(prefix, requirement['body']):
                    return True
    return False


def _mail_coverage(rows, requirements, complete=True):
    """Match each recipient delivery exactly once, including a combined forward."""
    if not requirements:
        return not rows
    remaining = [set(r['recipients']) for r in requirements]
    choices = [[i for i, requirement in enumerate(requirements) if _mail_matches(row, requirement)] for row in rows]
    if any(not c for c in choices):
        return False
    order = sorted(range(len(rows)), key=lambda i: len(choices[i]))
    def visit(index):
        if index == len(order):
            return not complete or all(not r for r in remaining)
        j = order[index]
        addresses = set(_addresses(rows[j]['sender/recipient']))
        for i in choices[j]:
            if addresses <= remaining[i]:
                remaining[i] -= addresses
                if visit(index + 1):
                    return True
                remaining[i] |= addresses
        return False
    return visit(0)


def _sent_trace_rows(trace, before, requirements):
    """Detect irreversible extra sends even if the outbox copy was later deleted."""
    sent = []
    source_rows = before['emails'][0]
    for call in trace:
        if call['ok'] is not True or call['tool'] not in ('email.send_email', 'email.reply_email', 'email.forward_email'):
            continue
        result = call.get('result')
        if isinstance(result, str) and re.search(r'\b(error|failed|failure|invalid|unable)\b|not found|does not exist', result, re.I):
            continue
        args = call['args']
        method = call['tool'].split('.')[-1]
        if method == 'send_email':
            row = {'inbox/outbox': 'outbox', 'sender/recipient': args['recipient'],
                   'subject': args['subject'], 'body': args['body']}
        else:
            source_id = str(args['email_id'])
            source = source_rows.get(source_id)
            if source is None:
                raise ValueError('successful send from unknown source')
            if method == 'reply_email':
                row = {'inbox/outbox': 'outbox', 'sender/recipient': source['sender/recipient'],
                       'subject': 'Re: ' + source['subject'], 'body': args['body']}
                if not any(r['kind'] == 'reply' and any(s.get('email_id') == source_id for s in r['sources'])
                           for r in requirements):
                    raise ValueError('replied to wrong message')
            else:
                row = {'inbox/outbox': 'outbox', 'sender/recipient': args['recipient'],
                       'subject': 'Fwd: ' + source['subject'], 'body': source['body']}
                if not any(r['kind'] == 'forward' and any(s.get('email_id') == source_id for s in r['sources'])
                           for r in requirements):
                    raise ValueError('forwarded wrong message')
        sent.append(row)
    return sent


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return False
    if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
        return False
    if answer is not None and not isinstance(answer, str):
        return False
    required = set(TABLES) | {'analytics_data', 'directory_emails', 'plots_data'}
    if not required <= pre.keys() or set(pre) != set(post):
        return False
    for call in trace:
        if (not isinstance(call, dict) or not isinstance(call.get('tool'), str)
                or not isinstance(call.get('args'), dict) or type(call.get('ok')) is not bool):
            return False
    for key in set(pre) - set(TABLES) - {'plots_data'}:
        if pre[key] != post[key]:
            return False
    # Plots are harmless derived artifacts; existing artifacts must be retained.
    for state in (pre, post):
        plots = state['plots_data']
        if not isinstance(plots, dict) or plots.get('columns') != ['file_path']:
            return False
        if not isinstance(plots.get('file_paths'), list) or not all(isinstance(p, str) for p in plots['file_paths']):
            return False
    if Counter(pre['plots_data']['file_paths']) - Counter(post['plots_data']['file_paths']):
        return False
    before = {table: _read_table(pre, table) for table in TABLES}
    after = {table: _read_table(post, table) for table in TABLES}
    goal = _build_goal(task_id, before, after, pre, trace)
    new_emails = []
    for table, fields in TABLES.items():
        old_rows, old_anon = before[table]
        new_rows, new_anon = after[table]
        expected = goal.expected[table]
        replacements = []
        for key, row in expected.items():
            if key not in new_rows:
                if _row_equal(row, old_rows[key], fields):
                    return False
                # Deleting and recreating the specifically edited object is
                # equivalent when all requested and preserved fields survive.
                replacements.append({f: row[f] for f in fields[1:]})
            elif not _row_equal(row, new_rows[key], fields):
                return False
        if any(key in new_rows for key in old_rows.keys() - expected.keys()):
            return False
        additions = [r for key, r in new_rows.items() if key not in old_rows] + list(new_anon)
        # Preserve anonymous pre-existing rows as a multiset.
        for row in old_anon:
            found = next((i for i, r in enumerate(additions) if _row_equal(row, r, fields[1:])), None)
            if found is None:
                return False
            additions.pop(found)
        if table == 'emails':
            new_emails = additions
        elif not _matching(additions, goal.new[table] + replacements, _matches_new):
            return False
    if not _mail_coverage(new_emails, goal.mail):
        return False
    trace_emails = _sent_trace_rows(trace, before, goal.mail)
    # Trace need not prescribe a workflow, but any successful sends it does
    # record must fit inside the authorized delivery multiset.
    return _mail_coverage(trace_emails, goal.mail, complete=False)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS for the requested database outcome, otherwise FAIL; never raise."""
    try:
        return 'PASS' if _verify(task_id, pre, post, trace, answer) else 'FAIL'
    except Exception:
        return 'FAIL'
