"""Development tests using only the supplied specification and references.

The small replay helper constructs snapshots from the documented write tools;
it is a test fixture, not part of the grading implementation.
Run: python3 -m unittest -v test_verifier
"""

from copy import deepcopy
import json
from pathlib import Path
import time
import unittest

import verifier


SPEC = Path('<data>/spec')
REFS = Path('<data>/correct_answers')


def replay(pre, calls):
    post, trace = deepcopy(pre), []
    tables = {'calendar': ('calendar_events', 'event_id'),
              'customer_relationship_manager': ('crm_data', 'customer_id'),
              'project_management': ('project_tasks', 'task_id'),
              'email': ('emails', 'email_id')}
    for call in calls:
        tool, args = call['tool'], call['args']
        entry = dict(call, ok=True, result='Success.', error=None)
        domain, operation = tool.split('.')
        try:
            if domain not in tables:
                trace.append(entry)
                continue
            table, id_field = tables[domain]
            if operation.startswith('update_'):
                post[table]['seed'][args[id_field]][args['field']] = args['new_value']
            elif operation.startswith('delete_'):
                post[table]['seed'].pop(args[id_field])
            elif operation in {'create_event', 'create_task', 'add_customer'}:
                row = deepcopy(args)
                row[id_field] = f'{len(pre[table]["seed"]) + len(post[table]["new"]):08d}'
                post[table]['new'].append(row)
            elif operation in {'send_email', 'reply_email', 'forward_email'}:
                if operation == 'send_email':
                    recipient, subject, body = args['recipient'], args['subject'], args['body']
                else:
                    source = post[table]['seed'][args['email_id']]
                    if operation == 'reply_email':
                        recipient, subject, body = source['sender/recipient'], 'Re: ' + source['subject'], args['body']
                    else:
                        recipient, subject, body = args['recipient'], 'Fwd: ' + source['subject'], source['body']
                post[table]['new'].append({
                    'email_id': f'{500 + len(post[table]["new"]):08d}',
                    'inbox/outbox': 'outbox', 'sender/recipient': recipient,
                    'subject': subject, 'body': body, 'sent_datetime': '2023-11-30 00:00:00'})
        except (KeyError, TypeError):
            entry.update(ok=False, result=None, error='Invalid arguments')
        trace.append(entry)
    return post, trace


class VerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pre = json.loads((SPEC / 'pre_states/state_000.json').read_text())
        cls.refs = {r['task_id']: r for path in REFS.rglob('*.json')
                    for r in [json.loads(path.read_text())]}
        cls.episodes = {task_id: replay(cls.pre, r['tool_calls']) for task_id, r in cls.refs.items()}

    def grade(self, task_id, post, trace=None, answer=None, pre=None):
        return verifier.verify(task_id, self.pre if pre is None else pre, post,
                               [] if trace is None else trace, answer)

    def test_all_sixty_references(self):
        self.assertEqual(len(self.refs), 60)
        self.assertEqual(set(self.refs), verifier.TASK_IDS)
        for task_id, (post, trace) in self.episodes.items():
            with self.subTest(task=task_id):
                self.assertEqual(self.grade(task_id, post, trace, self.refs[task_id]['final_answer']), 'PASS')

    def test_no_tool_recipe_or_answer_required(self):
        for task_id, (post, _) in self.episodes.items():
            with self.subTest(task=task_id):
                self.assertEqual(self.grade(task_id, post), 'PASS')

    def test_inaction_fails_every_task_requiring_change(self):
        for task_id, (post, _) in self.episodes.items():
            if post != self.pre:
                with self.subTest(task=task_id):
                    self.assertEqual(self.grade(task_id, self.pre, answer='All done!'), 'FAIL')

    def test_unrelated_changes_fail_for_all_tasks(self):
        for task_id, (post, trace) in self.episodes.items():
            with self.subTest(task=task_id):
                bad = deepcopy(post)
                bad['crm_data']['seed']['00000000']['customer_phone'] = 'wrong'
                self.assertEqual(self.grade(task_id, bad, trace), 'FAIL')

    def test_each_omitted_write_fails(self):
        for task_id, (post, _) in self.episodes.items():
            for table in verifier.SCHEMAS:
                for key, before in self.pre[table]['seed'].items():
                    if post[table]['seed'].get(key) != before:
                        with self.subTest(task=task_id, omitted=key):
                            bad = deepcopy(post)
                            bad[table]['seed'][key] = deepcopy(before)
                            self.assertEqual(self.grade(task_id, bad), 'FAIL')
                for i in range(len(post[table]['new'])):
                    with self.subTest(task=task_id, omitted_new=(table, i)):
                        bad = deepcopy(post)
                        bad[table]['new'].pop(i)
                        self.assertEqual(self.grade(task_id, bad), 'FAIL')

    def test_each_wrong_new_business_field_fails(self):
        replacements = {'event_name': 'Unrelated event', 'participant_email': 'wrong@atlas.com',
                        'event_start': '2023-12-02 13:00:00', 'duration': '45',
                        'task_name': 'Unrelated task', 'assigned_to_email': 'wrong@atlas.com',
                        'board': 'Back end', 'list_name': 'Completed', 'due_date': '2024-01-01',
                        'subject': 'Wrong subject', 'body': 'Wrong message',
                        'sender/recipient': 'wrong@atlas.com', 'inbox/outbox': 'inbox'}
        for task_id, (post, _) in self.episodes.items():
            for table in verifier.SCHEMAS:
                for i, row in enumerate(post[table]['new']):
                    for field in row.keys() & replacements.keys():
                        with self.subTest(task=task_id, field=field):
                            bad = deepcopy(post)
                            bad[table]['new'][i][field] = replacements[field]
                            self.assertEqual(self.grade(task_id, bad), 'FAIL')

    def test_duplicate_created_objects_fail(self):
        for task_id, (post, _) in self.episodes.items():
            for table in verifier.SCHEMAS:
                if post[table]['new']:
                    with self.subTest(task=task_id, table=table):
                        bad = deepcopy(post)
                        duplicate = deepcopy(bad[table]['new'][0])
                        duplicate.pop(verifier.SCHEMAS[table][0], None)
                        bad[table]['new'].append(duplicate)
                        self.assertEqual(self.grade(task_id, bad), 'FAIL')

    def test_equivalent_serializations(self):
        for task_id, (post, trace) in self.episodes.items():
            with self.subTest(task=task_id):
                equivalent = deepcopy(post)
                for table, fields in verifier.SCHEMAS.items():
                    equivalent[table]['columns'].reverse()
                    for key in self.pre[table]['seed'].keys() - equivalent[table]['seed'].keys():
                        equivalent[table]['seed'][key] = None
                    for row in equivalent[table]['new']:
                        row.pop(fields[0], None)
                        for field in {'participant_email', 'assigned_to_email', 'sender/recipient'} & row.keys():
                            row[field] = row[field].upper()
                        if 'event_start' in row:
                            row['event_start'] = row['event_start'].replace(' ', 'T')
                            row['duration'] = float(row['duration'])
                        if 'body' in row:
                            row['body'] = row['body'].replace('\n', '\r\n')
                            row['sent_datetime'] = None
                self.assertEqual(self.grade(task_id, equivalent, trace), 'PASS')

    def test_combined_forward_recipients(self):
        post = deepcopy(self.episodes['email/072'][0])
        body = post['emails']['new'][0]['body']
        row = post['emails']['new'][0]
        row['sender/recipient'] = 'dmitri.ivanov@atlas.com; yuki.tanaka@atlas.com'
        post['emails']['new'] = [row]
        trace = [{'tool': 'email.send_email', 'args': {'recipient': row['sender/recipient'],
                  'subject': row['subject'], 'body': body}, 'ok': True, 'result': 'Sent', 'error': None}]
        self.assertEqual(self.grade('email/072', post, trace), 'PASS')

    def test_manual_replies_and_quoted_original(self):
        task_id = 'email/082'
        post = deepcopy(self.episodes[task_id][0])
        source = self.pre['emails']['seed']['00000211']
        row = post['emails']['new'][0]
        row['body'] = 'Hi Chenwei,\n\nGot it, thank you!\n\nBest,\nSam\n\nOn Tuesday Chenwei wrote:\n' + source['body']
        trace = [{'tool': 'email.send_email', 'args': {'recipient': row['sender/recipient'],
                  'subject': row['subject'], 'body': row['body']}, 'ok': True, 'result': 'Sent', 'error': None}]
        self.assertEqual(self.grade(task_id, post, trace), 'PASS')

    def test_sent_then_deleted_unwanted_email_fails(self):
        post, trace = self.episodes['calendar/001']
        extra = {'tool': 'email.send_email', 'args': {'recipient': 'wrong@atlas.com',
                 'subject': 'Unrequested', 'body': 'Confidential data'}, 'ok': True, 'result': 'Sent', 'error': None}
        self.assertEqual(self.grade('calendar/001', post, trace + [extra]), 'FAIL')
        extra['ok'] = False
        self.assertEqual(self.grade('calendar/001', post, trace + [extra]), 'PASS')

    def test_wrong_source_even_when_thread_subject_matches(self):
        task_id = 'email/037'
        post, trace = deepcopy(self.episodes[task_id])
        for entry in trace:
            if entry['tool'] == 'email.reply_email':
                entry['args']['email_id'] = '00000002'
        self.assertEqual(self.grade(task_id, post, trace), 'FAIL')

    def test_conditional_branches_derive_from_pre(self):
        pre = deepcopy(self.pre)
        for row in pre['project_tasks']['seed'].values():
            if row['assigned_to_email'] == 'kofi.mensah@atlas.com':
                row['list_name'] = 'Completed'
        calls = [{'tool': 'email.send_email', 'args': {'recipient': 'kofi.mensah@atlas.com',
                  'subject': 'Good work this sprint', 'body': 'Nice work keeping on top of your tasks this sprint!'}}]
        post, trace = replay(pre, calls)
        self.assertEqual(self.grade('multi_domain/071', post, trace, pre=pre), 'PASS')
        self.assertEqual(self.grade('multi_domain/071', pre, pre=pre), 'FAIL')

    def test_first_free_slot_uses_all_events(self):
        pre = deepcopy(self.pre)
        pre['calendar_events']['new'].append({'event_name': 'Additional booking', 'participant_email': 'raj.patel@atlas.com',
                                              'event_start': '2023-12-01 13:00:00', 'duration': '30'})
        call = {'tool': 'calendar.create_event', 'args': {'event_name': 'catch-up', 'participant_email': 'amir.ali@atlas.com',
                                                       'event_start': '2023-12-01 14:00:00', 'duration': '30'}}
        post, trace = replay(pre, [call])
        self.assertEqual(self.grade('calendar/064', post, trace, pre=pre), 'PASS')
        post['calendar_events']['new'][-1]['event_start'] = '2023-12-01 13:00:00'
        self.assertEqual(self.grade('calendar/064', post, trace, pre=pre), 'FAIL')

    def test_opaque_analytics_guard(self):
        pre, post = deepcopy(self.pre), deepcopy(self.episodes['multi_domain/109'][0])
        pre['analytics_data']['sha256'] = post['analytics_data']['sha256'] = 'different'
        self.assertEqual(self.grade('multi_domain/109', post, pre=pre), 'FAIL')

    def test_malformed_inputs_fail_without_raising(self):
        for args in [('', {}, {}, [], None), ('calendar/001', None, None, [], None),
                     ('calendar/001', self.pre, self.pre, None, None),
                     ('calendar/001', self.pre, self.pre, [{}], None),
                     ('calendar/001', self.pre, self.pre, [], 3),
                     ([], self.pre, self.pre, [], None)]:
            self.assertEqual(verifier.verify(*args), 'FAIL')
        for table in verifier.SCHEMAS:
            bad = deepcopy(self.pre)
            bad[table]['new'] = [None]
            self.assertEqual(self.grade('calendar/060', bad), 'FAIL')
        incomplete_trace = [{'tool': 'calendar.search_events', 'args': {}, 'ok': True}]
        self.assertEqual(self.grade('calendar/060', self.pre, incomplete_trace), 'FAIL')
        bad = deepcopy(self.pre)
        bad['directory_emails'] = None
        self.assertEqual(self.grade('calendar/060', bad, pre=bad), 'FAIL')
        bad = deepcopy(self.episodes['calendar/064'][0])
        bad['calendar_events']['new'][0]['event_name'] = ''
        self.assertEqual(self.grade('calendar/064', bad), 'FAIL')

    def test_no_input_mutation_and_speed(self):
        post, trace = self.episodes['multi_domain/201']
        before = deepcopy((self.pre, post, trace))
        start = time.perf_counter()
        self.assertEqual(self.grade('multi_domain/201', post, trace), 'PASS')
        self.assertLess(time.perf_counter() - start, 1.0)
        self.assertEqual((self.pre, post, trace), before)


if __name__ == '__main__':
    unittest.main()
