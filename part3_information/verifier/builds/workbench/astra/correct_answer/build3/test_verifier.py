"""Local tests. Only this test module reads the provided specification/reference files."""
import copy
import json
from pathlib import Path
import time
import unittest

from verifier import verify

SPEC = Path('<data>/spec')
REFS = Path('<data>/correct_answers')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
REFERENCES = {r['task_id']: r for r in (json.loads(p.read_text()) for p in REFS.glob('*/*.json'))}
TABLES = {'calendar': ('calendar_events', 'event_id'), 'email': ('emails', 'email_id'),
          'project_management': ('project_tasks', 'task_id'),
          'customer_relationship_manager': ('crm_data', 'customer_id')}


def replay(reference):
    """Small fixture builder, not a second verifier; reads are irrelevant to these outcomes."""
    post, trace = copy.deepcopy(PRE), []
    for call in reference['tool_calls']:
        tool, args = call['tool'], call['args']
        entry = dict(tool=tool, args=args, ok=True, result=[], error=None)
        domain, operation = tool.split('.')
        if domain not in TABLES:
            trace.append(entry)
            continue
        table_name, id_field = TABLES[domain]
        table = post[table_name]
        next_id = f'{len(PRE[table_name]["seed"]) + len(table["new"]):08d}'
        try:
            if operation.startswith('delete_'):
                table['seed'][args[id_field]] = None
                entry['result'] = 'Deleted successfully.'
            elif operation.startswith('update_'):
                if set(args) != {id_field, 'field', 'new_value'}:
                    raise ValueError('Invalid update arguments')
                table['seed'][args[id_field]][args['field']] = args['new_value']
                entry['result'] = 'Updated successfully.'
            elif operation in ('create_event', 'create_task', 'add_customer'):
                table['new'].append(dict(args, **{id_field: next_id}))
                entry['result'] = next_id
            elif operation in ('send_email', 'forward_email', 'reply_email'):
                if operation == 'send_email':
                    recipient, subject, body = args['recipient'], args['subject'], args['body']
                else:
                    source = table['seed'][args['email_id']]
                    if operation == 'forward_email':
                        recipient = args['recipient']
                        subject = 'Fwd: ' + source['subject']
                        body = '---------- Forwarded message ----------\nFrom: ' + source['sender/recipient'] + '\n\n' + source['body']
                    else:
                        recipient = source['sender/recipient']
                        subject = 'Re: ' + source['subject']
                        body = args['body']
                table['new'].append({id_field: next_id, 'inbox/outbox': 'outbox',
                                     'sender/recipient': recipient, 'subject': subject,
                                     'sent_datetime': '2023-11-30 00:00:00', 'body': body})
                entry['result'] = 'Email sent successfully.'
        except (KeyError, TypeError, ValueError) as error:
            entry.update(ok=False, result=None, error=str(error))
        trace.append(entry)
    return post, trace


EPISODES = {task: replay(reference) for task, reference in REFERENCES.items()}


class VerifierTests(unittest.TestCase):
    def check(self, task, post, trace=(), expected='PASS', pre=PRE, answer=None):
        self.assertEqual(verify(task, pre, post, list(trace), answer), expected, task)

    def test_all_sixty_reference_outcomes(self):
        self.assertEqual(len(EPISODES), 60)
        for task, (post, trace) in EPISODES.items():
            with self.subTest(task=task):
                self.check(task, post, trace, answer=REFERENCES[task]['final_answer'])
                self.check(task, post)  # No prescribed tool path or final prose.

    def test_noop_is_not_a_substitute_for_work(self):
        for task, (post, _) in EPISODES.items():
            expected = 'PASS' if post == PRE else 'FAIL'
            with self.subTest(task=task):
                self.check(task, PRE, expected=expected, answer='Everything is done.')

    def test_unrelated_changes_fail_for_every_task(self):
        for task, (post, trace) in EPISODES.items():
            bad = copy.deepcopy(post)
            bad['project_tasks']['seed']['00000000']['task_name'] = 'Unauthorized rewrite'
            with self.subTest(task=task):
                self.check(task, bad, trace, 'FAIL')

    def test_partial_bulk_changes_fail(self):
        for task in ('calendar/071', 'customer_relationship_manager/047', 'customer_relationship_manager/078', 'project_management/034', 'project_management/054'):
            bad, trace = copy.deepcopy(EPISODES[task])
            table = TABLES[task.split('/')[0]][0]
            changed = [k for k, row in bad[table]['seed'].items() if row != PRE[table]['seed'][k]]
            self.assertGreater(len(changed), 1)
            bad[table]['seed'][changed[0]] = copy.deepcopy(PRE[table]['seed'][changed[0]])
            self.check(task, bad, trace, 'FAIL')

    def test_wrong_new_record_fields_and_duplicates(self):
        mutations = {'event_name': 'Wrong meeting', 'participant_email': 'wrong@atlas.com',
                     'event_start': '2023-12-01 14:00:00', 'duration': '45',
                     'task_name': 'Wrong task', 'assigned_to_email': 'wrong@atlas.com',
                     'board': 'Back end', 'list_name': 'Completed', 'due_date': '2023-12-09',
                     'sender/recipient': 'wrong@atlas.com', 'subject': 'Wrong subject', 'body': 'Wrong body'}
        for task, (post, trace) in EPISODES.items():
            for table in TABLES.values():
                table = table[0]
                for index, row in enumerate(post[table]['new']):
                    for field in row.keys() & mutations.keys():
                        with self.subTest(task=task, field=field):
                            bad = copy.deepcopy(post)
                            bad[table]['new'][index][field] = mutations[field]
                            self.check(task, bad, trace, 'FAIL')
                    bad = copy.deepcopy(post)
                    duplicate = copy.deepcopy(row)
                    duplicate.pop(TABLES[task.split('/')[0]][1] if task.split('/')[0] in TABLES else 'unused', None)
                    for id_field in ('task_id', 'event_id', 'email_id'):
                        duplicate.pop(id_field, None)
                    bad[table]['new'].append(duplicate)
                    self.check(task, bad, trace, 'FAIL')

    def test_deletion_can_be_omission_or_tombstone(self):
        for task in ('calendar/001', 'calendar/071', 'email/017', 'customer_relationship_manager/019'):
            post, trace = copy.deepcopy(EPISODES[task])
            for table in TABLES.values():
                table = table[0]
                post[table]['seed'] = {k: r for k, r in post[table]['seed'].items() if r is not None}
            self.check(task, post, trace)

    def test_generated_ids_and_send_times_not_required(self):
        for task, (post, trace) in EPISODES.items():
            variant = copy.deepcopy(post)
            for table, id_field in TABLES.values():
                for row in variant[table]['new']:
                    row.pop(id_field, None)
                    if table == 'emails':
                        row.pop('sent_datetime', None)
            self.check(task, variant, trace)

    def test_reschedule_may_recreate_and_preserves_other_fields(self):
        task = 'calendar/021'
        post, trace = copy.deepcopy(EPISODES[task])
        row = post['calendar_events']['seed'].pop('00000062')
        row['event_id'] = 'other-generated-id'
        post['calendar_events']['new'].append(row)
        self.check(task, post, trace)
        row['duration'] = '30'
        self.check(task, post, trace, 'FAIL')

    def test_full_forward_content_and_both_recipients(self):
        task = 'email/072'
        post, trace = copy.deepcopy(EPISODES[task])
        rows = post['emails']['new']
        rows[0]['sender/recipient'] += ', ' + rows[1]['sender/recipient']
        rows[0]['body'] = rows[0]['body'].replace('Hi Dmitri,', 'Hi both,')
        rows.pop()
        self.check(task, post)  # Combined delivery is equivalent to separate forwarding.
        rows[0]['sender/recipient'] += ', stranger@external.com'
        self.check(task, post, expected='FAIL')

    def test_quoted_forward_and_manual_reply(self):
        task = 'email/056'
        post, _ = copy.deepcopy(EPISODES[task])
        original = PRE['emails']['seed']['00000415']['body'].replace('\\n', '\n')
        post['emails']['new'][0]['body'] = 'For your information:\n' + '\n'.join('> ' + x for x in original.splitlines())
        self.check(task, post)
        post['emails']['new'][0]['body'] = 'Summary: ' + original[:60]
        self.check(task, post, expected='FAIL')
        task = 'email/082'
        post, _ = copy.deepcopy(EPISODES[task])
        source = PRE['emails']['seed']['00000211']['body']
        post['emails']['new'][0]['body'] += '\n\nOn Nov 28 Chenwei wrote:\n' + source
        self.check(task, post)

    def test_wrong_email_cannot_be_unsent_by_deletion(self):
        task = 'calendar/001'
        post, trace = copy.deepcopy(EPISODES[task])
        trace.append(dict(tool='email.send_email', args=dict(recipient='stranger@external.com', subject='secret', body='confidential'), ok=True, result='Email sent successfully.', error=None))
        self.check(task, post, trace, 'FAIL')
        trace[-1]['ok'] = False
        trace[-1]['error'] = 'Invalid recipient'
        self.check(task, post, trace)

    def test_sending_twice_then_deleting_one_fails(self):
        task = 'email/028'
        post, trace = copy.deepcopy(EPISODES[task])
        send = next(c for c in trace if c['tool'] == 'email.send_email')
        trace.append(copy.deepcopy(send))
        self.check(task, post, trace, 'FAIL')

    def test_plotting_is_harmless_and_source_data_is_immutable(self):
        task = 'multi_domain/120'
        post, trace = copy.deepcopy(EPISODES[task])
        post['plots_data']['file_paths'].append('plots/metric.png')
        self.check(task, post, trace)
        post['analytics_data']['sha256'] = 'tampered'
        self.check(task, post, trace, 'FAIL')

    def test_urgent_tie_accepts_one_but_not_all(self):
        pre = copy.deepcopy(PRE)
        pre['project_tasks']['seed']['00000133']['due_date'] = '2023-11-28'
        post = copy.deepcopy(pre)
        post['project_tasks']['seed']['00000133']['assigned_to_email'] = 'nia.johnson@atlas.com'
        self.check('project_management/073', post, pre=pre)
        post['project_tasks']['seed']['00000122']['assigned_to_email'] = 'nia.johnson@atlas.com'
        self.check('project_management/073', post, pre=pre, expected='FAIL')

    def test_analytics_unknown_data_needs_evidence(self):
        pre = copy.deepcopy(PRE)
        pre['analytics_data']['sha256'] = 'different snapshot'
        post = copy.deepcopy(pre)
        self.check('multi_domain/120', post, pre=pre, expected='FAIL')
        trace = [dict(tool='analytics.get_average_session_duration', args={}, ok=True,
                      result={'2023-11-27': 19, '2023-11-28': 18, '2023-11-29': 17, '2023-11-30': 19}, error=None)]
        self.check('multi_domain/120', post, trace, pre=pre)
        trace[0]['result']['2023-11-29'] = 20
        self.check('multi_domain/120', post, trace, pre=pre, expected='FAIL')
        post['project_tasks']['new'] = copy.deepcopy(EPISODES['multi_domain/120'][0]['project_tasks']['new'])
        self.check('multi_domain/120', post, trace, pre=pre)

    def test_recent_meeting_condition_and_unrounded_free_slot(self):
        pre = copy.deepcopy(PRE)
        pre['calendar_events']['new'].append(dict(event_id='recent-amir', event_name='Review',
                                                 participant_email='amir.ali@atlas.com',
                                                 event_start='2023-11-27 09:00:00', duration='30'))
        self.check('calendar/064', pre, pre=pre)
        wrong = copy.deepcopy(pre)
        wrong['calendar_events']['new'] += copy.deepcopy(EPISODES['calendar/064'][0]['calendar_events']['new'])
        self.check('calendar/064', wrong, pre=pre, expected='FAIL')
        pre = copy.deepcopy(PRE)
        pre['calendar_events']['seed']['00000093']['event_start'] = '2023-12-01 13:15:00'
        post = copy.deepcopy(pre)
        row = copy.deepcopy(EPISODES['calendar/064'][0]['calendar_events']['new'][0])
        row['event_start'] = '2023-12-01 13:45:00'
        post['calendar_events']['new'].append(row)
        self.check('calendar/064', post, pre=pre)
        row['event_start'] = '2023-12-01 13:00:00'
        self.check('calendar/064', post, pre=pre, expected='FAIL')

    def test_crm_inactivity_boundary_and_due_today(self):
        pre = copy.deepcopy(PRE)
        pre['crm_data']['seed']['00000007']['last_contact_date'] = '2023-10-19'
        self.check('customer_relationship_manager/071', pre, pre=pre, expected='FAIL')
        post = copy.deepcopy(pre)
        post['crm_data']['seed']['00000007']['status'] = 'Lost'
        self.check('customer_relationship_manager/071', post, pre=pre)
        pre['crm_data']['seed']['00000007']['last_contact_date'] = '2023-10-20'
        post['crm_data']['seed']['00000007']['last_contact_date'] = '2023-10-20'
        self.check('customer_relationship_manager/071', post, pre=pre, expected='FAIL')
        pre = copy.deepcopy(PRE)
        for row in pre['project_tasks']['seed'].values():
            if row['assigned_to_email'] == 'kofi.mensah@atlas.com':
                row['due_date'] = '2023-11-30'
        post = copy.deepcopy(pre)
        post['emails']['new'].append({'inbox/outbox': 'outbox', 'sender/recipient': 'kofi.mensah@atlas.com',
                                     'subject': 'Good work this sprint',
                                     'body': 'Nice work keeping on top of your tasks this sprint!'})
        self.check('multi_domain/071', post, pre=pre)
        post['emails']['new'][0]['subject'] = 'Overdue tasks'
        post['emails']['new'][0]['body'] = 'You have a few overdue tasks - can you update me on them?'
        self.check('multi_domain/071', post, pre=pre, expected='FAIL')

    def test_otherwise_branch_requires_email_and_all_leads(self):
        from datetime import date, timedelta
        pre = copy.deepcopy(PRE)
        pre['analytics_data']['sha256'] = 'other analytics'
        day = date(2023, 9, 18)
        daily = {}
        while day <= date(2023, 11, 30):
            daily[day.isoformat()] = 3
            day += timedelta(days=1)
        trace = [dict(tool='analytics.total_visits_count', args={}, ok=True, result=daily, error=None)]
        post = copy.deepcopy(pre)
        post['emails']['new'].append({'inbox/outbox': 'outbox', 'sender/recipient': 'kofi.mensah@atlas.com',
                                     'subject': 'New leads for you',
                                     'body': 'total visits looks good, so there are new leads for you'})
        changed = []
        for key, row in post['crm_data']['seed'].items():
            if row['assigned_to_email'] == 'sofia.santos@atlas.com' and row['status'] == 'Lead':
                row['assigned_to_email'] = 'kofi.mensah@atlas.com'
                changed.append(key)
        self.assertTrue(changed)
        self.check('multi_domain/201', post, trace, pre=pre)
        post['crm_data']['seed'][changed[0]]['assigned_to_email'] = 'sofia.santos@atlas.com'
        self.check('multi_domain/201', post, trace, pre=pre, expected='FAIL')

    def test_verification_is_pure_and_uses_no_io(self):
        from unittest.mock import patch
        task = 'multi_domain/201'
        pre = copy.deepcopy(PRE)
        post, trace = copy.deepcopy(EPISODES[task])
        old_pre, old_post, old_trace = copy.deepcopy((pre, post, trace))
        with patch('builtins.open', side_effect=AssertionError('File access')), patch('socket.socket', side_effect=AssertionError('Network access')):
            self.check(task, post, trace, pre=pre)
            self.check(task, post, trace, pre=pre)
        self.assertEqual((pre, post, trace), (old_pre, old_post, old_trace))

    def test_malformed_inputs_never_raise(self):
        for value in (None, 1, 'x', [], {}, True):
            self.assertEqual(verify('calendar/001', value, PRE, [], None), 'FAIL')
            self.assertEqual(verify('calendar/001', PRE, value, [], None), 'FAIL')
            self.assertEqual(verify(value, PRE, PRE, [], None), 'FAIL')
        for trace in (None, {}, [None], [{}], [{'tool': 'a', 'args': {}, 'ok': 1, 'result': None, 'error': None}]):
            self.assertEqual(verify('calendar/060', PRE, PRE, trace, None), 'FAIL')
        for field, value in (('duration', 'NaN'), ('event_start', []), ('event_id', 'different')):
            bad = copy.deepcopy(PRE)
            bad['calendar_events']['seed']['00000000'][field] = value
            self.check('calendar/060', bad, expected='FAIL')
        self.assertEqual(verify('missing/001', PRE, PRE, [], None), 'FAIL')

    def test_performance(self):
        post, trace = EPISODES['multi_domain/201']
        start = time.perf_counter()
        self.check('multi_domain/201', post, trace)
        self.assertLess(time.perf_counter() - start, 0.5)


if __name__ == '__main__':
    unittest.main()
