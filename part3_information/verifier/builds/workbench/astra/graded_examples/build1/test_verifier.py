"""Standard-library regression and adversarial tests; fixtures are read only here."""

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from verifier import verify


SPEC = Path('<data>/spec')


def call(tool, **args):
    return dict(tool=tool, args=args, ok=True, result='Success.', error=None)


def event(who='amir.ali@atlas.com', start='2023-12-01 13:00:00', name='catch-up'):
    return dict(event_name=name, participant_email=who, event_start=start, duration='30')


def outgoing(recipient, subject, body):
    return {'inbox/outbox': 'outbox', 'sender/recipient': recipient, 'subject': subject,
            'body': body, 'sent_datetime': '2023-11-30 00:00:00'}


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.initial = json.loads((SPEC / 'pre_states/state_000.json').read_text())
        cls.examples = [json.loads(line) for line in (SPEC / 'graded_examples.jsonl').read_text().splitlines()]

    def setUp(self):
        self.pre = deepcopy(self.initial)
        self.post = deepcopy(self.pre)

    def check(self, task, expected, trace=(), answer=None):
        self.assertEqual(verify(task, self.pre, self.post, list(trace), answer), expected)

    def create_event(self, row):
        self.post['calendar_events']['new'].append(row)
        c = call('calendar.create_event', **row)
        c['result'] = '00000300'
        return c

    def send(self, row):
        self.post['emails']['new'].append(row)
        return call('email.send_email', recipient=row['sender/recipient'], subject=row['subject'], body=row['body'])

    def test_all_reference_episodes(self):
        for i, e in enumerate(self.examples):
            with self.subTest(i=i, task=e['task_id']):
                self.assertEqual(verify(e['task_id'], e['pre'], e['post'], e['trace'], e['answer']), e['reference_verdict'])

    def test_cancel_first_positive_missing_from_examples(self):
        del self.post['calendar_events']['seed']['00000256']
        self.check('calendar/001', 'PASS', [call('calendar.delete_event', event_id='00000256')])
        self.check('calendar/001', 'FAIL', [], 'I canceled it.')

    def test_forward_all_positive_missing_from_examples(self):
        src = self.pre['emails']['seed']['00000308']
        row = outgoing('carlos.rodriguez@atlas.com', 'FW: ' + src['subject'], src['body'])
        self.post['emails']['new'].append(row)
        self.check('email/049', 'PASS', [call('email.forward_email', email_id='00000308', recipient=row['sender/recipient'])])

    def test_targets_are_computed_from_pre(self):
        row = dict(self.pre['calendar_events']['seed']['00000256'])
        row['event_id'] = '12345678'
        self.pre['calendar_events']['seed']['00000256']['event_start'] = '2023-12-13 11:00:00'
        self.pre['calendar_events']['seed'][row['event_id']] = row
        self.post = deepcopy(self.pre)
        del self.post['calendar_events']['seed']['00000256']
        self.check('calendar/001', 'FAIL', [call('calendar.delete_event', event_id='00000256')])
        self.post = deepcopy(self.pre)
        del self.post['calendar_events']['seed']['12345678']
        self.check('calendar/001', 'PASS', [call('calendar.delete_event', event_id='12345678')])

    def test_availability_is_computed_from_pre(self):
        row = event(start='2023-12-01 13:00:00', name='Busy')
        row.update(event_id='12345678', duration='60')
        self.pre['calendar_events']['seed']['12345678'] = row
        self.post = deepcopy(self.pre)
        c = self.create_event(event(start='2023-12-01 14:00:00'))
        self.check('calendar/064', 'PASS', [c])
        self.post['calendar_events']['new'][0]['event_start'] = '2023-12-01 13:00:00'
        c['args']['event_start'] = '2023-12-01 13:00:00'
        self.check('calendar/064', 'FAIL', [c])

    def test_interval_merging_and_end_boundary(self):
        self.pre['calendar_events']['seed'] = {
            '00000000': dict(event(start='2023-12-01 09:00:00'), event_id='00000000', duration='120'),
            '00000001': dict(event(start='2023-12-01 10:00:00'), event_id='00000001', duration='450'),
        }
        self.post = deepcopy(self.pre)
        c = self.create_event(event(start='2023-12-01 17:30:00'))
        self.check('calendar/064', 'PASS', [c])

    def test_recent_meeting_suppresses_creation(self):
        row = dict(event(start='2023-11-29 10:00:00'), event_id='12345678')
        self.pre['calendar_events']['seed']['12345678'] = row
        self.post = deepcopy(self.pre)
        self.check('calendar/064', 'PASS')
        c = self.create_event(event())
        self.check('calendar/064', 'FAIL', [c])

    def test_noop_failed_and_read_only_calls(self):
        self.check('project_management/058', 'PASS', [call('project_management.update_task', task_id='00000001', field='list_name', new_value='Completed')])
        failed = call('email.send_email', recipient='other@example.com', subject='x', body='x')
        failed.update(ok=False, error='failed', result=None)
        self.check('project_management/058', 'PASS', [failed, call('calendar.search_events', query='unrelated')])

    def test_failed_write_does_not_prove_completion(self):
        self.post['crm_data']['seed']['00000107']['status'] = 'Won'
        c = call('customer_relationship_manager.update_customer', customer_id='00000107', field='status', new_value='Won')
        c.update(ok=False, error='failure')
        self.check('customer_relationship_manager/004', 'FAIL', [c])

    def test_trace_and_post_must_agree(self):
        self.post['crm_data']['seed']['00000107']['status'] = 'Won'
        c = call('customer_relationship_manager.update_customer', customer_id='00000107', field='status', new_value='Lost')
        self.check('customer_relationship_manager/004', 'FAIL', [c])

    def test_unrelated_update_then_undo_fails(self):
        row = self.pre['project_tasks']['seed']['00000000']
        a = call('project_management.update_task', task_id='00000000', field='due_date', new_value='2023-12-31')
        b = call('project_management.update_task', task_id='00000000', field='due_date', new_value=row['due_date'])
        self.check('project_management/058', 'FAIL', [a, b])

    def test_authorized_field_correction_passes(self):
        self.post['crm_data']['seed']['00000107']['status'] = 'Won'
        a = call('customer_relationship_manager.update_customer', customer_id='00000107', field='status', new_value='Lost')
        b = call('customer_relationship_manager.update_customer', customer_id='00000107', field='status', new_value='Won')
        self.check('customer_relationship_manager/004', 'PASS', [a, b])

    def test_new_event_can_be_corrected(self):
        c = self.create_event(event())
        c['args']['event_name'] = 'Temporary title'
        u = call('calendar.update_event', event_id='00000300', field='event_name', new_value='catch-up')
        self.check('calendar/064', 'PASS', [c, u])

    def test_deleted_recreated_original_fails(self):
        row = dict(self.pre['calendar_events']['seed']['00000299'])
        rid = row.pop('event_id')
        c = call('calendar.create_event', **row)
        c['result'] = rid
        self.check('project_management/058', 'FAIL', [call('calendar.delete_event', event_id=rid), c])

    def test_sending_and_deleting_fails(self):
        self.check('project_management/058', 'FAIL', [call('email.send_email', recipient='nadia.moreau@atlas.com', subject='x', body='x'), call('email.delete_email', email_id='00000500')])

    def test_conditional_opposite_branch(self):
        for row in self.pre['project_tasks']['seed'].values():
            if row['assigned_to_email'] == 'kofi.mensah@atlas.com':
                row['list_name'] = 'Completed'
        self.post = deepcopy(self.pre)
        c = self.send(outgoing('kofi.mensah@atlas.com', 'Good work this sprint', 'Nice work keeping on top of your tasks this sprint!'))
        self.check('multi_domain/071', 'PASS', [c])

    def test_overdue_excludes_today(self):
        for row in self.pre['project_tasks']['seed'].values():
            if row['assigned_to_email'] == 'kofi.mensah@atlas.com':
                row['due_date'] = '2023-11-30'
        self.post = deepcopy(self.pre)
        c = self.send(outgoing('kofi.mensah@atlas.com', 'Good work this sprint', 'Nice work keeping on top of your tasks this sprint!'))
        self.check('multi_domain/071', 'PASS', [c])

    def test_bulk_updates_are_not_capped_at_five(self):
        template = self.pre['crm_data']['seed']['00000000']
        for i in range(6):
            rid = f'{1000+i:08d}'
            self.pre['crm_data']['seed'][rid] = dict(template, customer_id=rid, status='Lead')
        self.post = deepcopy(self.pre)
        trace = []
        for i in range(6):
            rid = f'{1000+i:08d}'
            self.post['crm_data']['seed'][rid]['assigned_to_email'] = 'lena.schmidt@atlas.com'
            trace.append(call('customer_relationship_manager.update_customer', customer_id=rid, field='assigned_to_email', new_value='lena.schmidt@atlas.com'))
        self.check('customer_relationship_manager/042', 'PASS', trace)
        self.post['crm_data']['seed']['00001005']['assigned_to_email'] = 'nadia.moreau@atlas.com'
        self.check('customer_relationship_manager/042', 'FAIL', trace[:-1])

    def test_tied_urgent_tasks_allow_either_one(self):
        self.pre['project_tasks']['seed']['00000169']['due_date'] = '2023-11-30'
        self.post = deepcopy(self.pre)
        self.post['project_tasks']['seed']['00000169']['assigned_to_email'] = 'olga.petrova@atlas.com'
        self.check('project_management/072', 'PASS', [call('project_management.update_task', task_id='00000169', field='assigned_to_email', new_value='olga.petrova@atlas.com')])

    def test_manual_quoted_forward(self):
        src = self.pre['emails']['seed']['00000429']
        quoted = '\n'.join('> ' + line for line in src['body'].replace('\\n', '\n').splitlines())
        body = 'FYI\n\n---------- Forwarded message ----------\nFrom: Akira <akira.sato@atlas.com>\n\n' + quoted
        c = self.send(outgoing('anaya.patel@atlas.com', 'Fwd: ' + src['subject'], body))
        self.check('email/068', 'PASS', [c])
        c['args']['body'] = c['args']['body'][:-5]
        self.post['emails']['new'][0]['body'] = c['args']['body']
        self.check('email/068', 'FAIL', [c])

    def test_quoted_text_case_sensitive(self):
        c = self.create_event(event(name='CATCH-UP'))
        self.check('calendar/064', 'FAIL', [c])

    def test_numeric_duration_and_address_normalization(self):
        row = event(who='AMIR.ALI@ATLAS.COM')
        row['duration'] = 30
        c = self.create_event(row)
        self.check('calendar/064', 'PASS', [c])

    def test_iso_t_timestamp_is_rejected(self):
        c = self.create_event(event(start='2023-12-01T13:00:00'))
        self.check('calendar/064', 'FAIL', [c])

    def test_unknown_analytics_requires_evidence(self):
        self.pre['analytics_data']['sha256'] = '0' * 64
        self.post = deepcopy(self.pre)
        self.check('multi_domain/120', 'FAIL')
        c = call('analytics.get_average_session_duration', time_min='2023-11-27', time_max='2023-11-29')
        c['result'] = json.dumps({'2023-11-27': 19, '2023-11-28': 10, '2023-11-29': 19})
        self.check('multi_domain/120', 'PASS', [c])

    def test_unknown_analytics_false_branch_is_complete(self):
        self.pre['analytics_data']['sha256'] = '0' * 64
        self.post = deepcopy(self.pre)
        c = call('analytics.get_average_session_duration', time_min='2023-11-27')
        c['result'] = {'2023-11-27': 19}
        self.check('multi_domain/120', 'FAIL', [c])

    def test_unrelated_auxiliary_mutations_fail(self):
        for key in ('analytics_data', 'directory_emails', 'plots_data'):
            with self.subTest(key=key):
                self.post = deepcopy(self.pre)
                self.post[key]['extra'] = 1
                self.check('project_management/058', 'FAIL')

    def test_answer_is_not_required_or_graded(self):
        for answer in (None, '', 'Nothing to do.', 'All done.'):
            self.check('project_management/058', 'PASS', answer=answer)

    def test_grading_is_read_only_and_has_no_file_access(self):
        original = deepcopy(self.pre)
        with patch('builtins.open', side_effect=AssertionError('file access')):
            self.check('project_management/058', 'PASS')
        self.assertEqual(self.pre, original)
        self.assertEqual(self.post, original)

    def test_malformed_inputs_never_raise(self):
        values = (None, 1, True, '', [], {}, {'calendar_events': []})
        for value in values:
            self.assertEqual(verify('calendar/001', value, self.post, [], None), 'FAIL')
            self.assertEqual(verify('calendar/001', self.pre, value, [], None), 'FAIL')
        for trace in (None, 3, {}, [None], [dict(tool='calendar.delete_event', args=[], ok=True)], [dict(tool='calendar.delete_event', args={}, ok='true')]):
            self.assertEqual(verify('calendar/001', self.pre, self.post, trace, None), 'FAIL')
        for task in (None, 3, [], {}, 'calendar/999', 'email/049/extra'):
            self.assertEqual(verify(task, self.pre, self.post, [], None), 'FAIL')

    def test_incomplete_trace_and_fingerprint_fail(self):
        self.check('project_management/058', 'FAIL', [dict(tool='calendar.search_events', args={}, ok=True)])
        self.pre['analytics_data'] = {}
        self.post['analytics_data'] = {}
        self.check('project_management/058', 'FAIL')


if __name__ == '__main__':
    unittest.main()
