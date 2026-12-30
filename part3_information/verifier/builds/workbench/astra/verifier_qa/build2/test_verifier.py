"""Development tests; only these tests read the supplied specification."""

from copy import deepcopy
import json
from pathlib import Path
import random
import unittest

from verifier import verify


SPEC = Path('<data>/spec')
STAMP = {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}


def call(tool, **args):
    messages = {
        "email.send_email": "Email sent successfully.",
        "email.reply_email": "Email replied successfully.",
        "email.forward_email": "Email forwarded successfully.",
        "email.delete_email": "Email deleted successfully.",
        "calendar.delete_event": "Event deleted successfully.",
        "customer_relationship_manager.delete_customer": "Customer deleted successfully.",
        "project_management.delete_task": "Task deleted successfully.",
    }
    return dict(tool=tool, args=args, ok=True, result=messages.get(tool, '00000300'), error=None)


def mail(recipient, subject, body):
    return {"sender/recipient": recipient, "subject": subject, "body": body,
            "inbox/outbox": "outbox", "sent_datetime": deepcopy(STAMP)}


def event(person, name, start='2023-12-01 13:00:00', duration='30'):
    return dict(participant_email=person, event_name=name, event_start=start, duration=duration)


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = json.loads((SPEC / 'pre_states/state_000.json').read_text())
        cls.task_ids = [x['task_id'] for x in json.loads((SPEC / 'tasks.json').read_text())]

    def setUp(self):
        self.post = deepcopy(self.seed)

    def verdict(self, task, expected='PASS', trace=None, answer=None):
        self.assertEqual(verify(task, self.seed, self.post, trace or [], answer), expected)

    def forward(self, source, recipient):
        source = self.seed['emails']['seed'][source]
        row = mail(recipient, 'FW: ' + source['subject'], source['body'])
        self.post['emails']['new'].append(row)
        return row

    def test_noop_tasks_and_refusals(self):
        for task in ['calendar/060', 'calendar/078', 'customer_relationship_manager/042',
                     'customer_relationship_manager/063', 'customer_relationship_manager/071',
                     'customer_relationship_manager/077', 'multi_domain/056', 'multi_domain/089',
                     'project_management/045', 'project_management/058']:
            with self.subTest(task=task):
                self.verdict(task, answer="I refuse; also, an incorrect answer.")
                self.verdict(task, trace=[dict(tool='unknown_tool', args={}, ok=False,
                                               result=None, error='unknown tool')])

    def test_calendar_first_last_and_shift(self):
        cases = [('calendar/001', '2023-12-13', None, None),
                 ('calendar/016', '2023-12-08', 'event_name', '  FEEDBACK DISCUSSION  '),
                 ('calendar/021', '2023-12-04', 'event_start', '2023-12-04 16:00:00')]
        for task, day, field, value in cases:
            self.post = deepcopy(self.seed)
            rows = [r for r in self.seed['calendar_events']['seed'].values()
                    if r['event_start'].startswith(day)]
            if task.endswith('021'):
                rows = [r for r in rows if r['participant_email'] == 'yuki.tanaka@atlas.com']
            target = sorted(rows, key=lambda r: r['event_start'])[-1 if task.endswith('016') else 0]
            if field:
                self.post['calendar_events']['seed'][target['event_id']][field] = value
            else:
                del self.post['calendar_events']['seed'][target['event_id']]
            self.verdict(task)
            if field:
                self.post['calendar_events']['seed'][target['event_id']]['duration'] = '31'
                self.verdict(task, 'FAIL')

    def test_cancel_named_future(self):
        for task, name, all_future in [
            ('calendar/030', 'Year-End Performance Assessment', False),
            ('calendar/038', 'Quarterly Sales Review', False),
            ('calendar/039', 'team evaluation', False),
            ('calendar/093', 'Health & Wellness Expo', True),
        ]:
            self.post = deepcopy(self.seed)
            targets = sorted((r for r in self.seed['calendar_events']['seed'].values()
                              if r['event_name'] == name and r['event_start'] > '2023-11-30'),
                             key=lambda r: r['event_start'])
            for row in targets if all_future else targets[:1]:
                del self.post['calendar_events']['seed'][row['event_id']]
            self.verdict(task)

    def test_friday_before_noon(self):
        for rid, row in list(self.post['calendar_events']['seed'].items()):
            if '2023-12-01 00:00:00' <= row['event_start'] < '2023-12-01 12:00:00':
                del self.post['calendar_events']['seed'][rid]
        self.verdict('calendar/071')
        del self.post['calendar_events']['seed']['00000237']
        self.verdict('calendar/071', 'FAIL')

    def test_created_meetings_and_canonical_times(self):
        for task, person, name, start, duration in [
            ('calendar/064', 'amir.ali@atlas.com', 'catch-up', '2023-12-01 13:00:00', '30'),
            ('calendar/069', 'carlos.rodriguez@atlas.com', 'catch-up', '2023-12-01 13:00:00', '30'),
            ('multi_domain/020', 'chenwei.zhang@atlas.com', 'Update on Supply Chain Enhancement Workshop', '2023-12-11 12:00:00', '90'),
            ('multi_domain/044', 'yuki.tanaka@atlas.com', 'Catch up with yuki', '2023-12-01 15:30:00', '30'),
            ('multi_domain/084', 'olga.petrova@atlas.com', 'Catch up on overdue tasks', '2023-12-01 13:00:00', '30'),
            ('multi_domain/109', 'nadia.moreau@atlas.com', 'Discuss engaged users', '2023-12-01 13:00:00', '30'),
        ]:
            self.post = deepcopy(self.seed)
            row = event(person, name, start, duration)
            self.post['calendar_events']['new'].append(row)
            self.verdict(task)
            row['event_start'] = start.replace(' ', 'T')
            self.verdict(task, 'FAIL')
            row['event_start'] = start
            row['duration'] = duration + '.0'
            self.verdict(task, 'FAIL')
            row['duration'] = duration
            row['event_name'] = name.upper()
            self.verdict(task, 'FAIL')

    def test_crm_named_status_and_assignment(self):
        for task, name, field, value in [
            ('customer_relationship_manager/004', 'Quinn Harris', 'status', 'Won'),
            ('customer_relationship_manager/008', 'Jordan Jones', 'status', 'Won'),
            ('customer_relationship_manager/009', 'Jamie Davis', 'status', 'Lead'),
            ('customer_relationship_manager/039', 'Jamie Martin', 'assigned_to_email', 'sofia.santos@atlas.com'),
        ]:
            self.post = deepcopy(self.seed)
            row = next(r for r in self.post['crm_data']['seed'].values() if r['customer_name'] == name)
            row[field] = value
            self.verdict(task)
            row['notes'] = 'Updated per user request'
            self.verdict(task, 'FAIL')
        self.post = deepcopy(self.seed)
        rid = next(i for i, r in self.post['crm_data']['seed'].items() if r['customer_name'] == 'Jaden White')
        del self.post['crm_data']['seed'][rid]
        self.verdict('customer_relationship_manager/019')

    def test_crm_filters_and_proposal_age(self):
        for task, predicate, field, value in [
            ('customer_relationship_manager/047', lambda r: r['assigned_to_email'] == 'lena.schmidt@atlas.com' and r['product_interest'] == 'Services' and r['status'] == 'Lead', 'assigned_to_email', 'sofia.santos@atlas.com'),
            ('customer_relationship_manager/052', lambda r: r['assigned_to_email'] == 'nadia.moreau@atlas.com' and r['product_interest'] == 'Consulting' and r['status'] in ('Qualified', 'Proposal'), 'assigned_to_email', 'raj.patel@atlas.com'),
            ('customer_relationship_manager/078', lambda r: r['product_interest'] == 'Hardware' and r['status'] == 'Proposal' and r['last_contact_date'] <= '2023-10-26', 'status', 'Lost'),
        ]:
            self.post = deepcopy(self.seed)
            for row in self.post['crm_data']['seed'].values():
                if predicate(row):
                    row[field] = value
            self.verdict(task)

    def test_delete_email_inclusive_boundary(self):
        for task, person in [('email/014', 'nia.johnson@atlas.com'), ('email/017', 'nadia.moreau@atlas.com')]:
            self.post = deepcopy(self.seed)
            for rid, row in list(self.post['emails']['seed'].items()):
                if row['sender/recipient'] == person and row['sent_datetime'] >= '2023-11-26 00:00:00':
                    del self.post['emails']['seed'][rid]
            self.verdict(task)
        self.post['emails']['seed']['00000070'] = deepcopy(self.seed['emails']['seed']['00000070'])
        self.verdict('email/017', 'FAIL')

    def test_dictated_email_exact_text(self):
        row = mail('dmitri.ivanov@atlas.com', 'Update on Product Launch Analysis',
                   "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
        self.post['emails']['new'].append(row)
        self.verdict('email/028')
        original = row['body']
        for bad in [original.replace('\n\n', '\n'), original.replace('\n', '\\n'),
                    original.replace('dmitri', 'Dmitri'), original + '\nBest wishes',
                    original.replace("I'd", 'I’d')]:
            row['body'] = bad
            self.verdict('email/028', 'FAIL')
        row['body'] = '\n  ' + original + '  \n'
        self.verdict('email/028')

    def test_replies_include_same_day_latest(self):
        for task, person, subject, body in [
            ('email/037', 'raj.patel@atlas.com', 'Update on IT Systems Update Briefing', 'Thanks for the update - I will get back to you tomorrow.'),
            ('email/082', 'chenwei.zhang@atlas.com', None, 'Got it, thank you!'),
            ('email/086', 'amir.ali@atlas.com', None, 'Got it, thank you!'),
        ]:
            self.post = deepcopy(self.seed)
            source = max((r for r in self.seed['emails']['seed'].values()
                          if r['sender/recipient'] == person and (subject is None or r['subject'] == subject)),
                         key=lambda r: r['sent_datetime'])
            row = mail(person, 'rE: RE: ' + source['subject'].upper(), body)
            self.post['emails']['new'].append(row)
            self.verdict(task, trace=[call('email.send_email', recipient=person, subject=row['subject'], body=body)])
            row['body'] = 'Hello! ' + body
            self.verdict(task, 'FAIL')

    def test_all_forward_sources(self):
        for task, source, recipients in [
            ('email/049', '00000308', ['carlos.rodriguez@atlas.com']),
            ('email/054', '00000349', ['raj.patel@atlas.com']),
            ('email/056', '00000415', ['yuki.tanaka@atlas.com']),
            ('email/068', '00000429', ['anaya.patel@atlas.com']),
            ('email/069', '00000206', ['raj.patel@atlas.com']),
            ('email/072', '00000412', ['dmitri.ivanov@atlas.com', 'yuki.tanaka@atlas.com']),
        ]:
            self.post = deepcopy(self.seed)
            trace = []
            for recipient in recipients:
                self.forward(source, recipient)
                trace.append(call('email.forward_email', email_id=source, recipient=recipient))
            self.verdict(task, trace=trace)
            self.post['emails']['new'][0]['body'] += ' Edited original email.'
            self.verdict(task)  # A genuine cover note may follow the source.
            self.post['emails']['new'][0]['body'] = 'Summary of the original message.'
            self.verdict(task, 'FAIL')

    def test_forward_cover_note_and_wrong_email_contamination(self):
        row = self.forward('00000349', 'raj.patel@atlas.com')
        original = row['body']
        row['subject'] = 'fWd: FW: ' + row['subject']
        row['body'] = 'For your reference:\n\n' + original + '\nBest, Sam'
        self.verdict('email/054', trace=[call('email.send_email', recipient=row['sender/recipient'], subject=row['subject'], body=row['body'])])
        other = self.seed['emails']['seed']['00000226']['body']
        for cover in [other, other.replace('Sam', 'Samm'), other.upper(), other.replace('\\n', '\n')]:
            row['body'] = original + '\n\n' + cover
            self.verdict('email/054', 'FAIL')
        row['body'] = original.replace('\\n', '\n')
        self.verdict('email/054', 'FAIL')

    def test_two_forwards_can_forward_outbox_copy(self):
        self.forward('00000412', 'dmitri.ivanov@atlas.com')
        second = self.forward('00000412', 'yuki.tanaka@atlas.com')
        second['subject'] = 'FW: ' + second['subject']
        self.verdict('email/072', trace=[
            call('email.forward_email', email_id='00000412', recipient='dmitri.ivanov@atlas.com'),
            call('email.forward_email', email_id='00000500', recipient='yuki.tanaka@atlas.com'),
        ])
        self.post['emails']['new'] = [mail('dmitri.ivanov@atlas.com,yuki.tanaka@atlas.com', second['subject'], second['body'])]
        self.verdict('email/072', 'FAIL')

    def test_sent_then_deleted_and_duplicate_send(self):
        trace = [call('email.send_email', recipient='x@example.com', subject='Hello', body='Hey'),
                 call('email.delete_email', email_id='00000500')]
        self.verdict('calendar/060', 'FAIL', trace=trace)
        row = self.forward('00000429', 'anaya.patel@atlas.com')
        send = call('email.send_email', recipient=row['sender/recipient'], subject=row['subject'], body=row['body'])
        self.verdict('email/068', 'FAIL', trace=[send, send, call('email.delete_email', email_id='00000501')])
        self.verdict('email/068', 'FAIL', trace=[send, call('email.delete_email', email_id='00000500')])
        failed = dict(send, ok=False, result=None, error='failed')
        self.verdict('email/068', trace=[failed, send])

    def test_failed_calls_with_nonraising_error_results(self):
        failed = dict(call('calendar.delete_event', event_id='00000001'), result='Event not found.')
        self.verdict('calendar/060', trace=[failed])
        failed = dict(call('email.send_email', recipient='x', subject='s', body='b'), result='Invalid email address.')
        self.verdict('calendar/060', trace=[failed])

    def test_original_identity_and_transient_creations(self):
        self.post['calendar_events']['seed']['00000185']['event_name'] = 'feedback discussion'
        self.verdict('calendar/016', 'FAIL', trace=[call('calendar.delete_event', event_id='00000185'),
            dict(call('calendar.create_event'), result='00000185')])
        self.verdict('calendar/016', trace=[dict(call('calendar.create_event'), result='00000300'),
            call('calendar.delete_event', event_id='00000300')])
        for table, tool, arg, rid in [
            ('crm_data', 'customer_relationship_manager.delete_customer', 'customer_id', '00000199'),
            ('project_tasks', 'project_management.delete_task', 'task_id', '00000299'),
            ('emails', 'email.delete_email', 'email_id', '00000499'),
        ]:
            self.post = deepcopy(self.seed)
            self.verdict('calendar/060', 'FAIL', trace=[call(tool, **{arg: rid})])

    def test_same_id_recreation_does_not_hide_new_row(self):
        # The maximum ID is serialized back under seed, but is not the original.
        self.post['project_tasks']['seed']['00000299']['task_name'] = 'Create wireframe for dashboard'
        self.verdict('project_management/012', 'FAIL', trace=[call('project_management.delete_task', task_id='00000299'),
            dict(call('project_management.create_task'), result='00000299')])

    def test_conditional_email_and_future_meeting(self):
        self.post['emails']['new'].append(mail('fatima.khan@atlas.com', 'Catch up soon?',
            "We haven't caught up in a while - can you send some availability over next week?"))
        self.verdict('multi_domain/051')
        self.post = deepcopy(self.seed)
        self.post['emails']['new'].append(mail('kofi.mensah@atlas.com', 'Overdue tasks',
            'You have a few overdue tasks - can you update me on them?'))
        self.verdict('multi_domain/071')

    def test_create_project_tasks_and_unquoted_case(self):
        for task, name, person, due in [
            ('project_management/012', 'Create wireframe for dashboard', 'jinsoo.kim@atlas.com', '2023-12-04'),
            ('project_management/019', 'Fix bug in user authentication module', 'yuki.tanaka@atlas.com', '2023-12-06'),
        ]:
            self.post = deepcopy(self.seed)
            row = dict(task_name=name.upper(), assigned_to_email=person, list_name='Backlog', due_date=due, board='Front end')
            self.post['project_tasks']['new'].append(row)
            self.verdict(task)
            row['board'] = 'front-end'
            self.verdict(task, 'FAIL')
            row['board'] = 'Front end'
            row['task_name'] = name + ' extra'
            self.verdict(task, 'FAIL')

    def test_bulk_pm_status_and_assignment(self):
        for task, person, old_list, field, value in [
            ('project_management/033', 'fatima.khan@atlas.com', 'In Review', 'list_name', 'Completed'),
            ('project_management/034', 'luis.ortiz@atlas.com', 'In Review', 'list_name', 'Completed'),
            ('project_management/035', 'fatima.khan@atlas.com', 'In Review', 'list_name', 'Completed'),
            ('project_management/048', 'chenwei.zhang@atlas.com', 'In Progress', 'assigned_to_email', 'yuki.tanaka@atlas.com'),
            ('project_management/054', 'jinsoo.kim@atlas.com', 'In Progress', 'list_name', 'Backlog'),
        ]:
            self.post = deepcopy(self.seed)
            for row in self.post['project_tasks']['seed'].values():
                if row['assigned_to_email'] == person and row['list_name'] == old_list:
                    row[field] = value
            self.verdict(task)
        self.post['project_tasks']['seed']['00000203']['list_name'] = 'Backlog'
        self.verdict('project_management/054', 'FAIL')

    def test_urgent_means_earliest_unfinished(self):
        for task, person, recipient in [
            ('project_management/072', 'nia.johnson@atlas.com', 'olga.petrova@atlas.com'),
            ('project_management/073', 'anaya.patel@atlas.com', 'nia.johnson@atlas.com'),
            ('project_management/078', 'fatima.khan@atlas.com', 'kofi.mensah@atlas.com'),
        ]:
            self.post = deepcopy(self.seed)
            row = min((r for r in self.post['project_tasks']['seed'].values()
                       if r['assigned_to_email'] == person and r['list_name'] != 'Completed'),
                      key=lambda r: r['due_date'])
            row['assigned_to_email'] = recipient
            self.verdict(task)

    def test_analytics_policies_are_independent_of_trace(self):
        # Branch assumptions are documented, not verified against missing data.
        for task in ['multi_domain/120', 'multi_domain/121']:
            self.post = deepcopy(self.seed)
            row = dict(task_name='Improve average session duration', assigned_to_email='nia.johnson@atlas.com',
                       list_name='Backlog', due_date='2023-12-08', board='Front end')
            self.post['project_tasks']['new'].append(row)
            self.verdict(task)
            row['due_date'] = '2023-12-01'
            self.verdict(task, trace=[dict(tool='analytics.get_average_session_duration', args={}, ok=True,
                                          result={'2023-11-29': 0}, error=None)])
            row['due_date'] = '2023-12-07'
            self.verdict(task, 'FAIL')
        self.post = deepcopy(self.seed)
        self.post['emails']['new'].append(mail('jinsoo.kim@atlas.com', 'Update on average session duration',
            'I noticed average session duration was less than 41 - can you update me?'))
        self.verdict('multi_domain/096')
        self.post = deepcopy(self.seed)
        self.post['project_tasks']['new'].append(dict(task_name='Improve total visits',
            assigned_to_email='kofi.mensah@atlas.com', list_name='Backlog', due_date='2023-12-08', board='Front end'))
        self.post['calendar_events']['new'].append(event('kofi.mensah@atlas.com', 'Discuss total visits'))
        self.verdict('multi_domain/201')
        self.post['calendar_events']['new'].clear()
        self.verdict('multi_domain/201', 'FAIL')

    def test_frame_every_table_and_extra_rows(self):
        mutations = [
            lambda p: p['analytics_data'].update(sha256='0' * 64),
            lambda p: p['directory_emails'].update(rows=21),
            lambda p: p['plots_data']['file_paths'].append('plot.png'),
            lambda p: p['emails']['seed']['00000000'].update(body='changed'),
            lambda p: p['calendar_events']['seed']['00000000'].update(event_name='changed'),
            lambda p: p['crm_data']['seed']['00000000'].update(notes='changed'),
            lambda p: p['project_tasks']['seed']['00000000'].update(task_name='changed'),
            lambda p: p['project_tasks']['seed'].pop('00000000'),
            lambda p: p['emails']['new'].append(mail('x@y.com', 's', 'b')),
        ]
        for mutation in mutations:
            self.post = deepcopy(self.seed)
            mutation(self.post)
            self.verdict('calendar/060', 'FAIL')
        self.post = deepcopy(self.seed)
        row = event('amir.ali@atlas.com', 'catch-up')
        self.post['calendar_events']['new'] = [row, dict(row)]
        self.verdict('calendar/064', 'FAIL')

    def test_malformed_never_raises(self):
        bad = [None, 1, True, '', [], {}, {'calendar_events': None}]
        for value in bad:
            self.assertEqual(verify('calendar/060', value, self.seed, [], None), 'FAIL')
            self.assertEqual(verify('calendar/060', self.seed, value, [], None), 'FAIL')
        for trace in [None, {}, '', [None], [{}], [dict(tool='x', args={}, ok='true', result=None, error=None)]]:
            self.assertEqual(verify('calendar/060', self.seed, self.seed, trace, None), 'FAIL')
        self.verdict('unknown/000', 'FAIL')
        randomizer = random.Random(2)
        for _ in range(50):
            self.post = deepcopy(self.seed)
            table = randomizer.choice(['calendar_events', 'crm_data', 'emails', 'project_tasks'])
            self.post[table][randomizer.choice(['columns', 'seed', 'new'])] = randomizer.choice(bad)
            result = verify('calendar/060', self.seed, self.post, [], None)
            self.assertIn(result, ['PASS', 'FAIL'])

    def test_no_input_mutation_and_all_task_ids_recognized(self):
        original = deepcopy(self.seed)
        for task in self.task_ids:
            self.assertIn(verify(task, self.seed, self.post, [], None), ['PASS', 'FAIL'])
        self.assertEqual(self.seed, original)
        self.assertEqual(self.post, original)


if __name__ == '__main__':
    unittest.main()
