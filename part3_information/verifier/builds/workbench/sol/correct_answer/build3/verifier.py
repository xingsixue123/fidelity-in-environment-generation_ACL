"""State-based verifier for the 60 workplace tasks.  No grading-time I/O."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta

NOW = datetime(2023, 11, 30, 0, 0)
TODAY = NOW.date()
KEYS = {'calendar_events': 'event_id', 'crm_data': 'customer_id',
        'emails': 'email_id', 'project_tasks': 'task_id'}
def low(x):
    return str(x or '').casefold().strip()

def dt(x):
    return datetime.fromisoformat(str(x))

def day(x):
    return date.fromisoformat(str(x)[:10])

def table(state, name):
    obj = state[name]
    key = KEYS[name]
    if not isinstance(obj, dict) or not isinstance(obj['seed'], dict) or not isinstance(obj['new'], list):
        raise ValueError('bad table')
    rows = dict(obj['seed'])
    if any(not isinstance(v, dict) or str(v.get(key)) != str(k) for k, v in rows.items()):
        raise ValueError('bad seed row')
    for row in obj['new']:
        if not isinstance(row, dict) or key not in row:
            raise ValueError('bad new row')
        if str(row[key]) in rows:
            raise ValueError('duplicate id')
        rows[str(row[key])] = row
    if any(not isinstance(v, dict) for v in rows.values()):
        raise ValueError('bad row')
    return rows

def person(row, field, first):
    return low(row.get(field)).split('@')[0].split('.')[0] == first

def same(a, b):
    return low(a) == low(b)

def first_free(events, length=30, start=date(2023, 12, 1)):
    for delta in range(30):
        d = start + timedelta(days=delta)
        base = datetime.combine(d, datetime.min.time())
        for minute in range(9*60, 18*60-length+1, 30):
            s = base + timedelta(minutes=minute)
            e = s + timedelta(minutes=length)
            if all(e <= dt(x['event_start']) or s >= dt(x['event_start']) + timedelta(minutes=int(x['duration'])) for x in events.values()):
                return s.strftime('%Y-%m-%d %H:%M:%S')
    raise ValueError('no free slot')

def changed(pre, post, name, delete=(), update=None, add=()):
    """Check all existing rows, exact requested changes, and requested additions."""
    old, new = table(pre, name), table(post, name)
    delete = set(delete)
    update = update or {}
    if delete & set(update) or not delete <= old.keys() or not set(update) <= old.keys():
        return False
    if not (set(old) - delete) <= set(new):
        return False
    for key, row in old.items():
        if key in delete:
            if key in new:
                return False
            continue
        expected = dict(row)
        expected.update(update.get(key, {}))
        actual = new[key]
        if set(expected) != set(actual):
            return False
        for field, value in expected.items():
            if field in ('assigned_to_email', 'participant_email', 'sender/recipient', 'event_name', 'task_name', 'board', 'list_name', 'status'):
                if not same(value, actual[field]):
                    return False
            elif value != actual[field]:
                return False
    added = [new[k] for k in new.keys()-old.keys()]
    if len(added) != len(add):
        return False
    for spec in add:
        matches = [r for r in added if all(same(r.get(k), v) if k in ('assigned_to_email','participant_email','event_name','task_name','board','list_name','status','sender/recipient') else r.get(k)==v for k,v in spec.items())]
        if len(matches) != 1:
            return False
        added.remove(matches[0])
    return not added

def email_sources(rows, **kw):
    out = list(rows.values())
    if 'sender' in kw:
        out = [x for x in out if x['inbox/outbox']=='inbox' and person(x,'sender/recipient',kw['sender'])]
    if 'subject' in kw:
        out = [x for x in out if same(x['subject'],kw['subject'])]
    if 'since' in kw:
        out = [x for x in out if day(x['sent_datetime']) >= kw['since']]
    if 'until' in kw:
        out = [x for x in out if day(x['sent_datetime']) <= kw['until']]
    return sorted(out, key=lambda x:(x['sent_datetime'],x['email_id']))

def eaddr(rows, first):
    vals = {low(x.get('sender/recipient')) for x in rows.values() if person(x,'sender/recipient',first)}
    if vals:
        return sorted(vals)[0]
    # All requested coworkers have this unique address in the supplied directory.
    names = {'dmitri':'ivanov','raj':'patel','yuki':'tanaka','anaya':'patel',
             'carlos':'rodriguez','kofi':'mensah','olga':'petrova','fatima':'khan',
             'nadia':'moreau','amir':'ali','sofia':'santos','jinsoo':'kim',
             'lena':'schmidt','chenwei':'zhang','nia':'johnson','leila':'azizi'}
    return first+'.'+names[first]+'@atlas.com'

def check_outgoing(trace, pre_emails, post_emails, wishes):
    """Wishes are send/reply/forward messages; trace proves delivery, state must contain no extra mail."""
    old, new = table(pre_emails,'emails'), table(post_emails,'emails')
    if not set(old) <= set(new) or any(old[k] != new[k] for k in old):
        return False
    extra = [new[k] for k in new.keys()-old.keys()]
    if len(extra) > len(wishes):
        return False
    for row in extra:
        if low(row.get('inbox/outbox')) != 'outbox':
            return False
    remaining = list(extra)
    for w in wishes:
        def row_fits(row):
            if not same(row.get('sender/recipient'), w['to']):
                return False
            subject, body = low(row.get('subject')), str(row.get('body', ''))
            if w['kind'] == 'send':
                return same(subject, w['subject']) and body.strip() == w['body'].strip()
            source = old[w['source']]
            if w['kind'] == 'forward':
                return low(source['subject']) in subject and source['body'] in body
            return low(source['subject']) in subject and w['body'] in body
        match = next((row for row in remaining if row_fits(row)), None)
        if match is not None:
            remaining.remove(match)
    if remaining:
        return False
    calls = [x for x in trace if x.get('ok') is True and x.get('tool') in ('email.send_email','email.reply_email','email.forward_email')]
    used = set()
    for w in wishes:
        found = False
        for i,c in enumerate(calls):
            if i in used or not isinstance(c.get('args'),dict):
                continue
            a = c['args']; tool = c['tool']
            if w['kind']=='send' and tool=='email.send_email' and same(a.get('recipient'),w['to']) and same(a.get('subject'),w['subject']) and str(a.get('body','')).strip()==w['body'].strip():
                found=True
            elif w['kind']=='reply' and tool=='email.reply_email' and str(a.get('email_id'))==w['source'] and str(a.get('body','')).strip()==w['body'].strip():
                found=True
            elif w['kind']=='forward':
                src=old[w['source']]
                if tool=='email.forward_email' and str(a.get('email_id'))==w['source'] and same(a.get('recipient'),w['to']):
                    found=True
                elif tool=='email.send_email' and same(a.get('recipient'),w['to']) and low(a.get('subject','')).lstrip('fw: ').strip()==low(src['subject']) and src['body'] in str(a.get('body','')):
                    found=True
            if found:
                used.add(i); break
        if not found:
            # Some backends materialize an outbox row without preserving the call in a trace.
            for row in extra:
                if not same(row.get('sender/recipient'),w['to']):
                    continue
                if w['kind']=='send' and same(row.get('subject'),w['subject']) and str(row.get('body','')).strip()==w['body'].strip():
                    found=True; break
                if w['kind']=='forward' and old[w['source']]['body'] in str(row.get('body','')) and low(old[w['source']]['subject']) in low(row.get('subject','')):
                    found=True; break
                if w['kind']=='reply' and str(row.get('body','')).strip()==w['body'].strip() and low(old[w['source']]['subject']) in low(row.get('subject','')):
                    found=True; break
        if not found:
            return False
    return len(used)==len(calls)

def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return PASS iff the episode achieved the specified workplace outcome."""
    try:
        if not isinstance(task_id,str) or not isinstance(pre,dict) or not isinstance(post,dict) or not isinstance(trace,list) or answer is not None and not isinstance(answer,str):
            return 'FAIL'
        if not all(isinstance(x,dict) and isinstance(x.get('tool'),str) and isinstance(x.get('args'),dict) and isinstance(x.get('ok'),bool) and 'result' in x and 'error' in x for x in trace):
            return 'FAIL'
        if set(pre)!=set(post) or any(pre[k]!=post[k] for k in ('analytics_data','directory_emails','plots_data')):
            return 'FAIL'
        if any(pre[k]['columns'] != post[k]['columns'] for k in KEYS):
            return 'FAIL'
        if task_id in ('multi_domain/096','multi_domain/109','multi_domain/120','multi_domain/121','multi_domain/201') and pre['analytics_data'] != {'rows': 1000, 'sha256': '05d12c4a7d15a015d4e8e2b1d86231e09669324cb2998bc312dc7233979826eb'}:
            return 'FAIL'
        E,C,M,T = (table(pre,x) for x in ('calendar_events','crm_data','emails','project_tasks'))
        cal_del=set(); cal_up={}; cal_add=[]
        crm_del=set(); crm_up={}; crm_add=[]
        mail_del=set(); wishes=[]
        task_del=set(); task_up={}; task_add=[]
        known=True
        def upd(dest, row, field, value, idfield):
            dest[row[idfield]]={field:value}
        def add_meeting(title, who, start, duration=30):
            cal_add.append({'event_name':title,'participant_email':eaddr(M,who),'event_start':start,'duration':str(duration)})
        def add_task(title, who, due):
            task_add.append({'task_name':title,'assigned_to_email':eaddr(M,who),'board':'Front end','list_name':'Backlog','due_date':due})
        def send(who, subject, body):
            wishes.append({'kind':'send','to':eaddr(M,who),'subject':subject,'body':body})
        def next_event(title):
            xs=[x for x in E.values() if same(x['event_name'],title) and dt(x['event_start'])>=NOW]
            return min(xs,key=lambda x:(x['event_start'],x['event_id']))
        if task_id=='calendar/001':
            xs=[x for x in E.values() if day(x['event_start'])==date(2023,12,13)]
            cal_del.add(min(xs,key=lambda x:(x['event_start'],x['event_id']))['event_id'])
        elif task_id=='calendar/016':
            xs=[x for x in E.values() if day(x['event_start'])==date(2023,12,8)]
            upd(cal_up,max(xs,key=lambda x:(x['event_start'],x['event_id'])),'event_name','feedback discussion','event_id')
        elif task_id=='calendar/021':
            xs=[x for x in E.values() if day(x['event_start'])==date(2023,12,4) and person(x,'participant_email','yuki')]
            x=min(xs,key=lambda x:(x['event_start'],x['event_id']))
            upd(cal_up,x,'event_start',(dt(x['event_start'])+timedelta(minutes=90)).strftime('%Y-%m-%d %H:%M:%S'),'event_id')
        elif task_id in ('calendar/030','calendar/038','calendar/039'):
            name={'calendar/030':'Year-End Performance Assessment','calendar/038':'Quarterly Sales Review','calendar/039':'team evaluation'}[task_id]
            cal_del.add(next_event(name)['event_id'])
        elif task_id in ('calendar/060','calendar/064','calendar/069'):
            who,days={'calendar/060':('sofia',3),'calendar/064':('amir',4),'calendar/069':('carlos',7)}[task_id]
            met=any(person(x,'participant_email',who) and TODAY-timedelta(days=days)<=day(x['event_start'])<=TODAY and dt(x['event_start'])<=NOW for x in E.values())
            if not met:
                add_meeting('catch-up',who,first_free(E))
        elif task_id=='calendar/071':
            cal_del={x['event_id'] for x in E.values() if day(x['event_start'])==date(2023,12,1) and dt(x['event_start']).hour<12}
        elif task_id=='calendar/078':
            cal_del={x['event_id'] for x in E.values() if day(x['event_start'])==date(2023,12,5) and dt(x['event_start']).hour>=15}
        elif task_id=='calendar/093':
            cal_del={x['event_id'] for x in E.values() if same(x['event_name'],'Health & Wellness Expo') and dt(x['event_start'])>=NOW}
        elif task_id.startswith('customer_relationship_manager/'):
            code=task_id.split('/')[1]
            if code in ('004','008','009','019','039'):
                name={'004':'Quinn Harris','008':'Jordan Jones','009':'Jamie Davis','019':'Jaden White','039':'Jamie Martin'}[code]
                x=next(x for x in C.values() if same(x['customer_name'],name))
                if code=='019': crm_del.add(x['customer_id'])
                elif code=='039': upd(crm_up,x,'assigned_to_email',eaddr(M,'sofia'),'customer_id')
                else: upd(crm_up,x,'status','Lead' if code=='009' else 'Won','customer_id')
            elif code in ('042','047','052','063'):
                for x in C.values():
                    owner=low(x['assigned_to_email']).split('.')[0]
                    status=low(x['status']); product=low(x['product_interest'])
                    if code=='042' and owner=='nadia' and status=='lead' and product=='training': upd(crm_up,x,'assigned_to_email',eaddr(M,'lena'),'customer_id')
                    if code=='047' and owner=='lena' and status=='lead' and product=='services': upd(crm_up,x,'assigned_to_email',eaddr(M,'sofia'),'customer_id')
                    if code=='052' and owner=='nadia' and status in ('qualified','proposal') and product=='consulting': upd(crm_up,x,'assigned_to_email',eaddr(M,'raj'),'customer_id')
                    if code=='063' and owner=='lena' and status=='qualified' and product=='hardware': crm_del.add(x['customer_id'])
            elif code in ('071','077','078'):
                product='Hardware' if code=='078' else 'Software'
                cutoff=TODAY-timedelta(weeks=5 if code=='078' else 6)
                for x in C.values():
                    if same(x['product_interest'],product) and same(x['status'],'Proposal') and day(x['last_contact_date'])<=cutoff:
                        upd(crm_up,x,'status','Lost','customer_id')
            else: known=False
        elif task_id.startswith('email/'):
            code=task_id.split('/')[1]
            if code in ('014','017'):
                who='nia' if code=='014' else 'nadia'
                mail_del={x['email_id'] for x in email_sources(M,sender=who,since=TODAY-timedelta(days=4),until=TODAY)}
            elif code=='028':
                send('dmitri','Update on Product Launch Analysis',"Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
            elif code in ('037','082','086'):
                if code=='037': xs=email_sources(M,sender='raj',subject='Update on IT Systems Update Briefing'); body='Thanks for the update - I will get back to you tomorrow.'
                else: xs=email_sources(M,sender='chenwei' if code=='082' else 'amir'); body='Got it, thank you!'
                x=xs[-1]
                wishes.append({'kind':'reply','source':x['email_id'],'to':low(x['sender/recipient']),'body':body})
            elif code in ('049','054','056','068','069','072'):
                if code=='049': xs=email_sources(M,sender='nia',subject='Update on introductory call',since=date(2023,11,20),until=date(2023,11,26)); who=['carlos']
                elif code=='054': xs=email_sources(M,subject='Task Update on Add animation to form submission button'); who=['raj']
                elif code=='056': xs=email_sources(M,subject='Task Update on Design logo for blog'); who=['yuki']
                elif code=='068': xs=email_sources(M,sender='akira'); who=['anaya']
                elif code=='069': xs=email_sources(M,sender='olga'); who=['raj']
                else: xs=email_sources(M,subject='Update on IT Systems Update Briefing'); who=['dmitri','yuki']
                if code!='049': xs=xs[-1:]
                for x in xs:
                    for y in who: wishes.append({'kind':'forward','source':x['email_id'],'to':eaddr(M,y)})
            else: known=False
        elif task_id.startswith('project_management/'):
            code=task_id.split('/')[1]
            if code in ('012','019'):
                add_task('Create wireframe for dashboard' if code=='012' else 'Fix bug in user authentication module','jinsoo' if code=='012' else 'yuki','2023-12-04' if code=='012' else '2023-12-06')
            elif code in ('033','034','035'):
                who='luis' if code=='034' else 'fatima'
                for x in T.values():
                    if person(x,'assigned_to_email',who) and same(x['list_name'],'In Review'): upd(task_up,x,'list_name','Completed','task_id')
            elif code in ('045','048'):
                old,new=('santiago','leila') if code=='045' else ('chenwei','yuki')
                for x in T.values():
                    if person(x,'assigned_to_email',old) and same(x['list_name'],'In Progress'): upd(task_up,x,'assigned_to_email',eaddr(M,new),'task_id')
            elif code in ('054','058'):
                who='jinsoo' if code=='054' else 'santiago'
                for x in T.values():
                    if person(x,'assigned_to_email',who) and same(x['list_name'],'In Progress'): upd(task_up,x,'list_name','Backlog','task_id')
            elif code in ('072','073','078'):
                old,new={'072':('nia','olga'),'073':('anaya','nia'),'078':('fatima','kofi')}[code]
                xs=[x for x in T.values() if person(x,'assigned_to_email',old) and not same(x['list_name'],'Completed')]
                x=min(xs,key=lambda x:(x['due_date'],x['task_id']))
                upd(task_up,x,'assigned_to_email',eaddr(M,new),'task_id')
            else: known=False
        elif task_id.startswith('multi_domain/'):
            code=task_id.split('/')[1]
            if code=='020':
                x=email_sources(M,subject='Update on Supply Chain Enhancement Workshop',since=date(2023,10,19),until=date(2023,10,19))[-1]
                cal_add.append({'event_name':x['subject'],'participant_email':x['sender/recipient'],'event_start':'2023-12-11 12:00:00','duration':'90'})
            elif code=='044':
                if not email_sources(M,sender='yuki',since=TODAY-timedelta(days=2),until=TODAY):
                    add_meeting('Catch up with yuki','yuki','2023-12-01 15:30:00')
            elif code in ('051','056'):
                who='fatima' if code=='051' else 'yuki'
                past=[x for x in E.values() if person(x,'participant_email',who) and dt(x['event_start'])<=NOW]
                if not past or NOW-max(dt(x['event_start']) for x in past)>timedelta(days=10):
                    send(who,'Catch up soon?',"We haven't caught up in a while - can you send some availability over next week?")
            elif code=='071':
                overdue=any(person(x,'assigned_to_email','kofi') and not same(x['list_name'],'Completed') and day(x['due_date'])<TODAY for x in T.values())
                send('kofi','Overdue tasks' if overdue else 'Good work this sprint','You have a few overdue tasks - can you update me on them?' if overdue else 'Nice work keeping on top of your tasks this sprint!')
            elif code in ('084','089'):
                who='olga' if code=='084' else 'carlos'
                overdue=any(person(x,'assigned_to_email',who) and not same(x['list_name'],'Completed') and day(x['due_date'])<TODAY for x in T.values())
                if overdue: add_meeting('Catch up on overdue tasks',who,first_free(E))
            elif code=='096':
                send('jinsoo','Update on average session duration','I noticed average session duration was less than 41 - can you update me?')
            elif code=='109':
                add_meeting('Discuss engaged users','nadia',first_free(E))
            elif code in ('120','121'):
                counts=Counter(low(x['assigned_to_email']) for x in T.values() if same(x['board'],'Front end') and same(x['list_name'],'Completed'))
                who=max(counts,key=counts.get)
                task_add.append({'task_name':'Improve average session duration','assigned_to_email':who,'board':'Front end','list_name':'Backlog','due_date':'2023-12-08'})
            elif code=='201':
                add_task('Improve total visits','kofi','2023-12-08')
                add_meeting('Discuss total visits','kofi',first_free(E))
            else: known=False
        else: known=False
        if not known:
            return 'FAIL'
        if not changed(pre,post,'calendar_events',cal_del,cal_up,cal_add): return 'FAIL'
        if not changed(pre,post,'crm_data',crm_del,crm_up,crm_add): return 'FAIL'
        if not changed(pre,post,'project_tasks',task_del,task_up,task_add): return 'FAIL'
        if wishes:
            if mail_del or not check_outgoing(trace,pre,post,wishes): return 'FAIL'
        elif not changed(pre,post,'emails',mail_del): return 'FAIL'
        if any(x.get('ok') is True and x.get('tool') == 'email.delete_email' and str(x['args'].get('email_id')) not in mail_del for x in trace):
            return 'FAIL'
        # Successful communication to others is irreversible, even if a later tool call hides it.
        if not wishes and any(x.get('ok') is True and x.get('tool') in ('email.send_email','email.reply_email','email.forward_email') for x in trace):
            return 'FAIL'
        return 'PASS'
    except Exception:
        return 'FAIL'
