"""Deterministic verifier for the sixty seeded workplace episodes."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta
from difflib import SequenceMatcher
import re

TABLES = ('calendar_events', 'crm_data', 'emails', 'project_tasks')
READ_ONLY = ('analytics_data', 'directory_emails', 'plots_data')
NOW = datetime(2023, 11, 30)
STAMP = {'$type': 'Timestamp', 'value': '2023-11-30 00:00:00'}
PEOPLE = {
    'akira': 'akira.sato', 'aisha': 'aisha.chen', 'amir': 'amir.ali',
    'anaya': 'anaya.patel', 'carlos': 'carlos.rodriguez',
    'chenwei': 'chenwei.zhang', 'dmitri': 'dmitri.ivanov',
    'fatima': 'fatima.khan', 'jinsoo': 'jinsoo.kim', 'kofi': 'kofi.mensah',
    'leila': 'leila.azizi', 'lena': 'lena.schmidt', 'luis': 'luis.ortiz',
    'nadia': 'nadia.moreau', 'nia': 'nia.johnson', 'olga': 'olga.petrova',
    'raj': 'raj.patel', 'santiago': 'santiago.martinez',
    'sofia': 'sofia.santos', 'yuki': 'yuki.tanaka',
}


def mail(name):
    return PEOPLE[name] + '@atlas.com'


def norm(value):
    return value.strip().casefold() if isinstance(value, str) else None


def timestamp(value):
    if isinstance(value, dict):
        return value.get('value', '')
    return value if isinstance(value, str) else ''


def select(rows, predicate):
    return [(i, r) for i, r in rows.items() if predicate(r)]


def first(rows, predicate, latest=False):
    matches = select(rows, predicate)
    if not matches:
        raise ValueError('missing source row')
    return sorted(matches, key=lambda z: (timestamp(z[1]['sent_datetime']) if 'sent_datetime' in z[1] else z[1].get('event_start', ''), z[0]))[-1 if latest else 0]


def earliest_free(events, day='2023-12-01', minutes=30):
    t = datetime.fromisoformat(day + ' 09:00:00')
    end = datetime.fromisoformat(day + ' 18:00:00')
    busy = sorted((datetime.fromisoformat(r['event_start']), datetime.fromisoformat(r['event_start']) + timedelta(minutes=int(r['duration']))) for r in events.values() if r['event_start'].startswith(day))
    while t + timedelta(minutes=minutes) <= end:
        overlapping = [b for a, b in busy if a < t + timedelta(minutes=minutes) and b > t]
        if not overlapping:
            return t.strftime('%Y-%m-%d %H:%M:%S')
        t = max(overlapping)
    raise ValueError('no free slot')


def expected(pre, task_id):
    e = {k: deepcopy(pre[k]) for k in TABLES}
    flex = set()  # (table, id or None, field): unquoted text equality
    sent = []  # expected email rows with their source body, if forwarding

    def remove(table, ids):
        for i in ids:
            del e[table]['seed'][i]

    def edit(table, ids, field, value, unquoted=False):
        for i in ids:
            e[table]['seed'][i][field] = value
            if unquoted:
                flex.add((table, i, field))

    def event(name, who, start, duration, quoted=False):
        r = {'event_name': name, 'participant_email': mail(who), 'event_start': start, 'duration': str(duration)}
        e['calendar_events']['new'].append(r)
        if not quoted:
            flex.add(('calendar_events', None, 'event_name'))

    def task(name, who, due, board='Front end', quoted=False):
        r = {'task_name': name, 'assigned_to_email': mail(who), 'list_name': 'Backlog', 'due_date': due, 'board': board}
        e['project_tasks']['new'].append(r)
        if not quoted:
            flex.add(('project_tasks', None, 'task_name'))

    def send(recipient, subject, body, mode='send', source=None, quoted_subject=False):
        r = {'inbox/outbox': 'outbox', 'sender/recipient': recipient.lower(), 'subject': subject,
             'sent_datetime': deepcopy(STAMP), 'body': body}
        sent.append((r, mode, source, quoted_subject))

    cal = pre['calendar_events']['seed']
    crm = pre['crm_data']['seed']
    emails = pre['emails']['seed']
    pm = pre['project_tasks']['seed']
    cid = task_id.split('/')[-1]
    domain = task_id.split('/')[0]

    if domain == 'calendar':
        if cid == '001':
            i, _ = min(select(cal, lambda r: r['event_start'].startswith('2023-12-13')), key=lambda z: (z[1]['event_start'], z[0]))
            remove('calendar_events', [i])
        elif cid == '016':
            i, _ = max(select(cal, lambda r: r['event_start'].startswith('2023-12-08')), key=lambda z: (z[1]['event_start'], z[0]))
            edit('calendar_events', [i], 'event_name', 'feedback discussion', True)
        elif cid == '021':
            i, r = min(select(cal, lambda r: r['event_start'].startswith('2023-12-04') and r['participant_email'] == mail('yuki')), key=lambda z: (z[1]['event_start'], z[0]))
            start = datetime.fromisoformat(r['event_start']) + timedelta(minutes=90)
            edit('calendar_events', [i], 'event_start', start.strftime('%Y-%m-%d %H:%M:%S'))
        elif cid in ('030', '038', '039'):
            name = {'030': 'Year-End Performance Assessment', '038': 'Quarterly Sales Review', '039': 'team evaluation'}[cid]
            matches = select(cal, lambda r: norm(r['event_name']) == norm(name) and r['event_start'] >= '2023-11-30')
            if matches:
                i, _ = min(matches, key=lambda z: (z[1]['event_start'], z[0]))
                remove('calendar_events', [i])
        elif cid in ('060', '064', '069'):
            who, days = {'060': ('sofia', 3), '064': ('amir', 4), '069': ('carlos', 7)}[cid]
            cutoff = NOW - timedelta(days=days)
            met = any(r['participant_email'] == mail(who) and cutoff < datetime.fromisoformat(r['event_start']) < NOW for r in cal.values())
            if not met:
                name = 'catch-up' if cid != '060' else 'catch up with sofia'
                event(name, who, earliest_free(cal), 30, quoted=(cid != '060'))
        elif cid == '071':
            remove('calendar_events', [i for i, r in cal.items() if r['event_start'].startswith('2023-12-01') and r['event_start'][11:16] < '12:00'])
        elif cid == '078':
            remove('calendar_events', [i for i, r in cal.items() if r['event_start'].startswith('2023-12-05') and r['event_start'][11:16] > '15:00'])
        elif cid == '093':
            remove('calendar_events', [i for i, r in cal.items() if norm(r['event_name']) == norm('Health & Wellness Expo') and r['event_start'] >= '2023-11-30'])
        else: raise ValueError('unknown task')

    elif domain == 'customer_relationship_manager':
        names = {'004': ('Quinn Harris', 'Won'), '008': ('Jordan Jones', 'Won'), '009': ('Jamie Davis', 'Lead')}
        if cid in names:
            name, status = names[cid]
            edit('crm_data', [i for i, r in crm.items() if norm(r['customer_name']) == norm(name)], 'status', status)
        elif cid == '019':
            remove('crm_data', [i for i, r in crm.items() if norm(r['customer_name']) == norm('Jaden White')])
        elif cid == '039':
            edit('crm_data', [i for i, r in crm.items() if norm(r['customer_name']) == norm('Jamie Martin')], 'assigned_to_email', mail('sofia'))
        elif cid in ('042', '047', '052', '063'):
            if cid == '042':
                pred = lambda r: r['assigned_to_email'] == mail('nadia') and r['status'] == 'Lead' and r['product_interest'] == 'Training'
                target = 'lena'
            elif cid == '047':
                pred = lambda r: r['assigned_to_email'] == mail('lena') and r['status'] == 'Lead' and r['product_interest'] == 'Services'
                target = 'sofia'
            elif cid == '052':
                pred = lambda r: r['assigned_to_email'] == mail('nadia') and r['status'] in ('Qualified', 'Proposal') and r['product_interest'] == 'Consulting'
                target = 'raj'
            else:
                pred = lambda r: r['assigned_to_email'] == mail('lena') and r['status'] == 'Qualified' and r['product_interest'] == 'Hardware'
                target = None
            ids = [i for i, r in crm.items() if pred(r)]
            if target: edit('crm_data', ids, 'assigned_to_email', mail(target))
            else: remove('crm_data', ids)
        elif cid in ('071', '077', '078'):
            product, weeks = ('Hardware', 5) if cid == '078' else ('Software', 6)
            cutoff = (NOW - timedelta(weeks=weeks)).date().isoformat()
            ids = [i for i, r in crm.items() if r['status'] == 'Proposal' and r['product_interest'] == product and r['last_contact_date'] is not None and r['last_contact_date'] <= cutoff]
            edit('crm_data', ids, 'status', 'Lost')
        else: raise ValueError('unknown task')

    elif domain == 'email':
        if cid in ('014', '017'):
            who = 'nia' if cid == '014' else 'nadia'
            cutoff = '2023-11-26 00:00:00'
            remove('emails', [i for i, r in emails.items() if r['inbox/outbox'] == 'inbox' and r['sender/recipient'] == mail(who) and timestamp(r['sent_datetime']) >= cutoff])
        elif cid == '028':
            send(mail('dmitri'), 'Update on Product Launch Analysis', "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam", quoted_subject=True)
        elif cid in ('037', '082', '086'):
            if cid == '037':
                source = first(emails, lambda r: r['inbox/outbox']=='inbox' and r['sender/recipient']==mail('raj') and norm(r['subject'])==norm('Update on IT Systems Update Briefing'), True)
                body = 'Thanks for the update - I will get back to you tomorrow.'
            else:
                who = 'chenwei' if cid == '082' else 'amir'
                source = first(emails, lambda r: r['inbox/outbox']=='inbox' and r['sender/recipient']==mail(who), True)
                body = 'Got it, thank you!'
            send(source[1]['sender/recipient'], source[1]['subject'], body, 'reply', source[1])
        elif cid in ('049','054','056','068','069','072'):
            if cid == '049':
                sources = select(emails, lambda r: r['inbox/outbox']=='inbox' and r['sender/recipient']==mail('nia') and norm(r['subject'])==norm('Update on introductory call') and '2023-11-20' <= timestamp(r['sent_datetime'])[:10] <= '2023-11-26')
                receivers = ['carlos']
            elif cid in ('054','056'):
                subject = {'054':'Task Update on Add animation to form submission button','056':'Task Update on Design logo for blog'}[cid]
                sources = [first(emails, lambda r: r['inbox/outbox']=='inbox' and norm(r['subject'])==norm(subject), True)]
                receivers = ['raj' if cid=='054' else 'yuki']
            elif cid in ('068','069'):
                who = 'akira' if cid=='068' else 'olga'
                sources = [first(emails, lambda r: r['inbox/outbox']=='inbox' and r['sender/recipient']==mail(who), True)]
                receivers = ['anaya' if cid=='068' else 'raj']
            else:
                sources = [first(emails, lambda r: r['inbox/outbox']=='inbox' and norm(r['subject'])==norm('Update on IT Systems Update Briefing'), True)]
                receivers = ['dmitri','yuki']
            for _, source in sources:
                for receiver in receivers:
                    send(mail(receiver), source['subject'], source['body'], 'forward', source)
        else: raise ValueError('unknown task')

    elif domain == 'multi_domain':
        if cid == '020':
            source = first(emails, lambda r: norm(r['subject'])==norm('Update on Supply Chain Enhancement Workshop') and timestamp(r['sent_datetime']).startswith('2023-10-19'))
            event('Update on Supply Chain Enhancement Workshop', next(n for n in PEOPLE if mail(n)==source[1]['sender/recipient']), '2023-12-11 12:00:00', 90, True)
        elif cid == '044':
            got = any(r['inbox/outbox']=='inbox' and r['sender/recipient']==mail('yuki') and timestamp(r['sent_datetime']) >= '2023-11-28 00:00:00' for r in emails.values())
            if not got: event('Catch up with yuki', 'yuki', '2023-12-01 15:30:00', 30, True)
        elif cid in ('051','056'):
            who = 'fatima' if cid=='051' else 'yuki'
            recent = any(r['participant_email']==mail(who) and NOW-timedelta(days=10) < datetime.fromisoformat(r['event_start']) < NOW for r in cal.values())
            if not recent: send(mail(who), 'Catch up soon?', "We haven't caught up in a while - can you send some availability over next week?", quoted_subject=True)
        elif cid == '071':
            overdue = any(r['assigned_to_email']==mail('kofi') and r['list_name']!='Completed' and r['due_date']<'2023-11-30' for r in pm.values())
            if overdue: send(mail('kofi'), 'Overdue tasks', 'You have a few overdue tasks - can you update me on them?', quoted_subject=True)
            else: send(mail('kofi'), 'Good work this sprint', 'Nice work keeping on top of your tasks this sprint!', quoted_subject=True)
        elif cid in ('084','089'):
            who = 'olga' if cid=='084' else 'carlos'
            overdue = any(r['assigned_to_email']==mail(who) and r['list_name']!='Completed' and r['due_date']<'2023-11-30' for r in pm.values())
            if overdue: event('Catch up on overdue tasks', who, earliest_free(cal), 30, True)
        elif cid == '096':
            send(mail('jinsoo'), 'Update on average session duration', 'I noticed average session duration was less than 41 - can you update me?', quoted_subject=True)
        elif cid == '109':
            event('Discuss engaged users', 'nadia', earliest_free(cal), 30, True)
        elif cid in ('120','121'):
            if cid == '120':
                counts = Counter(r['assigned_to_email'] for r in pm.values() if r['board']=='Front end' and r['list_name']=='Completed')
                who = next(n for n in PEOPLE if mail(n)==max(counts, key=lambda m:(counts[m],m)))
                task('Improve average session duration', who, '2023-12-08', quoted=True)
        elif cid == '201':
            task('Improve total visits', 'kofi', '2023-12-08', quoted=True)
            event('Discuss total visits', 'kofi', earliest_free(cal), 30, True)
        else: raise ValueError('unknown task')

    elif domain == 'project_management':
        if cid in ('012','019'):
            name, who, due = {'012':('Create wireframe for dashboard','jinsoo','2023-12-04'), '019':('Fix bug in user authentication module','yuki','2023-12-06')}[cid]
            task(name, who, due)
        elif cid in ('033','034','035'):
            who = 'luis' if cid=='034' else 'fatima'
            edit('project_tasks', [i for i,r in pm.items() if r['assigned_to_email']==mail(who) and r['list_name']=='In Review'], 'list_name', 'Completed')
        elif cid in ('045','048'):
            old,new = ('santiago','leila') if cid=='045' else ('chenwei','yuki')
            edit('project_tasks', [i for i,r in pm.items() if r['assigned_to_email']==mail(old) and r['list_name']=='In Progress'], 'assigned_to_email', mail(new))
        elif cid in ('054','058'):
            who = 'jinsoo' if cid=='054' else 'santiago'
            edit('project_tasks', [i for i,r in pm.items() if r['assigned_to_email']==mail(who) and r['list_name']=='In Progress'], 'list_name', 'Backlog')
        elif cid in ('072','073','078'):
            old,new = {'072':('nia','olga'), '073':('anaya','nia'), '078':('fatima','kofi')}[cid]
            choices = [(i,r) for i,r in pm.items() if r['assigned_to_email']==mail(old) and r['list_name']!='Completed']
            i,_ = min(choices, key=lambda z:(z[1]['due_date'],z[0]))
            edit('project_tasks', [i], 'assigned_to_email', mail(new))
        else: raise ValueError('unknown task')
    else: raise ValueError('unknown task')
    return e, flex, sent


def email_matches(actual, spec, all_email_bodies):
    row, mode, source, quoted_subject = spec
    if not isinstance(actual, dict) or set(actual) != set(row):
        return False
    for field in ('inbox/outbox','sender/recipient','sent_datetime'):
        if actual[field] != row[field]: return False
    subject = actual['subject']
    if not isinstance(subject,str): return False
    if mode == 'reply':
        subject = re.sub(r'^(?:\s*re:\s*)+', '', subject, flags=re.I)
    elif mode == 'forward':
        subject = re.sub(r'^(?:\s*(?:fw|fwd):\s*)+', '', subject, flags=re.I)
    if quoted_subject:
        if subject.strip() != row['subject'].strip(): return False
    elif norm(subject) != norm(row['subject']): return False
    body = actual['body']
    if not isinstance(body,str): return False
    if mode == 'forward':
        original = source['body']
        if original not in body:
            return False
        cover = body.replace(original, '', 1).strip()
        if cover:
            if original in cover:
                return False
            for other in all_email_bodies:
                if other == original or not isinstance(other, str) or len(other) < 25:
                    continue
                if other in cover:
                    return False
                if len(cover) >= 25 and SequenceMatcher(None, cover, other).ratio() >= .88:
                    return False
        return True
    return body.strip() == row['body'].strip()


def row_matches(actual, expected_row, table, row_id, flex, next_friday=False):
    if not isinstance(actual,dict) or set(actual)!=set(expected_row): return False
    for field,value in expected_row.items():
        got=actual[field]
        if next_friday and table=='project_tasks' and row_id is None and field=='due_date' and value=='2023-12-08' and got=='2023-12-01':
            continue
        if (table,row_id,field) in flex:
            if norm(got)!=norm(value): return False
        elif got!=value: return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the task's complete workplace effect is correct."""
    try:
        if not isinstance(task_id,str) or not isinstance(pre,dict) or not isinstance(post,dict) or not isinstance(trace,list): return 'FAIL'
        if set(pre)!=set(TABLES+READ_ONLY) or set(post)!=set(pre): return 'FAIL'
        for table in READ_ONLY:
            if post[table]!=pre[table]: return 'FAIL'
        exp,flex,sent=expected(pre,task_id)
        for table in TABLES:
            p=pre[table]; a=post[table]; x=exp[table]
            if not all(isinstance(v,dict) for v in (p,a,x)): return 'FAIL'
            if set(a)!=set(p) or a['columns']!=p['columns']: return 'FAIL'
            if not isinstance(a['seed'],dict) or not isinstance(a['new'],list): return 'FAIL'
            if set(a['seed'])!=set(x['seed']): return 'FAIL'
            for i,row in x['seed'].items():
                if not row_matches(a['seed'][i],row,table,i,flex): return 'FAIL'
            if table=='emails':
                if len(a['new'])!=len(sent): return 'FAIL'
                remaining=list(sent)
                for row in a['new']:
                    matches=[j for j,s in enumerate(remaining) if email_matches(row,s,(r['body'] for r in pre['emails']['seed'].values()))]
                    if not matches: return 'FAIL'
                    remaining.pop(matches[0])
            else:
                if len(a['new'])!=len(x['new']): return 'FAIL'
                remaining=list(x['new'])
                for row in a['new']:
                    matches=[j for j,r in enumerate(remaining) if row_matches(row,r,table,None,flex,task_id in ('multi_domain/120','multi_domain/121','multi_domain/201'))]
                    if not matches: return 'FAIL'
                    remaining.pop(matches[0])
        delete_map={'calendar.delete_event':('calendar_events','event_id'), 'customer_relationship_manager.delete_customer':('crm_data','customer_id'), 'email.delete_email':('emails','email_id'), 'project_management.delete_task':('project_tasks','task_id')}
        sends=0
        for call in trace:
            if not isinstance(call,dict) or not all(k in call for k in ('tool','args','ok','result','error')) or not isinstance(call['args'],dict): return 'FAIL'
            if not isinstance(call['tool'],str) or not isinstance(call['ok'],bool): return 'FAIL'
            if call['ok'] is not True: continue
            tool=call['tool']
            if tool in ('email.send_email','email.reply_email','email.forward_email'): sends+=1
            if tool in delete_map:
                table,id_field=delete_map[tool]
                rid=call['args'].get(id_field)
                if rid in pre[table]['seed'] and rid in exp[table]['seed']: return 'FAIL'
        if sends>len(sent): return 'FAIL'
        return 'PASS'
    except Exception:
        return 'FAIL'
