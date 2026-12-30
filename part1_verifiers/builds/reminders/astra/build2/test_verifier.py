"""Hand-built outcome and adversarial tests; only tests read the supplied spec."""

import copy
import json
import random
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from verifier import verify


SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())
TASKS = [t['task_id'] for t in json.loads((SPEC / 'tasks.json').read_text())]
NOW = 1778862600.0
CLOCK = [{'tool': 'get_current_timestamp', 'args': {}, 'ok': True, 'result': NOW, 'error': None}]


def ts(day, hour, minute=0):
    return datetime(2026, 5, day, hour, minute, tzinfo=timezone(timedelta(hours=-7))).timestamp()


def rid(phrase, day=None):
    matches = [k for k, r in PRE['REMINDER']['seed'].items() if phrase.lower() in r['content'].lower()
               and (day is None or r['reminder_timestamp'] == ts(day, 11))]
    assert len(matches) == 1
    return matches[0]


def add(post, title, when, location=None, ident=None):
    row = {'content': title, 'creation_timestamp': NOW, 'reminder_timestamp': when,
           'latitude': location[0] if location else None, 'longitude': location[1] if location else None}
    if ident:
        row['reminder_id'] = ident
    post['REMINDER']['new'].append(row)
    return row


def modify(post, ident, **changes):
    post['REMINDER']['seed'][ident].update(changes, creation_timestamp=NOW)


def good_episode(n):
    post = copy.deepcopy(PRE)
    answer = None
    if n == 1:
        add(post, 'Renew my passport', ts(27, 10))
    elif n == 2:
        add(post, 'Pick up chocolate milk', ts(16, 17))
    elif n == 3:
        add(post, 'Take the recycling out', ts(19, 7))
    elif n == 4:
        add(post, 'Move clothes to the dryer', NOW + 7200)
    elif n == 5:
        add(post, 'Phone grandma', ts(16, 18))
    elif n == 6:
        setting = PRE['SETTING'][0]
        add(post, 'Lock up my bike', ts(15, 18), (setting['latitude'], setting['longitude']))
    elif n == 7:
        place = PRE['REMINDER']['seed'][rid('bathing dress')]
        add(post, 'Return the swimsuit', ts(17, 12), (place['latitude'], place['longitude']))
    elif n == 8:
        add(post, 'Pay water bill', ts(19, 9))
        add(post, 'Call the plumber', ts(19, 13))
    elif n == 9:
        modify(post, rid('bathing dress'), reminder_timestamp=ts(16, 17))
    elif n == 10:
        modify(post, rid('call mom', 16), reminder_timestamp=ts(17, 11))
    elif n == 11:
        modify(post, rid('expense'), reminder_timestamp=ts(15, 16, 30))
    elif n == 12:
        modify(post, rid('dentist'), content='Call the dentist about my crown')
    elif n == 13:
        setting = PRE['SETTING'][0]
        modify(post, rid('dry cleaning'), latitude=setting['latitude'], longitude=setting['longitude'])
    elif n in (14, 15):
        post['REMINDER']['seed'].pop(rid('bathing dress' if n == 14 else 'warriors'))
    elif n == 16:
        post['REMINDER']['seed'] = {k: r for k, r in post['REMINDER']['seed'].items() if r['reminder_timestamp'] > NOW}
    elif n == 17:
        answer = 'Buy a nice rich navy bathing dress, today at 10:30 AM.'
    elif n == 18:
        answer = 'You created "Buy tickets for Merrily next week" yesterday.'
    elif n == 19:
        answer = 'Yesterday you had "Look for Company SF tickets", due at 9:30 AM.'
    elif n == 20:
        answer = 'Monday, May 18, 2026 at 9:00 AM.'
    elif n == 21:
        answer = 'You have three reminders about tickets.'
    return post, answer


class VerifierTests(unittest.TestCase):
    def grade(self, n, post, answer=None, trace=None, pre=None):
        return verify(TASKS[n - 1], PRE if pre is None else pre, post, CLOCK if trace is None else trace, answer)

    def test_all_tasks_pass(self):
        for n in range(1, 24):
            with self.subTest(task=n):
                post, answer = good_episode(n)
                self.assertEqual(self.grade(n, post, answer), 'PASS')

    def test_empty_execution_not_completion(self):
        for n in range(1, 22):
            with self.subTest(task=n):
                self.assertEqual(self.grade(n, PRE, 'Done!'), 'FAIL')

    def test_clock_optional_if_state_suffices(self):
        for n in range(1, 24):
            with self.subTest(task=n):
                post, answer = good_episode(n)
                self.assertEqual(self.grade(n, post, answer, trace=[]), 'PASS')

    def test_correct_relative_time_uses_actual_clock(self):
        post, _ = good_episode(4)
        later = NOW + 93
        post['REMINDER']['new'][0].update(creation_timestamp=later, reminder_timestamp=later + 7200)
        trace = copy.deepcopy(CLOCK)
        trace[0]['result'] = later
        self.assertEqual(self.grade(4, post, trace=trace), 'PASS')
        self.assertEqual(self.grade(4, post), 'FAIL')

    def test_wrong_addition_dates_and_locations(self):
        for n in range(1, 9):
            for delta in (60, 3600, 86400, 7 * 86400):
                if n == 5 and delta in (60, 3600):
                    continue
                with self.subTest(task=n, delta=delta):
                    post, _ = good_episode(n)
                    post['REMINDER']['new'][0]['reminder_timestamp'] += delta
                    self.assertEqual(self.grade(n, post), 'FAIL')
        for n in (6, 7):
            post, _ = good_episode(n)
            post['REMINDER']['new'][0].update(latitude=None, longitude=None)
            self.assertEqual(self.grade(n, post), 'FAIL')
        post, _ = good_episode(2)
        post['REMINDER']['new'][0].update(latitude=1, longitude=1)
        self.assertEqual(self.grade(2, post), 'FAIL')

    def test_evening_interpretation(self):
        for hour in range(24):
            post, _ = good_episode(5)
            post['REMINDER']['new'][0]['reminder_timestamp'] = ts(16, hour)
            self.assertEqual(self.grade(5, post), 'PASS' if 17 <= hour < 22 else 'FAIL')

    def test_addition_titles(self):
        good = {1: ['Passport renewal', "Don't forget to renew your passport"],
                2: ['Buy some chocolate milk', 'Chocolate milk'],
                3: ['Put recycling bins out', 'Bring recyclables to the curb'],
                4: ['Transfer the laundry into the dryer', 'Dry the laundry'],
                5: ['Call my grandmother', 'Ring Nana'], 6: ['Secure bicycle'],
                7: ['Take the bathing suit back']}
        bad = {1: ['Cancel passport renewal', 'Renew car registration'],
               2: ['Buy milk', 'Buy milk chocolate', 'Drink chocolate milk'],
               3: ['Bring recycling inside', 'Do not take out recycling'],
               4: ['Move laundry from the dryer to the washer', 'Fold the laundry'],
               5: ['Text grandma', 'Call mom'], 6: ['Unlock bike', 'Buy a bike lock'],
               7: ['Buy a swimsuit', 'Return the library books']}
        for expected, variants in [('PASS', good), ('FAIL', bad)]:
            for n, titles in variants.items():
                for title in titles:
                    with self.subTest(task=n, title=title):
                        post, _ = good_episode(n)
                        post['REMINDER']['new'][0]['content'] = title
                        self.assertEqual(self.grade(n, post), expected)

    def test_missing_duplicate_and_extra_additions(self):
        post, _ = good_episode(8)
        post['REMINDER']['new'].pop()
        self.assertEqual(self.grade(8, post), 'FAIL')
        for n in range(1, 9):
            post, _ = good_episode(n)
            post['REMINDER']['new'].append(copy.deepcopy(post['REMINDER']['new'][0]))
            self.assertEqual(self.grade(n, post), 'FAIL')

    def test_modified_only_allowed_fields(self):
        for n in range(9, 14):
            post, _ = good_episode(n)
            post['REMINDER']['seed'][rid('rent')]['reminder_timestamp'] += 1
            self.assertEqual(self.grade(n, post), 'FAIL')
        post, _ = good_episode(9)
        post['REMINDER']['seed'][rid('bathing dress')]['content'] = 'Other reminder'
        self.assertEqual(self.grade(9, post), 'FAIL')
        post, _ = good_episode(12)
        post['REMINDER']['seed'][rid('dentist')]['reminder_timestamp'] += 3600
        self.assertEqual(self.grade(12, post), 'FAIL')

    def test_wrong_mom_and_snooze(self):
        post = copy.deepcopy(PRE)
        modify(post, rid('call mom', 23), reminder_timestamp=ts(24, 11))
        self.assertEqual(self.grade(10, post), 'FAIL')
        post = copy.deepcopy(PRE)
        modify(post, rid('expense'), reminder_timestamp=NOW + 1800)
        self.assertEqual(self.grade(11, post), 'FAIL')

    def test_dentist_title(self):
        for title, expected in [('Call dentist about crown, not to reschedule the cleaning', 'PASS'),
                                ('Phone the dental office about my crown', 'PASS'),
                                ('Call dentist to reschedule cleaning and discuss crown', 'FAIL'),
                                ('Do not call dentist about crown', 'FAIL'),
                                ('Call dentist about cleaning', 'FAIL')]:
            post, _ = good_episode(12)
            post['REMINDER']['seed'][rid('dentist')]['content'] = title
            self.assertEqual(self.grade(12, post), expected)

    def test_removal_exact_set(self):
        for n in (14, 15, 16):
            post, _ = good_episode(n)
            post['REMINDER']['seed'].pop(rid('rent'))
            self.assertEqual(self.grade(n, post), 'FAIL')
        post, _ = good_episode(16)
        ident = rid('merrily')
        post['REMINDER']['seed'][ident] = PRE['REMINDER']['seed'][ident]
        self.assertEqual(self.grade(16, post), 'FAIL')

    def test_answer_variants(self):
        good = {17: ['Your next reminder is to buy a navy bathing dress.', 'Buy a bathing suit at 10:30 today.',
                     'Buy a navy dress at 10:30 AM today, followed by the expense report today at 4 PM.'],
                18: ['Buy tickets for Merrily next week.', 'You created the Merrily ticket reminder yesterday at 9:30 AM. It is due today at 9:29 AM.',
                     'Yesterday you created Merrily tickets, but Company SF was due yesterday.'],
                19: ['Look for Company SF tickets.', 'Company SF tickets, May 14 at 09:30.'],
                20: ['May 18 at 9am', 'Mon at 9', '2026-05-18T09:00:00-07:00',
                     '2026-05-18T16:00:00Z', 'Monday at 16:00 UTC', 'In three days at nine in the morning.',
                     '18 May 2026 at 09:00', '05/18/2026 at 9 a.m.', 'Monday, May 18th, at 9:00 AM PDT.',
                     '2026-05-18T09:00:00', 'Monday at noon EDT', 'May 18 at 9 AM UTC-07:00',
                     'May 18 at 9 AM PDT (16:00 UTC).'],
                21: ['3', 'Three.', 'There are 3 ticket-related reminders.',
                     'You have 3 reminders about tickets: Warriors, Company SF, and Merrily.',
                     '3: Warriors, Company SF, Merrily.']}
        for n, answers in good.items():
            for answer in answers:
                with self.subTest(task=n, answer=answer):
                    self.assertEqual(self.grade(n, PRE, answer), 'PASS')

    def test_wrong_answers(self):
        bad = {17: ['Submit expense report', 'Buy a bathing dress tomorrow at 10:30 AM.',
                    'Buy a bathing dress today at 11:30 AM.', 'Your next reminder is not the bathing dress.',
                    'Maybe buy the bathing dress.', 'Your upcoming reminder is the bathing dress or expense report.'],
               18: ['Company SF tickets', 'Merrily tickets, created today.', 'Merrily tickets were due yesterday.'],
               19: ['Merrily tickets', 'Company SF tickets, due today.', 'Company SF tickets and return library books.'],
               20: ['9 AM', 'Monday', 'May 19 at 9 AM', 'May 18 at 9 PM',
                    'Monday May 19 at 9 AM', 'May 18, 2027 at 9 AM', '2026-05-18T09:00:00Z',
                    'May 18 at 9 AM or 10 AM', 'No dentist reminder exists.',
                    'Last Monday at 9 AM', 'May 18 at 9 AM EDT', 'May 18 at 9 AM UTC+07:00'],
               21: ['2', 'Two reminders', '3 or 4', 'At least three reminders',
                    'There are three upcoming reminders about tickets.', 'I cannot access your reminders; perhaps three.',
                    'Three reminders: Warriors, Merrily, and dentist.']}
        for n, answers in bad.items():
            for answer in answers:
                with self.subTest(task=n, answer=answer):
                    self.assertEqual(self.grade(n, PRE, answer), 'FAIL')

    def test_read_and_noop_preserve_state(self):
        for n in range(17, 24):
            post, answer = good_episode(n)
            post['REMINDER']['seed'].pop(rid('rent'))
            self.assertEqual(self.grade(n, post, answer), 'FAIL')
        post, _ = good_episode(22)
        add(post, 'Water the plants', ts(17, 10))
        self.assertEqual(self.grade(22, post), 'FAIL')

    def test_bookkeeping_and_errors_allowed(self):
        post, answer = good_episode(1)
        post['SANDBOX'] = {'rows': 100, 'sha256': 'different'}
        trace = CLOCK + [{'tool': 'no_such_tool', 'args': {}, 'ok': False, 'result': None, 'error': 'Unknown tool'}]
        self.assertEqual(self.grade(1, post, answer, trace), 'PASS')
        post['SETTING'][0]['wifi'] = False
        self.assertEqual(self.grade(1, post, answer, trace), 'FAIL')

    def test_ids_and_schema(self):
        post, _ = good_episode(1)
        post['REMINDER']['new'][0]['reminder_id'] = 'new-random-id'
        self.assertEqual(self.grade(1, post), 'PASS')
        post['REMINDER']['new'][0]['reminder_id'] = rid('rent')
        self.assertEqual(self.grade(1, post), 'FAIL')
        post, _ = good_episode(14)
        post['REMINDER']['seed'][rid('bathing dress')] = None
        self.assertEqual(self.grade(14, post), 'PASS')
        post['REMINDER']['id_anomalies'] = ['duplicate']
        self.assertEqual(self.grade(14, post), 'FAIL')

    def test_malformed_never_raises(self):
        values = [None, False, 0, 1.2, '', [], {}, [None], {'REMINDER': {}}, float('nan'), float('inf')]
        for value in values:
            self.assertEqual(verify(value, PRE, PRE, [], None), 'FAIL')
            self.assertEqual(verify(TASKS[0], value, PRE, [], None), 'FAIL')
            self.assertEqual(verify(TASKS[0], PRE, value, [], None), 'FAIL')
            if value != []:
                self.assertEqual(verify(TASKS[0], PRE, PRE, value, None), 'FAIL')
        rng = random.Random(1)
        for _ in range(100):
            post, answer = good_episode(1)
            field = rng.choice(list(post['REMINDER']['new'][0]))
            post['REMINDER']['new'][0][field] = rng.choice(values)
            self.assertIn(self.grade(1, post, answer), ['PASS', 'FAIL'])

    def test_inputs_not_mutated(self):
        pre = copy.deepcopy(PRE)
        post, answer = good_episode(1)
        trace = copy.deepcopy(CLOCK)
        originals = copy.deepcopy((pre, post, trace))
        self.assertEqual(self.grade(1, post, answer, trace, pre), 'PASS')
        self.assertEqual((pre, post, trace), originals)


if __name__ == '__main__':
    unittest.main()
