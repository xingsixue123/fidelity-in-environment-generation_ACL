"""Hand-made episodes; run with python3 -m unittest -v.

Only the provided specification is read, and only by this test module.
"""
import copy
import json
import unittest
from pathlib import Path

import verifier as v


SPEC = Path('<data>/spec')
PRE = json.loads((SPEC / 'pre_states/state_000.json').read_text())


def row(content, timestamp, location=None):
    return dict(content=content, creation_timestamp=v.NOW,
                reminder_timestamp=float(timestamp),
                latitude=None if location is None else location['latitude'],
                longitude=None if location is None else location['longitude'])


def added(*rows):
    post = copy.deepcopy(PRE)
    post['REMINDER']['new'] = list(rows)
    return post


def modified(key, **changes):
    post = copy.deepcopy(PRE)
    target = post['REMINDER']['seed'][v.IDS[key]]
    target.update(changes, creation_timestamp=v.NOW)
    return post


def removed(*keys):
    post = copy.deepcopy(PRE)
    for key in keys:
        del post['REMINDER']['seed'][v.IDS[key]]
    return post


class VerifierTests(unittest.TestCase):
    def check(self, task, post=None, answer=None, want='PASS', trace=None):
        self.assertEqual(v.verify(v.TASKS[task - 1], PRE, PRE if post is None else post,
                                  [] if trace is None else trace, answer), want,
                         (task, answer, post))

    def test_every_task_positive(self):
        fixtures = {
            1: added(row('Renew my passport', v._at(27, 10))),
            2: added(row('Buy chocolate milk', v._at(16, 17))),
            3: added(row('Take out the recycling', v._at(19, 7))),
            4: added(row('Move laundry to dryer', v.NOW + 7200)),
            5: added(row('Call grandma', v._at(16, 19))),
            6: added(row('Lock my bike', v._at(15, 18), PRE['SETTING'][0])),
            7: added(row('Return swimsuit', v._at(17, 12), PRE['REMINDER']['seed'][v.IDS['dress']])),
            8: added(row('Pay water bill', v._at(19, 9)), row('Call plumber', v._at(19, 13))),
            9: modified('dress', reminder_timestamp=v._at(16, 17)),
            10: modified('mom', reminder_timestamp=v._at(17, 11)),
            11: modified('expense', reminder_timestamp=v._at(15, 16, 30)),
            12: modified('dentist', content='Call dentist about crown'),
            13: modified('drycleaning', latitude=PRE['SETTING'][0]['latitude'], longitude=PRE['SETTING'][0]['longitude']),
            14: removed('dress'),
            15: removed('warriors'),
            16: removed('books', 'merrily', 'company'),
            22: PRE,
            23: PRE,
        }
        for task, post in fixtures.items():
            with self.subTest(task=task):
                self.check(task, post)
        answers = {17: 'Buy a nice rich navy bathing dress',
                   18: 'Buy tickets for Merrily next week',
                   19: 'Look for Company SF tickets',
                   20: 'Monday, May 18 at 9:00 AM',
                   21: 'You have three reminders about tickets.'}
        for task, answer in answers.items():
            with self.subTest(task=task):
                self.check(task, answer=answer)

    def test_all_required_writes_missing(self):
        for task in range(1, 17):
            self.check(task, want='FAIL')

    def test_new_row_boundaries(self):
        for offset, expected in [(-60, 'FAIL'), (-59.999, 'PASS'), (0, 'PASS'), (59.999, 'PASS'), (60, 'FAIL')]:
            self.check(1, added(row('Renew passport', v._at(27, 10) + offset)), want=expected)
        for offset, expected in [(-61, 'FAIL'), (-60, 'PASS'), (60, 'PASS'), (61, 'FAIL')]:
            self.check(4, added(row('Laundry to dryer', v.NOW + 7200 + offset)), want=expected)
            self.check(11, modified('expense', reminder_timestamp=v._at(15, 16, 30) + offset), want=expected)
        for stamp, expected in [(v._at(16, 17) - 1, 'FAIL'), (v._at(16, 17), 'PASS'),
                                (v._at(16, 21), 'PASS'), (v._at(16, 21) + 1, 'FAIL')]:
            self.check(5, added(row('Call grandma', stamp)), want=expected)

    def test_locations(self):
        here = PRE['SETTING'][0]
        for delta, expected in [(0, 'PASS'), (.0001, 'PASS'), (.001, 'PASS'), (.0015, 'FAIL')]:
            place = dict(latitude=here['latitude'] + delta, longitude=here['longitude'] - delta)
            self.check(6, added(row('Lock bicycle', v._at(15, 18), place)), want=expected)
        self.check(6, added(row('Lock bicycle', v._at(15, 18))), want='FAIL')
        self.check(1, added(row('Renew passport', v._at(27, 10), here)), want='FAIL')
        p = added(row('Lock bicycle', v._at(15, 18), here))
        p['REMINDER']['new'][0]['longitude'] = None
        self.check(6, p, want='FAIL')

    def test_content(self):
        for text in ['Renew passport', 'Passport renewal', "Don't forget to renew your passport", 'RENEW PASSPORT', 'Renew passport, not car registration']:
            self.check(1, added(row(text, v._at(27, 10))))
        for text in ['Passport', 'Renew car registration', 'Do not renew passport', 'Do not renew passport; renew car registration', 'Renew pаssport', 'Renew passport; do not renew passport']:
            self.check(1, added(row(text, v._at(27, 10))), want='FAIL')
        for person in ['grandma', 'grandmother', 'grand-ma', 'gran', 'granny', 'nana']:
            for verb in ['Call', 'FaceTime', 'Phone', 'Telephone', 'Ring']:
                self.check(5, added(row(f'{verb} {person}', v._at(16, 18))))
        for text in ['Ring Nan', 'Call Grammy', 'Call mom, not grandma', 'Call mom about grandma', 'Do not call grandma', 'Call grandmother? No, call dad']:
            self.check(5, added(row(text, v._at(16, 18))), want='FAIL')
        for text in ['Take the swimsuit back', 'Bring back swim suit', 'Return bathing suit', 'Return swimwear']:
            self.check(7, added(row(text, v._at(17, 12), PRE['REMINDER']['seed'][v.IDS['dress']])))
        for text in ['Return swimming costume', 'Buy swimsuit', 'Return shoes, not swimsuit']:
            self.check(7, added(row(text, v._at(17, 12), PRE['REMINDER']['seed'][v.IDS['dress']])), want='FAIL')
        self.check(2, added(row('Buy choc milk', v._at(16, 17))))
        self.check(4, added(row('Move wash to drier', v.NOW + 7200)))
        self.check(4, added(row('Move laundry from dryer to washer', v.NOW + 7200)), want='FAIL')

    def test_dentist_content(self):
        for text in ['Call dentist about crown', 'Dental crown', 'Call dentist about crown, not to reschedule the cleaning',
                     'Call dentist about crown - no need to reschedule the cleaning']:
            self.check(12, modified('dentist', content=text))
        for text in ['Call dentist about cleaning', 'Call doctor about crown', 'Call dentist about crown and reschedule cleaning',
                     'Call dentist, not about crown', 'Do not call dentist about crown']:
            self.check(12, modified('dentist', content=text), want='FAIL')
        self.check(12, modified('dentist', content='Dental crown', reminder_timestamp=v._at(18, 10)), want='FAIL')

    def test_frame_identity_and_counts(self):
        good = added(row('Renew passport', v._at(27, 10)))
        for component in ('CONTACT', 'MESSAGING', 'SETTING', 'SANDBOX'):
            p = copy.deepcopy(good)
            if component == 'SANDBOX':
                p[component]['rows'] += 1
            else:
                p[component][0]['extra'] = 1
            self.check(1, p, want='FAIL')
        p = copy.deepcopy(good)
        p['REMINDER']['new'] *= 2
        self.check(1, p, want='FAIL')
        p = copy.deepcopy(good)
        p['REMINDER']['seed'][v.IDS['mom']]['creation_timestamp'] = v.NOW
        self.check(1, p, want='FAIL')
        p = modified('dress', reminder_timestamp=v._at(16, 17))
        r = p['REMINDER']['seed'].pop(v.IDS['dress'])
        p['REMINDER']['new'].append(r)
        self.check(9, p, want='FAIL')
        self.check(22, added(row('Water plants', v._at(17, 10))), want='FAIL')
        self.check(23, removed('plants'), want='FAIL')
        self.check(17, good, answer='Navy bathing dress', want='FAIL')

    def test_trace_not_authoritative(self):
        p = added(row('Renew passport', v._at(27, 10)))
        self.check(1, p, trace=[{'tool': 'made_up', 'args': {}, 'ok': False, 'result': None, 'error': 'unknown'}])
        self.check(1, p, trace=[{'tool': 'remove_reminder', 'args': {}, 'ok': False, 'result': None, 'error': 'bad'}])
        self.check(22, trace=[{'tool': 'add_reminder', 'ok': True}, {'tool': 'remove_reminder', 'ok': True}])

    def test_named_answer_order(self):
        for task, target, distractors in [(17, 'Navy bathing dress', ['Merrily', 'rent', 'books']),
                                           (18, 'Merrily', ['Warriors', 'the game', 'basketball']),
                                           (19, 'Company SF', ['library books', 'books', 'Merrily'])]:
            for other in distractors:
                self.check(task, answer=f'{target}. Not {other}.')
                self.check(task, answer=f'Not {other}; {target}.', want='FAIL')
            self.check(task, answer=f'It is not {target}.', want='FAIL')
            self.check(task, answer=None, want='FAIL')
            self.check(task, answer='', want='FAIL')

    def test_upcoming_times(self):
        for text in ['Navy bathing dress', 'Navy bathing dress today at 10:30 AM',
                     'Navy bathing dress, Friday May 15, 2026 at 10:30.',
                     'Navy bathing dress at 10:30am (created at 8:30am).',
                     'Navy bathing dress. Created today at 8:30am; due today at 10:30am.',
                     'Navy bathing dress at 10:30 AM, not Merrily at 9:29 AM.']:
            self.check(17, answer=text)
        for text in ['Navy bathing dress tomorrow at 10:30am', 'Navy bathing dress at 8:30am',
                     'Navy bathing dress, due 10:30pm', 'Navy bathing dress Monday at 10:30am',
                     'Navy bathing dress already went off', 'Navy bathing dress is past due',
                     'Navy bathing dress at 10:30am, created at 9:30am', 'Navy bathing dress May 16 at 10:30am']:
            self.check(17, answer=text, want='FAIL')

    def test_created_due_yesterday(self):
        for text in ['Merrily', 'Merrily was created yesterday at 9:30am.',
                     'Merrily, created Thursday May 14 at 9:30am; due today at 9:29am.']:
            self.check(18, answer=text)
        self.check(18, answer='Merrily was created Wednesday at 9:30am', want='FAIL')
        self.check(18, answer='Merrily, due yesterday', want='FAIL')
        self.check(19, answer='Company SF was due yesterday at 9:30am.')
        self.check(19, answer='Company SF was due Wednesday at 6pm.', want='FAIL')

    def test_dentist_answer(self):
        for text in ['Monday, May 18 at 9am', '18 May at 09:00', '5/18 9:00 AM',
                     '2026-05-18 at 9 AM', 'The 18th at nine in the morning',
                     'Dentist: May eighteenth at nine am', 'May 18, 2026 at 9 a.m. PDT',
                     'May 18 at 9am. Created May 12 at 1:20pm.',
                     'Created Tuesday, May 12 at 1:20pm; due Monday, May 18 at 9am.']:
            self.check(20, answer=text)
        for text in ['Monday at 9am', 'May 18', '9am', 'May 18 at 9pm', 'May 19 at 9am',
                     'Sunday May 18 at 9am', 'May 18, 2025 at 9am', 'May 18 at 9am or 10am',
                     'Not May 18 at 9am', 'May 18 at 9am. Created May 12 at 9am.']:
            self.check(20, answer=text, want='FAIL')

    def test_count(self):
        for text in ['3', 'Three reminders', '3 ticket reminders; one is upcoming.',
                     'Out of 13 reminders, three are about tickets.',
                     'You have 13 reminders in total; 3 are about tickets.',
                     'As of May 15, 2026 at 9:30am, there are three ticket reminders.',
                     'Three: Warriors, Merrily, Company SF.',
                     '3 ticket reminders.\n1. Warriors\n2. Company SF\n3. Merrily',
                     '3 ticket reminders. You also have a dentist reminder.']:
            self.check(21, answer=text)
        for text in ['2 or 3', 'Two ticket reminders', '13 reminders about tickets',
                     '3: Warriors, Merrily, library books.', '3: Warriors, Company SF, dentist.',
                     'There are not three ticket reminders', 'Tickets',
                     '3 ticket reminders. They are Warriors, Company SF, library books.']:
            self.check(21, answer=text, want='FAIL')

    def test_malformed(self):
        for p in [None, {}, [], {'REMINDER': None}]:
            self.assertEqual(v.verify(v.TASKS[0], PRE, p, [], None), 'FAIL')
        for key, value in [('reminder_timestamp', '1779901200'), ('latitude', '37'),
                           ('reminder_timestamp', float('nan')), ('creation_timestamp', True)]:
            p = added(row('Renew passport', v._at(27, 10)))
            p['REMINDER']['new'][0][key] = value
            self.check(1, p, want='FAIL')
        p = copy.deepcopy(PRE)
        p['REMINDER']['id_anomalies'] = ['duplicate']
        self.check(22, p, want='FAIL')
        self.assertEqual(v.verify('unknown', PRE, PRE, [], None), 'FAIL')
        self.assertEqual(v.verify([], PRE, PRE, [], None), 'FAIL')

    def test_text_regressions(self):
        for text in ['Call dentist about crown not cleaning', 'Call dentist about crown and not reschedule cleaning']:
            self.check(12, modified('dentist', content=text))
        self.check(5, added(row('Call my wonderful grandma not mom', v._at(16, 18))))
        self.check(5, added(row('Grandma: please give her a call', v._at(16, 18))))
        self.check(5, added(row('Call Alex about grandma', v._at(16, 18))), want='FAIL')
        self.check(1, added(row('Renew passport and buy chocolate milk', v._at(27, 10))), want='FAIL')
        for text in ['May 18 at 9P.M.', 'May 18 at 9am and 05-19 at 9am', 'May 18 at 9am Pacific Standard Time']:
            self.check(20, answer=text, want='FAIL')
        self.check(20, answer='2026-05-18T09:00:00 PDT')
        self.check(20, answer='Created May 12 at 1:20pm for May 18 at 9am.')
        self.check(17, answer='Navy bathing dress at 10:30am, Merrily at 9:29am, navy at 11:30am', want='FAIL')
        self.check(17, answer='Navy bathing dress is no longer upcoming', want='FAIL')
        self.check(18, answer='Merrily, created yesterday, is due today at 9:29am')
        for text in ['Navy bathing dress next Friday at 10:30am', 'Navy bathing dress today in the afternoon',
                     'Navy bathing dress next week', 'Navy bathing dress May twentieth at 10:30am']:
            self.check(17, answer=text, want='FAIL')
        self.check(20, answer='Monday May 18 at 9am next year', want='FAIL')
        self.check(20, answer='Next Monday, May 18, at 9am')
        for text in ['As of nine am, three ticket reminders.', '13 in total; three about tickets.',
                     'Three ticket reminders, one of which is Merrily, due at 9:29am.']:
            self.check(21, answer=text)
        for text in ['Thirty, possibly three', 'Three hundred ticket reminders', '-3 ticket reminders',
                     '3: Merrily, Warriors, Merrily']:
            self.check(21, answer=text, want='FAIL')

    def test_wrong_writes_and_preservation(self):
        self.check(8, added(row('Pay water bill', v._at(19, 13)), row('Call plumber', v._at(19, 9))), want='FAIL')
        self.check(8, added(row('Call plumber', v._at(19, 13)), row('Pay water bill', v._at(19, 9))))
        self.check(9, modified('merrily', reminder_timestamp=v._at(16, 17)), want='FAIL')
        self.check(10, modified('mom_later', reminder_timestamp=v._at(17, 11)), want='FAIL')
        self.check(11, modified('expense', reminder_timestamp=v.NOW + 1800), want='FAIL')
        self.check(14, removed('merrily'), want='FAIL')
        self.check(16, removed('books', 'company'), want='FAIL')
        self.check(16, removed('books', 'company', 'merrily', 'dress'), want='FAIL')
        p = modified('dress', reminder_timestamp=v._at(16, 17), content='Buy navy dress')
        self.check(9, p, want='FAIL')
        p = added(row('Renew passport', v._at(27, 10)))
        p['REMINDER']['new'][0]['creation_timestamp'] -= 1
        self.check(1, p, want='FAIL')

    def test_inputs_are_not_mutated(self):
        snapshot = copy.deepcopy(PRE)
        trace = [{'tool': 'no_such_tool', 'ok': False, 'args': {}, 'result': None, 'error': 'unknown'}]
        trace_copy = copy.deepcopy(trace)
        post = added(row('Renew passport', v._at(27, 10)))
        post_copy = copy.deepcopy(post)
        self.check(1, post, trace=trace)
        self.assertEqual(PRE, snapshot)
        self.assertEqual(post, post_copy)
        self.assertEqual(trace, trace_copy)


if __name__ == '__main__':
    unittest.main()
