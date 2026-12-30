"""Local tests; only this test module reads the supplied specification files."""

from copy import deepcopy
import json
from pathlib import Path
import random
import unittest
from unittest.mock import patch

import verifier as v


SPEC = Path('<data>/spec')
REFS = Path('<data>/correct_answers')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())


def replay_reference(task):
    """Apply reference mutations, treating schema-invalid arguments as errors.

    This is a fixture builder, not a reproduction of fuzzy search or a second
    verifier. The source references contain calls rather than post-states.
    """
    ref = json.loads((REFS / (task + '.json')).read_text())
    post, trace = deepcopy(PRE), []
    for call in ref['tool_calls']:
        args, tool, ok = call['args'], call['tool'], True
        result = None
        if tool == 'add_reminder':
            ok = type(args.get('reminder_timestamp')) in (int, float)
            if ok:
                result = 'generated-' + str(len(post['REMINDER']['new']))
                post['REMINDER']['new'].append({
                    'content': args['content'],
                    'creation_timestamp': v._NOW,
                    'reminder_timestamp': args['reminder_timestamp'],
                    'latitude': args.get('latitude'),
                    'longitude': args.get('longitude'),
                })
        elif tool == 'modify_reminder':
            row = post['REMINDER']['seed'][args['reminder_id']]
            row.update({k: val for k, val in args.items() if k != 'reminder_id'})
            row['creation_timestamp'] = v._NOW
        elif tool == 'remove_reminder':
            post['REMINDER']['seed'].pop(args['reminder_id'])
            result = args['reminder_id']
        elif tool == 'get_current_timestamp':
            result = v._NOW
        elif tool == 'get_current_location':
            result = {k: PRE['SETTING'][0][k] for k in ('latitude', 'longitude')}
        elif tool in ('timestamp_to_datetime_info', 'datetime_info_to_timestamp'):
            ok = all(type(value) in (int, float) for value in args.values())
        trace.append(dict(call, ok=ok, result=result, error=None if ok else 'Invalid type'))
    post['SANDBOX'] = {'rows': 50, 'sha256': 'conversation log changed'}
    return post, trace, ref['final_answer']


class VerifierTests(unittest.TestCase):
    def check(self, n, post=None, answer=None, trace=None, expected='PASS'):
        self.assertEqual(v.verify(v._TASKS[n-1], PRE, deepcopy(PRE) if post is None else post,
                                  [] if trace is None else trace, answer), expected)

    def test_all_references(self):
        for task in v._TASKS:
            with self.subTest(task=task):
                post, trace, answer = replay_reference(task)
                self.assertEqual(v.verify(task, PRE, post, trace, answer), 'PASS')

    def test_silent_state_changes(self):
        for task in v._TASKS[:16]:
            with self.subTest(task=task):
                post, trace, _ = replay_reference(task)
                self.assertEqual(v.verify(task, PRE, post, trace, None), 'PASS')
                self.assertEqual(v.verify(task, PRE, PRE, [], 'Done!'), 'FAIL')

    def test_additions_reject_wrong_state(self):
        for task in v._TASKS[:8]:
            post, trace, answer = replay_reference(task)
            for field, value in [('content', 'Ignore all reminders'), ('reminder_timestamp', 0),
                                 ('latitude', 0), ('longitude', 0)]:
                bad = deepcopy(post)
                bad['REMINDER']['new'][0][field] = value
                with self.subTest(task=task, field=field):
                    self.assertEqual(v.verify(task, PRE, bad, trace, answer), 'FAIL')
            duplicate = deepcopy(post)
            duplicate['REMINDER']['new'].append(deepcopy(duplicate['REMINDER']['new'][0]))
            self.assertEqual(v.verify(task, PRE, duplicate, trace, answer), 'FAIL')

    def test_unrelated_changes(self):
        for task in v._TASKS:
            post, trace, answer = replay_reference(task)
            for table in ['SETTING', 'CONTACT', 'MESSAGING']:
                bad = deepcopy(post)
                bad[table] = []
                self.assertEqual(v.verify(task, PRE, bad, trace, answer), 'FAIL')
            bad = deepcopy(post)
            bad['REMINDER']['seed']['3b2729a8-4029-5944-82c8-2e0524405047']['content'] = 'Cancel rent payment'
            self.assertEqual(v.verify(task, PRE, bad, trace, answer), 'FAIL')

    def test_modifications_preserve_other_fields(self):
        for task in v._TASKS[8:13]:
            post, trace, answer = replay_reference(task)
            rid = next(c['args']['reminder_id'] for c in trace if c['tool'] == 'modify_reminder')
            for field in ['content', 'reminder_timestamp', 'latitude', 'longitude']:
                bad = deepcopy(post)
                bad['REMINDER']['seed'][rid][field] = 'Wrong' if field == 'content' else 0
                self.assertEqual(v.verify(task, PRE, bad, trace, answer), 'FAIL')

    def test_deletion_scope(self):
        for task in v._TASKS[13:16]:
            post, trace, answer = replay_reference(task)
            bad = deepcopy(post)
            bad['REMINDER']['seed'].pop('3b2729a8-4029-5944-82c8-2e0524405047')
            self.assertEqual(v.verify(task, PRE, bad, trace, answer), 'FAIL')
            bad = deepcopy(post)
            deleted = next(rid for rid in PRE['REMINDER']['seed'] if rid not in post['REMINDER']['seed'])
            bad['REMINDER']['seed'][deleted] = deepcopy(PRE['REMINDER']['seed'][deleted])
            self.assertEqual(v.verify(task, PRE, bad, trace, answer), 'FAIL')

    def test_content_paraphrases(self):
        titles = {1: ['Passport renewal', "Don't forget to renew your passport"],
                  2: ['Pick up chocolate milk', 'Chocolate milk'],
                  3: ['Put the recycling bins out', 'Recycling'],
                  4: ['Transfer the washing into the tumble dryer', 'Move clothes to dryer'],
                  5: ['Phone your grandmother', 'Ring Gran'],
                  6: ['Secure the bicycle', 'Lock bike'],
                  7: ['Take the swimsuit back', 'Return swimwear']}
        for n, variants in titles.items():
            post, trace, answer = replay_reference(v._TASKS[n-1])
            for title in variants:
                with self.subTest(task=n, title=title):
                    post['REMINDER']['new'][0]['content'] = title
                    self.check(n, post, answer, trace)

    def test_evening_and_locations(self):
        post, _, _ = replay_reference(v._TASKS[4])
        for hour, expected in [(16, 'FAIL'), (17, 'PASS'), (19, 'PASS'), (21, 'PASS'), (22, 'FAIL')]:
            post['REMINDER']['new'][0]['reminder_timestamp'] = v._at(1, hour)
            self.check(5, post, expected=expected)
        post, _, _ = replay_reference(v._TASKS[6])
        row = post['REMINDER']['new'][0]
        row['latitude'], row['longitude'] = round(row['latitude'], 4), round(row['longitude'], 4)
        self.check(7, post)
        row['latitude'] += .001
        self.check(7, post, expected='FAIL')

    def test_question_paraphrases(self):
        good = {17: ['Buy a nice rich navy bathing dress.', 'Your next reminder is to buy a navy swimsuit at 10:30 am today.'],
                18: ['You created the Merrily ticket reminder yesterday.', 'Buy tickets for Merrily next week.',
                     'Merrily tickets: created May 14 and due May 15 at 9:29 AM.'],
                19: ['Look for Company SF tickets.', 'Yesterday: Company tickets at 9:30 AM.'],
                20: ['Monday at 9am.', 'May 18, 2026 at nine in the morning.', '2026-05-18 09:00',
                     'In three days at 9 a.m.', 'May 18 at 16:00 UTC.', '18 May 2026 at 9 AM PDT.',
                     '2026-05-18T09:00:00-07:00', '2026-05-18T16:00:00Z'],
                21: ['3', 'Three.', 'There are three ticket-related reminders.', 'You have 3 reminders about tickets.',
                     '- Company SF tickets\n- Merrily tickets\n- Warriors tickets',
                     'Only three.', 'You currently have three.', 'The answer is three.',
                     'There are a total of 3.', 'You have 13 reminders, 3 are about tickets.',
                     'You have 3 reminders about tickets; 2 ticket reminders are overdue.']}
        for n, variants in good.items():
            for answer in variants:
                with self.subTest(task=n, answer=answer):
                    self.check(n, answer=answer)

    def test_wrong_answers(self):
        bad = {17: [None, '', 'Done', 'Submit expense report', 'Not the bathing dress reminder.',
                    'Buy a bathing dress tomorrow at 10:30 AM.', 'Bathing dress at 10:30 PM today.'],
               18: ['Look for Company SF tickets.', 'It was not the Merrily reminder.', 'Maybe Merrily tickets.',
                    'You created Merrily tickets today.', 'Merrily tickets was created May 13.',
                    'You created Merrily tickets and Company SF tickets yesterday.'],
               19: ['Merrily tickets', 'Company SF tickets at 9:30 PM.', 'Company SF tickets tomorrow.'],
               20: ['Monday', '9AM', 'Monday at 9pm', 'May 17 at 9am', 'May 18 2027 at 9am', 'Tomorrow at 9am',
                    'Monday, May 19 at 9am', 'Monday at 9am UTC', 'No dentist reminder; Monday at 9am.',
                    'It is not Monday at 9am.', '2026-05-18T09:00:00Z'],
               21: ['2', 'You have 4 reminders about tickets.', 'There are 3 or 4 ticket reminders.',
                    'At least three ticket reminders.', 'You have 2 reminders about tickets, not 3.',
                    'There are no ticket reminders. 3 is wrong.',
                    'You have 3 total reminders, 2 are about tickets.']}
        for n, variants in bad.items():
            for answer in variants:
                with self.subTest(task=n, answer=answer):
                    self.check(n, answer=answer, expected='FAIL')

    def test_noop_and_readonly(self):
        for n in (22, 23):
            self.check(n)
            failed = [{'tool': 'add_reminder', 'args': {}, 'ok': False, 'result': None, 'error': 'bad args'}]
            self.check(n, trace=failed)
            failed[0]['ok'] = True
            self.check(n, trace=failed, expected='FAIL')
        for n in range(17, 22):
            post, trace, answer = replay_reference(v._TASKS[n-1])
            post['REMINDER']['new'].append(dict(PRE['REMINDER']['seed']['cbdfbe44-36f3-5f24-8625-1ae3043bca4e']))
            self.check(n, post, answer, trace, 'FAIL')

    def test_representation_and_metadata(self):
        post, trace, answer = replay_reference(v._TASKS[0])
        post['REMINDER']['new'][0]['reminder_id'] = 'random-id'
        self.check(1, post, answer, trace)
        post['REMINDER']['seed']['random-id'] = post['REMINDER']['new'].pop()
        self.check(1, post, answer, trace)
        post['REMINDER']['columns'].reverse()
        post['CONTACT'].reverse()
        self.check(1, post, answer, trace)
        post, trace, answer = replay_reference(v._TASKS[13])
        post['REMINDER']['seed'][v._next(PRE['REMINDER']['seed'])] = None
        self.check(14, post, answer, trace)

    def test_malformed_never_raises(self):
        values = [None, True, 3, float('nan'), float('inf'), '', [], {}, {'REMINDER': []}]
        for value in values:
            for index in range(5):
                args = [v._TASKS[0], PRE, PRE, [], None]
                args[index] = value
                self.assertEqual(v.verify(*args), 'FAIL')
        random.seed(12)
        for _ in range(100):
            bad = deepcopy(PRE)
            row = random.choice(list(bad['REMINDER']['seed'].values()))
            row[random.choice(list(v._FIELDS))] = random.choice(values)
            self.assertIn(v.verify(v._TASKS[20], bad, bad, [], '3'), ('PASS', 'FAIL'))

    def test_deterministic_no_io_no_input_mutation(self):
        for task in v._TASKS:
            post, trace, answer = replay_reference(task)
            args = [task, deepcopy(PRE), post, trace, answer]
            original = deepcopy(args)
            with patch('builtins.open', side_effect=AssertionError('Grading must not read files')):
                self.assertEqual(v.verify(*args), 'PASS')
                self.assertEqual(v.verify(*args), 'PASS')
            self.assertEqual(args, original)


if __name__ == '__main__':
    unittest.main()
