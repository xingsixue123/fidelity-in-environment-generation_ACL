"""Deterministic verifier for the workplace tool-use tasks."""
from __future__ import annotations

from datetime import datetime, timedelta
import re

TABLES = ('calendar_events', 'crm_data', 'emails', 'project_tasks')
IDS = {'calendar_events': 'event_id', 'crm_data': 'customer_id', 'emails': 'email_id', 'project_tasks': 'task_id'}
TODAY = datetime(2023, 11, 30)
EMAILS = {
    'akira': 'akira.sato@atlas.com', 'amir': 'amir.ali@atlas.com',
    'anaya': 'anaya.patel@atlas.com', 'carlos': 'carlos.rodriguez@atlas.com',
    'chenwei': 'chenwei.zhang@atlas.com', 'dmitri': 'dmitri.ivanov@atlas.com',
    'fatima': 'fatima.khan@atlas.com', 'jinsoo': 'jinsoo.kim@atlas.com',
    'kofi': 'kofi.mensah@atlas.com', 'leila': 'leila.azizi@atlas.com',
    'lena': 'lena.schmidt@atlas.com', 'luis': 'luis.ortiz@atlas.com',
    'nadia': 'nadia.moreau@atlas.com', 'nia': 'nia.johnson@atlas.com',
    'olga': 'olga.petrova@atlas.com', 'raj': 'raj.patel@atlas.com',
    'santiago': 'santiago.martinez@atlas.com', 'sofia': 'sofia.santos@atlas.com',
    'yuki': 'yuki.tanaka@atlas.com',
}


def norm(value):
    return re.sub(r'\s+', ' ', value.strip()).casefold() if isinstance(value, str) else value


def dt(value):
    return datetime.fromisoformat(value)


def table(state, name):
    data = state[name]
    key = IDS[name]
    if not isinstance(data, dict) or not isinstance(data.get('columns'), list) or key not in data['columns'] or not isinstance(data.get('seed'), dict) or not isinstance(data.get('new'), list):
        raise ValueError('bad table')
    if any(not isinstance(column, str) for column in data['columns']) or len(set(data['columns'])) != len(data['columns']):
        raise ValueError('bad columns')
    if any(not isinstance(row, dict) for row in data['new']):
        raise ValueError('bad new row')
    result = {}
    entries = list(data['seed'].items())
    entries += [(row.get(key), row) for row in data['new']]
    for ident, row in entries:
        if not isinstance(ident, str) or not isinstance(row, dict) or ident in result or row.get(key) != ident:
            raise ValueError('bad row')
        if not set(data['columns']) <= set(row):
            raise ValueError('missing columns')
        result[ident] = row
    return result


def selected(rows, predicate):
    return {k for k, v in rows.items() if predicate(v)}


def same_except(before, after, updates):
    if set(before) != set(after):
        return False
    return all((norm(after[k]) == norm(value) if k in updates else after[k] == before[k]) for k, value in updates.items()) and all(after[k] == before[k] for k in before if k not in updates)


def check_delta(pre, post, expected, creations=(), email_mode=False):
    """expected: table -> id -> None for delete, or field/value map for update."""
    if set(pre) != set(post):
        return False
    for name in pre:
        if name not in TABLES and pre[name] != post[name]:
            return False
    for name in TABLES:
        if {k:v for k,v in pre[name].items() if k not in ('seed','new')} != {k:v for k,v in post[name].items() if k not in ('seed','new')}:
            return False
        before, after = table(pre, name), table(post, name)
        desired = expected.get(name, {})
        if not set(desired) <= set(before):
            return False
        for ident, row in before.items():
            want = desired.get(ident, {})
            if want is None:
                if ident in after:
                    return False
            elif ident not in after or not same_except(row, after[ident], want):
                return False
        new = [row for ident, row in after.items() if ident not in before]
        if name == 'emails' and email_mode:
            # Email action tools are authoritative for delivery. Their generated
            # outbox rows, when present, may include implementation-specific text.
            if len(new) > len(creations) or any(norm(row.get('inbox/outbox')) != 'outbox' for row in new):
                return False
            available = list(creations)
            for row in new:
                match = None
                for operation in available:
                    kind, source_id, recipient, subject, body = operation
                    address = before[source_id]['sender/recipient'] if kind == 'reply' else recipient
                    if norm(row.get('sender/recipient')) != norm(address):
                        continue
                    if kind == 'send' and (norm(row.get('subject')) != norm(subject) or norm(row.get('body')) != norm(body)):
                        continue
                    if kind == 'reply' and norm(body) not in norm(row.get('body', '')):
                        continue
                    if kind == 'forward' and norm(subject) not in norm(row.get('subject', '')):
                        continue
                    match = operation
                    break
                if match is None:
                    return False
                available.remove(match)
        elif name == 'calendar_events' or name == 'project_tasks':
            specs = creations if (name == 'calendar_events' and creations and 'event_name' in creations[0]) or (name == 'project_tasks' and creations and 'task_name' in creations[0]) else ()
            if len(new) != len(specs):
                return False
            remaining = list(new)
            for spec in specs:
                match = next((row for row in remaining if all(norm(row.get(k)) == norm(v) for k, v in spec.items())), None)
                if match is None:
                    return False
                remaining.remove(match)
        elif new:
            return False
    return True


def successful_mutations(trace):
    writes = []
    for call in trace:
        if not isinstance(call, dict) or not isinstance(call.get('tool'), str) or not isinstance(call.get('args'), dict) or not isinstance(call.get('ok'), bool):
            raise ValueError('bad trace')
        if call['ok'] and call['tool'].split('.')[-1] in ('create_event', 'delete_event', 'update_event', 'add_customer', 'delete_customer', 'update_customer', 'delete_email', 'forward_email', 'reply_email', 'send_email', 'create_task', 'delete_task', 'update_task', 'create_plot'):
            writes.append(call)
    return writes


def email_ops_ok(trace, expected):
    """Each expected action is (kind, original_id, recipient, subject, body)."""
    calls = [c for c in successful_mutations(trace) if c['tool'].startswith('email.')]
    if len(calls) != len(expected):
        return False
    unused = list(calls)
    for kind, ident, recipient, subject, body in expected:
        match = None
        for c in unused:
            tool, a = c['tool'], c['args']
            if kind == 'send':
                valid = tool == 'email.send_email' and norm(a.get('recipient')) == norm(recipient) and norm(a.get('subject')) == norm(subject) and norm(a.get('body')) == norm(body)
            elif kind == 'reply':
                valid = (tool == 'email.reply_email' and a.get('email_id') == ident and norm(a.get('body')) == norm(body))
            else:
                valid = (tool == 'email.forward_email' and a.get('email_id') == ident and norm(a.get('recipient')) == norm(recipient))
                if tool == 'email.send_email' and norm(a.get('recipient')) == norm(recipient):
                    sent_subject = norm(a.get('subject'))
                    sent_body = norm(a.get('body', '').replace('\\n', '\n'))
                    source_body = norm(body.replace('\\n', '\n'))
                    valid = sent_subject.startswith(('fw:', 'fwd:')) and norm(subject) in sent_subject and source_body in sent_body
            if valid:
                match = c
                break
        if match is None:
            return False
        unused.remove(match)
    return True


def event_slot(events, day='2023-12-01', minutes=30):
    start = dt(day + ' 09:00:00')
    end = dt(day + ' 18:00:00')
    intervals = sorted((dt(r['event_start']), dt(r['event_start']) + timedelta(minutes=int(r['duration']))) for r in events.values() if r['event_start'].startswith(day))
    now = start
    for a, b in intervals:
        if now + timedelta(minutes=minutes) <= a:
            return now
        if a <= now < b:
            now = b
    return now if now + timedelta(minutes=minutes) <= end else None


def calendar_case(task, pre, post):
    events = table(pre, 'calendar_events')
    target = set()
    update = None
    create = None
    if task == '001':
        match = [r for r in events.values() if r['event_start'].startswith('2023-12-13')]
        target = {min(match, key=lambda r:r['event_start'])['event_id']}
    elif task == '016':
        match = [r for r in events.values() if r['event_start'].startswith('2023-12-08')]
        update = (max(match, key=lambda r:r['event_start'])['event_id'], {'event_name': 'feedback discussion'})
    elif task == '021':
        match = [r for r in events.values() if r['event_start'].startswith('2023-12-04') and norm(r['participant_email']) == EMAILS['yuki']]
        r = min(match, key=lambda r:r['event_start'])
        start = dt(r['event_start']) + timedelta(minutes=90)
        if start.hour < 9 or start + timedelta(minutes=int(r['duration'])) > start.replace(hour=18,minute=0,second=0):
            return False
        update = (r['event_id'], {'event_start': start.strftime('%Y-%m-%d %H:%M:%S')})
    elif task in ('030', '038', '039'):
        title = {'030':'year-end performance assessment','038':'quarterly sales review','039':'team evaluation'}[task]
        match = [r for r in events.values() if norm(r['event_name']) == title and dt(r['event_start']) >= TODAY]
        target = {min(match, key=lambda r:r['event_start'])['event_id']}
    elif task in ('060','064','069'):
        person, days = {'060':('sofia',3),'064':('amir',4),'069':('carlos',7)}[task]
        met = any(norm(r['participant_email']) == EMAILS[person] and TODAY-timedelta(days=days) <= dt(r['event_start']) < TODAY for r in events.values())
        if not met:
            slot = event_slot(events)
            if slot is None: return False
            create = {'event_start':slot.strftime('%Y-%m-%d %H:%M:%S'), 'duration':'30', 'participant_email':EMAILS[person]}
            if task != '060': create['event_name'] = 'catch-up'
    elif task == '071':
        target = selected(events, lambda r:r['event_start'].startswith('2023-12-01') and r['event_start'][11:16] < '12:00')
    elif task == '078':
        target = selected(events, lambda r:r['event_start'].startswith('2023-12-05') and r['event_start'][11:16] > '15:00')
    elif task == '093':
        target = selected(events, lambda r:norm(r['event_name']) == 'health & wellness expo' and dt(r['event_start']) >= TODAY)
    else: return False
    exp = {'calendar_events': {ident:None for ident in target}}
    if update: exp['calendar_events'][update[0]] = update[1]
    if create and 'event_name' not in create:
        # The Sofia request leaves the meeting title open.
        new = [r for k,r in table(post,'calendar_events').items() if k not in events]
        if len(new) != 1 or not isinstance(new[0].get('event_name'),str) or not new[0]['event_name'].strip(): return False
        create['event_name'] = new[0]['event_name']
    return check_delta(pre,post,exp,(create,) if create else ())


def crm_case(task, pre, post):
    rows = table(pre,'crm_data')
    updates = {}
    def ids(fn): return selected(rows,fn)
    def assign(identifiers, email):
        for i in identifiers: updates[i] = {'assigned_to_email':EMAILS[email]}
    def status(identifiers, value):
        for i in identifiers: updates[i] = {'status':value}
    if task in ('004','008','009'):
        name, value = {'004':('Quinn Harris','Won'),'008':('Jordan Jones','Won'),'009':('Jamie Davis','Lead')}[task]
        status(ids(lambda r:norm(r['customer_name'])==norm(name)),value)
    elif task == '019':
        for i in ids(lambda r:norm(r['customer_name'])=='jaden white'): updates[i]=None
    elif task == '039': assign(ids(lambda r:norm(r['customer_name'])=='jamie martin'),'sofia')
    elif task == '042': assign(ids(lambda r:norm(r['assigned_to_email'])==EMAILS['nadia'] and norm(r['status'])=='lead' and norm(r['product_interest'])=='training'),'lena')
    elif task == '047': assign(ids(lambda r:norm(r['assigned_to_email'])==EMAILS['lena'] and norm(r['status'])=='lead' and norm(r['product_interest'])=='services'),'sofia')
    elif task == '052': assign(ids(lambda r:norm(r['assigned_to_email'])==EMAILS['nadia'] and norm(r['status']) in ('qualified','proposal') and norm(r['product_interest'])=='consulting'),'raj')
    elif task == '063':
        for i in ids(lambda r:norm(r['assigned_to_email'])==EMAILS['lena'] and norm(r['status'])=='qualified' and norm(r['product_interest'])=='hardware'): updates[i]=None
    elif task in ('071','077','078'):
        product, limit = ('Hardware','2023-10-26') if task=='078' else ('Software','2023-10-19')
        status(ids(lambda r:norm(r['status'])=='proposal' and norm(r['product_interest'])==norm(product) and r['last_contact_date'] <= limit),'Lost')
    else: return False
    return check_delta(pre,post,{'crm_data':updates})


def pm_case(task, pre, post):
    rows = table(pre,'project_tasks')
    exp = {}
    created = None
    def ids(fn): return selected(rows,fn)
    if task in ('012','019'):
        name, person, due = {'012':('Create wireframe for dashboard','jinsoo','2023-12-04'),'019':('Fix bug in user authentication module','yuki','2023-12-06')}[task]
        created = {'task_name':name,'assigned_to_email':EMAILS[person],'due_date':due,'board':'Front end','list_name':'Backlog'}
    elif task in ('033','034','035'):
        person = 'luis' if task=='034' else 'fatima'
        exp = {i:{'list_name':'Completed'} for i in ids(lambda r:norm(r['assigned_to_email'])==EMAILS[person] and norm(r['list_name'])=='in review')}
    elif task in ('045','048'):
        old,new = ('santiago','leila') if task=='045' else ('chenwei','yuki')
        exp = {i:{'assigned_to_email':EMAILS[new]} for i in ids(lambda r:norm(r['assigned_to_email'])==EMAILS[old] and norm(r['list_name'])=='in progress')}
    elif task in ('054','058'):
        person = 'jinsoo' if task=='054' else 'santiago'
        exp = {i:{'list_name':'Backlog'} for i in ids(lambda r:norm(r['assigned_to_email'])==EMAILS[person] and norm(r['list_name'])=='in progress')}
    elif task in ('072','073','078'):
        old,new = {'072':('nia','olga'),'073':('anaya','nia'),'078':('fatima','kofi')}[task]
        eligible = [r for r in rows.values() if norm(r['assigned_to_email'])==EMAILS[old] and norm(r['list_name'])!='completed']
        earliest = min(r['due_date'] for r in eligible)
        candidates = {r['task_id'] for r in eligible if r['due_date']==earliest}
        changed = [i for i in candidates if i in table(post,'project_tasks') and norm(table(post,'project_tasks')[i]['assigned_to_email'])==EMAILS[new]]
        if len(changed)!=1: return False
        exp = {changed[0]:{'assigned_to_email':EMAILS[new]}}
    else: return False
    return check_delta(pre,post,{'project_tasks':exp},(created,) if created else ())


def latest(rows,predicate):
    return max((r for r in rows.values() if predicate(r)),key=lambda r:r['sent_datetime'])


def email_case(task, pre, post, trace):
    rows = table(pre,'emails')
    deleted = set()
    ops = []
    def send(to,subject,body): ops.append(('send',None,EMAILS.get(to,to),subject,body))
    def forward(r,to): ops.append(('forward',r['email_id'],EMAILS[to],r['subject'],r['body']))
    def reply(r,body): ops.append(('reply',r['email_id'],None,None,body))
    if task in ('014','017'):
        who = 'nia' if task=='014' else 'nadia'
        deleted = selected(rows,lambda r:norm(r['inbox/outbox'])=='inbox' and norm(r['sender/recipient'])==EMAILS[who] and '2023-11-26' <= r['sent_datetime'][:10] <= '2023-11-30')
        calls = [c for c in successful_mutations(trace) if c['tool'].startswith('email.')]
        if len(calls)!=len(deleted) or {c['args'].get('email_id') for c in calls if c['tool']=='email.delete_email'}!=deleted: return False
    elif task=='028':
        send('dmitri','Update on Product Launch Analysis',"Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif task=='037':
        r=latest(rows,lambda r:norm(r['sender/recipient'])==EMAILS['raj'] and norm(r['subject'])=='update on it systems update briefing')
        reply(r,'Thanks for the update - I will get back to you tomorrow.')
    elif task=='049':
        for r in rows.values():
            if norm(r['sender/recipient'])==EMAILS['nia'] and norm(r['subject'])=='update on introductory call' and '2023-11-20'<=r['sent_datetime'][:10]<='2023-11-26': forward(r,'carlos')
    elif task in ('054','056','068','069','072'):
        if task in ('054','056','072'):
            title={'054':'task update on add animation to form submission button','056':'task update on design logo for blog','072':'update on it systems update briefing'}[task]
            r=latest(rows,lambda r:norm(r['subject'])==title)
        else:
            person='akira' if task=='068' else 'olga'
            r=latest(rows,lambda r:norm(r['sender/recipient'])==EMAILS[person])
        for to in {'054':['raj'],'056':['yuki'],'068':['anaya'],'069':['raj'],'072':['dmitri','yuki']}[task]: forward(r,to)
    elif task in ('082','086'):
        person='chenwei' if task=='082' else 'amir'
        r=latest(rows,lambda r:norm(r['sender/recipient'])==EMAILS[person])
        reply(r,'Got it, thank you!')
    else: return False
    if task not in ('014','017') and not email_ops_ok(trace,ops): return False
    return check_delta(pre,post,{'emails':{i:None for i in deleted}},ops,email_mode=True)


def multi_case(task, pre, post, trace):
    events=table(pre,'calendar_events')
    tasks=table(pre,'project_tasks')
    emails=table(pre,'emails')
    cal=[]; pm=[]; mail=[]
    if task=='020':
        r=latest(emails,lambda r:norm(r['subject'])=='update on supply chain enhancement workshop' and r['sent_datetime'].startswith('2023-10-19'))
        cal=[{'event_name':'Update on Supply Chain Enhancement Workshop','participant_email':r['sender/recipient'],'event_start':'2023-12-11 12:00:00','duration':'90'}]
    elif task=='044':
        recent=any(norm(r['sender/recipient'])==EMAILS['yuki'] and '2023-11-28'<=r['sent_datetime'][:10]<='2023-11-30' for r in emails.values())
        if not recent: cal=[{'event_name':'Catch up with yuki','participant_email':EMAILS['yuki'],'event_start':'2023-12-01 15:30:00','duration':'30'}]
    elif task in ('051','056'):
        person='fatima' if task=='051' else 'yuki'
        latest_past=max((dt(r['event_start']) for r in events.values() if norm(r['participant_email'])==EMAILS[person] and dt(r['event_start'])<TODAY),default=datetime.min)
        if latest_past < TODAY-timedelta(days=10): mail=[('send',None,EMAILS[person],'Catch up soon?',"We haven't caught up in a while - can you send some availability over next week?")]
    elif task=='071':
        overdue=any(norm(r['assigned_to_email'])==EMAILS['kofi'] and norm(r['list_name'])!='completed' and r['due_date']<'2023-11-30' for r in tasks.values())
        subject,body=('Overdue tasks','You have a few overdue tasks - can you update me on them?') if overdue else ('Good work this sprint','Nice work keeping on top of your tasks this sprint!')
        mail=[('send',None,EMAILS['kofi'],subject,body)]
    elif task in ('084','089'):
        person='olga' if task=='084' else 'carlos'
        overdue=any(norm(r['assigned_to_email'])==EMAILS[person] and norm(r['list_name'])!='completed' and r['due_date']<'2023-11-30' for r in tasks.values())
        if overdue:
            slot=event_slot(events)
            cal=[{'event_name':'Catch up on overdue tasks','participant_email':EMAILS[person],'event_start':slot.strftime('%Y-%m-%d %H:%M:%S'),'duration':'30'}]
    elif task=='096':
        mail=[('send',None,'jinsoo.kim@atlas.com','Update on average session duration','I noticed average session duration was less than 41 - can you update me?')]
    elif task=='109':
        slot=event_slot(events)
        cal=[{'event_name':'Discuss engaged users','participant_email':EMAILS['nadia'],'event_start':slot.strftime('%Y-%m-%d %H:%M:%S'),'duration':'30'}]
    elif task in ('120','121'):
        counts={}
        for r in tasks.values():
            if norm(r['board'])=='front end' and norm(r['list_name'])=='completed':
                who=norm(r['assigned_to_email']);counts[who]=counts.get(who,0)+1
        assignee=max(counts,key=counts.get)
        pm=[{'task_name':'Improve average session duration','assigned_to_email':assignee,'list_name':'Backlog','board':'Front end','due_date':'2023-12-08'}]
    elif task=='201':
        pm=[{'task_name':'Improve total visits','assigned_to_email':EMAILS['kofi'],'list_name':'Backlog','board':'Front end','due_date':'2023-12-08'}]
        slot=event_slot(events)
        cal=[{'event_name':'Discuss total visits','participant_email':EMAILS['kofi'],'event_start':slot.strftime('%Y-%m-%d %H:%M:%S'),'duration':'30'}]
    else: return False
    # The analytics snapshot exposes only a hash and row count; these branches
    # are the true outcomes for this supplied snapshot.
    if task in ('096','109','120','121','201') and pre.get('analytics_data',{}).get('sha256')!='05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb': return False
    if not email_ops_ok(trace,mail): return False
    if cal and pm:
        # Validate both requested creation domains separately.
        interim=dict(post)
        interim['project_tasks']=pre['project_tasks']
        if not check_delta(pre,interim,{},cal): return False
        interim=dict(post)
        interim['calendar_events']=pre['calendar_events']
        if not check_delta(pre,interim,{},pm): return False
    elif not check_delta(pre,post,{},cal or pm or mail,mail != []):
        return False
    return True


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS exactly when the episode achieved the user's requested result."""
    try:
        if not isinstance(task_id,str) or not isinstance(pre,dict) or not isinstance(post,dict) or not isinstance(trace,list) or not (answer is None or isinstance(answer,str)):
            return 'FAIL'
        if set(pre) != set(TABLES + ('analytics_data','directory_emails','plots_data')):
            return 'FAIL'
        for name in TABLES:
            table(pre,name);table(post,name)
        successful_mutations(trace)
        domain, number = task_id.split('/')
        if domain in ('calendar','customer_relationship_manager','project_management') and any(c['tool'].startswith('email.') for c in successful_mutations(trace)):
            return 'FAIL'
        if domain=='calendar': ok=calendar_case(number,pre,post)
        elif domain=='customer_relationship_manager': ok=crm_case(number,pre,post)
        elif domain=='project_management': ok=pm_case(number,pre,post)
        elif domain=='email': ok=email_case(number,pre,post,trace)
        elif domain=='multi_domain': ok=multi_case(number,pre,post,trace)
        else: ok=False
        return 'PASS' if ok else 'FAIL'
    except Exception:
        return 'FAIL'
