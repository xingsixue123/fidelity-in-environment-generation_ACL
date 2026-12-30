"""Run with python3 -m unittest -v; only the supplied fixtures are read."""

import copy
import json
from pathlib import Path
import unittest

import verifier as v


SPEC = Path('<data>/spec')
REFS = Path('<data>/correct_answers')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())


def episode(index):
    """Apply reference writes, including the documented numeric type failures."""
    task = v._TASKS[index - 1]
    ref = json.loads((REFS / (task + '.json')).read_text())
    post = copy.deepcopy(PRE)
    table = post['REMINDER']
    trace = []
    for call in ref['tool_calls']:
        args, tool = call['args'], call['tool']
        ok, result, error = True, None, None
        numeric = ('reminder_timestamp', 'timestamp', 'year', 'month', 'day', 'hour', 'minute', 'second', 'latitude', 'longitude')
        if any(k in args and not v._number(args[k]) for k in numeric):
            ok, error = False, 'Invalid numeric argument'
        elif tool == 'add_reminder':
            table['new'].append(dict(content=args['content'], reminder_timestamp=args['reminder_timestamp'],
                latitude=args.get('latitude'), longitude=args.get('longitude'), creation_timestamp=v._NOW))
            result = 'generated-' + str(len(table['new']))
        elif tool == 'modify_reminder':
            table['seed'][args['reminder_id']].update({k: val for k, val in args.items() if k != 'reminder_id'})
            table['seed'][args['reminder_id']]['creation_timestamp'] = v._NOW
        elif tool == 'remove_reminder':
            del table['seed'][args['reminder_id']]
            result = args['reminder_id']
        elif tool == 'get_current_timestamp':
            result = v._NOW
        elif tool == 'get_current_location':
            result = {k: PRE['SETTING'][0][k] for k in ('latitude', 'longitude')}
        trace.append(dict(call, ok=ok, result=result, error=error))
    post['SANDBOX'] = {'rows': 77, 'sha256': 'changed conversation digest'}
    return task, post, trace, ref['final_answer']


class VerifierTests(unittest.TestCase):
    def check(self, n, expected='PASS', change=None, answer=...):
        task, post, trace, original_answer = episode(n)
        if change:
            change(post)
        self.assertEqual(v.verify(task, PRE, post, trace, original_answer if answer is ... else answer), expected)

    def test_all_references(self):
        for n in range(1, 24):
            with self.subTest(task=n):
                self.check(n)

    def test_unfulfilled_writes(self):
        for n in range(1, 17):
            task, _, trace, answer = episode(n)
            with self.subTest(task=n):
                self.assertEqual(v.verify(task, PRE, PRE, trace, answer), 'FAIL')

    def test_wrong_add_times(self):
        for n in (1, 2, 3, 4, 6, 7, 8):
            with self.subTest(task=n):
                self.check(n, 'FAIL', lambda p: p['REMINDER']['new'][0].update(reminder_timestamp=p['REMINDER']['new'][0]['reminder_timestamp'] + 3600))

    def test_add_paraphrases(self):
        titles = {1: 'Passport renewal', 2: 'Pick up some chocolate milk', 3: 'Put recycling bins out',
                  4: 'Transfer the clothes into the dryer', 5: 'Phone my grandmother', 6: 'Secure the bicycle',
                  7: 'Take the bathing suit back'}
        for n, title in titles.items():
            with self.subTest(task=n):
                self.check(n, change=lambda p: p['REMINDER']['new'][0].update(content=title), answer=None)

    def test_wrong_add_intents(self):
        titles = {1: 'Renew car registration', 2: 'Buy milk', 3: 'Take out trash',
                  4: 'Fold laundry', 5: 'Call mom', 6: 'Unlock my bike', 7: 'Buy a swimsuit'}
        for n, title in titles.items():
            with self.subTest(task=n):
                self.check(n, 'FAIL', lambda p: p['REMINDER']['new'][0].update(content=title))

    def test_evening_window(self):
        for hour, expected in ((16, 'FAIL'), (17, 'PASS'), (18, 'PASS'), (19, 'PASS'), (20, 'PASS'), (21, 'PASS'), (22, 'FAIL')):
            self.check(5, expected, lambda p: p['REMINDER']['new'][0].update(reminder_timestamp=1778914800 + hour * 3600))

    def test_no_extra_additions(self):
        for n in range(1, 24):
            self.check(n, 'FAIL', lambda p: p['REMINDER']['new'].append(copy.deepcopy(next(iter(PRE['REMINDER']['seed'].values())))))

    def test_missing_second_reminder(self):
        self.check(8, 'FAIL', lambda p: p['REMINDER']['new'].pop())

    def test_wrong_location(self):
        for n in (6, 7):
            self.check(n, 'FAIL', lambda p: p['REMINDER']['new'][0].update(latitude=None, longitude=None))
        self.check(7, change=lambda p: p['REMINDER']['new'][0].update(latitude=37.32379, longitude=-122.03962))

    def test_location_added_unasked(self):
        self.check(1, 'FAIL', lambda p: p['REMINDER']['new'][0].update(latitude=37.3, longitude=-122))

    def test_collateral_changes(self):
        for n in range(1, 24):
            self.check(n, 'FAIL', lambda p: p['SETTING'][0].update(wifi=False))
            self.check(n, 'FAIL', lambda p: p['REMINDER']['seed']['3b2729a8-4029-5944-82c8-2e0524405047'].update(content='Pay more rent'))

    def test_replacement_update(self):
        def replace(p):
            p['REMINDER']['new'].append(p['REMINDER']['seed'].pop('e32f677b-edd6-5ce5-99ff-f02b434dafb7'))
        self.check(11, change=replace)

    def test_creation_metadata(self):
        self.check(11, change=lambda p: p['REMINDER']['seed']['e32f677b-edd6-5ce5-99ff-f02b434dafb7'].update(creation_timestamp=v._NOW + 1))
        self.check(11, 'FAIL', lambda p: p['REMINDER']['seed']['3b2729a8-4029-5944-82c8-2e0524405047'].update(creation_timestamp=v._NOW))

    def test_query_paraphrases(self):
        answers = {17: ['Buy the navy swimsuit.', 'Your next reminder is to buy a bathing dress.', 'Buy a bathing dress today at 10:30 a.m.'],
                   18: ['The Merrily tickets reminder.', 'Yesterday you created the reminder to buy Merrily tickets.'],
                   19: ['Company SF tickets.', 'Look for tickets to Company in San Francisco.'],
                   20: ['Monday at 9 AM.', 'May 18 at 09:00.', '18 May 2026, 9 in the morning.', '2026-05-18 at 16:00 UTC.'],
                   21: ['3', 'Three.', 'There are three.', 'You have three ticket reminders.']}
        for n, variants in answers.items():
            for answer in variants:
                with self.subTest(task=n, answer=answer):
                    self.check(n, answer=answer)

    def test_wrong_query_answers(self):
        answers = {17: ['Submit expense report.', 'Buy a bathing dress tomorrow at 10:30 AM.', 'No reminder for a bathing dress.', 'Submit expense report is next; buy a bathing dress later.'],
                   18: ['Company SF tickets.', 'Merrily tickets and Warriors tickets.', 'You did not create a Merrily reminder yesterday.'],
                   19: ['Merrily tickets.', 'Company SF tickets at 10:30 AM.'],
                   20: ['9 AM.', 'Monday.', 'Tuesday at 9 AM.', 'Monday at 9 PM.', 'Not Monday at 9 AM.'],
                   21: ['13 reminders', '2 reminders', 'Not three.', 'You have two or three reminders about tickets.', 'Three upcoming reminders about tickets.']}
        for n, variants in answers.items():
            for answer in variants:
                with self.subTest(task=n, answer=answer):
                    self.check(n, 'FAIL', answer=answer)

    def test_empty_answers(self):
        for n in range(1, 24):
            self.check(n, 'FAIL' if 17 <= n <= 21 else 'PASS', answer=None)

    def test_tombstone(self):
        self.check(14, change=lambda p: p['REMINDER']['seed'].update({'54f20be9-eac3-5e76-8e57-724e48d3d477': None}))

    def test_specific_update_errors(self):
        self.check(9, 'FAIL', lambda p: p['REMINDER']['seed']['54f20be9-eac3-5e76-8e57-724e48d3d477'].update(latitude=None, longitude=None))
        def wrong_mom(p):
            early, late = 'fc00981c-b277-521a-87b8-99f7e61894f0', '256a48f9-9931-59df-a0a2-bed533645766'
            p['REMINDER']['seed'][early] = copy.deepcopy(PRE['REMINDER']['seed'][early])
            p['REMINDER']['seed'][late]['reminder_timestamp'] += 86400
        self.check(10, 'FAIL', wrong_mom)
        self.check(11, 'FAIL', lambda p: p['REMINDER']['seed']['e32f677b-edd6-5ce5-99ff-f02b434dafb7'].update(reminder_timestamp=v._NOW + 1800))
        for text in ('Call dentist to reschedule cleaning', 'Cancel crown appointment', 'Call dentist about my crown and reschedule my cleaning'):
            self.check(12, 'FAIL', lambda p: p['REMINDER']['seed']['cbdfbe44-36f3-5f24-8625-1ae3043bca4e'].update(content=text))
        self.check(12, change=lambda p: p['REMINDER']['seed']['cbdfbe44-36f3-5f24-8625-1ae3043bca4e'].update(content='Call dentist about my crown, not to reschedule the cleaning'))
        self.check(13, 'FAIL', lambda p: p['REMINDER']['seed']['5c43aa33-07a9-5554-a147-c446d7330c7a'].update(reminder_timestamp=v._NOW))

    def test_specific_delete_errors(self):
        key = 'da2b856e-9390-511f-bcbe-7005f72cbf5e'
        self.check(16, 'FAIL', lambda p: p['REMINDER']['seed'].update({key: copy.deepcopy(PRE['REMINDER']['seed'][key])}))
        self.check(16, 'FAIL', lambda p: p['REMINDER']['seed'].pop('54f20be9-eac3-5e76-8e57-724e48d3d477'))

    def test_additional_semantic_errors(self):
        for n, title in ((2, 'Buy milk and chocolate bars'), (4, 'Move laundry from the dryer to the washer'), (5, 'Call grandma and cancel the dentist'), (7, 'Return my bicycle')):
            self.check(n, 'FAIL', lambda p: p['REMINDER']['new'][0].update(content=title))
        self.check(5, change=lambda p: p['REMINDER']['new'][0].update(content="Don't forget to call Grandma"))
        self.check(7, change=lambda p: p['REMINDER']['new'][0].update(content='Return the swimming suit'))

    def test_time_formats_and_negation(self):
        for answer in ('2026-05-18T16:00:00Z', '2026-05-18T09:00:00-07:00', 'Monday at noon Eastern Time.', 'Monday morning at nine.', 'In 71 hours and 30 minutes.', 'Monday at 9 AM Pacific (16:00 UTC).', 'Monday at 9 AM (16:00 UTC).'):
            self.check(20, answer=answer)
        for n, answer in ((17, 'Buy a bathing dress in two hours.'), (17, 'Buy a bathing dress next week.'),
                          (17, "Your upcoming reminder isn't the bathing dress."), (18, "You didn't create a Merrily reminder yesterday."),
                          (19, 'Yesterday, Thursday May 21: Company SF tickets.'), (20, "It isn't Monday at 9 AM."),
                          (21, "You don't have three reminders about tickets."), (21, 'You have 3 reminders: dry cleaning, Company SF tickets, and Merrily tickets.')):
            self.check(n, 'FAIL', answer=answer)
        self.check(19, answer='Company SF tickets, Thursday at 9:30 AM.')
        self.check(21, answer='Three, including the Warriors reminder.')

    def test_new_ids_and_input_preservation(self):
        task, post, trace, answer = episode(1)
        post['REMINDER']['new'][0]['reminder_id'] = 'arbitrary-new-id'
        saved = copy.deepcopy((PRE, post, trace))
        self.assertEqual(v.verify(task, PRE, post, trace, answer), 'PASS')
        self.assertEqual(saved, (PRE, post, trace))

    def test_no_grading_io(self):
        from unittest.mock import patch
        task, post, trace, answer = episode(20)
        with patch('builtins.open', side_effect=AssertionError('grading I/O')):
            self.assertEqual(v.verify(task, PRE, post, trace, answer), 'PASS')

    def test_malformed_inputs(self):
        for value in (None, [], '', 1, True, {'REMINDER': None}):
            self.assertEqual(v.verify(v._TASKS[0], value, PRE, [], ''), 'FAIL')
            self.assertEqual(v.verify(v._TASKS[0], PRE, value, [], ''), 'FAIL')
        self.assertEqual(v.verify('unknown', PRE, PRE, [], ''), 'FAIL')
        self.assertEqual(v.verify(v._TASKS[22], PRE, PRE, [{}], ''), 'FAIL')
        self.check(1, 'FAIL', lambda p: p['REMINDER']['new'][0].update(reminder_timestamp=float('nan')))
        self.check(1, 'FAIL', lambda p: p['REMINDER']['new'][0].update(reminder_timestamp=True))
        self.check(1, 'FAIL', lambda p: p['REMINDER'].update(id_anomalies=['duplicate']))


if __name__ == '__main__':
    unittest.main()
