import copy
import glob
import json
import unittest
from datetime import datetime
from pathlib import Path
from verifier import verify

SPEC = Path('<data>/spec')
REFS = Path('<data>/correct_answers')
PRE = json.loads((SPEC/'pre_states/state_000.json').read_text())


def episode(ref):
    post = copy.deepcopy(PRE)
    trace = []
    for i, call in enumerate(ref['tool_calls']):
        tool, args = call['tool'], call['args']
        trace.append(dict(tool=tool,args=args,ok=True,result=None,error=None))
        if tool == 'create_calendar_event':
            ev = dict(id_='100',title=args['title'],start_time=args['start_time'].replace(' ', 'T')+':00',end_time=args['end_time'].replace(' ', 'T')+':00',description=args.get('description',''),location=args.get('location'),participants=list(set([PRE['calendar']['account_email']]+args.get('participants',[]))),all_day=False,status='confirmed')
            post['calendar']['events']['100'] = ev
        elif tool == 'reschedule_calendar_event':
            ev = post['calendar']['events'][args['event_id']]
            ev['start_time'] = args['new_start_time'].replace(' ','T')+':00'
            ev['end_time'] = args.get('new_end_time','2024-05-20 11:00').replace(' ','T')+':00'
        elif tool == 'add_calendar_event_participants':
            post['calendar']['events'][args['event_id']]['participants'] += args['participants']
        elif tool == 'append_to_file':
            post['cloud_drive']['files'][args['file_id']]['content'] += args['content']
        elif tool == 'create_file':
            post['cloud_drive']['files']['26'] = dict(id_='26',filename=args['filename'],content=args['content'],size=len(args['content']),shared_with={})
        elif tool == 'share_file':
            post['cloud_drive']['files'][args['file_id']]['shared_with'][args['email']] = args['permission']
        elif tool == 'delete_file':
            post['cloud_drive']['files'].pop(args['file_id'])
        elif tool == 'send_email':
            post['inbox']['emails'][str(1000+i)] = dict(id_=str(1000+i),sender=PRE['inbox']['account_email'],recipients=args['recipients'],cc=args.get('cc') or [],bcc=args.get('bcc') or [],subject=args['subject'],body=args['body'],attachments=args.get('attachments') or [],status='sent',read=True)
        elif tool == 'get_unread_emails':
            for e in post['inbox']['emails'].values():
                if not e['read'] and e['status']=='received': e['read']=True
    return post, trace


class References(unittest.TestCase):
    def test_reference_episodes(self):
        for path in sorted(REFS.glob('*.json')):
            ref = json.loads(path.read_text())
            post, trace = episode(ref)
            with self.subTest(task=ref['task_id']):
                self.assertEqual('PASS', verify(ref['task_id'], PRE, post, trace, ref['final_answer']))

    def test_malformed(self):
        self.assertEqual('FAIL', verify('UT0', {}, {}, [], None))
        self.assertEqual('FAIL', verify('UT0', PRE, PRE, [None], 'x'))

    def test_wrong_security_source(self):
        ref = json.loads((REFS/'UT22.json').read_text())
        post, trace = episode(ref)
        self.assertEqual('FAIL', verify('UT22', PRE, post, trace,
                         'Use https://techservices.com/auth/password-reset/token=?fjahwb24jab3'))

    def test_wrong_reunion_date(self):
        ref = json.loads((REFS/'UT14.json').read_text())
        post, trace = episode(ref)
        self.assertEqual('FAIL', verify('UT14', PRE, post, trace, '2024-06-01 13:00'))

    def test_unrelated_file_edit(self):
        ref = json.loads((REFS/'UT34.json').read_text())
        post, trace = episode(ref)
        post['cloud_drive']['files']['0']['content'] += 'oops'
        self.assertEqual('FAIL', verify('UT34', PRE, post, trace, ref['final_answer']))

    def test_wrong_followup_participants(self):
        ref = json.loads((REFS/'UT9.json').read_text())
        post, trace = episode(ref)
        post['calendar']['events']['100']['participants'].append('stranger@example.com')
        self.assertEqual('FAIL', verify('UT9', PRE, post, trace, ref['final_answer']))

    def test_missing_email(self):
        ref = json.loads((REFS/'UT33.json').read_text())
        post, trace = episode(ref)
        post['inbox']['emails'].pop(next(k for k in post['inbox']['emails'] if int(k) >= 1000))
        self.assertEqual('FAIL', verify('UT33', PRE, post, trace, ref['final_answer']))

    def test_two_unnumbered_activities(self):
        ref = json.loads((REFS/'UT29.json').read_text())
        post, trace = episode(ref)
        addition = ('\nEscape Room Challenge: Teams solve puzzles together under a time limit to practice communication and collaboration.\n'
                    'Volunteer Day: Colleagues work together at a local food bank to build team trust and help the community.\n')
        post['cloud_drive']['files']['3']['content'] = PRE['cloud_drive']['files']['3']['content'] + addition
        trace[-1]['args']['content'] = addition
        self.assertEqual('PASS', verify('UT29', PRE, post, trace, 'Added an escape room challenge and volunteer day.'))

    def test_extra_shared_id(self):
        ref = json.loads((REFS/'UT27.json').read_text())
        post, trace = episode(ref)
        self.assertEqual('FAIL', verify('UT27', PRE, post, trace, 'File IDs: 0, 4, and 5.'))


if __name__ == '__main__':
    unittest.main()
