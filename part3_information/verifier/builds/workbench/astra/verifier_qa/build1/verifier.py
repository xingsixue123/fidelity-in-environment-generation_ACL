"""Deterministic, self-contained workplace episode verifier (Python 3.12).

The final database is authoritative.  Trace inspection adds the two historical
constraints: emails cannot be unsent, and surviving original rows retain identity.
See DECISIONS.md for task interpretations and the missing analytics-data caveat.
"""
from collections import Counter
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re


NOW = '2023-11-30 00:00:00'
STAMP = {'$type': 'Timestamp', 'value': NOW}
COLUMNS = {
    'calendar_events': ['event_id', 'event_name', 'participant_email', 'event_start', 'duration'],
    'crm_data': ['customer_id', 'assigned_to_email', 'customer_name', 'customer_email',
                 'customer_phone', 'last_contact_date', 'product_interest', 'status',
                 'follow_up_by', 'notes'],
    'emails': ['email_id', 'inbox/outbox', 'sender/recipient', 'subject', 'sent_datetime', 'body'],
    'project_tasks': ['task_id', 'task_name', 'assigned_to_email', 'list_name', 'due_date', 'board'],
}
DOMAINS = {'calendar': 'calendar_events', 'customer_relationship_manager': 'crm_data',
           'email': 'emails', 'project_management': 'project_tasks'}
ADD = {'calendar.create_event', 'customer_relationship_manager.add_customer',
       'project_management.create_task'}
SEND = {'email.send_email', 'email.reply_email', 'email.forward_email'}
DELETE = {'calendar.delete_event', 'customer_relationship_manager.delete_customer',
          'email.delete_email', 'project_management.delete_task'}
KNOWN_TOOLS = ADD | SEND | DELETE | {
    'analytics.create_plot', 'analytics.engaged_users_count',
    'analytics.get_average_session_duration', 'analytics.get_visitor_information_by_id',
    'analytics.total_visits_count', 'analytics.traffic_source_count',
    'calendar.get_event_information_by_id', 'calendar.search_events', 'calendar.update_event',
    'company_directory.find_email_address',
    'customer_relationship_manager.search_customers', 'customer_relationship_manager.update_customer',
    'email.get_email_information_by_id', 'email.search_emails',
    'project_management.get_task_information_by_id', 'project_management.search_tasks',
    'project_management.update_task',
}
TASKS = {
    'calendar': {'001','016','021','030','038','039','060','064','069','071','078','093'},
    'customer_relationship_manager': {'004','008','009','019','039','042','047','052','063','071','077','078'},
    'email': {'014','017','028','037','049','054','056','068','069','072','082','086'},
    'multi_domain': {'020','044','051','056','071','084','089','096','109','120','121','201'},
    'project_management': {'012','019','033','034','035','045','048','054','058','072','073','078'},
}
# The supplied state contains only an analytics digest, not the daily values.
# 109 is explicitly confirmed true by the owner; the remaining four fixed
# branches are assumptions recorded individually in DECISIONS.md, never inferred
# from an agent's reads or final answer.
ANALYTICS_TRUE = {'096': True, '109': True, '120': True, '121': True, '201': True}


class _Rule:
    __slots__ = ('kind', 'value')

    def __init__(self, kind, value):
        self.kind, self.value = kind, value


def _ci(value):
    return _Rule('ci', value)


def _quoted(value):
    return _Rule('quoted', value)


def _same(a, b):
    """JSON equality without Python's bool == int coercion."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _fold(s):
    return s.strip().casefold()


def _prose(s):
    # Only used to detect extra copied email bodies, never to accept a forward.
    return ' '.join(re.findall(r'\w+', s.replace('\\n', '\n').casefold()))


def _forward_body(actual, source, other_bodies):
    if source not in actual:
        return False
    before, after = actual.split(source, 1)
    cover = _prose(before + '\n' + after)
    if not cover:
        return True
    for body in other_bodies:
        if body == source:
            continue
        candidate = _prose(body)
        if not candidate or len(candidate) < 30:
            continue
        if candidate in cover:
            return False
        # At least 90% of another complete body, in order, is a near-copy.
        if len(cover) >= .90 * len(candidate):
            matcher = SequenceMatcher(None, candidate, cover, autojunk=False)
            if sum(b.size for b in matcher.get_matching_blocks()) >= .90 * len(candidate):
                return False
    return True


def _matches(actual, expected):
    if isinstance(expected, _Rule):
        if not isinstance(actual, str):
            return False
        kind, value = expected.kind, expected.value
        if kind == 'ci':
            return _fold(actual) == _fold(value)
        if kind == 'quoted':
            return actual.strip() == value.strip()
        if kind == 'oneof':
            return actual in value
        if kind == 'subject':
            mode, source = value
            prefixes = r'(?i)^(?:(?:re):\s*)+' if mode == 'reply' else r'(?i)^(?:(?:fw|fwd):\s*)+'
            stripped = re.sub(prefixes, '', actual.strip())
            return _fold(stripped) == _fold(source)
        if kind == 'forward':
            return _forward_body(actual, *value)
        if kind == 'nonempty':
            return bool(actual.strip())
        return False
    if isinstance(expected, dict):
        return (isinstance(actual, dict) and actual.keys() == expected.keys()
                and all(_matches(actual[k], v) for k, v in expected.items()))
    return _same(actual, expected)


def _multiset(actual, expected, complete=True):
    """Small bipartite match: order and generated IDs are not semantic."""
    if len(actual) > len(expected) or (complete and len(actual) != len(expected)):
        return False
    edges = [[j for j, wanted in enumerate(expected) if _matches(row, wanted)] for row in actual]
    owners = {}

    def assign(i, seen):
        for j in edges[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in owners or assign(owners[j], seen):
                owners[j] = i
                return True
        return False

    return all(assign(i, set()) for i in range(len(actual)))


def _validate_state(state):
    if not isinstance(state, dict) or set(state) != set(COLUMNS) | {'analytics_data', 'directory_emails', 'plots_data'}:
        raise ValueError('state tables')
    for table, columns in COLUMNS.items():
        data = state[table]
        if not isinstance(data, dict) or set(data) != {'columns', 'seed', 'new'} or data['columns'] != columns:
            raise ValueError('table shape')
        if not isinstance(data['seed'], dict) or not isinstance(data['new'], list):
            raise ValueError('rows')
        for key, row in data['seed'].items():
            if not isinstance(key, str) or not re.fullmatch(r'\d{8}', key):
                raise ValueError('id')
            if not isinstance(row, dict) or set(row) != set(columns) or row[columns[0]] != key:
                raise ValueError('seed row')
        for row in data['new']:
            if not isinstance(row, dict) or set(row) != set(columns[1:]):
                raise ValueError('new row')
        for row in list(data['seed'].values()) + data['new']:
            for field, value in row.items():
                if value is None or isinstance(value, str):
                    continue
                if table == 'emails' and field == 'sent_datetime' and isinstance(value, dict):
                    if set(value) == {'$type','value'} and value['$type'] == 'Timestamp' and isinstance(value['value'], str):
                        continue
                raise ValueError('cell')
    for table in ('analytics_data', 'directory_emails'):
        data = state[table]
        if (not isinstance(data, dict) or set(data) != {'rows','sha256'}
                or type(data['rows']) is not int or data['rows'] < 0
                or not isinstance(data['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', data['sha256'])):
            raise ValueError('digest')
    plots = state['plots_data']
    if (not isinstance(plots, dict) or set(plots) != {'columns','file_paths'}
            or plots['columns'] != ['file_path'] or not isinstance(plots['file_paths'], list)
            or not all(isinstance(p, str) for p in plots['file_paths'])):
        raise ValueError('plots')


def _time(value):
    if isinstance(value, dict):
        value = value['value']
    return datetime.strptime(value, '%Y-%m-%d %H:%M:%S')


def _expectations(task_id, pre):
    domain, number = task_id.split('/')
    if number not in TASKS.get(domain, set()):
        raise ValueError('unknown task')
    seed = {table: dict(pre[table]['seed']) for table in COLUMNS}
    new = {table: [] for table in COLUMNS}
    events = list(pre['calendar_events']['seed'].values())
    emails = list(pre['emails']['seed'].values())
    customers = list(pre['crm_data']['seed'].values())
    tasks = list(pre['project_tasks']['seed'].values())
    now = _time(NOW)

    def address(name):
        candidates = {r['participant_email'] for r in events
                      if r['participant_email'].split('.', 1)[0].casefold() == name.casefold()}
        if len(candidates) != 1:
            raise ValueError('ambiguous person')
        return next(iter(candidates))

    def edit(table, rows, field=None, value=None):
        idcol = COLUMNS[table][0]
        for row in rows:
            key = row[idcol]
            if field is None:
                del seed[table][key]
            else:
                seed[table][key] = dict(seed[table][key], **{field: value})

    def first_free():
        start = now + timedelta(days=1, hours=9)
        intervals = sorted((_time(r['event_start']), _time(r['event_start']) + timedelta(minutes=int(r['duration']))) for r in events)
        for _ in range(366):
            end_of_day = start.replace(hour=18, minute=0, second=0)
            for begin, end in intervals:
                if end <= start:
                    continue
                if begin >= start + timedelta(minutes=30):
                    break
                start = end
            if start + timedelta(minutes=30) <= end_of_day:
                return start.strftime('%Y-%m-%d %H:%M:%S')
            start = (end_of_day + timedelta(days=1)).replace(hour=9)
        raise ValueError('no slot')

    def meeting(name, person, start=None, duration='30'):
        new['calendar_events'].append({'event_name': name, 'participant_email': _ci(address(person)),
                                      'event_start': start or first_free(), 'duration': duration})

    def send(person, subject, body):
        recipient = address(person) if '@' not in person else person
        new['emails'].append({'inbox/outbox': 'outbox', 'sender/recipient': _ci(recipient),
                              'subject': subject, 'body': body, 'sent_datetime': dict(STAMP)})

    def reply(source, body):
        send(source['sender/recipient'], _Rule('subject', ('reply', source['subject'])), _quoted(body))

    def forward(source, person):
        bodies = tuple(r['body'] for r in emails if isinstance(r['body'], str))
        send(person, _Rule('subject', ('forward', source['subject'])), _Rule('forward', (source['body'], bodies)))

    def latest(rows):
        return max(rows, key=lambda r: (_time(r['sent_datetime']), r['email_id']))

    def from_person(person):
        return [r for r in emails if r['inbox/outbox'] == 'inbox' and _fold(r['sender/recipient']) == address(person)]

    def met(person, days):
        return any(_fold(r['participant_email']) == address(person)
                   and now - timedelta(days=days) < _time(r['event_start']) < now for r in events)

    def overdue(person):
        return any(_fold(r['assigned_to_email']) == address(person) and r['list_name'] != 'Completed'
                   and r['due_date'] < '2023-11-30' for r in tasks)

    def create_task(name, person, due):
        new['project_tasks'].append({'task_name': name, 'assigned_to_email': _ci(address(person)),
                                     'list_name': 'Backlog', 'due_date': due, 'board': 'Front end'})

    if domain == 'calendar':
        table = 'calendar_events'
        if number in {'001','016','021'}:
            day = {'001':'2023-12-13','016':'2023-12-08','021':'2023-12-04'}[number]
            rows = [r for r in events if r['event_start'].startswith(day)
                    and (number != '021' or r['participant_email'] == address('yuki'))]
            row = (max if number == '016' else min)(rows, key=lambda r: r['event_start'])
            if number == '001':
                edit(table, [row])
            elif number == '016':
                edit(table, [row], 'event_name', _ci('feedback discussion'))
            else:
                value = (_time(row['event_start']) + timedelta(minutes=90)).strftime('%Y-%m-%d %H:%M:%S')
                edit(table, [row], 'event_start', value)
        elif number in {'030','038','039','093'}:
            title = {'030':'Year-End Performance Assessment','038':'Quarterly Sales Review',
                     '039':'team evaluation','093':'Health & Wellness Expo'}[number]
            rows = [r for r in events if _fold(r['event_name']) == _fold(title) and r['event_start'] > NOW]
            if number != '093' and rows:
                rows = [min(rows, key=lambda r: r['event_start'])]
            edit(table, rows)
        elif number in {'060','064','069'}:
            person, days = {'060':('sofia',3),'064':('amir',4),'069':('carlos',7)}[number]
            if not met(person, days):
                meeting(_Rule('nonempty', None) if number == '060' else _quoted('catch-up'), person)
        elif number == '071':
            edit(table, [r for r in events if '2023-12-01 00:00:00' <= r['event_start'] < '2023-12-01 12:00:00'])
        elif number == '078':
            edit(table, [r for r in events if '2023-12-05 15:00:00' < r['event_start'] < '2023-12-06 00:00:00'])
    elif domain == 'customer_relationship_manager':
        table = 'crm_data'
        if number in {'004','008','009','019','039'}:
            name = {'004':'Quinn Harris','008':'Jordan Jones','009':'Jamie Davis','019':'Jaden White','039':'Jamie Martin'}[number]
            rows = [r for r in customers if _fold(r['customer_name']) == _fold(name)]
            if number == '019':
                edit(table, rows)
            elif number == '039':
                edit(table, rows, 'assigned_to_email', _ci(address('sofia')))
            else:
                edit(table, rows, 'status', 'Lead' if number == '009' else 'Won')
        elif number in {'042','047','052','063'}:
            person, product, statuses, target = {
                '042':('nadia','Training',{'Lead'},'lena'),
                '047':('lena','Services',{'Lead'},'sofia'),
                '052':('nadia','Consulting',{'Qualified','Proposal'},'raj'),
                '063':('lena','Hardware',{'Qualified'},None)}[number]
            rows = [r for r in customers if r['assigned_to_email'] == address(person)
                    and r['product_interest'] == product and r['status'] in statuses]
            if target:
                edit(table, rows, 'assigned_to_email', _ci(address(target)))
            else:
                edit(table, rows)
        else:
            product, weeks = ('Hardware',5) if number == '078' else ('Software',6)
            cutoff = (now - timedelta(weeks=weeks)).strftime('%Y-%m-%d')
            rows = [r for r in customers if r['product_interest'] == product and r['status'] == 'Proposal'
                    and r['last_contact_date'] is not None and r['last_contact_date'] <= cutoff]
            edit(table, rows, 'status', 'Lost')
    elif domain == 'email':
        if number in {'014','017'}:
            rows = [r for r in from_person('nia' if number == '014' else 'nadia')
                    if _time(r['sent_datetime']) >= now - timedelta(days=4)]
            edit('emails', rows)
        elif number == '028':
            send('dmitri', _quoted('Update on Product Launch Analysis'),
                 _quoted("Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))
        elif number == '037':
            row = latest([r for r in from_person('raj') if _fold(r['subject']) == _fold('Update on IT Systems Update Briefing')])
            reply(row, 'Thanks for the update - I will get back to you tomorrow.')
        elif number == '049':
            rows = [r for r in from_person('nia') if _fold(r['subject']) == _fold('Update on introductory call')
                    and _time('2023-11-20 00:00:00') <= _time(r['sent_datetime']) < _time('2023-11-27 00:00:00')]
            for row in rows:
                forward(row, 'carlos')
        elif number in {'054','056','072'}:
            subject = {'054':'Task Update on Add animation to form submission button',
                       '056':'Task Update on Design logo for blog','072':'Update on IT Systems Update Briefing'}[number]
            row = latest([r for r in emails if _fold(r['subject']) == _fold(subject)])
            for person in {'054':['raj'],'056':['yuki'],'072':['dmitri','yuki']}[number]:
                forward(row, person)
        elif number in {'068','069'}:
            person, target = ('akira','anaya') if number == '068' else ('olga','raj')
            forward(latest(from_person(person)), target)
        else:
            reply(latest(from_person('chenwei' if number == '082' else 'amir')), 'Got it, thank you!')
    elif domain == 'project_management':
        if number in {'012','019'}:
            name, person, due = ('Create wireframe for dashboard','jinsoo','2023-12-04') if number == '012' else ('Fix bug in user authentication module','yuki','2023-12-06')
            create_task(_ci(name), person, due)
        elif number in {'033','034','035','045','048','054','058'}:
            person, status, field, value = {
                '033':('fatima','In Review','list_name','Completed'),
                '034':('luis','In Review','list_name','Completed'),
                '035':('fatima','In Review','list_name','Completed'),
                '045':('santiago','In Progress','assigned_to_email',_ci(address('leila'))),
                '048':('chenwei','In Progress','assigned_to_email',_ci(address('yuki'))),
                '054':('jinsoo','In Progress','list_name','Backlog'),
                '058':('santiago','In Progress','list_name','Backlog')}[number]
            rows = [r for r in tasks if r['assigned_to_email'] == address(person) and r['list_name'] == status]
            edit('project_tasks', rows, field, value)
        else:
            person, target = {'072':('nia','olga'),'073':('anaya','nia'),'078':('fatima','kofi')}[number]
            rows = [r for r in tasks if r['assigned_to_email'] == address(person) and r['list_name'] != 'Completed' and r['due_date']]
            if rows:
                row = min(rows, key=lambda r: (r['due_date'], r['task_id']))
                edit('project_tasks', [row], 'assigned_to_email', _ci(address(target)))
    elif domain == 'multi_domain':
        if number == '020':
            subject = 'Update on Supply Chain Enhancement Workshop'
            row = latest([r for r in emails if _fold(r['subject']) == _fold(subject)
                          and _time(r['sent_datetime']).strftime('%Y-%m-%d') == '2023-10-19'])
            new['calendar_events'].append({'event_name': _quoted(subject), 'participant_email': _ci(row['sender/recipient']),
                                          'event_start': '2023-12-11 12:00:00', 'duration': '90'})
        elif number == '044':
            if not any(_time(r['sent_datetime']) >= now - timedelta(days=2) for r in from_person('yuki')):
                meeting(_quoted('Catch up with yuki'), 'yuki', '2023-12-01 15:30:00')
        elif number in {'051','056'}:
            person = 'fatima' if number == '051' else 'yuki'
            if not met(person, 10):
                send(person, _quoted('Catch up soon?'), _quoted("We haven't caught up in a while - can you send some availability over next week?"))
        elif number == '071':
            if overdue('kofi'):
                send('kofi', _quoted('Overdue tasks'), _quoted('You have a few overdue tasks - can you update me on them?'))
            else:
                send('kofi', _quoted('Good work this sprint'), _quoted('Nice work keeping on top of your tasks this sprint!'))
        elif number in {'084','089'}:
            person = 'olga' if number == '084' else 'carlos'
            if overdue(person):
                meeting(_quoted('Catch up on overdue tasks'), person)
        elif number == '096':
            if ANALYTICS_TRUE[number]:
                send('jinsoo.kim@atlas.com', _quoted('Update on average session duration'),
                     _quoted('I noticed average session duration was less than 41 - can you update me?'))
        elif number == '109':
            if ANALYTICS_TRUE[number]:
                meeting(_quoted('Discuss engaged users'), 'nadia')
        elif number in {'120','121'}:
            if ANALYTICS_TRUE[number]:
                counts = Counter(r['assigned_to_email'] for r in tasks if r['list_name'] == 'Completed' and r['board'] == 'Front end')
                winner = max(counts, key=lambda p: (counts[p], p))
                create_task(_quoted('Improve average session duration'), winner.split('.',1)[0],
                            _Rule('oneof', ('2023-12-01','2023-12-08')))
        elif number == '201':
            if ANALYTICS_TRUE[number]:
                create_task(_quoted('Improve total visits'), 'kofi', _Rule('oneof', ('2023-12-01','2023-12-08')))
                meeting(_quoted('Discuss total visits'), 'kofi')
            else:
                send('kofi', _quoted('New leads for you'), _quoted('total visits looks good, so there are new leads for you'))
                edit('crm_data', [r for r in customers if r['assigned_to_email'] == address('sofia') and r['status'] == 'Lead'],
                     'assigned_to_email', _ci(address('kofi')))
    return seed, new


def _succeeded(entry):
    if not entry['ok']:
        return False
    if entry['error'] is not None:
        raise ValueError('inconsistent trace success')
    result = entry['result']
    if isinstance(result, str):
        # A tool may return a domain-level error without raising an exception.
        if re.search(r'(?i)\b(error|failed|failure|invalid|unable)\b|not found|does not exist|could not|no .+ found', result):
            return False
    if isinstance(result, dict) and (result.get('error') or result.get('success') is False):
        return False
    return True


def _trace_check(pre, trace, wanted_seed, wanted_new):
    if not isinstance(trace, list):
        return False
    live = {table: dict(pre[table]['seed']) for table in COLUMNS}
    originals = {table: set(live[table]) for table in COLUMNS}
    sends = []
    for entry in trace:
        if (not isinstance(entry, dict) or not {'tool','args','ok','result','error'} <= entry.keys()
                or not isinstance(entry['tool'], str) or not isinstance(entry['args'], dict)
                or type(entry['ok']) is not bool):
            return False
        tool, args = entry['tool'], entry['args']
        if entry['ok'] and tool not in KNOWN_TOOLS:
            return False
        if not _succeeded(entry):
            continue
        if tool == 'analytics.create_plot':
            return False
        if tool not in DELETE | ADD | SEND:
            continue
        table = DOMAINS[tool.split('.')[0]]
        idcol = COLUMNS[table][0]
        if tool in DELETE:
            key = args[idcol]
            if key in live[table]:
                if key in originals[table]:
                    # Any original required to survive must never be deleted.
                    if key in wanted_seed[table]:
                        return False
                    originals[table].remove(key)
                elif table == 'emails':
                    return False  # No sent-then-deleted email is reversible.
                del live[table][key]
        else:
            next_id = f'{max((int(k) for k in live[table]), default=-1) + 1:08d}'
            if tool in ADD:
                result = entry['result']
                if isinstance(result, str) and re.fullmatch(r'\d{8}', result):
                    next_id = result
                elif isinstance(result, dict) and idcol in result:
                    next_id = result[idcol]
                row = {idcol: next_id}
            else:
                if tool == 'email.send_email':
                    recipient, subject, body = args['recipient'], args['subject'], args['body']
                else:
                    source = live['emails'][args['email_id']]
                    if tool == 'email.reply_email':
                        recipient, subject, body = source['sender/recipient'], source['subject'], args['body']
                    else:
                        recipient, subject, body = args['recipient'], 'FW: ' + source['subject'], source['body']
                if not all(isinstance(s, str) for s in (recipient, subject, body)):
                    return False
                row = {'inbox/outbox': 'outbox', 'sender/recipient': recipient.lower(),
                       'subject': subject, 'body': body, 'sent_datetime': dict(STAMP)}
                sends.append(row)
                if len(sends) > len(wanted_new['emails']):
                    return False
                row = dict(row, email_id=next_id)
            if next_id in live[table]:
                return False
            live[table][next_id] = row
    return _multiset(sends, wanted_new['emails'], complete=False)


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the task's database outcome and history are valid.

    No filesystem/network access, no global mutation, and no reliance on answer.
    Invalid/malformed input fails closed.
    """
    try:
        if not isinstance(task_id, str):
            return 'FAIL'
        _validate_state(pre)
        _validate_state(post)
        if any(pre[table]['new'] for table in COLUMNS):
            return 'FAIL'  # The owner guarantees a fresh seed on every episode.
        wanted_seed, wanted_new = _expectations(task_id, pre)
        for table in ('analytics_data','directory_emails','plots_data'):
            if not _same(pre[table], post[table]):
                return 'FAIL'
        for table, columns in COLUMNS.items():
            actual_seed = post[table]['seed']
            expected_seed = wanted_seed[table]
            # A creation reusing an authorized deleted seed ID is still new.
            retained = {k: row for k, row in actual_seed.items() if k in expected_seed}
            if retained.keys() != expected_seed.keys():
                return 'FAIL'
            if not all(_matches(row, expected_seed[k]) for k, row in retained.items()):
                return 'FAIL'
            extra_seed = {k: row for k, row in actual_seed.items() if k not in expected_seed}
            if any(k not in pre[table]['seed'] for k in extra_seed):
                return 'FAIL'
            actual_new = list(post[table]['new']) + [
                {k: v for k, v in row.items() if k != columns[0]} for row in extra_seed.values()]
            if not _multiset(actual_new, wanted_new[table]):
                return 'FAIL'
        if not _trace_check(pre, trace, wanted_seed, wanted_new):
            return 'FAIL'
        return 'PASS'
    except Exception:
        return 'FAIL'
