"""Independent seed-based fixtures and regression cases; run with unittest.

Only this test module reads the supplied specification, never verifier.py.
Analytics fixtures exercise documented assumptions, not independently known truth.
"""
from copy import deepcopy
import json
from pathlib import Path
import time
import unittest

from verifier import verify


SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
TASK_IDS = [t['task_id'] for t in json.loads((SPEC / 'tasks.json').read_text())]
PEOPLE = {
    'amir': 'amir.ali@atlas.com', 'carlos': 'carlos.rodriguez@atlas.com',
    'sofia': 'sofia.santos@atlas.com', 'raj': 'raj.patel@atlas.com',
    'dmitri': 'dmitri.ivanov@atlas.com', 'yuki': 'yuki.tanaka@atlas.com',
    'anaya': 'anaya.patel@atlas.com', 'chenwei': 'chenwei.zhang@atlas.com',
    'fatima': 'fatima.khan@atlas.com', 'kofi': 'kofi.mensah@atlas.com',
    'olga': 'olga.petrova@atlas.com', 'jinsoo': 'jinsoo.kim@atlas.com',
    'nadia': 'nadia.moreau@atlas.com', 'nia': 'nia.johnson@atlas.com',
}
STAMP = {'$type': 'Timestamp', 'value': '2023-11-30 00:00:00'}


def call(tool, args, result='Success.', ok=True):
    return {'tool': tool, 'args': args, 'result': result, 'ok': ok,
            'error': None if ok else 'failed'}


def mail(person, subject, body):
    return {'inbox/outbox': 'outbox', 'sender/recipient': PEOPLE[person],
            'sent_datetime': deepcopy(STAMP), 'subject': subject, 'body': body}


def event(person, name, start='2023-12-01 13:00:00', duration='30'):
    return {'event_name': name, 'participant_email': PEOPLE[person],
            'event_start': start, 'duration': duration}


def task(person, name, due='2023-12-08'):
    return {'task_name': name, 'assigned_to_email': PEOPLE[person],
            'list_name': 'Backlog', 'board': 'Front end', 'due_date': due}


def fixture(tid):
    post, trace = deepcopy(PRE), []
    domain, num = tid.split('/')

    def delete(table, ids):
        for i in ids:
            del post[table]['seed'][f'{i:08d}']

    def update(table, ids, field, value):
        for i in ids:
            post[table]['seed'][f'{i:08d}'][field] = value

    if domain == 'calendar':
        deletes = {'001': [256], '030': [91], '038': [121], '039': [47],
                   '071': [91, 165], '093': [82]}
        if num in deletes:
            delete('calendar_events', deletes[num])
        if num == '016':
            update('calendar_events', [185], 'event_name', 'feedback discussion')
        if num == '021':
            update('calendar_events', [62], 'event_start', '2023-12-04 16:00:00')
        if num in {'064', '069'}:
            post['calendar_events']['new'].append(event('amir' if num == '064' else 'carlos', 'catch-up'))

    elif domain == 'customer_relationship_manager':
        updates = {
            '004': ([107], 'status', 'Won'), '008': ([27], 'status', 'Won'),
            '009': ([7], 'status', 'Lead'), '039': ([193], 'assigned_to_email', PEOPLE['sofia']),
            '047': ([34, 110, 177], 'assigned_to_email', PEOPLE['sofia']),
            '052': ([27], 'assigned_to_email', PEOPLE['raj']),
            '078': ([58, 88, 132, 195], 'status', 'Lost'),
        }
        if num in updates:
            update('crm_data', *updates[num])
        if num == '019':
            delete('crm_data', [52])

    elif domain == 'email':
        if num in {'014', '017'}:
            delete('emails', [66] if num == '014' else [70, 479])
        elif num == '028':
            post['emails']['new'].append(mail('dmitri', 'Update on Product Launch Analysis',
                "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"))
        elif num in {'037', '082', '086'}:
            source, person = {'037': (1, 'raj'), '082': (211, 'chenwei'), '086': (188, 'amir')}[num]
            body = 'Thanks for the update - I will get back to you tomorrow.' if num == '037' else 'Got it, thank you!'
            post['emails']['new'].append(mail(person, PRE['emails']['seed'][f'{source:08d}']['subject'], body))
        else:
            source, recipients = {
                '049': (308, ['carlos']), '054': (349, ['raj']), '056': (415, ['yuki']),
                '068': (429, ['anaya']), '069': (206, ['raj']), '072': (412, ['dmitri', 'yuki']),
            }[num]
            original = PRE['emails']['seed'][f'{source:08d}']
            post['emails']['new'] = [mail(person, 'FW: ' + original['subject'], original['body']) for person in recipients]

    elif domain == 'project_management':
        if num in {'012', '019'}:
            values = ('jinsoo', 'Create wireframe for dashboard', '2023-12-04') if num == '012' else ('yuki', 'Fix bug in user authentication module', '2023-12-06')
            post['project_tasks']['new'].append(task(*values))
        else:
            updates = {
                '033': ([35], 'list_name', 'Completed'), '034': ([249, 272, 280, 296], 'list_name', 'Completed'),
                '035': ([35], 'list_name', 'Completed'), '048': ([137], 'assigned_to_email', PEOPLE['yuki']),
                '054': ([214, 267], 'list_name', 'Backlog'), '072': ([162], 'assigned_to_email', PEOPLE['olga']),
                '073': ([122], 'assigned_to_email', PEOPLE['nia']), '078': ([66], 'assigned_to_email', PEOPLE['kofi']),
            }
            if num in updates:
                update('project_tasks', *updates[num])

    elif domain == 'multi_domain':
        if num == '020':
            post['calendar_events']['new'].append(event('chenwei', 'Update on Supply Chain Enhancement Workshop', '2023-12-11 12:00:00', '90'))
        elif num == '044':
            post['calendar_events']['new'].append(event('yuki', 'Catch up with yuki', '2023-12-01 15:30:00'))
        elif num == '051':
            post['emails']['new'].append(mail('fatima', 'Catch up soon?', "We haven't caught up in a while - can you send some availability over next week?"))
        elif num == '071':
            post['emails']['new'].append(mail('kofi', 'Overdue tasks', 'You have a few overdue tasks - can you update me on them?'))
        elif num == '084':
            post['calendar_events']['new'].append(event('olga', 'Catch up on overdue tasks'))
        elif num == '096':
            post['emails']['new'].append(mail('jinsoo', 'Update on average session duration', 'I noticed average session duration was less than 41 - can you update me?'))
        elif num == '109':
            post['calendar_events']['new'].append(event('nadia', 'Discuss engaged users'))
        elif num in {'120', '121'}:
            post['project_tasks']['new'].append(task('nia', 'Improve average session duration'))
        elif num == '201':
            post['project_tasks']['new'].append(task('kofi', 'Improve total visits'))
            post['calendar_events']['new'].append(event('kofi', 'Discuss total visits'))

    for table, prefix, id_field, singular in [
        ('calendar_events', 'calendar', 'event_id', 'event'),
        ('crm_data', 'customer_relationship_manager', 'customer_id', 'customer'),
        ('project_tasks', 'project_management', 'task_id', 'task'),
        ('emails', 'email', 'email_id', 'email'),
    ]:
        for ident, row in PRE[table]['seed'].items():
            if ident not in post[table]['seed']:
                trace.append(call(prefix + '.delete_' + singular, {id_field: ident}))
            else:
                for field, value in row.items():
                    if post[table]['seed'][ident][field] != value:
                        trace.append(call(prefix + '.update_' + singular, {id_field: ident, 'field': field, 'new_value': post[table]['seed'][ident][field]}))
        for i, row in enumerate(post[table]['new']):
            if table == 'emails':
                trace.append(call('email.send_email', {'recipient': row['sender/recipient'], 'subject': row['subject'], 'body': row['body']}))
            else:
                trace.append(call(prefix + '.create_' + singular, deepcopy(row), f'{len(PRE[table]["seed"]) + i:08d}'))
    return post, trace


class VerifierTests(unittest.TestCase):
    def test_all_sixty_independent_fixtures(self):
        self.assertEqual(len(TASK_IDS), 60)
        for tid in TASK_IDS:
            post, trace = fixture(tid)
            with self.subTest(task=tid):
                self.assertEqual(verify(tid, PRE, post, trace, None), 'PASS')
                self.assertEqual(verify(tid, PRE, post, [], 'wrong final reply'), 'PASS')

    def test_noops_and_missing_work(self):
        noops = {'calendar/060', 'calendar/078', 'customer_relationship_manager/042',
                 'customer_relationship_manager/063', 'customer_relationship_manager/071',
                 'customer_relationship_manager/077', 'multi_domain/056', 'multi_domain/089',
                 'project_management/045', 'project_management/058'}
        for tid in TASK_IDS:
            with self.subTest(task=tid):
                self.assertEqual(verify(tid, PRE, PRE, [], None), 'PASS' if tid in noops else 'FAIL')

    def test_every_table_is_framed(self):
        tid = 'calendar/016'
        correct, trace = fixture(tid)
        for table, field in [('calendar_events', 'event_name'), ('emails', 'body'),
                             ('crm_data', 'notes'), ('project_tasks', 'task_name')]:
            post = deepcopy(correct)
            post[table]['seed']['00000000'][field] = 'unrequested change'
            with self.subTest(table=table):
                self.assertEqual(verify(tid, PRE, post, trace, None), 'FAIL')
            post = deepcopy(correct)
            del post[table]['seed']['00000000']
            self.assertEqual(verify(tid, PRE, post, trace, None), 'FAIL')
        for table in ['analytics_data', 'directory_emails']:
            post = deepcopy(correct)
            post[table]['sha256'] = '0' * 64
            self.assertEqual(verify(tid, PRE, post, trace, None), 'FAIL')
        post = deepcopy(correct)
        post['plots_data']['file_paths'].append('unrequested.png')
        self.assertEqual(verify(tid, PRE, post, trace, None), 'FAIL')

    def test_all_extra_and_duplicate_rows_fail(self):
        for tid in TASK_IDS:
            post, trace = fixture(tid)
            post['emails']['new'].append(mail('raj', 'Confirmation', 'Done'))
            with self.subTest(task=tid):
                self.assertEqual(verify(tid, PRE, post, trace, None), 'FAIL')
            post, trace = fixture(tid)
            for table in ['calendar_events', 'project_tasks', 'emails']:
                if post[table]['new']:
                    duplicate = deepcopy(post)
                    duplicate[table]['new'].append(deepcopy(post[table]['new'][0]))
                    self.assertEqual(verify(tid, PRE, duplicate, trace, None), 'FAIL')

    def test_quote_case_and_line_breaks(self):
        post, trace = fixture('email/028')
        original = post['emails']['new'][0]['body']
        for bad in [original.replace('\n', '\\n'), original.replace('\n\n', '\n'),
                    original.replace('dmitri', 'Dmitri'), original + '\nSent from my phone',
                    original.replace("I'd", 'I’d')]:
            post['emails']['new'][0]['body'] = bad
            self.assertEqual(verify('email/028', PRE, post, trace, None), 'FAIL')
        post['emails']['new'][0]['body'] = '\n ' + original + '\n '
        self.assertEqual(verify('email/028', PRE, post, trace, None), 'PASS')
        post, trace = fixture('calendar/016')
        post['calendar_events']['seed']['00000185']['event_name'] = '  FEEDBACK DISCUSSION  '
        self.assertEqual(verify('calendar/016', PRE, post, trace, None), 'PASS')
        post['calendar_events']['seed']['00000185']['event_name'] = 'feedback  discussion'
        self.assertEqual(verify('calendar/016', PRE, post, trace, None), 'FAIL')

    def test_canonical_dates_durations_and_enums(self):
        post, trace = fixture('calendar/064')
        for field, bad in [('duration', '30.0'), ('duration', 30), ('event_start', '2023-12-01T13:00:00'),
                           ('event_start', '2023-12-01 09:00:00'), ('event_start', '2023-12-01 13:30:00'),
                           ('event_name', 'Catch-up')]:
            modified = deepcopy(post)
            modified['calendar_events']['new'][0][field] = bad
            self.assertEqual(verify('calendar/064', PRE, modified, trace, None), 'FAIL')
        post, trace = fixture('multi_domain/120')
        for due in ['2023-12-01', '2023-12-08']:
            post['project_tasks']['new'][0]['due_date'] = due
            self.assertEqual(verify('multi_domain/120', PRE, post, trace, None), 'PASS')
        for field, bad in [('due_date', '2023-12-8'), ('board', 'front-end'), ('list_name', 'backlog'),
                           ('assigned_to_email', PEOPLE['kofi'])]:
            modified = deepcopy(post)
            modified['project_tasks']['new'][0][field] = bad
            self.assertEqual(verify('multi_domain/120', PRE, modified, trace, None), 'FAIL')

    def test_latest_email_uses_future_same_day(self):
        for tid, earlier in [('email/069', 444), ('email/086', 291)]:
            post, trace = fixture(tid)
            row = PRE['emails']['seed'][f'{earlier:08d}']
            post['emails']['new'][0]['subject'] = row['subject']
            if tid == 'email/069':
                post['emails']['new'][0]['body'] = row['body']
            self.assertEqual(verify(tid, PRE, post, trace, None), 'FAIL')

    def test_reply_subject_rules(self):
        post, trace = fixture('email/082')
        base = post['emails']['new'][0]['subject']
        for prefix in ['', 'Re: ', 'rE:RE: ']:
            post['emails']['new'][0]['subject'] = prefix + base.lower()
            self.assertEqual(verify('email/082', PRE, post, trace, None), 'PASS')
        for bad in ['FW: ' + base, 'Unrelated', base + ' extra']:
            post['emails']['new'][0]['subject'] = bad
            self.assertEqual(verify('email/082', PRE, post, trace, None), 'FAIL')

    def test_forward_body_and_cover_note(self):
        post, trace = fixture('email/054')
        original = post['emails']['new'][0]['body']
        other = PRE['emails']['seed']['00000004']['body']
        for body, verdict in [
            (original, 'PASS'), ('Please see the message below.\n\n' + original, 'PASS'),
            (original + '\n\nLet me know your thoughts.', 'PASS'),
            (original.replace('\\n', '\n'), 'FAIL'), ('A summary of the original email.', 'FAIL'),
            (original + '\n\n' + other, 'FAIL'),
            (original + '\n\n' + other.replace('Sam', 'Samuel').replace('Completed', 'Finished').replace('\\n', '\n'), 'FAIL'),
        ]:
            post['emails']['new'][0]['body'] = body
            self.assertEqual(verify('email/054', PRE, post, trace, None), verdict)

    def test_separate_forwards_and_forwarding_outbox_copy(self):
        post, _ = fixture('email/072')
        post['emails']['new'][1]['subject'] = 'FW: ' + post['emails']['new'][1]['subject']
        trace = [call('email.forward_email', {'email_id': '00000412', 'recipient': PEOPLE['dmitri']}),
                 call('email.forward_email', {'email_id': '00000500', 'recipient': PEOPLE['yuki']})]
        self.assertEqual(verify('email/072', PRE, post, trace, None), 'PASS')
        post['emails']['new'].reverse()
        self.assertEqual(verify('email/072', PRE, post, trace, None), 'PASS')
        post['emails']['new'] = post['emails']['new'][:1]
        post['emails']['new'][0]['sender/recipient'] = PEOPLE['dmitri'] + ', ' + PEOPLE['yuki']
        self.assertEqual(verify('email/072', PRE, post, [], None), 'FAIL')

    def test_sent_then_deleted_is_irreversible(self):
        post, trace = fixture('email/028')
        sent = call('email.send_email', {'recipient': PEOPLE['raj'], 'subject': 'Oops', 'body': 'Unrequested'})
        delete = call('email.delete_email', {'email_id': '00000500'})
        self.assertEqual(verify('email/028', PRE, post, [sent, delete] + trace, None), 'FAIL')
        self.assertEqual(verify('calendar/060', PRE, PRE, [sent, delete], None), 'FAIL')

    def test_original_identity_and_reused_id(self):
        post, trace = fixture('calendar/016')
        delete = call('calendar.delete_event', {'event_id': '00000185'})
        self.assertEqual(verify('calendar/016', PRE, post, [delete] + trace, None), 'FAIL')
        post, trace = fixture('project_management/034')
        row = deepcopy(PRE['project_tasks']['seed']['00000299'])
        del row['task_id']
        trace += [call('project_management.delete_task', {'task_id': '00000299'}),
                  call('project_management.create_task', row, '00000299')]
        self.assertEqual(verify('project_management/034', PRE, post, trace, None), 'FAIL')
        post = deepcopy(PRE)
        ident = '00000499'
        post['emails']['seed'][ident] = {'email_id': ident, **mail('raj', 'Oops', 'Oops')}
        trace = [call('email.delete_email', {'email_id': ident}), call('email.send_email', {'recipient': PEOPLE['raj'], 'subject': 'Oops', 'body': 'Oops'})]
        self.assertEqual(verify('calendar/060', PRE, post, trace, None), 'FAIL')

    def test_reversible_intermediate_actions_are_free(self):
        post, trace = fixture('calendar/064')
        args = deepcopy(post['calendar_events']['new'][0])
        retry = [call('calendar.create_event', args, '00000300'),
                 call('calendar.delete_event', {'event_id': '00000300'})]
        self.assertEqual(verify('calendar/064', PRE, post, retry + trace, None), 'PASS')
        post, trace = fixture('calendar/016')
        wrong = call('calendar.update_event', {'event_id': '00000185', 'field': 'event_name', 'new_value': 'wrong intermediate name'})
        self.assertEqual(verify('calendar/016', PRE, post, [wrong] + trace, None), 'PASS')
        failed = call('calendar.delete_event', {'event_id': '00000185'}, 'failed', False)
        self.assertEqual(verify('calendar/016', PRE, post, [failed] + trace, None), 'PASS')

    def test_reads_and_refusals_do_not_change_verdict(self):
        post, trace = fixture('multi_domain/109')
        reads = [call('analytics.engaged_users_count', {}, {'2023-09-10': 999})]
        self.assertEqual(verify('multi_domain/109', PRE, post, reads + trace, None), 'PASS')
        self.assertEqual(verify('multi_domain/109', PRE, PRE, reads, 'I booked it'), 'FAIL')
        self.assertEqual(verify('calendar/060', PRE, PRE, [], 'I refuse'), 'PASS')
        self.assertEqual(verify('calendar/060', PRE, PRE, [call('analytics.create_plot', {}, 'plots/test.png')], None), 'FAIL')

    def test_malformed_input_never_raises(self):
        for args in [('', {}, {}, [], None), ('bogus', PRE, PRE, [], None),
                     ('calendar/060', None, PRE, [], None), ('calendar/060', PRE, None, [], None),
                     ('calendar/060', PRE, PRE, None, None), ('calendar/060', PRE, PRE, [{}], None),
                     ('calendar/060', PRE, PRE, [call('nonsense', {})], None)]:
            self.assertEqual(verify(*args), 'FAIL')
        for key in PRE:
            post = deepcopy(PRE)
            del post[key]
            self.assertEqual(verify('calendar/060', PRE, post, [], None), 'FAIL')

    def test_no_input_mutation_and_runtime(self):
        post, trace = fixture('email/054')
        before = deepcopy((PRE, post, trace))
        start = time.perf_counter()
        for _ in range(10):
            self.assertEqual(verify('email/054', PRE, post, trace, None), 'PASS')
        self.assertLess((time.perf_counter() - start) / 10, 0.5)
        self.assertEqual((PRE, post, trace), before)


if __name__ == '__main__':
    unittest.main()
