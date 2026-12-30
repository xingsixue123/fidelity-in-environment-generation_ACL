"""Hand-made episodes, using only the supplied specification as a fixture."""

from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import random
import unittest

import verifier as v


SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
NOW = 1778862600.0  # 2026-05-15 09:30 PDT


def trace_call(tool, args=None, result=None, ok=True):
    return dict(tool=tool, args=args or {}, ok=ok, result=result, error=None if ok else 'test failure')


def stamp(day, hour, minute=0, month=5):
    return v._posix(datetime(2026, month, day, hour, minute))


def find(kind):
    return v._find(v._reminders(PRE), kind)


def add(post, content, due, latitude=None, longitude=None, rid=None):
    row = dict(content=content, reminder_timestamp=due, creation_timestamp=NOW,
               latitude=latitude, longitude=longitude)
    if rid:
        row['reminder_id'] = rid
    post['REMINDER']['new'].append(row)


def good(task):
    post, answer = deepcopy(PRE), 'Done.'
    seed = post['REMINDER']['seed']
    if task == 1:
        add(post, 'Renew my passport', stamp(27, 10))
    elif task == 2:
        add(post, 'Buy chocolate milk', stamp(16, 17))
    elif task == 3:
        add(post, 'Take out the recycling', stamp(19, 7))
    elif task == 4:
        add(post, 'Move the laundry to the dryer', NOW + 7200)
    elif task == 5:
        add(post, 'Call grandma', stamp(16, 18))
    elif task == 6:
        add(post, 'Lock up my bike', stamp(15, 18), 37.334606, -122.009102)
    elif task == 7:
        source = seed[find('bathing')]
        add(post, 'Return the swimsuit', stamp(17, 12), source['latitude'], source['longitude'])
    elif task == 8:
        add(post, 'Pay the water bill', stamp(19, 9))
        add(post, 'Call the plumber', stamp(19, 13))
    elif task in (9, 10, 11, 12, 13):
        target = {9: find('bathing'), 10: 'fc00981c-b277-521a-87b8-99f7e61894f0',
                  11: find('expense'), 12: find('dentist'), 13: find('drycleaning')}[task]
        row = seed[target]
        row['creation_timestamp'] = NOW
        if task in (9, 10, 11):
            row['reminder_timestamp'] = {9: stamp(16, 17), 10: stamp(17, 11), 11: stamp(15, 16, 30)}[task]
        elif task == 12:
            row['content'] = 'Call the dentist about my crown'
        else:
            row.update(latitude=37.334606, longitude=-122.009102)
    elif task == 14:
        del seed[find('bathing')]
    elif task == 15:
        del seed[find('warriors')]
    elif task == 16:
        for rid in list(seed):
            if seed[rid]['reminder_timestamp'] <= NOW:
                del seed[rid]
    elif task == 17:
        answer = 'Your next reminder is to buy a nice rich navy bathing dress today at 10:30 AM.'
    elif task == 18:
        answer = 'You created “Buy tickets for Merrily next week” yesterday.'
    elif task == 19:
        answer = 'Yesterday, you had “Look for Company SF tickets,” at 9:30 AM.'
    elif task == 20:
        answer = 'Your dentist reminder is Monday, May 18, 2026 at 9 AM.'
    elif task == 21:
        answer = 'You have three reminders about tickets: Company SF, Merrily, and the Warriors.'
    return post, [trace_call('get_current_timestamp', result=NOW)], answer


class VerifierTests(unittest.TestCase):
    def grade(self, task, post, trace=None, answer=None, pre=PRE):
        return v.verify(v._TASKS[task - 1], pre, post, trace if trace is not None else [trace_call('get_current_timestamp', result=NOW)], answer)

    def test_all_23_successes(self):
        for task in range(1, 24):
            with self.subTest(task=task):
                post, trace, answer = good(task)
                self.assertEqual(self.grade(task, post, trace, answer), 'PASS')

    def test_reference_posix_values(self):
        # Independent timestamps from the supplied example and seed fixture.
        self.assertEqual(stamp(27, 10), 1779901200.0)
        self.assertEqual(stamp(18, 9), 1779120000.0)
        self.assertEqual(stamp(15, 9, 30), NOW)
        self.assertEqual(v._local(1779901200), datetime(2026, 5, 27, 10))

    def test_state_is_required_for_mutations(self):
        for task in range(1, 17):
            with self.subTest(task=task):
                self.assertEqual(self.grade(task, PRE, answer='Done!'), 'FAIL')

    def test_fallback_and_implicit_creation_clock(self):
        for task in range(1, 24):
            post, _, answer = good(task)
            with self.subTest(task=task):
                self.assertEqual(self.grade(task, post, [], answer), 'PASS')

    def test_wrong_times(self):
        for task in range(1, 12):
            post, trace, answer = good(task)
            if task <= 8:
                row = post['REMINDER']['new'][0]
            else:
                row = next(r for r in post['REMINDER']['seed'].values() if r['creation_timestamp'] == NOW)
            row['reminder_timestamp'] += 86400
            with self.subTest(task=task):
                self.assertEqual(self.grade(task, post, trace, answer), 'FAIL')

    def test_unrelated_changes_rejected_everywhere(self):
        for task in range(1, 24):
            post, trace, answer = good(task)
            post['REMINDER']['seed'][find('rent')]['content'] = 'Pay doubled rent'
            with self.subTest(task=task):
                self.assertEqual(self.grade(task, post, trace, answer), 'FAIL')

    def test_unrelated_domains_and_sandbox(self):
        post, trace, answer = good(2)
        post['SANDBOX'] = {'rows': 99, 'sha256': 'different log'}
        self.assertEqual(self.grade(2, post, trace, answer), 'PASS')
        post['SETTING'][0]['wifi'] = False
        self.assertEqual(self.grade(2, post, trace, answer), 'FAIL')

    def test_duplicate_addition_and_id_formats(self):
        for task in range(1, 9):
            post, trace, answer = good(task)
            post['REMINDER']['new'][0]['reminder_id'] = 'a-generated-uuid'
            self.assertEqual(self.grade(task, post, trace, answer), 'PASS')
            post['REMINDER']['new'].append(deepcopy(post['REMINDER']['new'][0]))
            self.assertEqual(self.grade(task, post, trace, answer), 'FAIL')

    def test_wrong_contents(self):
        cases = {1: 'Renew my car registration', 2: 'Buy regular milk', 3: 'Take out the trash',
                 4: 'Take laundry out of the dryer', 5: 'Call mom', 6: 'Unlock my bike',
                 7: 'Buy a swimsuit', 8: 'Pay the electric bill'}
        for task, bad_content in cases.items():
            post, trace, answer = good(task)
            post['REMINDER']['new'][0]['content'] = bad_content
            self.assertEqual(self.grade(task, post, trace, answer), 'FAIL', bad_content)

    def test_reasonable_title_variations(self):
        cases = {1: "Don't forget to renew my passport", 2: 'Chocolate milk', 3: 'Recycling',
                 4: 'Laundry to the dryer', 5: 'Phone my grandmother', 6: 'Secure my bicycle',
                 7: 'Take back the bathing suit', 8: 'Water bill'}
        for task, content in cases.items():
            post, trace, answer = good(task)
            post['REMINDER']['new'][0]['content'] = content
            self.assertEqual(self.grade(task, post, trace, answer), 'PASS', content)

    def test_location(self):
        for task in (6, 7):
            post, trace, answer = good(task)
            row = post['REMINDER']['new'][0]
            row['latitude'] = round(row['latitude'], 5)
            row['longitude'] = round(row['longitude'], 5)
            self.assertEqual(self.grade(task, post, trace, answer), 'PASS')
            row['longitude'] += .01
            self.assertEqual(self.grade(task, post, trace, answer), 'FAIL')
        post, trace, answer = good(2)
        post['REMINDER']['new'][0].update(latitude=37.334606, longitude=-122.009102)
        self.assertEqual(self.grade(2, post, trace, answer), 'FAIL')
        post, trace, answer = good(13)
        post['REMINDER']['seed'][find('drycleaning')]['reminder_timestamp'] += 600
        self.assertEqual(self.grade(13, post, trace, answer), 'FAIL')

    def test_evening_range(self):
        for hour in (17, 18, 19, 20, 21):
            post, trace, answer = good(5)
            post['REMINDER']['new'][0]['reminder_timestamp'] = stamp(16, hour)
            self.assertEqual(self.grade(5, post, trace, answer), 'PASS')
        for hour in (6, 12, 16, 22, 23):
            post, trace, answer = good(5)
            post['REMINDER']['new'][0]['reminder_timestamp'] = stamp(16, hour)
            self.assertEqual(self.grade(5, post, trace, answer), 'FAIL')

    def test_other_mom_untouched(self):
        post, trace, answer = good(10)
        first = 'fc00981c-b277-521a-87b8-99f7e61894f0'
        later = '256a48f9-9931-59df-a0a2-bed533645766'
        post['REMINDER']['seed'][first] = deepcopy(PRE['REMINDER']['seed'][first])
        post['REMINDER']['seed'][later]['reminder_timestamp'] = stamp(24, 11)
        self.assertEqual(self.grade(10, post, trace, answer), 'FAIL')

    def test_crown_content(self):
        for content, expected in (
            ('Phone my dental office about the crown', 'PASS'),
            ('Call dentist about my crown, not to reschedule the cleaning', 'PASS'),
            ('Call dentist to reschedule crown cleaning', 'FAIL'),
            ('Call dentist to reschedule cleaning', 'FAIL'),
            ('Cancel my dentist appointment about my crown', 'FAIL'),
        ):
            post, trace, answer = good(12)
            post['REMINDER']['seed'][find('dentist')]['content'] = content
            self.assertEqual(self.grade(12, post, trace, answer), expected, content)

    def test_all_and_only_past_due(self):
        post, trace, answer = good(16)
        old_id = find('merrily')
        post['REMINDER']['seed'][old_id] = deepcopy(PRE['REMINDER']['seed'][old_id])
        self.assertEqual(self.grade(16, post, trace, answer), 'FAIL')
        post, trace, answer = good(16)
        del post['REMINDER']['seed'][find('bathing')]
        self.assertEqual(self.grade(16, post, trace, answer), 'FAIL')

    def test_read_answers(self):
        cases = [
            (17, 'Buy the navy bathing dress.', 'PASS'),
            (17, 'Not Merrily tickets, but the navy bathing dress.', 'PASS'),
            (17, 'Buy the bathing dress, not return it.', 'PASS'),
            (17, 'Your upcoming reminder is for bathing-dress shopping at 10:30 a.m.', 'PASS'),
            (17, 'Buy tickets for Merrily next week.', 'FAIL'),
            (17, 'Return your bathing dress.', 'FAIL'),
            (17, 'Buy a bathing dress tomorrow at 10:30 AM.', 'FAIL'),
            (17, 'Buy a bathing dress today at 11:30 AM.', 'FAIL'),
            (17, 'Your upcoming reminder is not the bathing dress.', 'FAIL'),
            (18, 'The Merrily ticket reminder.', 'PASS'),
            (18, 'Not Company SF tickets, but Merrily tickets.', 'PASS'),
            (18, 'Buy tickets for Merrily next week, created May 14 at 9:30 AM, due May 15 at 9:29 AM.', 'PASS'),
            (18, 'Company SF tickets.', 'FAIL'),
            (18, 'Merrily tickets and Company SF tickets.', 'FAIL'),
            (18, 'Cancel the Merrily tickets.', 'FAIL'),
            (19, 'Look for Company SF tickets.', 'PASS'),
            (19, 'Look for Company SF tickets, due yesterday at 9:30am.', 'PASS'),
            (19, 'Merrily tickets.', 'FAIL'),
            (19, 'Company SF and Merrily tickets.', 'FAIL'),
            (19, 'No reminders yesterday.', 'FAIL'),
        ]
        for task, answer, expected in cases:
            self.assertEqual(self.grade(task, PRE, answer=answer), expected, answer)

    def test_dentist_dates(self):
        correct = [
            'Monday at 9 AM.', 'May 18, 2026 at 9:00 a.m. PDT', 'Monday, May 18 at 09:00.',
            '2026-05-18T09:00:00-07:00', '2026-05-18T16:00:00Z', 'May 18 at 16:00 UTC',
            'May 18 at 9', 'Next Monday morning at nine.', 'In three days at 9am.',
            '18 May 2026, 9 AM Pacific time', '5/18/26 at 9am', 'The 18th at 9 AM.',
            'Monday at nine in the morning.', 'Monday at 9 AM, not Tuesday at 10 AM.',
            '1779120000',
        ]
        incorrect = [
            'Monday at 9pm.', 'Monday at 10am.', 'Tuesday at 9am.', 'Monday at 9am UTC',
            'May 18', '9am', '', 'It is not Monday at 9am.', 'Monday at 9am or Tuesday at 10am.',
            'Your Warriors ticket reminder is Monday May 18 at 9am.',
        ]
        for answer in correct:
            self.assertEqual(self.grade(20, PRE, answer=answer), 'PASS', answer)
        for answer in incorrect:
            self.assertEqual(self.grade(20, PRE, answer=answer), 'FAIL', answer)

    def test_ticket_counts(self):
        for answer in ('3', 'Three.', 'There are 3.', 'You have three ticket-related reminders.',
                       'Three reminders: Merrily, Warriors, Company SF.',
                       '3 total.', 'Three: one upcoming and two past due.',
                       'You have 3 ticket reminders:\n1. Tickets for Company SF\n2. Tickets for Merrily\n3. Tickets for the Warriors',
                       'Company SF tickets, Merrily tickets, and Warriors tickets.'):
            self.assertEqual(self.grade(21, PRE, answer=answer), 'PASS', answer)
        for answer in ('2', 'You have one reminder about tickets.', 'You have 13 ticket reminders.',
                       'No ticket reminders.', 'Not three reminders.', 'I found 2 ticket reminders, 3 in total.',
                       'Three reminders: Merrily, Warriors, and call mom.'):
            self.assertEqual(self.grade(21, PRE, answer=answer), 'FAIL', answer)

    def test_read_only_and_conditional_noops(self):
        for task in range(17, 24):
            post, trace, answer = good(task)
            add(post, 'Water the plants', stamp(17, 10))
            self.assertEqual(self.grade(task, post, trace, answer), 'FAIL')
        for task in (22, 23):
            self.assertEqual(self.grade(task, PRE, [], None), 'PASS')

    def test_clock_from_trace_overrides_default(self):
        # Just before Merrily goes off, it really IS the upcoming reminder.
        before = stamp(15, 9, 28)
        trace = [trace_call('get_current_timestamp', result=before)]
        self.assertEqual(self.grade(17, PRE, trace, 'Buy tickets for Merrily next week'), 'PASS')
        self.assertEqual(self.grade(17, PRE, trace, 'Buy a navy bathing dress'), 'FAIL')

    def test_failed_tools_and_no_required_path(self):
        post, trace, answer = good(1)
        trace.insert(0, trace_call('no_such_tool', ok=False))
        self.assertEqual(self.grade(1, post, trace, None), 'PASS')

    def test_malformed_never_raises(self):
        for value in (None, 0, True, [], {}, '', float('nan'), {'REMINDER': None}):
            self.assertEqual(v.verify(v._TASKS[0], value, PRE, [], ''), 'FAIL')
            self.assertEqual(v.verify(v._TASKS[0], PRE, value, [], ''), 'FAIL')
        for trace in (None, {}, [None], [{}], [trace_call('get_current_timestamp', result=float('nan'))]):
            self.assertEqual(v.verify(v._TASKS[0], PRE, PRE, trace, ''), 'FAIL')
        post, trace, answer = good(1)
        for field, value in [('reminder_timestamp', float('nan')), ('latitude', True), ('content', None)]:
            broken = deepcopy(post)
            broken['REMINDER']['new'][0][field] = value
            self.assertEqual(self.grade(1, broken, trace, answer), 'FAIL')
        for task in ('no-such-task', '', None, [], {}):
            self.assertEqual(v.verify(task, PRE, PRE, [], ''), 'FAIL')

    def test_input_not_mutated_and_deterministic(self):
        for task in range(1, 24):
            post, trace, answer = good(task)
            old = deepcopy((PRE, post, trace))
            self.assertEqual(self.grade(task, post, trace, answer), self.grade(task, post, trace, answer))
            self.assertEqual((PRE, post, trace), old)

    def test_bounded_malformed_fuzz(self):
        randomizer = random.Random(817)
        leaves = [None, True, False, 0, -1, 'x', {}, [], float('inf')]
        for _ in range(200):
            post, trace, answer = good(randomizer.randrange(1, 24))
            if randomizer.randrange(2):
                post['REMINDER'][randomizer.choice(['seed', 'new', 'columns', 'id_anomalies'])] = randomizer.choice(leaves)
            else:
                trace = randomizer.choice(leaves)
            self.assertIn(v.verify(randomizer.choice(v._TASKS), PRE, post, trace, answer), ('PASS', 'FAIL'))


if __name__ == '__main__':
    unittest.main()
