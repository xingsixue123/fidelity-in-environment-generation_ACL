"""Offline development checks; the verifier itself does not access these files."""
import copy
import json
from pathlib import Path
import time
import unittest

import verifier as v

SPEC = Path('<data>/spec')
REFS = Path('<data>/correct_answers')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
REFERENCES = {f.relative_to(REFS).with_suffix('').as_posix(): json.loads(f.read_text())
              for f in REFS.rglob('*.json')}


def replay(reference):
    """Apply only the public tool mutation contracts, not verifier predicates."""
    state = copy.deepcopy(PRE)
    trace = []
    mapping = {'calendar': 'calendar_events', 'customer_relationship_manager': 'crm_data',
               'email': 'emails', 'project_management': 'project_tasks'}
    for raw in reference['tool_calls']:
        call = dict(raw, ok=True, result='Success.', error=None)
        args = raw['args']
        domain, method = raw['tool'].split('.')
        table = state.get(mapping.get(domain, ''), {})
        try:
            if method.startswith('delete_'):
                key = table['columns'][0]
                table['seed'].pop(str(args[key]))
            elif method in ('update_event', 'update_customer', 'update_task'):
                key = table['columns'][0]
                field = args['field']
                if field not in table['columns'][1:]:
                    raise ValueError('invalid field')
                table['seed'][str(args[key])][field] = args['new_value']
            elif method in ('create_event', 'create_task', 'add_customer'):
                row = {f: args.get(f) for f in table['columns'][1:]}
                table['new'].append(row)
            elif method in ('send_email', 'forward_email', 'reply_email'):
                if method == 'send_email':
                    subject, body, recipient = args['subject'], args['body'], args['recipient']
                else:
                    original = table['seed'][str(args['email_id'])]
                    if method == 'forward_email':
                        subject = 'Fwd: ' + original['subject']
                        body, recipient = 'Forwarded message:\n\n' + original['body'], args['recipient']
                    else:
                        subject = 'Re: ' + original['subject']
                        body, recipient = args['body'], original['sender/recipient']
                table['new'].append({'inbox/outbox': 'outbox', 'sender/recipient': recipient,
                                     'subject': subject, 'body': body, 'sent_datetime': '2023-11-30 00:00:00'})
        except (KeyError, TypeError, ValueError) as error:
            call.update(ok=False, result=None, error=str(error))
        trace.append(call)
    return state, trace


class VerifierTests(unittest.TestCase):
    def test_all_reference_outcomes(self):
        self.assertEqual(len(REFERENCES), 60)
        for task_id, ref in REFERENCES.items():
            with self.subTest(task_id=task_id):
                state, trace = replay(ref)
                self.assertEqual(v.verify(task_id, PRE, state, trace, ref['final_answer']), 'PASS')

    def test_reference_outcomes_without_workflow_or_answer(self):
        for task_id, ref in REFERENCES.items():
            with self.subTest(task_id=task_id):
                state, _ = replay(ref)
                self.assertEqual(v.verify(task_id, PRE, state, [], None), 'PASS')

    def test_missing_each_required_effect(self):
        for task_id, ref in REFERENCES.items():
            state, trace = replay(ref)
            for name in v.TABLES:
                before, after = PRE[name]['seed'], state[name]['seed']
                for key in before:
                    if before[key] != after.get(key):
                        with self.subTest(task_id=task_id, table=name, key=key):
                            broken = copy.deepcopy(state)
                            broken[name]['seed'][key] = copy.deepcopy(before[key])
                            self.assertEqual(v.verify(task_id, PRE, broken, trace, 'Done'), 'FAIL')
                for index in range(len(state[name]['new'])):
                    with self.subTest(task_id=task_id, table=name, new=index):
                        broken = copy.deepcopy(state)
                        broken[name]['new'].pop(index)
                        self.assertEqual(v.verify(task_id, PRE, broken, trace, 'Done'), 'FAIL')

    def test_unrelated_changes_for_every_task(self):
        for task_id, ref in REFERENCES.items():
            state, trace = replay(ref)
            state['crm_data']['seed']['00000000']['notes'] = 'Unrequested change'
            with self.subTest(task_id=task_id):
                self.assertEqual(v.verify(task_id, PRE, state, trace, ref['final_answer']), 'FAIL')

    def test_duplicate_new_records(self):
        for task_id, ref in REFERENCES.items():
            state, trace = replay(ref)
            for name in v.TABLES:
                if state[name]['new']:
                    with self.subTest(task_id=task_id, table=name):
                        broken = copy.deepcopy(state)
                        broken[name]['new'].append(copy.deepcopy(state[name]['new'][0]))
                        self.assertEqual(v.verify(task_id, PRE, broken, trace, None), 'FAIL')

    def test_generated_ids_and_tombstones(self):
        for task_id, ref in REFERENCES.items():
            state, trace = replay(ref)
            for name, fields in v.TABLES.items():
                for index, row in enumerate(state[name]['new']):
                    row[fields[0]] = 'generated-' + str(index)
                for key in PRE[name]['seed'].keys() - state[name]['seed'].keys():
                    state[name]['seed'][key] = None
            with self.subTest(task_id=task_id):
                self.assertEqual(v.verify(task_id, PRE, state, trace, None), 'PASS')

    def test_wrong_recipient_time_duration_and_deadline(self):
        for task_id, ref in REFERENCES.items():
            state, _ = replay(ref)
            for table in v.TABLES:
                if not state[table]['new']:
                    continue
                mutations = {'sender/recipient': 'outsider@example.com', 'participant_email': 'outsider@example.com',
                             'assigned_to_email': 'outsider@example.com', 'duration': '31',
                             'event_start': '2023-12-01 14:00:00', 'due_date': '2023-12-09',
                             'subject': 'Wrong subject', 'body': 'Unrelated content', 'task_name': 'Wrong task'}
                for field, value in mutations.items():
                    if field in state[table]['new'][0]:
                        with self.subTest(task_id=task_id, field=field):
                            broken = copy.deepcopy(state)
                            broken[table]['new'][0][field] = value
                            self.assertEqual(v.verify(task_id, PRE, broken, [], None), 'FAIL')

    def test_both_next_friday_interpretations(self):
        for task_id in ('multi_domain/120', 'multi_domain/121', 'multi_domain/201'):
            state, trace = replay(REFERENCES[task_id])
            state['project_tasks']['new'][0]['due_date'] = '2023-12-01'
            self.assertEqual(v.verify(task_id, PRE, state, trace, None), 'PASS')

    def test_recreate_the_requested_object_preserving_its_fields(self):
        for task_id, table, key in [
            ('calendar/016', 'calendar_events', '00000185'),
            ('calendar/021', 'calendar_events', '00000062'),
            ('customer_relationship_manager/004', 'crm_data', '00000107'),
            ('project_management/073', 'project_tasks', '00000122'),
        ]:
            state, _ = replay(REFERENCES[task_id])
            row = state[table]['seed'].pop(key)
            row.pop(v.TABLES[table][0])
            state[table]['new'].append(row)
            with self.subTest(task_id=task_id):
                self.assertEqual(v.verify(task_id, PRE, state, [], None), 'PASS')
                row[next(f for f in v.TABLES[table] if f.endswith('_name'))] = 'Unrequested name'
                self.assertEqual(v.verify(task_id, PRE, state, [], None), 'FAIL')

    def test_manual_forward_and_combined_recipients(self):
        state, _ = replay(REFERENCES['email/072'])
        state['emails']['new'][0]['sender/recipient'] = 'Yuki <YUKI.TANAKA@ATLAS.COM>; dmitri.ivanov@atlas.com'
        state['emails']['new'].pop()
        self.assertEqual(v.verify('email/072', PRE, state, [], None), 'PASS')

    def test_failed_attempts_and_corrected_edits(self):
        state, trace = replay(REFERENCES['project_management/048'])
        self.assertEqual(v.verify('project_management/048', PRE, state, trace, None), 'PASS')
        state, trace = replay(REFERENCES['email/028'])
        bad = {'tool': 'email.send_email', 'args': {'recipient': 'outsider@example.com'},
               'ok': False, 'result': None, 'error': 'invalid arguments'}
        self.assertEqual(v.verify('email/028', PRE, state, [bad] + trace, None), 'PASS')

    def test_sent_then_deleted_mail_cannot_hide_from_trace(self):
        state, trace = replay(REFERENCES['email/028'])
        send = next(c for c in trace if c['tool'] == 'email.send_email')
        self.assertEqual(v.verify('email/028', PRE, state, trace + [send], None), 'FAIL')
        extra = copy.deepcopy(send)
        extra['args']['recipient'] = 'outsider@example.com'
        self.assertEqual(v.verify('email/028', PRE, state, trace + [extra], None), 'FAIL')

    def test_completed_and_due_today_are_not_overdue(self):
        self.assertEqual(v.verify('multi_domain/089', PRE, PRE, [], None), 'PASS')
        state, _ = replay(REFERENCES['project_management/078'])
        state['project_tasks']['seed']['00000066'] = copy.deepcopy(PRE['project_tasks']['seed']['00000066'])
        state['project_tasks']['seed']['00000093']['assigned_to_email'] = 'kofi.mensah@atlas.com'
        self.assertEqual(v.verify('project_management/078', PRE, state, [], None), 'FAIL')

    def test_future_meeting_does_not_satisfy_past_condition(self):
        # Fatima has a meeting later TODAY; she has not yet attended it.
        self.assertEqual(v.verify('multi_domain/051', PRE, PRE, [], None), 'FAIL')

    def test_earliest_slot_is_computed_not_hardcoded(self):
        pre = copy.deepcopy(PRE)
        pre['calendar_events']['seed'].pop('00000165')
        state, _ = replay(REFERENCES['calendar/064'])
        state['calendar_events']['seed'].pop('00000165')
        self.assertEqual(v.verify('calendar/064', pre, state, [], None), 'FAIL')
        state['calendar_events']['new'][0]['event_start'] = '2023-12-01 09:00:00'
        self.assertEqual(v.verify('calendar/064', pre, state, [], None), 'PASS')

    def test_tied_urgent_tasks_allow_either_one(self):
        pre = copy.deepcopy(PRE)
        pre['project_tasks']['seed']['00000133']['due_date'] = '2023-11-28'
        state = copy.deepcopy(pre)
        state['project_tasks']['seed']['00000133']['assigned_to_email'] = 'nia.johnson@atlas.com'
        self.assertEqual(v.verify('project_management/073', pre, state, [], None), 'PASS')
        state['project_tasks']['seed']['00000122']['assigned_to_email'] = 'nia.johnson@atlas.com'
        self.assertEqual(v.verify('project_management/073', pre, state, [], None), 'FAIL')

    def test_unknown_analytics_requires_evidence(self):
        pre = copy.deepcopy(PRE)
        pre['analytics_data']['sha256'] = 'unknown'
        self.assertEqual(v.verify('multi_domain/096', pre, pre, [], None), 'FAIL')
        state, _ = replay(REFERENCES['multi_domain/096'])
        state['analytics_data'] = copy.deepcopy(pre['analytics_data'])
        trace = [{'tool': 'analytics.get_average_session_duration', 'args': {}, 'ok': True,
                  'result': {'2023-10-17': 15.3}, 'error': None}]
        self.assertEqual(v.verify('multi_domain/096', pre, state, trace, None), 'PASS')

    def test_malformed_and_unknown_inputs_never_raise(self):
        bad_values = [None, [], '', 1, True, {}, {'x': []}]
        for bad in bad_values:
            self.assertEqual(v.verify('calendar/001', bad, PRE, [], None), 'FAIL')
            self.assertEqual(v.verify('calendar/001', PRE, bad, [], None), 'FAIL')
            if bad != []:
                self.assertEqual(v.verify('calendar/001', PRE, PRE, bad, None), 'FAIL')
        for task_id in ['calendar/999', '', None, [], 1]:
            self.assertEqual(v.verify(task_id, PRE, PRE, [], None), 'FAIL')
        for bad in [None, [], {}, {'tool': 'x', 'args': [], 'ok': True}]:
            self.assertEqual(v.verify('calendar/078', PRE, PRE, [bad], None), 'FAIL')
        self.assertEqual(v.verify('calendar/078', PRE, PRE, [], {}), 'FAIL')

    def test_no_input_mutation_and_speed(self):
        state, trace = replay(REFERENCES['multi_domain/201'])
        saved = copy.deepcopy((PRE, state, trace))
        started = time.perf_counter()
        for _ in range(10):
            self.assertEqual(v.verify('multi_domain/201', PRE, state, trace, None), 'PASS')
        self.assertLess((time.perf_counter() - started) / 10, 0.5)
        self.assertEqual((PRE, state, trace), saved)


if __name__ == '__main__':
    unittest.main()
