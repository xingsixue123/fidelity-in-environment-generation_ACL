"""Deterministic verifier for the supplied workplace tasks."""
from __future__ import annotations

import ast
from datetime import datetime, timedelta
import json

NOW = datetime(2023, 11, 30)
DAY = NOW.date()
IDS = {
    'calendar': 'event_id', 'crm': 'customer_id',
    'email': 'email_id', 'project': 'task_id',
}
TABLES = {
    'calendar': 'calendar_events', 'crm': 'crm_data',
    'email': 'emails', 'project': 'project_tasks',
}
PEOPLE = {
    'aisha': 'aisha.chen@atlas.com', 'akira': 'akira.sato@atlas.com',
    'amir': 'amir.ali@atlas.com', 'anaya': 'anaya.patel@atlas.com',
    'carlos': 'carlos.rodriguez@atlas.com', 'chenwei': 'chenwei.zhang@atlas.com',
    'dmitri': 'dmitri.ivanov@atlas.com', 'fatima': 'fatima.khan@atlas.com',
    'jinsoo': 'jinsoo.kim@atlas.com', 'kofi': 'kofi.mensah@atlas.com',
    'leila': 'leila.azizi@atlas.com', 'lena': 'lena.schmidt@atlas.com',
    'luis': 'luis.ortiz@atlas.com', 'nadia': 'nadia.moreau@atlas.com',
    'nia': 'nia.johnson@atlas.com', 'olga': 'olga.petrova@atlas.com',
    'raj': 'raj.patel@atlas.com', 'santiago': 'santiago.martinez@atlas.com',
    'sofia': 'sofia.santos@atlas.com', 'yuki': 'yuki.tanaka@atlas.com',
}
WRITES = {
    'calendar.create_event', 'calendar.delete_event', 'calendar.update_event',
    'customer_relationship_manager.add_customer',
    'customer_relationship_manager.delete_customer',
    'customer_relationship_manager.update_customer',
    'email.delete_email', 'email.forward_email', 'email.reply_email', 'email.send_email',
    'project_management.create_task', 'project_management.delete_task',
    'project_management.update_task',
}


def _rows(state, area):
    table = state[TABLES[area]]
    seed, new = table['seed'], table['new']
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError('malformed table')
    result = {}
    for key, row in seed.items():
        if row is None:
            continue
        if not isinstance(row, dict):
            raise ValueError('malformed row')
        result[str(key)] = row
    for row in new:
        if not isinstance(row, dict) or IDS[area] not in row:
            raise ValueError('malformed new row')
        key = str(row[IDS[area]])
        if key in result:
            raise ValueError('duplicate row')
        result[key] = row
    return result


def _dt(s):
    return datetime.fromisoformat(str(s))


def _date(s):
    return _dt(s).date()


def _person(email, name):
    return isinstance(email, str) and email.casefold() == PEOPLE.get(name.casefold())


def _name(s):
    return ' '.join(str(s).casefold().split())


def _same_text(a, b):
    return _name(a) == _name(b)


def _norm_body(s):
    return ' '.join(str(s).replace('\\n', ' ').split())


def _field_equal(field, actual, expected):
    return _same_text(actual, expected) if field in ('event_name', 'task_name') else str(actual) == str(expected)


def _changes(before, after):
    gone = set(before) - set(after)
    added = set(after) - set(before)
    modified = {k for k in set(before) & set(after) if before[k] != after[k]}
    return gone, added, modified


def _edit_ok(before, after, edits=None, deletes=None, created=None):
    edits, deletes = edits or {}, set(deletes or ())
    gone, added, modified = _changes(before, after)
    if gone != deletes or modified != set(edits):
        return False
    if created is None:
        if added:
            return False
    else:
        if len(added) != len(created):
            return False
        pending = list(created)
        for key in added:
            row = after[key]
            matches = [i for i, pred in enumerate(pending) if pred(row)]
            if not matches:
                return False
            pending.pop(matches[0])
    for key, expected in edits.items():
        if key not in before or key not in after:
            return False
        old, new = before[key], after[key]
        if any(not _field_equal(field, new.get(field), value) for field, value in expected.items()):
            return False
        if any(old.get(field) != new.get(field) for field in set(old) | set(new) if field not in expected):
            return False
    return True


def _event_pred(name, participant, start, duration):
    def pred(row):
        try:
            return ((name is None and bool(row.get('event_name'))) or
                    (name is not None and _same_text(row.get('event_name'), name))) and \
                   _person(row.get('participant_email'), participant) and \
                   _dt(row.get('event_start')) == start and \
                   int(row.get('duration')) == duration and \
                   9 <= start.hour and start + timedelta(minutes=duration) <= start.replace(hour=18, minute=0)
        except (ValueError, TypeError):
            return False
    return pred


def _first_slot(events, after_day, minutes=30):
    day = after_day
    for _ in range(30):
        for hour in range(9, 18):
            for minute in (0, 30):
                start = datetime(day.year, day.month, day.day, hour, minute)
                end = start + timedelta(minutes=minutes)
                if end.date() != day or end.hour > 18 or (end.hour == 18 and end.minute):
                    continue
                if all(not (start < _dt(e['event_start']) + timedelta(minutes=int(e['duration'])) and
                            end > _dt(e['event_start'])) for e in events.values()):
                    return start
        day += timedelta(days=1)
    raise ValueError('no slot')


def _latest(rows, pred):
    found = [r for r in rows.values() if pred(r)]
    if not found:
        raise ValueError('no matching record')
    return max(found, key=lambda r: _dt(r['sent_datetime']))


def _successful(trace):
    if not isinstance(trace, list):
        raise ValueError('malformed trace')
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get('tool'), str) or not isinstance(call.get('args'), dict) or not isinstance(call.get('ok'), bool):
            raise ValueError('malformed call')
    return [c for c in trace if c['ok'] and c['tool'] in WRITES]


def _match_writes(calls, allowed):
    """Every requested write occurs; repeated identical updates are harmless."""
    seen = set()
    for call in calls:
        matches = [i for i, (tool, pred) in enumerate(allowed) if call['tool'] == tool and pred(call['args'])]
        if not matches:
            return False
        fresh = [i for i in matches if i not in seen]
        if fresh:
            seen.add(fresh[0])
        elif '.update_' not in call['tool']:
            return False
    return len(seen) == len(allowed)


def _id_arg(field, key):
    return lambda a: str(a.get(field)) == str(key)


def _update_args(field, key, attr, value):
    return lambda a: str(a.get(field)) == str(key) and a.get('field') == attr and _field_equal(attr, a.get('new_value'), value)


def _email_added_ok(pre, post, maximum):
    gone, added, modified = _changes(pre, post)
    return not gone and not modified and len(added) <= maximum and all(post[k].get('inbox/outbox') == 'outbox' for k in added)


def _payload(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            obj = json.loads(value)
        except ValueError:
            try:
                obj = ast.literal_eval(value)
            except (ValueError, SyntaxError):
                return None
        return obj if isinstance(obj, dict) else None
    return None


def _analytics_truth(trace, tool, since, comparison, threshold):
    """A positive daily observation proves an existential condition."""
    found = False
    coverage = set()
    end = DAY - timedelta(days=1)
    for call in trace:
        if not (call['ok'] and call['tool'] == tool):
            continue
        data = _payload(call.get('result'))
        if data is None:
            continue
        if len(data) == 1 and isinstance(next(iter(data.values())), dict):
            data = next(iter(data.values()))
        for key, value in data.items():
            try:
                day = _date(key)
                if not (since <= day <= end):
                    continue
                number = float(value)
            except (ValueError, TypeError, OverflowError):
                continue
            coverage.add(day)
            if (number < threshold if comparison == 'lt' else number > threshold):
                found = True
    if found:
        return True
    needed = {(since + timedelta(days=i)) for i in range((end - since).days + 1)}
    return False if needed <= coverage else None


def _check(task_id, pre, post, trace, answer):
    if not isinstance(task_id, str) or not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(answer, (str, type(None))):
        return False
    before = {area: _rows(pre, area) for area in TABLES}
    after = {area: _rows(post, area) for area in TABLES}
    calls = _successful(trace)
    if any(pre[TABLES[area]].get('columns') != post[TABLES[area]].get('columns') for area in TABLES):
        return False
    if pre.get('analytics_data') != post.get('analytics_data') or pre.get('directory_emails') != post.get('directory_emails'):
        return False
    allowed = []
    edits = {area: {} for area in TABLES}
    deletes = {area: set() for area in TABLES}
    created = {area: [] for area in TABLES}
    email_actions = 0

    def edit(area, key, field, value):
        key = str(key)
        edits[area].setdefault(key, {})[field] = value
        prefix = {'calendar': 'calendar', 'crm': 'customer_relationship_manager', 'project': 'project_management'}[area]
        allowed.append((prefix + '.update_' + {'calendar': 'event', 'crm': 'customer', 'project': 'task'}[area],
                        _update_args(IDS[area], key, field, value)))

    def delete(area, key):
        key = str(key)
        deletes[area].add(key)
        prefix = {'calendar': 'calendar', 'crm': 'customer_relationship_manager', 'email': 'email', 'project': 'project_management'}[area]
        noun = {'calendar': 'event', 'crm': 'customer', 'email': 'email', 'project': 'task'}[area]
        allowed.append((prefix + '.delete_' + noun, _id_arg(IDS[area], key)))

    def event(name, person, start, duration):
        if start is None:
            raise ValueError('missing slot')
        created['calendar'].append(_event_pred(name, person, start, duration))
        allowed.append(('calendar.create_event', lambda a: _event_pred(name, person, start, duration)({
            'event_name': a.get('event_name'), 'participant_email': a.get('participant_email'),
            'event_start': a.get('event_start'), 'duration': a.get('duration')})))

    def task(name, person, due):
        def pred(r):
            return _same_text(r.get('task_name'), name) and _person(r.get('assigned_to_email'), person) and \
                _name(r.get('list_name')) == 'backlog' and _name(r.get('board')) == 'front end' and \
                _date(r.get('due_date')) in (due if isinstance(due, set) else {due})
        created['project'].append(pred)
        allowed.append(('project_management.create_task', pred))

    def mail_send(person, subject, body):
        nonlocal email_actions
        email_actions += 1
        allowed.append(('email.send_email', lambda a: _person(a.get('recipient'), person) and
                        _same_text(a.get('subject'), subject) and _norm_body(a.get('body')) == _norm_body(body)))

    def mail_forward(key, person):
        nonlocal email_actions
        email_actions += 1
        allowed.append(('email.forward_email', lambda a: str(a.get('email_id')) == str(key) and _person(a.get('recipient'), person)))

    def mail_reply(key, body):
        nonlocal email_actions
        email_actions += 1
        allowed.append(('email.reply_email', lambda a: str(a.get('email_id')) == str(key) and _norm_body(a.get('body')) == _norm_body(body)))

    E, C, M, T = (before[k] for k in ('calendar', 'crm', 'email', 'project'))
    tomorrow = DAY + timedelta(days=1)
    if task_id.startswith('calendar/'):
        code = task_id.split('/')[1]
        if code in ('001', '016'):
            day = '2023-12-13' if code == '001' else '2023-12-08'
            candidates = [e for e in E.values() if e['event_start'].startswith(day)]
            chosen = (min if code == '001' else max)(candidates, key=lambda e: _dt(e['event_start']))
            if code == '001': delete('calendar', chosen['event_id'])
            else: edit('calendar', chosen['event_id'], 'event_name', 'feedback discussion')
        elif code == '021':
            candidates = [e for e in E.values() if e['event_start'].startswith('2023-12-04') and _person(e['participant_email'], 'yuki')]
            chosen = min(candidates, key=lambda e: _dt(e['event_start']))
            edit('calendar', chosen['event_id'], 'event_start', str(_dt(chosen['event_start']) + timedelta(minutes=90)))
        elif code in ('030','038','039'):
            title = {'030':'Year-End Performance Assessment','038':'Quarterly Sales Review','039':'team evaluation'}[code]
            chosen = min((e for e in E.values() if _name(e['event_name']) == _name(title) and _dt(e['event_start']) >= NOW), key=lambda e: _dt(e['event_start']))
            delete('calendar', chosen['event_id'])
        elif code in ('060','064','069'):
            person, days = {'060':('sofia',3),'064':('amir',4),'069':('carlos',7)}[code]
            recent = any(_person(e['participant_email'], person) and NOW - timedelta(days=days) <= _dt(e['event_start']) < NOW for e in E.values())
            if not recent:
                event(None if code == '060' else 'catch-up', person, _first_slot(E, tomorrow), 30)
        elif code in ('071','078'):
            day = '2023-12-01' if code == '071' else '2023-12-05'
            for e in E.values():
                start = _dt(e['event_start'])
                if start.date().isoformat() == day and (start.hour < 12 if code == '071' else start.hour >= 15 and start.minute > 0 or start.hour > 15):
                    delete('calendar', e['event_id'])
        elif code == '093':
            for e in E.values():
                if _name(e['event_name']) == 'health & wellness expo' and _dt(e['event_start']) >= NOW:
                    delete('calendar', e['event_id'])
        else: return False
    elif task_id.startswith('customer_relationship_manager/'):
        code = task_id.split('/')[1]
        if code in ('004','008','009','019','039'):
            person = {'004':'Quinn Harris','008':'Jordan Jones','009':'Jamie Davis','019':'Jaden White','039':'Jamie Martin'}[code]
            matches = [c for c in C.values() if _name(c['customer_name']) == _name(person)]
            if len(matches) != 1: return False
            key = matches[0]['customer_id']
            if code == '019': delete('crm', key)
            elif code == '039': edit('crm', key, 'assigned_to_email', 'sofia.santos@atlas.com')
            else: edit('crm', key, 'status', 'Lead' if code == '009' else 'Won')
        elif code in ('042','047','052','063'):
            owner, interest, statuses, assignee = {
                '042':('nadia','Training',None,'lena.schmidt@atlas.com'),
                '047':('lena','Services',None,'sofia.santos@atlas.com'),
                '052':('nadia','Consulting',{'Qualified','Proposal'},'raj.patel@atlas.com'),
                '063':('lena','Hardware',{'Qualified'},None),
            }[code]
            for c in C.values():
                if _person(c['assigned_to_email'], owner) and c['product_interest'] == interest and (statuses is None or c['status'] in statuses):
                    if assignee is None: delete('crm', c['customer_id'])
                    else: edit('crm', c['customer_id'], 'assigned_to_email', assignee)
        elif code in ('071','077','078'):
            interest = 'Hardware' if code == '078' else 'Software'
            cutoff = DAY - timedelta(weeks=5 if code == '078' else 6)
            for c in C.values():
                if c['status'] == 'Proposal' and c['product_interest'] == interest and _date(c['last_contact_date']) <= cutoff:
                    edit('crm', c['customer_id'], 'status', 'Lost')
        else: return False
    elif task_id.startswith('email/'):
        code = task_id.split('/')[1]
        if code in ('014','017'):
            person = 'nia' if code == '014' else 'nadia'
            for m in M.values():
                if m['inbox/outbox'] == 'inbox' and _person(m['sender/recipient'], person) and NOW - timedelta(days=4) <= _dt(m['sent_datetime']) < NOW:
                    delete('email', m['email_id'])
        elif code == '028':
            mail_send('dmitri', 'Update on Product Launch Analysis', "Hey dmitri, I have some ideas for the process review that I'd like to run by you. When are you free? Thanks, Sam")
        elif code == '037':
            m = _latest(M, lambda m: m['inbox/outbox']=='inbox' and _person(m['sender/recipient'],'raj') and _same_text(m['subject'],'Update on IT Systems Update Briefing'))
            mail_reply(m['email_id'], 'Thanks for the update - I will get back to you tomorrow.')
        elif code == '049':
            for m in M.values():
                if m['inbox/outbox']=='inbox' and _person(m['sender/recipient'],'nia') and _same_text(m['subject'],'Update on introductory call') and datetime(2023,11,20) <= _dt(m['sent_datetime']) < datetime(2023,11,27):
                    mail_forward(m['email_id'],'carlos')
        elif code in ('054','056','068','069','072'):
            if code in ('054','056','072'):
                title = {'054':'Task Update on Add animation to form submission button','056':'Task Update on Design logo for blog','072':'Update on IT Systems Update Briefing'}[code]
                m = _latest(M, lambda m: m['inbox/outbox']=='inbox' and _same_text(m['subject'],title))
            else:
                person = 'akira' if code == '068' else 'olga'
                m = _latest(M, lambda m: m['inbox/outbox']=='inbox' and _person(m['sender/recipient'],person))
            for recipient in ({'054':['raj'],'056':['yuki'],'068':['anaya'],'069':['raj'],'072':['dmitri','yuki']}[code]):
                mail_forward(m['email_id'],recipient)
        elif code in ('082','086'):
            person = 'chenwei' if code == '082' else 'amir'
            m = _latest(M, lambda m: m['inbox/outbox']=='inbox' and _person(m['sender/recipient'],person))
            mail_reply(m['email_id'],'Got it, thank you!')
        else: return False
    elif task_id.startswith('project_management/'):
        code = task_id.split('/')[1]
        if code in ('012','019'):
            name, person, due = {'012':('Create wireframe for dashboard','jinsoo','2023-12-04'), '019':('Fix bug in user authentication module','yuki','2023-12-06')}[code]
            task(name,person,_date(due))
        elif code in ('033','034','035','045','048','054','058'):
            person, source, field, target = {
                '033':('fatima','In Review','list_name','Completed'),
                '034':('luis','In Review','list_name','Completed'),
                '035':('fatima','In Review','list_name','Completed'),
                '045':('santiago','In Progress','assigned_to_email','leila.azizi@atlas.com'),
                '048':('chenwei','In Progress','assigned_to_email','yuki.tanaka@atlas.com'),
                '054':('jinsoo','In Progress','list_name','Backlog'),
                '058':('santiago','In Progress','list_name','Backlog'),
            }[code]
            for t in T.values():
                if _person(t['assigned_to_email'],person) and t['list_name']==source:
                    edit('project',t['task_id'],field,target)
        elif code in ('072','073','078'):
            person, dest = {'072':('nia','olga.petrova@atlas.com'),'073':('anaya','nia.johnson@atlas.com'),'078':('fatima','kofi.mensah@atlas.com')}[code]
            candidates = [t for t in T.values() if _person(t['assigned_to_email'],person) and t['list_name']!='Completed']
            first_due = min(_date(t['due_date']) for t in candidates)
            earliest = [t for t in candidates if _date(t['due_date'])==first_due]
            # Ties are equally urgent. A single one may be reassigned.
            actual = [k for k in T if k in after['project'] and T[k].get('assigned_to_email') != after['project'][k].get('assigned_to_email')]
            if len(actual)!=1 or actual[0] not in {t['task_id'] for t in earliest}: return False
            edit('project',actual[0],'assigned_to_email',dest)
        else: return False
    elif task_id.startswith('multi_domain/'):
        code = task_id.split('/')[1]
        if code == '020':
            m = _latest(M, lambda m: m['inbox/outbox']=='inbox' and _same_text(m['subject'],'Update on Supply Chain Enhancement Workshop') and m['sent_datetime'].startswith('2023-10-19'))
            event('Update on Supply Chain Enhancement Workshop',m['sender/recipient'].split('.')[0],datetime(2023,12,11,12),90)
        elif code == '044':
            recent = any(m['inbox/outbox']=='inbox' and _person(m['sender/recipient'],'yuki') and NOW-timedelta(days=2) <= _dt(m['sent_datetime']) < NOW for m in M.values())
            if not recent: event('Catch up with yuki','yuki',datetime(2023,12,1,15,30),30)
        elif code in ('051','056'):
            person = 'fatima' if code=='051' else 'yuki'
            recent = any(_person(e['participant_email'],person) and NOW-timedelta(days=10) <= _dt(e['event_start']) < NOW for e in E.values())
            if not recent: mail_send(person,'Catch up soon?',"We haven't caught up in a while - can you send some availability over next week?")
        elif code == '071':
            overdue = any(_person(t['assigned_to_email'],'kofi') and t['list_name']!='Completed' and _date(t['due_date'])<DAY for t in T.values())
            if overdue: mail_send('kofi','Overdue tasks','You have a few overdue tasks - can you update me on them?')
            else: mail_send('kofi','Good work this sprint','Nice work keeping on top of your tasks this sprint!')
        elif code in ('084','089'):
            person = 'olga' if code=='084' else 'carlos'
            overdue = any(_person(t['assigned_to_email'],person) and t['list_name']!='Completed' and _date(t['due_date'])<DAY for t in T.values())
            if overdue: event('Catch up on overdue tasks',person,_first_slot(E,tomorrow),30)
        elif code in ('096','109','120','121','201'):
            spec = {
                '096':('analytics.get_average_session_duration','2023-10-17','lt',41),
                '109':('analytics.engaged_users_count','2023-09-10','lt',1),
                '120':('analytics.get_average_session_duration','2023-11-27','gt',19),
                '121':('analytics.get_average_session_duration','2023-10-03','gt',41),
                '201':('analytics.total_visits_count','2023-09-18','gt',3),
            }[code]
            truth = _analytics_truth(trace,spec[0],_date(spec[1]),spec[2],spec[3])
            if truth is None: return False
            if code == '096' and truth:
                mail_send('jinsoo','Update on average session duration','I noticed average session duration was less than 41 - can you update me?')
            elif code == '109' and truth:
                event('Discuss engaged users','nadia',_first_slot(E,tomorrow),30)
            elif code in ('120','121') and truth:
                completed = {}
                for t in T.values():
                    if t['board']=='Front end' and t['list_name']=='Completed':
                        completed[t['assigned_to_email']] = completed.get(t['assigned_to_email'],0)+1
                maximum = max(completed.values())
                winners = {k.split('.')[0] for k,v in completed.items() if v==maximum}
                # A tie would permit any top contributor; this fixture has one.
                task('Improve average session duration',next(iter(winners)),{_date('2023-12-01'),_date('2023-12-08')})
            elif code == '201':
                if truth:
                    task('Improve total visits','kofi',{_date('2023-12-01'),_date('2023-12-08')})
                    event('Discuss total visits','kofi',_first_slot(E,tomorrow),30)
                else:
                    mail_send('kofi','New leads for you','total visits looks good, so there are new leads for you')
                    for c in C.values():
                        if _person(c['assigned_to_email'],'sofia'):
                            edit('crm',c['customer_id'],'assigned_to_email','kofi.mensah@atlas.com')
        else: return False
    else: return False

    if not _match_writes(calls,allowed):
        return False
    for area in ('calendar','crm','project'):
        if not _edit_ok(before[area],after[area],edits[area],deletes[area],created[area]):
            return False
    if deletes['email']:
        if not _edit_ok(before['email'],after['email'],deletes=deletes['email']):
            return False
    elif not _email_added_ok(before['email'],after['email'],email_actions):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode satisfies the requested action."""
    try:
        return 'PASS' if _check(task_id,pre,post,trace,answer) else 'FAIL'
    except Exception:
        return 'FAIL'
