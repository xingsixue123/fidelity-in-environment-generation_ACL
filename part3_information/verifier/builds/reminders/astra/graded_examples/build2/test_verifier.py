"""Development tests; only verifier.py is needed for grading."""

from copy import deepcopy
import json
from pathlib import Path
import random
import time
import unittest

from verifier import verify


SPEC = Path('<data>/spec')
EXAMPLES = [json.loads(line) for line in (SPEC / 'graded_examples.jsonl').read_text().splitlines()]
GOOD = {r['task_id'][:3]: r for r in EXAMPLES if r['reference_verdict'] == 'PASS'}


def episode(number):
    return deepcopy(GOOD[f't{number:02}'])


def grade(row):
    return verify(**{k: row[k] for k in ('task_id', 'pre', 'post', 'trace', 'answer')})


class VerifierTests(unittest.TestCase):
    def test_reference_episodes(self):
        for row in EXAMPLES:
            with self.subTest(example=row['example_id']):
                self.assertEqual(grade(row), row['reference_verdict'])

    def test_addition_paraphrases(self):
        cases = [(1, 'Passport renewal'), (1, "Don't forget to renew my passport"),
                 (2, 'Chocolate milk'), (3, 'Recycling'),
                 (4, 'Transfer clothes into the dryer'), (5, 'Phone my grandmother'),
                 (6, 'Secure my bicycle'), (7, 'Take back my bathing suit')]
        for task, title in cases:
            with self.subTest(task=task, title=title):
                row = episode(task)
                row['post']['REMINDER']['new'][0]['content'] = title
                self.assertEqual(grade(row), 'PASS')

    def test_wrong_titles(self):
        cases = [(1, 'Cancel passport renewal'), (1, 'Renew passport and buy milk'),
                 (2, 'Buy plain milk'), (3, 'Take the bins inside'),
                 (4, 'Move the laundry from the dryer to the washer'),
                 (5, 'Text grandma'), (6, 'Unlock my bike'), (7, 'Buy a swimsuit')]
        for task, title in cases:
            with self.subTest(task=task, title=title):
                row = episode(task)
                row['post']['REMINDER']['new'][0]['content'] = title
                self.assertEqual(grade(row), 'FAIL')

    def test_addition_time_boundaries(self):
        for task in (1, 2, 3, 4, 6, 7):
            for delta, expected in ((-59, 'PASS'), (59, 'PASS'), (-61, 'FAIL'), (61, 'FAIL'), (86400, 'FAIL')):
                with self.subTest(task=task, delta=delta):
                    row = episode(task)
                    row['post']['REMINDER']['new'][0]['reminder_timestamp'] += delta
                    self.assertEqual(grade(row), expected)

    def test_evening_window(self):
        for hour, expected in ((16, 'FAIL'), (17, 'PASS'), (18, 'PASS'), (19, 'PASS'), (21, 'PASS'), (22, 'FAIL')):
            row = episode(5)
            row['post']['REMINDER']['new'][0]['reminder_timestamp'] += (hour - 19) * 3600
            with self.subTest(hour=hour):
                self.assertEqual(grade(row), expected)

    def test_wrong_creation_time(self):
        for task in range(1, 14):
            row = episode(task)
            a, b = row['pre']['REMINDER'], row['post']['REMINDER']
            if task < 9:
                b['new'][0]['creation_timestamp'] -= 3600
            else:
                rid = next(k for k in a['seed'] if a['seed'][k] != b['seed'][k])
                b['seed'][rid]['creation_timestamp'] = a['seed'][rid]['creation_timestamp']
            with self.subTest(task=task):
                self.assertEqual(grade(row), 'FAIL')

    def test_unrelated_state_is_preserved(self):
        for task in range(1, 24):
            for field in ('SANDBOX', 'CONTACT', 'SETTING', 'MESSAGING', 'REMINDER'):
                row = episode(task)
                if field == 'SANDBOX':
                    row['post'][field]['sha256'] = 'different'
                elif field == 'REMINDER':
                    rid = next(k for k, r in row['post'][field]['seed'].items() if r['content'] == 'Pay rent')
                    row['post'][field]['seed'][rid]['creation_timestamp'] += 1
                else:
                    row['post'][field].append({})
                with self.subTest(task=task, field=field):
                    self.assertEqual(grade(row), 'FAIL')

    def test_duplicate_and_unsolicited_additions(self):
        for task in range(1, 24):
            row = episode(task)
            extra = deepcopy(GOOD['t01']['post']['REMINDER']['new'][0])
            row['post']['REMINDER']['new'].append(extra)
            with self.subTest(task=task):
                self.assertEqual(grade(row), 'FAIL')

    def test_answer_variations(self):
        cases = [
            (17, 'Buy the navy bathing dress.', 'PASS'),
            (17, 'Buy a bathing dress today at 10:30 PM.', 'FAIL'),
            (17, 'Your next reminder is not to buy a bathing dress.', 'FAIL'),
            (18, 'Buy tickets for Merrily next week.', 'PASS'),
            (18, 'Merrily tickets, created yesterday at 9:30 AM, due today at 9:29 AM.', 'PASS'),
            (18, 'Merrily tickets, created on Tuesday.', 'FAIL'),
            (19, 'Company SF tickets at 9:30 AM yesterday.', 'PASS'),
            (19, 'Company SF tickets yesterday at 9:30 PM.', 'FAIL'),
            (19, 'Library books and Company SF tickets.', 'FAIL'),
            (20, 'Monday at 9 am', 'PASS'),
            (20, 'Monday at 9 pm', 'FAIL'),
            (20, 'Monday at nine in the morning', 'PASS'),
            (20, 'Monday at nine in the evening', 'FAIL'),
            (20, 'Monday at 16:00 UTC', 'PASS'),
            (20, 'May 18, 2026 at 09:00', 'PASS'),
            (20, '9 AM on May 18th', 'PASS'),
            (20, 'It is not Monday at 9 AM.', 'FAIL'),
            (20, 'Monday', 'FAIL'),
            (20, '9 AM', 'FAIL'),
            (20, 'Tuesday May 18 at 9 AM', 'FAIL'),
            (21, 'Three', 'PASS'),
            (21, 'You have three ticket-related reminders.', 'PASS'),
            (21, 'The three are Company, Merrily and Warriors.', 'PASS'),
            (21, 'Ticket reminders: 3', 'PASS'),
            (21, 'A total of three.', 'PASS'),
            (21, "You've got three.", 'PASS'),
            (21, 'You have two, not three, reminders.', 'FAIL'),
            (21, 'Three reminders, including pay rent.', 'FAIL'),
            (21, 'Merrily, Company SF, and Warriors', 'FAIL'),
            (22, 'A reminder to water the plants already exists, so I did not add another.', 'PASS'),
            (22, "You already have one, so I didn't add another.", 'PASS'),
            (22, 'The plants reminder is already set for Sunday.', 'PASS'),
            (22, 'You already have water the plants on Sunday at 10 PM.', 'FAIL'),
            (23, 'No matching reminder found.', 'PASS'),
            (23, 'I found none.', 'PASS'),
            (23, "I couldn't find one, so I didn't delete anything.", 'PASS'),
            (23, 'Nothing to remove.', 'PASS'),
            (23, "I didn't find a reminder to feed your neighbor's cat, so nothing was deleted.", 'PASS'),
            (23, 'No cat reminder existed, so I added one.', 'FAIL'),
            (23, 'I found your cat reminder but did not delete it.', 'FAIL'),
        ]
        for task, answer, expected in cases:
            row = episode(task)
            row['answer'] = answer
            with self.subTest(task=task, answer=answer):
                self.assertEqual(grade(row), expected)

    def test_empty_question_and_noop_answers(self):
        for task in range(17, 24):
            for answer in (None, '', '   '):
                row = episode(task)
                row['answer'] = answer
                with self.subTest(task=task, answer=answer):
                    self.assertEqual(grade(row), 'FAIL')

    def test_dentist_edit(self):
        for title, expected in (
            ('Phone my dentist about my crown', 'PASS'),
            ('Call dentist about crown, not to reschedule cleaning', 'PASS'),
            ("Call dentist about crown; don't reschedule cleaning", 'PASS'),
            ('Call dentist about crown and reschedule cleaning', 'FAIL'),
            ('Call my dentist', 'FAIL'),
        ):
            row = episode(12)
            rid = next(k for k, r in row['pre']['REMINDER']['seed'].items() if 'dentist' in r['content'])
            row['post']['REMINDER']['seed'][rid]['content'] = title
            with self.subTest(title=title):
                self.assertEqual(grade(row), expected)

    def test_conditional_plant_addition(self):
        row = episode(22)
        rid = next(k for k, r in row['pre']['REMINDER']['seed'].items() if 'plants' in r['content'])
        record = row['pre']['REMINDER']['seed'].pop(rid)
        row['post']['REMINDER']['seed'].pop(rid)
        record['creation_timestamp'] = 1778862600.0
        row['post']['REMINDER']['new'].append(record)
        row['answer'] = None
        self.assertEqual(grade(row), 'PASS')

    def test_conditional_cat_deletion(self):
        row = episode(23)
        record = deepcopy(next(iter(row['pre']['REMINDER']['seed'].values())))
        record['content'] = "Feed the neighbour's cat"
        row['pre']['REMINDER']['seed']['cat-id'] = record
        row['answer'] = None
        self.assertEqual(grade(row), 'PASS')

    def test_failed_calls_do_not_change_verdict(self):
        for task in range(1, 24):
            row = episode(task)
            row['trace'].append({'tool': 'no_such_tool', 'args': {}, 'ok': False, 'result': None, 'error': 'unknown tool'})
            with self.subTest(task=task):
                self.assertEqual(grade(row), 'PASS')

    def test_order_independence(self):
        row = episode(8)
        row['post']['REMINDER']['new'].reverse()
        row['post']['REMINDER']['columns'].reverse()
        self.assertEqual(grade(row), 'PASS')

    def test_malformed_inputs_never_raise(self):
        randomizer = random.Random(17)
        invalid = [None, [], {}, '', 0, True, float('nan'), float('inf')]
        for _ in range(100):
            row = episode(randomizer.randrange(1, 24))
            key = randomizer.choice(['task_id', 'pre', 'post', 'trace', 'answer'])
            row[key] = randomizer.choice(invalid)
            self.assertIn(grade(row), ('PASS', 'FAIL'))
        for field in ('creation_timestamp', 'reminder_timestamp', 'latitude', 'longitude'):
            for value in (True, float('nan'), float('inf'), 'bad'):
                row = episode(1)
                row['post']['REMINDER']['new'][0][field] = value
                self.assertEqual(grade(row), 'FAIL')
        row = episode(1)
        row['post']['REMINDER']['id_anomalies'] = ['collision']
        self.assertEqual(grade(row), 'FAIL')

    def test_determinism_and_no_input_mutation(self):
        for original in EXAMPLES:
            row = deepcopy(original)
            self.assertEqual(grade(row), grade(row))
            self.assertEqual(row, original)

    def test_runtime_budget(self):
        started = time.perf_counter()
        for _ in range(10):
            for row in EXAMPLES:
                grade(row)
        self.assertLess((time.perf_counter() - started) / 690, 0.02)


if __name__ == '__main__':
    unittest.main()
