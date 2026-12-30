"""Deterministic verifier for the sixty workplace tasks."""
from __future__ import annotations

from datetime import datetime, timedelta
from collections import Counter
import re

NOW = datetime(2023, 11, 30)
ANALYTICS_SEED = {'rows': 1000, 'sha256': '05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb'}
TABLES = ('calendar_events', 'crm_data', 'emails', 'project_tasks')
SUPPORTED = {
    'calendar': '001 016 021 030 038 039 060 064 069 071 078 093',
    'customer_relationship_manager': '004 008 009 019 039 042 047 052 063 071 077 078',
    'email': '014 017 028 037 049 054 056 068 069 072 082 086',
    'multi_domain': '020 044 051 056 071 084 089 096 109 120 121 201',
    'project_management': '012 019 033 034 035 045 048 054 058 072 073 078',
}
IDS = {'calendar_events': 'event_id', 'crm_data': 'customer_id', 'emails': 'email_id', 'project_tasks': 'task_id'}
ADDR = {
    'sofia': 'sofia.santos@atlas.com', 'amir': 'amir.ali@atlas.com',
    'carlos': 'carlos.rodriguez@atlas.com', 'yuki': 'yuki.tanaka@atlas.com',
    'chenwei': 'chenwei.zhang@atlas.com', 'raj': 'raj.patel@atlas.com',
    'nadia': 'nadia.moreau@atlas.com', 'lena': 'lena.schmidt@atlas.com',
    'kofi': 'kofi.mensah@atlas.com', 'fatima': 'fatima.khan@atlas.com',
    'olga': 'olga.petrova@atlas.com', 'dmitri': 'dmitri.ivanov@atlas.com',
    'anaya': 'anaya.patel@atlas.com', 'nia': 'nia.johnson@atlas.com',
    'jinsoo': 'jinsoo.kim@atlas.com', 'santiago': 'santiago.martinez@atlas.com',
    'luis': 'luis.ortiz@atlas.com', 'leila': 'leila.azizi@atlas.com',
    'akira': 'akira.sato@atlas.com',
}
WRITE_TO_TABLE = {
    'calendar.create_event': 'calendar_events', 'calendar.update_event': 'calendar_events', 'calendar.delete_event': 'calendar_events',
    'customer_relationship_manager.add_customer': 'crm_data', 'customer_relationship_manager.update_customer': 'crm_data', 'customer_relationship_manager.delete_customer': 'crm_data',
    'email.send_email': 'emails', 'email.reply_email': 'emails', 'email.forward_email': 'emails', 'email.delete_email': 'emails',
    'project_management.create_task': 'project_tasks', 'project_management.update_task': 'project_tasks', 'project_management.delete_task': 'project_tasks',
    'analytics.create_plot': 'plots_data',
}
CREATE = {'calendar.create_event', 'customer_relationship_manager.add_customer', 'email.send_email', 'email.reply_email', 'email.forward_email', 'project_management.create_task'}
DELETE = {'calendar.delete_event', 'customer_relationship_manager.delete_customer', 'email.delete_email', 'project_management.delete_task'}
UPDATE = {'calendar.update_event', 'customer_relationship_manager.update_customer', 'project_management.update_task'}


def dt(x):
    if isinstance(x, dict):
        x = x.get('value')
    return datetime.fromisoformat(x)


def norm(x):
    return x.strip() if isinstance(x, str) else x


def email(x):
    return str(x).strip().lower()


def rows(state, table):
    obj = state[table]
    seed = obj['seed']
    new = obj['new']
    if not isinstance(seed, dict) or not isinstance(new, list):
        raise ValueError('invalid table')
    return seed, new


def same_except(a, b, allowed):
    return set(a) == set(b) and all(a[k] == b[k] for k in a if k not in allowed)


def first_free(events, day, minutes=30):
    start = datetime.fromisoformat(day + ' 09:00:00')
    end = datetime.fromisoformat(day + ' 18:00:00')
    for e in sorted(events, key=lambda x: x['event_start']):
        s = dt(e['event_start'])
        f = s + timedelta(minutes=int(e['duration']))
        if f <= start or s >= end:
            continue
        if start + timedelta(minutes=minutes) <= s:
            break
        if f > start:
            start = f
    if start + timedelta(minutes=minutes) > end:
        raise ValueError('no free slot')
    return start


def latest_email(emails, pred):
    return max((e for e in emails if pred(e)), key=lambda e: dt(e['sent_datetime']))


def base_plan(task, pre):
    """Return target seed changes and new row requirements."""
    seeds = {t: rows(pre, t)[0] for t in TABLES}
    events = list(seeds['calendar_events'].values())
    crm = list(seeds['crm_data'].values())
    mails = list(seeds['emails'].values())
    tasks = list(seeds['project_tasks'].values())
    changes = {t: {} for t in TABLES}  # id -> None for delete, otherwise {field: value}
    created = {t: [] for t in TABLES}

    def change(table, selection, field=None, value=None):
        for r in selection:
            changes[table][r[IDS[table]]] = None if field is None else {field: value}

    def add_event(name, person, when, duration):
        created['calendar_events'].append({'event_name': name, 'participant_email': ADDR.get(person, person), 'event_start': when, 'duration': duration})

    def add_task(name, person, due):
        created['project_tasks'].append({'task_name': name, 'assigned_to_email': ADDR.get(person, person), 'list_name': 'Backlog', 'due_date': due, 'board': 'Front end'})

    def add_mail(person, subject, body):
        created['emails'].append({'recipient': ADDR.get(person, person), 'subject': subject, 'body': body, 'source': None})

    def forward(source, person):
        created['emails'].append({'recipient': ADDR.get(person, person), 'source': source})

    if task == 'calendar/001':
        a = [e for e in events if e['event_start'].startswith('2023-12-13')]
        change('calendar_events', [min(a, key=lambda e: e['event_start'])])
    elif task == 'calendar/016':
        a = [e for e in events if e['event_start'].startswith('2023-12-08')]
        change('calendar_events', [max(a, key=lambda e: e['event_start'])], 'event_name', 'feedback discussion')
    elif task == 'calendar/021':
        a = [e for e in events if e['event_start'].startswith('2023-12-04') and email(e['participant_email']) == ADDR['yuki']]
        e = min(a, key=lambda e: e['event_start'])
        change('calendar_events', [e], 'event_start', (dt(e['event_start']) + timedelta(minutes=90)).strftime('%Y-%m-%d %H:%M:%S'))
    elif task in ('calendar/030', 'calendar/038', 'calendar/039'):
        name = {'calendar/030': 'Year-End Performance Assessment', 'calendar/038': 'Quarterly Sales Review', 'calendar/039': 'team evaluation'}[task]
        a = [e for e in events if norm(e['event_name']).casefold() == name.casefold() and dt(e['event_start']) >= NOW]
        change('calendar_events', [min(a, key=lambda e: e['event_start'])])
    elif task in ('calendar/060', 'calendar/064', 'calendar/069'):
        person, days = {'calendar/060': ('sofia', 3), 'calendar/064': ('amir', 4), 'calendar/069': ('carlos', 7)}[task]
        met = any(email(e['participant_email']) == ADDR[person] and NOW - timedelta(days=days) <= dt(e['event_start']) < NOW for e in events)
        if not met:
            add_event('catch-up' if task != 'calendar/060' else None, person, first_free(events, '2023-12-01').strftime('%Y-%m-%d %H:%M:%S'), 30)
    elif task == 'calendar/071':
        change('calendar_events', [e for e in events if e['event_start'].startswith('2023-12-01') and dt(e['event_start']).hour < 12])
    elif task == 'calendar/078':
        change('calendar_events', [e for e in events if e['event_start'].startswith('2023-12-05') and dt(e['event_start']).hour >= 15])
    elif task == 'calendar/093':
        change('calendar_events', [e for e in events if norm(e['event_name']).casefold() == 'health & wellness expo' and dt(e['event_start']) >= NOW])

    elif task.startswith('customer_relationship_manager/'):
        num = task.split('/')[1]
        if num in ('004', '008', '009', '019', '039'):
            name = {'004':'Quinn Harris','008':'Jordan Jones','009':'Jamie Davis','019':'Jaden White','039':'Jamie Martin'}[num]
            a = [r for r in crm if r['customer_name'] == name]
            if num == '019': change('crm_data', a)
            elif num == '039': change('crm_data', a, 'assigned_to_email', ADDR['sofia'])
            else: change('crm_data', a, 'status', 'Lead' if num == '009' else 'Won')
        elif num == '042':
            a = [r for r in crm if email(r['assigned_to_email']) == ADDR['nadia'] and norm(r['product_interest']).casefold() == 'training' and norm(r['status']).casefold() == 'lead']
            change('crm_data', a, 'assigned_to_email', ADDR['lena'])
        elif num == '047':
            a = [r for r in crm if email(r['assigned_to_email']) == ADDR['lena'] and norm(r['product_interest']).casefold() == 'services' and norm(r['status']).casefold() == 'lead']
            change('crm_data', a, 'assigned_to_email', ADDR['sofia'])
        elif num == '052':
            a = [r for r in crm if email(r['assigned_to_email']) == ADDR['nadia'] and norm(r['product_interest']).casefold() == 'consulting' and norm(r['status']).casefold() in ('qualified','proposal')]
            change('crm_data', a, 'assigned_to_email', ADDR['raj'])
        elif num == '063':
            a = [r for r in crm if email(r['assigned_to_email']) == ADDR['lena'] and norm(r['product_interest']).casefold() == 'hardware' and norm(r['status']).casefold() == 'qualified']
            change('crm_data', a)
        elif num in ('071','077','078'):
            product, weeks = ('Hardware',5) if num == '078' else ('Software',6)
            cutoff = (NOW - timedelta(weeks=weeks)).date().isoformat()
            a = [r for r in crm if r['status'] == 'Proposal' and r['product_interest'] == product and r['last_contact_date'] <= cutoff]
            change('crm_data', a, 'status', 'Lost')

    elif task.startswith('email/'):
        num = task.split('/')[1]
        if num in ('014','017'):
            who = 'nia' if num == '014' else 'nadia'
            a = [e for e in mails if e['inbox/outbox'] == 'inbox' and email(e['sender/recipient']) == ADDR[who] and NOW - timedelta(days=4) <= dt(e['sent_datetime']) < NOW]
            change('emails', a)
        elif num == '028':
            add_mail('dmitri', 'Update on Product Launch Analysis', "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        elif num == '037':
            source = latest_email(mails, lambda e: e['inbox/outbox'] == 'inbox' and email(e['sender/recipient']) == ADDR['raj'] and norm(e['subject']) == 'Update on IT Systems Update Briefing')
            add_mail('raj', source['subject'], 'Thanks for the update - I will get back to you tomorrow.')
        elif num == '049':
            a = [e for e in mails if e['inbox/outbox'] == 'inbox' and email(e['sender/recipient']) == ADDR['nia'] and norm(e['subject']) == 'Update on introductory call' and '2023-11-20' <= e['sent_datetime'][:10] <= '2023-11-26']
            for e in a: forward(e, 'carlos')
        elif num in ('054','056','068','069','072'):
            if num == '054': source = latest_email(mails, lambda e: e['inbox/outbox'] == 'inbox' and norm(e['subject']) == 'Task Update on Add animation to form submission button')
            elif num == '056': source = latest_email(mails, lambda e: e['inbox/outbox'] == 'inbox' and norm(e['subject']) == 'Task Update on Design logo for blog')
            elif num == '068': source = latest_email(mails, lambda e: e['inbox/outbox'] == 'inbox' and email(e['sender/recipient']) == ADDR['akira'])
            elif num == '069': source = latest_email(mails, lambda e: e['inbox/outbox'] == 'inbox' and email(e['sender/recipient']) == ADDR['olga'])
            else: source = latest_email(mails, lambda e: e['inbox/outbox'] == 'inbox' and norm(e['subject']) == 'Update on IT Systems Update Briefing')
            for person in {'054':['raj'],'056':['yuki'],'068':['anaya'],'069':['raj'],'072':['dmitri','yuki']}[num]: forward(source, person)
        elif num in ('082','086'):
            who = 'chenwei' if num == '082' else 'amir'
            source = latest_email(mails, lambda e: e['inbox/outbox'] == 'inbox' and email(e['sender/recipient']) == ADDR[who])
            add_mail(who, source['subject'], 'Got it, thank you!')

    elif task.startswith('multi_domain/'):
        num = task.split('/')[1]
        if num == '020':
            source = next(e for e in mails if e['inbox/outbox'] == 'inbox' and e['sent_datetime'].startswith('2023-10-19') and norm(e['subject']) == 'Update on Supply Chain Enhancement Workshop')
            add_event('Update on Supply Chain Enhancement Workshop', source['sender/recipient'], '2023-12-11 12:00:00', 90)
        elif num == '044':
            heard = any(e['inbox/outbox'] == 'inbox' and email(e['sender/recipient']) == ADDR['yuki'] and NOW - timedelta(days=2) <= dt(e['sent_datetime']) < NOW for e in mails)
            if not heard: add_event('Catch up with yuki','yuki','2023-12-01 15:30:00',30)
        elif num in ('051','056'):
            who = 'fatima' if num == '051' else 'yuki'
            met = any(email(e['participant_email']) == ADDR[who] and NOW - timedelta(days=10) <= dt(e['event_start']) < NOW for e in events)
            if not met: add_mail(who, 'Catch up soon?', "We haven't caught up in a while - can you send some availability over next week?")
        elif num in ('071','084','089'):
            who = {'071':'kofi','084':'olga','089':'carlos'}[num]
            overdue = any(email(t['assigned_to_email']) == ADDR[who] and t['list_name'] != 'Completed' and t['due_date'] < '2023-11-30' for t in tasks)
            if num == '071':
                if overdue: add_mail(who,'Overdue tasks','You have a few overdue tasks - can you update me on them?')
                else: add_mail(who,'Good work this sprint','Nice work keeping on top of your tasks this sprint!')
            elif overdue: add_event('Catch up on overdue tasks',who,first_free(events,'2023-12-01').strftime('%Y-%m-%d %H:%M:%S'),30)
        elif num == '096':
            add_mail('jinsoo','Update on average session duration','I noticed average session duration was less than 41 - can you update me?')
        elif num == '109':
            add_event('Discuss engaged users','nadia',first_free(events,'2023-12-01').strftime('%Y-%m-%d %H:%M:%S'),30)
        elif num in ('120','121'):
            completed = Counter(email(t['assigned_to_email']) for t in tasks if t['board'] == 'Front end' and t['list_name'] == 'Completed')
            assignee = max(completed, key=completed.get)
            add_task('Improve average session duration',assignee,'2023-12-08')
        elif num == '201':
            add_task('Improve total visits','kofi','2023-12-08')
            add_event('Discuss total visits','kofi',first_free(events,'2023-12-01').strftime('%Y-%m-%d %H:%M:%S'),30)

    elif task.startswith('project_management/'):
        num = task.split('/')[1]
        if num in ('012','019'):
            name,who,due = {'012':('Create wireframe for dashboard','jinsoo','2023-12-04'),'019':('Fix bug in user authentication module','yuki','2023-12-06')}[num]
            add_task(name,who,due)
        elif num in ('033','034','035'):
            who = 'luis' if num == '034' else 'fatima'
            change('project_tasks',[t for t in tasks if email(t['assigned_to_email']) == ADDR[who] and t['list_name'] == 'In Review'],'list_name','Completed')
        elif num in ('045','048'):
            who,to = ('santiago','leila') if num == '045' else ('chenwei','yuki')
            change('project_tasks',[t for t in tasks if email(t['assigned_to_email']) == ADDR[who] and t['list_name'] == 'In Progress'],'assigned_to_email',ADDR[to])
        elif num in ('054','058'):
            who = 'jinsoo' if num == '054' else 'santiago'
            change('project_tasks',[t for t in tasks if email(t['assigned_to_email']) == ADDR[who] and t['list_name'] == 'In Progress'],'list_name','Backlog')
        elif num in ('072','073','078'):
            who,to = {'072':('nia','olga'),'073':('anaya','nia'),'078':('fatima','kofi')}[num]
            a = [t for t in tasks if email(t['assigned_to_email']) == ADDR[who] and t['list_name'] != 'Completed']
            change('project_tasks',[min(a,key=lambda t:(t['due_date'],t['task_id']))],'assigned_to_email',ADDR[to])
    else:
        raise ValueError('unknown task')
    return changes, created

def match_new(table, actual, spec):
    if not isinstance(actual, dict):
        return False
    if table == 'calendar_events':
        name_ok = bool(norm(actual.get('event_name'))) if spec['event_name'] is None else norm(actual.get('event_name')) == spec['event_name']
        try:
            start = dt(actual.get('event_start'))
            expected = dt(spec['event_start'])
            duration = int(actual.get('duration'))
        except Exception:
            return False
        return (name_ok and email(actual.get('participant_email')) == email(spec['participant_email'])
                and actual.get('event_start') == spec['event_start'] and start == expected and duration == spec['duration']
                and start.hour >= 9 and start + timedelta(minutes=duration) <= start.replace(hour=18,minute=0,second=0))
    if table == 'project_tasks':
        return (norm(actual.get('task_name')) == spec['task_name'] and
                email(actual.get('assigned_to_email')) == email(spec['assigned_to_email']) and
                norm(actual.get('list_name')) == spec['list_name'] and
                norm(actual.get('board')) == spec['board'] and
                actual.get('due_date') == spec['due_date'])
    if table == 'emails':
        if actual.get('inbox/outbox') != 'outbox' or email(actual.get('sender/recipient')) != email(spec['recipient']):
            return False
        if 'sent_datetime' not in actual:
            return False
        try:
            if dt(actual['sent_datetime']).date() != NOW.date():
                return False
        except Exception:
            return False
        subject, body = norm(actual.get('subject')), norm(actual.get('body'))
        source = spec.get('source')
        if source is None:
            return subject == spec['subject'] and body == spec['body']
        if not (isinstance(subject,str) and re.match(r'^(fw|fwd):\s*',subject,re.I) is not None
                and re.sub(r'^(fw|fwd):\s*','',subject,flags=re.I) == norm(source['subject'])
                and isinstance(body,str) and body.endswith(source['body'])):
            return False
        prefix = body[:-len(source['body'])]
        return len(prefix) <= 200 and not any(line.lstrip().startswith('>') for line in prefix.splitlines())
    return False


def match_create_call(tool, args, table, spec, pre):
    if not isinstance(args, dict):
        return False
    if table == 'calendar_events':
        if tool != 'calendar.create_event': return False
        return match_new(table, args, spec)
    if table == 'project_tasks':
        if tool != 'project_management.create_task': return False
        return match_new(table, args, spec)
    if table == 'emails':
        if tool == 'email.forward_email':
            source = spec.get('source')
            return source is not None and args.get('email_id') == source['email_id'] and email(args.get('recipient')) == email(spec['recipient'])
        if tool == 'email.reply_email':
            source = pre['emails']['seed'].get(args.get('email_id'))
            return (spec.get('source') is None and isinstance(source,dict) and
                    email(source.get('sender/recipient')) == email(spec['recipient']) and
                    norm(source.get('subject')) == spec['subject'] and norm(args.get('body')) == spec['body'])
        if tool == 'email.send_email':
            fake = {'inbox/outbox':'outbox', 'sender/recipient':args.get('recipient'),
                    'sent_datetime':'2023-11-30 00:00:00', 'subject':args.get('subject'), 'body':args.get('body')}
            return match_new('emails',fake,spec)
    return False


def _verify(task_id, pre, post, trace, answer):
    if not isinstance(task_id,str) or not isinstance(pre,dict) or not isinstance(post,dict) or not isinstance(trace,list):
        return 'FAIL'
    domain, sep, number = task_id.partition('/')
    if not sep or number not in SUPPORTED.get(domain,'').split(): return 'FAIL'
    if task_id in {'multi_domain/096','multi_domain/109','multi_domain/120','multi_domain/121','multi_domain/201'} and pre.get('analytics_data') != ANALYTICS_SEED:
        return 'FAIL'
    changes, created = base_plan(task_id,pre)
    if set(pre) != set(post): return 'FAIL'
    for name in pre:
        if name not in TABLES and pre[name] != post[name]: return 'FAIL'
    for table in TABLES:
        before, old_new = rows(pre,table)
        after, all_new = rows(post,table)
        if pre[table].get('columns') != post[table].get('columns'): return 'FAIL'
        if len(all_new) != len(old_new) + len(created[table]) or all_new[:len(old_new)] != old_new:
            return 'FAIL'
        if set(after) != set(before) - {i for i,c in changes[table].items() if c is None}:
            return 'FAIL'
        for ident, old in before.items():
            change = changes[table].get(ident, 'unchanged')
            if change is None: continue
            new = after[ident]
            if change == 'unchanged':
                if old != new: return 'FAIL'
            else:
                if not same_except(old,new,set(change)): return 'FAIL'
                for field, value in change.items():
                    actual = new.get(field)
                    if field.endswith('_email'):
                        if email(actual) != email(value): return 'FAIL'
                    elif field in ('event_name','task_name'):
                        if norm(actual) != value: return 'FAIL'
                    elif field == 'event_start':
                        if dt(actual) != dt(value): return 'FAIL'
                    else:
                        if actual != value: return 'FAIL'
        pending = list(created[table])
        for row in all_new[len(old_new):]:
            ix = next((i for i,s in enumerate(pending) if match_new(table,row,s)),None)
            if ix is None: return 'FAIL'
            pending.pop(ix)
        if pending: return 'FAIL'

    # Trace records are needed to reject temporary unrelated writes and unaudited
    # final-state fabrications. Harmless no-op updates are allowed.
    seen_changes = {t:set() for t in TABLES}
    last_update = {t:{} for t in TABLES}
    seen_create = {t:[False]*len(created[t]) for t in TABLES}
    for call in trace:
        if not isinstance(call,dict) or not isinstance(call.get('tool'),str): return 'FAIL'
        if not call.get('ok'): continue
        tool = call['tool']
        args = call.get('args')
        if tool not in WRITE_TO_TABLE:
            if tool not in {'analytics.engaged_users_count','analytics.get_average_session_duration','analytics.get_visitor_information_by_id','analytics.total_visits_count','analytics.traffic_source_count','calendar.get_event_information_by_id','calendar.search_events','company_directory.find_email_address','customer_relationship_manager.search_customers','email.get_email_information_by_id','email.search_emails','project_management.get_task_information_by_id','project_management.search_tasks'}:
                return 'FAIL'
            continue
        if not isinstance(args,dict): return 'FAIL'
        if tool == 'analytics.create_plot': return 'FAIL'
        table = WRITE_TO_TABLE[tool]
        if tool in UPDATE:
            ident = args.get(IDS[table]);field = args.get('field'); val = args.get('new_value')
            original = pre[table]['seed'].get(ident)
            if not isinstance(original,dict) or field not in original: return 'FAIL'
            target = changes[table].get(ident)
            if isinstance(target,dict) and field in target:
                seen_changes[table].add(ident)
                last_update[table][ident] = val
            elif val != original[field] and not (field.endswith('_email') and email(val) == email(original[field])):
                return 'FAIL'
        elif tool in DELETE:
            ident = args.get(IDS[table])
            if changes[table].get(ident,'absent') is not None: return 'FAIL'
            seen_changes[table].add(ident)
        elif tool in CREATE:
            ix = next((i for i,s in enumerate(created[table]) if not seen_create[table][i] and match_create_call(tool,args,table,s,pre)),None)
            if ix is None: return 'FAIL'
            seen_create[table][ix] = True
    for table in TABLES:
        if any(not done for done in seen_create[table]): return 'FAIL'
        if any(ident not in seen_changes[table] for ident in changes[table]): return 'FAIL'
        for ident, value in last_update[table].items():
            field, expected = next(iter(changes[table][ident].items()))
            if field.endswith('_email'):
                if email(value) != email(expected): return 'FAIL'
            elif field in ('event_name','task_name'):
                if norm(value) != expected: return 'FAIL'
            elif value != expected:
                return 'FAIL'
    return 'PASS'


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS only when the requested outcome and write history are valid."""
    try:
        return _verify(task_id, pre, post, trace, answer)
    except Exception:
        return 'FAIL'
