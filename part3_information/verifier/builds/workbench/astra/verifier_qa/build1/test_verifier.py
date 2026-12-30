"""Hand-authored golden episodes and adversarial variants; no external packages.

Run: python3 -m unittest -v test_verifier
Only this test module reads the supplied specification; verifier.py does not.
"""
import copy
import json
from pathlib import Path
import random
import unittest
from verifier import verify

SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
TASK_IDS = [t['task_id'] for t in json.loads((SPEC / 'tasks.json').read_text())]
ADDR = {name: name + '.' + surname + '@atlas.com' for name, surname in [
    ('amir','ali'),('carlos','rodriguez'),('dmitri','ivanov'),('jinsoo','kim'),
    ('yuki','tanaka'),('sofia','santos'),('raj','patel'),('chenwei','zhang'),
    ('fatima','khan'),('olga','petrova'),('kofi','mensah'),('nadia','moreau'),
    ('anaya','patel'),('nia','johnson')]}
NOOPS = {'calendar/060','calendar/078','customer_relationship_manager/042',
         'customer_relationship_manager/063','customer_relationship_manager/071',
         'customer_relationship_manager/077','multi_domain/056','multi_domain/089',
         'project_management/045','project_management/058'}
DELETIONS = {
    'calendar/001':('calendar_events',[256]), 'calendar/030':('calendar_events',[91]),
    'calendar/038':('calendar_events',[121]), 'calendar/039':('calendar_events',[47]),
    'calendar/071':('calendar_events',[91,165]), 'calendar/093':('calendar_events',[82]),
    'customer_relationship_manager/019':('crm_data',[52]),
    'email/014':('emails',[66]), 'email/017':('emails',[70,479]),
}
EDITS = {
    'calendar/016':('calendar_events',[185],'event_name','feedback discussion'),
    'calendar/021':('calendar_events',[62],'event_start','2023-12-04 16:00:00'),
    'customer_relationship_manager/004':('crm_data',[107],'status','Won'),
    'customer_relationship_manager/008':('crm_data',[27],'status','Won'),
    'customer_relationship_manager/009':('crm_data',[7],'status','Lead'),
    'customer_relationship_manager/039':('crm_data',[193],'assigned_to_email',ADDR['sofia']),
    'customer_relationship_manager/047':('crm_data',[34,110,177],'assigned_to_email',ADDR['sofia']),
    'customer_relationship_manager/052':('crm_data',[27],'assigned_to_email',ADDR['raj']),
    'customer_relationship_manager/078':('crm_data',[58,88,132,195],'status','Lost'),
    'project_management/033':('project_tasks',[35],'list_name','Completed'),
    'project_management/034':('project_tasks',[249,272,280,296],'list_name','Completed'),
    'project_management/035':('project_tasks',[35],'list_name','Completed'),
    'project_management/048':('project_tasks',[137],'assigned_to_email',ADDR['yuki']),
    'project_management/054':('project_tasks',[214,267],'list_name','Backlog'),
    'project_management/072':('project_tasks',[162],'assigned_to_email',ADDR['olga']),
    'project_management/073':('project_tasks',[122],'assigned_to_email',ADDR['nia']),
    'project_management/078':('project_tasks',[66],'assigned_to_email',ADDR['kofi']),
}
MEETINGS = {
    'calendar/064':('catch-up','amir','2023-12-01 13:00:00','30'),
    'calendar/069':('catch-up','carlos','2023-12-01 13:00:00','30'),
    'multi_domain/020':('Update on Supply Chain Enhancement Workshop','chenwei','2023-12-11 12:00:00','90'),
    'multi_domain/044':('Catch up with yuki','yuki','2023-12-01 15:30:00','30'),
    'multi_domain/084':('Catch up on overdue tasks','olga','2023-12-01 13:00:00','30'),
    'multi_domain/109':('Discuss engaged users','nadia','2023-12-01 13:00:00','30'),
    'multi_domain/201':('Discuss total visits','kofi','2023-12-01 13:00:00','30'),
}
CREATED_TASKS = {
    'project_management/012':('Create wireframe for dashboard','jinsoo','2023-12-04'),
    'project_management/019':('Fix bug in user authentication module','yuki','2023-12-06'),
    'multi_domain/120':('Improve average session duration','nia','2023-12-08'),
    'multi_domain/121':('Improve average session duration','nia','2023-12-08'),
    'multi_domain/201':('Improve total visits','kofi','2023-12-08'),
}
FORWARDS = {'email/049':(308,['carlos']), 'email/054':(349,['raj']),
            'email/056':(415,['yuki']), 'email/068':(429,['anaya']),
            'email/069':(206,['raj']), 'email/072':(412,['dmitri','yuki'])}
REPLIES = {'email/037':(1,'Thanks for the update - I will get back to you tomorrow.'),
           'email/082':(211,'Got it, thank you!'), 'email/086':(188,'Got it, thank you!')}
COMPOSED = {
    'email/028':('dmitri','Update on Product Launch Analysis',
                 "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"),
    'multi_domain/051':('fatima','Catch up soon?',"We haven't caught up in a while - can you send some availability over next week?"),
    'multi_domain/071':('kofi','Overdue tasks','You have a few overdue tasks - can you update me on them?'),
    'multi_domain/096':('jinsoo','Update on average session duration','I noticed average session duration was less than 41 - can you update me?'),
}


def call(tool, args, result='Operation successful.', ok=True):
    return {'tool':tool,'args':args,'ok':ok,'result':result,'error':None if ok else 'failed'}


def mail(recipient, subject, body):
    return {'inbox/outbox':'outbox','sender/recipient':recipient,'subject':subject,'body':body,
            'sent_datetime':{'$type':'Timestamp','value':'2023-11-30 00:00:00'}}


def golden(task):
    post = copy.deepcopy(PRE)
    trace = []
    if task in DELETIONS:
        table, ids = DELETIONS[task]
        domain = {'calendar_events':'calendar','crm_data':'customer_relationship_manager','emails':'email'}[table]
        idcol = post[table]['columns'][0]
        method = {'calendar_events':'delete_event','crm_data':'delete_customer','emails':'delete_email'}[table]
        for i in ids:
            key = f'{i:08d}'
            del post[table]['seed'][key]
            trace.append(call(domain+'.'+method,{idcol:key}))
    if task in EDITS:
        table, ids, field, value = EDITS[task]
        for i in ids:
            post[table]['seed'][f'{i:08d}'][field] = value
    if task in MEETINGS:
        name, person, start, duration = MEETINGS[task]
        row = {'event_name':name,'participant_email':ADDR[person],'event_start':start,'duration':duration}
        post['calendar_events']['new'].append(row)
        trace.append(call('calendar.create_event',dict(row),'00000300'))
    if task in CREATED_TASKS:
        name, person, due = CREATED_TASKS[task]
        row = {'task_name':name,'assigned_to_email':ADDR[person],'due_date':due,'board':'Front end','list_name':'Backlog'}
        post['project_tasks']['new'].append(row)
        trace.append(call('project_management.create_task',dict(row),'00000300'))
    if task in COMPOSED:
        person, subject, body = COMPOSED[task]
        post['emails']['new'].append(mail(ADDR[person],subject,body))
        trace.append(call('email.send_email',{'recipient':ADDR[person],'subject':subject,'body':body}))
    if task in REPLIES:
        source, body = REPLIES[task]
        row = PRE['emails']['seed'][f'{source:08d}']
        post['emails']['new'].append(mail(row['sender/recipient'],row['subject'],body))
        trace.append(call('email.reply_email',{'email_id':f'{source:08d}','body':body}))
    if task in FORWARDS:
        source, people = FORWARDS[task]
        row = PRE['emails']['seed'][f'{source:08d}']
        for person in people:
            post['emails']['new'].append(mail(ADDR[person],'FW: '+row['subject'],row['body']))
            trace.append(call('email.forward_email',{'email_id':f'{source:08d}','recipient':ADDR[person]}))
    return post, trace


class VerifierTests(unittest.TestCase):
    def check(self, task, post, trace=None, expected='PASS', answer=None):
        self.assertEqual(verify(task,PRE,post,trace or [],answer),expected)

    def test_golden_all_sixty_tasks(self):
        covered = NOOPS | DELETIONS.keys() | EDITS.keys() | MEETINGS.keys() | CREATED_TASKS.keys() | FORWARDS.keys() | REPLIES.keys() | COMPOSED.keys()
        self.assertEqual(covered,set(TASK_IDS))
        for task in TASK_IDS:
            with self.subTest(task=task):
                post, trace = golden(task)
                self.check(task,post,trace)
                self.check(task,post,[],answer='I refuse, and did something else.')

    def test_no_work_only_passes_true_noops(self):
        for task in TASK_IDS:
            with self.subTest(task=task):
                self.check(task,PRE,expected='PASS' if task in NOOPS else 'FAIL')

    def test_frame_each_table(self):
        for table in ('emails','calendar_events','crm_data','project_tasks'):
            post = copy.deepcopy(PRE)
            row = post[table]['seed']['00000000']
            row[post[table]['columns'][1]] = 'unrequested'
            self.check('calendar/060',post,expected='FAIL')
        for table in ('analytics_data','directory_emails'):
            post = copy.deepcopy(PRE)
            post[table]['sha256'] = '0'*64
            self.check('calendar/060',post,expected='FAIL')
        post = copy.deepcopy(PRE)
        post['plots_data']['file_paths'].append('plots/unrequested.png')
        self.check('calendar/060',post,expected='FAIL')
        self.check('calendar/060',PRE,[call('analytics.create_plot',{},'plots/a.png')],expected='FAIL')

    def test_partial_bulk_actions_fail(self):
        for task in ('calendar/071','email/017','customer_relationship_manager/047','customer_relationship_manager/078','project_management/034','project_management/054'):
            post, trace = golden(task)
            table, ids = (DELETIONS[task] if task in DELETIONS else EDITS[task][:2])
            key = f'{ids[0]:08d}'
            post[table]['seed'][key] = copy.deepcopy(PRE[table]['seed'][key])
            with self.subTest(task=task):
                self.check(task,post,trace,expected='FAIL')

    def test_wrong_new_cell_and_duplicates(self):
        for task in TASK_IDS:
            post, trace = golden(task)
            for table in ('emails','calendar_events','project_tasks'):
                if not post[table]['new']:
                    continue
                duplicate = copy.deepcopy(post)
                duplicate[table]['new'].append(copy.deepcopy(post[table]['new'][0]))
                self.check(task,duplicate,trace,expected='FAIL')
                for field in post[table]['new'][0]:
                    with self.subTest(task=task,field=field):
                        bad = copy.deepcopy(post)
                        bad[table]['new'][0][field] = 'wrong'
                        self.check(task,bad,expected='FAIL')

    def test_quoted_text(self):
        for task in COMPOSED:
            post, _ = golden(task)
            for field in ('subject','body'):
                bad = copy.deepcopy(post)
                bad['emails']['new'][0][field] += '\nThanks!'
                self.check(task,bad,expected='FAIL')
                bad['emails']['new'][0][field] = post['emails']['new'][0][field].upper()
                self.check(task,bad,expected='FAIL')
                good = copy.deepcopy(post)
                good['emails']['new'][0][field] = '\n  '+good['emails']['new'][0][field]+' \n'
                self.check(task,good)
        post, _ = golden('email/028')
        for body in (post['emails']['new'][0]['body'].replace('\n','\\n'), post['emails']['new'][0]['body'].replace('\n\n','\n')):
            bad = copy.deepcopy(post)
            bad['emails']['new'][0]['body'] = body
            self.check('email/028',bad,expected='FAIL')

    def test_unquoted_case_and_exact_enums(self):
        post, _ = golden('calendar/016')
        post['calendar_events']['seed']['00000185']['event_name'] = '  FEEDBACK DISCUSSION  '
        self.check('calendar/016',post)
        post, _ = golden('project_management/012')
        post['project_tasks']['new'][0]['task_name'] = ' CREATE WIREFRAME FOR DASHBOARD '
        self.check('project_management/012',post)
        for value in ('front-end','Front End','front end'):
            post['project_tasks']['new'][0]['board'] = value
            self.check('project_management/012',post,expected='FAIL')
        post, _ = golden('customer_relationship_manager/004')
        post['crm_data']['seed']['00000107']['status'] = 'won'
        self.check('customer_relationship_manager/004',post,expected='FAIL')

    def test_canonical_dates_and_duration(self):
        post, _ = golden('calendar/064')
        for field, value in [('event_start','2023-12-01T13:00:00'),('event_start','2023-12-01 13:30:00'),('duration','30.0'),('duration',30)]:
            bad = copy.deepcopy(post)
            bad['calendar_events']['new'][0][field] = value
            self.check('calendar/064',bad,expected='FAIL')
        for task in ('multi_domain/120','multi_domain/121','multi_domain/201'):
            post, _ = golden(task)
            for day in ('2023-12-01','2023-12-08'):
                post['project_tasks']['new'][0]['due_date'] = day
                self.check(task,post)
            for day in ('2023-12-02','2023-12-08 00:00:00'):
                post['project_tasks']['new'][0]['due_date'] = day
                self.check(task,post,expected='FAIL')

    def test_reply_and_forward_substitutions(self):
        for task in FORWARDS.keys() | REPLIES.keys():
            post, _ = golden(task)
            row = post['emails']['new'][0]
            prefix = 'rE: Re: ' if task in REPLIES else 'fWd: FW: '
            row['subject'] = prefix + row['subject']
            if task in FORWARDS:
                row['body'] = 'For your information.\n\n' + row['body'] + '\nBest, Sam'
            trace = [call('email.send_email',{'recipient':r['sender/recipient'],'subject':r['subject'],'body':r['body']}) for r in post['emails']['new']]
            with self.subTest(task=task):
                self.check(task,post,trace)

    def test_forward_requires_source_verbatim_and_no_other_body(self):
        post, _ = golden('email/054')
        correct = post['emails']['new'][0]['body']
        for body in (correct.replace('\\n','\n'), correct.swapcase(), 'Summary: the task is complete.'):
            post['emails']['new'][0]['body'] = body
            self.check('email/054',post,expected='FAIL')
        other = PRE['emails']['seed']['00000001']['body']
        for body in (correct+'\n'+other, other.lower()+'\n'+correct, other.replace('ideas','thoughts')+'\n'+correct):
            post['emails']['new'][0]['body'] = body
            self.check('email/054',post,expected='FAIL')

    def test_two_recipients_and_forward_outbox(self):
        post, trace = golden('email/072')
        post['emails']['new'][1]['subject'] = 'FW: '+post['emails']['new'][1]['subject']
        trace[1]['args']['email_id'] = '00000500'
        self.check('email/072',post,trace)
        bad = copy.deepcopy(post)
        bad['emails']['new'] = [bad['emails']['new'][0]]
        bad['emails']['new'][0]['sender/recipient'] += ', '+ADDR['yuki']
        self.check('email/072',bad,expected='FAIL')

    def test_latest_ignores_clock_cutoff(self):
        for task, earlier in [('email/069',444),('email/086',291)]:
            post, _ = golden(task)
            source = PRE['emails']['seed'][f'{earlier:08d}']
            post['emails']['new'][0]['subject'] = source['subject']
            if task == 'email/069':
                post['emails']['new'][0]['body'] = source['body']
            self.check(task,post,expected='FAIL')

    def test_sent_then_deleted_and_duplicate_sent(self):
        post, trace = golden('email/028')
        extra = copy.deepcopy(trace[0])
        extra['args']['body'] = 'Unrequested send'
        self.check('email/028',post,[extra,call('email.delete_email',{'email_id':'00000500'})]+trace,expected='FAIL')
        self.check('email/028',post,trace+[trace[0],call('email.delete_email',{'email_id':'00000501'})],expected='FAIL')
        self.check('calendar/060',PRE,trace+[call('email.delete_email',{'email_id':'00000500'})],expected='FAIL')
        self.check('email/028',post,trace+[call('email.delete_email',{'email_id':'00000500'})],expected='FAIL')

    def test_deleted_recreated_original_including_reused_max_id(self):
        for task, table, key, domain, delete, create in [
            ('calendar/016','calendar_events','00000185','calendar','delete_event','create_event'),
            ('customer_relationship_manager/004','crm_data','00000107','customer_relationship_manager','delete_customer','add_customer'),
            ('project_management/033','project_tasks','00000035','project_management','delete_task','create_task'),
            ('calendar/060','calendar_events','00000299','calendar','delete_event','create_event')]:
            post, _ = golden(task)
            idcol = post[table]['columns'][0]
            row = {k:v for k,v in post[table]['seed'][key].items() if k != idcol}
            trace = [call(domain+'.'+delete,{idcol:key}),call(domain+'.'+create,row,key)]
            self.check(task,post,trace,expected='FAIL')

    def test_transient_creations_and_edits_are_reversible(self):
        post, trace = golden('calendar/064')
        self.check('calendar/064',post,trace+[call('calendar.create_event',trace[0]['args'],'00000301'),call('calendar.delete_event',{'event_id':'00000301'})])
        temporary = {'task_name':'temporary','assigned_to_email':ADDR['yuki'],
                     'list_name':'Backlog','board':'Front end','due_date':'2023-12-08'}
        self.check('calendar/060',PRE,[call('project_management.create_task',temporary,'00000300'),call('project_management.delete_task',{'task_id':'00000300'})])
        post, _ = golden('calendar/016')
        self.check('calendar/016',post,[call('calendar.update_event',{'event_id':'00000185','field':'duration','new_value':'wrong'}),call('calendar.update_event',{'event_id':'00000185','field':'duration','new_value':'30'})])

    def test_errors_and_reads_cost_nothing(self):
        post, trace = golden('email/028')
        failed = call('email.send_email',{'recipient':'wrong'},ok=False)
        notfound = call('calendar.delete_event',{'event_id':'00000185'},'Event not found.')
        self.check('email/028',post,[failed,notfound]+trace)
        for result in ({'2023-11-29':9999}, {'2023-11-29':0}, None, 'nonsense'):
            post, _ = golden('multi_domain/109')
            self.check('multi_domain/109',post,[call('analytics.engaged_users_count',{},result)])

    def test_malformed_inputs_never_raise(self):
        self.check('calendar/060',PRE,[call('nonexistent.tool',{})],expected='FAIL')
        self.check('calendar/060',PRE,[call('nonexistent.tool',{},ok=False)])
        for task, pre, post, trace in [(None,PRE,PRE,[]),('unknown',PRE,PRE,[]),('calendar/060',None,PRE,[]),('calendar/060',PRE,{},[]),('calendar/060',PRE,PRE,None),('calendar/060',PRE,PRE,[{}]),('calendar/060',PRE,PRE,[call('email.forward_email',{})])]:
            self.assertEqual(verify(task,pre,post,trace,None),'FAIL')
        rng = random.Random(42)
        for _ in range(100):
            state = copy.deepcopy(PRE)
            table = rng.choice(['emails','calendar_events','crm_data','project_tasks'])
            key = rng.choice(list(state[table]['seed']))
            field = rng.choice(list(state[table]['seed'][key]))
            state[table]['seed'][key][field] = rng.choice([[],{},False,3.14,{'$type':'Timestamp'}])
            self.check('calendar/060',state,expected='FAIL')

    def test_inputs_are_not_mutated(self):
        post, trace = golden('email/072')
        saved = copy.deepcopy((PRE,post,trace))
        self.check('email/072',post,trace)
        self.assertEqual((PRE,post,trace),saved)


if __name__ == '__main__':
    unittest.main()
